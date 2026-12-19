"""Every pair of parts that share space in the built pose (mm3): uv run --no-project --with manifold3d --with numpy python tools/assembly/clash.py robot.pkl [least mm3]"""
import sys; sys.path.insert(0, "tools/assembly")
import numpy as np, fit
R = fit.Robot(sys.argv[1]); lim = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
print("parts", len(R.body), "unusable meshes", R.bad)
B = {k: np.array(b.bounding_box()) for k, b in R.body.items() if b}; N = sorted(B)
for i, a in enumerate(N):
    for b in N[i + 1:]:
        if (B[a][:3] < B[b][3:]).all() and (B[b][:3] < B[a][3:]).all():
            v = (R.body[a] ^ R.body[b]).volume()
            if v > lim: print(f"{v:8.1f}  {a}  {b}")
