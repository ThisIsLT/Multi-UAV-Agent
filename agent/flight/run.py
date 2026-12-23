"""Public entry point for English simulation runs and CPU examples."""
from pathlib import Path
import argparse
import importlib.util
import json
import os
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parent
SUITE = ROOT / "rt_suite"
LEGACY = ROOT / "flight16x48"
for var, folder in [("FLEET_DATA", "data"), ("FLEET_RUNS", "runs")]:
    os.environ[var] = str(Path(os.environ.get(var, folder)).resolve())
DATA, RUNS = (Path(os.environ[v]) for v in ("FLEET_DATA", "FLEET_RUNS"))
sys.path[:0] = [str(SUITE / "air"), str(SUITE), str(LEGACY)]
for var in ("FLEET_VEHICLES", "FLEET_SURVEY", "FLEET_TERRAIN", "FLEET_TOKYO", "FLEET_MESH"):
    if os.getenv(var):
        os.environ[var] = str(Path(os.environ[var]).resolve())
DOMAINS = ("air", "static", "moving", "tracking")


def config(name):
    return json.loads((ROOT / "config" / (name + ".json")).read_bytes())


def assets(domain):
    from airtiles import CACHE, TOKYO, load
    from settings6 import MAP
    files = {"AirTilesV1/geometry.json": CACHE / "geometry.json",
             "Tokyo tile manifest": TOKYO / "tiles/tokyo/manifest.json",
             "Tokyo ortho index": TOKYO / "ortho/tokyo/index.json"}
    if domain == "air":
        files["tokyo1700.npz"] = MAP
    else:
        from ground.placement import LIBRARY, SURVEY
        files["ground/tokyo.npz"] = SURVEY
        catalog = config("vehicles")
        for item in catalog:
            if item["usage"] == "scene":
                name = item["key"] + ".glb"
                if not (LIBRARY / "models" / name).is_file():
                    files["vehicle model pack"] = LIBRARY / "models" / name
                    break
    problems = [label for label, path in files.items() if not path.is_file()]
    if not problems:
        import hashlib
        for row in load():
            path = CACHE / row["key"]
            if not path.is_file() or path.stat().st_size != 13 * 4 * row["n"]:
                problems.append("Invalid mesh buffer")
                break
        if domain == "air":
            import numpy as np
            with np.load(MAP, allow_pickle=False) as raster:
                if raster["height"].shape != (3400, 3400):
                    problems.append("Invalid Tokyo elevation raster dimensions")
        else:
            from ground.placement import _models
            from ground.roof import model
            _models()
            model()
            expected = "d99f3f8a42004f1403021649e05e0e02a5e0347e22ce153d383711201256ff2b"
            if hashlib.sha256((ROOT / "config/atlas.jpg").read_bytes()).hexdigest() != expected:
                problems.append("Unexpected atlas digest")
    if domain != "air" and os.name != "nt":
        problems.append("Ground rendering requires Windows named shared memory")
    if importlib.util.find_spec("moderngl") is None:
        problems.append("ModernGL")
    return problems


