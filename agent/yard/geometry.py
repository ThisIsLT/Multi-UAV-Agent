"""World metre geometry shared by local cameras and the separate playback camera."""
from copy import deepcopy
from functools import lru_cache
import numpy as np
import math
from .sky.lens_mesh import Shape, place

GREY = (0.32, 0.37, 0.4)
BLACK = (0.092, 0.125, 0.145)
TI = (0.72, 0.76, 0.76)
WHITE = (0.946, 0.951, 0.93)
RED = (0.91, 0.20, 0.105)
BLUE = (0.055, 0.44, 0.93)
TEAL = (0.02, 0.79, 0.68)
YELLOW = (1.0, 0.71, 0.12)
LILAC = (0.71, 0.34, 0.87)
PALLET = 0.22
CRATE = 0.78


def tint(role):
    if role in ("evader", "observer", "forager", "adversary"):
        return LILAC
    if role in ("red_deposit",):
        return RED
    if role in ("blue_deposit",):
        return BLUE
    if role in ("leader", "speaker", "sender"):
        return YELLOW
    return TEAL


def rot(t):
    return np.array(
        [[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]], dtype="f4"
    )


def full(parts):
    return np.ascontiguousarray(np.concatenate(parts), dtype="f4")


class Model:
    def __init__(self):
        self.v = []

    def add(self, s, p=(0, 0, 0), a=0):
        self.v.append(place(s.mesh(), p, 1.0, rot(a) if a else None))

    def box(self, p, w, c, a=0):
        s = Shape()
        s.box(np.array(w) * 0.5, c)
        self.add(s, p, a)

    def post(self, p, r, h, c, sides=12):
        s = Shape()
        s.lathe([(0, 0), (r, 0), (r, h), (0, h)], c, sides)
        self.add(s, p)

    def ring(self, p, r, w, h, c, seg=32, n=0):
        s = Shape()
        s.rim(r, w, h, 0, c, seg, None if not n else [i for i in range(seg) if i % n])
        self.add(s, p)

    def mesh(self):
        return full(self.v)


def cable(start, stop):
    a, b = np.asarray(start), np.asarray(stop)
    delta = b - a
    length = float(np.linalg.norm(delta))
    if length <= 0.001:
        return None
    y = delta / length
    x = np.cross(y, [1.0, 0.0, 0.0] if abs(y[0]) < 0.8 else [0.0, 0.0, 1.0])
    x /= np.linalg.norm(x)
    mesh = part("cable").copy()
    mesh[:, 1] *= length
    return place(mesh, (a + b) * 0.5, 1, np.array([x, y, np.cross(x, y)]))


def body(i, v, pos, t):
    vx, vz = v["vel"]
    theta = math.atan2(vx, -vz) if vx or vz else 0.0
    mat = rot(theta)
    yield place(part("aircraft", tint(v["role"])), pos, 1.0, mat)
    for x in [-0.91, 0.91]:
        for z in [-0.91, 0.91]:
            phase = t * (117.0 + i * 0.83) * math.copysign(1, x * z) + i * 0.76
            yield place(part("rotor"), pos + np.array([x, 0.31, z]) @ mat, 1.0, rot(phase))


CX, CZ, H = 0.0, 0.0, 0.0
FOV = 96.0
# All lanes are static per role. Only horizontal coordinates are evaluated.
def lane(task, i):
    return (
        [10.2, 13.4, 3.55, 6.15]
        if task == "collection_delivery"
        else [10.2, 11.95, 13.7, 15.45, 17.2]
    )[i]


def xyz(p, h=0):
    return np.array([CX + p[0], H + h, CZ + p[1]], "f4")


def tray(pos):
    return pos + [0.0, 0.83, 0.0]


def attach(pos):
    return pos - [0.0, 2.05, 0.0]


def view(p, q, fov, up0=(0.0, 1.0, 0.0)):
    f = np.asarray(q) - p
    f = f / np.linalg.norm(f)
    r = np.cross(f, up0)
    r /= np.linalg.norm(r)
    return dict(pos=p, dir=f, right=r, up=np.cross(r, f), fov=fov, i=63)


def _directions():
    tilt = math.radians(12.0)
    e = np.array([0.0, 1.0, 0.0])
    for h in ([0, 0, -1], [1, 0, 0], [0, 0, 1], [-1, 0, 0]):
        forward = np.asarray(h) * math.cos(tilt) - e * math.sin(tilt)
        right = np.cross(h, e)
        yield forward, right, np.cross(right, forward)
    yield -e, np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, -1.0])


DIRECTIONS = tuple(_directions())

NAMES = ("front", "right", "back", "left", "down")


def rig(pos, p):
    for sign in (-1, 1):
        yield cable(pos + [sign * 0.26, -0.13, 0], p + [sign * 0.26, CRATE, 0])


