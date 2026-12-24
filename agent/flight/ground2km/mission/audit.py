"""Check raw frame pairs, camera clocks, API inputs, claims and action receipts."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
from pathlib import Path

import cv2
import numpy as np
import zstandard as zstd

from evaluate import rows


def read_depth(encoded, side):
    """Reconstruct centimetre optical-axis depth. Row differences wrap at 65536."""
    raw = zstd.ZstdDecompressor().decompress(encoded, max_output_size=side * side * 2)
    delta = np.frombuffer(raw, dtype="<u2").reshape(side, side)
    return np.cumsum(delta, axis=1, dtype=np.uint16)


def check_file(root, rel, digest, verify):
    path = (root / rel).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Missing or out-of-bounds archive entry")
    assert path.stat().st_size > 0, rel
    if verify:
        data = path.read_bytes()
        assert sha256(data).hexdigest() == digest, rel
        return data
    return None


def check_frame(out, index, frame, side, full, decode):
    identifier = f"frames/t{index:04d}/u{frame['i']:03d}"
    assert frame["jpeg"] == identifier + ".jpg"
    assert frame["depth"] == identifier + ".depth.zst"
    bgr = check_file(out, frame["jpeg"], frame["sha256"], full or decode)
    depth = check_file(out, frame["depth"], frame["depth_sha256"], full or decode)
    if decode:
        image = cv2.imdecode(np.frombuffer(bgr, dtype=np.uint8), cv2.IMREAD_COLOR)
        assert image.shape == (side, side, 3)
        d = read_depth(depth, side)
        assert np.any(d > 0)
    assert all(math.isfinite(q) for q in frame["pos"] + frame["aim"])
    assert 0 < frame["fov"] < 180
    for o in frame["observations"]:
        left, top, right, bottom = o["box"]
        assert 0 <= left < right <= side and 0 <= top < bottom <= side


def audit(out, full=False, decode_all=False):
    out = Path(out).resolve()
    config = json.loads((out / "config.json").read_text(encoding="utf8"))
    receipt = list(rows(out / "receipts.jsonl"))
    valid = {r["ref"]: r for r in receipt if r["ok"]}
    applied = {r["ref"]: r for r in rows(out / "applied.jsonl")}
    assert set(valid) == set(applied)
    assert len({r["id"] for r in valid.values()}) == len(valid)
    counts = Counter()
    prompts = {}
    images = 0
    for r in rows(out / "requests.jsonl"):
        assert r["images"]
        for picture in r["images"]:
            check_file(out, picture["path"], picture["sha256"], True)
            images += 1
        prompts[r["ref"]] = r
    assert set(valid) <= set(prompts)
    for ref, r in valid.items():
        prompt = prompts[ref]
        control = applied[ref]
        assert r["status"] == 200 and r["finish"] == "stop" and r["id"] and r["model"].startswith("qwen")
        assert r["i"] == control["i"] == prompt["i"]
        assert r["t"] == control["t"] == prompt["t"]
        answer = json.loads(r["text"])
        if str(answer.get("turn")) in ("0", "1") and "numeric turn" in prompt["prompt"]:
            answer["turn"] = ("cw", "ccw")[int(answer["turn"])]
        assert answer["action"] in prompt["choices"]
        for key in ("turn", "action", "policy", "corner"):
            assert str(control[key]) == str(answer[key])
        assert r["usage"]["prompt_tokens"] > 0 and r["usage"]["completion_tokens"] > 0
        counts[r["i"]] += 1
    assert sorted(counts) == list(range(config["count"]))
    n = 0
    chosen = set()
    controlled = set()
    refs = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for k, stream in enumerate(rows(out / "frames.jsonl")):
            assert abs(stream["t"] - k / config["hz"]) < 0.00001
            assert [p["i"] for p in stream["planes"]] == list(range(config["count"]))
            pending = []
            owners = set()
            for p in stream["planes"]:
                assert p["decision"] == refs.get(p["i"])
                if p["decision"]:
                    controlled.add(p["decision"])
                assert p["control"] in valid
                if p["control"] != refs.get(p["i"]):
                    assert valid[p["control"]]["t"] == stream["t"]
                    assert valid[p["control"]]["i"] == p["i"]
                    chosen.add(p["control"])
                refs[p["i"]] = p["control"]
                if p["track"] is not None:
                    assert p["track"] not in owners
                    owners.add(p["track"])
                pending.append(
                    pool.submit(
                        check_frame,
                        out,
                        k,
                        p,
                        config["side"],
                        full,
                        decode_all or k == 0 or k + 1 == config["max_frames"],
                    )
                )
                n += 1
            for job in pending:
                job.result()
    assert n == config["max_frames"] * config["count"]
    assert chosen == set(applied) == controlled
    result = dict(
        frame_pairs=n,
        aircraft=len(counts),
        applied=len(applied),
        min_decisions=min(counts.values()),
        max_decisions=max(counts.values()),
        failed_attempts=len(receipt) - len(applied),
        requests=len(prompts),
        decision_images=images,
        full_frame_hashes=full or decode_all,
        decoded_all=decode_all,
        all_controls_used=True,
    )
    (out / "integrity.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out")
    parser.add_argument("--full", action="store_true", help="Verify every archived SHA-256.")
    parser.add_argument(
        "--decode-all", action="store_true", help="Decode every JPEG and metric depth pair."
    )
    args = parser.parse_args()
    audit(args.out, args.full, args.decode_all)
