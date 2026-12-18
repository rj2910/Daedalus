"""Scratch only: skeleton with MyActuator's own STEP models in the left side and waist."""
import sys
sys.path.insert(0,"@REPO@/cad/templates")
import build123d as bd
from build123d import GeomType
from cad import model
from cad.build123d import free,gear_pair,mechanism_state
import streamlined as S
V=bd.Vector
# id: (output direction in the file, centre of the envelope)
M={"myactuator-rh-25":(V(0,1,0),V(0,-5.25,0)),"myactuator-x10-200":(V(0,-1,0),V(-1.25,9.06,124)),
"myactuator-x4-36-l":(V(0,0,-1),V(0,0,2)),"myactuator-x6-60":(V(0,1,0),V(0,33.75,0)),"myactuator-x8-120":(V(0,0,-1),V(-.13,.5,-11.12))}
OUT={"hip_pitch":V(0,1,0),"hip_roll":V(1,0,0),"hip_yaw":V(0,0,-1),"knee":V(0,1,0),"ankle_a":V(0,1,0),"ankle_b":V(0,-1,0),
"waist_yaw":V(0,0,1),"shoulder_pitch":V(0,1,0),"shoulder_roll":V(1,0,0),"shoulder_yaw":V(0,0,-1),"elbow":V(0,1,0)}
def perp(d):
    a=V(1,0,0) if abs(d.X)<.8 else V(0,0,1); return (a-d*a.dot(d)).normalized()
@model
def fit():
    rig=S.build(); cache={}
    for p in rig.parts:
        if not p.label.startswith("actuator_"): continue
        j=p.label[9:].replace("_left","")
        if j not in OUT: continue
        mid=S.MOTOR[j]
        if mid not in cache:
            s=bd.import_step(f"@REPO@/vendor/myactuator/{mid}/motor.step"); cache[mid]=bd.Compound(list(s.solids()))
        f=[f for f in p.faces() if f.geom_type==GeomType.CYLINDER][0]; d=f.axis_of_rotation.direction
        if d.dot(OUT[j])<0: d=-d
        o,c=M[mid]
        src=bd.Plane(c,x_dir=perp(o),z_dir=o); dst=bd.Plane(p.bounding_box().center(),x_dir=perp(d),z_dir=d)
        p.wrapped=(dst.location*src.location.inverse()*cache[mid]).wrapped
    a=bd.Compound(children=rig.parts,label="fit"); free(a)
    for n,r in rig.couplings: gear_pair(a,n,**r)
    for n in ("squat","knee_up","stride"): mechanism_state(a,n,**S.with_linkage(S.POSES[n]))
    return a
if __name__=="__main__": fit()
