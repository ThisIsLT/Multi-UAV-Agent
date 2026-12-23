"""Deterministic CPU inputs. No online model, GL context, real city or archived run."""
from pathlib import Path
import ast
import asyncio
import json
import tempfile
import numpy as np
import cv2


def check(root):
    import provider
    from ground.catalog import PUBLIC
    from referee import Discovery
    import peak_check
    from roles import parse

    if not __debug__:
        raise RuntimeError("Use the standard Python interpreter without -O.")
    # Ignore downloaded scenes, recordings and virtual environments under this directory.
    from itertools import chain
    code_dirs = ("config", "flight16x48", "rt_suite")
    files = chain(root.glob("*.py"), root.glob("requirements*.txt"),
                  [root / "README.md", root / "vehicles/README.md"],
                  *(root.joinpath(folder).rglob("*") for folder in code_dirs))
    for f in files:
        if not f.is_file():
            continue
        if f.suffix not in {".py", ".json", ".mjs", ".md", ".txt"}:
            continue
        source = f.read_text(encoding="utf-8-sig")
        assert source.isascii(), f.name
        if f.suffix == ".py":
            ast.parse(source)
        elif f.suffix == ".json":
            assert json.dumps(json.loads(source), ensure_ascii=False).isascii(), f.name
    assert {row["code"] for row in PUBLIC} == set(range(1, 39))
    check_identity()
    from ground.placement import LIBRARY
    import hashlib
    manifest = json.loads((root / "config/vehicles.json").read_bytes())
    catalog = json.loads((root / "config/catalog.json").read_bytes())
    assert len(catalog) == len(PUBLIC)
    assert all(row.items() <= info.items() for row, info in zip(PUBLIC, catalog))
    if (LIBRARY / "models").is_dir():
        for entry in manifest:
            path = LIBRARY / "models" / (entry["key"] + ".glb")
            assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
        print(f"Verified {len(manifest)} vehicle meshes.")
    else:
        print("Optional mesh pack missing. Running CPU fixtures only.")
    peak_check.install()
    request = dict(focus="L001", turn=0, radio="query", reason="Direct sight",
                   skill="follow", tool="set_offset")
    assert provider.checked(json.dumps(request), True)
    assert parse(0, json.dumps(request), ["L001"])
    assert not parse(0, json.dumps(request), ["L002"])
    assert not parse(0, json.dumps(dict(request, tool="verify_view")), ["L001"])
    for invalid in [chr(0x4e2d), "sin contacto", ""]:
        assert not provider.checked(json.dumps(dict(request, reason=invalid)), True)
        assert not provider.checked(json.dumps(dict(key=1, code=1, skill="verify", why=invalid)), False)
    assert not provider.checked('{"key":1,"key":2,"code":5,"skill":"verify","why":"body shape"}', False)
    assert not provider.checked('{"key":0,"code":1,"skill":"scan","why":"empty view"}', False)
    assert provider.measured_usage(None) == {}
    assert provider.measured_usage({"prompt_tokens":2,"completion_tokens":1,"total_tokens":4}) == {}
    counts = dict(prompt_tokens=14, completion_tokens=5, total_tokens=19, prompt_tokens_details={"image_tokens":9})
    assert provider.measured_usage(counts) == counts
    # Send simulated error bodies through the complete async response handler.
    class Response:
        status_code = 200
        finish = "stop"
        def json(self):
            return {"id": "fixture", "choices": [{"message": {"content": self.payload},
                                                   "finish_reason": self.finish}]}

    class LocalClient:
        async def post(self, url, json):
            assert "English" in json["messages"][0]["content"]
            return self.response

    client = provider.Provider.__new__(provider.Provider)
    client.url, client.model, client.client = "", "fixture", LocalClient()
    client.client.response = Response()
    for phrase, valid in [("Direct sight", True), (chr(0x4e2d), False)]:
        client.client.response.payload = json.dumps(dict(request, reason=phrase))
        result = asyncio.run(client.ask(0, "Closed Tokyo simulation.", []))
        assert result["ok"] is valid
        assert result["usage"] == {}
        if not valid:
            assert not result["text"] and result["error"] == "invalid_english_contract"
    client.client.response.payload = json.dumps(request)
    client.client.response.finish = "length"
    result = asyncio.run(client.ask(0, "Closed Tokyo simulation.", []))
    assert not result["ok"] and not result["text"] and result["error"] == "incomplete_response"

    # A valid handover at five seconds, an interrupted exposure and a distance gap.
    for mode in ("handover", "blind", "gap"):
        ref = Discovery()
        pos = np.zeros((64, 3))
        pos[:16, 0] = 20
        pos[0, 0], pos[1, 0] = 4, -4
        for k in range(21):
            mask = np.zeros((128, 2, 2), np.uint8)
            if mode != "blind" or k != 10:
                mask[0 if k < 10 else 3, 0, 0] = 17
            if k:
                ref.step(pos, pos + np.eye(64, 3, -16) * 20 if mode == "gap" and k == 10 else pos)
            found = ref.sample(k * .25, pos, mask)
            assert bool(found) == (mode == "handover" and k == 20)


