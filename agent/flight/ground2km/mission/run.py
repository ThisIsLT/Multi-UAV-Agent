"""2 km urban ground missions. Start from a fresh output directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import time
import zstandard as zstd

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from world import Map
from vision import detect, REQUESTED
from coordination import Pilot, Contacts, move, offers, horiz
from planner import Planner, MODEL, pack

cv2.setNumThreads(1)


def process(out, k, frame, bgr, depth, quality):
    name = f"frames/t{k:04d}/u{frame['i']:03d}"
    frame["jpeg"] = name + ".jpg"
    frame["depth"] = name + ".depth.zst"
    ok, data = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    (out / frame["jpeg"]).write_bytes(data)
    frame["sha256"] = hashlib.sha256(data).hexdigest()
    # Lossless horizontal differences of uint16 centimetres, reset every row.
    delta = np.diff(depth, axis=1, prepend=np.zeros((len(depth), 1), np.uint16))
    data = zstd.ZstdCompressor(level=2).compress(delta.astype("<u2", copy=False))
    (out / frame["depth"]).write_bytes(data)
    frame["depth_sha256"] = hashlib.sha256(data).hexdigest()
    frame["observations"] = detect(frame, bgr, depth)
    return frame


def commit(planes, frames, book, t, planner, ask, log):
    updated = book.update(t, frames)
    if book.moving:
        for p, frame in zip(planes, frames):
            q = p.target
            if not q:
                continue
            if q.last == t:
                frame["focus"] = q.pos.tolist()
            if q.last == t and p.i in q.seen:
                frame["box"] = q.seen[p.i]["box"]
                p.skill = (
                    "follow" if horiz(p.pos, q.pos) < 14 and p.pos[1] - q.pos[1] < 48 else "approach"
                )
            elif t - q.last >= 0.8:
                p.skill = "reacquire"
            if t - q.last > 2.8 or (q.key not in REQUESTED and q.hits >= 5 and q.confidence >= 0.68):
                log.write(
                    pack(dict(t=t, i=p.i, event="release", reason="lost or reclassified", track=q.index))
                    + "\n"
                )
                p.release()
    picks = offers(planes, updated, t, initial=t == 0) if book.moving else {}
    decisions = planner.decide(planes, frames, picks, t) if planner and ask else {}
    for p in planes:
        offer = picks.get(p.i)
        decision = decisions.get(p.i)
        if decision:
            p.plan(decision, t)
            if decision["action"] == "release" and p.target:
                log.write(
                    pack(dict(t=t, i=p.i, event="release", reason="pilot", track=p.target.index)) + "\n"
                )
                p.release()
        if offer:
            allowed = (decision and decision["action"] == "accept") or (
                not decision and (p.active_decision or planner is None)
            )
            if allowed:
                p.accept(offer, t)
            log.write(
                pack(
                    dict(
                        t=t,
                        i=p.i,
                        event="claim" if allowed else "decline",
                        track=offer.index,
                        key=offer.key,
                        source=offer.proof[0],
                        proposal=offer.payload(),
                        decision=p.active_decision,
                    )
                )
                + "\n"
            )
        frame = frames[p.i]
        frame["next_skill"] = p.skill
        frame["next_track"] = p.target.index if p.target else None
        frame["control"] = p.active_decision
        if decision:
            planner.applied.write(
                pack(
                    dict(
                        i=p.i,
                        t=t,
                        **decision,
                        skill=p.skill,
                        next_track=frame["next_track"],
                        corner_xz=p.route[p.index][0::2].tolist(),
                    )
                )
                + "\n"
            )
    if planner:
        planner.applied.flush()
        if any(not p.calls for p in planes):
            raise RuntimeError("Missing initial pilot decision. See redacted receipts.")
    owners = [p.target.index for p in planes if p.target]
    assert len(owners) == len(set(owners))
    return updated


def run(settings, key_loader):
    from world import World

    moving = settings.case == "moving"
    survey = Map()
    out = Path(settings.out)
    out.mkdir(parents=True, exist_ok=False)
    for folder in ("frames", "requests", "evaluation"):
        (out / folder).mkdir()
    count = settings.limit or (128 if moving else 64)
    duration = settings.duration or (60.0 if moving else 48.0)
    hz = settings.hz
    dt = 1.0 / hz
    if moving and duration > 60:
        raise ValueError("Moving world has 60 seconds of audited routes")
    planes = [Pilot(i, moving, survey) for i in range(count)]
    book = Contacts(moving)
    frames_total = round(duration * hz) + 1
    config = dict(
        case=settings.case,
        count=count,
        duration_s=duration,
        hz=hz,
        side=settings.side,
        quality=settings.quality,
        max_frames=frames_total,
        decision_period_s=settings.period,
        requested_classes=list(REQUESTED) if moving else "all",
        planner="sensor check" if settings.sensor_check else MODEL,
        axes="east x, elevation y, south z, metres",
        bounds=[-500, -700, 1500, 1300],
    )
    (out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf8")
    print("Starting", config)
    start = time.monotonic()
    world = World(settings.case, side=settings.side, include_ids=False)
    print("World ready", round(time.monotonic() - start, 3))
    planner = None
    try:
        if not settings.sensor_check:
            planner = Planner(out, settings.clients, key_loader() if key_loader else None)
        with ThreadPoolExecutor(max_workers=settings.workers) as pool, (out / "frames.jsonl").open(
            "x", encoding="utf8"
        ) as record, (out / "communication.jsonl").open("x", encoding="utf8") as comm, (
            out / "evaluation/poses.jsonl"
        ).open(
            "x", encoding="utf8"
        ) as truth:
            for k in range(frames_total):
                t = round(k * dt, 5)
                world.begin(t)
                # The evaluation stream is write-only for the duration of flight.
                truth.write(pack(dict(t=t, poses=np.asarray(world.poses).round(5).tolist())) + "\n")
                (out / f"frames/t{k:04d}").mkdir()
                captures = []
                before = time.monotonic()
                for p in planes:
                    camera = p.camera(t)
                    bgr, depth, identity = world.camera({a: camera[a] for a in ("pos", "aim", "fov")})
                    assert identity is None
                    captures.append(pool.submit(process, out, k, camera, bgr, depth, settings.quality))
                    if len(captures) > 2 * settings.workers:
                        captures[-2 * settings.workers - 1].result()
                frames = [job.result() for job in captures]
                if moving:
                    # The moving task follows street-level routes. Reject roof
                    # fixtures using only the public, actor-free terrain survey.
                    for frame in frames:
                        floor_rejections = []
                        reports = []
                        for o in frame["observations"]:
                            x, y, z = o["pos"]
                            terrain = survey.terrain[min(1999, int(z + 700)), min(1999, int(x + 500))]
                            if abs(y - float(terrain)) > 0.65:
                                floor_rejections.append(o)
                            else:
                                reports.append(o)
                        frame["observations"] = reports
                        frame["off_grade"] = floor_rejections
                sensing = time.monotonic() - before
                ask = k % round(hz * settings.period) == 0 and (duration - t > dt or k == 0)
                updated = commit(planes, frames, book, t, planner, ask, comm)
                if k + 1 < frames_total:
                    move(planes, t, dt)
                record.write(
                    pack(
                        dict(
                            t=t,
                            planes=frames,
                            sensing_wall_s=round(sensing, 4),
                            elapsed_wall_s=round(time.monotonic() - start, 4),
                        )
                    )
                    + "\n"
                )
                record.flush()
                comm.flush()
                truth.flush()
                if k % 5 == 0 or k + 1 == frames_total:
                    print(
                        k,
                        "/",
                        frames_total,
                        "s",
                        t,
                        "wall",
                        round(time.monotonic() - start, 1),
                        "sense",
                        round(sensing, 2),
                        "reports",
                        sum(len(f["observations"]) for f in frames),
                        "tracks",
                        len(updated),
                        "assigned",
                        sum(p.target is not None for p in planes),
                        "following",
                        sum(p.skill == "follow" for p in planes),
                    )
        with (out / "tracks.jsonl").open("x", encoding="utf8") as log:
            for track in book.tracks.values():
                log.write(pack(track.payload()) + "\n")

        def native(obj):
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            if isinstance(obj, np.generic):
                return obj.item()
            raise TypeError(type(obj).__name__)

        (out / "evaluation/actors.json").write_text(
            json.dumps(world.actors, default=native), encoding="utf8"
        )
    finally:
        if planner:
            planner.close()
        world.close()
    from evaluate import score

    score(out)


def main(key_loader=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", choices=("static", "moving"))
    ap.add_argument("out")
    ap.add_argument("--hz", type=float, default=2.5)
    ap.add_argument("--duration", type=float)
    ap.add_argument("--side", type=int, default=1536)
    ap.add_argument("--quality", type=int, default=96)
    ap.add_argument("--limit", type=int, help="Use a subset for a smoke check.")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--clients", type=int, default=12)
    ap.add_argument("--period", type=float, default=20)
    ap.add_argument("--sensor-check", action="store_true", help="Diagnostic only. Skip all API calls.")
    run(ap.parse_args(), key_loader)


if __name__ == "__main__":
    main()
