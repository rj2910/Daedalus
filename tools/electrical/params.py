"""Every number the electrical model uses, each with where it came from.

Kinds of value (the `kind` of every P):
  sheet       read off a maker's sheet (vendored PDF or a sheet quoted in the repo), page given
  repo        a figure already in the repo (file given)
  physics     a physical constant or a standard table
  assumption  NOT from a sheet: ours, stated, flagged in every finding that uses it, and listed in the README
  unknown     no figure; the finding that needs it is "unknown" until the sheet or a bench measure supplies it

Vendored PDFs are git-ignored (vendor/myactuator/, vendor/feetech/; URLs and sha256 in Daedalus PR #40). They were read on
23 Dec 2026 with pypdfium2 (the same tool as handoff/streamlined/checks/pdf.py).

Power-part sheets (owner's approval, 23 Dec 2026), git-ignored in vendor/datasheets/, from the makers' own sites:
  molicel-p50b.pdf     https://www.molicel.com/wp-content/uploads/Product-Data-Sheet-of-INR-21700-P50B-80122.pdf
                       393,656 bytes, sha256 867a4873b71a7c5b758be83f8371daf5ca5cb624675ac85b405dc227504df20c (Version 1.1)
  optifuse-mida.pdf    https://www.optifuse.com/optifuse_ecommerce_tools/datasheets/MIDA.pdf
                       897,886 bytes, sha256 2cec004a2a614d4240dae81a735cb33225e8a598ef399a1343705c5f1b453a83 (Rev N 08/2025)
  meanwell-ddr-15.pdf  https://www.meanwell.com/Upload/PDF/DDR-15/DDR-15-SPEC.PDF
                       690,943 bytes, sha256 1ad4946787ecaf9962f1e067e89a967f96dbe9dae86a70f4806053707edc2e19 (2026-03-31)
Littelfuse 997 and TE LEV100: both makers' sites refused the download (HTTP 403). With the owner's yes (23 Dec), distributor copies:
  te-lev100.pdf        https://www.farnell.com/datasheets/1728703.pdf
                       162,501 bytes, sha256 10c64755be8a470f3097ebd9cbbead7f0bb21231df8a01384c35927382d6edab
                       Tyco Electronics (TE) KILOVAC LEV100 Series, doc 6-1773450-9 (04-08), 6 pages: TE's own sheet on Farnell
  littelfuse-997.pdf   the owner's own copy (24 Dec), from Littelfuse (Littelfuse-Datasheet-997-MINI58V-r4-0.pdf; the Arrow copy did
                       not answer on 23 Dec): 620,797 bytes, sha256 437b1fd2c8cb3ef16107ec14d096b31ef3c3cb83893325234e880deb7540393e.
                       Littelfuse MINI Series Blade Fuses - Rated 58V (0997xxx.WXN, 2-30 A), revised 11/18/2025, 3 pages.
                       Read 24 Dec; its figures go into the fuse rows after Daedalus #68 merges.
  littelfuse-s6025ltp.pdf   the owner's own copy (24 Dec), from Littelfuse (Littelfuse-Thyristor-Sxx20x-Sxx25x-Datasheet.pdf):
                       915,291 bytes, sha256 24a920294dbd109a77ad6d49557eca565668d6e23bb67c610b07311df87869ae, 9 pages.
                       Littelfuse Teccor brand Thyristors, 20/25 Amp Standard SCRs, Sxx20x & Sxx25x, revised BO.12/10/20.
                       S6025LTP = 600 V, 25 A device, TO-220 isolated, tube (p.8-9). Read 24 Dec.
  bel-uiq48t20120.pdf  the owner's own copy (saved 23 Dec into build round 2's vendor/ as ds_BPS_uiq48t20120_series-2309000.pdf),
                       copied here: 2,098,470 bytes, sha256 65624fb3e4fd6198abdd18cb5cf82a4c10f2d46f7f26548504107fabac67185e.
                       Bel Power Solutions UIQ48T20120, BCD.00351_AC (2017), 18 pages. Every page is stamped "END OF LIFE".
  recom-rpmgq-20-simpex.pdf   saved by the owner (24 Dec): 316,933 bytes,
                       sha256 a40086d13ac3f6d03869ffdb480b1b43cef8a9527ffd25b7104d7b421e0e569b, 7 pages.
                       RECOM RPMGQ-20 series (RPMGQ5.0-20, RPMGQ12-20), REV 0/2022.
  arcol-hs-series-rs-A700000015436906.pdf   RS-hosted copy, with the owner's yes (23 Dec), saved by the coordinator:
                       221,207 bytes, sha256 c25daa33c2265451134e6b1a5458e7e0cb986aef195f0d0c90f7d71e0089899c, 2 pages.
                       Ohmite / Arcol HS(M) Series aluminium housed resistors, rev 4/24-1.

Build round 2 (Daedalus PR #51, branch claude/build-round-2, commit 472990a, not merged when read on 23 Dec 2026):
handoff/streamlined/POWER_BOARD.md (brake resistor, pre-charge sequencer, converters) and HANDOFF.md "Battery and power rules".
These are the design's chosen values (kind "repo", cited "R2"), not maker's sheets: R2 read the Bel SQE48T20120 sheet itself.

Build round 2 as merged (Daedalus #51, main 1ba3c66, 23 Dec 2026): POWER_BOARD.md (brake resistor Arcol HS100 1R J on a
170 x 120 x 3 mm plate, the Bel UIQ48T20120 12 V brick, Pololu D24V150F6, Mean Well RSDW40G-12, the servo stall rule) and
humanoidCables.json (leg board feeds, its two supply pairs, the 2 x 14 AWG brake pair). Cited "R2 final".

Bench measurements replace the values marked `calibrate=` through calibration.json (see calibration.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math


@dataclass(frozen=True)
class P:
    value: object
    unit: str
    kind: str            # sheet | repo | physics | assumption | unknown
    source: str
    calibrate: str = ""  # name of the calibration.json key that overrides it, if any


_CAL = None


def calibration() -> dict:
    """calibration.json next to this file: bench measurements that replace marked parameters (null = not measured yet)."""
    global _CAL
    if _CAL is None:
        import json
        from pathlib import Path
        f = Path(__file__).with_name("calibration.json")
        _CAL = json.loads(f.read_text()) if f.exists() else {}
    return _CAL


def v(p: P):
    """The value of p: the bench value from calibration.json when one is set for it, else the cited value."""
    if p.calibrate:
        meas = calibration().get("values", {}).get(p.calibrate, {}).get("measured")
        if meas is not None:
            return meas
    return p.value


def motor_cal(model_id: str, key: str):
    """Per-motor bench value (calibration.json motors.<id>.<key>.measured), or None."""
    return calibration().get("motors", {}).get(model_id, {}).get(key, {}).get("measured")


# --------------------------------------------------------------------------------------------------------------------------
# Motors. MyActuator RMD-X V4.1 parameter sheets (vendor/myactuator/<model>/param.pdf, p.1) and the RH-25 drawing
# (vendor/myactuator/myactuator-rh-25/drawing.pdf, p.1). "Line resistance" is line to line, star wound (sheet: wiring mode Y),
# so copper loss = 3 x I_phase^2 x R_line/2 = 1.5 x I^2 x R_line. Torque constants are at the output shaft, per A rms phase.
# current_points: (output torque N m, phase current A rms) pairs printed on the sheet (rated, peak, stall and the "Stall Torque
# Data" table); between them the model interpolates, beyond the last it extends at the sheet's Kt.
# --------------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Motor:
    id: str
    model: str
    sheet: str
    ratio: float
    v_rated: float
    v_max: float
    no_load_rpm: float
    no_load_a: float           # no-load input current at v_rated and no-load speed
    rated_rpm: float
    rated_nm: float
    rated_w: float
    rated_a: float             # rated phase current, A rms
    peak_nm: float
    peak_a: float | None       # phase current at peak torque, A rms (None: not printed)
    efficiency: float | None   # rated-point efficiency, fraction (None: not printed)
    kt: float                  # N m / A rms, output side
    r_line: float              # ohm, line to line, at the sheet's temperature (not stated: taken as 25 C)
    l_line_mh: float
    current_points: tuple = ()
    stall_table: tuple = ()    # (torque N m, temperature rise C, seconds, A rms): the sheet's "Stall Torque Data"
    notes: str = ""


MOTORS = {
    "myactuator-x10-200": Motor(
        "myactuator-x10-200", "X10-200 (RMD-X10-P20-200-E)", "vendor/myactuator/myactuator-x10-200/param.pdf p.1 (RMD-X V4.1)",
        ratio=20, v_rated=48, v_max=55, no_load_rpm=80, no_load_a=1.0, rated_rpm=74, rated_nm=60, rated_w=465,
        rated_a=12.7, peak_nm=170, peak_a=None, efficiency=0.80, kt=5.1, r_line=0.217, l_line_mh=0.304,
        current_points=((60, 12.7), (200, 56.6)),
        notes="Stall 200 N m at 56.6 A rms. Peak 170 N m has no printed current: interpolated (47.1 A)."),
    "myactuator-x8-120": Motor(
        "myactuator-x8-120", "X8-120 (RMD-X8-P20-120-E)", "vendor/myactuator/myactuator-x8-120/param.pdf p.1 (RMD-X V4.1)",
        ratio=19.612, v_rated=48, v_max=55, no_load_rpm=158, no_load_a=1.6, rated_rpm=127, rated_nm=43, rated_w=574,
        rated_a=17.6, peak_nm=120, peak_a=43.8, efficiency=0.79, kt=2.4, r_line=0.18, l_line_mh=0.31,
        current_points=((43, 17.6), (64.5, 23.3), (86, 31.1), (107.5, 38.9), (120, 43.8)),
        stall_table=((64.5, 7, 15, 23.3), (86, 10, 10, 31.1), (107.5, 26, 8, 38.9), (129, 30, 5, 43.8)),
        notes="The stall table prints 129 N m at 43.8 A, the same current as the 120 N m peak; the model uses 120 N m at 43.8 A."),
    "myactuator-x6-60": Motor(
        "myactuator-x6-60", "X6-60 (RMD-X6-P20-60-E)", "vendor/myactuator/myactuator-x6-60/param.pdf p.1 (RMD-X V4.1)",
        ratio=19.612, v_rated=48, v_max=55, no_load_rpm=176, no_load_a=0.9, rated_rpm=153, rated_nm=20, rated_w=320,
        rated_a=9.5, peak_nm=60, peak_a=29.1, efficiency=0.727, kt=2.1, r_line=0.41, l_line_mh=0.51,
        current_points=((20, 9.5), (30, 12.7), (40, 17.7), (50, 22.6), (60, 29.1)),
        stall_table=((30, 17, 15, 12.7), (40, 29, 10, 17.7), (50, 37, 8, 22.6), (60, 24, 5, 28.3))),
    "myactuator-x4-36-l": Motor(
        "myactuator-x4-36-l", "X4-36-L (RMD-X4-P36-36-E-L)", "vendor/myactuator/myactuator-x4-36-l/param.pdf p.1 (RMD-X V4.1)",
        ratio=36, v_rated=24, v_max=55, no_load_rpm=111, no_load_a=0.9, rated_rpm=83, rated_nm=10.5, rated_w=100,
        rated_a=6.1, peak_nm=30, peak_a=None, efficiency=0.647, kt=1.8, r_line=0.4, l_line_mh=0.18,
        current_points=((10.5, 6.1), (36, 21.2)),
        notes="Rated at 24 V. Sheet note 2: above the rated voltage, keep under the rated speed (83 rpm = 8.69 rad/s). "
              "Stall 36 N m at 21.2 A rms. The sheet's 100 W rated power is above 10.5 N m x 83 rpm = 91 W."),
    "myactuator-rh-25": Motor(
        "myactuator-rh-25", "RH-25 (EPS-RH-25-100-E-N-D)", "vendor/myactuator/myactuator-rh-25/drawing.pdf p.1",
        ratio=100, v_rated=48, v_max=55, no_load_rpm=30, no_load_a=2.0, rated_rpm=25, rated_nm=108, rated_w=282,
        rated_a=10.6, peak_nm=157, peak_a=14.1, efficiency=None, kt=10.1, r_line=0.16, l_line_mh=0.33,
        current_points=((108, 10.6), (157, 14.1)),
        notes="The drawing prints 'Peak speed 30 RPM' (taken as no-load) and no efficiency ('-'). 55 V maximum is not printed on "
              "the drawing; the wiring plan applies the X-series 55 V rule to it."),
}

# Gear and drive loss not covered by copper and no-load losses: fitted per motor so the model gives the sheet's efficiency
# at the sheet's rated point (validate.py shows the fit and the unfitted error). RH-25 prints no efficiency:
RH25_GEAR_EFF = P(0.70, "-", "assumption", "RH-25 prints no efficiency. 0.70 is ours (harmonic drives run about 0.6-0.8); "
                  "used only for motoring draw; the hip roll turns slowly, so its share of pack current is small")
# No-load loss: the sheet gives input current at no-load speed only. Model: loss = v_rated x no_load_a x |w| / w_no_load
# (friction power rising with speed), plus a standstill draw per driver that no sheet gives:
DRIVER_STANDBY_W = P(3.0, "W", "assumption", "MyActuator gives no standstill (logic) draw. 3 W per driver is ours; "
                     "bench item B1 measures it", calibrate="driver_standby_w")

# Copper resistance rise. alpha of annealed copper, IEC 60028: 0.00393 /K at 20 C.
CU_ALPHA = P(0.00393, "1/K", "physics", "IEC 60028 annealed copper")
WINDING_HOT_C = P(100.0, "C", "assumption", "hot winding for the hot case; MyActuator's insulation class F allows 155 C. "
                  "The sheet's stall table gives rises of 7-37 C in 5-15 s from an unstated start")

# --------------------------------------------------------------------------------------------------------------------------
# Servos (12 V line). Feetech STS3250 specification A/0 (vendor/feetech/sts3250/STS3250-C001Specification.pdf), section 5.
# --------------------------------------------------------------------------------------------------------------------------
STS3250 = dict(
    stall_a=P(4.2, "A", "sheet", "STS3250 spec 5-4: stall current 4.2 A at 12 V"),
    stall_nm=P(4.9, "N m", "sheet", "STS3250 spec: stall torque 50 kg cm at 12 V"),
    rated_a=P(1.4, "A", "sheet", "STS3250 spec 5-4: rated current 1400 mA"),
    running_a=P(0.28, "A", "sheet", "STS3250 spec 5-4: running current (no load) 280 mA"),
    idle_a=P(0.024, "A", "sheet", "STS3250 spec 5-4: idle current (stopped) 24 mA"),
    kt=P(11 * 0.0980665, "N m/A", "sheet", "STS3250 spec 5-4: Kt 11 kg cm/A"),
    overcurrent=P((3.8, 2.0), "A, s", "sheet", "STS3250 spec, protection: above 3.8 A for 2 s it cuts its output"),
    v_window=P((4.0, 14.0), "V", "sheet", "STS3250 spec, protection: below 4 V or above 14 V it protects itself"),
    plug=P("5264-3P, 15 cm", "-", "sheet", "STS3250 spec 7-1: connector 5264-3P, 15 cm lead; no wire size or contact rating printed"),
)
STS3032_STALL_A = P(1.2, "A", "repo", "humanoidWiring.ts CONNECTIONS (STS3032 page, read 19 Dec): up to 1.2 A each blocked")
FINGER_SERVOS = P(12, "-", "repo", "humanoidWiring.ts CONNECTIONS: 12 STS3032 on the 6 V line")

# --------------------------------------------------------------------------------------------------------------------------
# Battery: 12S1P Molicel INR-21700-P50B (humanoidParts.ts NOT_CHOSEN, Battery: "5 Ah, 60 A each: 43.2 V, 50.4 V full").
# Molicel product data sheet INR-21700-P50B, Version 1.1 (vendor/datasheets/molicel-p50b.pdf, p.1).
# --------------------------------------------------------------------------------------------------------------------------
CELLS_S = P(12, "-", "repo", "humanoidParts.ts, Battery: 12S1P")
CELL_AH = P(5.0, "Ah", "repo", "humanoidParts.ts, Battery: P50B 5 Ah")
CELL_MAX_A = P(60.0, "A", "sheet", "P50B sheet p.1: discharge current (80 C cut-off), continuous 60 A")
V_FULL = P(50.4, "V", "repo", "humanoidWiring.ts: 50.4 V full (4.2 V a cell)")
V_EVERYDAY_FULL = P(49.2, "V", "repo", "humanoidWiring.ts PROPOSALS: charge to 4.1 V a cell for everyday use")
V_NOMINAL = P(43.2, "V", "repo", "humanoidWiring.ts: 43.2 V (3.6 V a cell)")
V_CHARGE_LIMIT = P(48.0, "V", "repo", "R2 HANDOFF.md, Battery and power rules: charge to 48.0 V at most (4.0 V a cell); the charger is set to this")
V_WALK_FLOOR = P(42.0, "V", "repo", "R2 HANDOFF.md: until the cells' resistance is measured, don't walk below about 42 V when the battery is cold or aged")
V_LOW = P(40.0, "V", "repo", "task brief and knossos S3a deploy/demand_40v.json: about 40 V at low charge (3.33 V a cell)")
CELL_R_MOHM = {   # DC resistance per cell
    "fresh": P(12.8, "mOhm", "sheet", "P50B sheet p.1: typical impedance, DC (50 % SOC) 12.8 mOhm (AC 6.5). Typical, not maximum; "
               "pulse length and temperature not printed. Bench item B3 measures ours", calibrate="cell_r_mohm_fresh"),
    "aged": P(19.2, "mOhm", "assumption", "ours: 1.5 x the sheet's 12.8, a cell near 80 % capacity (the sheet gives no aged figure)", calibrate="cell_r_mohm_aged"),
    "cold": P(32.0, "mOhm", "assumption", "ours: 2.5 x the sheet's 12.8 at about 0 C (the sheet's temperature curve is a graph with no resistance)", calibrate="cell_r_mohm_cold"),
}
CELL_MAX_CHARGE_A = P(25.0, "A", "sheet", "P50B sheet p.1: charge current (70 C cut-off), maximum 25 A (standard 5.0 A). Limit for regen into a full pack")
CELL_STD_CHARGE_A = P(5.0, "A", "sheet", "P50B sheet p.1: charge current, standard 5.0 A")
# Path from cells to the power board, other than the cells: interconnects, battery board (BMS) switches, XT90-S, main fuse,
# contactor contacts, board copper. None of these sheets is in the repo:
PATH_R_MOHM = P(12.0, "mOhm", "assumption", "ours: BMS switches 4, main fuse 2, contactor 1, XT90 pair 1, 1 m of 10 AWG lead 3.3, "
                "nickel strips 1. Bench item B3 measures the whole path", calibrate="path_r_mohm")

# --------------------------------------------------------------------------------------------------------------------------
# Wires. Feeds from portal/src/data/humanoidCables.json (cad/templates/streamlined_cables.py): wire size, fuse, route, slack,
# branch. Resistance per metre at 20 C from the AWG diameters (ASTM B258) and annealed copper's resistivity (IEC 60028).
# --------------------------------------------------------------------------------------------------------------------------
AWG_MOHM_PER_M_20C = P({10: 3.277, 12: 5.211, 14: 8.286, 16: 13.17, 18: 20.95, 26: 133.9}, "mOhm/m", "physics",
                       "ASTM B258 diameters, annealed copper 1.7241 uOhm cm at 20 C (solid; fine strand is within 2-3 %)")
AWG_AREA_MM2 = P({10: 5.261, 12: 3.309, 14: 2.081, 16: 1.309, 18: 0.823, 26: 0.129}, "mm2", "physics", "ASTM B258")
MOTOR_LEADS = P({"myactuator-x10-200": (0.20, 12), "myactuator-x4-36-l": (0.20, 18)}, "m, AWG", "repo",
                "humanoidWiring.ts: X10-200 XT60H-F on a 20 cm 12 AWG lead; X4-36-L 20 cm 18 AWG lead. The X8, X6 and RH-25 "
                "cable sheets' lead lengths are not quoted in the repo: taken as part of the route")
WIRE_OD_MM = P({10: 4.6, 12: 3.8, 14: 3.2, 16: 2.8, 18: 2.4}, "mm", "assumption",
               "ours: typical fine-strand silicone wire outside diameters; the cable is not chosen (humanoidParts.ts)")
CONVECTION_H = P(8.0, "W/m2K", "assumption", "ours: still air inside a closed torso, wire in a loose bundle. Free air is 10-15")
AMBIENT_C = P(40.0, "C", "assumption", "ours: air inside the closed torso near the motors while walking")
WIRE_MAX_C = P(105.0, "C", "assumption", "ours: the lowest common rating of robot/drag-chain cable insulation (80-105 C); silicone "
               "is 150-200 C. The cable is not chosen")
CU_VOL_HEAT = P(3.45e6, "J/m3K", "physics", "copper: 8960 kg/m3 x 385 J/kg K")

# --------------------------------------------------------------------------------------------------------------------------
# Fuses. Sizes from humanoidCables.json FEEDS; types from humanoidParts.ts.
# --------------------------------------------------------------------------------------------------------------------------
MAIN_FUSE_A = P(50.0, "A", "repo", "humanoidParts.ts: OptiFuse MIDA-50A, MIDI, 58 V DC")
MAIN_FUSE_BREAK_A = P(1000.0, "A", "sheet", "OptiFuse MIDA Rev N p.1: interrupting rating 2000 A at 32 V DC, 1000 A at 58 V DC. "
                      "(humanoidParts.ts says 2 kA at 58 V DC: that is the 32 V figure)")
MAIN_FUSE_OPEN_S = P({1.1: (14400.0, None), 1.5: (90.0, 3600.0), 2.0: (1.0, 100.0), 3.0: (0.3, 3.0), 5.0: (0.1, 1.0)},
                     "multiple of rating: (min s, max s)", "sheet",
                     "OptiFuse MIDA Rev N p.2: opening time vs % of rated current, 110 % 4 hr min; 150 % 90-3600 s; 200 % 1-100 s; "
                     "300 % 300 ms-3 s; 500 % 100 ms-1 s. 'Graphical data is for reference only'; derating curve applies above 25 C")
BRANCH_FUSE = P("Littelfuse 997 MINI 58V", "-", "sheet", "Littelfuse 997 MINI 58V sheet (11/18/2025) p.1: 0997xxx.WXN, 2-30 A, 58 V DC, 1000 A at 58 V DC")
FUSE_997 = dict(   # Littelfuse MINI Series Blade Fuses - Rated 58V, revised 11/18/2025 (vendor/datasheets/littelfuse-997.pdf)
    v_rating=P(58.0, "V DC", "sheet", "997 sheet p.1: voltage rating 58 V DC (no MINI fuse is rated higher)"),
    interrupt_a=P(1000.0, "A", "sheet", "997 sheet p.1: interrupting rating 1000 A at 58 V DC"),
    open_s=P({1.1: (360000.0, None), 1.35: (0.75, 600.0), 2.0: (0.15, 5.0), 3.5: (0.08, 0.5), 6.0: (0.03, 0.1)},
             "multiple of rating: (min s, max s)", "sheet", "997 sheet p.3: opening time vs % of rating, 110 % 360,000 s min; 135 % 0.75-600 s; "
             "200 % 0.15-5 s; 350 % 0.08-0.5 s; 600 % 0.03-0.1 s"),
    derate=P(((-40, -20, 0, 20, 40, 60, 80, 100),
              {2: (2.0, 2.0, 2.0, 1.9, 1.7, 1.6, 1.4, 1.3), 3: (3.0, 2.8, 2.7, 2.5, 2.4, 2.2, 2.0, 1.8), 4: (4.0, 3.8, 3.6, 3.4, 3.2, 2.9, 2.7, 2.4),
               5: (5.0, 4.8, 4.5, 4.3, 4.0, 3.7, 3.4, 3.0), 7.5: (7.5, 7.1, 6.8, 6.4, 6.0, 5.5, 5.1, 4.5), 10: (10, 10, 9.8, 9.2, 8.6, 8.0, 7.3, 6.5),
               15: (15, 15, 14, 13, 12, 12, 11, 9.0), 20: (20, 19, 18, 17, 16, 15, 14, 12), 25: (25, 24, 22, 21, 20, 18, 17, 15),
               30: (30, 29, 27, 26, 24, 22, 20, 18)}),
             "C; A max allowed load", "sheet", "997 sheet p.3: max allowed current load at ambient, typical derating, with a 20 % temperature security margin"),
    i2t=P({2: 2.8, 3: 9.4, 4: 17, 5: 25, 7.5: 68, 10: 93, 15: 270, 20: 380, 25: 625, 30: 1100}, "A2s", "sheet",
          "997 sheet p.2: typical I2t, from the breaking-capacity tests' melting time before arcing (a melting figure; clearing I2t not given)"),
    r_cold_mohm=P({15: 4.58, 20: 3.21, 25: 2.36, 30: 1.85}, "mOhm", "sheet", "997 sheet p.2: typical cold resistance"),
)
SCR_CROWBAR = dict(   # Littelfuse Sxx20x/Sxx25x sheet, revised BO.12/10/20 (vendor/datasheets/littelfuse-s6025ltp.pdf): S6025LTP = 25 A device
    itsm_a=P((300.0, 350.0), "A (50 Hz, 60 Hz)", "sheet", "Sxx25x sheet p.2: peak non-repetitive surge, single half cycle, TJ 25 C initial"),
    i2t=P(510.0, "A2s", "sheet", "Sxx25x sheet p.2: I2t for fusing at tp 8.3 ms"),
    igt_ma=P(35.0, "mA", "sheet", "Sxx25x sheet p.2: IGT max 35 mA at 25 C (VD 12 V, RL 30 Ohm)"),
    vgt_v=P(1.5, "V", "sheet", "Sxx25x sheet p.2: VGT max 1.5 V at 25 C"),
    cold_x=P((2.0, 1.4), "IGT ratio, VGT ratio at -40 C", "approximate", "Sxx25x sheet p.3 Fig. 1 and 2, read by eye at -40 C"),
    ih_ma=P(50.0, "mA", "sheet", "Sxx25x sheet p.2: holding current max 50 mA"),
)
CROWBAR_TRIP_V = P((13.34, 13.67), "V", "repo", "Daedalus #68 POWER_BOARD.md: TL431B (0.5 %, 14 mV drift) with 0.1 % divider resistors, worst case 13.34-13.67 V")
CROWBAR_DRIVE = P((110.0, 0.01, 1000.0, 2.495, 100.0), "Ohm, tolerance, Ohm gate-cathode, V ref, mA TL431 max", "repo",
                  "Daedalus #68 POWER_BOARD.md: 110 Ohm 1 % from the 12 V line to the TL431B's cathode, 1 kOhm gate to cathode; "
                  "TI TL431: Vref 2.495 V, 100 mA continuous cathode current max")

# --------------------------------------------------------------------------------------------------------------------------
# Relay, pre-charge, capacitor, stop path.
# --------------------------------------------------------------------------------------------------------------------------
RELAY = dict(
    model=P("TE Kilovac LEV100A4ANG", "-", "repo", "humanoidParts.ts, Motor relay"),
    rated_a=P(100.0, "A", "sheet", "TE LEV100 sheet p.5: continuous 100 A with an 8.4 mm2 (8 AWG) conductor (note 1); 200 A for 3 minutes at 40 C (note 2)"),
    short_term=P((200.0, 180.0), "A, s", "sheet", "TE LEV100 sheet p.5: short term 200 A for 3 minutes"),
    coil=P((12.0, 8.0, 0.461, 5.5), "V nominal, V pick-up, A, W", "sheet", "TE LEV100 sheet p.5, 12 V coil: pick-up 8 V (20 C), 461 mA, 5.5 W, 26 Ohm"),
    coil_max_v=P(16.0, "V", "sheet", "TE LEV100 sheet p.5: maximum coil voltage 16 V (12 V coil)"),
    pickup_hot_v=P(9.6, "V", "sheet", "TE LEV100 sheet p.5: pick-up (close) voltage max 9.6 V at 85 C"),
    dropout_v=P(1.2, "V", "sheet", "TE LEV100 sheet p.5: drop-out voltage 1.2 V (20 C), 12 V coil"),
    operate_ms=P((25.0, 5.0), "ms operate max, ms bounce max", "sheet", "TE LEV100 sheet p.5: operate time max 25 ms, operate bounce max 5 ms"),
    dropout_ms=P(10.0, "ms", "sheet", "TE LEV100 sheet p.5: release time 10 ms (coil suppression not stated: a plain diode across the coil lengthens it)",
                 calibrate="relay_dropout_ms"),
    make_break=P({"make_break_50a_400v_cycles": 50000, "make_break_100a_400v_cycles": 6000, "make_break_200a_400v_cycles": 500,
                  "break_only_1000a_400v_cycles": 25, "make_only_600a_cycles": 25, "short_circuit_half_cycle_a": 1250.0}, "-", "sheet",
                 "TE LEV100 sheet p.5, hot switching (polarity sensitive): 50 A make/break at +400 V 50,000 cycles; 100 A 6,000; 200 A 500; "
                 "1,000 A break only 25 cycles; 600 A make only 25 cycles; 1,250 A short-circuit current through closed contacts for 1/2 cycle at 60 Hz. "
                 "No 48 V figures: the 400 V ratings are the harder case. Contact resistance is not printed"),
)
BUS_CAP_UF = P(1000.0, "uF", "repo", "humanoidWiring.ts RULES/POWER: 1000 uF, 100 V after the relay (maker's manual 5.1 example)")
MOTOR_INPUT_CAP_UF = P(None, "uF", "unknown", "MyActuator gives no input capacitance per motor; 20 motors may add far more than "
                       "the 1000 uF. Bench item B5 measures the total", calibrate="motor_input_cap_uf_total")
PRECHARGE = dict(   # R2 POWER_BOARD.md, Pre-charge sequencing
    r_ohm=P(47.0, "Ohm", "repo", "R2 POWER_BOARD.md: 47 Ohm, TO-220 thick-film (20 W class) on a copper pad"),
    relay_a=P(5.0, "A", "repo", "R2 POWER_BOARD.md: pre-charge relay, PCB, 12 V coil, 5 A, 60 V DC or more"),
    close_frac=P(0.95, "-", "repo", "R2 POWER_BOARD.md: main coil on when the motor side reaches 95 % of the battery side"),
    min_ms=P(150.0, "ms", "repo", "R2 POWER_BOARD.md: and no sooner than 150 ms"),
    overlap_ms=P(50.0, "ms", "repo", "R2 POWER_BOARD.md: pre-charge relay opens 50 ms after the main relay closes"),
    timeout_s=P(2.0, "s", "repo", "R2 POWER_BOARD.md: if the motor side has not reached 95 % after 2 s, everything opens"),
    pulse_j=P(None, "J", "unknown", "pulse energy rating of the 47 Ohm TO-220 resistor: part not named, sheet not read"),
    bleed_ohm=P(10_000.0, "Ohm", "repo", "R2 POWER_BOARD.md: 10 kOhm 1 W bleed on the motor bus"),
)
# Brake resistor and its switch on the motor side of the relay (R2 POWER_BOARD.md, Brake resistor and switch). Owner's decision.
BRAKE = dict(
    model=P("Arcol HS100 1R J", "-", "repo", "R2 final POWER_BOARD.md: 1.0 Ohm, 100 W on Arcol's heatsink, aluminium-housed wirewound, on a 170 x 120 x 3 mm plate "
            "(owner, 23 Dec, option A). Ohmite/Arcol HS(M) sheet rev 4/24-1: HS100 100 W on its standard heatsink (995 cm2, 3 mm aluminium) at 25 C, "
            "30 W with no heatsink, about 115 g, typical surface rise 1.0 C/W on the standard heatsink, derating to zero at 200 C (hot spot max 200 C), "
            "body 65.2 mm, overall 93.2 x 47.5 x 24.1 mm max, holes 35.0 x 37.0 mm (+-0.3), limiting element voltage 1900 V. Our plate is about 204 cm2, "
            "about a fifth of the standard heatsink, so the 100 W is not used: the continuous rating comes from the plate (rth_k_w)"),
    r_ohm=P(1.0, "Ohm", "repo", "R2 final POWER_BOARD.md: 1.0 Ohm, Arcol HS100 1R J"),
    wire=P((14, 0.058), "AWG, m each way", "repo", "humanoidCables.json kind 'brake': 2 x 14 AWG silicone, route 58 mm (pads to terminals through the panel hole)"),
    fet_mohm=P(3.0, "mOhm", "repo", "R2 POWER_BOARD.md: 100 V N-MOSFET, 3 mOhm or less, 100 A or more"),
    on_v=P(52.0, "V", "repo", "R2 POWER_BOARD.md: comparator on at 52.0 V"),
    off_v=P(51.0, "V", "repo", "R2 POWER_BOARD.md: off at 51.0 V; powered from the motor bus, so it works with the relay open"),
    event_j=P(None, "J", "unknown", "HS100 1 s pulse or overload rating: the Ohmite/Arcol HS(M) sheet (rev 4/24-1) gives none, only that the parts are "
              "'wound to maximise high pulse capability'. A question for Ohmite/Arcol, or a bench pulse test. "
              "The owner's requirement is at least 1,170 J in a 1 s pulse (2x the 585 J stop bound)"),
    event_j_required=P(1170.0, "J", "repo", "R2 final POWER_BOARD.md: owner's requirement, at least 1,170 J in a 1 s pulse"),
    event_gap_s=P(30.0, "s", "repo", "R2 POWER_BOARD.md: at most one event every 30 s"),
    rth_k_w=P(34.0 / 15.0, "K/W", "assumption", "R2 final POWER_BOARD.md heat estimate (build's two-node model, to measure on the bench): on the 170 x 120 mm "
              "plate 15 W holds the housing 34 K over the air (40 W: 90 K), so 2.27 K/W housing to air. (The table's 'housing to air' column says 2.8 K/W; "
              "the 15 W and 40 W columns are used here)"),
    cont_w_required=P(40.0, "W", "repo", "R2 final POWER_BOARD.md: owner's requirement, at least 40 W continuous with the housing at 100 C. "
                      "Build's estimate on the drawn plate: about 26 W (40 W would take the housing to about 130 C); which rule governs is for the owner"),
    housing_max_c=P(100.0, "C", "repo", "R2 POWER_BOARD.md: housing 100 C at most (finger guard)"),
    heat_cap_j_k=P(264.0, "J/K", "assumption", "R2 final POWER_BOARD.md heat estimate, 250 J/K (plate 0.17 kg, 160 J/K; housing 0.10 kg, 90 J/K), with the "
                   "housing at the sheet's 115 g instead of 100 g (104 J/K at 900 J/kg K): 264 J/K. Housing and plate taken as one node: the winding "
                   "runs hotter during a pulse, which is what the missing pulse rating would cover"),
)
COIL_SUPPLY = P(("Mean Well DDR-15L-12", 18.0, 75.0, 1.25), "model, V in min, V in max, A out", "sheet",
                "Mean Well DDR-15 spec 2026-03-31 p.3, DDR-15L-12: input 18-75 V DC, 12 V 1.25 A")
COIL_SUPPLY_UVLO = P((18.0, 17.0), "V on, V off", "sheet", "DDR-15 spec p.3, L-type: under-voltage lockout, power ON >= 18 V, OFF <= 17 V")
COIL_SUPPLY_HOLDUP_MS = P(16.0, "ms", "sheet", "DDR-15 spec p.3: hold-up time (typ.), L-type 16 ms at 48 V DC input, rated load. "
                          "The relay coil is 5.5 W of the 15 W, so the real hold-up is longer: 16 ms is the conservative figure")
COIL_SUPPLY_START_MS = P((120.0, 85.0), "ms setup, ms rise", "sheet", "DDR-15 spec p.3: setup, rise time 120 ms, 85 ms at full load")
MOTOR_V_MAX = P(55.0, "V", "sheet", "every MyActuator parameter sheet, note 1: maximum operating voltage 55 V")
# Feeds beyond humanoidCables.json. R2 adds a pelvis leg board later, fed by two 12 AWG pairs over a cable drum: put its rows here
# (same keys as humanoidCables.json FEEDS: feed, to, wire, fuse_a, route_mm, slack_mm, branch_mm) and the leg feeds that move to it.
EXTRA_FEEDS = P([], "-", "repo", "none: R2 final's leg board feeds are in humanoidCables.json (board 'leg'), its supply pairs as kind 'supply'")
# Which leg-board feeds hang behind which supply pair (R2 final POWER_BOARD.md, Leg power board: pair A left leg and the waist turning
# motor, pair B right leg; each 2 x 12 AWG, fused 30 A on the central board, motor side of the relay).
LEG_SUPPLY = P({"leg_board_a": ("_left", "waist_yaw"), "leg_board_b": ("_right",)}, "feed name contains", "repo",
               "R2 final POWER_BOARD.md, Leg power board: Inputs; humanoidCables.json leg_board_a / leg_board_b")
MOTOR_V_MIN = P(20.0, "V", "sheet", "MyActuator parameter sheets: voltage range 20-55 V")

STOP = dict(  # humanoidWiring.ts STOP (theseus a839184, kokalos 24f9b75): measured with simulated motors
    software_damp_ms=P((2.0, 4.0), "ms", "repo", "humanoidWiring.ts STOP: stop button -> every motor damped 2-4 ms later (theseus e2e on CI)"),
    damp_kd=P(3.0, "N m s/rad", "repo", "humanoidWiring.ts STOP: damps every motor kp 0, kd 3"),
    theseus_stale_ms=P(15.0, "ms", "repo", "humanoidWiring.ts STOP: theseus damps a silent motor at 15 ms"),
    kokalos_cut_ms=P(20.0, "ms", "repo", "humanoidWiring.ts STOP: kokalos cuts torque at 20 ms"),
    motor_timeout_ms=P(100.0, "ms", "repo", "humanoidWiring.ts RULES: motors cut themselves after 100 ms (0xB3)"),
)

# --------------------------------------------------------------------------------------------------------------------------
# Converters and other loads.
# --------------------------------------------------------------------------------------------------------------------------
COMPUTER_W = P((7.0, 25.0), "W", "repo", "humanoidParts.ts, Computer: Jetson Orin Nano Super 7 to 25 W, 19 V, 45 W supply with the kit")
COMPUTER_CONVERTER = dict(   # R2 final POWER_BOARD.md, Computer: always on, battery side
    model=P("Mean Well RSDW40G-12", "-", "repo", "R2 final POWER_BOARD.md: 18-75 V in, 12 V 3.33 A (40 W), 2 x 1 inch board mount. Its sheet is not read "
            "(figures from distributor pages)"),
    v_in=P((18.0, 75.0), "V", "repo", "R2 final POWER_BOARD.md: 18-75 V in"),
    p_out=P(40.0, "W", "repo", "R2 final POWER_BOARD.md: 12 V 3.33 A (40 W)"),
    uvlo=P(None, "V", "unknown", "RSDW40G-12 under-voltage lockout: sheet not read. Taken as the 18 V input minimum"),
    holdup_ms=P(None, "ms", "unknown", "RSDW40G-12 hold-up: sheet not read. Taken as 0"),
    kit_v=P((9.0, 20.0), "V", "repo", "R2 final POWER_BOARD.md: the kit's DC jack J16 takes 9-20 V (NVIDIA SP-11324-001 v1.3 p27)"),
)
SERVO_12V = dict(   # owner, 24 Dec: RECOM RPMGQ12-20 replaces the Bel UIQ48T20120 (END OF LIFE). Motor side, after the relay.
    # The board, parts list and CAD still draw the Bel until the RECOM follow-up PR; every 12 V row here assumes the RECOM.
    model=P("RECOM RPMGQ12-20, chosen 24 Dec", "-", "sheet", "RECOM RPMGQ-20 sheet REV 0/2022 p.1: non-isolated open-frame quarter brick, 12 V 20 A"),
    v_in=P((18.0, 75.0), "V", "sheet", "RECOM RPMGQ-20 sheet p.1: input 18-75 V"),
    uvlo=P((16.5, 14.0), "V on, V off", "sheet", "RECOM RPMGQ-20 sheet p.1: UVLO on 16.5 V, off 14.0 V (typical only: no min or max printed)"),
    v_abs=P((80.0, None, None), "V continuous, V transient, s", "sheet", "RECOM RPMGQ-20 sheet p.1: absolute maximum input 80 V (no transient rating printed)"),
    i_out=P(20.0, "A", "sheet", "RECOM RPMGQ-20 sheet p.1: output current max 20 A"),
    i_limit=P((20.6, 20.6, 20.6), "A", "sheet", "RECOM RPMGQ-20 sheet p.4: over-current and short-circuit protection 20.6 A, hiccup, auto recovery "
              "(no hiccup period printed)"),
    eff=P(0.95, "-", "sheet", "RECOM RPMGQ-20 sheet p.1: efficiency 95-97 % typical (the model takes 95 %)"),
    p_diss_max=P(10.0, "W", "sheet", "RECOM RPMGQ-20 sheet p.1: internal power dissipation 10 W max (taken at full load, 20 A)"),
    holdup_ms=P(None, "ms", "unknown", "hold-up after the input falls under the turn-off threshold: not on the sheet. Taken as 0"),
    restart_ms=P((20.0, 36.0), "ms", "sheet", "RECOM RPMGQ-20 sheet p.2: start-up time 20 ms, rise time 16 ms typical (36 ms to full output)"),
    mass_g=P(29.0, "g", "sheet", "RECOM RPMGQ-20 sheet p.6: 29 g typical; 56.4 x 36.83 x 15.0 mm"),
    otp_c=P(160.0, "C", "sheet", "RECOM RPMGQ-20 sheet p.4: over-temperature protection 160 C on the IC, auto restart after cool-down"),
    output_ovp=P(None, "-", "unknown", "RECOM RPMGQ-20 sheet: no output over-voltage protection listed. Non-isolated: a shorted switch puts the bus "
                 "on the 12 V line. Owner, 24 Dec: an output fuse plus a clamp or crowbar is required (not yet drawn)"),
    # Derating, 48 V in (sheet p.5, curves read by eye): natural convection (0.1 m/s) 100 % to 20 C, about 50 % at 85 C, 0 at 120 C;
    # 1 m/s 100 % to about 50 C.
    derate_still=P(((20.0, 1.0), (85.0, 0.5), (120.0, 0.0)), "C, load fraction", "approximate",
                   "RECOM RPMGQ-20 sheet p.5, RPMGQ12-20 at 48 V in, natural convection (0.1 m/s): read by eye"),
    derate_1ms=P(((50.0, 1.0), (120.0, 0.0)), "C, load fraction", "approximate",
                 "RECOM RPMGQ-20 sheet p.5, RPMGQ12-20 at 48 V in, 1 m/s: full load to about 50 C (read by eye). Reserve only: no fan is fitted "
                 "(owner, 24 Dec: fan mounting holes only)"),
    heat_cap_j_k=P(26.0, "J/K", "assumption", "ours: 29 g (sheet) x about 0.9 J/(g K) for FR4, copper and ferrite together"),
)
SERVO_12V_OUT = dict(   # output protection drawn in Daedalus #68 (merged, 9314438)
    fuse_a=P(20.0, "A", "repo", "Daedalus #68 POWER_BOARD.md: Littelfuse 0997020.WXN, MINI 58 V, 20 A (owner, 24 Dec: 'Yes, 58 V and 997')"),
    crowbar_v=P(13.5, "V", "repo", "Daedalus #68 POWER_BOARD.md: crowbar on the 12 V line at 13.5 V, Littelfuse S6025LTP SCR fired by a TL431B"),
    scr=P("Littelfuse S6025LTP", "-", "repo", "Daedalus #68 POWER_BOARD.md (a larger TO-220 SCR is to be proposed in a follow-up PR)"),
    v_out_tol=P((0.01, 0.095), "fraction, V", "sheet", "RECOM RPMGQ-20 sheet p.4: output accuracy +/-1.0 % max; 5-100 % load step 95 mV typical at 48 V in"),
)
SERVO_CAP_12V = P((16.0, 2.0, 12.0), "A burst, s, A continuous", "repo",
                  "theseus ac7ec25 servo_power (owner's plan, 24 Dec): total 12 V servo current up to 16 A for at most 2 s, then 12 A or less")
FINGER_6V = dict(   # R2 final POWER_BOARD.md, 6 V
    model=P("Pololu D24V150F6", "-", "repo", "R2 final POWER_BOARD.md: Pololu D24V150F6, fed from the 12 V line, 4.5-40 V in (Pololu product page)"),
    i_out=P(15.0, "A", "repo", "R2 final POWER_BOARD.md: 15 A typical (falling with input voltage and heat: Pololu's graph)"),
    stall_rule=P((0.8, 0.3, 0.30), "A, s, torque fraction", "repo", "R2 final POWER_BOARD.md, Servo stall rule (owner, 23 Dec): a finger over 0.8 A for "
                 "0.3 s is set to 30 % torque (then about 0.36 A); all 12 eased about 4.3 A"),
    eased_a=P(0.36, "A", "repo", "R2 final POWER_BOARD.md: an eased finger holds at about 0.36 A"),
)
SERVO_STALL_12V = P((3.0, 0.3, 0.40, 1.7), "A, s, torque fraction, A eased", "repo",
                    "R2 final POWER_BOARD.md, Servo stall rule: wrist and neck over 3.0 A for 0.3 s set to 40 % torque (about 1.7 A blocked)")
CONVERTER_EFF = P(0.90, "-", "assumption", "ours: efficiency of the computer converter (RSDW40G-12, sheet not read) and the relay coil supply")
USB_W = P(10.0, "W", "assumption", "ours: six USB-CAN adapters and two hubs, from the computer's USB (inside its 25 W? not known): "
          "counted separately to be safe")

# --------------------------------------------------------------------------------------------------------------------------
# CAN. humanoidWiring.ts BUS (kokalos README): 1 Mbit/s, 500 Hz, 222-270 us per command and reply.
# --------------------------------------------------------------------------------------------------------------------------
CAN = dict(
    bitrate=P(1_000_000, "bit/s", "repo", "humanoidWiring.ts BUS; MyActuator protocol V4.3 1.1"),
    cycle_hz=P(500.0, "Hz", "repo", "humanoidWiring.ts BUS: every motor 500 times a second"),
    pair_us=P((222.0, 270.0), "us", "repo", "humanoidWiring.ts BUS (kokalos README): one command and its reply"),
    load_aim=P(0.75, "-", "repo", "humanoidWiring.ts BUS: kokalos warns above 75 %"),
    prop_ns_per_m=P(5.0, "ns/m", "physics", "twisted pair, velocity factor about 0.66"),
    transceiver_loop_ns=P(255.0, "ns", "assumption", "ours: a typical 1 Mbit/s transceiver loop delay (TX to RX); the motors' and "
                          "the ODrive adapter's transceivers are not named"),
    sample_point=P(0.75, "-", "assumption", "ours: a common 1 Mbit/s sample point; kokalos/gs_usb setting not read"),
    termination_ohm=P(120.0, "Ohm", "repo", "humanoidWiring.ts RULES: 120 Ohm at the adapter and at the last motor"),
    max_stub_m=P(0.3, "m", "physics", "ISO 11898-2 guidance for 1 Mbit/s: unterminated stubs under 0.3 m"),
)
