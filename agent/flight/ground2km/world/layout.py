"""Build private, deterministic trajectories. Agents must not import this module."""
from paths import CACHE, FLIGHT, X0, Z0, L, PPM
from routes import lengths
import json, math, sys
import numpy as np, cv2
from scipy.spatial import cKDTree

sys.path.insert(0, str(FLIGHT))
from rt_suite.ground.placement import _models as vehicle_models
from rt_suite.ground.catalog import FLEET

FREQ = 10
DURATION = 60
TARGETS = (
    "fire_engine",
    "ambulance",
    "cement_mixer",
    "ped_red_hat",
    "ped_yellow_hat",
    "ped_cyan_hat",
)
COLORS = dict(
    red="e81a24", yellow="ffd91a", green="18cf35", cyan="0bdad9", blue="2636ee", magenta="d51cd2"
)
HEIGHT = np.load(CACHE / "terrain.npy", mmap_mode="r")


def level(x, z):
    # Terrain mesh centres, 0.5 m spacing.
    u, v = 2 * x - 0.5, 2 * z - 0.5
    i, j = u.astype(int), v.astype(int)
    a, b = u - i, v - j
    return (1 - b) * ((1 - a) * HEIGHT[j, i] + a * HEIGHT[j, i + 1]) + b * (
        (1 - a) * HEIGHT[j + 1, i] + a * HEIGHT[j + 1, i + 1]
    )


def inventory(rng, mode):
    def labels(names):
        names = list(names)
        if mode == "static":
            labels = (names * math.ceil(500 / len(names)))[:500]
        else:
            remaining = [n for n in names if n not in TARGETS]
            labels = [n for n in names if n in TARGETS] * 16 + (
                remaining * math.ceil(452 / len(remaining))
            )[:452]
        rng.shuffle(labels)
        assert len(labels) == 500
        return labels

    bakers = json.loads((CACHE / "walkers/baked.json").read_bytes())
    pool = vehicle_models()
    people = [f"ped_{c}{h}" for c in COLORS for h in ("", "_hat")]
    # Raised tipping beds and extended stabilisers are parked-only meshes.
    parked_only = {"utility_bucket_truck", "dump_truck", "tractor_trailer"}
    cars = [n for n in FLEET if mode == "static" or n not in parked_only]
    objects = []
    for i, label in enumerate(labels(cars) + labels(people)):
        if i < 500:
            obj = dict(pool[str(rng.choice(FLEET[label]))], kind="vehicle")
        else:
            pick = bakers[int(rng.integers(len(bakers)))]
            h = float(rng.uniform(1.61, 1.86))
            e = np.array(pick["extent"]) * h
            if not label.endswith("_hat"):
                e[1] = h
            obj = dict(
                key=pick["key"],
                sha256=pick["sha256"],
                kind="person",
                label=label,
                shirt=COLORS[label.split("_")[1]],
                wide_brim=label.endswith("_hat"),
                phase=float(rng.random()),
                scale_xyz=[h] * 3,
                extent_xyz=e.tolist(),
                half_xz=[e[0] * 0.5, e[2] * 0.5],
            )
        objects.append(dict(obj, id=i + 1, target=(mode == "static" or label in TARGETS)))
    return objects


def pose(path, u, vehicle):
    x, z = [np.interp(u, lengths(path), q) for q in path.T]
    d = 0.45 if vehicle else 0.24
    dx, dz = [
        np.interp(u + d, lengths(path), q) - np.interp(u - d, lengths(path), q) for q in path.T
    ]
    angle = np.unwrap(np.arctan2(dx, dz), axis=1)
    s, c = np.sin(angle), np.cos(angle)
    y = level(x, z)
    if vehicle:
        du, dv = 1.0, 2.45
        left = level(x - c * du, z + s * du)
        right = level(x + c * du, z - s * du)
        front = level(x + s * dv, z + c * dv)
        back = level(x - s * dv, z - c * dv)
        gx = (right - left) / (2 * du)
        gz = (front - back) / (2 * dv)
        residual = np.zeros_like(y)
        for w in (-1.14, 1.14):
            for l in (-3.1, -1.45, 1.45, 3.1):
                residual = np.maximum(
                    residual,
                    np.abs(level(x + c * w + s * l, z - s * w + c * l) - (y + gx * w + gz * l)),
                )
        if residual.max() > 0.088 or np.hypot(gx, gz).max() > 0.102:
            return
    else:
        gx, gz = np.zeros_like(x), np.zeros_like(x)
        if (
            max(
                np.abs(level(x + a, z + b) - y).max()
                for a, b in ((0, 0.33), (0, -0.33), (0.33, 0), (-0.33, 0))
            )
            > 0.066
        ):
            return
    return np.stack([x + X0, y + 0.006, z + Z0, angle, gx, gz], axis=-1)


