"""Can a part really slide into place? Moves parts out of the built robot in small steps and measures the overlap with what is already there.
Shapes: portal/public/models/humanoid_streamlined.glb (mm, as built). Overlap of the built pose itself (touching faces) is not counted."""
import json, struct
from pathlib import Path
import numpy as np, manifold3d as m3

ROOT = Path(__file__).resolve().parents[2]
GLB = ROOT / "portal/public/models/humanoid_streamlined.glb"
LEAN = None


def glb(path=GLB):
    """{part: (points, triangles, colour)} in mm, z up."""
    b = path.read_bytes(); n = struct.unpack("<I", b[12:16])[0]; g, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]; t = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
        k = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        return np.frombuffer(blob, t, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
    out = {}
    for nd in g["nodes"]:
        if "mesh" not in nd: continue
        M = np.array(nd.get("matrix", np.eye(4).ravel())).reshape(4, 4).T; V, F, k, c = [], [], 0, None
        for pr in g["meshes"][nd["mesh"]]["primitives"]:
            v = acc(pr["attributes"]["POSITION"]) @ M[:3, :3].T + M[:3, 3]; V.append(v); F.append(acc(pr["indices"]).reshape(-1, 3).astype(np.int64) + k); k += len(v)
            c = c or g["materials"][pr["material"]].get("pbrMetallicRoughness", {}).get("baseColorFactor", [.8, .8, .8, 1])
        out[nd["name"]] = (np.vstack(V), np.vstack(F), c)
    return out


def solid(v, f):
    """Watertight body from a drawn mesh: corner points repeated per face are merged first."""
    for tol in (1e-3, 1e-2, 5e-2, 0.1, 0.2, 0.35):
        q, inv = np.unique(np.round(v / tol).astype(np.int64), axis=0, return_inverse=True); ff = inv.reshape(-1)[f]
        ff = ff[(ff[:, 0] != ff[:, 1]) & (ff[:, 1] != ff[:, 2]) & (ff[:, 2] != ff[:, 0])]
        o = m3.Manifold(m3.Mesh64((q * tol).astype(np.float64), ff.astype(np.uint64)))
        if o.status() == m3.Error.NoError and not o.is_empty(): return o
    return None


class Robot:
    def __init__(self, dump=None):
        """`dump`: file written by dump.py (current CAD); without it the website's model."""
        if dump:
            import pickle
            self.info = pickle.load(open(dump, "rb")); self.mesh = {k: (np.array(d["v"], float), np.array(d["f"], np.int64), d["colour"]) for k, d in self.info.items()}
        else: self.mesh = glb()
        self.body = {k: solid(v, f) for k, (v, f, _) in self.mesh.items()}
        self.bad = [k for k, b in self.body.items() if b is None]

    def join(self, names): return m3.Manifold.batch_boolean([self.body[n] for n in names if self.body[n]], m3.OpType.Add)

    def overlap(self, move, there, path, step=4.0):
        """Largest extra overlap (mm3) while `move` leaves along `path` (list of vectors, mm, in order), and how far along it happens."""
        a, b = (self.join(x) if isinstance(x, (list, tuple, set)) else x for x in (move, there)); base = (a ^ b).volume(); worst, at, p, gone = 0.0, 0.0, np.zeros(3), 0.0
        for leg in path:
            leg = np.array(leg, float); n = max(1, int(np.ceil(np.linalg.norm(leg) / step)))
            for k in range(1, n + 1):
                q = p + leg * k / n; o = (a.translate(tuple(q)) ^ b).volume()
                if o - base > worst: worst, at = o - base, gone + np.linalg.norm(leg) * k / n
            p = p + leg; gone += np.linalg.norm(leg)
        return round(worst, 1), round(at, 1)
