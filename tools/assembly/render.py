"""Pictures and video of the assembly guide, drawn from the CAD (dump.py's file).
    uv run --no-project --python 3.12 --with 'pyvista>=0.44' --with pillow python tools/assembly/render.py robot.pkl OUTDIR [--steps 1,5] [--pictures] [--jobs 4]
Per step: NN.jpg (parts pulled apart, moving along the same paths check.py tests) and NN.mp4; with all steps: assembly.mp4, poster and guide.json."""
import argparse, json, math, pickle, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np

W, H, FPS, BAR = 1280, 720, 30, 136
NEW, SCREW = (0.04, 0.60, 0.62), (0.93, 0.50, 0.10)
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"


def look(name):
    """(colour, metallic, roughness) by what the part is made of."""
    if name.startswith("actuator_"): return (0.16, 0.17, 0.19), 0.3, 0.5
    if name.startswith(("thigh_tube", "shank_plate", "forearm_tube", "electronics_tray", "wrist_belt")): return (0.10, 0.11, 0.12), 0.1, 0.55
    if name.startswith(("torso", "palm", "finger", "head", "converter_bracket", "relay_mount")): return (0.62, 0.68, 0.76), 0.0, 0.8
    if name in ("converter_12v", "contactor"): return (0.20, 0.26, 0.31), 0.1, 0.6
    if name.startswith("bushing"): return (0.72, 0.62, 0.30), 0.0, 0.7
    if name.startswith(("pin_", "clip_", "bearing_")): return (0.52, 0.55, 0.60), 0.7, 0.35
    if name == "battery": return (0.20, 0.36, 0.62), 0.0, 0.7
    if name.startswith("cover_"): return (0.85, 0.87, 0.89), 0.0, 0.85
    if name.startswith("battery_strap"): return (0.23, 0.25, 0.27), 0.0, 0.9
    if name == "board_spacers": return (0.91, 0.89, 0.85), 0.0, 0.8
    if name in ("compute", "imu") or name.startswith(("bus_adapter_", "usb_hub_", "pclip_")): return (0.13, 0.42, 0.30), 0.0, 0.7
    return (0.80, 0.82, 0.85), 0.45, 0.42


def screw_mesh(s):
    import pyvista as pv
    z, n = s["size"], s["length"]; d = np.array(s["dir"], float); p = np.array(s["at"], float)
    if s["csk"]: head = pv.Cone(center=p - d * 0.9 + d * 0.9, direction=tuple(d), height=1.8, radius=z, resolution=20)
    else: head = pv.Cylinder(center=p - d * z / 2, direction=tuple(d), radius=z * 0.875, height=z, resolution=20)
    return head + pv.Cylinder(center=p + d * (n / 2), direction=tuple(d), radius=z / 2, height=n, resolution=14)


