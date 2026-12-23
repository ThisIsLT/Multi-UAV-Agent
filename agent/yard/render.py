"""Offline replay renderer for the task yard. Requires NumPy and Pillow."""
import argparse
import json
from pathlib import Path
import sys
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    if __package__:
        from . import geometry as g
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from yard import geometry as g
except ModuleNotFoundError as exc:
    if __name__ != "__main__" or exc.name not in ("numpy", "PIL"):
        raise
    raise SystemExit(
        "The renderer needs NumPy and Pillow. From the project root run "
        "python -m pip install -r agent/yard/requirements-render.txt"
    ) from None


def overview(world):
    """Keep the original viewing angle and frame all aircraft and task objects."""
    center = g.xyz(np.mean(world["positions"], axis=0), 6.5)
    offset = np.asarray([33.0, 30.0, 41.0])
    view = g.view(center + offset, center, 74)
    distance = 30.0
    width = np.tan(np.deg2rad(view["fov"] / 2)) * 0.93
    points = [(g.xyz(a["pos"], g.lane(world["task"], a["i"])), 3.0)
              for a in world["agents"]]
    points.extend((g.xyz(obj["pos"]), max(3.5, obj.get("radius", 0.0)))
                  for obj in world["objects"])
    points.extend((g.xyz(item["origin"]), 2.0) for item in world["items"])
    for point, radius in points:
        delta = point - center
        extent = max(abs(delta @ view["right"]), abs(delta @ view["up"]))
        distance = max(distance, (extent + radius) / width - delta @ view["dir"] + radius)
    view["pos"] = center - distance * view["dir"]
    return view


def label_aircraft(image, world, view):
    """Mark aircraft only in the two evaluator views. Keep the local captures untouched."""
    size = image.width
    draw = ImageDraw.Draw(image)
    font = None
    for face in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "LiberationSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(face, max(10, round(size / 52)))
            break
        except OSError:
            pass
    font = font or ImageFont.load_default()
    focal = 0.5 * size / np.tan(np.deg2rad(view["fov"] * 0.5))
    centers = []
    for a in world["agents"]:
        d = g.xyz(a["pos"], g.lane(world["task"], a["i"])) - view["pos"]
        scale = focal / (d @ view["dir"])
        centers.append((size / 2 + scale * (d @ view["right"]),
                        size / 2 - scale * (d @ view["up"]), 2 * scale))
    labels = []
    for a, (x, y, radius) in zip(world["agents"], centers):
        text = f"U{a['i']:02d}"
        l, t, r, b = draw.textbbox((0, 0), text, font=font)
        w, h = r - l + 8, b - t + 6
        places = []
        for ring in (1, 2, 3):
            for i, (dx, dy) in enumerate(((1,-1), (-1,-1), (1,1), (-1,1), (1,0), (-1,0))):
                u = round(min(size - w - 2, max(2, x + dx * (radius + ring * w * 0.65) - w / 2)))
                v = round(min(size - h - 2, max(2, y + dy * (radius + ring * h) - h / 2)))
                overlaps = sum(u-2 < X+W and u+w+2 > X and v-2 < Y+H and v+h+2 > Y
                               for X, Y, W, H, *_ in labels)
                covers = sum(u-R < X < u+w+R and v-R < Y < v+h+R for X, Y, R in centers)
                places.append((overlaps * 1000 + covers * 250 + ring * 10 + i, u, v))
        _, u, v = min(places)
        labels.append((u, v, w, h, text, u + 4 - l, v + 3 - t))
        d = np.asarray([u + w / 2 - x, v + h / 2 - y])
        start = np.asarray([x, y]) + d * min(1, radius / max(1, np.linalg.norm(d)))
        line = [*start, u + w / 2, v + h / 2]
        draw.line(line, fill="white", width=3)
        draw.line(line, fill="#183951", width=1)
    for u, v, w, h, text, tx, ty in labels:
        draw.rounded_rectangle((u, v, u + w, v + h), 3, fill="#183951", outline="white")
        draw.text((tx, ty), text, fill="white", font=font)


def shadow_map(points):
    """Directional shadow on the concrete plane, in world x/z coordinates."""
    tile = Image.new("L", (1536, 1536))
    draw = ImageDraw.Draw(tile)
    for tri in points[points[:, :, 1].max(axis=1) > 0.1]:
        projected = (tri[:, [0, 2]] - tri[:, 1:2] * [-0.42, -0.34]) * 10 + 768
        draw.polygon(projected.ravel().tolist(), fill=93)
    return np.asarray(tile.filter(ImageFilter.GaussianBlur(1.35)))


