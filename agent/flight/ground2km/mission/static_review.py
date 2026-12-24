"""Decompose extra static tracks without changing the original flight or score.

Use --render to audit the final source components against post-flight instance
masks. The rendering pass is isolated from the agent and requires a closed run.
"""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.spatial import cKDTree

from audit import read_depth
from evaluate import rows

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
cv2.setNumThreads(1)


def regions(camera, depth_cm):
    """Recover the exact raised components for this static nadir camera."""
    n = len(depth_cm)
    assert camera["pos"][::2] == camera["aim"][::2]
    pixel = 2 * np.tan(np.deg2rad(camera["fov"]) / 2) / n
    depth = depth_cm.astype(np.float32) * 0.01
    y = np.float32(camera["pos"][1]) - depth
    y[depth_cm == 0] = 10000
    coarse = cv2.resize(y, (n // 4, n // 4), interpolation=cv2.INTER_NEAREST)
    gsd = max(0.007, pixel * float(np.median(depth[::32, ::32])))
    w = max(3, int(4.5 / gsd / 4) | 1)
    floor = cv2.erode(coarse, np.ones((w, w), np.uint8))
    relief = y - cv2.resize(floor, (n, n), interpolation=cv2.INTER_NEAREST)
    mask = cv2.bitwise_and(cv2.inRange(relief, 0.46, 5.4), cv2.inRange(y, -7.0, 15.0))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    return labels, {(x, y, x + w, y + h): k for k, (x, y, w, h, _) in enumerate(stats) if k > 0}


def review(out, render):
    out = out.resolve()
    config = json.loads((out / "config.json").read_text(encoding="utf8"))
    assert config["case"] == "static" and (out / "summary.json").exists()
    result = out / "review"
    result.mkdir(exist_ok=True)
    truth = out / "evaluation"
    actors = json.loads((truth / "actors.json").read_text(encoding="utf8"))
    pose = np.array(next(rows(truth / "poses.jsonl"))["poses"])
    extras = {q["track"]: q for q in rows(truth / "unmatched.jsonl")}
    trees = {}
    for kind in ("vehicle", "person"):
        a = np.array([j for j, r in enumerate(actors) if r["kind"] == kind])
        trees[kind] = (a, cKDTree(pose[a][:, [0, 2]]))
    indexed = {}
    with (truth / "targets.csv").open(encoding="utf8") as source:
        matched = {int(row["id"]) for row in csv.DictReader(source) if row["best_track"]}
    for i, q in extras.items():
        a, tree = trees[q["kind"]]
        distance, k = tree.query(q["pos"][::2])
        j = int(a[k])
        near = actors[j]["id"]
        within = distance <= (1 if q["kind"] == "person" else 3)
        assert not within or near in matched
        indexed[i] = dict(
            track=i,
            kind=q["kind"],
            key=q["key"],
            hits=q["hits"],
            last=q["last"],
            nearest_same_kind=near,
            distance_m=round(float(distance), 4),
            same_kind_gate="duplicate" if within else "outside gate",
        )

    def save(name):
        with (result / (name + ".csv")).open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(next(iter(indexed.values())).keys()))
            writer.writeheader()
            writer.writerows(indexed.values())

    save("static_extra_spatial")
    report = dict(
        extra=len(indexed),
        spatial_counts=Counter(r["same_kind_gate"] for r in indexed.values()),
        spatial_by_kind={
            kind: Counter(r["same_kind_gate"] for r in indexed.values() if r["kind"] == kind)
            for kind in ("vehicle", "person")
        },
    )
    print(report)
    (result / "spatial.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    if not render:
        return
    from world import World

    # Multiple cameras can contribute to the final state. Audit the source
    # whose measured centre is closest to the reported mean, one per track.
    sources = {}
    for row in rows(out / "frames.jsonl"):
        for frame in row["planes"]:
            for o in frame["observations"]:
                i = o["track"]
                if i not in extras or extras[i]["last"] != row["t"]:
                    continue
                error = np.linalg.norm(np.array(o["pos"]) - extras[i]["pos"])
                if i not in sources or error < sources[i][0]:
                    sources[i] = (error, frame, o)
    assert set(sources) == set(extras)
    grouped = defaultdict(list)
    for i, (_, frame, o) in sources.items():
        grouped[frame["jpeg"]].append((i, frame, o))
    scene = World("static", side=config["side"], include_ids=True)
    try:
        scene.begin(0.0)
        for n, (path, group) in enumerate(sorted(grouped.items())):
            frame = group[0][1]
            rgb, depth, mask = scene.camera({k: frame[k] for k in ("pos", "aim", "fov")})
            depth_data = (out / frame["depth"]).read_bytes()
            assert sha256(depth_data).hexdigest() == frame["depth_sha256"]
            original = read_depth(depth_data, config["side"])
            color = cv2.imencode(".jpg", rgb, [cv2.IMWRITE_JPEG_QUALITY, config["quality"]])[1]
            same_image = sha256(color).hexdigest() == frame["sha256"]
            same_depth = bool(np.array_equal(depth, original))
            labels, lookup = regions(frame, original)
            for i, _, o in group:
                left, top, right, bottom = o["box"]
                key = lookup[tuple(o["box"])]
                region = np.s_[top:bottom, left:right]
                sample = labels[region] == key
                ids = mask[region][sample]
                votes = Counter(int(k) for k in ids if k)
                actor_id = votes.most_common(1)[0][0] if votes else 0
                if not same_depth or not same_image:
                    source = "unverified replay"
                elif not actor_id:
                    source = "fixed background"
                elif sum(votes.values()) <= len(ids) * 0.5:
                    source = "mixed background and actor"
                elif actors[actor_id - 1]["kind"] != o["kind"]:
                    source = "different kind"
                elif actor_id in matched:
                    source = "additional part of localized actor"
                else:
                    source = "part of missed actor"
                indexed[i].update(
                    jpeg=path,
                    source=source,
                    actor_id=actor_id,
                    actor_pixels=sum(votes.values()),
                    component_pixels=len(ids),
                    same_image=same_image,
                    same_depth=same_depth,
                )
            if n % 100 == 0:
                print(n, len(grouped))
    finally:
        scene.close()
    save("static_extra_masks")
    report.update(
        replayed_views=len(grouped),
        source_counts=Counter(r["source"] for r in indexed.values()),
        source_by_kind={
            kind: Counter(r["source"] for r in indexed.values() if r["kind"] == kind)
            for kind in ("vehicle", "person")
        },
        exact_image_tracks=sum(r["same_image"] for r in indexed.values()),
        exact_depth_tracks=sum(r["same_depth"] for r in indexed.values()),
    )
    (result / "masks.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(report)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    review(args.out, args.render)
