#!/bin/zsh
# Makes the check scripts usable on this computer:  handoff/streamlined/setup.sh [work folder]
# Then downloads the makers' 3D files into vendor/ (ignored by git: their terms do not say the files may be shared).
set -e
REPO=$(cd "$(dirname $0)/../.." && pwd); WORK=${1:-$REPO/vendor/work}; mkdir -p $WORK
for f in $REPO/handoff/streamlined/checks/*; do sed -e "s#@WORK@#$WORK#g" -e "s#@REPO@#$REPO#g" $f > $WORK/$(basename $f); done
python3 - $REPO <<'P'
import json, os, subprocess, sys, zipfile, glob, shutil
repo = sys.argv[1]
def get(url, to):
    if os.path.exists(to): return
    os.makedirs(os.path.dirname(to), exist_ok=True); subprocess.run(["curl", "-fsSL", "-A", "Mozilla/5.0", "-m", "300", "-o", to, url], check=True)
for a in json.load(open(f"{repo}/actuators/catalog.json"))["actuators"]:
    if a["id"] in ("myactuator-x8-120", "myactuator-x6-60", "myactuator-x10-200", "myactuator-x4-36-l", "myactuator-rh-25"):
        d = f"{repo}/vendor/myactuator/{a['id']}"; get(a["cad"]["source_url"], d + "/f.zip")
        if not os.path.exists(d + "/motor.step"):
            z = zipfile.ZipFile(d + "/f.zip"); n = [i for i in z.infolist() if i.filename.lower().endswith((".step", ".stp"))]
            open(d + "/motor.step", "wb").write(z.read(max(n, key=lambda i: i.file_size)))   # the largest one is the motor: check it
B = "https://cdn.shopify.com/s/files/1/0673/6848/5000/files/"   # reseller aifitlab.com, files named by Feetech
for k, n in (("sts3250", "st-3250m-20211119-B.stp"), ("sts3250", "STS3250-C001Specification.pdf"), ("sts3032", "STS3032-SCS2332_20200609.stp"),
             ("sts3032", "STS3032_PRODUCT_SPECIFICATION.pdf"), ("scs0009", "SCS009-20230110-S.stp")): get(B + n, f"{repo}/vendor/feetech/{k}/{n}")
P
echo "scripts in $WORK, maker files in $REPO/vendor"
