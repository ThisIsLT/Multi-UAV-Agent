"""Ground truth is used only for these close-up inspection photographs."""
from pathlib import Path
import cv2, sys, numpy as np, time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from world import World, Map
from world.paths import CACHE

start = time.perf_counter()
m = Map()
w = World(sys.argv[1] if len(sys.argv) > 1 else "moving", side=1024)
print(w.info, "init seconds", time.perf_counter() - start)
out = CACHE / "probe" / w.mode
out.mkdir(exist_ok=True, parents=True)
t = 13.0
w.begin(t)
print("begin", time.perf_counter() - start)


def photo(key, p, a, fov=60, level=False, expected=None):
    b, d, ids = w.camera(dict(pos=p, aim=a, fov=fov, level=level))
    assert d.dtype == ids.dtype == np.uint16
    assert b.dtype == np.uint8 and np.all(d[ids > 0] > 0)
    assert ids.max() <= 1000
    if expected is not None and np.count_nonzero(ids == expected) < 2048:
        return None
    print(
        key,
        "centre",
        ids[512, 512],
        "depth",
        d[512, 512],
        "ids",
        np.unique(ids)[:15],
        "t",
        round(time.perf_counter() - start, 3),
    )
    cv2.imwrite(str(out / (key + ".png")), b)
    return b


edges = []
for i, (x, z) in enumerate(
    [(-414, -615), (1410, -610), (-420, 1210), (1415, 1220), (330, 390), (1340, 190)]
):
    img = photo(f"edge{i}", [x, 260, z + 45], [x, 1, z], 45)
    edges.append(cv2.resize(img, (384, 384), interpolation=cv2.INTER_AREA))
cv2.imwrite(str(out / "edges.jpg"), np.vstack([np.hstack(edges[:3]), np.hstack(edges[3:])]))
samples = []
for label in [
    "fire_engine",
    "cement_mixer",
    "ambulance",
    "ped_red_hat",
    "ped_yellow_hat",
    "ped_cyan_hat",
    "ped_green",
    "classic_sedan",
    "ped_magenta",
]:
    i = next(j for j, v in enumerate(w.actors) if v["label"] == label)
    x, y, z, a = w.poses[i]
    p = label.startswith("ped_")
    direction = np.array([np.sin(a), 0, np.cos(a)])
    right = np.array([np.cos(a), 0, -np.sin(a)])
    aim = np.array([x, y + (0.86 if p else 1.5), z])
    for offset in (1.0, -1.0, 0.38, -0.38, 0.12, -0.12, 0.0):
        height = (2.4 if p else 5.0) + (1 - abs(offset)) * (1.5 if p else 6.0)
        pos = (
            aim
            + direction * (2.5 if p else 7)
            + right * offset * (1.3 if p else 6)
            + [0.0, height, 0.0]
        )
        if any(m.top(q[0], q[2], 0.18) >= q[1] - 0.06 for q in np.linspace(pos, aim, 32)):
            continue
        img = photo(label, pos, aim, 49 if p else 54, True, i + 1)
        if img is not None:
            break
    else:
        raise ValueError("No free viewpoint for " + label)
    samples.append(cv2.resize(img, (372, 372), interpolation=cv2.INTER_AREA))
cv2.imwrite(
    str(out / "samples.jpg"), np.vstack([np.hstack(samples[3 * i : 3 * i + 3]) for i in range(3)])
)
for t in (14.0, 14.1, 14.2):
    w.begin(t)
    if w.mode == "moving":
        photo(f"step{t}", pos, aim, 49, True)
w.close()