def backdrop(view, side, focal, shade):
    rows, cols = np.mgrid[:side, :side].astype("f4") + 0.5 - side / 2
    ray = (
        np.asarray(view["dir"], "f4")
        + cols[..., None] * np.asarray(view["right"], "f4") / focal
        - rows[..., None] * np.asarray(view["up"], "f4") / focal
    )
    eye = view["pos"]
    t = -eye[1] / np.minimum(ray[:, :, 1], -0.000001)
    x = eye[0] + ray[:, :, 0] * t
    z = eye[2] + ray[:, :, 2] * t
    floor = (abs(x) < 76) & (abs(z) < 76) & (ray[:, :, 1] < 0)
    image = np.empty((side, side, 3), "f4")
    image[:] = [204, 220, 230] - np.maximum(0, ray[:, :, 1:2]) * [54, 31, 10]
    xx, zz = x[floor], z[floor]
    edge = np.minimum(abs(xx % 5 - 2.5), abs(zz % 5 - 2.5))
    joints = np.maximum(0, 1 - edge / 0.06) * 12
    shadows = shade[(zz * 10 + 768).astype(int), (xx * 10 + 768).astype(int)]
    image[floor] = [143, 152, 154] - (joints + shadows * 0.61)[:, None]
    return image


def project(mesh, view, side, focal):
    points = mesh[:, :3].reshape(-1, 3, 3)
    rgb = mesh[::3, 6:9]
    normals = mesh[::3, 3:6]
    # Double-sided geometry. Use the face turned toward the eye.
    facing = ((view["pos"] - points[:, 0]) * normals).sum(axis=1)
    light = np.clip((normals @ [-0.37, 0.88, -0.3]) * np.sign(facing), 0, 1)
    colors = np.clip(255 * rgb * (0.72 + 0.34 * light[:, None]), 0, 255)
    basis = np.stack([view["right"], -np.asarray(view["up"]), view["dir"]], axis=1)
    camera = (points - view["pos"]) @ basis
    depths = camera[:, :, 2]
    keep = (depths.min(axis=1) > 0.035) & (rgb[:, 0] >= 0)
    inverse = 1 / depths[keep]
    xy = side / 2 + focal * camera[keep, :, :2] * inverse[:, :, None]
    ll = np.maximum(np.floor(xy.min(axis=1)).astype(int), 0)
    hi = np.minimum(np.ceil(xy.max(axis=1)).astype(int), side)
    spans = hi - ll
    visible = spans.min(axis=1) > 0
    return xy[visible], inverse[visible], colors[keep][visible], ll[visible], spans[visible]


def rasterize(image, xy, inverse, colors, ll, spans):
    """Sample triangles in bounded batches. Closest reciprocal depth wins."""
    z = np.zeros(image.shape[:2])
    counts = spans.prod(axis=1)
    ends = counts.cumsum()
    first = 0
    while first < len(counts):
        base = 0 if first == 0 else ends[first - 1]
        last = max(first + 1, int(np.searchsorted(ends, base + 180_000)))
        ids = np.repeat(np.arange(first, last), counts[first:last])
        first = last
        offsets = np.arange(len(ids)) + base - ends[ids] + counts[ids]
        x = offsets % spans[ids, 0] + ll[ids, 0]
        y = offsets // spans[ids, 0] + ll[ids, 1]
        a, b, c = xy[ids].transpose(1, 0, 2)
        x1, y1 = (b - a).T
        x2, y2 = (c - a).T
        px, py = x + 0.5 - a[:, 0], y + 0.5 - a[:, 1]
        den = x1 * y2 - y1 * x2
        den[abs(den) < 1e-9] = np.nan
        u = (px * y2 - py * x2) / den
        v = (py * x1 - px * y1) / den
        w = 1 - u - v
        good = (u >= 0) & (v >= 0) & (w >= 0)
        x, y, ids = x[good], y[good], ids[good]
        d = (inverse[ids] * np.stack((w[good], u[good], v[good]), axis=1)).sum(axis=1)
        np.maximum.at(z, (y, x), d)
        near = z[y, x] == d
        image[y[near], x[near]] = colors[ids[near]]