class Stage:
    def __init__(self, dump):
        import pyvista as pv
        self.pv, self.info, self.cache = pv, pickle.load(open(dump, "rb")), {}
        self.p = pv.Plotter(off_screen=True, window_size=(W, H - BAR), lighting="none"); self.p.set_background("#e4e9ee", top="#fbfcfd")
        for at, k in (((1.0, 0.8, 1.6), 0.85), ((1.2, -1.2, 0.5), 0.42), ((-1.2, 0.3, 0.8), 0.45)):
            self.p.add_light(pv.Light(position=at, light_type="camera light" if False else "scene light", intensity=k, positional=False))
        self.p.add_light(pv.Light(light_type="headlight", intensity=0.38)); self.p.enable_anti_aliasing("ssaa"); self.actors = {}

    def mesh(self, n):
        if n not in self.cache:
            d = self.info[n]; f = np.array(d["f"], np.int64)
            m = self.pv.PolyData(np.array(d["v"], float), np.hstack([np.full((len(f), 1), 3), f]).ravel()).clean(tolerance=1e-3, absolute=True)
            e = m.extract_feature_edges(28, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
            self.cache[n] = (m.compute_normals(split_vertices=True, feature_angle=28, auto_orient_normals=False), e)
        return self.cache[n]

    def show(self, n, new=False):
        m, e = self.mesh(n); c, me, ro = look(n)
        a = self.p.add_mesh(m, color=c, specular=0.25 + 0.3 * me, specular_power=22, ambient=0.16, diffuse=0.85, name="m_" + n, render=False)
        b = self.p.add_mesh(e, color=NEW if new else (0.16, 0.19, 0.22), line_width=2.6 if new else 1.0, name="e_" + n, render=False) if e.n_points else None
        self.actors[n] = (a, b); return self.actors[n]

    def calm(self, n):
        b = self.actors[n][1]
        if b: b.prop.color, b.prop.line_width = (0.16, 0.19, 0.22), 1.0

    def clear(self): self.p.clear_actors(); self.actors = {}

    def shift(self, acts, v):
        M = np.eye(4); M[:3, 3] = v
        for a in acts:
            if a is not None: a.user_matrix = M

    def box(self, names): q = np.vstack([np.array(self.info[n]["v"]) for n in names]); return q.min(0), q.max(0)


def leave(path, s):
    """Offset after s (0..1) of the way out along the path."""
    ln = [np.linalg.norm(v) for v in path]; go, out = s * sum(ln), np.zeros(3)
    for v, l in zip(path, ln): k = min(1.0, go / l) if go > 0 else 0.0; out += np.array(v) * k; go -= l * k
    return out


def mirror(parts_path, side): return [np.array(v) * ((1, -1, 1) if side else (1, 1, 1)) for v in parts_path]


ease = lambda t: t * t * (3 - 2 * t)


def wrap(d, s, font, width):
    out = [""]
    for w in s.split():
        if d.textlength(out[-1] + " " + w, font=font) > width: out.append(w)
        else: out[-1] = (out[-1] + " " + w).strip()
    return out


def caption(im, k, total, step, t_frac, texts):
    """Adds the caption bar: step number, title, what to do, and the screws on a label over the picture."""
    from PIL import Image, ImageDraw, ImageFont
    f = lambda z, i=0: ImageFont.truetype(FONT, z, index=i)
    out = Image.new("RGB", (W, H), (17, 24, 30)); out.paste(Image.fromarray(im), (0, 0)); d = ImageDraw.Draw(out); y = H - BAR
    if k:
        d.rounded_rectangle((28, y + 34, 92, y + 98), 14, fill=(20, 150, 155)); d.text((60, y + 66), str(k), font=f(34, 1), fill="white", anchor="mm")
        d.text((W - 28, y + 16), f"{step['chapter']}   ·   step {k} of {total}", font=f(18, 1), fill=(120, 200, 203), anchor="ra")
        w = d.textlength(texts, font=f(20, 1)); d.rounded_rectangle((24, 20, 24 + w + 32, 60), 12, fill=(255, 255, 255), outline=(205, 214, 220)); d.text((40, 40), texts, font=f(20, 1), fill=(150, 78, 8), anchor="lm")
    d.text((112 if k else 40, y + 12), step["title"], font=f(27, 1), fill="white")
    for i, l in enumerate(wrap(d, step["text"], f(19), W - 112 - 40)): d.text((112 if k else 40, y + 50 + i * 25), l, font=f(19), fill=(200, 214, 220))
    d.rectangle((0, H - 5, int(W * max(0, k - 1 + t_frac) / total) if k else 0, H), fill=(20, 150, 155))
    d.text((W - 18, y - 26), "Computer-drawn from the design", font=f(15), fill=(120, 132, 140), anchor="ra")
    return np.asarray(out)


def line_of(step):
    s = ", ".join(f"{q['count']} x {q['size'].replace(' x ', '×')}" for q in step["screws"])
    return (s if s else step.get("note", "No screws in this step")) + ("   ·   do it twice: left and right" if step["times"] == 2 else "")


def still_step(job):
    """A step that adds no part (a wiring step): the parts it names, at home, held for the time its text takes to read."""
    dump, out, k, total, step, pictures = job; st = Stage(dump); p = st.p; names = step["look"]
    for n in names: st.show(n)
    az, el = step["view"]; a, e = math.radians(az), math.radians(el); d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    right = np.cross((0, 0, 1), d); right /= np.linalg.norm(right); up = np.cross(d, right); fov = 24.0
    q = np.vstack([np.array(st.info[n]["v"])[::7] for n in names]); c = (q.min(0) + q.max(0)) / 2
    half = max(np.abs((q - c) @ up).max(), np.abs((q - c) @ right).max() * (H - BAR) / W) * 1.13; dist = half / math.tan(math.radians(fov / 2)) + np.abs((q - c) @ d).max()
    p.camera.position, p.camera.focal_point, p.camera.up, p.camera.view_angle = c + d * dist, c, (0, 0, 1), fov; p.camera.clipping_range = (dist * 0.05, dist * 4)
    img = (p.render(), p.screenshot(None, return_img=True))[1]
    from PIL import Image
    Image.fromarray(img).save(f"{out}/{k:02}.jpg", quality=88)
    if pictures: return k, 0.0
    T = max(3.0, len(step["text"].split()) / 3.4); N = int(round(T * FPS)); ff = pipe(f"{out}/{k:02}.mp4"); cap = line_of(step)
    for q_ in range(1, N + 1): ff.stdin.write(caption(img, k, total, step, q_ / N, cap).tobytes())
    ff.stdin.close(); ff.wait(); return k, T


def film(job):
    if not job[4]["moves"]: return still_step(job)
    dump, out, k, total, step, pictures = job; st = Stage(dump); p = st.p; moves = step["moves"]; hasnew = [m for m in moves if m["parts"]]
    for s in (s for m in moves for s in m["screws"]):
        s.setdefault("length", 10)
    focus = list(dict.fromkeys(n for m in moves for n in m["parts"])); base = [n for n in dict.fromkeys(n for m in moves for n in m["there"]) if n not in focus]
    tags, shown = {}, []
    for n in base: st.show(n)
    every = list(dict.fromkeys(base + [n for m in moves for n in m["parts"]]))
    # how far apart parts stand in the picture: enough to be seen past each other, less than the full way out
    lo, hi = st.box(focus); size = np.linalg.norm(hi - lo); items = []; stack = {}
    for i, m in enumerate(moves):
        path = m["path"]; grp = []
        for right in (False, True):
            names = [n for n in m["parts"] if ("_right" in n) == right]
            if not names: continue
            pa = mirror(path, right) if path else [np.array((0, 0, 1.0)) * 0.001]
            full = sum(np.linalg.norm(v) for v in pa); key = (m["unit"], tuple(np.round(pa[-1] / np.linalg.norm(pa[-1]), 1)), right)
            a, b = st.box(names); along = abs(np.dot(pa[-1] / np.linalg.norm(pa[-1]), b - a)); far = stack.get(key, 0) + min(max(38, 0.55 * along + 26), 130) if path else 0.0
            if path: stack[key] = far + along * 0.55
            far = min(far, max(full, 60) if len(pa) == 1 else full); grp.append((names, pa, full, far))
        items.append(grp)
    # bench units that stand apart from the main one until they join
    for i, m in enumerate(moves):
        for n in m["parts"]:
            if n not in st.actors: st.show(n, new=len(m["parts"]) <= 6)
    joins = {m["unit"] for m in moves}; main = moves[-1]["unit"]
    side = {}
    for i, m in enumerate(moves):
        if m["unit"] != main:                              # built away from the main unit, then carried in by the move that joins it
            j = next((q for q in range(i + 1, len(moves)) if set(m["parts"]) <= set(moves[q]["parts"])), None)
            if j is not None: side[i] = j
    az, el = step["view"]; a, e = math.radians(az), math.radians(el); d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])

    def offsets(prog):
        """prog[i]: 0 = out, 1 = home, for each move."""
        res = {}
        for i, grp in enumerate(items):
            for names, pa, full, far in grp:
                v = leave(pa, (1 - prog[i]) * far / full) if full > 1 else np.zeros(3)
                if i in side: pass
                for n in names: res[n] = res.get(n, np.zeros(3)) + v
        return res

    def place(prog):
        o = offsets(prog)
        for n, v in o.items(): st.shift(st.actors[n], v)
        return o
    o = place([0.0] * len(moves)); pts = [np.array(st.info[n]["v"])[::7] + o.get(n, 0) for n in focus]
    if base:                                               # enough of the robot to see where this goes
        b0, b1 = np.vstack(pts).min(0) - 70, np.vstack(pts).max(0) + 70
        for n in base: q = np.array(st.info[n]["v"])[::7]; q = q[((q > b0) & (q < b1)).all(1)]; pts.append(q) if len(q) else None
    pts += [np.array(st.info[n]["v"])[::7] for n in focus]
    fixed = [n for m in moves if not m["path"] and len(m["parts"]) == 1 for n in m["parts"]]; moving = [n for n in focus if n not in fixed]
    if fixed and moving:                                   # tiny parts on a big one: come closer
        a = np.vstack([np.array(st.info[n]["v"]) + w for n in moving for w in (0, o.get(n, 0))]); b = np.vstack([np.array(st.info[n]["v"]) for n in fixed])
        if np.linalg.norm(np.ptp(a, 0)) < 0.45 * np.linalg.norm(np.ptp(b, 0)): q = b[((b > a.min(0) - 45) & (b < a.max(0) + 45)).all(1)]; pts = [a] + ([q] if len(q) else [])
    right = np.cross((0, 0, 1), d); right /= np.linalg.norm(right); up = np.cross(d, right); fov = 24.0

    def frame(q):
        c = (q.min(0) + q.max(0)) / 2; r, u = (q - c) @ right, (q - c) @ up; c = c + right * (r.min() + r.max()) / 2 + up * (u.min() + u.max()) / 2
        return c, max(np.abs((q - c) @ up).max(), np.abs((q - c) @ right).max() * (H - BAR) / W) * 1.13, np.abs((q - c) @ d).max()
    Q = np.vstack(pts); A = frame(Q); home = [np.array(st.info[n]["v"])[::7] for n in (moving or focus)]; b0, b1 = np.vstack(home).min(0) - 60, np.vstack(home).max(0) + 60
    for n in base + fixed: q = np.array(st.info[n]["v"])[::7]; q = q[((q > b0) & (q < b1)).all(1)]; home.append(q) if len(q) else None
    Z = frame(np.vstack(home)); Z = (Z[0], max(Z[1], 0.62 * A[1]), Z[2])

    def aim(s):
        """Camera between the pulled-apart view (0) and the closed one (1)."""
        c, half, deep = (A[i] * (1 - s) + Z[i] * s for i in range(3)); dist = half / math.tan(math.radians(fov / 2)) + deep
        p.camera.position, p.camera.focal_point, p.camera.up, p.camera.view_angle = c + d * dist, c, (0, 0, 1), fov; p.camera.clipping_range = (dist * 0.05, dist * 4)
    for n in step.get("glass", []):
        for q in (n + "_left",): st.actors[q][0].prop.opacity = 0.22
    aim(0)
    sc = []
    for i, m in enumerate(moves):
        g = {}
        for s in m["screws"]:
            u = tuple(np.round(s["dir"], 3)); g[u] = g[u] + screw_mesh(s) if u in g else screw_mesh(s)
        sc.append([(np.array(u), p.add_mesh(q, color=SCREW, specular=0.4, ambient=0.2, name=f"s{i}_{j}", render=False)) for j, (u, q) in enumerate(g.items())])
        for _, a_ in sc[-1]: a_.visibility = False
    cap = line_of(step); back = 46.0
    # picture: everything apart, screws standing off their holes
    for i, grp in enumerate(sc):
        for u, a_ in grp: a_.visibility = True
    for i, grp in enumerate(sc):
        host = moves[i]["screws"]; 
        for u, a_ in grp:
            off = np.zeros(3); s = next(q for q in host if tuple(np.round(q["dir"], 3)) == tuple(u)); off = o.get(s["under"], np.zeros(3)); M = np.eye(4); M[:3, 3] = off - u * min(back, 24 + s["length"]); a_.user_matrix = M
    grab = lambda: (p.render(), p.screenshot(None, return_img=True))[1]
    img = grab(); from PIL import Image
    Image.fromarray(img).save(f"{out}/{k:02}.jpg", quality=88)
    if pictures: return k, 0.0
    for grp in sc:
        for _, a_ in grp: a_.visibility = False
    n_mv = len([m for m in moves if m["path"]]); tm = max(0.75, min(1.3, 5.5 / max(1, n_mv))); frames = 0
    ff = pipe(f"{out}/{k:02}.mp4")
    plan = [("hold", None, 0.9)]
    for i, m in enumerate(moves):
        if m["path"]: plan.append(("move", i, tm))
        if sc[i]: plan.append(("screw", i, 1.1))
    T = sum(x[2] for x in plan); rest = max(1.5, len(step["text"].split()) / 3.4 - T); plan.append(("hold", None, rest)); T += rest; prog = [0.0] * len(moves); done = 0.0
    for kind, i, dur in plan:
        N = int(round(dur * FPS)); still = None
        for q in range(1, N + 1):
            t = ease(q / N)
            if kind == "move": prog[i] = t; place(prog); w = [x for x, z in zip(prog, moves) if z["path"]]; aim(sum(w) / len(w))
            if kind == "screw":
                for u, a_ in sc[i]:
                    a_.visibility = True; s = next(z for z in moves[i]["screws"] if tuple(np.round(z["dir"], 3)) == tuple(u)); M = np.eye(4); M[:3, 3] = offsets(prog).get(s["under"], np.zeros(3)) - u * (1 - t) * (24 + s["length"]); a_.user_matrix = M
            if kind != "hold" or still is None: still = grab()
            ff.stdin.write(caption(still, k, total, step, min(1, (done + q / FPS) / T), cap).tobytes())
        if kind == "move" :
            prog[i] = 1.0
            for n in moves[i]["parts"]: st.calm(n)
        # screws already in travel with their part
        for j in range(len(moves)):
            for u, a_ in sc[j]:
                if a_.visibility and (kind, i) != ("screw", j): pass
        done += dur
    ff.stdin.close(); ff.wait(); return k, T


