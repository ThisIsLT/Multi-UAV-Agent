"""Headless Tokyo RGB-D renderer. Read evaluator IDs only in recording/audit code."""
import json, math, os, sys, struct
import cv2, numpy as np, moderngl as glmod
from .paths import CACHE, TOKYO, FLIGHT

sys.path.insert(0, str(FLIGHT))
os.environ.setdefault("FLEET_TOKYO", str(TOKYO.parent))
from rt_suite.ground.airshaders import terrain, shade, city, sky_v, sky_f, common
from rt_suite.ground.assets import read_model, vehicle_f
from rt_suite.ground.placement import LIBRARY
from rt_suite.ground.render import ortho
from . import contact


def gl(s):
    return "#version 330\n" + s.replace("vec2(600,960)", "vec2(500,300)").replace("/520.", "/2440.")


def with_ids(s):
    return s.replace(
        "void main(){", "layout(location=2) out float identity;\nvoid main(){identity=0.;"
    )


display = (FLIGHT / "flight16x48/display.glsl").read_text(encoding="ascii")
city = with_ids(city.split("void main()")[0] + display.replace("*.00016", "*.000075"))
sky_f = with_ids(sky_f.replace("vec3(.26,.55,.83)", "vec3(.29,.52,.75)"))
geometry = (
    common
    + """
uniform vec4 pose;
uniform vec2 slope;
uniform float size;
in vec3 point;
mat3 orientation(){
    float c=cos(pose.w),s=sin(pose.w);
    vec3 f=normalize(vec3(s,slope.y,c));
    vec3 r=vec3(c,slope.x,-s);
    vec3 normal=normalize(cross(f,r));
    return mat3(cross(normal,f),normal,f);
}
"""
)
actor_v = (
    geometry
    + """
in vec3 norm,shade;
in vec2 uv;
uniform vec3 fabric;
out vec3 paint;
out vec2 tc;
out vec3 n,w;
out float localY;
void main(){
    mat3 rot=orientation();
    w=pose.xyz+rot*point*size;
    n=rot*norm;
    tc=uv;localY=point.y;
    paint=shade;
    if(shade.x < -3.5)paint=fabric;

    gl_Position=project(w);
}
"""
)
shadow_v = (
    geometry
    + """
void main(){gl_Position=vec4(2.*shadowCoord(pose.xyz+orientation()*point*size)-1.,1.);}
"""
)
actor_f = with_ids(vehicle_f).replace("identity=0.;", "identity=label;")
actor_f = actor_f.replace("in vec2 tc;", "in vec2 tc;in float localY;uniform vec3 fabric;")
actor_f = actor_f.replace(
    "float lit=texture",
    "if(paint.x < -2.5)a=pow(localY>.5?fabric:vec3(.031,.039,.058),vec3(.454545));float lit=texture",
)


