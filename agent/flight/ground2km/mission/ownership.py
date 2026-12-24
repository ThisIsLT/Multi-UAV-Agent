"""Independent post-flight review of owner claims against physical actors."""
from collections import defaultdict
import math

import numpy as np
from scipy.spatial import cKDTree


def owners(planes, actors, positions):
    """Associate every focused camera independently to expose double claims.

    Detection absence is a gap, even if another aircraft supplies a shared
    update. Predicted-only claims have no bearing on verified following.
    """
    by_kind = {}
    for kind in ("vehicle", "person"):
        indexes = np.array([i for i, a in enumerate(actors) if a["kind"] == kind])
        by_kind[kind] = (indexes, cKDTree(positions[indexes][:, [0, 2]]))
    claims = []
    actual = defaultdict(list)
    expected = defaultdict(list)
    for p in planes:
        if p["track"] is None:
            continue
        item = dict(
            i=p["i"],
            track=p["track"],
            skill=p["skill"],
            id=None,
            visible=False,
            lock_class=None,
            slant_m=None,
            source="prediction",
            predicted_id=None,
        )
        claims.append(item)
        seen = next((o for o in p["observations"] if o["track"] == p["track"]), None)
        if seen is not None:
            a, tree = by_kind[seen["kind"]]
            xy = np.array(seen["pos"])[[0, 2]]
            distance, k = tree.query(xy)
            if distance <= (1.0 if seen["kind"] == "person" else 3.0):
                j = int(a[k])
                obj = actors[j]
                item.update(
                    id=obj["id"],
                    visible=True,
                    slant_m=round(math.dist(p["pos"], positions[j, :3]), 3),
                    lock_class=seen["key"],
                    source="detection",
                    target=obj["target"],
                    error_m=round(float(distance), 4),
                    label=obj["label"],
                )
                actual[j].append(item)
                expected[j].append(item)
                item["predicted_id"] = item["id"]
                continue
        if p["focus"] is not None:
            xy = np.array(p["focus"])[[0, 2]]
            nearest = []
            for kind, (a, tree) in by_kind.items():
                distance, k = tree.query(xy)
                if distance <= (1.0 if kind == "person" else 3.0):
                    nearest.append((distance, int(a[k])))
            if nearest:
                distance, j = min(nearest)
                item["predicted_id"] = actors[j]["id"]
                expected[j].append(item)
    duplicates = {j: entries for j, entries in actual.items() if len(entries) > 1}
    conflicts = {j: entries for j, entries in expected.items() if len(entries) > 1}
    return claims, actual, duplicates, conflicts


def aggregate(records):
    records = sorted(records, key=lambda entry: entry["start"])
    report = dict(
        same_aircraft_same_track=True,
        track_resets=0,
        stints=0,
        owner_changes=0,
        owners=[],
        broken_windows_under_5s=0,
    )
    for k, episode in enumerate(records):
        if k:
            before = records[k - 1]
            report["owner_changes"] += int(before["i"] != episode["i"])
            report["track_resets"] += int(before["track"] != episode["track"])
        report["stints"] += 1
        if episode["i"] not in report["owners"]:
            report["owners"].append(episode["i"])
        if episode["end"] - episode["start"] < 5.0:
            report["broken_windows_under_5s"] += 1
    return report
