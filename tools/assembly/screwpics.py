"""One 3D picture per screw type of the guide, drawn to standard sizes (ISO 4762 cap head, ISO 10642 countersunk) and lit like a studio photo.
The thread is a true helix at the standard pitch, the socket is a real hexagonal hole, the cap head is knurled. Needs Blender 4.2 or newer
(tested with 5.0.1), which brings its own numpy and studio light. The screw list comes from portal/src/data/assembly.json.
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/assembly/screwpics.py -- portal/public/assembly/screws [M4x12 ...]
portal/src/components/Screw3D.tsx builds the same shape for the browser: change both together."""
import json, math, sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector

#          head diameter, head height, key, thread pitch, socket depth, teeth of the knurl
CAP = {2.5: (4.5, 2.5, 2, 0.45, 1.3, 36), 3: (5.5, 3, 2.5, 0.5, 1.6, 42), 4: (7, 4, 3, 0.7, 2.2, 48), 5: (8.5, 5, 4, 0.8, 2.75, 54)}
CSK = {3: (6.0, 1.7, 2, 0.5, 1.15, 0)}
TAU = 2 * math.pi
N = 432                                                                          # points round the axis: 8 or more per knurl tooth
TH = np.linspace(0, TAU, N, endpoint=False)


def grid(rows, offset=None):
    """Quads between rows of N points; `offset` = rows per turn closes a helix onto the next turn instead of onto itself."""
    k = len(rows); v = np.vstack(rows); f = []; off = offset or 0
    i = np.arange(N); j = (i + 1) % N; jump = np.where(i == N - 1, off, 0)
    for r in range(k - 1 - off):
        a, b, c, d = r * N + i, (r + jump) * N + j, (r + 1 + jump) * N + j, (r + 1) * N + i
        f.append(np.c_[a, d, c, b])
    return v, np.vstack(f)


def ring(r, z): return np.c_[r * np.cos(TH), r * np.sin(TH), np.broadcast_to(z, N)]
def hexagon(s): return s / 2 / np.cos(TH % (math.pi / 3) - math.pi / 6)


def thread_depth(ph, pitch):
    """ISO metric profile: flat crest P/8, 60 degree flanks, root P/4 rounded. ph = 0..1 along one pitch, crest in the middle."""
    h = 0.6134 * pitch; x = np.abs(ph % 1.0 - 0.5) * pitch                        # distance from the crest's middle
    t = np.clip((x - pitch / 16) / (pitch * (0.5 - 1 / 16 - 1 / 8)), 0, 1)
    return h * (t + 0.06 * np.sin(math.pi * t) * (t - 0.5) * 2)                   # softened where the flank meets the root


def screw(d, length, csk):
    """Parts of the surface as (vertices, quads). Head up; z = 0 under a cap head, or at the top face of a countersunk one."""
    dk, k, s, pitch, deep, teeth = (CSK if csk else CAP)[d]
    top = 0.0 if csk else k; R = dk / 2; hx = hexagon(s); rim = s / math.sqrt(3) * 1.04
    lip = np.maximum(hx, rim)                                                    # shallow cone where the key goes in
    socket = [ring(0.005, top - deep - 0.28 * s)] + [ring(hx * 0.999, top - deep)] + [ring(hx, top - (rim - hx) * 0.55 - 0.02), ring(lip, top)]
    if csk:
        head = [ring(lip + 0.06, top), ring(R - 0.16, top), ring(R - 0.09, top), ring(R - 0.03, top - 0.04), ring(R, top - 0.12), ring(R, top - 0.28), ring(R - 0.06, top - 0.36), ring(d / 2 + 0.05, -k + 0.05), ring(d / 2 - 0.02, -k - 0.05)]
    else:
        tri = np.abs((TH * teeth / TAU) % 1 - 0.5) * 2; kn = 0.030 * R * tri ** 1.4        # straight knurl
        c = 0.11 * d
        head = [ring(lip + 0.06, top), ring(R - c - 0.08, top), ring(R - c, top), ring(R - c * 0.75, top - 0.06 * c), ring(R - c * 0.2, top - 0.62 * c), ring(R - 0.033 * R, top - 0.95 * c),
                ring(R - kn, top - 1.35 * c), ring(R - kn, 1.2 * c), ring(R - 0.033 * R, 0.75 * c), ring(R - 0.06 * R, 0.25 * c), ring(R - 0.09 * R, 0.0), ring(d / 2 + 0.1 * d, 0.0), ring(d / 2 + 0.03 * d, -0.03 * d), ring(d / 2 - 0.02, -0.1 * d)]
    z0 = -k - 0.05 if csk else -0.1 * d                                          # where the shank starts
    per = 48; rows = []                                                          # thread: rows follow the helix
    for u in range(-per, int((length + z0) / pitch * per) + per + 1):
        z = np.clip(z0 - pitch * (u / per + TH / TAU), -length, z0)
        dep = thread_depth((z0 - z) / pitch - TH / TAU, pitch)
        run = np.clip((z0 - z) / (1.3 * pitch) - 0.15, 0, 1)                      # the thread fades in under the head
        r = d / 2 - 0.02 - dep * run
        r = np.minimum(r, d / 2 - 0.66 * pitch + np.maximum(z + length, 0) * 1.0)                # 45 degree chamfer at the tip
        rows.append(np.c_[r * np.cos(TH), r * np.sin(TH), z])
    rt = d / 2 - 0.66 * pitch
    tip = [ring(rt, -length), ring(rt * 0.5, -length), ring(0.005, -length)]
    return [grid(socket), grid([socket[-1]] + head), grid(rows, per), grid(tip)]


