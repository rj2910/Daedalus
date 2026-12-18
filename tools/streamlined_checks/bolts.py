"""Motor flange bolts, by hand. Class 12.9 screws. Preload from 75 % of proof on the stress area; friction 0.15, dry anodised."""
import math
AS={3:5.03,4:8.78,5:14.2}; MIN={3:4.48,4:7.75,5:12.7}; CORE={3:2.5,4:3.3,5:4.2}
SP=970; SY=1100; TAU=0.6*1220; MU=.15
def check(name,n,d,pcd,T,M,F,thread,note=""):
    """T torque about the axis, M bending across it (N.m), F shear (N). thread = engaged length in the motor (aluminium, shear 200 MPa)"""
    L0=.75*SP*AS[d]; r=pcd/2000
    strip=.75*math.pi*d*thread*200; P=min(L0,strip/1.5)          # keep 1.5 on the motor's threads
    slip=MU*P*n; need=T/r+F                                         # N at the bolt circle
    ten=4*M/(n*2*r)                                               # extra pull on the worst screw if the joint opened
    gap=P/ten if ten else 99                                        # joint stays closed while preload > pull
    shear=TAU*MIN[d]*n/need
    print(f"| {name} | {n} x M{d} on {pcd} | {T:g} / {M:g} / {F:g} | {P/1000:.1f} | {slip/need:.1f} | {gap:.1f} | {shear:.1f} | {note}")
G=9.81
print("| joint | screws | torque / bending N.m / shear N | preload kN | grip | stays closed | shear |")
BW=882; 
check("hip pitch output",12,5,72,200,176*.682+882*.0,900,5.5)
check("hip roll output",16,4,77,142,882*.062,900,6)
check("hip yaw output",12,4,55,105,176*.58+882*.022,900,5)
check("knee output",12,5,72,200,176*.35,900,5.5)
check("ankle motors output",12,4,55,105,1750*.02,1750,5)
check("waist yaw output",12,4,44,60,2*105+.0,700,5,"waist lean at both motors' peak")
check("waist a/b output",12,4,55,105,1544*.013,1544,5)
check("shoulder pitch output",12,4,44,60,60,220,5)
check("shoulder roll output",12,4,44,60,60,220,5)
check("shoulder yaw output",6,3,26,34,48.7,110,5)
check("elbow output",6,3,26,34,39.4*.5,110,5,)
print("housings")
check("hip pitch housing (16 x M4 front)",16,4,116.5,200,120,900,6)
check("hip roll housing (8 x M4 through)",8,4,102,142,55,900,8)
check("hip yaw housing (10 x M3)",10,3,88,105,121,900,5)
check("knee housing (16 x M4)",16,4,116.5,200,62,900,6)
check("ankle/waist housing (10 x M3)",10,3,88,105,35,1750,5)
check("waist yaw housing (10 x M3)",10,3,72.5,60,210,700,6)
check("shoulder pitch/roll housing (10 x M3)",10,3,72.5,60,60,220,6)
check("shoulder yaw housing (6 x M3 48)",6,3,48,34,48.7,110,6)
