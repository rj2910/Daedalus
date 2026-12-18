"""The website's pictures of the finished robot, one per pose.
    cad run cad/templates/streamlined_concept.py --portal          # prints the document id
    cad model export <id> portal/public/models/humanoid_streamlined_finished.glb
    uv run --no-project --with pillow python tools/streamlined_checks/pose_pictures.py <id>     # from the repo root"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

DOC, OUT = sys.argv[1], "portal/public/poses/humanoid_streamlined"
d = json.load(open("portal/src/data/humanoid_streamlined_finished.json"))
DISPLAY = json.dumps({"mode": "shaded", "hidden": d["hidden"]})
CAMERA = {"lean_side": "72:8", "arms_raised": "60:8", "t_pose": "65:8", "lean_back": "15:8", "bow": "20:8", "twist": "125:8", "legs_wide": "72:8", "wave": "60:8"}
os.makedirs(OUT, exist_ok=True)


def shot(p, tmp):
    png, pose = f"{tmp}/{p['id']}.png", [] if p["id"] == "standing" else ["--pose", p["id"]]
    subprocess.run(["cad", "model", "snapshot", DOC, png, "--camera", CAMERA.get(p["id"], "35:10"), *pose, "--display", DISPLAY,
                    "--width", "960", "--height", "1200"], check=True, capture_output=True)
    Image.open(png).convert("RGB").resize((480, 600), Image.LANCZOS).save(f"{OUT}/{p['id']}.jpg", quality=86)


with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as ex:
    list(ex.map(lambda p: shot(p, tmp), d["poses"]))
