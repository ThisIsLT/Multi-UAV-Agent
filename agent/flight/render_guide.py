"""CPU reference gallery. Rasterize each studio GLB twice with independent depth tests."""
from pathlib import Path
import argparse
import os
import sys
import hashlib
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "rt_suite"))
from ground.catalog import PUBLIC
from ground.assets import read_model, LIBRARY

W, H = 428, 198
CANVAS = (247, 249, 251)


def normalize(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def project(mesh, eye, across):
    vertex, faces, texture = mesh
    n, m = 414, 214
    forward = normalize(np.asarray(eye, dtype="f"))
    right = normalize(np.asarray(across, dtype="f"))
    basis = np.stack((right, np.cross(right, forward), forward))
    points = vertex[:, :3] @ basis.T
    low, high = points.min(0), points.max(0)
    points -= (low + high) * .5
    points *= min((n - 26) / (high[0] - low[0]), (m - 18) / (high[1] - low[1]))
    points[:, :2] += [n * .5, m * .5]
    colors = np.full((m * n, 3), CANVAS, dtype=np.uint8)
    depth = np.full(m * n, -np.inf)
    sun = normalize(np.array([.6, .85, -.25], dtype="f"))
    half = normalize(sun + forward)
    indices = faces.reshape(-1, 3)
    for i in range(0, len(indices), 1024):
        ids = indices[i:i + 1024]
        triangles = points[ids]
        lower = np.ceil(triangles.min(1)[:, :2]).astype(int)
        upper = np.floor(triangles.max(1)[:, :2]).astype(int)
        width, height = (upper - lower + 1).T
        counts = width * height
        owner = np.repeat(np.arange(len(ids)), counts)
        offset = np.arange(len(owner)) - (np.cumsum(counts) - counts)[owner]
        x = lower[owner, 0] + offset % width[owner]
        y = lower[owner, 1] + offset // width[owner]
        a, b, c = triangles.transpose(1, 2, 0)
        dx, dy = x - a[0, owner], y - a[1, owner]
        e, f = b - a, c - a
        determinant = (e[0]*f[1] - e[1]*f[0])[owner]
        with np.errstate(invalid="ignore", divide="ignore"):
            u = (dx*f[1, owner] - dy*f[0, owner]) / determinant
            v = (dy*e[0, owner] - dx*e[1, owner]) / determinant
        keep = (u >= 0) & (v >= 0) & (u + v <= 1)
        index = (x + n * y)[keep]
        owner, u, v = owner[keep], u[keep], v[keep]
        weights = np.stack((1-u-v, u, v), axis=-1).astype("f")
        z = np.einsum("ij,ij->i", triangles[owner, :, 2], weights)
        np.maximum.at(depth, index, z)
        keep = z >= depth[index]
        if not keep.any():
            continue
        attrs = np.einsum("ijk,ij->ik", vertex[ids[owner[keep]], 3:], weights[keep])
        normal = normalize(attrs[:, :3])
        normal[(normal @ forward) < 0] *= -1
        uv = (attrs[:, 3:5] * [texture.shape[1], texture.shape[0]]).astype(int)
        paint = texture[uv[:, 1] % texture.shape[0], uv[:, 0] % texture.shape[1], ::-1].astype("f")
        addon = attrs[:, 5] >= 0
        paint[addon] = np.power(attrs[addon, 5:].clip(0, 1), .454545) * 255
        light = .71 + .29 * np.maximum(0, normal @ sun)
        specular = 16 * np.maximum(0, normal @ half) ** 24
        shaded = paint * light[:, None] + specular[:, None]
        colors[index[keep]] = shaded.clip(0, 255).astype("u1")
    return cv2.resize(colors.reshape(m, n, 3), (207, 107), interpolation=cv2.INTER_AREA)


def font(names, size):
    for path in names:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    raise RuntimeError("Install DejaVu Sans or Segoe UI for gallery labels.")


def main(out):
    title = font(["segoeuib.ttf", "DejaVuSans-Bold.ttf"], 20)
    body = font(["segoeui.ttf", "DejaVuSans.ttf"], 16)
    canvas = Image.new("RGB", (W*5, H*8), "#e9eff2")
    draw = ImageDraw.Draw(canvas)
    sources = {v["key"]:v["sha256"] for v in json.loads((ROOT/"config/vehicles.json").read_bytes())}
    for idx, row in enumerate(PUBLIC):
        x, y = (idx % 5) * W, (idx // 5) * H
        draw.rectangle((x, y, x+W-2, y+H-2), fill=CANVAS)
        draw.text((x+13, y+4), f'{idx+1:02d}', font=title, fill="#00786a")
        draw.text((x+54, y+4), row["name"], font=title, fill="#132a41")
        key = row["reference"]
        if hashlib.sha256((LIBRARY / "models" / (key + ".glb")).read_bytes()).hexdigest() != sources[key]:
            raise ValueError("Unexpected studio mesh digest for " + key)
        mesh = read_model(key)
        for j, (eye, right) in enumerate([([0, 1, 0], [0, 0, -1]), ([1, .59, .58], [.58, 0, -1])]):
            canvas.paste(Image.fromarray(project(mesh, eye, right)), (x+4+j*211, y+34))
        lines = [""]
        for word in row["feature"].split():
            test = (lines[-1] + " " + word).strip()
            if draw.textlength(test, font=body) > W-27:
                lines.append(word)
            else:
                lines[-1] = test
        assert len(lines) <= 2
        for j, text in enumerate(lines):
            draw.text((x+13, y+145+j*21), text, fill="#354b61", font=body)
        print(f"{idx+1:02d} {row['name']}", flush=True)
    draw.text((W*3+26, H*7+53), "Vehicle reference guide", fill="#132a41", font=title)
    draw.text((W*3+26, H*7+89), "38 classes    /    Top and oblique views    /    Each model scaled to fit", fill="#354b61", font=body)
    draw.text((W*3+26, H*7+118), "Source models from Mint, CC0 1.0", fill="#354b61", font=body)
    if out.exists():
        raise FileExistsError("Choose a fresh gallery file.")
    canvas.save(out, format="JPEG", quality=92, subsampling=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
