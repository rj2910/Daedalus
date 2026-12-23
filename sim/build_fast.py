# /// script
# requires-python = ">=3.12"
# dependencies = ["cad[build123d,mujoco]==0.11.25", "trimesh>=4", "scipy", "numpy", "coacd==1.0.7", "networkx"]
# ///
"""sim/build.py with its slow step, the convex decomposition of every part, spread over several processes.

    uv run sim/build_fast.py humanoid_streamlined [processes, default 6]

Same files as `uv run sim/build.py <robot>`: the decomposition is seeded and each part is independent. build.py is not changed;
its collision_pieces() is handed results worked out ahead. Parts the last build had to refine are refined ahead too."""
import hashlib, json, multiprocessing as mp, sys
import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # noqa: E402

key = lambda v, f, a: (hashlib.sha1(v.tobytes() + f.tobytes()).hexdigest(), json.dumps(a or B.COACD, sort_keys=True))


def work(job):
    import trimesh
    v, f, a = job
    try: return key(v, f, a), [(p.vertices, p.faces) for p in PIECES(trimesh.Trimesh(v, f, process=False), a)]
    except Exception as e:                                  # a piece too thin for a hull: build.py meets it again only if it needs this part
        print("failed ahead:", v.min(0).round(), v.max(0).round(), len(f), a, type(e).__name__, flush=True); return key(v, f, a), None


PIECES = B.collision_pieces


def main():
    import trimesh
    robot, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6
    done, load = {}, B.load_cad_parts
    rep = B.SIM / robot / "build_report.json"
    refined = list(json.loads(rep.read_text()).get("coacd_refined", {})) if rep.exists() else []

    def load_and_split(*a):
        shapes = load(*a); mesh = {l: B.tessellate(s, B.COL_TOL_MM, B.COL_ANG) for l, s in shapes.items()}
        jobs = [(np.array(mesh[l].vertices), np.array(mesh[l].faces), r) for r in (None, *B.COACD_REFINE) for l in (mesh if r is None else refined) if l in mesh]
        jobs.sort(key=lambda j: -len(j[1]) * (j[2] or B.COACD)["max_convex_hull"])          # long ones first
        with mp.get_context("spawn").Pool(n, maxtasksperchild=8) as pool:
            for i, (k, r) in enumerate(pool.imap_unordered(work, jobs), 1):
                done[k] = r
                if i % 20 == 0: print(f"decomposed {i} of {len(jobs)}", flush=True)
        return shapes

    def pieces(mesh, args=None):
        r = done.get(key(mesh.vertices, mesh.faces, args))
        if r is None: print("not worked out ahead:", len(mesh.faces), args, flush=True); return PIECES(mesh, args)
        return [trimesh.Trimesh(v, f, process=False) for v, f in r]
    B.load_cad_parts, B.collision_pieces = load_and_split, pieces
    B.build(robot)


if __name__ == "__main__":
    main()
