"""Offline one-to-one audit. Run only after the complete flight log is closed."""
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import statistics
import sys

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import pdist

from ownership import owners, aggregate


def pack(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False)


def rows(path):
    with path.open(encoding="utf8") as source:
        for line in source:
            yield json.loads(line)


def align(observations, positions, actors):
    """Resolve spatial duplicates without referring to the fine category."""
    if not observations:
        return {}, []
    xyz = np.asarray([o["pos"] for o in observations])
    tree = cKDTree(positions[:, [0, 2]])
    edges = []
    for k, indexes in enumerate(tree.query_ball_point(xyz[:, [0, 2]], 3.0)):
        for j in indexes:
            if actors[j]["kind"] != observations[k]["kind"]:
                continue
            d = math.hypot(xyz[k, 0] - positions[j, 0], xyz[k, 2] - positions[j, 2])
            if actors[j]["kind"] == "person" and d > 1.0:
                continue
            edges.append((d, k, j))
    matches = {}
    assigned = set()
    for d, k, j in sorted(edges):
        if j in matches or k in assigned:
            continue
        assigned.add(k)
        matches[j] = (observations[k], d)
    return matches, [o for k, o in enumerate(observations) if k not in assigned]


def qwen_audit(out, count):
    if not (out / "receipts.jsonl").exists():
        return {}
    receipts = list(rows(out / "receipts.jsonl"))
    valid = {r["ref"]: r for r in receipts if r["ok"]}
    applied = list(rows(out / "applied.jsonl"))
    assert {r["ref"] for r in applied} == set(valid)
    pilots = {r["i"] for r in applied}
    assert pilots == set(range(count))
    stats = [r["usage"] for r in receipts if "usage" in r]
    images = [r.get("prompt_tokens_details", {}).get("image_tokens") for r in stats]
    tokens = {
        f: sum(v[f] for v in stats) for f in ["prompt_tokens", "completion_tokens", "total_tokens"]
    }
    return dict(
        aircraft=len(pilots),
        applied=len(applied),
        attempts=len(receipts),
        unique_provider_ids=len({r["id"] for r in valid.values()}),
        per_call={name: round(value / len(stats), 2) for name, value in tokens.items()},
        image_tokens_mean=round(statistics.mean(images), 2)
        if all(isinstance(x, int) for x in images)
        else None,
        total=tokens,
        latency_mean_s=round(statistics.mean(r["latency_s"] for r in valid.values()), 3),
    )


