"""RGB-D perception. The only inputs are calibrated camera pose, BGR and axial depth."""
from functools import lru_cache
from pathlib import Path
import math
import os
import sys

import cv2
import numpy as np

# Support both an installed package and the source tree.
for parent in Path(__file__).resolve().parents:
    suite = parent / "agent/flight/rt_suite"
    if suite.is_dir():
        sys.path.insert(0, str(suite))
        break
if os.getenv("FLEET_SUITE"):
    sys.path.insert(0, os.environ["FLEET_SUITE"])
from ground.catalog import CODE
from ground.roof import score_points

REQUESTED = ("fire_engine", "ambulance", "cement_mixer", "ped_red_hat", "ped_yellow_hat", "ped_cyan_hat")
COLORS = ("red", "yellow", "green", "cyan", "blue", "magenta")
HUES = np.array([178.0, 26.0, 65.0, 90.0, 117.0, 150.0], np.float32)


@lru_cache(maxsize=64)
def rays(n, fov):
    pixel = 2 * math.tan(math.radians(fov) / 2) / n
    return (np.arange(n, dtype=np.float32) + 0.5 - n * 0.5) * pixel, pixel


def axes(camera):
    p = np.asarray(camera["pos"], np.float32)
    f = np.asarray(camera["aim"], np.float32) - p
    f /= np.linalg.norm(f)
    r = np.cross(f, np.array([0.0, 0.0, -1.0], np.float32))
    r /= np.linalg.norm(r)
    return p, f, r, np.cross(r, f)


def clothing(bgr, normalized_height, area):
    # A matching wide-brim hat is visible from above. Estimate its projected
    # area independently from the cloth hue. A bare head is much smaller.
    top = normalized_height > 0.885
    brim = top.sum() * area
    hat = brim > 0.101
    use = top if hat else ((normalized_height >= 0.48) & (normalized_height < 0.89))
    if use.sum() < 2:
        use = normalized_height > 0.48
    if use.sum() < 1:
        return "unknown", 0.0, 0.0
    hsv = cv2.cvtColor(bgr[use].reshape(-1, 1, 3), cv2.COLOR_BGR2HSV)
    h, s, v = hsv.reshape(-1, 3).astype(np.float32).T
    delta = np.abs(h[:, None] - HUES)
    errors = np.minimum(delta, 180 - delta)
    support = np.minimum(1.0, s / 115.0) * np.minimum(1.0, s * v / 18000.0)
    votes = (np.clip(1.07 - 0.45 * (errors / 14.0) ** 2, 0, 1) * support[:, None]).mean(0)
    k = votes.argmax()
    return "ped_" + COLORS[k] + ("_hat" if hat else ""), float(votes[k]), float(brim)


def detect(camera, bgr, depth_cm):
    """Reproject visible surfaces and separate raised objects from pavement."""
    n = bgr.shape[0]
    assert depth_cm.shape == (n, n) and depth_cm.dtype == np.uint16
    p, f, r, u = axes(camera)
    ray, pixel = rays(n, camera["fov"])
    depth = depth_cm.astype(np.float32) * 0.01
    if abs(r[1]) + abs(u[1]) < 1e-6:
        y = p[1] - depth
    else:
        y = p[1] + depth * ((f[1] + r[1] * ray)[None] - u[1] * ray[:, None])
    y[depth_cm == 0] = 10000
    # Estimate a smooth lower envelope on the pavement. A 4.5 m neighbourhood
    # spans a truck, but only small roof edges pass the later 3-D shape tests.
    coarse = cv2.resize(y, (n // 4, n // 4), interpolation=cv2.INTER_NEAREST)
    gsd = max(0.007, pixel * float(np.median(depth[::32, ::32])))
    w = max(3, int(4.5 / gsd / 4) | 1)
    floor = cv2.erode(coarse, np.ones((w, w), np.uint8))
    relief = y - cv2.resize(floor, (n, n), interpolation=cv2.INTER_NEAREST)
    mask = cv2.bitwise_and(cv2.inRange(relief, 0.46, 5.4), cv2.inRange(y, -7.0, 15.0))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    indexes = np.flatnonzero(
        (stats[:, 4] >= 3)
        & (stats[:, 4] * gsd**2 < 115)
        & (stats[:, 2] * gsd < 28)
        & (stats[:, 3] * gsd < 28)
    )
    result = []
    for index in indexes:
        if index == 0:
            continue
        left, top, width, height, count = (int(x) for x in stats[index])
        if left <= 0 or top <= 0 or left + width >= n or top + height >= n:
            continue
        a, b = np.nonzero(labels[top : top + height, left : left + width] == index)
        j, i = a + top, b + left
        d = depth[j, i]
        step = float(np.mean(d)) * pixel
        footprint = count * step**2
        if not (0.022 < footprint < 110.0) or (1.2 < footprint < 1.8):
            continue
        person = footprint <= 1.2
        if person and max(width, height) * step > 2.8:
            continue
        peak = float(y[j, i].max())
        extra = max(3, round((0.82 if person else 1.15) / step))
        local = y[
            max(0, top - extra) : top + height + extra, max(0, left - extra) : left + width + extra
        ]
        lo = float(floor[(top + height // 2) * len(floor) // n, (left + width // 2) * len(floor) // n])
        pavement = local[(local > lo - 0.2) & (local < lo + 0.68)]
        if len(pavement) < 0.12 * local.size:
            continue
        ground = float(np.median(pavement))
        high = peak - ground
        if not ((1.34 < high < 2.23) if person else (0.92 < high < 5.2)):
            continue
        x = p[0] + d * (f[0] + r[0] * ray[i] - u[0] * ray[j])
        z = p[2] + d * (f[2] + r[2] * ray[i] - u[2] * ray[j])
        (cx, cz), sides, _ = cv2.minAreaRect(np.column_stack((x, z)))
        if not (-500 <= cx < 1500 and -700 <= cz < 1300):
            continue
        breadth, length = sorted(s + step for s in sides)
        h = y[j, i] - ground
        metadata = {}
        if person:
            if not (0.18 < length < 1.16 and 0.094 < breadth < 0.86):
                continue
            key, confidence, brim = clothing(
                bgr[j, i], h / high, step**2 * np.mean(d) / max(1, p[1] - peak)
            )
            if confidence < 0.078:
                continue
            metadata["brim_m2"] = round(brim, 4)
        else:
            if not (2.1 < length < 22.0 and 1.12 < breadth < 4.2 and count >= 15):
                continue
            if np.count_nonzero(h > 0.75) < 0.08 * count:
                continue
            points = np.column_stack((x, h, z))
            diag = {}
            scores = score_points(points, diag)
            if not scores or diag["roof_distance"] > 1.35 or diag["level_roof"] > 0.88:
                continue
            key = CODE[scores[0][0]]
            confidence = scores[0][1]
            metadata.update(diag, alternatives={CODE[c]: s for c, s in scores})
        result.append(
            dict(
                kind="person" if person else "vehicle",
                key=key,
                pos=[round(cx, 3), round(ground, 3), round(cz, 3)],
                box=[left, top, left + width, top + height],
                confidence=round(float(confidence), 4),
                size=[round(x, 3) for x in (length, breadth, high)],
                **metadata
            )
        )
    return result
