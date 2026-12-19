"""Builds the robot and saves every part as triangles, and every screw in screws.json, for the fit checks: python tools/assembly/dump.py OUT.pkl (needs build123d and cad)."""
import pickle, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cad/templates"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlined as S
import screws                                             # listens while the CAD cuts its screw holes
from OCP.BRepTools import BRepTools
t = time.time(); rig = S.build(); screws.finish(); print("built", round(time.time() - t), "s")
out, kg, K = {}, 0.0, S.allowance(rig)
for p in rig.parts:
    BRepTools.Clean_s(p.wrapped)                          # forget coarser triangles left by earlier steps: mixed ones leave gaps
    v, f = p.tessellate(0.05, 0.25)
    c = p.color; m = S.part_entry(p)[1]; kg += m * (1 if S.part_entry(p)[2] in S.DRAWN else K) + S.covers_kg(p.label)
    out[p.label] = dict(v=[tuple(q) for q in v], f=[tuple(q) for q in f], colour=tuple(c) if c else (.8, .8, .8, 1), kg=m, solids=len(p.solids()))
pickle.dump(out, open(sys.argv[1], "wb"))
print("parts", len(out), "mass", round(kg, 2), "not one piece:", {k: v["solids"] for k, v in out.items() if v["solids"] != 1})
