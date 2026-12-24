"""Find representative aircraft and uninterrupted follow segments for inspection."""
from collections import defaultdict
import json
from pathlib import Path
import sys

from evaluate import rows


def rank(out):
    summary = json.loads((out / "summary.json").read_text(encoding="utf8"))
    stats = defaultdict(
        lambda: dict(views=0, contacts=set(), vehicles=set(), people=set(), labels=set())
    )
    close = defaultdict(list)
    end = out / "evaluation"
    for row in rows(out / "frames.jsonl"):
        for p in row["planes"]:
            s = stats[p["i"]]
            s["views"] += 1
            for o in p["observations"]:
                s["contacts"].add(o["track"])
                key = "vehicles" if o["kind"] == "vehicle" else "people"
                s[key].add(o["track"])
                s["labels"].add(o["key"])
            if p["box"] and p["skill"] == "follow":
                left, top, right, bottom = p["box"]
                close[p["i"], p["track"]].append((row["t"], max(right - left, bottom - top)))
    choices = []
    if summary["case"] == "static":
        for i, s in stats.items():
            candidate = dict(i=i, views=s["views"])
            for field in ("contacts", "vehicles", "people", "labels"):
                candidate[field] = len(s[field])
            candidate["diversity"] = candidate["labels"] + min(
                candidate["vehicles"], candidate["people"]
            )
            choices.append(candidate)
        choices.sort(key=lambda r: -r["diversity"])
    else:
        for episode in rows(end / "episodes.jsonl"):
            if episode["end"] - episode["start"] < 5:
                continue
            widths = [
                w
                for t, w in close[episode["i"], episode["track"]]
                if episode["start"] <= t <= episode["end"]
            ]
            assert len(widths) == episode["samples"]
            episode.update(median_span_px=sorted(widths)[len(widths) // 2], min_span_px=min(widths))
            choices.append(episode)
        choices.sort(key=lambda e: -(e["end"] - e["start"]) * min(1.0, e["median_span_px"] / 80))
    (end / "highlights.json").write_text(json.dumps(choices, indent=2), encoding="utf8")
    if summary["case"] == "moving":
        seen = set()
        for e in choices:
            if e["label"] not in seen:
                print(e)
                seen.add(e["label"])
    else:
        print(choices[:6])


if __name__ == "__main__":
    rank(Path(sys.argv[1]))
