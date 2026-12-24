"""Recheck saved poses and report placements. Offline evaluation only."""
from collections import Counter
from pathlib import Path
import cv2, hashlib, json, os
import numpy as np
from paths import CACHE, X0, Z0, PPM, HERE, FLIGHT
from layout import audit, TARGETS, FREQ, DURATION, level


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate():
    tiles = load(CACHE / "geometry.json")
    require(len(tiles) == 100, "A full 10 by 10 tile grid is required")
    require(
        all((CACHE / r["key"]).stat().st_size == r["n"] * 52 for r in tiles),
        "Tile payload size mismatch",
    )
    rows = load(CACHE / "walkers/baked.json")
    radii = {r["key"]: r["radius"] for r in rows}
    assets = Path(os.getenv("FLEET_SHARED", HERE / "assets")) / "processed"
    lib = Path(os.getenv("FLEET_VEHICLES", FLIGHT / "vehicles")) / "models"
    h = np.load(CACHE / "terrain.npy", mmap_mode="r")
    sky = np.load(CACHE / "skyline.npy", mmap_mode="r")
    require(
        h.shape == sky.shape == (4000, 4000) and np.isfinite(h).all() and np.isfinite(sky).all(),
        "Incomplete height coverage",
    )
    require(h.min() > -100 and sky.min() > -100, "No-data cells found")
    metadata = {
        "buildings": sum(r["buildings"] for r in tiles),
        "triangles": sum(r["n"] for r in tiles) // 3,
        "tiles": len(tiles),
        "surface_samples": h.size,
        "cases": {},
    }
    actors = {}
    for mode, n in (("static", 1), ("moving", DURATION * FREQ + 1)):
        inventory = load(CACHE / (mode + ".json"))
        poses = np.load(CACHE / (mode + ".npy"), mmap_mode="r")
        require(
            poses.shape == (n, 1000, 6) and np.isfinite(poses).all(), mode + " trajectory shape"
        )
        require([a["id"] for a in inventory] == list(range(1, 1001)), mode + " ID sequence")
        for a in inventory:
            require(a["kind"] == ("vehicle" if a["id"] <= 500 else "person"), mode + " kind order")
            require(
                a["target"] == (mode == "static" or a["label"] in TARGETS),
                mode + " requested target mask",
            )
            actors[a["key"]] = (lib if a["kind"] == "vehicle" else assets, a["sha256"])
        info = audit(inventory, np.asarray(poses, dtype=np.float64))
        if mode == "moving":
            require(set(info["selected"].values()) == {16}, "Target totals changed")
        info["classes"] = dict(sorted(Counter(a["label"] for a in inventory).items()))
        info["sha256"] = {ext: sha(CACHE / (mode + "." + ext)) for ext in ("json", "npy")}
        info["road_margin_m"] = float("inf")
        info["walk_margin_m"] = float("inf")
        info["max_origin_residual_m"] = 0.0
        for layer, group in [("road", inventory[:500]), ("walk", inventory[500:])]:
            path = cv2.imread(str(CACHE / (layer + ".png")), 0)
            distance = cv2.distanceTransform(path, cv2.DIST_L2, cv2.DIST_MASK_PRECISE) / PPM
            key = layer + "_margin_m"
            for actor in group:
                x, y, z, angle = poses[:, actor["id"] - 1, :4].astype("f8").T
                x = x - X0
                z = z - Z0
                delta = float(np.abs(y - level(x, z)).max())
                info["max_origin_residual_m"] = max(info["max_origin_residual_m"], delta)
                if layer == "road":
                    radius, half = actor["half_xz"]
                    along = np.linspace(-half, half, int(12 * half) + 2)
                else:
                    radius = actor["scale_xyz"][0] * radii[actor["key"]]
                    along = np.zeros(1)
                u = x[:, None] + np.sin(angle)[:, None] * along
                v = z[:, None] + np.cos(angle)[:, None] * along
                margin = (
                    float(distance[(v * PPM).astype(int), (u * PPM).astype(int)].min()) - radius
                )
                info[key] = min(info[key], margin)
                require(margin > 0.19, f"{mode} {layer} margin {margin} at {actor['id']}")
            del distance
        require(info["max_origin_residual_m"] < 0.01, mode + " ground registration")
        print(mode, {k: v for k, v in info.items() if k not in ("classes", "sha256")})
        metadata["cases"][mode] = info
    for key, (folder, digest) in actors.items():
        require(sha(folder / (key + ".glb")) == digest, "Model checksum: " + key)
    metadata["models"] = len(actors)
    (CACHE / "validation.json").write_text(
        json.dumps(metadata, indent=2, allow_nan=False), encoding="ascii"
    )
    print("Validated", len(tiles), "tiles and", len(actors), "model hashes")


if __name__ == "__main__":
    cv2.setNumThreads(2)
    validate()
