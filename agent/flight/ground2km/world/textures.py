"""Pack rig textures without distributing source GLBs in the cache."""
from paths import CACHE, HERE
import cv2, json, os, numpy as np, hashlib, struct
from pathlib import Path

people = Path(os.environ.get("FLEET_SHARED", HERE / "assets")) / "processed"
walk = CACHE / "walkers"
for rig in json.loads((walk / "baked.json").read_bytes()):
    key = rig["key"]
    b = (people / (key + ".glb")).read_bytes()
    if hashlib.sha256(b).hexdigest() != rig["sha256"]:
        raise ValueError(key)
    n = struct.unpack_from("<I", b, 12)[0]
    d = json.loads(b[20 : 20 + n])
    start = 28 + n
    tex = []
    for i in rig["textures"]:
        v = d["bufferViews"][d["images"][i]["bufferView"]]
        data = np.frombuffer(
            b, dtype="u1", count=v["byteLength"], offset=start + v.get("byteOffset", 0)
        )
        tex.append(cv2.imdecode(data, cv2.IMREAD_COLOR))
    size = max(max(a.shape[:2]) for a in tex)
    side = rig["columns"] * size
    packed = np.zeros((side, side, 3), np.uint8)
    for i, a in enumerate(tex):
        row, col = divmod(i, rig["columns"])
        packed[row * size : (row + 1) * size, col * size : (col + 1) * size] = cv2.resize(
            a, (size, size)
        )
    print(key, side)
    cv2.imwrite(str(walk / (key + ".png")), packed)
