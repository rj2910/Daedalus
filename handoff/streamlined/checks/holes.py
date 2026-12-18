import sys,math
from build123d import import_step,GeomType
s=import_step(sys.argv[1]); b=s.bounding_box(); print('bbox',[round(v,1) for v in (*b.min,*b.max)])
# every small cylinder, grouped by axis direction, radius, distance from the motor axis and depth range
from collections import defaultdict
ax=sys.argv[2]; k='xyz'.index(ax); o=[i for i in range(3) if i!=k]; cx=[float(v) for v in sys.argv[3].split(',')]
g=defaultdict(set)
for f in s.faces().filter_by(GeomType.CYLINDER):
    a=f.axis_of_rotation; r=f.radius
    if a is None or not .7<r<4 or abs(tuple(a.direction)[k])<.99: continue
    p=tuple(a.position); u,v=p[o[0]]-cx[0],p[o[1]]-cx[1]; fb=f.bounding_box()
    if f.is_circular_concave if hasattr(f,'is_circular_concave') else True:
        g[(round(r*2,2),round(2*math.hypot(u,v),1),round(tuple(fb.min)[k],1),round(tuple(fb.max)[k],1))].add(round(math.degrees(math.atan2(v,u)))%360)
for q,v in sorted(g.items(),key=lambda t:(t[0][2],t[0][1])):
    if 3<=len(v)<=24 and q[1]>8: print('hole d%.2f on PCD %.1f, %s %.1f..%.1f: n=%d at %s'%(q[0],q[1],ax,q[2],q[3],len(v),sorted(v)[:8]))
