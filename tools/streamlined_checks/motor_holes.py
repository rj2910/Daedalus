import sys,math,os
from collections import defaultdict
from OCP.STEPControl import STEPControl_Reader
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder
V=os.environ["MOTORS"]+"/myactuator-"
for m in sys.argv[1:]:
    r=STEPControl_Reader(); r.ReadFile(V+m+"/motor.step"); r.TransferRoots(); s=r.OneShape()
    e=TopExp_Explorer(s,TopAbs_FACE); C=[]
    while e.More():
        a=BRepAdaptor_Surface(TopoDS.Face(e.Current()))
        if a.GetType()==GeomAbs_Cylinder:
            c=a.Cylinder(); d=c.Axis().Direction(); p=c.Axis().Location(); R=c.Radius()
            d=(d.X(),d.Y(),d.Z()); p=(p.X(),p.Y(),p.Z()); u=(a.LastUParameter()-a.FirstUParameter())
            t0=sum(x*y for x,y in zip(p,d)); C.append((R,d,p,t0+a.FirstVParameter(),t0+a.LastVParameter(),u))
        e.Next()
    R,d,p,_,_,_=max(C,key=lambda c:c[0]); g=defaultdict(float)
    print("==",m,"big r",round(R,1),"axis",[round(x) for x in d]); ends=[]
    for (r1,d1,p1,a,b,u) in C:
        k=sum(x*y for x,y in zip(d,d1))
        if abs(abs(k)-1)>1e-3: continue
        if k<0:a,b=-b,-a
        v=[x-y for x,y in zip(p1,p)]; t=sum(x*y for x,y in zip(v,d)); q=math.sqrt(max(0,sum(x*x for x in v)-t*t)); ends+=[a,b]
        if 1.0<=r1<=3.3 and q>5: g[(round(r1,2),round(2*q,1),round(a,1),round(b,1))]+=u/(2*math.pi)
    print(" span",round(min(ends),1),round(max(ends),1))
    for k,v in sorted(g.items(),key=lambda x:(x[0][2],x[0][1])):
        if v>=3: print("  r%.2f PCD %.1f z %.1f..%.1f n=%.1f"%(*k,v))
