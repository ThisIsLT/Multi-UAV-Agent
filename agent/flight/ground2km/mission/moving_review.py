"""Physical-target and owner-frame diagnostics for a completed moving run."""
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import sys

from evaluate import rows


def review(out):
    evaluation = out / "evaluation"
    main = json.loads((out / "summary.json").read_text(encoding="utf8"))
    assert main["case"] == "moving"
    review = out / "review"
    review.mkdir(exist_ok=True)
    by_class = defaultdict(Counter)
    details = []
    with (evaluation / "targets.csv").open(encoding="utf8") as file:
        for row in csv.DictReader(file):
            if row["qualified"] == "True":
                stage = "qualified"
            elif row["first_seen_s"] == "":
                stage = "never localized"
            elif row["first_correct_s"] == "":
                stage = "no correct class"
            elif row["first_approach_s"] == "":
                stage = "no exclusive owner observation"
            elif row["first_follow_s"] == "":
                stage = "no close follow"
            else:
                stage = "interrupted before five seconds"
            by_class[row["label"]][stage] += 1
            details.append(dict(**row, outcome=stage))
    with (review / "outcomes.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    counts = Counter()
    mapped = defaultdict(set)
    history = defaultdict(list)
    all_locks = defaultdict(list)
    for control, check, assess in zip(
        rows(out / "frames.jsonl"),
        rows(evaluation / "ownership.jsonl"),
        rows(evaluation / "frames.jsonl"),
        strict=True,
    ):
        assert control["t"] == check["t"] == assess["t"]
        confirmed = {(a, i, k) for a, i, k, _ in assess["following"]}
        for claim in check["claims"]:
            i = claim["i"]
            k = claim["track"]
            a = claim["id"]
            if a is not None:
                mapped[k].add(a)
            if claim["skill"] != "follow":
                continue
            frame = control["planes"][i]
            if (a, i, k) in confirmed:
                status = "confirmed"
            elif not frame["box"]:
                status = "no owner detection"
            elif not claim["visible"]:
                status = "outside physical gate"
            elif a in check["simultaneous"]:
                status = "duplicate visible owner"
            elif not claim["target"]:
                status = "nonrequested actor"
            elif claim["slant_m"] > 50:
                status = "outside range"
            else:
                status = "class or association rejected"
            counts[status] += 1
            all_locks[k].append(status)
            o = next((v for v in frame["observations"] if v["track"] == k), None)
            if o:
                history[i, k].append((control["t"], o["pos"], status, o["key"]))
    spans = []
    for (i, k), records in sorted(history.items()):
        # Stationarity is a diagnostic of observed positions only. It never
        # changes acceptance, pilot ownership or the recorded flight path.
        dist = [math.dist(records[0][1][::2], v[1][::2]) for v in records]
        groups = Counter(v[2] for v in records)
        spans.append(
            dict(
                i=i,
                track=k,
                first=records[0][0],
                last=records[-1][0],
                visible_samples=len(records),
                confirmed_samples=groups["confirmed"],
                outside_gate_samples=groups["outside physical gate"],
                leading_class=Counter(v[3] for v in records).most_common(1)[0][0],
                max_displacement_m=round(max(dist), 3),
                physical_actors=" ".join(map(str, sorted(mapped[k]))),
            )
        )
    if spans:
        with (review / "follow_tracks.csv").open("w", encoding="utf8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(spans[0]))
            writer.writeheader()
            writer.writerows(spans)
    assert counts["confirmed"] == main["confirmed_follow_frames"]
    result = dict(
        outcomes=by_class,
        follow_aircraft_frames=counts,
        follow_tracks=len(all_locks),
        tracks_without_confirmed_frame=sum("confirmed" not in states for states in all_locks.values()),
        tracks_with_multiple_physical_ids=sorted(k for k, v in mapped.items() if len(v) > 1),
        apparent_stationary_outside_gate=[
            r["track"]
            for r in spans
            if r["last"] - r["first"] >= 5.0
            and r["max_displacement_m"] < 0.5
            and r["outside_gate_samples"] == r["visible_samples"]
        ],
    )
    (review / "follow.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)


if __name__ == "__main__":
    review(Path(sys.argv[1]))