def turn(job):
    """The whole skeleton turning once: opening and closing shots."""
    dump, out, name, title, text, secs = job; st = Stage(dump); p = st.p
    for n in st.info: st.show(n)
    lo, hi = st.box(list(st.info)); c = (lo + hi) / 2; dist = (hi - lo)[2] * 0.56 / math.tan(math.radians(12)) + 150
    ff = pipe(f"{out}/{name}.mp4"); N = int(secs * FPS)
    for q in range(N):
        a = math.radians(35 + 360 * q / N); p.camera.position, p.camera.focal_point, p.camera.up, p.camera.view_angle = c + dist * np.array([math.cos(a) * 0.98, math.sin(a) * 0.98, 0.2]), c, (0, 0, 1), 24.0; p.camera.clipping_range = (dist * 0.2, dist * 3); p.render()
        fr = caption(p.screenshot(None, return_img=True), 0, 1, dict(title=title, text=text), 0, "")
        if q == 0 and name == "00": from PIL import Image; Image.fromarray(fr).save(f"{out}/poster.jpg", quality=88)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait(); return name, N / FPS


def pipe(path):
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-g", "60", "-pix_fmt", "yuv420p", "-threads", "2", "-movflags", "+faststart", path], stdin=subprocess.PIPE)


if __name__ == "__main__":
    import guide as G
    ap = argparse.ArgumentParser(); ap.add_argument("dump"); ap.add_argument("out"); ap.add_argument("--steps"); ap.add_argument("--pictures", action="store_true"); ap.add_argument("--jobs", type=int, default=4); A = ap.parse_args()
    g = G.guide(); Path(A.out).mkdir(parents=True, exist_ok=True); want = [int(x) for x in A.steps.split(",")] if A.steps else range(1, len(g) + 1)
    for s in g:
        for m in s["moves"]:
            for q in m["screws"]: q["length"] = max([x for x in G.STANDARD if x <= q["grip"] + q["deep"] + 0.01], default=6)
    with ProcessPoolExecutor(A.jobs) as ex: times = dict(ex.map(film, [(A.dump, A.out, k, len(g), g[k - 1], A.pictures) for k in want]))
    json.dump({str(k): v for k, v in times.items()}, open(f"{A.out}/times.json", "w")); print("pictures and clips", len(times), "seconds", round(sum(times.values())))
    if not A.steps and not A.pictures:
        ends = [(A.dump, A.out, "00", "Building the Daedalus streamlined humanoid", f"{len(g)} steps, from the first ankle bushing to the closed back. This is the frame with motors, electronics and hands. The outer covers are not shown.", 7.0),
                (A.dump, A.out, "99", "Finished: the complete frame", "Hang the robot from a safety line before switching it on for the first time, and check every joint by hand through its full range.", 7.0)]
        with ProcessPoolExecutor(2) as ex: e = dict(ex.map(turn, ends))
        names = ["00"] + [f"{k:02}" for k in want] + ["99"]; Path(f"{A.out}/list.txt").write_text("".join(f"file '{n}.mp4'\n" for n in names))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{A.out}/list.txt", "-c", "copy", "-movflags", "+faststart", f"{A.out}/assembly.mp4"], check=True)
        t = e["00"]; steps = []
        for k in want:
            s = g[k - 1]; steps.append(dict(chapter=s["chapter"], title=s["title"], text=s["text"], check=s["check"], times=s["times"], start=round(t, 2), screws=s["screws"], note=s.get("note"))); t += times[k]
        json.dump(dict(seconds=round(t + e["99"], 1), steps=steps), open(f"{A.out}/guide.json", "w"), indent=1); print("video", round(t + e["99"]), "s")
