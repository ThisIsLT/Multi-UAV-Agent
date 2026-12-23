"""Generate a frozen Tokyo vehicle layout independently of the aircraft.

This module is for the scene builder and offline evaluator. Its return value
contains ground truth and must stay out of the agents' inputs.
"""
from __future__ import annotations

import hashlib
from itertools import chain
import json
import math
import random
import struct
from pathlib import Path
import os

import cv2
import numpy as np
SIZE,CX,CZ=240,600,960
from .catalog import FLEET as MODELS, SCALE


DATASETS = Path(os.environ.get("FLEET_DATA",Path.cwd()/"data")).resolve()
LIBRARY = Path(os.environ.get("FLEET_VEHICLES", Path(__file__).resolve().parents[2] / "vehicles")).resolve()
SURVEY = Path(os.environ.get("FLEET_SURVEY", DATASETS / "ground/tokyo.npz")).resolve()
CENTER = (CX, CZ)
# Tokyo survey_config and urban-seven's site.center_world_xz_m are in
# Three.js metres, +X east, +Y up, +Z south. Pixel (0,0) starts at (200,475).
STEP = 1050 / 2048
X0, Z0 = 725 - 1050 / 2, 1000 - 1050 / 2
ROAD = 7
MIN_CLEARANCE = 1.0  # metres of horizontal clearance between oriented bodies


def _survey_slice(middle, origin, border=0):
    start = math.floor((middle - SIZE / 2 - origin) / STEP)
    stop = math.ceil((middle + SIZE / 2 - origin) / STEP)
    return slice(start - border, stop + border)


def height_ceiling() -> float:
    """Highest surveyed static surface intersecting the region, in world Y."""
    with np.load(SURVEY, allow_pickle=False) as survey:
        subset = survey["height"][_survey_slice(CENTER[1], Z0), _survey_slice(CENTER[0], X0)]
    return float(np.nanmax(subset))


def _models():
    rows = json.loads((Path(__file__).resolve().parents[2] / "config/vehicles.json").read_bytes())
    catalog = {m["key"]: m for m in rows}
    result = {}
    for label, keys in MODELS.items():
        for key in dict.fromkeys(keys):
            row = catalog[key]
            glb = (LIBRARY / "models" / (key + ".glb")).read_bytes()
            sha = hashlib.sha256(glb).hexdigest()
            if row["label"] != label or sha != row["sha256"]:
                raise ValueError(f"Vehicle label or file hash mismatch for {key}")
            n = struct.unpack_from("<I", glb, 12)[0]
            g = json.loads(glb[20:20 + n])
            # All selected GLBs have one untransformed mesh, centred in XZ
            # with the wheel contact plane at zero. Bound all primitives.
            if g["nodes"] != [{"mesh": 0}]:
                raise ValueError(f"Unexpected model transform for {key}")
            parts = [g["accessors"][p["attributes"]["POSITION"]]
                     for p in g["meshes"][0]["primitives"]]
            lo = np.min([p["min"] for p in parts], axis=0)
            hi = np.max([p["max"] for p in parts], axis=0)
            scale = SCALE.get(label, 1.0)
            if abs(lo[1]) > 1e-5 or np.max(np.abs((lo + hi)[[0, 2]])) > .2:
                raise ValueError(f"Unexpected vehicle pivot for {key}")
            result[key] = dict(key=key, label=label, sha256=sha,
                               scale_xyz=[scale] * 3, extent_xyz=((hi-lo)*scale).tolist(),
                               half_xz=(np.maximum(-lo, hi)[[0, 2]] * scale).tolist())
    return result


