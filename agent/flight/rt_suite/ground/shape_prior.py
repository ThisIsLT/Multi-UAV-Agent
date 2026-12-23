"""Suggest vehicle codes from a single observed height cloud and the public atlas.

The model receives a shortlist, not a committed detection. No RGB, position,
instance metadata, or scene-specific model files are needed here.
"""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import os
import struct

import numpy as np

if __package__:
    from .catalog import PUBLIC, SCALE as _SCALE
else:
    from .catalog import PUBLIC, SCALE as _SCALE


_ASSETS = Path(os.environ.get("FLEET_VEHICLES", Path(__file__).resolve().parents[2] / "vehicles")).resolve() / "models"
# Approximate uniform conversions for the oversized reference models. Dimensions
# are soft evidence, never an exact lookup or an exclusion threshold.
_ROWS, _COLS = 14, 7  # longitudinal and lateral samples of the upper surface


def _surface(item, seed, cloud=False):
    """Sample projected triangle area and keep the top surface per grid cell."""
    data = (_ASSETS / (item["reference"] + ".glb")).read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+n])
    if doc["nodes"] != [{"mesh": 0}]:
        raise ValueError("Expected a reference mesh without node transforms")

    def array(index):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        offset = 28 + n + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        dtype = np.dtype({5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]])
        dim = {"VEC3": 3, "SCALAR": 1}[a["type"]]
        stride = view.get("byteStride", dim * dtype.itemsize)
        return np.ndarray((a["count"], dim), dtype=dtype, buffer=data,
                          offset=offset, strides=(stride, dtype.itemsize))

    triangles = np.concatenate([
        array(p["attributes"]["POSITION"])[array(p["indices"]).reshape(-1, 3)]
        for p in doc["meshes"][0]["primitives"] if not item.get("bare") or p.get("material")==0
    ])
    a = triangles[:, 0]
    b, c = triangles[:, 1] - a, triangles[:, 2] - a
    normal = np.cross(b,c)
    area = (np.linalg.norm(normal,axis=1) if cloud else abs(normal[:,1])).cumsum(dtype=float)
    rng = np.random.default_rng(seed)
    count = 98304 if cloud else 65536
    idx = area.searchsorted((np.arange(count) + rng.random(count)) * (area[-1]/count))
    u, v = rng.random((2, count, 1), dtype=np.float32)
    reflect = u + v > 1
    u[reflect], v[reflect] = 1 - u[reflect], 1 - v[reflect]
    points = a[idx] + u*b[idx] + v*c[idx]
    points *= _SCALE.get(item["label"], 1.)
    if cloud:return points
    # Fine nadir z-buffer prevents wheels or the chassis underneath the roof
    # from contributing to an upper-surface descriptor.
    ground = points[:, (0, 2)]
    cells = ((ground - ground.min(axis=0)) / .055).astype(int)
    surface = np.zeros(cells.max(axis=0) + 1, dtype=np.float32)
    np.maximum.at(surface, tuple(cells.T), points[:, 1])
    x, z = np.nonzero(surface > .15)
    return np.column_stack((x*.055, surface[x, z], z*.055))