def plan(rng, actors, mode):
    vehicle = actors[0]["kind"] == "vehicle"
    name = "road" if vehicle else "walk"
    mask = cv2.imread(str(CACHE / (name + ".png")), 0)
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5) / PPM
    occupied = np.zeros_like(mask)
    moving = mode == "moving"
    with np.load(CACHE / ("segments_" + name + ".npz")) as data:
        curves = [data[n] for n in data.files]

    def idx(p):
        return (p[..., 1] * PPM).astype("i4"), (p[..., 0] * PPM).astype("i4")

    time = np.linspace(0, DURATION, DURATION * FREQ + 1) if moving else np.array([0.0])
    result = []

    def room(p, objs):
        if not vehicle:
            return True
        for line, obj in zip(p, objs):
            w, l = obj["half_xz"]
            x, _, z, angle = line[:, :4].T
            x = x - X0
            z = z - Z0
            s, c = np.sin(angle), np.cos(angle)
            along = np.linspace(-l, l, math.ceil(4 * l) + 1)
            u = (x[:, None] + s[:, None] * along) * PPM
            v = (z[:, None] + c[:, None] * along) * PPM
            if distance[v.astype(int), u.astype(int)].min() < w + 0.36:
                return False
        return True

    for stage in range(4):
        rng.shuffle(curves)
        if moving and stage == 0:
            curves.sort(key=lambda q: -len(q))
        for q in curves:
            if len(result) >= len(actors):
                break
            remain = len(actors) - len(result)
            total = lengths(q)[-1]
            if not moving:
                # One parked object per proposal.
                arc = np.array([[rng.uniform(8, total - 8)]])
            else:
                if vehicle:
                    n = min(
                        remain, int(rng.integers(4, 8)) if stage < 2 else int(rng.integers(2, 5))
                    )
                    offsets = np.r_[0.0, np.cumsum(rng.uniform(14.0, 18.0, n - 1))]
                    vmax = rng.uniform(3.6, 6.1)
                    vmin = [1.8, 1.43, 1.2, 1.0][stage]
                else:
                    n = min(remain, 1 if stage == 0 else int(rng.integers(1, 3)))
                    offsets = np.arange(n) * rng.uniform(5, 11)
                    vmax = rng.uniform(1.18, 1.69)
                    vmin = [1.0, 0.85, 0.75, 0.65][stage]
                capacity = (total - offsets[-1] - 1.5) / DURATION
                if capacity < vmin:
                    continue
                speed = min(capacity * 0.996, vmax)
                start = rng.uniform(0.6, total - 0.6 - offsets[-1] - speed * DURATION)
                arc = start + offsets[:, None] + speed * time[None, :]
            sweep = np.linspace(
                arc.min(), arc.max(), max(1, int((arc.max() - arc.min()) / 0.25) + 1)
            )
            px = np.column_stack([np.interp(sweep, lengths(q), r) for r in q.T])
            if occupied[idx(px)].any():
                continue
            p = pose(q, arc, vehicle)
            if p is None or not room(p, actors[len(result) : len(result) + len(arc)]):
                continue
            if not moving:
                # Exclude intersections where a nearby kerb cannot be established.
                if distance[idx(px)].max() > (3.75 if vehicle else 3.0):
                    continue
            result.extend(p)
            gap = (
                (6.85 if moving else (24 if stage < 2 else 15))
                if vehicle
                else (2.04 if moving else 9)
            )
            pts = (px * PPM).astype("i4")
            if len(pts) == 1:
                cv2.circle(occupied, tuple(pts[0]), math.ceil(gap * PPM), 1, -1)
            else:
                cv2.polylines(occupied, [pts], False, 1, math.ceil(gap * 2 * PPM))
                if vehicle:
                    for k in (0, -1):
                        cv2.circle(occupied, tuple(pts[k]), math.ceil(12 * PPM), 1, -1)
        print(mode, name, stage, len(result))
        if len(result) == len(actors):
            break
    if len(result) != len(actors):
        raise RuntimeError("Insufficient conflict-free trajectories")
    return np.stack(result, axis=1)


