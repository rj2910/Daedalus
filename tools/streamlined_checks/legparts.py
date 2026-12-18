"""Leg parts with bolt-ring bosses (their own faces to fix) and stiff levers to the point where the ground pushes."""
import sys,json,os;from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE.parents[1]/"cad/templates")); OUT=str(HERE/"out")+"/"; os.makedirs(OUT,exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
B,C=S._box,S._cyl
y=S.Y_LEG;ZH,ZK,ZU=S.Z_HIP,S.Z_KNEE,S.Z_U0
def ring(r0,r1,l,at,ax): return C(r1,l,at,ax)-C(r0,l+1,at,ax)
@model
def fepart():
    P={p.label:p for p in S.build().parts}
    out={}
    xi=S.LEN("hip_roll")/2+S.GAP; xr=xi+S.REAR_ROOM; zt=ZH-S.YAW_DROP
    # ground pad: 12 mm square at the sole under CoP
    def lever(x,top,r=22): # vertical post offset to CoP x, joined at height top
        return C(r,top-30,(0,y,(top+30)/2),"z")+B(min(0,x)-r,max(0,x)+r,y-r,y+r,10,40)+B(x-8,x+8,y-8,y+8,0,11)
    a,c=S.TUBE_X; kh=S.LEN("knee")/2; zc=ZK+S.R("knee")+S.PLATE; zy=zt-S.LEN("hip_yaw")
    tube=B(a+.4,c-.4,y-kh+.4,y+kh-.4,zc-4,zy-S.GAP-5)-B(a+6.5,c-6.5,y-kh+6.5,y+kh-6.5,zc-5,zy)
    for n,x in (("mid",22),("toe",108)):
        b=P["hip_roll_bracket_left"]
        b=b+ring(36,41.5,1,(xi-.5,y,ZH),"x")+ring(11,16,1,(-xr+.5,y,ZH),"x")+ring(38,47,12,(0,y,zt-5.9),"z")+C(47,10,(0,y,zt-16),"z")+lever(x,zt-12)
        out[f"hiproll_{n}"]=b
        zy=zt-S.LEN("hip_yaw")
        b=P["link_thigh_left"]+tube+ring(22,32,1,(0,y,zy-S.GAP+.5),"z")+C(S.R("knee")+S.BORE,30,(0,y,ZK),"y")+lever(x,ZK)
        out[f"thigh_{n}"]=b
    ky=S.LEN("knee")/2+S.GAP
    b=P["link_shank_left"]+P["shank_plate_left"]+ring(31,41,1,(0,y+ky-.5,ZK),"y")+ring(12,17,1,(0,y-ky+.5,ZK),"y")
    b+=C(6,66,(0,y,ZU),"y")+C(9,30,(0,y,ZU),"y")+B(-10,10,y-10,y+10,ZU-30,ZU)
    for s,h in ((1,S.H_A),(-1,S.H_B)):
        z=ZU+h
        b+=C(S.R("ankle_a")+S.BORE,2*S.CRANK_IN-10,(0,y,z),"y")+B(-68,0,y+s*35-6+s*0,y+s*35+6,z-8,z+8)+B(-68,-52,min(y+s*35,y+s*58),max(y+s*35,y+s*58),z-8,z+8)
    out["shank"]=b
    f=P["foot_left"]+B(88,130,y-58,y+58,-10,.5)
    out["foot"]=f
    yp=S.Y_PLATE
    b=P["hip_pitch_bracket_left"]+ring(30,41,1,(0,yp-S.PLATE-.5,ZH),"y")+(C(S.R("hip_roll"),62,(0,y,ZH),"x"))
    for n,x in (("mid",22),("toe",108)):
        out[f"hippitch_{n}"]=b+lever(x,ZH)
    for k,b in out.items():
        ss=b.solids(); print(k,"solids",len(ss))
        c=bd.Compound([max(ss,key=lambda q:q.volume)]) if len(ss)>1 else ss[0]
        bd.export_step(c,OUT+f"{k}.step")
    return bd.Box(1,1,1)
if __name__=="__main__": fepart()
