"""Command line for the English task suite. Defaults to offline execution."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from . import TASKS, prompt_for
    from .model import Qwen
    from .runner import run_episode
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from yard import TASKS, prompt_for
    from yard.model import Qwen
    from yard.runner import run_episode


DEFAULTS = dict(task="all", seed=4721603, mode="tools", reports=True, paced=False, brief_id=None)
MODES = ("tools", "local", "firstword", "plan", "step")


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task", choices=("all", *TASKS))
    p.add_argument("--seed", type=int)
    p.add_argument("--mode", choices=MODES)
    p.add_argument(
        "--brief-id", type=int, choices=range(8), help="Cargo dispatch, indexed from zero"
    )
    p.add_argument(
        "--reports", action=argparse.BooleanOptionalAction, help="Optional radio reports"
    )
    p.add_argument(
        "--paced", action=argparse.BooleanOptionalAction, help="Pace to 0.5 s per round"
    )
    p.add_argument(
        "--prompt", metavar="AGENT", type=int, help="Print a round-zero model prompt and exit"
    )
    p.add_argument("--config", type=Path, help="Read JSON defaults before applying CLI overrides")
    p.add_argument(
        "--out", type=Path, default=Path("runs/yard"), help="Fresh or empty output directory"
    )
    p.add_argument(
        "--qwen", action="store_true", help="Enable paid Qwen calls in plan or step mode"
    )
    args = p.parse_args(argv)
    cfg = DEFAULTS.copy()
    if args.config:
        try:
            custom = json.loads(args.config.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            p.error("Cannot read the configuration as UTF-8 JSON.")
        if isinstance(custom, dict) and set(custom) == set(TASKS):
            p.error("This file describes archived runs. Use agent/yard/configs/suite.json for an offline run.")
        if not isinstance(custom, dict) or custom.keys() - cfg.keys():
            p.error("Use only task, seed, mode, reports, paced and brief_id in the configuration.")
        cfg.update(custom)
    cfg.update({k: getattr(args, k) for k in cfg if getattr(args, k) is not None})
    if cfg["task"] not in ("all", *TASKS) or cfg["mode"] not in MODES:
        p.error("Invalid task or mode.")
    if type(cfg["seed"]) is not int or any(type(cfg[k]) is not bool for k in ("reports", "paced")):
        p.error("Use an integer seed and booleans for reports and paced.")
    if cfg["brief_id"] is not None and (
        type(cfg["brief_id"]) is not int
        or cfg["brief_id"] not in range(8)
        or cfg["task"] != "collection_delivery"
        or cfg["mode"] in ("step", "local")
    ):
        p.error("Select dispatch 0 to 7 for collection_delivery with tools, firstword or plan.")
    if cfg["mode"] == "firstword" and cfg["brief_id"] is None:
        p.error("Specify --brief-id for the firstword control.")
    if args.prompt is not None:
        if cfg["task"] == "all":
            p.error("Choose one task for --prompt.")
        try:
            print(
                prompt_for(
                    cfg["task"],
                    cfg["seed"],
                    args.prompt,
                    mode="step" if cfg["mode"] == "step" else "plan",
                    brief_id=cfg["brief_id"],
                    reports=cfg["reports"],
                )
            )
        except ValueError as e:
            p.error(str(e))
        return None
    if args.qwen != (cfg["mode"] in ("plan", "step")):
        p.error("Use --qwen together with --mode plan or --mode step. Other modes are offline.")
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        p.error("Use a new or empty output directory. Existing runs are preserved.")
    try:
        model = Qwen() if args.qwen else None
    except ValueError as e:
        p.error(str(e))
    return cfg, args.out, model


def main(argv=None):
    options = parse_args(argv)
    if options is None:
        return
    cfg, out, model = options
    out.mkdir(exist_ok=True, parents=True)
    (out / "config.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    task = cfg.pop("task")
    results = []
    for key in TASKS if task == "all" else (task,):
        row = run_episode(out / key, key, model=model, **cfg)
        results.append(row)
        r = row["result"]
        status = {True: "satisfied", False: "unsatisfied", None: "score only"}[r["success"]]
        print(f"{key:<24} {r['rounds']:2d} rounds   {r['episode_return']:10.4f}   {status}")
        if row["dispatch_score"] is not None:
            print("    First pickup order", row["dispatch_score"])
        if model:
            print("    Model decisions", row["requests"])
    (out / "suite.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(
        f"Saved {len(results)} episode(s). See suite.json for verified returns and packet counts."
    )


if __name__ == "__main__":
    main()
