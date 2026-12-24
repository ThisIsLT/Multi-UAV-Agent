"""Quarter-metre raster from the fixed city mesh. No actors are present."""
import numpy as np, cv2, json
from paths import CACHE, X0, Z0, L, PPM

N = L * PPM


def heightfield():
    import moderngl as gl

    c = gl.create_standalone_context(require=330)
    prog = c.program(
        vertex_shader="""#version 330
    in vec3 p;
    in float layer;
    out float y;
    uniform bool groundOnly;
    void main(){
        y=p.y;
        vec2 point=(p.xz-vec2(-500.,-700.))/1000.-1.;
        gl_Position=vec4(point,groundOnly && layer>=2. ? 2. : .90-p.y/360.,1.);
    }""",
        fragment_shader="""#version 330
    in float y;
    out float result;
    void main(){result=y;}""",
    )
    size = N // 2
    fb = c.framebuffer([c.texture((size, size), 1, dtype="f4")], c.depth_renderbuffer((size, size)))
    fb.use()
    c.enable_only(gl.DEPTH_TEST)
    rows = json.loads((CACHE / "geometry.json").read_bytes())
    for k in (True, False):
        fb.clear(red=-200.0, depth=1.0)
        prog["groundOnly"].value = k
        for r in rows:
            a = np.fromfile(CACHE / r["key"], "f4").reshape(-1, 13)
            if k:
                a = a[a[:, 11] < 2]
            vbo = c.buffer(a)
            va = c.vertex_array(prog, [(vbo, "3f 32x 1f 4x", "p", "layer")])
            va.render()
            va.release()
            vbo.release()
        val = np.frombuffer(fb.read(components=1, dtype="f4"), "f4").reshape(size, size)
        print("height", k, val.min(), val.max(), (val < -100).sum(), float(np.median(val)))
        if (val < -100).any():
            raise RuntimeError("Incomplete ground mesh")
        np.save(CACHE / ("terrain.npy" if k else "skyline.npy"), val)
    c.release()


def masks():
    def layer():
        return np.zeros((N, N), np.uint8)

    road, walk, block, water, isle = layer(), layer(), layer(), layer(), layer()
    types = {1: road, 2: walk, 3: isle, 7: water, 10: block}
    for r in json.loads((CACHE / "geometry.json").read_bytes()):
        for kind, poly in json.loads((CACHE / r["key"].replace(".bin", ".json")).read_bytes()):
            paths = [
                np.rint((np.reshape(ring, (-1, 2)) - [X0, Z0]) * PPM - 0.5).astype("i4")
                for ring in poly
                if len(ring) >= 6
            ]
            if paths:
                cv2.fillPoly(types[kind], paths, 1)
    h = np.load(CACHE / "terrain.npy")
    y = np.load(CACHE / "skyline.npy")
    building = (y - h > 0.4).astype("uint8")
    print("building, road, sidewalk, water", *[a.mean() for a in (building, road, walk, water)])
    no = block | cv2.resize(building, (N, N), interpolation=cv2.INTER_NEAREST) | water | isle
    walk[no > 0] = 0
    road[(no | walk) > 0] = 0
    for a, name in [(road, "road"), (walk, "walk")]:
        cv2.imwrite(str(CACHE / (name + ".png")), a * 255)

    def shrink(a):
        return cv2.resize(a.astype("f4"), (L, L), interpolation=cv2.INTER_AREA)

    def skyline(a):
        return a.reshape(L, 2, L, 2).max(axis=(1, 3))

    m = np.full((L, L, 3), [225, 230, 224], np.uint8)
    m[shrink(water) > 0.4] = [195, 167, 125]
    m[shrink(road) > 0.4] = [178, 175, 172]
    m[shrink(walk) > 0.4] = [213, 209, 208]
    y1 = skyline(y)
    h1 = shrink(h)
    buildings = (shrink(block) > 0.3) | (y1 - h1 > 1.5)
    m[buildings] = [235, 237, 241]
    m[(cv2.dilate(buildings.astype("uint8"), np.ones((3, 3), "uint8")) == 1) & (~buildings)] = [
        155,
        158,
        164,
    ]
    cv2.imwrite(str(CACHE / "map.png"), m)
    np.savez(
        CACHE / "survey.npz",
        terrain=h1,
        roof=y1,
        road=shrink(road) > 0.45,
        walk=shrink(walk) > 0.45,
    )


if __name__ == "__main__":
    heightfield()
    masks()
