import sys,json,os;from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE.parents[1]/"cad/templates")); OUT=str(HERE/"out")+"/"; os.makedirs(OUT,exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
B,C=S._box,S._cyl
def ring(r0,r1,l,at,ax): return C(r1,l,at,ax)-C(r0,l+1,at,ax)
@model
def fepart2():
    P={p.label:p for p in S.build().parts}
    b=P["waist_bracket"]+ring(18,27,1,(0,0,S.Z_YAW+S.GAP-.5),"z")+C(4,14,(0,0,S.Z_UW),"x")
    for sx in (1,-1): b+=C(4,60,(sx*18,0,S.Z_UW),"x") if 0 else C(6,8,(sx*18,0,S.Z_UW),"x")
    b+=B(-6,6,-6,6,S.Z_UW-6,S.Z_UW+10)+C(6,30,(0,0,S.Z_UW),"x")
    for sy in (1,-1): b+=B(-S.W_BX-3,-S.W_BX+3,sy*S.W_Y-3,sy*S.W_Y+3,S.Z_UW+S.W_BZ,S.Z_UW+S.W_BZ+9)
    bd.export_step(b.solids()[0],OUT+f"waistbracket.step"); print("solids",len(b.solids()))
    Y=128.5
    p=P["pelvis"]+ring(S.R("hip_pitch")-9,S.R("hip_pitch")+.5,40,(0,30,S.Z_HIP),"y")+C(54,10,(0,50,S.Z_HIP),"y")+C(30,90,(0,90,S.Z_HIP),"y")+B(-12,12,116,140,0,S.Z_HIP)
    bd.export_step(p.solids()[0],OUT+f"pelvisload.step"); print("solids",len(p.solids()))
    return bd.Box(1,1,1)
if __name__=="__main__": fepart2()
