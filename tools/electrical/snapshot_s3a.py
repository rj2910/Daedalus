"""Copy the S3a demand figures the electrical model needs from a knossos checkout into demand_s3a_summary.json (committed, so
the model runs without knossos). Rerun when knossos publishes new S3a results.

    python3 tools/electrical/snapshot_s3a.py <knossos checkout>

Sources, all in knossos training/locomotion/results/2026-12-22-humanoid-streamlined-rtx4090-s3a/:
  gait_stats.json        leg joints on the full model, 21 s course: peak and p99 torque as a share of the joint's limit
                         (the MJCF forcerange = catalog peak torque), peak speed
  ankle_cranks.json      the four ankle crank motors: peak, p99 and RMS torque, peak speed
  deploy/demand_40v.json peak knee and crank speeds walking 1.0/1.2/1.5 m/s with the motor lines at 48 V and 40 V
"""
import json
import subprocess
import sys
from pathlib import Path

RUN = "training/locomotion/results/2026-12-22-humanoid-streamlined-rtx4090-s3a"
LIMIT = {"hip_pitch": 170.0, "knee": 170.0, "hip_roll": 157.0, "hip_yaw": 120.0}   # sim/humanoid_streamlined.xml forcerange
ACT = {"hip_pitch": "myactuator-x10-200", "knee": "myactuator-x10-200", "hip_roll": "myactuator-rh-25", "hip_yaw": "myactuator-x8-120"}


def main(knossos: Path):
    run = knossos / RUN
    commit = subprocess.run(["git", "-C", str(knossos), "log", "-1", "--format=%h", "--", RUN], capture_output=True, text=True).stdout.strip()
    gait = json.loads((run / "gait_stats.json").read_text())
    cranks = json.loads((run / "ankle_cranks.json").read_text())
    dem = json.loads((run / "deploy" / "demand_40v.json").read_text())
    motors = {}
    for j, row in gait["joints"].items():
        kind = j.rsplit("_", 1)[0]
        if kind not in LIMIT:
            continue
        motors[j] = {"actuator": ACT[kind], "peak_nm": round(row["peak_tau_of_limit"] * LIMIT[kind], 1),
                     "p99_nm": round(row["p99_tau_of_limit"] * LIMIT[kind], 1), "rms_nm": None,
                     "peak_speed_rad_s": row["peak_speed_rad_s"], "from": "gait_stats.json (share x MJCF forcerange)"}
    for side in cranks["ankles"].values():
        for n, row in side["motors"].items():
            motors[n] = {"actuator": row["motor"], "peak_nm": row["torque_peak_nm"], "p99_nm": row["torque_p99_nm"],
                         "rms_nm": row["torque_rms_nm"], "peak_speed_rad_s": row["speed_peak_rad_s"], "from": "ankle_cranks.json"}
    walk = {}
    for case, d in dem.items():
        if case == "note":
            continue
        walk[case] = {"speed_m_s": d["result"]["speed_m_s"], "fell": d["result"]["fell"],
                      "peak_speed_rad_s": {n: s["peak"] for n, s in d["speed"].items()},
                      "over_no_load_pct": {n: s["over_no_load_pct"] for n, s in d["speed"].items()}}
    out = {"_source": f"rj2910/knossos {commit} {RUN}: gait_stats.json, ankle_cranks.json, deploy/demand_40v.json (snapshot_s3a.py)",
           "_limits": "S3a summaries only: peaks and p99s are not simultaneous across motors, and only the ankle cranks have RMS. "
                      "Waist and arm motors are not logged by S3a's tools.",
           "course_motors": motors, "walk_speed_cases": walk}
    dst = Path(__file__).with_name("demand_s3a_summary.json")
    dst.write_text(json.dumps(out, indent=1) + "\n")
    print("wrote", dst, len(motors), "motors,", len(walk), "walk cases")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