def _streets():
    # Keep neighbouring road edges in the orientation estimate near the border.
    rows, cols = _survey_slice(CENTER[1], Z0, 48), _survey_slice(CENTER[0], X0, 48)
    with np.load(SURVEY, allow_pickle=False) as survey:
        road = (survey["classes"][rows, cols] == ROAD).astype("uint8")
        height = survey["height"][rows, cols]
    edge = cv2.distanceTransform(road, cv2.DIST_L2, 5) * STEP
    smooth = cv2.GaussianBlur(road.astype("float32"), (0, 0), 1.4 / STEP)
    dx, dz = cv2.Sobel(smooth, -1, 1, 0), cv2.Sobel(smooth, -1, 0, 1)
    kernel = (int(24 / STEP) | 1,) * 2
    a = cv2.blur(dx*dx - dz*dz, kernel)
    b = cv2.blur(2*dx*dz, kernel)
    energy = cv2.blur(dx*dx + dz*dz, kernel)
    # Strong anisotropy favours straight stretches over intersections.
    coherent = np.hypot(a, b) > .78 * energy
    yaw = -.5 * np.arctan2(b, a)
    valid = coherent & (edge >= 1.55) & (edge <= 2.85) & np.isfinite(height)
    valid[:48, :] = valid[-48:, :] = valid[:, :48] = valid[:, -48:] = False
    v, u = np.nonzero(valid)
    x = X0 + (u + cols.start + .5) * STEP
    z = Z0 + (v + rows.start + .5) * STEP
    keep = np.maximum(abs(x - CENTER[0]), abs(z - CENTER[1])) < SIZE/2 - 3
    pixels = list(zip(u[keep].tolist(), v[keep].tolist(), x[keep].tolist(), z[keep].tolist()))
    return pixels, road, height, yaw, edge


def _pose(model, pixel, road, height, yaw, edge):
    u, v, x, z = pixel
    width, length = model["half_xz"]
    if max(abs(x-CENTER[0]), abs(z-CENTER[1])) + math.hypot(width, length) >= SIZE/2:
        return None
    if not width + .45 <= edge[v, u] <= width + 1.55:
        return None
    angle = float(yaw[v, u])
    s, c = math.sin(angle), math.cos(angle)
    # Face along the road with the nearer boundary to the left (Tokyo).
    du, dv = round(c * 1.5 / STEP), round(-s * 1.5 / STEP)
    if edge[v + dv, u + du] > edge[v - dv, u - du]:
        angle += math.pi
        s, c = -s, -c
    # Reject road openings next to the vehicle, including just past its ends.
    along = np.linspace(-length - 2, length + 2, 13)
    left = width + 1.95
    vv = v + np.rint((along*c - left*s)/STEP).astype(int)
    uu = u + np.rint((along*s + left*c)/STEP).astype(int)
    if road[vv, uu].any():
        return None
    # Probe every survey cell intersected by a padded oriented rectangle.
    # The pixel square's projected half-width is identical on both local axes.
    w, l = width + .14, length + .14
    rx = math.floor((abs(c)*w + abs(s)*l) / STEP + .5)
    rz = math.floor((abs(s)*w + abs(c)*l) / STEP + .5)
    dx = np.arange(-rx, rx+1) * STEP
    dz = np.arange(-rz, rz+1)[:, None] * STEP
    pad = (abs(s) + abs(c)) * STEP / 2
    inside = (abs(c*dx - s*dz) <= w+pad) & (abs(s*dx + c*dz) <= l+pad)
    block = np.s_[v-rz:v+rz+1, u-rx:u+rx+1]
    if not road[block][inside].all():
        return None
    h = height[block][inside]
    if not np.isfinite(h).all() or np.ptp(h) > .075:
        return None
    y = float(np.median(h)) + .009
    return dict(xyz=[x, y, z], yaw=angle % math.tau, footprint_cells=int(h.size),
                ground_range_m=[float(h.min()), float(h.max())])


def _separate(available, points, angles, widths, lengths, actor):
    """Exclude overlapping slots using the four separating axes of two OBBs."""
    x, _, z = actor["xyz"]
    w, l = actor["half_xz"]
    dx, dz = points[:, 0]-x, points[:, 1]-z
    reach = math.hypot(w, l) + np.hypot(widths, lengths).max() + MIN_CLEARANCE
    near = (dx*dx + dz*dz <= reach*reach)
    dx, dz = dx[near], dz[near]
    a, b = angles[near], actor["yaw"]
    cs, sn = abs(np.cos(a-b)), abs(np.sin(a-b))
    # Half extents are about each object's actual pivot. The projections
    # thus also bound accessories, mirrors and any asymmetric overhang.
    available[:, near] &= (
        (abs(dx*np.cos(a) - dz*np.sin(a)) >= widths + w*cs + l*sn + MIN_CLEARANCE) |
        (abs(dx*np.sin(a) + dz*np.cos(a)) >= lengths + w*sn + l*cs + MIN_CLEARANCE) |
        (abs(dx*math.cos(b) - dz*math.sin(b)) >= w + widths*cs + lengths*sn + MIN_CLEARANCE) |
        (abs(dx*math.sin(b) + dz*math.cos(b)) >= l + widths*sn + lengths*cs + MIN_CLEARANCE)
    )
