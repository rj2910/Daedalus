"""Second opinion for shapes the usual mesher cannot handle: fTetWild mesh, solved by CalculiX (10-node tetrahedra).
    uv run --no-project --python 3.12 --with pytetwild --with pyvista python second.py out_straps torso_closed 11 CCX
Reads an STL beside the STEP and the same cases.json as fe.py. Prints per case the largest stress, the 99.9 % stress by volume and where the worst places are."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, pytetwild, pyvista as pv



D, name, h = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]); MAT = (3500.0, 0.38, 50.0) if name.startswith(("torso", "palm")) else (71700.0, 0.33, 503.0)
c = json.loads((D / "cases.json").read_text())[name]
surf = pv.read(D / f"{name}.stl").clean(); span = surf.length
# fTetWild has no seed and meshes differently from run to run, even on one thread (10-20 % on a peak). For a repeatable figure the
# mesh is kept: SECOND_MESH_CACHE=dir saves it under a key of the STL's bytes, the size and the settings, and reuses it after.
# SECOND_MESH_TAG names a different mesh of the same input (to measure the run-to-run spread).
THREADS = int(os.environ.get("SECOND_THREADS", "1"))
KEY = hashlib.sha256((D / f"{name}.stl").read_bytes() + f"{h}|0.2|20|{os.environ.get('SECOND_MESH_TAG', '')}".encode()).hexdigest()[:16]
CACHE = Path(os.environ["SECOND_MESH_CACHE"]) / f"{name}_{h:g}_{KEY}.npz" if os.environ.get("SECOND_MESH_CACHE") else None
if CACHE and CACHE.exists():
    z = np.load(CACHE); V, T4 = z["V"], z["T"]
else:
    V, T4 = pytetwild.tetrahedralize(np.asarray(surf.points, float), surf.faces.reshape(-1, 4)[:, 1:], edge_length_fac=h / span, epsilon=0.2 / span, optimize=True, stop_energy=20, num_threads=THREADS)[:2]
    if CACHE: CACHE.parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(CACHE, V=V, T=T4)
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
dof = (T[:, :, None] * 3 + np.arange(3)).reshape(len(T), 30); n = 3 * len(X)
fixed = np.unique(np.concatenate([face(s) for s in c["fix"]]))
CCX = sys.argv[4]                                                        # CalculiX, for the solving


def solve():
    """Displacements for every case, one step each."""
    with tempfile.TemporaryDirectory() as tmp:
        with open(f"{tmp}/a.inp", "w") as o:
            o.write("*NODE, NSET=ALL\n" + "".join(f"{i + 1},{p[0]:.5f},{p[1]:.5f},{p[2]:.5f}\n" for i, p in enumerate(X)) + "*ELEMENT, TYPE=C3D10, ELSET=E\n")
            good = np.linalg.det(J) > 0
            for i, q in enumerate(T[:, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]]):
                if not good[i]: q = q[[1, 0, 2, 3, 4, 6, 5, 8, 7, 9]]
                o.write(f"{i + 1}," + ",".join(str(z + 1) for z in q) + "\n")
            o.write("*NSET, NSET=FIX\n" + "".join(f"{z + 1}\n" for z in fixed) + f"*MATERIAL, NAME=M\n*ELASTIC\n{E},{nu}\n*SOLID SECTION, ELSET=E, MATERIAL=M\n*BOUNDARY\nFIX,1,3\n")
            for loads in c["cases"].values():
                f = np.zeros((len(X), 3))
                for sel, F in loads: q = face(sel); f[q] += np.array(F, float) / len(q)
                o.write("*STEP\n*STATIC\n*CLOAD, OP=NEW\n" + "".join(f"{a + 1},{b + 1},{f[a, b]:.6f}\n" for a, b in np.argwhere(f)) + "*NODE PRINT, NSET=ALL\nU\n*END STEP\n")
        r = subprocess.run([CCX, "-i", "a"], cwd=tmp, capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "4"}); dat = Path(f"{tmp}/a.dat").read_text()
        assert "displacements" in dat, r.stdout[-800:]
    return [np.array([l.split()[1:4] for l in b.splitlines()[1:] if len(l.split()) == 4], float) for b in dat.split("displacements")[1:]]


print(f"{name}: {len(T)} elements, {n} unknowns, {len(fixed)} held nodes, volume {vol.sum():.0f} mm3", flush=True)
for case, U in zip(c["cases"], solve()):
    x = U.ravel()
    s = np.stack([np.einsum("ij,ejk,ek->ei", C, B, x[dof]) for B in Bs], 1)
    vm = np.sqrt(0.5 * ((s[..., 0] - s[..., 1]) ** 2 + (s[..., 1] - s[..., 2]) ** 2 + (s[..., 2] - s[..., 0]) ** 2) + 3 * (s[..., 3:] ** 2).sum(-1)); m = vm.mean(1)
    o = np.argsort(m)[::-1]; cum = np.cumsum(vol[o]); p999 = m[o[np.searchsorted(cum, 0.001 * vol.sum())]]; spots, cen = [], P.mean(1)
    near = 0.0                                                            # stress averaged by volume over a 2.5 mm ball round each of the worst elements:
    for e in o[:300]:                                                     # it no longer climbs into a sharp corner as the mesh is refined
        w = np.linalg.norm(cen - cen[e], axis=1) < 2.5; near = max(near, (m[w] * vol[w]).sum() / vol[w].sum())
    for e in o[:4000]:
        if all(np.linalg.norm(cen[e] - cen[z]) > 14 for z in spots): spots.append(e)
        if len(spots) == 5: break
    print(f"  {case:11} peak {vm.max():6.1f} MPa ({Y / vm.max():.2f}x)  element {m.max():6.1f} ({Y / m.max():.2f}x)  99.9% {p999:6.1f} ({Y / p999:.2f}x)  r2.5 {near:6.1f} ({Y / near:.2f}x)  moves {np.linalg.norm(x.reshape(-1, 3), axis=1).max():.2f} mm | " + "  ".join(f"{m[e]:.0f}@{np.round(cen[e]).astype(int).tolist()}" for e in spots), flush=True)