@lru_cache(None)
def part(k, c=None):
    m = Model()
    if k == "parcel":
        m.box([0, 0.385, 0], [0.91, 0.75, 0.78], c)
        for y in [0.035, 0.74]:
            m.box([0, y, 0], [0.97, 0.07, 0.84], BLACK if y < 0.3 else c)
        for x in [-0.26, 0.26]:
            m.box([x, 0.40, 0], [0.076, 0.76, 0.85], WHITE)
        m.box([0, 0.49, -0.398], [0.26, 0.15, 0.028], WHITE)
        m.box([0, 0.7775, 0], [0.27, 0.005, 0.20], WHITE)
        for j in range(4):
            m.box([-0.08 + 0.05 * j, 0.78, 0], [0.013, 0.001, 0.13], BLACK)
    elif k == "pallet":
        for x in [-0.47, 0, 0.47]:
            m.box([x, 0.075, 0], [0.14, 0.15, 1.08], (0.51, 0.35, 0.21))
        for i in range(6):
            m.box([0, 0.185, -0.475 + i * 0.19], [1.3, 0.07, 0.166], (0.76, 0.61, 0.41))
        m.ring([0, 0, 0], 1.63, 0.17, 0.012, c)
        m.ring([0, 0, 0], 1.87, 0.065, 0.016, WHITE, 40, 5)
    elif k == "base":
        m.box([0, -0.55, 0], [152.0, 1.1, 152.0], (-1.0, 0.41, 0.43))
        for a in range(4):
            mat = rot(a * math.pi / 2)
            for j in range(19):
                pos = np.array([(j - 9) * 7.7, 0.19, -74.5]) @ mat
                m.box(pos, [7.35, 0.38, 0.35], (0.54, 0.54, 0.51), a * math.pi / 2)
                for i in (-1.0, 1.0):
                    m.box(
                        pos + np.array([i * 2.9, 0.216, 0]) @ mat,
                        [0.78, 0.055, 0.37],
                        YELLOW,
                        a * math.pi / 2,
                    )
            for j in [-65, -32, 0, 32, 65]:
                pt = np.array([j, 0, -75.5]) @ mat
                m.post(pt, 0.085, 5.0, GREY)
                m.box(pt + [0, 5.0, 0], [0.91, 0.25, 0.51], BLACK, a * math.pi / 2)
                m.box(pt + [0, 4.85, 0], [0.84, 0.08, 0.47], WHITE, a * math.pi / 2)
    elif k == "boxline":
        m.box([0, 0.01, 0], [1.0, 0.02, 1.0], c)
    elif k == "slot":
        m.ring([0, 0, 0], 3.0, 0.20, 0.015, WHITE, 56, 7)
        m.ring([0, 0, 0], 2.6, 0.28, 0.014, TEAL, 48)
        for x in [-0.65, 0.65]:
            m.box((x, 0.011, 0), (0.21, 0.022, 1.8), WHITE)
        m.box((0, 0.0115, 0), (1.3, 0.023, 0.20), WHITE)
    elif k == "center":
        m.ring([0, 0, 0], 1.5, 0.13, 0.015, WHITE)
        m.post([0, 0, 0], 0.88, 0.02, LILAC)
    elif k == "landmark":
        m.ring([0, 0, 0], 3.0, 0.2, 0.01, YELLOW, 48, 6)
        m.ring([0, 0, 0], 2.5, 0.15, 0.012, BLACK, 48)
        m.post([0, 0.0, 0], 1.8, 0.15, BLACK, 16)
        m.post([0, 0.15, 0], 1.56, 0.04, c, 16)
        m.post([0, 0.19, 0], 0.095, 3.0, WHITE)
        for h in [0.24, 0.76, 1.28]:
            m.post([0, h, 0], 0.098, 0.25, c)
        m.box([0.65, 2.82, 0], [1.3, 0.76, 0.06], c)
        m.box([0.65, 2.83, -0.05], [0.45, 0.12, 0.05], WHITE)
    elif k == "forest":
        m.post([0, 0, 0], 9.0, 0.16, (0.25, 0.38, 0.236), 48)
        m.ring([0, 0, 0], 9.15, 0.21, 0.27, (0.54, 0.5, 0.42), 48)
        rng = np.random.default_rng(8034)
        for j in range(19):
            ang = j * 2.4
            r = math.sqrt(j / 19) * 7.13
            x, z = math.cos(ang) * r, math.sin(ang) * r
            m.post([x, 0.16, z], 0.26, 3.0, (0.37, 0.246, 0.135), 8)
            h = rng.uniform(2.0, 3.1)
            for u in range(3):
                col = np.asarray([0.17, 0.37, 0.14]) * (0.84 + 0.14 * u + rng.uniform(-0.13, 0.15))
                s = Shape()
                R = 1.94 - 0.39 * u
                s.lathe([(0, 0), (R * 0.87, 0.12), (R, 0.66), (0.78 * R, 1.37), (0, 2.4)], col, 9)
                m.add(s, [x, h + 0.85 * u, z], j * 0.8 + u)
    elif k == "food":
        m.ring([0, 0, 0], 1.94, 0.19, 0.012, YELLOW, 32, 4)
        m.box((0, 0.48, 0), (1.8, 0.96, 1.45), (0.36, 0.27, 0.12))
        for h in [0.26, 0.66, 0.98]:
            m.box([0, h, 0], [1.98, 0.12, 1.55], (0.72, 0.54, 0.26))
        for x in [-0.65, 0, 0.65]:
            for z in [-0.43, 0, 0.43]:
                s = Shape()
                s.lathe([(0, 0), (0.22, 0.09), (0.25, 0.29), (0.14, 0.43), (0, 0.45)], YELLOW, 7)
                m.add(s, [x, 0.92, z])
    elif k == "aircraft":
        m.box([0, 0.01, 0], [0.77, 0.32, 1.10], BLACK)
        m.box([0, 0.16, 0], [0.73, 0.18, 0.91], c)
        m.box([0, 0.27, 0], [0.42, 0.07, 0.65], WHITE)
        m.box([0, 0.0, -0.57], [0.48, 0.19, 0.12], TI)
        m.box([0, 0.0, -0.65], [0.23, 0.19, 0.08], BLACK)
        for a in [-0.785398, 0.785398]:
            m.box([0, 0, 0], [2.59, 0.145, 0.17], GREY, a)
        for x in (-0.91, 0.91):
            for z in (-0.91, 0.91):
                m.post([x, -0.08, z], 0.162, 0.30, BLACK)
                m.post([x, 0.18, z], 0.17, 0.06, c)
                m.post([x, 0.23, z], 0.066, 0.115, TI)
                m.ring([x, 0.235, z], 0.76, 0.032, 0.037, BLACK, 28)
        for x in (-0.34, 0.34):
            for z in (-0.34, 0.34):
                m.box([x, -0.265, z], [0.059, 0.30, 0.067], TI)
            m.box([x, -0.434, 0], [0.075, 0.068, 1.09], BLACK)
    elif k == "rotor":
        m.box([0, 0, 0], [1.42, 0.025, 0.082], BLACK)
        for x in (-0.65, 0.65):
            m.box([x, 0.017, 0], [0.105, 0.012, 0.085], WHITE)
    elif k == "tray":
        m.box([0, 0, 0], [2.34, 0.115, 1.16], GREY)
        for x in (-1.15, 1.15):
            m.box([x, 0.07, 0], [0.06, 0.2, 1.16], c)
        for x in (-0.54, 0.54):
            m.box([x, 0.0635, 0], [0.99, 0.015, 0.88], c)
    elif k == "cable":
        m.box((0, 0, 0), (0.039, 1.0, 0.039), (0.065, 0.065, 0.055))
    else:
        raise KeyError(k)
    return m.mesh()


