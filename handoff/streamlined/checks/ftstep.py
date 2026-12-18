import sys
from build123d import import_step
s=import_step(sys.argv[1]); b=s.bounding_box(); print('bbox',[round(v,2) for v in (*b.min,*b.max)],'solids',len(s.solids()))
for q in sorted(s.solids(),key=lambda q:-q.volume)[:12]:
    c=q.bounding_box(); print(q.label,round(q.volume),[round(v,1) for v in (*c.min,*c.max)])
h={}
from build123d import GeomType
for f in s.faces().filter_by(GeomType.CYLINDER):
    a=f.axis_of_rotation
    if a is None: continue
    d=a.direction; k=max(range(3),key=lambda i:abs(tuple(d)[i])); c=f.center(); p=tuple(a.position); r=f.radius
    if r<14: fb=f.bounding_box(); h.setdefault((('xyz'[k]),round(r,2)),set()).add((tuple(round(p[i],2) for i in range(3) if i!=k),round(tuple(fb.min)[k],1),round(tuple(fb.max)[k],1)))
for k,v in sorted(h.items()):
    if 3<=len(v)<=24: print(k,sorted(v)[:12])
