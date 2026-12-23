"""Render both input surveys from the Tokyo geometry cache without a browser."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "flight16x48"))
from airtiles import CACHE, TOKYO, load


def render(ctx, rows, n, x0, z0, extent):
    import moderngl as gl
    # Every urban triangle projects onto the highest surface in the cell.
    vertex = """#version 330
    in vec3 position;
    in float layer;
    out float height;
    flat out float road;
    uniform vec2 origin;
    uniform float width;
    void main() {
        vec2 uv = (position.xz - origin) / width;
        gl_Position = vec4(uv*2.0 - 1.0, 0.90-position.y/360.0, 1.0);
        height = position.y;
        road = layer == 1.0 ? 7.0 : 0.0;
    }"""
    fragment = """#version 330
    in float height;
    flat in float road;
    layout(location=0) out vec2 result;
    void main() { result = vec2(height, road); }"""
    if n == 3400:
        vertex = vertex.replace("(position.xz - origin) / width", "(position.xz-vec2(-100.,-50.))/1700.")
    program = ctx.program(vertex_shader=vertex, fragment_shader=fragment)
    if "origin" in program:
        program["origin"].value = (x0, z0)
        program["width"].value = extent
    texture = ctx.texture((n, n), 2, dtype="f4")
    depth = ctx.depth_renderbuffer((n, n))
    fbo = ctx.framebuffer(texture, depth)
    fbo.use()
    fbo.clear(red=-200., depth=1.)
    ctx.enable_only(gl.DEPTH_TEST)
    try:
        for tile in rows:
            raw = (CACHE / tile["key"]).read_bytes()
            if len(raw) != tile["n"] * 52:
                raise ValueError("Unexpected triangle buffer dimensions")
            vbo = ctx.buffer(raw)
            vao = ctx.vertex_array(program, [(vbo, "3f 32x 1f 4x", "position", "layer")])
            vao.render()
            vao.release()
            vbo.release()
        values = np.frombuffer(fbo.read(components=2, dtype="f4"), dtype="f4").reshape(n, n, 2)
        return values[:, :, 0].copy(), values[:, :, 1].astype("uint8")
    finally:
        fbo.release()
        texture.release()
        depth.release()
        program.release()


def air(ctx, rows):
    # Preserve the original 0.5 m safety surface including the 100 m outer margin.
    meta = json.loads((TOKYO / "tiles/tokyo/manifest.json").read_bytes())
    terrain = meta["terrain"]
    n, x0, z0, scale = 3400, -100., -50., 2.
    x = x0 + (np.arange(n, dtype="f4") + .5) / scale
    z = z0 + (np.arange(n, dtype="f4") + .5) / scale
    grid = np.fromfile(TOKYO / "tiles/tokyo" / terrain["file"], dtype="f4")
    grid = grid.reshape(terrain["h"], terrain["w"])
    ground = cv2.remap(grid, *np.meshgrid((x-terrain["x0"])/terrain["step"],
                                         (z-terrain["z0"])/terrain["step"]), cv2.INTER_LINEAR)
    h, _ = render(ctx, rows, n, x0, z0, 1700.)
    surface = np.maximum(h, ground)
    if not np.isfinite(surface).all() or (h[200:3200,200:3200] < -100).any():
        raise ValueError("Incomplete coverage inside the 1,500 m air simulation")
    return dict(height=surface, x0=x0, z0=z0, scale=scale)


def ground(ctx, rows):
    # Placement only consumes a road mask. The historical survey used a
    # separate semantic renderer. These meshes may produce different locations.
    height, classes = render(ctx, rows, 2048, 200., 475., 1050.)
    if np.any(height < -100) or not (classes == 7).any():
        raise ValueError("Incomplete ground survey or missing road geometry")
    return dict(height=height, classes=classes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("domain", choices=("air", "ground", "both"))
    p.add_argument("--output", type=Path, default=Path(os.environ.get("FLEET_DATA", "data")))
    a = p.parse_args()
    try:
        import moderngl as gl
    except ImportError:
        p.error("Install requirements-full.txt to build the Tokyo surveys.")
    jobs = [("air", "tokyo1700.npz", air), ("ground", "ground/tokyo.npz", ground)]
    jobs = [job for job in jobs if a.domain in ("both", job[0])]
    if any((a.output / path).exists() for _, path, _ in jobs):
        p.error("A requested raster exists. Choose an empty output directory.")
    rows = load()
    ctx = gl.create_standalone_context(require=330)
    try:
        for name, path, task in jobs:
            result = task(ctx, rows)
            target = a.output / path
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as stream:
                np.savez_compressed(stream, **result)
            print(name, result["height"].shape, hashlib.sha256(target.read_bytes()).hexdigest())
    finally:
        ctx.release()


if __name__ == "__main__":
    main()

