"""Arm and waist test pieces: each part + bolt-ring bosses + a stiff lever ending in a T block where loads go. Writes STEP + cases JSON."""
import sys,json,os;from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE.parents[1]/"cad/templates")); OUT=str(HERE/"out")+"/"; os.makedirs(OUT,exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
import plain  # noqa: F401  (PLAIN=1 leaves the screw holes out)
B,C=S._box,S._cyl
def ring(r0,r1,l,at,ax): return C(r1,l,at,ax)-C(r0,l+1,at,ax)
G=9.81
def T(y,z,top,r=14):      # lever down to z, with a cross bar: pads -Z (any force) and +/-X ends (torsion)
    return C(r,top-z,(0,y,(top+z)/2),"z")+B(-60,60,y-12,y+12,z-24,z)
def loads(y,z,d,m,fx=0,fy=0,tz=0,tag=""):
    """d = lever below the joint; m = outboard kg; fx, fy = force pairs given as moment N.m about the joint; tz torsion N.m"""
    bot=("-Z",{"x":0,"y":y,"z":z-24}); e=[("+X",{"x":60,"y":y,"z":z-12}),("-X",{"x":-60,"y":y,"z":z-12})]
    W=2*G*m; D=d/1000
    c={"reach_fwd":[(bot,[W,0,0])],"reach_side":[(bot,[0,W,0])],
       "peak_fwd":[(bot,[fx/D,0,0])],"peak_side":[(bot,[0,fy/D,0])]}
    f=tz/0.120; c["peak_twist"]=[(e[0],[0,f,0]),(e[1],[0,-f,0])]
    return c
TILT=S.ARM_TILT
LEAN=("link_upper","shoulder_yaw_cup","elbow_bracket","link_forearm","forearm_tube","wrist_bracket","wrist_link","wrist_pitch_pulley",
      "wrist_pitch_pin","elbow_strap","pin_elbow","forearm_end","palm_back","hand_mount","hand_mount_front","wrist_yaw_pin","palm")
def parts():
    """The robot as built, with the left arm's leaning parts turned upright. Do not build with ARM_TILT = 0: the holes in
    streamlined_bolts.json are stored for the built lean."""
    S.ARM_TILT=TILT; P={p.label:p for p in S.build().parts}; S.ARM_TILT=0.0
    up=bd.Pos(0,S.Y_ARM,S.Z_SHOULDER)*bd.Rot(-TILT,0,0)*bd.Pos(0,-S.Y_ARM,-S.Z_SHOULDER)
    for n in LEAN:
        P[n+"_left"]=up*bd.Part(P[n+"_left"].wrapped)
    return P
@model
def armpart():
    S.ARM_TILT=0.0; P=parts(); out={}; y,z=S.Y_ARM,S.Z_SHOULDER; L="_left"
    yi=S.TORSO_HW+S.GAP; hand=582.
    # 1 shoulder bracket: pitch motor's 12 x M4 ring fixed; roll motor bonded in the cradle
    d=330; zz=z-d
    b=P["shoulder_bracket"+L]+ring(19,25,1,(0,yi-.5,z),"y")+C(S.R("shoulder_roll")+.3,60,(0,y,z),"x")+T(y,zz+24,z,20)
    out["shoulder_bracket"]=(b,[("-Y",{"y":yi-1,"x":0,"z":z})],[],loads(y,zz+24,d,3.19+.9*0,fx=60,fy=60,tz=34))
    # 2 upper link: front output ring fixed, rear arm on a bearing stub
    xi=S.LEN("shoulder_roll")/2+S.GAP; zb=z-S.R("shoulder_roll")-2
    b=P["link_upper"+L]+ring(19,25,1,(xi-.5,y,z),"x")+C(8,6,(-xi+3,y,z),"x")+C(27.5,30,(0,y,zb-8-15),"z")+T(y,zz+24,zb-20,20)
    ro=("bore",8,(-xi+3,y,z))
    out["upper_link"]=(b,[("-X",{"x":xi-1,"y":y,"z":z})],[ro],loads(y,zz+24,d,3.19,fx=60,fy=60,tz=34))
    out["upper_link_nobearing"]=(b,[("-X",{"x":xi-1,"y":y,"z":z})],[],loads(y,zz+24,d,3.19,fx=60,fy=60,tz=34))
    # 3 elbow bracket: yaw output ring (6 x M3) fixed, elbow motor bonded
    zy=zb-8-S.LEN("shoulder_yaw"); ze=z-S.L_UPPER; le=S.LEN("elbow")/2
    d=404-111; zz=zy-d; hy=(hand-(z-zy))/hand; he=(hand-(z-zy))/(hand-200)
    b=P["elbow_bracket"+L]+ring(10,16,1,(0,y,zy-S.GAP+.5),"z")+C(S.R("elbow")+.2,2*le-4,(0,y,ze),"y")+T(y,zz+24,ze-10)
    out["elbow_bracket"]=(b,[("+Z",{"x":0,"y":y,"z":zy})],[],loads(y,zz+24,d,2.52,fx=34*he,fy=60*hy,tz=34))
    # 4 forearm link + tube: outboard elbow flange fixed, inboard on a bearing
    d=275; zz=ze-d; yo=y+le+S.GAP; yn=y-le-S.GAP; z_wt=ze-S.L_FOREARM
    b=P["link_forearm"+L]+P["forearm_tube"+L]+ring(10,16,1,(0,yo-.5,ze),"y")+C(8,6,(0,yn+3,ze),"y")+C(17.5,30,(0,y,z_wt+10),"z")+T(y,zz+24,z_wt+2)
    fy=60*(hand-200)/hand
    for nm,ro in (("forearm_link",[("bore",8,(0,yn+3,ze))]),("forearm_link_nobearing",[])):
        out[nm]=(b,[("-Y",{"x":0,"y":yo-1,"z":ze})],ro,loads(y,zz+24,d,1.90,fx=34,fy=fy,tz=34))
    # 5 wrist bracket: servo horn end fixed; pins through both cheeks to a block
    zf=z_wt+4; zp=z_wt-S.WRIST_P; d=zf-(z-546); zz=zf-d; hw=hand-(z-zp)
    b=P["wrist_bracket"+L]+C(5.0,70,(0,y,zp),"y")+B(-12,12,y-18,y+18,zp-12,zp+12)+T(y,zz+24,zp,11)
    out["wrist_bracket"]=(b,[("+Z",{"x":0,"y":y,"z":zf})],[],loads(y,zz+24,d,1.55,fx=12.25*(zf-z+hand)/hw,fy=9.8*(zf-z+hand)/(hw-S.WRIST_Y),tz=4.9))
    # 6 wrist link: pulley fixed (belt torque), far trunnion on its bearing
    zq=zp-S.WRIST_Y; d=170; zz=zp-d; p2=S.belt_radii("wrist_pitch")[1]
    b=P["wrist_link"+L]+C(4.5,60,(0,y,zq),"x")+B(-9,9,y-8,y+8,zq-8,zq+8)+T(y,zz+24,zq,8)
    # bearings: both 5 mm trunnions; the belt torque is held at the pulley's outer face
    out["wrist_link"]=(b,[("+Y",{"x":0,"y":y+35.5+4.5,"z":zp})],[("bore",5,(0,y-25.5,zp))],loads(y,zz+24,d,1.41,fx=12.25,fy=9.8*hw/(hw-S.WRIST_Y),tz=4.9))
    # 7 hand mount: yaw pulley fixed, far bearing; hand below the plate
    d=90; zz=zq-d
    b=P["hand_mount"+L]+T(y,zz+24,zq-S.PALM_D+2,9)+C(4,6,(-30,y,zq),"x")
    c=loads(y,zz+24,d,1.23,fx=12.25*(hw-S.WRIST_Y)/hw,fy=9.8,tz=4.9)
    out["hand_mount"]=(b,[("+X",{"x":39,"y":y,"z":zq})],[],c)
    # 8 waist frame: both flanges fixed to the torso, motors bonded, rods and cross pins as loads. u-joint force from statics.
    u=S.Z_UW; xm,zm,rm,lm=S.W_CRANK-S.W_BX,u+S.W_H,S.R("waist_a"),S.LEN("waist_a"); xw=S.TORSO_LOW[0]/2-S.WALL-.2
    b=P["waist_frame"]
    for s in (1,-1):
        b+=C(rm+.3,lm-3,(xm,s*(lm/2+1),zm),"y")+B(-S.W_BX-6,xm,*sorted((s*(S.W_Y-6),s*(S.W_Y+6))),zm-12,zm+12)
    b+=B(xm-20,xm+20,-5,5,zm-20,zm+20)
    rod=lambda s:("-Z",{"x":(xm-S.W_BX-6-rm)/2,"y":s*S.W_Y,"z":zm-12},18)
    fx=[("+X",{"x":xw}),("-X",{"x":-xw})]; pin=lambda s:("bore",6,(0,s*22.5,u))
    W=2*G*17.5
    def wc(Fa,Fb): return [(rod(1),[0,0,-Fa]),(rod(-1),[0,0,-Fb]),(pin(1),[0,0,(Fa+Fb+W)/2]),(pin(-1),[0,0,(Fa+Fb+W)/2])]
    Fp=105/.068
    out["waist_frame"]=(b,fx,[],{"2g_550N":wc(550,550),"peak_lean":wc(Fp,Fp),"peak_roll":wc(Fp,-Fp)})
    # 9 waist cross: y pins carried by the frame, x pins by the bracket
    b=P["waist_cross"]
    for s in (1,-1): b+=ring(5.9,6.6,5,(0,s*22.5,u),"y")+ring(5.9,6.6,8,(s*18,0,u),"x")
    out["waist_cross"]=(b,[("bore",6.6,(18,0,u)),("bore",6.6,(-18,0,u))],[],{"peak":[(("bore",6.6,(0,s*22.5,u)),[0,0,-(2*Fp+W)/2]) for s in(1,-1)],"peak_side":[(("bore",6.6,(0,s*22.5,u)),[(2*Fp+W)/4,0,-(2*Fp+W)/2]) for s in(1,-1)]})
    # 10 torso (printed): held at the two waist flanges, one arm at peak torque or at full reach
    b=P["torso"]+B(xw-.5,xw+1,-63,63,zm-rm-3,zm-26)+B(-xw-1,-xw+.5,-44,44,zm-rm-3,zm-26)
    yt=S.TORSO_HW; b+=C(S.R("shoulder_pitch")+.3,20,(0,yt-12,z),"y")+C(32,214,(0,yt+95,z),"y")+B(-60,60,yt+201,yt+229,z-34,z+34)
    ar=("-Z",{"x":0,"y":yt+215,"z":z-34}); e=[("+X",{"x":60,"y":yt+215,"z":z}),("-X",{"x":-60,"y":yt+215,"z":z})]
    out["torso"]=(b,[("+X",{"x":xw-.5}),("-X",{"x":-xw+.5})][:0]+[("-X",{"x":xw-.5}),("+X",{"x":-xw+.5})],[],{"reach_side":[(ar,[0,0,-2*G*3.19*330/217])],"peak_side":[(ar,[0,0,-60/.217])],"peak_pitch":[(e[0],[0,0,-500]),(e[1],[0,0,500])]})
    J={}
    for k,(b,fx,ro,cs) in out.items():
        ss=sorted(b.solids(),key=lambda q:-q.volume); print(k,"solids",len(ss),[round(q.volume) for q in ss[:3]])
        bd.export_step(ss[0],OUT+k+".step"); J[k]={"fix":fx,"roller":ro,"cases":cs}
    json.dump(J,open(OUT+"cases.json","w"),indent=1)
    return bd.Box(1,1,1)
if __name__=="__main__": armpart()