def score(out):
    evaluation = out / "evaluation"
    actors = json.loads((evaluation / "actors.json").read_text(encoding="utf8"))
    config = json.loads((out / "config.json").read_text(encoding="utf8"))
    moving = config["case"] == "moving"
    targets = {j for j, a in enumerate(actors) if a["target"]}
    dt = 1 / config["hz"]
    fieldnames = (
        "id",
        "kind",
        "label",
        "first_seen_s",
        "first_correct_s",
        "first_approach_s",
        "first_follow_s",
        "best_aircraft",
        "best_track",
        "best_start_s",
        "best_end_s",
        "best_continuous_s",
        "best_range_m",
        "last_label",
        "last_error_m",
        "qualified",
    )
    per = {
        j: dict(
            id=actors[j]["id"],
            kind=actors[j]["kind"],
            label=actors[j]["label"],
            best_continuous_s=0.0,
            qualified=False,
        )
        for j in sorted(targets)
    }
    sessions = []
    active = {}
    false_positives, wrong_locks, confirmed_frames = 0, 0, 0
    collisions = Counter()
    conflict_targets = set()
    seen_frames = 0
    closest = 1e6
    total_reports = 0
    positions = None
    tracks_by_id = {}
    with (evaluation / "frames.jsonl").open("w", encoding="utf8") as audit, (
        evaluation / "ownership.jsonl"
    ).open("w", encoding="utf8") as ownership:
        for stream, truth in zip(
            rows(out / "frames.jsonl"), rows(evaluation / "poses.jsonl"), strict=True
        ):
            t = stream["t"]
            assert truth["t"] == t
            positions = np.asarray(truth["poses"])
            seen_frames += 1
            planes = stream["planes"]
            d = pdist(np.array([p["pos"] for p in planes]))
            if d.size:
                closest = min(closest, float(d.min()))
            focused = {p["track"]: p for p in planes if p["track"] is not None and p["box"]}
            if moving:
                claims, real, duplicates, predicted = owners(planes, actors, positions)
                collisions["double_visible_target_frames"] += len(duplicates)
                collisions["double_claim_target_frames_including_predictions"] += len(predicted)
                collisions["double_follow_target_frames"] += sum(
                    sum(r["skill"] == "follow" for r in entries) >= 2 for entries in duplicates.values()
                )
                conflict_targets.update(actors[j]["id"] for j in duplicates)
                ownership.write(
                    pack(
                        dict(
                            t=t,
                            claims=claims,
                            simultaneous=[actors[j]["id"] for j in duplicates],
                            possible_overlap=[actors[j]["id"] for j in predicted],
                        )
                    )
                    + "\n"
                )
            reports = {}
            for p in planes:
                total_reports += len(p["observations"])
                for o in p["observations"]:
                    index = o["track"]
                    if index not in reports or reports[index]["confidence"] < o["confidence"]:
                        reports[index] = dict(o, i=p["i"])
            for index, o in reports.items():
                votes = tracks_by_id.setdefault(index, Counter())
                votes[o["key"]] += max(0.08, o["confidence"])
                o["fused"] = votes.most_common(1)[0][0]
            matches, extra = align(list(reports.values()), positions, actors)
            false_positives += len(extra)
            seen_now, right_now, tracked_now = [], [], []
            studying = set()
            for j, (obs, error) in matches.items():
                focused_plane = focused.get(obs["track"])
                if j not in targets:
                    wrong_locks += int(focused_plane is not None)
                    continue
                item = per[j]
                item.setdefault("first_seen_s", t)
                item["last_label"] = obs["fused"]
                item["last_error_m"] = round(error, 4)
                seen_now.append(item["id"])
                if item["label"] != obs["fused"]:
                    wrong_locks += int(focused_plane is not None)
                    continue
                item.setdefault("first_correct_s", t)
                right_now.append(item["id"])
                if focused_plane is None:
                    continue
                independent = real.get(j, [])
                if len(independent) != 1 or independent[0]["i"] != focused_plane["i"]:
                    continue
                item.setdefault("first_approach_s", t)
                slant = math.dist(focused_plane["pos"], positions[j, :3])
                item["best_range_m"] = min(item.get("best_range_m", 1e6), round(slant, 3))
                if slant > 50.0 or focused_plane["skill"] != "follow":
                    continue
                item.setdefault("first_follow_s", t)
                i = focused_plane["i"]
                key = (j, i, obs["track"])
                studying.add(key)
                confirmed_frames += 1
                tracked_now.append([item["id"], i, obs["track"], round(slant, 3)])
                if key not in active:
                    active[key] = dict(
                        id=item["id"],
                        kind=item["kind"],
                        label=item["label"],
                        i=i,
                        track=obs["track"],
                        start=t,
                        end=t,
                        samples=0,
                    )
                evidence = active[key]
                evidence["end"] = t
                evidence["samples"] += 1
                length = round(t - evidence["start"], 4)
                if length >= item["best_continuous_s"]:
                    item.update(
                        best_continuous_s=length,
                        best_start_s=evidence["start"],
                        best_end_s=t,
                        best_aircraft=i,
                        best_track=obs["track"],
                        qualified=length >= 5.0,
                    )
            for key in list(active):
                if key not in studying:
                    sessions.append(active.pop(key))
            audit.write(
                pack(
                    dict(
                        t=t,
                        seen=seen_now,
                        correct=right_now,
                        following=tracked_now,
                        seen_cumulative=sum("first_seen_s" in a for a in per.values()),
                        correct_cumulative=sum("first_correct_s" in a for a in per.values()),
                        followed_cumulative=sum(a["qualified"] for a in per.values()),
                    )
                )
                + "\n"
            )
    sessions.extend(active.values())
    assert seen_frames == config["max_frames"]
    if not moving:
        tracks = [r for r in rows(out / "tracks.jsonl") if r["hits"] >= 2]
        final, extra = align(tracks, positions, actors)
        for j, r in per.items():
            if j in final:
                pred, error = final[j]
                r.update(
                    qualified=pred["key"] == r["label"],
                    last_label=pred["key"],
                    last_error_m=round(error, 4),
                    best_track=pred["track"],
                )
            else:
                r.update(last_label="", last_error_m="")
        with (evaluation / "unmatched.jsonl").open("w", encoding="utf8") as file:
            for o in extra:
                file.write(pack(o) + "\n")
    else:
        sessions.sort(key=lambda row: row["start"] - row["end"])
        histories = defaultdict(list)
        for episode in sessions:
            histories[episode["id"]].append(episode)
            assert abs((episode["samples"] - 1) * dt - (episode["end"] - episode["start"])) < 1e-4
        histories = {item["id"]: aggregate(histories[item["id"]]) for item in per.values()}
        (evaluation / "handoffs.json").write_text(json.dumps(histories, indent=2), encoding="utf8")
        with (evaluation / "episodes.jsonl").open("w", encoding="utf8") as file:
            for episode in sessions:
                file.write(pack(episode) + "\n")
    with (evaluation / "targets.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(per.values())
    summary = dict(
        config,
        captured_frames=seen_frames * config["count"],
        min_aircraft_clearance_m=round(closest, 3),
        reports=total_reports,
        unmatched_observation_tracks=false_positives,
        qwen=qwen_audit(out, config["count"]),
        elapsed_wall_s=stream["elapsed_wall_s"],
    )
    if moving:
        summary.update(
            wrong_lock_frames=wrong_locks,
            confirmed_follow_frames=confirmed_frames,
            **collisions,
            conflicting_actor_ids=sorted(conflict_targets),
            actor_owner_changes=sum(h["owner_changes"] for h in histories.values()),
            success="one aircraft and one visual track observed continuously for >=5 s at <=50 m slant, correct fused class"
        )
    else:
        summary.update(
            unmatched_final_tracks=len(extra),
            success="two or more exposures, correct fused class and horizontal error <=3 m vehicle / <=1 m person",
        )
    for kind in ("person", "vehicle"):
        group = [r for r in per.values() if r["kind"] == kind]
        summary[kind] = dict(
            requested=len(group),
            seen=sum("first_seen_s" in r for r in group),
            correct_ever=sum("first_correct_s" in r for r in group),
            qualified=sum(r["qualified"] for r in group),
        )
        if moving:
            summary[kind].update(
                approached=sum("first_approach_s" in r for r in group),
                followed=sum("first_follow_s" in r for r in group),
            )
        else:
            summary[kind].update(localized=sum(bool(r["last_label"]) for r in group))
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print("Final", pack(summary))


if __name__ == "__main__":
    score(Path(sys.argv[1]))