def geometry(task, objects, actors, time, me=None, transit=(), pads=()):
    parts = [place(part("base"), xyz([0, 0]), 1.0)]
    skip = {z["id"] for z in transit}
    for pad in pads:
        parts.append(
            place(part("pallet", RED if pad["color"] == "red" else BLUE), xyz(pad["pos"]), 1.0)
        )
    for v in objects:
        k = v["kind"]
        p = xyz(v["pos"])
        if k == "treasure":
            if v["id"] in skip:
                continue
            c = RED if v["color"] == "red" else BLUE
            if not pads:
                parts.append(place(part("pallet", c), p, 1.0))
            parts.append(place(part("parcel", c), p + [0, PALLET, 0], 1.0))
        elif k == "landmark":
            parts.append(place(part(k, (YELLOW, BLUE, RED)[int(v["id"][1:])]), p, 1.0))
        elif k != "endpoint":
            parts.append(place(part(k), p, 1.0))
    for a in actors:
        i = a["i"]
        p = xyz(a["pos"], lane(task, i))
        if i != me:
            parts.extend(body(i, a, p, time))
        if a["role"].endswith("_deposit"):
            c = tint(a["role"])
            q = tray(p)
            parts.append(place(part("tray", c), q, 1.0))
            for x in [-1, 1]:
                for z in [-1, 1]:
                    parts.append(
                        cable(p + [x * 0.18, 0.18, z * 0.20], q + [x * 0.18, -0.05, z * 0.20])
                    )
            for j, z in enumerate(a.get("manifest", [])):
                if z["id"] not in skip:
                    parts.append(place(part("parcel", c), q + [-0.54 + j * 1.08, 0.071, 0.0], 1.0))
        cargo = a["cargo"]
        if cargo and cargo["id"] not in skip:
            q = attach(p)
            parts.extend(rig(p, q))
            parts.append(place(part("parcel", RED if cargo["color"] == "red" else BLUE), q, 1.0))
    for z in transit:
        if z.get("connected", True):
            parts.extend(rig(z["air"], z["box"]))
        parts.append(place(part("parcel", z["c"]), z["box"], 1.0))
        if not pads and z.get("pallet") is not None:
            parts.append(place(part("pallet", z["c"]), z["pallet"], 1.0))
    return full([q for q in parts if q is not None])


