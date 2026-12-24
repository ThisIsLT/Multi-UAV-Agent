"""Fixed-report diagnostic for the street layer. Never rewrites mission metrics."""
from collections import Counter
import json
from pathlib import Path
import sys

import cv2
import numpy as np

from evaluate import align, rows

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from world import Map


def compare(out):
    config = json.loads((out / "config.json").read_text(encoding="utf8"))
    assert config["case"] == "static" and (out / "summary.json").exists()
    survey = Map()
    tracks = [q for q in rows(out / "tracks.jsonl") if q["hits"] >= 2]
    # Frozen physical priors. Neither actor metadata nor reference poses enter
    # this filter. A 3 m dilation allows for map rasterization and body extent.
    streets = cv2.dilate(
        (survey.road | survey.walk).astype(np.uint8),
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
    )
    grade, road = [], []
    for q in tracks:
        x, y, z = q["pos"]
        j, i = min(1999, int(z + 700)), min(1999, int(x + 500))
        if abs(float(survey.terrain[j, i]) - y) <= 0.65:
            grade.append(q)
            if streets[j, i]:
                road.append(q)
    # All three track sets are fixed before loading scoring data.
    truth = out / "evaluation"
    actors = json.loads((truth / "actors.json").read_text(encoding="utf8"))
    positions = np.array(next(rows(truth / "poses.jsonl"))["poses"])

    def report(observations):
        matched, extra = align(observations, positions, actors)
        return dict(
            reported=len(observations),
            localized=Counter(actors[j]["kind"] for j in matched),
            joint=Counter(
                actors[j]["kind"] for j, (o, _) in matched.items() if o["key"] == actors[j]["label"]
            ),
            unmatched=Counter(q["kind"] for q in extra),
        )

    result = dict(
        type="offline fixed-report filter",
        original=report(tracks),
        max_ground_residual_065m=report(grade),
        plus_street_proximity_3m=report(road),
    )
    review = out / "review"
    review.mkdir(exist_ok=True)
    (review / "survey.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