class Yard:
    def __init__(self, side=320):
        self.s = side

    def draw(self, mesh, views, out_side=None):
        target = out_side or self.s
        side = target * 2 if target <= 480 else target
        shade = shadow_map(mesh[:, :3].reshape(-1, 3, 3))
        for view in views:
            focal = 0.5 * side / np.tan(np.deg2rad(view["fov"] * 0.5))
            frame = backdrop(view, side, focal, shade)
            rasterize(frame, *project(mesh, view, side, focal))
            yield Image.fromarray(frame.clip(0, 255).astype("uint8")).resize(
                (target, target), Image.Resampling.LANCZOS
            )

    def capture(self, o):
        """Five local cameras only see items in the actor's scoped observation."""
        i, task = o["i"], o["task"]
        eye = g.xyz(o["own"]["pos"], g.lane(task, i) - 0.42)
        own = dict(o["own"], i=i, role=o["role"])
        mesh = g.geometry(
            task, o["objects"], [own, *o["visible"]], o["time"], me=i, pads=o.get("pads", ())
        )
        views = [dict(pos=eye, dir=f, right=x, up=y, fov=g.FOV) for f, x, y in g.DIRECTIONS]
        return dict(zip(g.NAMES, self.draw(mesh, views)))

    def survey(self, world, labels=False):
        """Separate global map and oblique views for the reviewer."""
        pads = [dict(pos=z["origin"], color=z["color"]) for z in world["items"]]
        mesh = g.geometry(
            world["task"], world["objects"], world["agents"], world["time"], pads=pads
        )
        views = [
            g.view(g.xyz([0, 0], 105), g.xyz([0, 0]), 82, (0.0, 0.0, -1.0)),
            overview(world),
        ]
        frames = dict(zip(("map", "oblique"), self.draw(mesh, views)))
        if labels:
            for image, view in zip(frames.values(), views):
                label_aircraft(image, world, view)
        return frames


def render(path, out, rounds, agents, side, operations, labels=False):
    lens = Yard(side)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if not records or not all(isinstance(row, dict) and isinstance(row.get("state"), dict)
                              and isinstance(row.get("world"), dict) for row in records):
        raise ValueError("Expected a nonempty events.jsonl from agent/yard/run.py.")
    available = set(records[0]["state"])
    for i, row in enumerate(records):
        if row["world"].get("round") != i or set(row["state"]) != available:
            raise ValueError("Replay rounds must be consecutive with the same actor IDs.")
    actors = sorted(available) if agents == "all" else [] if agents is None else [agents]
    if set(actors) - available:
        raise ValueError("Unknown actor. Choose one of " + ", ".join(sorted(available)))
    if rounds != "all" and not (rounds.isdigit() and int(rounds) in range(len(records))):
        raise ValueError(f"Choose a round between 0 and {len(records)-1}, or all.")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("Use a fresh render directory.")
    out.mkdir(exist_ok=True, parents=True)
    for i, row in enumerate(records):
        if rounds != "all" and i != int(rounds):
            continue
        w = row["world"]
        for name, image in lens.survey(w, labels).items():
            image.save(out / f"{i:03d}-{name}.png")
        for actor in actors:
            for name, image in lens.capture(row["state"][actor]).items():
                image.save(out / f"{i:03d}-U{int(actor):02d}-{name}.png")
        if operations:
            for e in w["last_events"]:
                stem = f"{i:03d}-{e['kind']}-{e['id']}-illustration"
                frames, metadata = zip(*g.clip(lens, w, e))
                frames[0].save(
                    out / (stem + ".gif"),
                    save_all=True,
                    append_images=frames[1:],
                    duration=130,
                    loop=0,
                )
                (out / (stem + ".json")).write_text(
                    json.dumps(metadata, indent=2), encoding="utf-8"
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("events", type=Path)
    p.add_argument("--round", default="0", help="Select an integer round or all")
    p.add_argument("--agent", help="Add five local views for an actor number or all")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--side", type=int, default=320)
    p.add_argument("--labels", action="store_true", help="Add aircraft IDs to map and oblique views")
    p.add_argument(
        "--operations",
        action="store_true",
        help="Illustrate cargo events after the selected steps",
    )
    args = p.parse_args()
    if not 96 <= args.side <= 1024:
        p.error("Use a side between 96 and 1024 pixels.")
    try:
        render(args.events, args.out, args.round, args.agent, args.side, args.operations, args.labels)
    except (ValueError, OSError) as e:
        p.error(str(e))
    except (KeyError, IndexError, TypeError, AssertionError, StopIteration):
        p.error("Incomplete or inconsistent yard replay. Use events.jsonl from agent/yard/run.py.")


if __name__ == "__main__":
    main()
