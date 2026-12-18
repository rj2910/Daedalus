W=@WORK@
id=$(cad run $W/fit.py 2>&1 | tee $W/fit.log | grep -oE 'id: [0-9a-f-]+' | cut -c5-)
cad model interference $id --pose squat --pose knee_up --pose stride --json > $W/fit.json 2>/dev/null
python3 - <<'P'
import json
d=json.load(open('@WORK@/fit.json'))['measurements']
for v in sorted(d['overlaps'],key=lambda v:-v['volume_mm3']): print([x.split('/')[-1] for x in v['between']],round(v['volume_mm3'],1),v['poses'][:2])
P
