"""Plan from scoped observations and capture each simulation boundary."""
from collections import Counter
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import re
from time import monotonic, sleep

from .aero.catalog import DT, SKILLS
from .core import js
from .intent3 import Executive, BRIEFS
from .model import parse_response
from .scenario3 import Scenario, world_snapshot, verify_v3_observation, verify_v3_state
from .sky.rules_check import _check_packets, require


def _request(pilot, observation):
    prompt, options, context = pilot.request(observation)
    i, r = observation["i"], observation["round"]
    return dict(
        rid=f"U{i:02d}-R{r:03d}",
        i=i,
        issued_sim=observation["time"],
        prompt=prompt,
        options=options,
        context=context,
        parsed=None,
        status="preview",
    )


def _infer(model, req, start):
    req["issued_wall"] = monotonic() - start
    try:
        # Providers receive a copy. Their code cannot rewrite the legal menu or the trace.
        reply = model(req["prompt"], deepcopy(req["options"]))
    except TimeoutError:
        reply = {"status": "timeout"}
    except Exception:
        # Keep a failed provider isolated from the other actors and discard diagnostics.
        reply = {"status": "provider_error"}
    finally:
        req["returned_wall"] = monotonic() - start
    if not isinstance(reply, dict):
        reply = {"status": "provider_error"}
    # Injected providers share the same recording boundary as the Qwen adapter.
    # Copy only validated fields. Raw response bodies never enter the trace.
    status = reply.get("status")
    if status == "pending":
        try:
            req["parsed"] = parse_response(js(reply.get("parsed")), req["options"])
        except (TypeError, ValueError, RecursionError):
            req["parsed"] = None
        req["status"] = "pending" if req["parsed"] else "invalid_answer"
    elif isinstance(status, str) and re.fullmatch(
        r"invalid_answer|timeout|provider_error|http_[0-9]{3}", status
    ):
        req["status"] = status
    else:
        req["status"] = "provider_error"
    usage = reply.get("usage")
    if isinstance(usage, dict):
        req["usage"] = {
            k: usage[k]
            for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            if type(usage.get(k)) is int and usage[k] >= 0
        }


def _run_round(sim, actors, state, model, pool, start, requests):
    """Issue independent requests against a frozen state, then commit simultaneously."""
    batch = {}
    if sim.round % 6 == 0:
        batch = {i: _request(pilot, state[i]) for i, pilot in actors.items()}
        requests.extend(batch.values())
        if model is not None:
            futures = [pool.submit(_infer, model, req, start) for req in batch.values()]
            for future in futures:
                future.result()
    commands, choices = {}, {}
    for i, pilot in actors.items():
        reply = batch.get(i) if model is not None else None
        if reply is not None:
            reply["considered_wall"] = monotonic() - start
        choice = pilot.act(state[i], reply, state[i]["time"])
        commands[i] = choice["selected"]
        choices[i] = choice
    step = sim.step(commands)
    for action in step["decisions"]:
        if action["fixed"]:
            choices[action["i"]] = dict(
                source="fixed",
                selected=action["label"],
                tool="fixed",
                reason="benchmark",
                changed=False,
            )
    return choices, step


def _execution(observation, action, step):
    """Keep execution input, movement, events and outgoing packet IDs together."""
    i = action["i"]
    return dict(
        actor=i,
        role=action["role"],
        skill=action["skill"],
        description=SKILLS[action["skill"]],
        params=action["params"],
        before=observation["own"]["pos"],
        destination=action["destination"],
        after=step["positions"][i],
        velocity=action["velocity"],
        heard=[m["seq"] for m in observation["messages"]],
        sent=[m["seq"] for m in step["messages"] if m["sender"] == i],
        events=[e for e in step["events"] if i in (e["i"], e.get("to"))],
    )


def _dispatch_score(brief_id, first_pickups):
    """Read the eight dispatch labels only after the last simulation boundary."""
    if brief_id is None:
        return None
    required = ("red", "blue", "red", "blue", "red", "blue", "red", "blue")[brief_id]
    colors = [first_pickups.get(i) for i in (0, 1)]
    return dict(
        required_color=required,
        first_pickups=colors,
        respected=all(color == required for color in colors),
    )


