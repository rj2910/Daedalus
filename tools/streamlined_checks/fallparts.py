"""Parts that hit the floor in sim/fall_test.py, each loaded with 1 kN on the spot that hits (the study is linear: scale it)."""
import sys,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE.parents[1]/"cad/templates")); OUT=str(HERE/"out_fall")+"/"; os.makedirs(OUT,exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
B,C=S._box,S._cyl
def ring(r0,r1,l,at,ax): return C(r1,l,at,ax)-C(r0,l+1,at,ax)
@model
def fallparts():
    S.ARM_TILT=0.0; P={p.label:p for p in S.build().parts}; out={}; y,ZH=S.Y_LEG,S.Z_HIP
    r=S.PELVIS_R; b=P["pelvis"]
    for s in (1,-1): b+=B(-r-4,-r+6,*sorted((s*30,s*60)),ZH-10,ZH+10)
    out["pelvis"]=(b,[("+Z",{"x":0,"y":0,"z":S.Z_WAIST})],[],{"back":[(("-X",{"x":-r-4,"y":s*45}),[500,0,0]) for s in(1,-1)]})
    hw=S.PELVIS_HW; out["pelvis_on_motors"]=(b+C(S.R("hip_pitch")+.4,2*hw-2,(0,0,ZH),"y"),*out["pelvis"][1:])
    u=S.Z_UW; zm,rm,xw=u+S.W_H,S.R("waist_a"),S.TORSO_LOW[0]/2-S.WALL-.2
    b=P["torso"]+B(xw-.5,xw+1,-63,63,zm-rm-3,zm-26)+B(-xw-1,-xw+.5,-44,44,zm-rm-3,zm-26)
    b+=B(-77,-72,-40,40,1060,1110)
    out["torso"]=(b,[("-X",{"x":xw-.5}),("+X",{"x":-xw+.5})],[],{"back":[(("-X",{"x":-77,"y":0}),[1000,0,0])]})
    xi=S.LEN("hip_roll")/2+S.GAP; xr=xi+S.REAR_ROOM; zt=ZH-S.YAW_DROP
    b=P["hip_roll_bracket_left"]+ring(36,41.5,1,(xi-.5,y,ZH),"x")+ring(11,16,1,(-xr+.5,y,ZH),"x")+C(45,30,(0,y,zt-15),"z")+B(-xr-18,-xr-4,y-13,y+13,zt+2,zt+30)
    out["hip_yoke"]=(b,[("-X",{"x":xi-1,"y":y,"z":ZH})],[("bore",11,(-xr-2,y,ZH))],{"back":[(("-X",{"x":-xr-18,"y":y}),[1000,0,0])]})
    yp=S.Y_PLATE
    b=P["hip_pitch_bracket_left"]+ring(30,41,1,(0,yp-S.PLATE-.5,ZH),"y")+C(S.R("hip_roll")+.3,60,(0,y,ZH),"x")+B(-20,20,y+50,y+60,ZH-20,ZH+20)
    out["hip_pitch_bracket"]=(b,[("-Y",{"x":0,"y":yp-S.PLATE-1,"z":ZH})],[],{"side":[(("+Y",{"x":0,"y":y+60,"z":ZH}),[0,-1000,0])],"side_off_centre":[(("+Y",{"x":0,"y":y+60,"z":ZH}),[0,-707,707])]})
    ya,ze,le=S.Y_ARM,S.Z_SHOULDER-S.L_UPPER,S.LEN("elbow")/2; yo=ya+le+S.GAP; yn=ya-le-S.GAP
    b=P["link_forearm_left"]+P["forearm_tube_left"]+ring(10,16,1,(0,yo-.5,ze),"y")+C(8,6,(0,yn+3,ze),"y")+B(-12,12,yo+5,yo+10,ze-12,ze+12)
    out["forearm_elbow_hit"]=(b,[("-Y",{"x":0,"y":yo-1,"z":ze})],[("bore",8,(0,yn+3,ze))],{"side":[(("+Y",{"x":0,"y":yo+10,"z":ze}),[0,-1000,0])]})
    z,zb=S.Z_SHOULDER,S.Z_SHOULDER-S.R("shoulder_roll")-2; xi=S.LEN("shoulder_roll")/2+S.GAP
    b=P["link_upper_left"]+ring(19,25,1,(xi-.5,ya,z),"x")+C(8,6,(-xi+3,ya,z),"x")+C(27.5,150,(0,ya,zb-83),"z")+B(-12,12,ya+15,ya+35,ze-12,ze+12)
    out["upper_link"]=(b,[("-X",{"x":xi-1,"y":ya,"z":z})],[("bore",8,(-xi+3,ya,z))],{"elbow_hit":[(("+Y",{"x":0,"y":ya+35,"z":ze}),[0,-1000,0])]})
    u=S.Z_UW; xm,zm,rm,lm=S.W_CRANK-S.W_BX,u+S.W_H,S.R("waist_a"),S.LEN("waist_a"); xw=S.TORSO_LOW[0]/2-S.WALL-.2
    b=P["waist_frame"]+B(-xw-3,-xw+1,-30,30,zm-rm,zm-30)
    for s in (1,-1): b+=C(rm+.3,lm-3,(xm,s*(lm/2+1),zm),"y")
    b+=B(xm-20,xm+20,-5,5,zm-20,zm+20)
    out["waist_frame"]=(b,[("bore",6,(0,22.5,u)),("bore",6,(0,-22.5,u)),("+X",{"x":xw})],[],{"back":[(("-X",{"x":-xw-3,"y":0}),[1000,0,0])]})
    J={}
    for k,(b,fx,ro,cs) in out.items():
        ss=sorted(b.solids(),key=lambda q:-q.volume); print(k,"solids",len(ss),[round(q.volume) for q in ss[:3]])
        bd.export_step(ss[0],OUT+k+".step"); J[k]={"fix":fx,"roller":ro,"cases":cs}
    json.dump(J,open(OUT+"cases.json","w"),indent=1)
    return bd.Box(1,1,1)
if __name__=="__main__": fallparts()
