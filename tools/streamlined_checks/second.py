"""Second opinion for shapes the usual mesher cannot handle: fTetWild mesh, solved in scipy (10-node tetrahedra).
    uv run --no-project --python 3.12 --with pytetwild --with pyvista --with scipy python second.py out_straps torso_closed 6
Reads an STL beside the STEP and the same cases.json as fe.py. Prints per case the largest stress, the 99.9 % stress by volume and where the worst places are."""
import json, sys
from pathlib import Path
import numpy as np, pytetwild, pyvista as pv, scipy.sparse as sp, scipy.sparse.linalg as sl

D, name, h = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]); MAT = (3500.0, 0.38, 50.0) if name.startswith(("torso", "palm")) else (71700.0, 0.33, 503.0)
c = json.loads((D / "cases.json").read_text())[name]
surf = pv.read(D / f"{name}.stl").clean(); span = surf.length
V, T4 = pytetwild.tetrahedralize(np.asarray(surf.points, float), surf.faces.reshape(-1, 4)[:, 1:], edge_length_fac=h / span, epsilon=0.2 / span, optimize=True, stop_energy=20, num_threads=4)[:2]
print("meshed", len(T4), flush=True)
used, T4 = np.unique(T4, return_inverse=True); V, T4 = V[used], T4.reshape(-1, 4)
pairs = np.sort(np.concatenate([T4[:, e] for e in ([0, 1], [1, 2], [0, 2], [0, 3], [1, 3], [2, 3])]), 1); mid, back = np.unique(pairs, axis=0, return_inverse=True)
X = np.vstack([V, (V[mid[:, 0]] + V[mid[:, 1]]) / 2]); T = np.hstack([T4, len(V) + back.reshape(6, -1).T])                   # 10-node elements, straight edges
tri = np.sort(np.concatenate([T4[:, f] for f in ([0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3])]), 1); tri, cnt = np.unique(tri, axis=0, return_counts=True); skin = tri[cnt == 1]


def face(sel):
    """Nodes on the flat face whose normal and place cases.json names, e.g. ("-X", {"x": 69})."""
    n, at = sel; ax = "xyz".index(n[1].lower()); lev = at[n[1].lower()]; p = V[skin]
    on = (np.abs(p[:, :, ax] - lev) < 0.3).all(1); c = p.mean(1)
    for k, w in at.items():
        if k != n[1].lower(): on &= np.abs(c[:, "xyz".index(k)] - w) < 40
    assert on.sum() > 3, (sel, on.sum())
    q = np.unique(skin[on]); m = len(V) + np.flatnonzero(np.isin(mid, q).all(1) & (np.abs(X[len(V):, ax] - lev) < 0.3)); return np.concatenate([q, m])


E, nu, Y = MAT; la, mu = E * nu / (1 + nu) / (1 - 2 * nu), E / 2 / (1 + nu); C = np.zeros((6, 6)); C[:3, :3] = la; C[range(3), range(3)] += 2 * mu; C[range(3, 6), range(3, 6)] = mu
EDGE = [(0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)]; P = X[T[:, :4]]; J = np.stack([P[:, i] - P[:, 0] for i in (1, 2, 3)], 1); vol = np.abs(np.linalg.det(J)) / 6; G3 = np.linalg.inv(J).transpose(0, 2, 1)
G = np.concatenate([-G3.sum(1, keepdims=True), G3], 1)                   # gradients of the four corner coordinates


def Bmat(L):
    dN = np.zeros((len(T), 10, 3))
    for i in range(4): dN[:, i] = (4 * L[i] - 1) * G[:, i]
    for k, (i, j) in enumerate(EDGE): dN[:, 4 + k] = 4 * (L[i] * G[:, j] + L[j] * G[:, i])
    B = np.zeros((len(T), 6, 30)); a, b, c_ = dN[..., 0], dN[..., 1], dN[..., 2]
    B[:, 0, 0::3] = a; B[:, 1, 1::3] = b; B[:, 2, 2::3] = c_; B[:, 3, 0::3] = b; B[:, 3, 1::3] = a; B[:, 4, 1::3] = c_; B[:, 4, 2::3] = b; B[:, 5, 0::3] = c_; B[:, 5, 2::3] = a
    return B


u, v = 0.5854101966, 0.1381966011; Bs = [Bmat([u if i == k else v for i in range(4)]) for k in range(4)]
Ke = sum(np.einsum("eji,jk,ekl->eil", B, C, B) for B in Bs) * (vol / 4)[:, None, None]
dof = (T[:, :, None] * 3 + np.arange(3)).reshape(len(T), 30); n = 3 * len(X)
K = sp.coo_matrix((Ke.ravel(), (np.repeat(dof, 30, 1).ravel(), np.tile(dof, (1, 30)).ravel())), (n, n)).tocsr()
fixed = np.unique(np.concatenate([face(s) for s in c["fix"]])); free = np.setdiff1d(np.arange(n), (fixed[:, None] * 3 + np.arange(3)).ravel())
A = K[free][:, free]; M = sp.diags(1 / A.diagonal())
print(f"{name}: {len(T)} elements, {n} unknowns, {len(fixed)} held nodes, volume {vol.sum():.0f} mm3", flush=True)
for case, loads in c["cases"].items():
    f = np.zeros(n)
    for sel, F in loads: q = face(sel); f[(q[:, None] * 3 + np.arange(3)).ravel()] += np.tile(np.array(F, float) / len(q), len(q))
    x = np.zeros(n); x[free], info = sl.cg(A, f[free], rtol=1e-6, maxiter=20000, M=M); assert info == 0, info
    s = np.stack([np.einsum("ij,ejk,ek->ei", C, B, x[dof]) for B in Bs], 1)
    vm = np.sqrt(0.5 * ((s[..., 0] - s[..., 1]) ** 2 + (s[..., 1] - s[..., 2]) ** 2 + (s[..., 2] - s[..., 0]) ** 2) + 3 * (s[..., 3:] ** 2).sum(-1)); m = vm.mean(1)
    o = np.argsort(m)[::-1]; cum = np.cumsum(vol[o]); p999 = m[o[np.searchsorted(cum, 0.001 * vol.sum())]]; spots, cen = [], P.mean(1)
    for e in o[:4000]:
        if all(np.linalg.norm(cen[e] - cen[z]) > 14 for z in spots): spots.append(e)
        if len(spots) == 5: break
    print(f"  {case:11} peak {vm.max():6.1f} MPa ({Y / vm.max():.2f}x)  element {m.max():6.1f} ({Y / m.max():.2f}x)  99.9% {p999:6.1f} ({Y / p999:.2f}x)  moves {np.linalg.norm(x.reshape(-1, 3), axis=1).max():.2f} mm | " + "  ".join(f"{m[e]:.0f}@{np.round(cen[e]).astype(int).tolist()}" for e in spots), flush=True)