def actors(w, e):
    return [w["agents"][i] for i in ([e["i"]] if e["kind"] == "pickup" else [e["i"], e["to"]])]


def stage(w, e):
    w = deepcopy(w)
    i = e["i"]
    a = w["agents"][i]
    item = next(x for x in w["items"] if x["id"] == e["id"])
    a["vel"] = [0.0, 0.0]
    if e["kind"] == "pickup":
        a["pos"] = list(item["origin"])
    else:
        target = w["agents"][e["to"]]
        j = next(j for j, x in enumerate(target["manifest"]) if x["id"] == item["id"])
        x, z = target["pos"]
        a["pos"] = [x + j * 1.08 - 0.54, z]
    return w


def safe_operation(w, e):
    return operation(stage(w, e), e)


def ease(v):
    return (3.0 - 2.0 * v) * v * v


def pose(w, e, j):
    assert 0 <= j <= 10
    s = stage(w, e)
    p, a, b, c, site = safe_operation(w, e)
    if j < 4:
        idx = e["i"]
        q = np.asarray(w["agents"][idx]["pos"])
        dest = np.asarray(s["agents"][idx]["pos"])
        coords = q + (dest - q) * ease(j / 4)
        s["agents"][idx]["pos"] = list(coords)
        p = xyz(coords, lane(s["task"], idx))
        box = attach(p) if e["kind"] == "delivery" else a
    else:
        box = a + (b - a) * ease((j - 4) / 6.0)
    return s, p, box


def clip(camera, w, e, frames=11):
    assert frames == 11
    target, a, b, col, site = safe_operation(w, e)
    source = pose(w, e, 0)[2]
    anchor = pose(w, e, 0)[1]
    center = (target + anchor) * 0.5
    center[1] = 0.5 * (target[1] + min(a[1], b[1]))
    length = 1.14 * (target[1] - min(a[1], b[1])) + 5.6
    eye = center + np.array([0.39, 0.20, 0.92]) * length
    camera_view = view(eye, center, 62.0)
    for j in range(11):
        s, p, q = pose(w, e, j)
        linked = e["kind"] == "delivery" or j >= 4
        transit = dict(air=p, box=q, c=col, id=e["id"], connected=linked)
        pads = (
            [
                dict(
                    pos=next(x["origin"] for x in w["items"] if x["id"] == e["id"]),
                    color="red" if col == RED else "blue",
                )
            ]
            if e["kind"] == "pickup"
            else []
        )
        mesh = geometry(
            w["task"], [], actors(s, e), w["time"] + j * 0.07, transit=[transit], pads=pads
        )
        yield next(camera.draw(mesh, [camera_view], camera.s)), dict(
            fraction=j / 10.0,
            box=q.tolist(),
            anchor=p.tolist(),
            source=source.tolist(),
            destination=b.tolist(),
            connected=linked,
            illustration=True,
            phase="align" if j < 4 else "winch",
        )


def operation(w, e):
    aircraft = w["agents"][e["i"]]
    p = xyz(aircraft["pos"], lane(w["task"], e["i"]))
    item = next(x for x in w["items"] if x["id"] == e["id"])
    pickup = e["kind"] == "pickup"
    color = RED if item["color"] == "red" else BLUE
    site = xyz(item["origin"])
    if pickup:
        assert item["state"] == "carried" and aircraft["cargo"]["id"] == e["id"]
        start = site + [0.0, PALLET, 0.0]
        finish = attach(p)
    else:
        target = w["agents"][e["to"]]
        rack = tray(xyz(target["pos"], lane(w["task"], e["to"])))
        slot = next(j for j, c in enumerate(target["manifest"]) if c["id"] == e["id"])
        assert item["state"] == "delivered" and item["color"] + "_deposit" == target["role"]
        start = attach(p)
        finish = rack + [slot * 1.08 - 0.54, 0.071, 0.0]
    assert np.linalg.norm((start - finish)[[0, 2]]) <= 3.55
    return p, start, finish, color, site
