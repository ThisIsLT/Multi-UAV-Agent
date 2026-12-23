"""Offline English release checks. No provider or scene files are required."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from hashlib import sha256
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import TASKS, Scenario, prompt_for
from .intent3 import Executive
from .model import Qwen, measured_usage, parse_response
from .protocol import REASONS, reasons_for
from .run import main
from .runner import run_episode
from .sky.rules_check import _check_packets


# Team returns from the archived tools run at seed 4721603.
ARCHIVE = {
    "coverage": (16, -9.527976023509366, True),
    "pursuit_evasion": (5, 60.0, True),
    "guided_navigation": (15, -1.8363785982065726, True),
    "private_communication": (3, 0.0, False),
    "circular_formation": (16, -4.5861167910685765, True),
    "line_formation": (10, -2.2363033385095052, True),
    "world_communication": (24, 94.38490669111388, None),
    "collection_delivery": (13, 24.756522409211065, True),
    "goal_concealment": (24, 8.508152784716856, None),
}


def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class ReleaseTests(unittest.TestCase):
    def test_truncated_answer_and_unreliable_counts(self):
        counts = dict(prompt_tokens=10, completion_tokens=2, total_tokens=12)
        self.assertEqual(measured_usage(counts), counts)
        for bad in (None, {}, {"prompt_tokens": 1}, dict(counts, total_tokens=13),
                    dict(counts, completion_tokens=-2, total_tokens=8),
                    dict(counts, completion_tokens=True, total_tokens=11)):
            self.assertEqual(measured_usage(bad), {})
        options = [{"label": "A", "skill": "hold_position"}]
        answer = json.dumps(dict(label="A", why="Wait for the signal."))
        client = Qwen.__new__(Qwen)
        client.model, client._key = "qwen-fixture", "test-only"
        with patch(Qwen.__module__ + ".HTTPSConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            for reason, expected in (("length", "incomplete_response"), ("stop", "pending")):
                choice = dict(finish_reason=reason, message={"content": answer})
                response.read.return_value = json.dumps(dict(choices=[choice], usage=counts)).encode()
                reply = client("offline test", options)
                self.assertEqual(reply["status"], expected)
                self.assertEqual(reply["usage"], counts)
                self.assertEqual(reply["parsed"] is None, reason == "length")

    def test_offline_cli_and_archive_parity(self):
        with TemporaryDirectory() as root, redirect_stdout(StringIO()) as log:
            out = Path(root)
            config = Path(__file__).parent / "configs" / "suite.json"
            main(["--config", str(config), "--out", str(out)])
            self.assertTrue(log.getvalue().isascii())
            suite = json.loads((out / "suite.json").read_text(encoding="utf-8"))
            self.assertEqual([q["task"] for q in suite], list(TASKS))
            self.assertEqual(sum(q["decisions"] for q in suite), 401)
            self.assertEqual(sum(q["sent"] for q in suite), 983)
            self.assertEqual(sum(q["received"] for q in suite), 906)
            for row in suite:
                task = row["task"]
                rounds, score, outcome = ARCHIVE[task]
                result = row["result"]
                self.assertEqual(result["rounds"], rounds)
                self.assertTrue(math.isclose(score, result["episode_return"], abs_tol=1e-9))
                self.assertIs(result["success"], outcome)
                self.assertEqual(result["invalid"], 0)
                self.assertEqual(row["sent"], row["received"] + row["terminal_packets"])
                trace = records(out / task / "events.jsonl")
                self.assertEqual(len(trace), rounds + 1)
                self.assertIsNone(trace[-1]["step"])
                self.assertFalse(trace[-1]["execution"])
                for index, frame in enumerate(trace):
                    self.assertEqual(frame["world"]["round"], index)
                    self.assertEqual(len(frame["state"]), len(row["roles"]))
                    if index:
                        self.assertEqual(
                            frame["world"]["positions"], trace[index - 1]["step"]["positions"]
                        )
                    if index < rounds:
                        self.assertEqual(len(frame["execution"]), len(row["roles"]))
                    self.assertTrue(json.dumps(frame, ensure_ascii=False).isascii())
                requests = records(out / task / "requests.jsonl")
                self.assertTrue(row["preview_only"])
                self.assertEqual(row["request_mode"], "plan")
                for stream in ("events", "requests"):
                    raw = (out / task / f"{stream}.jsonl").read_bytes()
                    self.assertEqual(row[f"{stream}_sha256"], sha256(raw).hexdigest())
                self.assertEqual(requests[0]["prompt"], prompt_for(task, 4721603, 0))
                self.assertTrue(all(q["status"] == "preview" for q in requests))
                self.assertTrue(json.dumps(requests, ensure_ascii=False).isascii())
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(["--out", str(out)])

    def test_prompts_are_local(self):
        for task in TASKS:
            sim = Scenario(task, 4721603)
            for i in sim.controlled:
                for mode in ("plan", "step"):
                    text = prompt_for(task, sim.seed, i, mode=mode)
                    self.assertTrue(text.isascii())
                    ctx = json.loads(text.splitlines()[1])
                    options = ctx["state"]["options"] if mode == "step" else ctx["plans"]
                    for label, reasons in reasons_for(options).items():
                        self.assertTrue(reasons)
                        for why in reasons:
                            self.assertIn(why, text.splitlines()[2])
                            answer = dict(label=label, why=why)
                            self.assertEqual(parse_response(json.dumps(answer), options), answer)
                    local = ctx.get("state", ctx)
                    self.assertNotIn("world", local)
                    self.assertEqual(local["private"], sim.observe(i)["private"])
                    self.assertEqual(local["visible"], sim.observe(i)["visible"])
                for bid in range(8) if task == "collection_delivery" else ():
                    text = prompt_for(task, sim.seed, i, brief_id=bid)
                    self.assertTrue(text.isascii())
                    self.assertIn("dispatch", text)
        with self.assertRaises(ValueError):
            prompt_for("private_communication", 4721603, 2)
        self.assertFalse(
            json.loads(prompt_for("guided_navigation", 7, 1).splitlines()[1])["private"]
        )

    def test_report_setting_and_required_channels(self):
        for mode in ("step", "plan"):
            prompt = prompt_for("world_communication", 3, 0, mode=mode, reports=False)
            self.assertIn("reports are disabled", prompt)
        for task, kind in (("guided_navigation", "goal"), ("private_communication", "token")):
            sim = Scenario(task, 2, reports=False)
            before = sim.pos
            step = sim.step({0: "B", 1: "A"})
            self.assertEqual({m["kind"] for m in step["messages"]}, {kind})
            _check_packets(before, step, sim)
            step["messages"].clear()
            sim.inbox = [[] for _ in sim.roles]
            with self.assertRaises(AssertionError):
                _check_packets(before, step, sim)

    def test_provider_failures_do_not_modify_actions_or_options(self):
        def provider(prompt, options):
            role = json.loads(prompt.splitlines()[1])["actor"]
            options.clear()
            if role == 0:
                raise TimeoutError("This provider detail must be discarded.")
            if role == 1:
                raise RuntimeError("This provider detail must be discarded.")
            return None

        with TemporaryDirectory() as root:
            out = Path(root) / "unavailable"
            row = run_episode(out, "coverage", 4721603, mode="plan", model=provider)
            self.assertEqual(row["uses"]["adopted"], 0)
            self.assertFalse(row["preview_only"])
            self.assertEqual(row["requests"], {"timeout": 3, "provider_error": 6})
            self.assertAlmostEqual(row["result"]["episode_return"], ARCHIVE["coverage"][1])
            requests = records(out / "requests.jsonl")
            self.assertTrue(all(q["options"] for q in requests))
            self.assertNotIn("provider detail", json.dumps(requests))

    def test_strict_input_and_offline_boundary(self):
        with self.assertRaises(ValueError):
            prompt_for("collection_delivery", 7, 0, brief_id=True)
        with self.assertRaises(ValueError):
            prompt_for("coverage", 7, False)
        with TemporaryDirectory() as root:
            dest = Path(root) / "untouched"
            for flags in (["--mode", "plan"], ["--mode", "step"], ["--qwen"]):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main([*flags, "--out", str(dest)])
                self.assertFalse(dest.exists())
            cfg = Path(root) / "invalid.json"
            cfg.write_text('{"qwen":true,"mode":"plan"}', encoding="utf-8")
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(["--config", str(cfg), "--out", str(dest)])
            self.assertFalse(dest.exists())

    def test_output_filter(self):
        options = [{"label": "A", "skill": "hold_position"}]
        message = {"label": "A", "why": "Wait for the signal."}
        self.assertEqual(parse_response(json.dumps(message), options), message)
        for bad in [
            dict(message, why=chr(0x4E00)),
            dict(message, why="Espera la senal."),
            dict(message, why="Wait for the signal. Extra words."),
            dict(message, why=REASONS["priority"][0]),
            dict(message, why="A" * 241),
            dict(message, why=" "),
            dict(message, label="Z"),
            dict(message, extra="unexpected"),
        ]:
            self.assertIsNone(parse_response(json.dumps(bad), options))
        self.assertIsNone(parse_response("invalid", options))
        duplicate = '{"label":"A","why":"unexpected","why":"Wait for the signal."}'
        self.assertIsNone(parse_response(duplicate, options))

    def test_rejected_reply_falls_back(self):
        def invalid(prompt, options):
            answer = dict(label="A", why="Espera la senal.")
            return dict(status="pending", parsed=answer, raw=chr(0x4E00))

        with TemporaryDirectory() as root:
            row = run_episode(
                Path(root) / "reject", "collection_delivery", 4721603, mode="plan", model=invalid
            )
            self.assertEqual(row["uses"]["adopted"], 0)
            self.assertGreater(row["requests"]["invalid_answer"], 0)
            replies = records(Path(root) / "reject" / "requests.jsonl")
            self.assertTrue(all(r["parsed"] is None and "raw" not in r for r in replies))
            self.assertNotIn("Espera la senal.", json.dumps(replies))
            self.assertAlmostEqual(
                row["result"]["episode_return"], ARCHIVE["collection_delivery"][1]
            )
            self.assertTrue(
                json.dumps(
                    records(Path(root) / "reject" / "requests.jsonl"), ensure_ascii=False
                ).isascii()
            )

    def test_radio_control_and_structured_mock(self):
        def first(prompt, options):
            pick = next((v for v in options if v.get("skill") != "hold_position"), options[0])
            answer = dict(label=pick["label"], why=reasons_for(options)[pick["label"]][0])
            return dict(status="pending", parsed=answer)

        with TemporaryDirectory() as root:
            for mode in ("plan", "step"):
                trial = run_episode(
                    Path(root) / mode, "coverage", 12, mode=mode, reports=False, model=first
                )
                self.assertEqual(trial["sent"], 0)
                self.assertGreater(trial["uses"]["adopted"], 0)
                self.assertEqual(trial["requests"]["applied"], trial["uses"]["adopted"])
            trial = run_episode(Path(root) / "guide", "guided_navigation", 12, reports=False)
            self.assertGreater(trial["sent"], 0)
            for bid in (0, 6):
                trial = run_episode(
                    Path(root) / str(bid), "collection_delivery", 4721603, "firstword", bid
                )
                self.assertEqual(trial["dispatch_score"]["required_color"], "red")
                self.assertEqual(trial["dispatch_score"]["respected"], bid == 6)

    def test_late_reply(self):
        o = Scenario("coverage", 12).observe(0)
        pilot = Executive("plan")
        _, options, ctx = pilot.request(o)
        q = dict(
            rid="U00-R000",
            context=ctx,
            options=options,
            issued_sim=0,
            issued_wall=0,
            considered_wall=3.01,
            parsed=dict(label="A", why=reasons_for(options)["A"][0]),
        )
        choice = pilot.act(o, q, 0)
        self.assertEqual(choice["outcome"], "expired")
        self.assertIsNone(choice["adopted"])


if __name__ == "__main__":
    unittest.main()
