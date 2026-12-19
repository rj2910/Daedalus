"""Where a solved piece is worst: clusters of nodes above a share of the peak. uv run --no-project --python 3.12 --with pyvista python hot.py DIR/out_x_y ..."""
import sys, pyvista as pv, numpy as np
for d in sys.argv[1:]:
    g = pv.read(d + "/result.vtu"); k = next(n for n in g.point_data if "mises" in n.lower()); v = np.asarray(g.point_data[k]).ravel(); left = v > 0.45 * v.max(); p = np.asarray(g.points); print(d, k, "max", round(v.max()))
    for _ in range(7):
        if not left.any(): break
        i = np.argmax(np.where(left, v, 0)); near = np.linalg.norm(p - p[i], axis=1) < 8; print("   ", round(v[i]), "MPa at", p[i].round(1), "nodes", int((near & left).sum())); left &= ~near