def audit(actors, series):
    dynamic = len(series) > 1
    speeds = (
        np.linalg.norm(np.diff(series[:, :, [0, 2]], axis=0), axis=2) * FREQ
        if dynamic
        else np.zeros((1, len(actors)))
    )
    positions = series[:, :, [0, 2]]
    if dynamic and speeds.min() < 0.58:
        raise ValueError("Inconsistent motion")
    if not (
        (positions.min(axis=(0, 1)) > [X0, Z0]).all()
        and (positions.max(axis=(0, 1)) < [X0 + L, Z0 + L]).all()
    ):
        raise ValueError("Outside area")
    half = np.array([a["half_xz"] if a["kind"] == "vehicle" else [0.62, 0.62] for a in actors])
    min_gap = float("inf")
    for pose_t in series:
        xy = pose_t[:, [0, 2]]
        d = np.column_stack([np.cos(pose_t[:, 3]), -np.sin(pose_t[:, 3])])
        e = d[:, ::-1] * [-1, 1]
        boxes = np.stack([d, e], axis=1)
        pairs = cKDTree(xy).query_pairs(17, output_type="ndarray")
        if not len(pairs):
            continue
        i, j = pairs.T
        axes = np.concatenate([boxes[i], boxes[j]], axis=1)

        def project(k):
            return np.einsum("pkn,pn->pk", np.abs(axes @ boxes[k].transpose(0, 2, 1)), half[k])

        dist = np.abs(np.einsum("pkn,pn->pk", axes, xy[i] - xy[j])) - project(i) - project(j)
        if dist.max(axis=1).min() <= 0.05:
            k = np.argmin(dist.max(axis=1))
            raise ValueError(("Overlap", i[k], j[k], dist[k]))
        min_gap = min(min_gap, dist.max(axis=1).min())
    return dict(
        samples=len(series),
        hertz=FREQ if dynamic else 0,
        extent=[X0, Z0, X0 + L, Z0 + L],
        xy_min=positions.min(axis=(0, 1)).tolist(),
        xy_max=positions.max(axis=(0, 1)).tolist(),
        min_axis_separation=float(min_gap),
        selected={c: sum(a["label"] == c for a in actors) for c in TARGETS},
        **{
            kind: dict(
                count=speed.shape[1],
                speed_min=float(speed.min()),
                speed_mean=float(speed.mean()),
                speed_max=float(speed.max()),
            )
            for kind, speed in (("vehicle", speeds[:, :500]), ("person", speeds[:, 500:]))
        },
    )


def generate(mode):
    rng = np.random.default_rng({"static": 82023, "moving": 82024}[mode])
    actors = inventory(rng, mode)
    p = np.concatenate([plan(rng, group, mode) for group in (actors[:500], actors[500:])], axis=1)
    info = audit(actors, p)
    print(info)
    np.save(CACHE / (mode + ".npy"), p.astype("f4"))
    (CACHE / (mode + ".json")).write_text(json.dumps(actors), encoding="utf8")
    (CACHE / (mode + "_audit.json")).write_text(json.dumps(info, indent=2), encoding="utf8")


if __name__ == "__main__":
    for case in sys.argv[1:] or ["moving", "static"]:
        generate(case)