def check_identity():
    """One moving vehicle, a track split and a final step without a match."""
    from score_ground import aggregate, digest
    frames, events = {}, []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        (folder / "images").mkdir()
        for k, track in enumerate((10, 10, 11, None)):
            t, frame = k / 4, f"fixture-{k}"
            # The scorer verifies bytes. This fixture exercises association only.
            raw = frame.encode("ascii")
            (folder / "images" / (frame + ".jpg")).write_bytes(raw)
            pos = [t * 2, 0, 0]
            vehicle = dict(id=1, moving=True, xyz=pos, vel=[2, 0, 0], code=5)
            frames[frame] = dict(t=t, i=0, objects=[vehicle], matches=[1] if track else [],
                                 pixels={"1": 8} if track else {}, rgb_sha256=digest(raw), depth_sha256="fixture")
            view = dict(i=0, frame=frame, items=[dict(j=0)] if track else [], sha=digest(raw), depth_sha="fixture")
            report = dict(track=track, i=0, j=0, frame=frame, xyz=pos, vel=[2, 0, 0],
                          code=5, moving=True, n=2, q=.8, strong=1)
            events.append(dict(t=t, views=[view], actions=[], announced=[track] if track else [],
                               reports=[report] if track else []))
        (folder / "events.jsonl").write_text("".join(json.dumps(e)+"\n" for e in events), encoding="ascii")
        score = aggregate(folder, dict(frames=frames), "online", dict(seconds=1, count=1, filter=[]))
        assert score["motion_truth_steps"] == 4 and score["motion_pred_steps"] == 3
        assert score["motion_recall"] == .75 and score["id_switches"] == 1
        assert score["idtp"] == 2 and score["idf1"] == round(4/7, 5)


def air(settings):
    import fly
    import world
    import roles
    import provider
    import focus3_sight
    import focus3_local as local
    from focus3_fly import Search, Dispersion
    from volume import filtered

    class Flat(world.Terrain):
        def __init__(self):
            self.raw = np.broadcast_to(np.float32(0), (3400, 3400))
            self.hi = self.h = self.braking_height = self.raw

    original = world.Terrain
    try:
        world.Terrain = Flat
        w = world.World(settings)
    finally:
        world.Terrain = original
    fly.Orange3, fly.Blue3 = Search, local.LocalAvoid
    fly.cache_peers, fly.SpacingRoute = local.peers, Dispersion
    roles.screened = local.screened
    fly.sense = filtered(focus3_sight.sense, settings["bounds"], [])
    fly.prime(w)
    prompts, tools = [], []
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp)
        ctl = fly.Controller(log, settings, w)
        try:
            history = [w.pos]
            for k in range(4):
                poses = w.poses()
                views = fly.views(poses, ctl.crew, k)
                # Isolated front-camera paint patches on a flat depth background.
                # These projections test the sensor, not the actual aircraft layout.
                rgb = np.zeros((128, 96, 96, 3), np.uint8)
                depth = np.full((128, 96, 96), 8000, np.uint16)
                for m, color in [(0, (225, 189, 16)), (32, (16, 65, 215))]:
                    depth[m, 47:50, 47:50] = 700
                    rgb[m, 47:50, 47:50] = color
                obs = fly.analyze(views, rgb, depth)
                masks = np.zeros((128, 1, 1), np.uint8)
                cmds, _ = ctl.process(k, poses, history, obs, rgb, masks, k == 3)
                if not k:
                    for i in (0, 16):
                        a = ctl.crew[i]
                        prompt = a.question()
                        assert prompt.startswith("Closed Tokyo simulation.") and a.active
                        prompts.append(prompt)
                        skill, tool = ("watch", "query_threat") if i else ("reacquire", "query_track")
                        reply = json.dumps(dict(skill=skill, tool=tool, radio="query", turn=0,
                                                focus=a.active[0], reason="Need another view"))
                        assert provider.checked(reply, True)
                        plan = a.parse(reply, a.active)
                        tools.append(a.accept("fixture-" + str(i), plan, 0.))
                        ctl.radio.log("tools", tools[-1])
                history = [w.pos]
                for _ in range(5):
                    w.step(cmds)
                    history.append(w.pos)
        finally:
            ctl.radio.close()
        messages = [json.loads(line) for line in (log / "wire.jsonl").read_bytes().splitlines()]
        samples = {}
        for m in messages:
            assert all((i < 16) == (m["i"] < 16) for i in m["targets"])
            samples.setdefault(m["kind"], m["text"])
        assert {"query", "report", "alert", "reply"}.issubset(samples)
        assert ctl.crew[1].remote and ctl.crew[17].remote
        assert w.min_sep >= settings["safe"] and w.tick == 20
        return dict(domain="air", inputs="Flat terrain, generated RGB-D patches and scripted replies",
                    aircraft=len(ctl.crew), lenses=len(views), physics_steps=w.tick,
                    packets=dict(ctl.radio.sent), deliveries=dict(ctl.radio.received),
                    details=dict(prompts=prompts, tools=tools, messages=samples,
                                 actions=[cmds[0], cmds[16]]))


