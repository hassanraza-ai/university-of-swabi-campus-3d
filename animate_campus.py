"""Cinematic flythrough of University of Swabi campus — walk + drone shots.

Reads campus_real.blend, builds a keyframed camera, renders a JPEG sequence.
NEVER saves the .blend (the GUI window may have it open).

Modes:
  blender --background campus_real.blend --python animate_campus.py -- test
      -> renders 4 sample frames to previews/ and prints timing
  blender --background campus_real.blend --python animate_campus.py -- render [start end]
      -> renders full JPEG sequence into animation/ (skips existing frames)
"""
import bpy, sys, os, math, time
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
RES_W, RES_H = 1280, 720
SAMPLES = 24
ADAPT = 0.045
FRAMES = 1392  # 58 s

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = argv[0] if argv else "test"

scene = bpy.context.scene

# ---------------------------------------------------------------- scene fixes (runtime only, never saved)
def _ribbon(name, pts, w, mat, z):
    import bmesh
    pts = [Vector((p[0], p[1], 0.0)) for p in pts]
    n = len(pts)
    left, right = [], []
    for i in range(n):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        d = b - a
        d.z = 0
        L = d.length or 1.0
        d = d / L
        nx, ny = -d.y, d.x
        left.append(pts[i] + Vector((nx * w / 2, ny * w / 2, 0)))
        right.append(pts[i] - Vector((nx * w / 2, ny * w / 2, 0)))
    bm = bmesh.new()
    lv = [bm.verts.new(p) for p in left]
    rv = [bm.verts.new(p) for p in right]
    for i in range(n - 1):
        bm.faces.new((lv[i], lv[i + 1], rv[i + 1], rv[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = (0, 0, z)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o

def fix_scene():
    # 1) gate road: single self-overlapping ribbon -> split approach/exit arms
    bad = []
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.name.startswith('road'):
            continue
        zs = {round(v.co.z, 4) for v in o.data.vertices}
        xs = [(o.matrix_world @ v.co) for v in o.data.vertices]
        near = lambda P: any(abs(p.x - P[0]) < 7 and abs(p.y - P[1]) < 7 for p in xs)
        if near((-127, -463)) and near((-88, -400)) and near((-93, -430)):
            bad.append(o)
    if bad:
        mat = bpy.data.materials.get('Asphalt')
        for o in bad:
            bpy.data.objects.remove(o)
        _ribbon("GateRoadIn", [(-93, -430), (-112, -450), (-127, -463)], 9, mat, 0.0315)
        _ribbon("GateRoadOut", [(-127, -463), (-112, -430), (-88, -400)], 9, mat, 0.0321)
        print("gate road split ok")
    # 2) solidify flat surfaces so grazing rays can't slip between coincident faces
    import bmesh
    fixed = 0
    if os.environ.get('NO_SOLIDIFY'):
        print('solidify skipped')
        return
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.active_material:
            continue
        if o.active_material.name not in ('Asphalt', 'Pave', 'Lawn'):
            continue
        verts = o.data.vertices
        if not verts:
            continue
        mw = o.matrix_world
        zs = [(mw @ v.co).z for v in verts]
        if max(zs) - min(zs) > 0.01 or min(zs) < 0.005 or max(zs) > 0.06:
            continue
        t = min(0.055, max(zs) + 0.05)
        # Solidify modifier: evaluated at render time in object space — no mesh
        # baking, no double-transform. offset=1 keeps the top surface in place
        # (epsilon road layering intact); thickness<0 extrudes downward.
        if not any(m.type == 'SOLIDIFY' for m in o.modifiers):
            m = o.modifiers.new('SolidifyR', 'SOLIDIFY')
            m.thickness = -t
            m.offset = 1.0
        fixed += 1
    print("solidified", fixed)
    # 3) enlarge Base to 20km so no seam shows at the horizon
    base = bpy.data.objects.get('Base.001') or bpy.data.objects.get('Base')
    if base:
        matB = base.active_material
        mw = base.matrix_world.copy()
        bpy.data.objects.remove(base)
        bm = bmesh.new()
        vs = [bm.verts.new((x, y, -0.06)) for x, y in
              [(-20000, -20000), (20000, -20000), (20000, 20000), (-20000, 20000)]]
        bm.faces.new(vs)
        bm.normal_update()
        me = bpy.data.meshes.new('Base')
        bm.to_mesh(me)
        bm.free()
        nb = bpy.data.objects.new('Base', me)
        nb.location = (0, 0, 0)
        scene.collection.objects.link(nb)
        me.materials.append(matB)
        print("base 20km ok")

fix_scene()

# ---------------------------------------------------------------- camera
old = bpy.data.objects.get("CineCam")
if old:
    bpy.data.objects.remove(old)
cam = bpy.data.cameras.new("CineCam")
cam.lens = 34
cam.clip_start = 0.1
cam.clip_end = 20000
cine = bpy.data.objects.new("CineCam", cam)
scene.collection.objects.link(cine)
scene.camera = cine

# ---------------------------------------------------------------- path utils
def catmull(p0, p1, p2, p3, u):
    u2, u3 = u * u, u * u * u
    return 0.5 * ((2 * p1) + (-p0 + p2) * u +
                  (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 +
                  (-p0 + 3 * p1 - 3 * p2 + p3) * u3)

def path_len(pts):
    return sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))

def make_path(pts):
    """arc-length parameterized Catmull-Rom sampler: fn(s in meters) -> Vector"""
    seglen = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    total = sum(seglen)
    def fn(s):
        s = max(0.0, min(total, s))
        acc = 0.0
        for i, L in enumerate(seglen):
            if acc + L >= s or i == len(seglen) - 1:
                u = (s - acc) / L if L > 1e-6 else 0.0
                p0 = pts[max(i - 1, 0)]
                p3 = pts[min(i + 2, len(pts) - 1)]
                return catmull(p0, pts[i], pts[i + 1], p3, u)
            acc += L
        return pts[-1]
    return fn, total

def smooth(u):
    return u * u * (3 - 2 * u)

class Shot:
    def __init__(self, t0, t1, pos_pts, tgt_pts, walk=False, ease=True):
        self.t0, self.t1, self.walk, self.ease = t0, t1, walk, ease
        self.pfn, self.plen = make_path([Vector(p) for p in pos_pts])
        self.tfn, self.tlen = make_path([Vector(p) for p in tgt_pts])
    def at(self, t):
        u = (t - self.t0) / (self.t1 - self.t0)
        u = max(0.0, min(1.0, u))
        if self.ease:
            u = smooth(u)
        pos = self.pfn(u * self.plen)
        tgt = self.tfn(u * self.tlen)
        if self.walk:
            d = u * self.plen
            pos = pos.copy()
            pos.z += 0.032 * math.sin(2 * math.pi * d / 1.4)      # step bob ~2Hz
            pos.y += 0.018 * math.sin(math.pi * d / 1.4)          # lateral sway
        return pos, tgt

V = lambda x, y, z: (x, y, z)
SHOTS = [
    # A — drone approach from the M1, descending toward the gate  (0-8 s)
    Shot(0.0, 8.0,
         [V(-1100, -950, 150), V(-640, -760, 100), V(-420, -610, 62), V(-300, -520, 48)],
         [V(-125, -467, 20), V(-120, -450, 16), V(-95, -410, 12), V(-60, -380, 10)]),
    # B — walk toward and through the main gate  (8-20 s)
    Shot(8.0, 20.0,
         [V(-125, -492, 1.7), V(-125, -478, 1.7), V(-125, -467, 1.7), V(-118, -450, 1.7), V(-115, -434, 1.7)],
         [V(-125, -467, 10), V(-125, -460, 6), V(-120, -448, 4), V(-112, -432, 3), V(-100, -410, 3)],
         walk=True, ease=False),
    # C — drone orbit over academic blocks + white hall  (20-30 s)
    Shot(20.0, 30.0,
         [V(40, -230, 58), V(-60, -160, 62), V(-90, -20, 70), V(-20, 60, 78), V(90, 40, 80)],
         [V(80, -80, 10), V(90, -75, 9), V(120, -65, 9), V(150, -58, 8), V(156, -55, 7)]),
    # D — walk along the park loop, past sandy plot  (30-40 s)
    Shot(30.0, 40.0,
         [V(-87, -222, 1.7), V(-88, -235, 1.7), V(-88, -248, 1.7), V(-84, -262, 1.7), V(-80, -275, 1.7)],
         [V(-84, -240, 3), V(-80, -252, 4), V(-60, -262, 6), V(-30, -268, 8), V(-5, -270, 9)],
         walk=True, ease=False),
    # E — drone orbit over east blocks + ring roundabout  (40-50 s)
    Shot(40.0, 50.0,
         [V(460, -160, 60), V(430, -30, 66), V(340, 70, 74), V(230, 70, 80), V(140, -20, 78)],
         [V(240, -165, 10), V(245, -135, 9), V(240, -100, 8), V(232, -70, 7), V(228, -52, 6)]),
    # F — grand pull-back finale, rising reveal  (50-58 s)
    Shot(50.0, 58.0,
         [V(120, -300, 55), V(300, -500, 110), V(520, -760, 190), V(700, -1000, 265)],
         [V(30, -230, 6), V(30, -230, 6), V(30, -230, 6), V(30, -230, 6)]),
]

def camera_at(t):
    for s in SHOTS:
        if s.t0 <= t < s.t1 or (t == s.t1 and s is SHOTS[-1]):
            return s.at(t)
    return SHOTS[-1].at(1.0)

# keyframes (per-frame, LINEAR)
scene.render.fps = FPS
scene.render.fps_base = 1.0
for f in range(1, FRAMES + 1):
    t = (f - 1) / FPS
    pos, tgt = camera_at(t)
    cine.location = pos
    cine.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    cine.keyframe_insert("location", frame=f)
    cine.keyframe_insert("rotation_euler", frame=f)
for fc in cine.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'

# ---------------------------------------------------------------- render settings
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SAMPLES
scene.cycles.adaptive_threshold = ADAPT
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.transparent_max_bounces = 8
scene.render.use_persistent_data = True
scene.render.resolution_x = RES_W
scene.render.resolution_y = RES_H
scene.render.film_transparent = False
scene.view_settings.view_transform = 'Standard'
scene.view_settings.exposure = -0.05
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 93
scene.render.image_settings.color_mode = 'RGB'

LOG = os.path.join(HERE, "anim_progress.log")
DONE = os.path.join(HERE, ".anim_done")

def _log_start(scene, dg):
    with open(LOG, "w") as f:
        f.write(f"start {time.time()}\n")

def _log_frame(scene, dg):
    with open(LOG, "a") as f:
        f.write(f"{scene.frame_current} {time.time():.0f}\n")

def _log_done(scene, dg):
    with open(DONE, "w") as f:
        f.write(f"done {time.time():.0f}\n")

# ---------------------------------------------------------------- run
def main():
    if MODE == "test":
        scene.render.filepath = os.path.join(HERE, "previews", "anim_test_")
        scene.render.image_settings.file_format = 'JPEG'
        test_frames = [97, 296, 337, 601, 1080]
        for f in test_frames:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(HERE, "previews", f"anim_test_{f}.jpg")
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"TESTFRAME {f} took {time.time()-t0:.1f}s", flush=True)
        print("TEST DONE", flush=True)
    else:
        start = int(argv[1]) if len(argv) > 1 else 1
        end = int(argv[2]) if len(argv) > 2 else FRAMES
        anim_dir = os.path.join(HERE, "animation")
        os.makedirs(anim_dir, exist_ok=True)
        scene.render.use_overwrite = False   # resume-safe: skip existing frames
        scene.render.filepath = os.path.join(anim_dir, "frame_")
        if not [h for h in bpy.app.handlers.render_init if h.__name__ == "_log_start"]:
            bpy.app.handlers.render_init.append(_log_start)
            bpy.app.handlers.render_write.append(_log_frame)
            bpy.app.handlers.render_complete.append(_log_done)
        bpy.ops.render.render(animation=True, scene=scene.name)
        print("ANIMATION RENDER RETURNED", flush=True)

if __name__ == "__main__":
    main()
