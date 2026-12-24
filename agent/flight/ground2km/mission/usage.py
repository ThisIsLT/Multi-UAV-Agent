"""Aggregate provider-reported usage without exporting prompts or request IDs."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics
import sys

from evaluate import rows


def summarize(attempts, aircraft):
    completed = [a for a in attempts if a["ok"]]
    billed = [a for a in attempts if a.get("usage")]
    assert completed and len(completed) <= len(billed)
    by_aircraft = defaultdict(list)
    for call in completed:
        by_aircraft[call["i"]].append(call["t"])
    gaps = []
    for times in by_aircraft.values():
        times.sort()
        gaps.extend(b - a for a, b in zip(times, times[1:]))
    usages = [a["usage"] for a in completed]
    inputs = [u["prompt_tokens"] for u in usages]
    outputs = [u["completion_tokens"] for u in usages]
    image_tokens = [u.get("prompt_tokens_details", {}).get("image_tokens") for u in usages]
    image_known = all(isinstance(n, int) for n in image_tokens)

    def average(seq):
        return round(statistics.mean(seq), 3) if seq else None

    return dict(
        aircraft=aircraft,
        model=completed[0]["model"],
        attempts=len(attempts),
        applied=len(completed),
        failed_attempts=len(attempts) - len(completed),
        decisions_per_aircraft=round(len(completed) / len(by_aircraft), 3),
        mean_decision_gap_sim_s=average(gaps),
        mean_input_tokens=average(inputs),
        mean_output_tokens=average(outputs),
        mean_image_tokens=average(image_tokens) if image_known else None,
        image_percent_of_input=round(100 * sum(image_tokens) / sum(inputs), 3) if image_known else None,
        mean_wall_latency_s=average([r["latency_s"] for r in completed]),
        attempts_with_reported_usage=len(billed),
        returned_input_tokens=sum(a["usage"]["prompt_tokens"] for a in billed),
        returned_output_tokens=sum(a["usage"]["completion_tokens"] for a in billed),
    )


def report(out):
    assert (out / "summary.json").exists()
    receipts = list(rows(out / "receipts.jsonl"))
    applied = list(rows(out / "applied.jsonl"))
    assert {a["ref"] for a in applied} == {r["ref"] for r in receipts if r["ok"]}
    assigned = defaultdict(list)
    for call in receipts:
        assigned[call["i"]].append(call)
    by_aircraft = [summarize(assigned[i], i) for i in sorted(assigned)]
    fleet = summarize(receipts, len(assigned))
    fleet["aircraft_count"] = fleet.pop("aircraft")
    review = out / "review"
    review.mkdir(exist_ok=True)
    with (review / "usage.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(by_aircraft[0]))
        writer.writeheader()
        writer.writerows(by_aircraft)
    (review / "usage.json").write_text(json.dumps(fleet, indent=2), encoding="utf8")
    print(fleet)


if __name__ == "__main__":
    report(Path(sys.argv[1]))
