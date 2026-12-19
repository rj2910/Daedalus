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

# The X6 and X8 housings also have two 5 mm dowel pins, a close fit (5 H7) in our 3 mm rings. Here the pins carry everything, no friction.
print("\n| housing pins | torque / shear | load per pin N | crushing the ring | shearing the pin |")
def pins(name, r, deep, T, F):
    p = T / r / 2 + F / 2
    print(f"| {name} | {T:g} / {F:g} | {p:.0f} | {deep * 5 * 503 / p:.1f} | {math.pi * 6.25 * 300 / p:.1f} |")      # ring 7075 at yield; pin as mild steel
pins("ankles, waist lean (X8)", .044, 2.5, 105, 1750)
pins("hip yaw (X8)", .044, 2.5, 105, 900)
pins("waist yaw (X6)", .03625, 2.0, 60, 700)
pins("shoulder pitch, roll (X6)", .03625, 2.0, 60, 220)

# Screws that hold the two separate rings to the body
def ringscrews(name, n, r, T, M, F, cap, pull=None, radial=False):
    t = T / r / n + F / n; a = 4 * M / (n * 2 * r)          # sideways, along the axis
    s = math.hypot(t, a) if radial else t
    print(f"| {name} | {n} x M3 | sideways {s:.0f} N, {cap / s:.1f}x" + ("" if radial else f" | pull {a:.0f} N, {pull / a:.1f}x") + " |")
print("\n| ring | screws | load per screw, margin |")
ringscrews("hip pitch ring, radial through the barrel (4 mm wall, crushing at yield)", 8, .0625, 200, 120, 900, 3 * 4 * 503, radial=True)
ringscrews("shoulder pitch ring into the printed torso (6 mm thread, plastic at 25 MPa shear, 50 MPa crushing)", 8, .0475, 60, 60, 220, 3 * 6 * 50, math.pi * 3 * 6 * .75 * 25)

# Idler bearings: load from bearingparts.py; static ratings of the common 6901 / 6902
print("\n| bearing | worst load N | static rating N | margin | press fit that stays tight at +60 C |")
for n, p, c0, d in (("shoulder roll 6901", 867, 1340, 24), ("elbow 6901", 713, 1340, 24), ("hip roll 6902, walking", 484, 2240, 28),
                    ("hip roll 6902, hip pitch motor stalled", 1818, 2240, 28), ("knee 6902", 853, 2240, 28)):
    print(f"| {n} | {p} | {c0} | {c0 / p:.1f} | {d * (23.4e-6 - 12.5e-6) * 40 * 1000:.0f} um |")

# Groups that are not a full circle, with the screws where they really are (tools/assembly/screws.json): elastic share per screw
def group(name, pts, sizes, centre, F, T, M, deep):
    """In-plane force F (2 numbers) at `centre` with torque T, and bending M (N.m) about the group's weakest axis. Friction alone, then shear alone."""
    k = [AS[s] for s in sizes]; K = sum(k); c = [sum(a * p[i] for a, p in zip(k, pts)) / K for i in (0, 1)]
    q = [(p[0] - c[0], p[1] - c[1]) for p in pts]; J = sum(a * (x * x + y * y) for a, (x, y) in zip(k, q))
    t = T * 1000 + (centre[0] - c[0]) * F[1] - (centre[1] - c[1]) * F[0]
    load = [math.hypot(a * F[0] / K - t * a * y / J, a * F[1] / K + t * a * x / J) for a, (x, y) in zip(k, q)]
    pre = [min(.75 * SP * AS[s], .75 * math.pi * s * deep * 200 / 1.5) for s in sizes]
    pull = [0] * len(pts)
    if M:
        for deg in range(0, 180, 5):
            w = math.radians(deg); u = [x * math.cos(w) + y * math.sin(w) for x, y in q]; I = sum(a * z * z for a, z in zip(k, u))
            pull = [max(o, M * 1000 * a * abs(z) / I) for o, a, z in zip(pull, k, u)]
    grip = min(MU * p / l for p, l in zip(pre, load)); shear = min(TAU * MIN[s] / l for s, l in zip(sizes, load)); open_ = min(p / max(z, 1) for p, z in zip(pre, pull))
    print(f"| {name} | worst screw {max(load):.0f} N sideways, {max(pull):.0f} N pull | grip {grip:.1f} | shear {shear:.1f} | stays closed {open_:.1f} |")
print("\n| group | load | grip | shear | closed |")
hy = [(27.4, 126.1), (22.5, 112.7), (-15.8, 106.0), (-24.9, 116.9), (-27.4, 130.9), (-22.5, 144.3), (15.8, 151.0), (24.9, 140.1)]
group("hip yaw output, 8 x M4", hy, [4] * 8, (0, 128.5), (900, 0), 105, 121.5, 5)
# Loose ring of the second waist motor: the rod pulls 1544 N (motor peak) at x = -58, level with the motor axis. The rod's sideways lever is
# taken by the motor ring's faces; the torso screw at the top of the tab is left out, so this is on the safe side.
WR = [(48.0, -46.2), (55.8, -36.4), (-4.0, -47.4)]
group("waist ring b, 1 x M5 + 2 x M4", WR, [5, 4, 4], (-58, 0), (0, -1544), 0, 0, 9)
group("waist ring b, at 46 % of motor peak", WR, [5, 4, 4], (-58, 0), (0, -710), 0, 0, 9)
# so two 5 mm pins, far apart, take all of it, as if there were no friction
(xa, _), (xb, _) = PINS = [(57.0, -47.0), (-17.5, -45.5)]; far = 1544 * (xa + 58) / (xa - xb); near = far - 1544
print(f"| waist ring b, two 5 mm pins | {far:.0f} and {near:.0f} N | shearing the pin {math.pi * 6.25 * 300 / far:.1f} | crushing the aluminium {5 * 6 * 503 / far:.1f} |")
