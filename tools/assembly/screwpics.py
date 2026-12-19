"""One 3D picture per screw type of the guide, drawn to standard sizes (ISO 4762 cap head, ISO 10642 countersunk).
    uv run --no-project --python 3.12 --with pyvista --with pillow python tools/assembly/screwpics.py portal/public/assembly/screws"""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pyvista as pv
from guide import guide

#          head diameter, head height, key, thread pitch
CAP = {2.5: (4.5, 2.5, 2, 0.45), 3: (5.5, 3, 2.5, 0.5), 4: (7, 4, 3, 0.7), 5: (8.5, 5, 4, 0.8)}
CSK = {3: (6.0, 1.7, 2, 0.5)}
N = 96
TH = np.linspace(0, 2 * math.pi, N, endpoint=False)


def rings(rs):
    """Surface through rings of points (each N x 3)."""
    v = np.vstack(rs); f = []
    for k in range(len(rs) - 1):
        for i in range(N): j = (i + 1) % N; f += [4, k * N + i, k * N + j, (k + 1) * N + j, (k + 1) * N + i]
    return pv.PolyData(v, np.array(f))


circle = lambda r, z: np.c_[r * np.cos(TH), r * np.sin(TH), np.full(N, z)]
def hexagon(s, z): r = s / 2 / np.cos((TH + math.pi / 6) % (math.pi / 3) - math.pi / 6); return np.c_[r * np.cos(TH), r * np.sin(TH), np.full(N, z)]


def screw(d, length, csk):
    """Head up; z = 0 under the head (cap head) or at the top face (countersunk, whose length includes the head)."""
    dk, k, s, pitch = (CSK if csk else CAP)[d]; top = 0.0 if csk else k; deep = 1.1 if csk else 0.5 * k; c = 0.0 if csk else 0.06 * d
    socket = [circle(0.01, top - deep), hexagon(s, top - deep), hexagon(s, top)]
    head = socket + [circle(dk / 2 - c, top)] + ([circle(dk / 2, top - 0.25), circle(d / 2, -k)] if csk else [circle(dk / 2, top - c), circle(dk / 2, 0), circle(d / 2, 0)])
    z = -k if csk else 0.0; prof = []; dr = 0.54 * pitch
    while z - pitch > -length + 0.5 * pitch:                              # thread as closed rings at the true pitch
        prof += [(d / 2 - dr, z - 0.1 * pitch), (d / 2, z - 0.45 * pitch), (d / 2, z - 0.6 * pitch)]; z -= pitch
    flat = [circle(r, q) for r, q in prof] + [circle(d / 2 - dr, -length + 0.4 * pitch), circle(d / 2 - dr - 0.3, -length), circle(0.01, -length)]
    return rings(head), rings([head[-1]] + flat)


if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); kinds = sorted({(q["size"], q["head"]) for s in guide() for q in s["screws"]})
    p = pv.Plotter(off_screen=True, window_size=(480, 216), lighting="light kit"); p.enable_anti_aliasing("ssaa")
    for size, head in kinds:
        d, n = size[1:].split(" x "); csk = head == "countersunk"; p.clear_actors(); p.set_background("#e4e9ee", top="#fbfcfd")
        for m in screw(float(d), float(n), csk):
            p.add_mesh(m.compute_normals(split_vertices=True, feature_angle=25), color="#8d949e", specular=0.6, specular_power=20, ambient=0.1)
        z0, z1 = -float(n), 0 if csk else float(d); c = np.array([0, 0, (z0 + z1) / 2]); dist = 58.0                             # one scale for all, so sizes compare
        view = np.array([0.80, 0.0, 0.60]); up = np.array([0.0, 1.0, 0.12]); p.camera.position, p.camera.focal_point, p.camera.up, p.camera.view_angle = c + dist * view, c, up, 24.0; p.camera.clipping_range = (5, 400)
        p.render(); from PIL import Image; Image.fromarray(p.screenshot(None, return_img=True)).save(out / f"M{d}x{n}{'-csk' if csk else ''}.jpg", quality=90)
    print(len(kinds), "screw pictures")