def _aligned(points):
    """Initial PCA direction refined by a trimmed minimum-area rectangle."""
    xz = points[:, (0, 2)]
    xz -= xz.mean(axis=0)
    sample = xz[::max(1, (len(xz)+511)//512)]
    cov = sample.T @ sample
    theta = .5*np.arctan2(2*cov[0, 1], cov[0, 0]-cov[1, 1])
    angles = theta + np.deg2rad([-24, -16, -10, -6, -3, 0, 3, 6, 10, 16, 24])
    axes = np.column_stack((np.cos(angles), np.sin(angles)))
    both = np.vstack((axes, axes[:, ::-1] * [-1, 1]))
    trim = len(sample) // 100
    edges = np.partition(both @ sample.T, (trim, -1-trim), axis=1)
    spans = (edges[:, -1-trim] - edges[:, trim]).reshape(2, -1)
    j = np.argmin(spans[0]*spans[1])
    basis = both[[j, j + len(angles)]]
    if spans[0, j] > spans[1, j]:
        basis = basis[::-1]
    xy = basis @ xz.T
    return np.column_stack((xy[0], points[:, 1], xy[1]))


def _describe(points):
    """Produce size, normalized roof map, and two height profiles."""
    n = len(points)
    trim, top = n // 125, n // 50
    order = np.partition(points, (trim, -1-trim, -1-top), axis=0)
    lo = order[trim]
    span = np.maximum(order[-1-trim] - lo, .10)
    height = order[-1-top, 1]
    x, y, z = points.T
    i = np.clip(((z-lo[2])*(_ROWS/span[2])).astype(int), 0, _ROWS-1)
    j = np.clip(((x-lo[0])*(_COLS/span[0])).astype(int), 0, _COLS-1)
    grid = np.zeros((_ROWS, _COLS))
    np.maximum.at(grid, (i, j), np.minimum(y/height, 1.1))

    def profile(axis):
        count = np.count_nonzero(grid, axis=axis)
        mean = grid.sum(axis=axis) / np.maximum(count, 1)
        return .55*grid.max(axis=axis) + .45*mean

    size = np.array([span[2], span[0], height])
    return size, grid, profile(1), profile(0)


@lru_cache(maxsize=1)
def _atlas():
    """Cache full and partially occluded views, with both travel directions."""
    rows = []
    for item in PUBLIC:
        ref = _surface(item, seed=item["code"])
        x, _, z = ref.T
        # Model missing ends and one-sided views. Penalize partial hypotheses
        # slightly so an uncut roof wins in otherwise ambiguous comparisons.
        for subset, penalty in (
            (ref, 0.), (ref[z >= z.max()*.19], .16), (ref[z <= z.max()*.81], .16),
            (ref[x >= x.max()*.23], .14), (ref[x <= x.max()*.77], .14),
        ):
            size, grid, along, across = _describe(subset)
            for step in (1, -1):
                rows.append((item["code"], penalty, size, grid[::step, ::step],
                             along[::step], across[::step]))
    return tuple(np.stack(col) for col in zip(*rows))


def atlas_rank(points):
    """Return three likely public codes from (X, height above ground, Z) metres.

    For missing or degenerate observations return no evidence.
    """
    p = np.asarray(points, dtype=float)
    if not p.size:
        return []
    if p.ndim != 2 or p.shape[1] != 3:
        raise ValueError("Expected an N x 3 point cloud")
    p = p[np.isfinite(p).all(axis=1) & (p[:, 1] > .15)]
    if len(p) < 6:
        return []
    if len(p) > 3200:
        p = p[np.linspace(0, len(p)-1, 3200, dtype=int)]
    size, grid, along, across = _describe(_aligned(p))
    if min(size[:2]) <= .10:
        return []
    codes, penalty, dimensions, maps, longs, flats = _atlas()
    # Compare log dimensions to allow relative scale error. Width is less
    # reliable than length in oblique views and with mirrors or outriggers.
    delta = np.abs(np.log(size/dimensions))
    score = penalty + np.minimum(delta, .55) @ [3.8, 1.65, 3.25]

    def distance(ref, observation):
        # Missing bins do not vote. Clip large differences caused by curb
        # points, accessory spikes, and partially visible side walls.
        valid = (ref > 0) & (observation > 0)
        axes = tuple(range(1, ref.ndim))
        diff = np.minimum(np.abs(ref-observation), .35)
        return (diff * valid).sum(axis=axes) / np.maximum(valid.sum(axis=axes), 1)

    coverage = np.count_nonzero(grid) / grid.size
    score += (.5+.5*coverage) * (3.2*distance(maps, grid)
                                 + 3.3*distance(longs, along)
                                 + 1.7*distance(flats, across))
    distance_by_code=np.full(len(PUBLIC)+1, np.inf)
    np.minimum.at(distance_by_code,codes,score)
    vote=np.exp(-(distance_by_code-distance_by_code.min())/.1)
    vote/=vote.sum()
    return [[int(k),round(float(vote[k]),4)] for k in np.argsort(-vote)[:3]]

def shortlist(points):
    return [k for k, _ in atlas_rank(points)]