def material(name, base, rough, aniso=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 2.2; noise.inputs["Detail"].default_value = 8      # handling marks in the oxide
    co = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(co.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange"); ramp.inputs["To Min"].default_value = rough - 0.09; ramp.inputs["To Max"].default_value = rough + 0.12
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"]); nt.links.new(ramp.outputs["Result"], b.inputs["Roughness"])
    fine = nt.nodes.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 16; fine.inputs["Detail"].default_value = 5; nt.links.new(co.outputs["Object"], fine.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.05; bump.inputs["Distance"].default_value = 0.02
    nt.links.new(fine.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def stage():
    """White sweep, studio environment map, one large soft key light and a strip light that draws the long highlight."""
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 160; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 8
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
        for q in pr.devices: q.use = q.type == "METAL"
        sc.cycles.device = "GPU"
    except Exception as e: print("CPU render:", e)
    sc.render.resolution_x, sc.render.resolution_y = 960, 432; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 88
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(Path(bpy.utils.resource_path("LOCAL")) / "datafiles/studiolights/world/studio.exr"))
    nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"]); nt.nodes["Background"].inputs["Strength"].default_value = 0.55
    floor = bpy.data.materials.new("floor"); floor.use_nodes = True; b = floor.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.82, 0.84, 0.86, 1); b.inputs["Roughness"].default_value = 0.55
    bpy.ops.mesh.primitive_plane_add(size=2000); bpy.context.object.data.materials.append(floor)

    def area(at, look, size, size_y, power):
        l = bpy.data.lights.new("a", "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y, l.energy = size, size_y, power; o = bpy.data.objects.new("a", l); sc.collection.objects.link(o)
        o.location = at; o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    area((-30, -10, 55), (0, 0, 0), 38, 38, 26000); area((10, 48, 30), (0, 0, 2), 70, 10, 15000); area((-60, -55, 22), (-8, 0, 3), 30, 24, 14000); area((45, -60, 30), (4, 0, 2), 40, 12, 9000)
    cam = bpy.data.cameras.new("c"); cam.lens = 100; cam.sensor_width = 36; cam.clip_end = 5000; o = bpy.data.objects.new("c", cam); sc.collection.objects.link(o); sc.camera = o
    at, look = Vector((-52, -78, 46)), Vector((0, 0, 2.6)); o.location = at; o.rotation_euler = (look - at).to_track_quat("-Z", "Y").to_euler()
    return sc


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out = Path(args[0]).resolve(); out.mkdir(parents=True, exist_ok=True); only = args[1:]
    guide = json.loads((Path(__file__).resolve().parents[2] / "portal/src/data/assembly.json").read_text())
    kinds = sorted({(q["size"], q["head"]) for s in guide["steps"] for q in s["screws"]}); sc = stage(); black = material("black oxide", (0.085, 0.088, 0.095), 0.34)
    for size, head in kinds:
        d, n = size[1:].split(" x "); csk = head == "countersunk"; name = f"M{d}x{n}{'-csk' if csk else ''}"
        if only and name not in only: continue
        vs, fs, base = [], [], 0
        for v, f in screw(float(d), float(n), csk): vs.append(v); fs.append(f + base); base += len(v)
        me = bpy.data.meshes.new(name); me.from_pydata(np.vstack(vs).tolist(), [], np.vstack(fs).tolist()); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=0.0008); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(28)); me.materials.append(black)
        # lying on the floor, head towards the viewer: it rests on the rim of the head and the edge of the tip
        dk = (CSK if csk else CAP)[float(d)][0]; L = float(n); R, r = dk / 2, float(d) / 2
        tilt = math.asin((R - r) / L); mid = (0.0 if csk else (CAP[float(d)][1])) / 2 - L / 2
        M = Matrix.Rotation(math.radians(8), 4, "Z") @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(11), 4, "Z") @ Matrix.Translation((0, 0, -mid))
        ob.matrix_world = M; low = min((M @ v.co).z for v in me.vertices); ob.matrix_world = Matrix.Translation((0, 0, -low)) @ M
        sc.render.filepath = str(out / f"{name}.jpg"); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(ob)
    print(len(kinds), "screw types")
