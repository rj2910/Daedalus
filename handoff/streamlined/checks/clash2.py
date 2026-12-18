import json,sys,glob,os,collections,numpy as np,trimesh,fcl
from multiprocessing import Pool
W,T=sys.argv[1:3]
J=json.load(open(T+'/spec/drafts/humanoid_streamlined.robot.json'))['joints']
P=json.load(open(W+'/poses.json'))
_k=set(P['sets']['random'][0][1])
for j in J:
    if j['type']=='fixed' and j['name'] in _k: j['type']='revolute';print('now moving',j['name'],j['parent'],j['child'])
par={j['child']:j for j in J}
def body(l):
    while l in par and par[l]['type']=='fixed': l=par[l]['parent']
    return l
labs=[os.path.basename(f)[:-4] for f in glob.glob(W+'/stl/*.stl')]
grp=collections.defaultdict(list)
for l in labs: grp[body(l)].append(l)
names=sorted(grp); order=[];seen=set()
def add(b):
    if b in seen: return
    if b in par: add(body(par[b]['parent']))
    seen.add(b);order.append(b)
for b in names: add(b)
hand=lambda b:b.startswith(('finger','thumb','palm'))
pre=[(i,j) for i in range(len(names)) for j in range(i) if not(hand(names[i]) and hand(names[j]) and names[i].split('_')[-1]==names[j].split('_')[-1]) and not any(((names[a].startswith('ankle_rod') and names[b].startswith(('foot','ankle_crank')) and names[a][-5:]==names[b][-5:]) or (names[a].startswith('waist_rod') and names[b].startswith(('waist_bracket','waist_crank')))) for a,b in((i,j),(j,i)))]
def rot(ax,a):
    x,y,z=np.array(ax)/np.linalg.norm(ax);c,s=np.cos(a),np.sin(a);K=np.array([[0,-z,y],[z,0,-x],[-y,x,0]]);return np.eye(3)+s*K+(1-c)*K@K
def fk(q):
    X={}
    for b in order:
        if b not in par: X[b]=(np.eye(3),np.zeros(3));continue
        j=par[b];Rp,tp=X[body(j['parent'])];o=np.array(j['origin_mm']);r=rot(j['axis'],np.radians(q.get(j['name'],0)));X[b]=(Rp@r,Rp@(o-r@o)+tp)
    return X
def init():
    global O,box
    O={};box={}
    for b in names:
        m=trimesh.util.concatenate([trimesh.load(W+f'/stl/{l}.stl') for l in grp[b]])
        g=fcl.BVHModel();g.beginModel(len(m.vertices),len(m.faces));g.addSubModel(m.vertices,m.faces);g.endModel();O[b]=fcl.CollisionObject(g)
def hits(q):
    X=fk(q);bb=[]
    for b in names: O[b].setTransform(fcl.Transform(*X[b]));O[b].computeAABB() if hasattr(O[b],'computeAABB') else None
    h=[]
    for i,j in pre:
        if fcl.collide(O[names[i]],O[names[j]],fcl.CollisionRequest(),fcl.CollisionResult()): h.append((i,j))
    return h
def work(a): return a[0],a[1],hits(a[2])
if __name__=='__main__':
    init();base=set(hits(P['sets']['random'][0][1]|{k:0 for k in P['sets']['random'][0][1]}) if 0 else hits({}))
    print('bodies',len(names),'pairs',len(pre),'poses with no linkage solution',P['bad']);print('touch as built:',[(names[i],names[j]) for i,j in base])
    adj={frozenset((b,body(par[b]['parent']))) for b in names if b in par}
    jobs=[(k,n,q[1]) for k,v in P['sets'].items() for n,q in enumerate(v)]
    with Pool(6,init) as p: R=p.map(work,jobs,chunksize=50)
    for k in P['sets']:
        free=0;c=collections.Counter();near=0;ex={}
        tot=0
        for kk,n,h in R:
            if kk!=k: continue
            tot+=1;h=[x for x in h if x not in base];free+=not h
            a=0
            for x in h:
                t=(names[x[0]],names[x[1]]);c[t]+=1;ex.setdefault(t,P['sets'][k][n][0]);a|=frozenset(t) in adj
            near+=a
        print('==',k,'poses',tot,'clash-free',free,f'{100*free/tot:.1f}%','with joint-neighbour clash',near)
        LL={'ls','rs'}
        side=lambda b:b.split('_')[-1]
        armp=lambda b:b.startswith(('link_upper','elbow','link_fore','palm','hand','wrist','finger','thumb','shoulder'))
        leg=lambda b:b.startswith(('hip','link_thigh','link_shank','foot','ankle'))
        kinds=collections.Counter()
        for kk,n,h in R:
            if kk==k:
                s=set()
                for x in h:
                    if x in base: continue
                    a,b=names[x[0]],names[x[1]]
                    s.add('leg-other leg' if leg(a) and leg(b) and side(a)!=side(b) else 'same leg' if leg(a) and leg(b) else 'arm-leg/pelvis' if (armp(a) and (leg(b) or b=='pelvis')) or (armp(b) and (leg(a) or a=='pelvis')) else 'arm-torso/head' if armp(a)!=armp(b) else 'arm-other arm' if side(a)!=side(b) else 'same arm' if armp(a) else 'waist/torso/head')
                kinds.update(s)
        print('   kinds',dict(kinds))
        for t,m in c.most_common(10): print('  ',m,t,('adj' if frozenset(t) in adj else ''),{a:round(b) for a,b in ex[t].items()} if k=='single' else '')

    json.dump([(P['sets']['random'][n][1],[(names[a],names[b]) for a,b in h if (a,b) not in base]) for k,n,h in R if k=='random'][:40],open(W+'/val.json','w'))
    import numpy as _n
    R2=[(P['sets'][kk][n][0],{frozenset((names[a],names[b])) for a,b in h}) for kk,n,h in R if kk=='random']
    def show(tag,sel,keys):
        Q=[q for q,s in R2 if any(sel(*sorted(x)) for x in s if len(x)==2)]
        print('>>',tag,len(Q),[ (k,[round(float(v)) for v in _n.percentile([q.get(k,0) for q in Q],[0,50,100])]) for k in keys] if Q else '', [{k:round(q.get(k,0)) for k in keys} for q in Q[:7]])
    sl=lambda a,b:a.endswith('_left') and b.endswith('_left') and leg(a) and leg(b)
    import itertools
    pc=collections.Counter(tuple(sorted(x)) for q,s in R2 for x in s if len(x)==2 and sl(*sorted(x)))
    print(pc.most_common(8))
    show('same leg',sl,['hip_pitch_left','hip_roll_left','hip_yaw_left','knee_left','ankle_pitch_left','ankle_roll_left'])
    show('pelvis-yoke',lambda a,b:{a,b}=={'pelvis','hip_roll_bracket_left'},['hip_pitch_left','hip_roll_left'])
    show('waist rod',lambda a,b:a=='waist_frame' and b.startswith('waist_rod') ,['waist_roll','waist_pitch'])
    show('waist frame-bracket',lambda a,b:{a,b}=={'waist_frame','waist_bracket'},['waist_roll','waist_pitch'])