def original_texture(key, texture):
    if max(texture.shape[:2]) < 512:
        return texture
    b = (LIBRARY / "models" / (key + ".glb")).read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    d = json.loads(b[20 : 20 + n])
    start = 28 + n
    prim = d["meshes"][0]["primitives"][0]
    ref = d["materials"][prim["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    v = d["bufferViews"][d["images"][d["textures"][ref]["source"]]["bufferView"]]
    data = np.frombuffer(
        b, dtype="u1", count=v["byteLength"], offset=start + v.get("byteOffset", 0)
    )
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


class World:
    """Instantiate once per case. Call begin(time_seconds) before camera(view)."""

    def _texture(self, img):
        tex = self.ctx.texture(
            (img.shape[1], img.shape[0]),
            3,
            cv2.cvtColor(img, cv2.COLOR_BGR2RGB).tobytes(),
            alignment=1,
        )
        tex.repeat_x = tex.repeat_y = False
        tex.build_mipmaps()
        tex.anisotropy = min(8.0, self.ctx.max_anisotropy)
        return tex

    def _atlas(self, name):
        if not name:
            return self.null
        file = TOKYO / "tiles/tokyo" / name
        a = cv2.imread(str(file))
        if a is None:
            raise FileNotFoundError(file)
        return self._texture(a)

    def _shape(self, key):
        c = self.ctx
        if key in self.rigs:
            rig = self.rigs[key]
            folder = CACHE / "walkers"
            samples = np.memmap(
                folder / (key + ".f32"),
                mode="r",
                dtype="f4",
                shape=(rig["frames"], rig["vertices"], 11),
            )
            idx = np.fromfile(folder / (key + ".u32"), "u4")
            texture = cv2.imread(str(folder / (key + ".png")))
            body = rig["bodyIndices"]
        else:
            vertices, idx, texture = read_model(key)
            texture = original_texture(key, texture)
            samples = vertices[None, ...]
            body = idx.size
        tex = self._texture(texture)
        ibo = c.buffer(idx)
        shapes = []
        for arr in samples:
            vbo = c.buffer(arr)
            mesh = c.vertex_array(
                self.hull, [(vbo, "3f 3f 2f 3f", "point", "norm", "uv", "shade")], ibo
            )
            shadow = c.vertex_array(self.depth_only, [(vbo, "3f 32x", "point")], ibo)
            shapes.append((mesh, shadow))
        return shapes, tex, body, idx.size

    def __init__(self, mode, side=1024, include_ids=True):
        self.include_ids = include_ids
        if mode not in ("static", "moving"):
            raise ValueError(mode)
        self.actors = json.loads((CACHE / (mode + ".json")).read_bytes())
        self.timeline = np.load(CACHE / (mode + ".npy"), mmap_mode="r")
        self.rigs = {r["key"]: r for r in json.loads((CACHE / "walkers/baked.json").read_bytes())}
        self.mode = mode
        self.side = side
        self.current = None
        self.ctx = c = glmod.create_standalone_context(require=330)
        self.info = {"renderer": c.info["GL_RENDERER"], "version": c.info["GL_VERSION"]}
        self.back = back = c.program(vertex_shader=gl(sky_v), fragment_shader=gl(sky_f))
        self.floor = floor = c.program(vertex_shader=gl(terrain), fragment_shader=gl(city))
        self.hull = hull = c.program(vertex_shader=gl(actor_v), fragment_shader=gl(actor_f))
        zonly = c.program(vertex_shader=gl(shade), fragment_shader=gl("void main(){}"))
        self.sky = c.vertex_array(back, [])
        ortho_img, bounds = ortho()
        self.ortho = self._texture(ortho_img)
        self.null = self._texture(np.full((8, 8, 3), 132, np.uint8))
        floor["orthoMap"].value = bounds
        for i, key in enumerate(("ortho", "wall", "roof", "shadow")):
            floor[key].value = i
        hull["shadow"].value = 3
        hull["diffuse"].value = 4
        shadow_size = 8192
        self.sunmap = c.depth_texture((shadow_size, shadow_size))
        self.sunmap.repeat_x = self.sunmap.repeat_y = False
        sunpass = c.framebuffer(depth_attachment=self.sunmap)
        sunpass.use()
        sunpass.clear(depth=1.0)
        c.enable_only(glmod.DEPTH_TEST)
        self.tiles = []
        boxes = []
        records = json.loads((CACHE / "geometry.json").read_bytes())
        for tile in records:
            arr = np.fromfile(CACHE / tile["key"], dtype="f4").reshape(-1, 13)
            xyz = arr[:, :3]
            boxes.append((xyz.min(axis=0), xyz.max(axis=0)))
            vbo = c.buffer(arr)
            va = c.vertex_array(
                floor,
                [(vbo, "3f 3f 3f 2f 1f 1f", "point", "norm", "albedo", "uv", "kind", "scale")],
            )
            vr = c.vertex_array(zonly, [(vbo, "3f 40x", "point")])
            vr.render()
            vr.release()
            self.tiles.append((va, self._atlas(tile.get("walls")), self._atlas(tile.get("atlas"))))
        self.info.update(
            triangles=sum(t["n"] for t in records) // 3,
            buildings=sum(t["buildings"] for t in records),
            tiles=len(records),
        )
        self.boxes = np.array(boxes)
        self.centers = self.boxes.mean(axis=1)
        self.sizes = (self.boxes[:, 1] - self.boxes[:, 0]) * 0.5
        self.sunpass = sunpass
        self.zonly = zonly
        self.fbo = c.framebuffer(
            [
                c.texture((side, side), 4),
                c.texture((side, side), 1, dtype="f4"),
                c.texture((side, side), 1, dtype="f2"),
            ],
            c.depth_renderbuffer((side, side)),
        )
        self.fbo.use()
        self.contact = c.program(
            vertex_shader=gl(contact.vertex), fragment_shader=gl(contact.fragment)
        )
        self.contact["axisDepth"].value = 5
        self.quad = c.vertex_array(self.contact, [])
        self.colorpass = c.framebuffer([self.fbo.color_attachments[0]])
        self.raw = np.empty((side, side, 4), np.uint8)
        self.z = np.empty((side, side), np.float32)
        self.idbuffer = np.empty((side, side), np.float16)
        self.depth_only = c.program(vertex_shader=gl(shadow_v), fragment_shader=gl("void main(){}"))
        self.instances = []
        shapes = {}
        for i, obj in enumerate(self.actors):
            key = obj["key"]
            if key not in shapes:
                shapes[key] = self._shape(key)
            frames, tex, base, total = shapes[key]
            rgb = (np.array(list(bytes.fromhex(obj.get("shirt", "808080")))) / 255.0) ** 2.2
            rate = (
                self.rigs[key]["duration"] * self.rigs[key]["walkSpeed"]
                if key in self.rigs
                else 1.0
            )
            speed = (
                0.0
                if mode == "static"
                else float(
                    np.linalg.norm(self.timeline[1, i, [0, 2]] - self.timeline[0, i, [0, 2]]) * 10
                )
            )
            self.instances.append(
                (
                    frames,
                    tex,
                    obj["scale_xyz"][0],
                    total if obj.get("wide_brim") else base,
                    tuple(rgb),
                    obj.get("phase", 0.0),
                    speed / rate,
                )
            )
        self.radius = np.array(
            [np.linalg.norm([*a["half_xz"], a["extent_xyz"][1]]) for a in self.actors]
        )
        self.info.update(glbs=len(shapes))
        self.vehicle_sunmap = c.depth_texture((shadow_size, shadow_size))
        self.vehicle_sunmap.repeat_x = self.vehicle_sunmap.repeat_y = False
        self.sunbuffer = c.framebuffer(depth_attachment=self.vehicle_sunmap)

    def begin(self, t):
        if self.mode == "static":
            t = 0.0
        if t == self.current:
            return
        if not 0.0 <= t <= 60.0:
            raise ValueError("Moving case covers [0,60] s")
        self.current = t
        k = int(t * 10.0)
        alpha = t * 10.0 - k
        row = (
            self.timeline[k]
            if alpha < 1e-7
            else (1 - alpha) * self.timeline[k] + alpha * self.timeline[k + 1]
        )
        self.poses = row[:, :4]
        self.ctx.copy_framebuffer(self.sunbuffer, self.sunpass)
        self.sunbuffer.use()
        prog = self.depth_only
        self.visible = []
        for pose, (frames, tex, size, count, rgb, phase, hz) in zip(row, self.instances):
            mesh, shadow = frames[int((phase + t * hz) * len(frames) + 0.5) % len(frames)]
            position = tuple(pose[:4])
            slope = tuple(pose[4:])
            prog["pose"].value = position
            prog["slope"].value = slope
            prog["size"].value = size
            shadow.render(vertices=count)
            self.visible.append((mesh, tex, position, slope, size, count, rgb))
        self.fbo.use()
        self.ortho.use(0)
        self.vehicle_sunmap.use(3)

    def camera(self, v):
        if self.current is None:
            raise RuntimeError("Call begin(t) before camera(view)")
        p, a = (np.asarray(v[k], float) for k in ("pos", "aim"))
        f = a - p
        f /= np.linalg.norm(f)
        r = (
            np.cross(f, [0.0, 1.0, 0.0])
            if v.get("level") and np.hypot(f[0], f[2]) > 1e-3
            else np.cross(f, [0.0, 0.0, -1.0])
        )
        if np.linalg.norm(r) < 1e-7:
            r = np.cross(f, [0.0, 1.0, 0.0])
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        z = 1 / math.tan(math.radians(v["fov"] * 0.5))
        for prog in (self.floor, self.hull, self.back, self.contact):
            prog["right"].value = tuple(r)
            prog["up"].value = tuple(u)
            prog["forward"].value = tuple(f)
            prog["focal"].value = z
        self.floor["eye"].value = self.hull["eye"].value = self.contact["eye"].value = tuple(p)
        self.fbo.clear(depth=1.0)
        self.ctx.disable(glmod.DEPTH_TEST)
        self.sky.render(vertices=3)
        self.ctx.enable(glmod.DEPTH_TEST)
        normals = np.stack([f, f + z * r, f - z * r, f + z * u, f - z * u, -f])
        d = (self.centers - p) @ normals.T + self.sizes @ np.abs(normals).T
        d[:, -1] += 580.0
        for i in np.flatnonzero(d.min(1) >= 0):
            va, w, b = self.tiles[i]
            w.use(1)
            b.use(2)
            va.render()
        d = (self.poses[:, :3] - p) @ normals.T + self.radius[:, None] * np.linalg.norm(
            normals, axis=1
        )
        d[:, -1] += 580.0
        indices = np.flatnonzero(d.min(1) >= 0)
        for i in indices:
            mesh, tex, position, slope, size, count, rgb = self.visible[i]
            self.hull["pose"].value = position
            self.hull["slope"].value = slope
            self.hull["size"].value = size
            self.hull["fabric"].value = rgb
            self.hull["label"].value = float(i + 1)
            tex.use(4)
            mesh.render(vertices=count)
        if len(indices):
            self.colorpass.use()
            self.ctx.enable_only(glmod.BLEND)
            self.ctx.blend_func = (glmod.ZERO, glmod.SRC_COLOR)
            self.fbo.color_attachments[1].use(5)
            for i in indices:
                actor = self.actors[i]
                self.contact["base"].value = self.visible[i][2]
                self.contact["pitch"].value = self.visible[i][3]
                self.contact["halfSize"].value = (
                    tuple(actor["half_xz"]) if actor["kind"] == "vehicle" else (0.35, 0.45)
                )
                self.quad.render(glmod.TRIANGLE_STRIP, vertices=4)
            self.ctx.enable_only(glmod.DEPTH_TEST)
            self.fbo.use()
        self.fbo.read_into(self.raw, components=4, attachment=0, alignment=1)
        self.fbo.read_into(self.z, components=1, attachment=1, dtype="f4", alignment=1)
        if self.include_ids:
            self.fbo.read_into(self.idbuffer, components=1, attachment=2, dtype="f2", alignment=1)
        dep = cv2.flip(cv2.multiply(self.z, 100.0, dtype=cv2.CV_16U), 0)
        img = cv2.flip(cv2.cvtColor(self.raw, cv2.COLOR_RGBA2BGR), 0)
        return img, dep, self.idbuffer[::-1].astype(np.uint16) if self.include_ids else None

    def close(self):
        if self.ctx:
            self.ctx.release()
            self.ctx = None
