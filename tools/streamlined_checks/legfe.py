"""Stress runs on the leg parts. Faces are picked by position, so this survives renumbering."""
import re,json,subprocess,sys,os
from concurrent.futures import ThreadPoolExecutor
M={"name":"7075-T6","E_MPa":71700,"nu":0.33,"yield_MPa":503}
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),"out"))
def faces(f):
    o=subprocess.run(['cad','step','solve',f+'.step'],capture_output=True,text=True).stdout
    r=[]
    for m in re.finditer(r'(SOLID/face \d+)\s+([\d.]+) mm\^2\s+at \(([-\d.]+), ([-\d.]+), ([-\d.]+)\)\s+(\w+)(?:, normal ([+-][XYZ]))?',o):
        r.append((m[1],float(m[2]),tuple(float(m[i]) for i in (3,4,5)),m[7]))
    return r
def pick(F,n,**k):
    r=[f[0] for f in F if f[3]==n and all(abs(f[2]['xyz'.index(a)]-v)<.3 for a,v in k.items())]
    assert r,(n,k); return r
def bore(F,n):
    r=[f[0] for f in F if not f[3] and ((n!='shank' and abs(f[2][2]-682)<3 and -66<f[2][0]<-55 and f[1]<600) or (n=='shank' and abs(f[2][2]-352)<3 and abs(f[2][0])<1 and 85<f[2][1]<99 and f[1]<700))]
    print(n,'bearing faces',[(f[0],f[1],f[2]) for f in F if f[0] in r]); assert r; return r
def fo(f,v): return {"type":"force","faces":f,"vector_N":v}
Z={'yaw':820.5,'u':847.5,'w':753.0};Y=128.5; G=[0,-176,882]
def cases(n,F):
    x=108 if 'toe' in n else 22
    if n.startswith('hiproll'):
        a=pick(F,'-X',x=44.75); b=[f[0] for f in F if f[3]=='+X' and abs(f[2][2]-682)<.1 and f[2][0]<-50 and f[1]<600]
        L=[fo(pick(F,'-Z',x=x,y=Y,z=0),G)]
        return [('motor arm fixed, other arm on its bearing',(a,bore(F,n)),L)]
    if n.startswith('thigh'): return [('',pick(F,'+Z',x=0,y=Y,z=514),[fo(pick(F,'-Z',x=x,y=Y,z=0),G)])]
    if n.startswith('hippitch'): return [('',pick(F,'-Y',y=64.5),[fo(pick(F,'-Z',x=x,y=Y,z=0),G)])]
    if n=='shank':
        a=pick(F,'-Y',y=160.25);b=pick(F,'+Y',y=96.75)
        L=[fo(pick(F,'-Z',x=0,y=Y,z=22),[0,-176,882+750]),fo(pick(F,'-Y',x=-60,y=70.5),[0,0,-375]),fo(pick(F,'+Y',x=-60,y=186.5),[0,0,-375])]
        return [('motor arm fixed, other arm on its bearing',(a,bore(F,n)),L)]
    if n=='waistbracket':
        u=847.5; return [('',pick(F,'-Z',x=0,y=0,z=Z['yaw']),[fo(pick(F,'+Z',x=0,y=0,z=Z['u']+10),[0,0,-1500]),fo(pick(F,'+Z',x=-50,y=64,z=Z['u']-3),[0,0,550]),fo(pick(F,'+Z',x=-50,y=-64,z=Z['u']-3),[0,0,550])])]
    if n=='pelvisload':
        # 2x body weight at the sole, as a force and the moment it makes 682 mm above (sideways push x height)
        return [('',pick(F,'+Z',x=0,y=0,z=Z['w']),[fo(pick(F,'-Z',x=0,y=128,z=0),[0,-176,882])])]
    if n=='foot': return [('toe',pick(F,'+X',x=-14)+pick(F,'-X',x=-22)+pick(F,'+X',x=22)+pick(F,'-X',x=14),[fo(pick(F,'-Z',x=109,z=-10),[0,0,882])])]
def run(a):
    n,t,fx,L=a; fx,ro=fx if isinstance(fx,tuple) else (fx,None); d=f'out_{n}_{t.replace(" ","_")}'
    st={"material":M,"fixtures":[{"faces":fx,"type":"fixed"}]+([{"faces":ro,"type":"roller"}] if ro else []),"loads":L}
    if len(sys.argv)>2: st["mesh"]={"size_mm":float(sys.argv[2])}
    json.dump(st,open(d+'.json','w'))
    p=subprocess.run(['cad','step','solve',n+'.step','--study',d+'.json','--out',d],capture_output=True,text=True)
    return n,t,(p.stdout+p.stderr)
if __name__=='__main__':
    names=[x[:-5] for x in sorted(os.listdir('.')) if x.endswith('.step') and (len(sys.argv)<2 or sys.argv[1]=='all' or x.startswith(tuple(sys.argv[1].split(','))))]
    with ThreadPoolExecutor(3) as ex:
        js=[(n,*c) for n,F in zip(names,ex.map(faces,names)) for c in cases(n,F)]
        for n,t,o in ex.map(run,js):
            print('##',n,t); print('\n'.join(l[:230] for l in o.splitlines() if not l.startswith('[fea]'))[:1300])
