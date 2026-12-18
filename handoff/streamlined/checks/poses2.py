import json,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
P=json.load(open(sys.argv[1]))
def f(p):
    o=subprocess.run(['cad','model','interference','49bf6e5b-ba79-5626-8fa9-de6d78d138c7','--pose',json.dumps(p),'--json'],capture_output=True,text=True).stdout
    d=json.loads(o); return p,[('/'.join(x.split('/')[-1] for x in v['between']),round(v['volume_mm3'],1)) for v in d['measurements']['overlaps']]
with ThreadPoolExecutor(4) as ex:
    for p,o in ex.map(f,P): print({k:round(v,1) for k,v in p.items() if not k.startswith(('waist_a','waist_b','waist_rod','ankle_rod')) and 'right' not in k},len(o),sorted(o,key=lambda x:-x[1])[:3])