def ground(domain):
    from ground.perceive import observe
    from ground.catalog import CUE
    from protocol3 import SinglePilot
    from refinement import packet
    from tracks import routes
    from turn_test import TurnCoast
    from coast import Coast
    import provider
    tracking = domain == "tracking"
    moving = domain != "static"
    pilot = SinglePilot(0, routes(16), tracking)
    ledger = TurnCoast(mode="both") if tracking else Coast()
    actions, trace = [], []
    second = SinglePilot(1, routes(16), tracking)
    reports, received = [], []
    # Metric pinhole projection over a rectangular roof 1.6 m above a flat plane.
    # Use the bundled studio bank to compute a new shortlist on each exposure.
    n = 384
    origin = pilot.home
    M = np.array([[1, 0, 0, origin[0]], [0, 0, 1, origin[1]],
                  [0, -1, 0, origin[2]], [0, 0, 0, 1.]])
    meta = dict(side=n, pose=dict(pos=origin.tolist()), matrix=M.T.tolist(), fov=68.)
    for k in range(12):
        depth = np.full((n, n), 5700, np.uint16)
        x = 244 + (k * 4 if moving else 0)
        depth[185:195, x:x + 23] = 5605
        depth[186:194, x + 5:x + 18] = 5540
        items, _, _ = observe(meta, depth)
        assert len(items) == 1
        key = f"fixture-{k:02d}"
        z = dict(items[0], i=0, j=0, frame=key)
        frame = dict(items=[z], frame=key)
        t = k * .25
        own = pilot.local.update(t, [z])
        if k == 5:
            prompt, opts = pilot.request(frame, own, CUE)
            assert opts and len(opts[0]["top"]) == 3
            skill = "follow" if moving else "verify"
            parsed = dict(key=opts[0]["key"], code=opts[0]["top"][0], skill=skill, why="body shape")
            assert provider.checked(json.dumps(parsed), False)
            q = dict(parsed=parsed, issued_sim=t, options=opts, context={"frame":key}, rid="fixture")
            wrong = dict(q, parsed=dict(parsed, skill="verify" if moving else "follow"))
            pilot.receive_model(wrong, t)
            assert wrong["status"] == "invalid_option"
            pilot.receive_model(q, t)
            assert q["status"] == "applied"
            rgb = cv2.cvtColor(np.where(depth == 5540, 210, np.where(depth == 5605, 140, 40)).astype("uint8"), cv2.COLOR_GRAY2BGR)
            frame["rgb"] = cv2.imencode(".jpg", rgb)[1].tobytes()
            assert packet(frame, opts)[:2] == bytes([255, 216])
        actions.append(pilot.decide(t, []))
        received.append(second.decide(t, reports))
        reports = [dict(t=t, i=0, seq=k+1, at=t+.25, items=own)]
        z.update(local=own[0]["track"], confirmed=0)
        trace.extend(ledger.update(t, [z]))
    assert len({entry["track"] for entry in trace}) == 1
    assert trace[-1]["moving"] == moving and 1 <= trace[-1]["code"] <= 38
    handoffs = [a for a in received if a["source"] is not None]
    assert bool(handoffs) == tracking
    return dict(domain=domain, peer_handoffs=len(handoffs), inputs="Synthetic depth, studio prior and scripted reply",
                frames=len(actions), motion_detected=trace[-1]["moving"], public_id=trace[-1]["track"], class_code=trace[-1]["code"],
                last_action=actions[-1]["act"], details=dict(prompt=prompt, reply=parsed,
                actions=actions, peer_actions=received, last_report=trace[-1]))