def run_episode(
    path, task, seed, mode="tools", brief_id=None, reports=True, paced=False, model=None
):
    """Create one fresh episode directory. A model callable is optional and injectable."""
    if mode not in ("tools", "local", "firstword", "plan", "step"):
        raise ValueError("Unknown policy mode.")
    if (mode in ("plan", "step")) != (model is not None) or (
        model is not None and not callable(model)
    ):
        raise ValueError("Supply a model only for plan or step mode.")
    if type(seed) is not int or type(reports) is not bool or type(paced) is not bool:
        raise ValueError("Use an integer seed and booleans for reports and paced.")
    if brief_id is not None and (
        task != "collection_delivery"
        or mode not in ("plan", "tools", "firstword")
        or type(brief_id) is not int or brief_id not in range(len(BRIEFS))
    ):
        raise ValueError(
            "Use dispatch 0 to 7 on collection_delivery with plan, tools or firstword."
        )
    if mode == "firstword" and brief_id is None:
        raise ValueError("The firstword control requires a collection_delivery dispatch.")
    brief = BRIEFS[brief_id] if brief_id is not None else ""
    sim = Scenario(task, seed, reports=reports)
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    actors = {i: Executive(mode, brief, reports=reports) for i in sim.controlled}
    requests = []
    ledger = Counter()
    sent = set()
    observed = set()
    first_pickups = {}
    events_path = path / "events.jsonl"
    workers = ThreadPoolExecutor(max_workers=len(actors)) if model is not None else nullcontext()
    start = monotonic()
    with events_path.open("x", encoding="utf-8", newline="\n") as stream, workers as pool:
        while True:
            t = sim.round * DT
            if paced:
                sleep(max(0, start + t - monotonic()))
            state = {i: sim.observe(i) for i in range(sim.n)}
            for i, o in state.items():
                verify_v3_observation(sim, i, o)
                for packet in o["messages"]:
                    seq = packet["seq"]
                    require(seq in sent and seq not in observed, "unknown or duplicate packet")
                    observed.add(seq)
            world = world_snapshot(sim)
            row = dict(t=t, state=state, world=world, choices={}, step=None, execution=[])
            if sim.done:
                terminal = sum(len(o["messages"]) for o in state.values())
                stream.write(js(row) + "\n")
                break
            choices, step = _run_round(sim, actors, state, model, pool, start, requests)
            verify_v3_state(sim, step)
            _check_packets(world["positions"], step, sim)
            for event in step["events"]:
                if event["kind"] == "pickup":
                    first_pickups.setdefault(event["i"], sim.object(event["id"])["color"])
            for packet in step["messages"]:
                require(packet["seq"] not in sent, "duplicate packet ID")
                sent.add(packet["seq"])
            for i in sim.controlled:
                c = choices[i]
                ledger["adopted"] += int(bool(c["adopted"]))
                ledger["active"] += int(c["source"].startswith("U"))
                ledger["changed"] += int(c["changed"])
                ledger["against_local"] += int(c["versus_local"])
                ledger["cancelled"] += int(bool(c["cancel"]))
            execution = [_execution(state[a["i"]], a, step) for a in step["decisions"]]
            row.update(choices=choices, step=step, execution=execution)
            stream.write(js(row) + "\n")
    require(sent == observed, "unaccounted messages")
    (path / "requests.jsonl").write_text(
        "".join(js(r) + "\n" for r in requests), encoding="utf-8", newline="\n"
    )
    return dict(
        task=task,
        seed=seed,
        mode=mode,
        brief_id=brief_id,
        brief=brief,
        reports=reports,
        paced=paced,
        request_mode="step" if mode == "step" else "plan",
        preview_only=model is None,
        dispatch_score=_dispatch_score(brief_id, first_pickups),
        roles=sim.roles,
        controlled=sim.controlled,
        frames=sim.round + 1,
        decisions=sim.round * len(actors),
        uses=dict(ledger),
        sent=len(sent),
        received=len(observed) - terminal,
        terminal_packets=terminal,
        requests=dict(Counter(r["status"] for r in requests)),
        model=getattr(model, "model", None),
        result=sim.report(),
        events_sha256=sha256(events_path.read_bytes()).hexdigest(),
        requests_sha256=sha256((path / "requests.jsonl").read_bytes()).hexdigest(),
    )