def launch(args, p):
    from provider import credentials_present
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.name):
        p.error("Use an English run name with letters, digits, hyphens and underscores.")
    target = RUNS / args.name
    if target.exists():
        p.error("The run name already exists. Choose a new one.")
    if args.seconds is not None and args.seconds < 1:
        p.error("Duration must be at least one second.")
    if args.qwen and (not credentials_present() or importlib.util.find_spec("httpx") is None):
        p.error("For --qwen, install httpx and set QWEN_API_KEY or DASHSCOPE_API_KEY.")
    problems = assets(args.command)
    if problems:
        p.error("Full simulation requirements missing or invalid\n  " + "\n  ".join(problems))
    if args.command == "air":
        path = SUITE / "air/focus3_local.py"
        a = config("air")
        argv = [args.name, "--duration", str(args.seconds or a["duration"]),
                "--seed", str(a["seed"] if args.seed is None else args.seed)]
    else:
        a = config("ground")
        for key in ("seed", "n", "count", "moving", "seconds"):
            if getattr(args, key, None) is not None:
                a[key] = getattr(args, key)
        if args.command == "static":
            a["moving"] = 0
        if not 1 <= a["count"] <= 120 or not 0 <= a["moving"] <= min(24, a["count"]):
            p.error("Use 1 to 120 vehicles and at most 24 moving vehicles.")
        if args.command != "static" and a["moving"] == 0:
            p.error("A moving scenario requires at least one moving vehicle.")
        if args.filter and any(not 1 <= code <= 38 for code in args.filter):
            p.error("Codes must be between 1 and 38.")
        path = SUITE / ("turn_run.py" if args.command == "tracking" else "run_ground.py")
        argv = [str(target)]
        for key in ("seed", "count", "moving", "seconds", "n", "side"):
            argv.extend(["--" + key, str(a[key])])
        argv.extend("--" + flag for flag in a["flags"])
        if args.command != "tracking":
            argv.append("--no-follow")
        if args.filter:
            argv.extend(["--filter", *map(str, args.filter)])
        target.mkdir(parents=True, exist_ok=False)
    if args.qwen:
        argv.append("--qwen")
    sys.argv = [str(path), *argv]
    runpy.run_path(str(path), run_name="__main__")
    (target / "exit").write_text("0", encoding="ascii")


def audit(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
        raise ValueError("Use a run name under FLEET_RUNS.")
    run = RUNS / name
    if not run.is_dir() or not run.resolve().is_relative_to(RUNS):
        raise ValueError("Run directory unavailable")
    if not (run / "exit").is_file() or (run / "exit").read_text() != "0":
        raise ValueError("A completed run is required")
    if (run / "driver.json").is_file():
        from audit import audit as verify
        verify(run)
    else:
        from verify import verify_ground
        cfg = json.loads((run / "plan.json").read_bytes())["config"]
        if cfg.get("turn_mode") == "both":
            from functools import partial
            import coast
            from turn_test import TurnCoast
            coast.Coast = partial(TurnCoast, mode="both")
        verify_ground(run)
    print("Audit passed for " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="CPU fixtures using the original simulation modules")
    demo.add_argument("domain", choices=("all", *DOMAINS), nargs="?", default="all")
    demo.add_argument("--details", action="store_true", help="Include prompts, actions and messages")
    sub.add_parser("check", help="Check English output, source integrity and CPU fixtures")
    sub.add_parser("audit", help="Validate a closed simulation").add_argument("name")
    for name in DOMAINS:
        p = sub.add_parser(name, help="Full local simulation with external assets")
        p.add_argument("name")
        p.add_argument("--seconds", type=int)
        p.add_argument("--seed", type=int)
        p.add_argument("--qwen", action="store_true", help="Send images and prompts to a paid remote API")
        if name != "air":
            p.add_argument("--count", type=int)
            if name != "static":
                p.add_argument("--moving", type=int)
            p.add_argument("--n", choices=[1, 4, 9, 16, 25, 36, 49, 64], type=int)
            p.add_argument("--filter", nargs="+", type=int)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Validation requires Python without -O.")
    if args.command == "audit":
        audit(args.name)
    elif args.command in ("check", "demo"):
        import examples
        cases = DOMAINS if getattr(args, "domain", "all") == "all" else (args.domain,)
        if args.command == "check":
            examples.check(ROOT)
        for name in cases:
            trace = examples.air(config("air")) if name == "air" else examples.ground(name)
            raw = json.dumps(trace, ensure_ascii=False, allow_nan=False)
            if not raw.isascii():
                raise ValueError("Unexpected non-English trace")
            if not getattr(args, "details", False):
                trace.pop("details")
            print(json.dumps(trace, indent=2))
        if args.command == "check":
            print("CPU fixtures and English output checks passed.")
    else:
        launch(args, parser)


if __name__ == "__main__":
    main()
