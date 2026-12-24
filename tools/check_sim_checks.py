# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Fail if a committed sim/<id>/checks.json is stale against its model.

Reruns `sim/checks.py <id>` and compares the fresh result with the committed file. Only two things are compared:
  mass   mass.model_total_kg, to MASS_TOL_KG
  ok     every pass/fail flag ("ok") anywhere in the file, by its path (load.ok, stand.ladder[2].ok, ...)
Other figures (tracking errors, drift, forces) move in the last decimals from run to run and are ignored.
The committed file is restored afterwards, so a local run leaves the tree as it was. To refresh a stale file,
run `uv run sim/checks.py <id>` and commit the result.

    uv run tools/check_sim_checks.py humanoid_streamlined biped
    uv run tools/check_sim_checks.py --changed-since origin/main   # robots whose sim/<id>/ files changed
    uv run tools/check_sim_checks.py --self-test                    # compare() on a stale file, no MuJoCo
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "sim"
MASS_TOL_KG = 0.01


def oks(x, path=""):
    """Every pass/fail flag in a checks.json, by path."""
    out = {}
    if isinstance(x, dict):
        for k, v in x.items():
            p = f"{path}.{k}" if path else k
            if k == "ok" and isinstance(v, bool):
                out[p] = v
            else:
                out.update(oks(v, p))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            out.update(oks(v, f"{path}[{i}]"))
    return out


def compare(committed: dict, fresh: dict) -> list[str]:
    """Differences that make the committed file stale: mass beyond MASS_TOL_KG, or any pass/fail flag."""
    diffs = []
    a = committed.get("mass", {}).get("model_total_kg")
    b = fresh.get("mass", {}).get("model_total_kg")
    if a is None or b is None or abs(a - b) > MASS_TOL_KG:
        diffs.append(f"mass.model_total_kg: committed {a}, model gives {b} (tolerance {MASS_TOL_KG} kg)")
    oa, ob = oks(committed), oks(fresh)
    for p in sorted(set(oa) | set(ob)):
        if oa.get(p) != ob.get(p):
            diffs.append(f"{p}: committed {oa.get(p)}, model gives {ob.get(p)}")
    return diffs


def changed_robots(base: str) -> list[str]:
    """Robots with a checks.json whose sim/<id>/ files changed since the merge base with `base`;
    all of them if sim/checks.py or this script changed."""
    names = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT,
                           check=True, capture_output=True, text=True).stdout.split()
    have = sorted(p.parent.name for p in SIM.glob("*/checks.json"))
    if "sim/checks.py" in names or "tools/check_sim_checks.py" in names:
        return have
    return [r for r in have if any(n.startswith(f"sim/{r}/") for n in names)]


def check(robot: str) -> list[str]:
    f = SIM / robot / "checks.json"
    saved = f.read_bytes()
    try:
        run = subprocess.run(["uv", "run", "--python", "3.12", "sim/checks.py", robot], cwd=ROOT,
                             capture_output=True, text=True)
        print((run.stdout.strip().splitlines() or [""])[0])
        fresh_bytes = f.read_bytes()
        if fresh_bytes == saved and run.returncode not in (0, 1):
            return [f"sim/checks.py {robot} failed (exit {run.returncode}):\n{run.stderr[-2000:]}"]
        return compare(json.loads(saved), json.loads(fresh_bytes))
    finally:
        f.write_bytes(saved)


def self_test() -> None:
    fresh = {"load": {"ok": True}, "mass": {"ok": True, "model_total_kg": 41.645},
             "stand": {"ok": True, "ladder": [{"ok": False}, {"ok": True}]}, "ok": True}
    assert compare(fresh, json.loads(json.dumps(fresh))) == []
    jitter = json.loads(json.dumps(fresh)); jitter["mass"]["model_total_kg"] = 41.648
    assert compare(jitter, fresh) == [], "within tolerance"
    stale = json.loads(json.dumps(fresh)); stale["mass"]["model_total_kg"] = 41.18   # the old streamlined file
    stale["stand"]["ladder"][0]["ok"] = True
    d = compare(stale, fresh)
    assert len(d) == 2 and d[0].startswith("mass.model_total_kg") and d[1].startswith("stand.ladder[0].ok"), d
    print("self-test: compare() flags a stale mass and a flipped pass/fail, ignores 3 g of jitter")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("robots", nargs="*")
    ap.add_argument("--changed-since", metavar="REF")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    robots = a.robots or (changed_robots(a.changed_since) if a.changed_since else [])
    if not robots:
        print("no sim/<id>/ changes with a checks.json: nothing to rerun")
        return
    stale = 0
    for r in robots:
        diffs = check(r)
        if diffs:
            stale += 1
            print(f"STALE sim/{r}/checks.json; rerun `uv run sim/checks.py {r}` and commit it:")
            for d in diffs:
                print(f"  {d}")
        else:
            print(f"ok    sim/{r}/checks.json matches the model (mass and pass/fail)")
    sys.exit(1 if stale else 0)


if __name__ == "__main__":
    main()
