"""Run every case of fe/cases.json; 4 at a time. usage: fe.py [prefixes] [size_mm]"""
import re,json,subprocess,sys,os
from concurrent.futures import ThreadPoolExecutor
M={"name":"7075-T6","E_MPa":71700,"nu":0.33,"yield_MPa":503}
MP={"name":"PA12-CF","E_MPa":3500,"nu":0.38,"yield_MPa":50}
os.chdir(os.path.dirname(os.path.abspath(__file__))+"/"+os.environ.get("CASES","out"))
def faces(f):
    o=subprocess.run(['cad','step','solve',f+'.step'],capture_output=True,text=True).stdout
    return [(m[1],float(m[2]),tuple(float(m[i]) for i in (3,4,5)),m[7]) for m in re.finditer(r'(SOLID/face \d+)\s+([\d.]+) mm\^2\s+at \(([-\d.]+), ([-\d.]+), ([-\d.]+)\)\s+(\w+)(?:, normal ([+-][XYZ]))?',o)]
def near(c,k,t=.35): return all(abs(c['xyz'.index(a)]-v)<t for a,v in k.items())
def sel(F,s):
    if s[0]=="bore": r=[f[0] for f in F if not f[3] and near(f[2],dict(zip('xyz',s[2])),s[3] if len(s)>3 else 2.5)]
    else: r=[f[0] for f in F if f[3]==s[0] and near(f[2],s[1],s[2] if len(s)>2 else .35)]
    return r
J=json.load(open('cases.json'))
def run(a):
    n,c,F=a; q=J[n]; st={"material":MP if n.startswith(('torso','palm')) else M,"fixtures":[],"loads":[]}
    for s in q["fix"]:
        f=sel(F,s); assert f,(n,"fix",s,[x for x in F if x[3]==s[0]][:40]); st["fixtures"].append({"faces":f,"type":"fixed"})
    for s in q["roller"]:
        f=sel(F,s); assert f,(n,"roller",s); st["fixtures"].append({"faces":f,"type":"roller"})
    for s,v in q["cases"][c]:
        f=sel(F,s); assert f,(n,c,"load",s,[x for x in F if x[3]==s[0]][:30]); st["loads"].append({"type":"force","faces":f,"vector_N":[round(x,2) for x in v]})
    if "mesh" in q: st["mesh"]={"size_mm":q["mesh"]}
    if len(sys.argv)>2: st["mesh"]={"size_mm":float(sys.argv[2])}
    d=f'out_{n}_{c}'; json.dump(st,open(d+'.json','w'))
    p=subprocess.run(['cad','step','solve',n+'.step','--study',d+'.json','--out',d],capture_output=True,text=True)
    return n,c,p.stdout+p.stderr
if __name__=='__main__':
    pre=tuple(sys.argv[1].split(',')) if len(sys.argv)>1 and sys.argv[1]!='all' else ('',)
    N=[n for n in J if n.startswith(pre)]
    with ThreadPoolExecutor(3) as ex:
        FF=dict(zip(N,ex.map(faces,N)))
        for n,c,o in ex.map(run,[(n,c,FF[n]) for n in N for c in J[n]["cases"]]):
            open(f'out_{n}_{c}.txt','w').write(o)
            print('##',n,c,'|',' '.join(l.strip() for l in o.splitlines() if not l.startswith('[fea]'))[:int(os.environ.get('W','260'))])
