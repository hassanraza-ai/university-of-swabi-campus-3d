# University of Swabi — NEW CAMPUS (main campus), rebuilt from real data.
# Layout traced from georeferenced satellite imagery (Esri World Imagery, z18)
# and OpenStreetMap (M1 motorway). Coordinate origin = (34.0628 N, 72.3926 E);
# x = metres east, y = metres north.
# Usage:
#   blender --background --python build_campus_real.py --python-exit-code 1 -- draft top
#   blender --background --python build_campus_real.py --python-exit-code 1 -- top
#   blender --background --python build_campus_real.py --python-exit-code 1 -- [final]
import bpy
import bmesh
import sys
import os
import math
import json
import random
from math import radians

PROJ = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(PROJ, "reference")
PREVIEWS = os.path.join(PROJ, "previews")
BLEND = os.path.join(PROJ, "campus_real.blend")
MARKER = os.path.join(PROJ, ".render_done2")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "draft" in argv
TOP = "top" in argv
os.makedirs(PREVIEWS, exist_ok=True)
if os.path.exists(MARKER):
    os.remove(MARKER)
random.seed(11)

# reset scene without bpy.ops (context-safe)
scene = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
for c in list(bpy.data.collections):
    scene.collection.children.unlink(c)
    bpy.data.collections.remove(c)
scene.name = "University of Swabi — New Campus"

# ---------------------------------------------------------------- helpers
COLS = {}

def col(name):
    if name not in COLS:
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        COLS[name] = c
    return COLS[name]

def link(o, cname):
    col(cname).objects.link(o)
    return o

MATS = {}

def mat(name, color, rough=0.8, metal=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m
    return m

def _finish(name, bm, m, cname, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if m:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    col(cname).objects.link(ob)
    return ob

def box(name, size, loc, m, rot=(0, 0, 0), cname="Misc"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    ob = _finish(name, bm, m, cname)
    ob.scale = size
    ob.location = loc
    ob.rotation_euler = rot
    return ob

def cyl(name, r, depth, loc, m, verts=32, cname="Misc", rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=r, radius2=r, depth=depth)
    ob = _finish(name, bm, m, cname, smooth=True)
    ob.location = loc
    ob.rotation_euler = rot
    return ob

def cone(name, r1, r2, depth, loc, m, verts=32, cname="Misc", rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=r1, radius2=r2, depth=depth)
    ob = _finish(name, bm, m, cname, smooth=True)
    ob.location = loc
    ob.rotation_euler = rot
    return ob

def sphere(name, r, loc, m, scale=(1, 1, 1), cname="Misc"):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=r)
    ob = _finish(name, bm, m, cname, smooth=True)
    ob.scale = scale
    ob.location = loc
    return ob

def slab(name, pts, m, z, cname, thickness=0.12):
    """flat n-gon slab (fan triangulation) from [(x,y),...] at height z"""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, y in pts]
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    cv = bm.verts.new((cx, cy, z))
    for i in range(len(vs)):
        try:
            bm.faces.new((vs[i], vs[(i + 1) % len(vs)], cv))
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(name, bm, m, cname)

_rz = [0.0]
def ribbon(name, pts, w, m, z, cname, closed=False):
    """quad-strip road along centerline pts [(x,y)], width w"""
    _rz[0] += 0.0006  # per-ribbon epsilon: crossing ribbons must never be coplanar
    z += _rz[0]
    n = len(pts)
    dirs = []
    for i in range(n):
        if closed:
            a, b = pts[i - 1], pts[(i + 1) % n]
        else:
            a = pts[max(i - 1, 0)]
            b = pts[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy) or 1.0
        dirs.append((dx / l, dy / l))
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        nx, ny = -dirs[i][1], dirs[i][0]
        left.append((x + nx * w / 2, y + ny * w / 2, z))
        right.append((x - nx * w / 2, y - ny * w / 2, z))
    bm = bmesh.new()
    lv = [bm.verts.new(p) for p in left]
    rv = [bm.verts.new(p) for p in right]
    segs = n if closed else n - 1
    for i in range(segs):
        j = (i + 1) % n
        bm.faces.new((lv[i], lv[j], rv[j], rv[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(name, bm, m, cname)

def catmull(pts, subdiv=3, closed=False):
    """smooth polyline"""
    if len(pts) < 3:
        return pts[:]
    n = len(pts)
    out = []
    idx = range(n) if closed else range(n - 1)
    for i in idx:
        p0 = pts[(i - 1) % n] if (closed or i > 0) else pts[0]
        p1 = pts[i % n]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (closed or i + 2 < n) else pts[-1]
        for s in range(subdiv):
            t = s / subdiv
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(pts[-1])
    return out

def text3d(name, body, size, loc, rot, m, extrude=0.04):
    fc = bpy.data.curves.new(name, type='FONT')
    fc.body = body
    fc.size = size
    fc.align_x = 'CENTER'
    fc.extrude = extrude
    o = bpy.data.objects.new(name, fc)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(m)
    link(o, "Extras")
    return o

# ---------------------------------------------------------------- materials
M_earth  = mat("DryEarth", (0.44, 0.37, 0.26), rough=1.0)
M_tract  = mat("TractBare", (0.38, 0.30, 0.20), rough=1.0)
M_sandp  = mat("SandyPlot", (0.55, 0.47, 0.33), rough=1.0)
M_grass  = mat("Lawn", (0.13, 0.24, 0.07), rough=1.0)
M_field  = mat("Field", (0.42, 0.42, 0.24), rough=1.0)
M_road   = mat("Asphalt", (0.17, 0.17, 0.18), rough=0.95)
M_pave   = mat("Paving", (0.55, 0.53, 0.48), rough=0.95)
M_line   = mat("PaintLine", (0.8, 0.8, 0.77), rough=0.85)
M_wallc  = mat("WallCream", (0.72, 0.66, 0.55), rough=0.85)
M_salmon = mat("SalmonTrim", (0.65, 0.38, 0.30), rough=0.8)
M_glass  = mat("GlassDark", (0.025, 0.05, 0.075), rough=0.15, metal=0.4)
M_roof   = mat("RoofGray", (0.42, 0.42, 0.41), rough=0.9)
M_roofw  = mat("RoofWhite", (0.78, 0.78, 0.76), rough=0.85)
M_roofp  = mat("RoofParapet", (0.58, 0.57, 0.55), rough=0.9)
M_white  = mat("HallWhite", (0.80, 0.79, 0.76), rough=0.85)
M_gate   = mat("GateStone", (0.62, 0.44, 0.32), rough=0.85)
M_gold   = mat("Gold", (0.85, 0.62, 0.18), rough=0.3, metal=1.0)
M_trunk  = mat("Trunk", (0.28, 0.20, 0.12), rough=0.9)
M_leafA  = mat("LeafA", (0.11, 0.22, 0.06), rough=0.9)
M_leafB  = mat("LeafB", (0.16, 0.28, 0.08), rough=0.9)
M_leafC  = mat("LeafC", (0.22, 0.33, 0.10), rough=0.9)
M_pole   = mat("PoleMetal", (0.15, 0.15, 0.17), rough=0.5, metal=0.7)
M_car    = [mat("Car%d" % i, c, rough=0.35, metal=0.6)
            for i, c in enumerate([(0.75, 0.75, 0.76), (0.05, 0.05, 0.06),
                                   (0.55, 0.08, 0.08), (0.08, 0.15, 0.35),
                                   (0.65, 0.55, 0.15), (0.35, 0.36, 0.38)])]
M_carwind = mat("CarGlass", (0.02, 0.03, 0.04), rough=0.15, metal=0.5)

# lawn noise variation
nt = M_grass.node_tree
b0 = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
ns = nt.nodes.new("ShaderNodeTexNoise")
ns.inputs["Scale"].default_value = 0.35
ns.inputs["Detail"].default_value = 6.0
rp = nt.nodes.new("ShaderNodeValToRGB")
rp.color_ramp.elements[0].color = (0.10, 0.19, 0.055, 1)
rp.color_ramp.elements[1].color = (0.17, 0.30, 0.09, 1)
nt.links.new(tc.outputs["Generated"], ns.inputs["Vector"])
nt.links.new(ns.outputs["Fac"], rp.inputs["Fac"])
nt.links.new(rp.outputs["Color"], b0.inputs["Base Color"])

# ---------------------------------------------------------------- ground zones
G = "Ground"
slab("Base", [(-5000, -5000), (5000, -5000), (5000, 5000), (-5000, 5000)], M_earth, -0.06, G, 0.12)
# the university tract (bare land inside boundary)
tract = [(-330, 300), (-100, 292), (-62, 206), (310, 206), (318, -180),
         (300, -430), (240, -560), (-40, -620), (-160, -540), (-255, -430),
         (-285, -300), (-320, 150)]
slab("Tract", tract, M_tract, -0.02, G, 0.12)
# crop fields east/south (context patches)
slab("FieldE", [(330, 190), (560, 190), (560, -80), (330, -80)], M_field, -0.035, G)
slab("FieldS", [(240, -620), (560, -620), (560, -300), (330, -300), (318, -430)], M_field, -0.035, G)
slab("FieldN", [(-330, 300), (200, 300), (200, 420), (-330, 420)], M_field, -0.035, G)

# ---------------------------------------------------------------- roads
R = "Roads"
def R2(pts, w, m=M_road, z=0.03):
    ribbon("road", catmull(pts, 3), w, m, z, R)

# M1 motorway from OSM (converted to campus coords)
OLAT, OLON = 34.0628, 72.3926
try:
    oj = json.load(open(os.path.join(REF, "overpass_named.json")))
    m1 = []
    for e in oj["elements"]:
        if e.get("tags", {}).get("highway") == "motorway":
            for p in e.get("geometry", []):
                x = (p["lon"] - OLON) * 111320 * math.cos(math.radians(OLAT))
                y = (p["lat"] - OLAT) * 110574
                if -1100 < x < 200 and -900 < y < 400:
                    m1.append((x, y))
    m1 = sorted(set(m1), key=lambda p: (p[1]))
    m1 = catmull(m1, 2)
    ux, uy = 0.731, -0.682  # unit vector along the motorway bearing 133 deg
    nx, ny = -uy, ux
    ribbon("M1a", [(x + nx * 8.5, y + ny * 8.5) for x, y in m1], 11.5, M_road, 0.03, R)
    ribbon("M1b", [(x - nx * 8.5, y - ny * 8.5) for x, y in m1], 11.5, M_road, 0.03, R)
    ribbon("M1median", [(x + nx * 2.0, y + ny * 2.0) for x, y in m1], 4.0, M_grass, 0.025, R)
    ribbon("M1service", [(x + nx * 36, y + ny * 36) for x, y in m1], 6.5, M_road, 0.03, R)
except Exception as e:
    print("M1 from OSM failed:", e)

# frontage dual carriageway (Swabi-Mardan road) through (-88,-405) axis 133deg
fr = [(-88 + 0.731 * t, -405 - 0.682 * t) for t in range(-620, 640, 40)]
fr = catmull(fr, 2)
# offsets ±5.6m across the road: normal of bearing (0.731,-0.682) is (0.682,0.731)
ribbon("FrontA", [(x + 0.682 * 5.6, y + 0.731 * 5.6) for x, y in fr], 10.5, M_road, 0.03, R)
ribbon("FrontB", [(x - 0.682 * 5.6, y - 0.731 * 5.6) for x, y in fr], 10.5, M_road, 0.03, R)
ribbon("FrontMed", [(x, y) for x, y in fr], 3.6, M_grass, 0.025, R)

# E-W campus road with carriageway
R2([(-262, -116), (-200, -128), (-150, -141), (-100, -149), (-40, -151),
    (30, -149), (100, -147), (150, -149), (176, -153)], 12)
# main avenue (N-S)
R2([(177, -148), (172, -190), (168, -240), (170, -290), (167, -340),
    (169, -380), (170, -404)], 13)
# the famous curvy loop road around the central park
loop = [(170, -185), (120, -178), (60, -172), (0, -170), (-55, -178),
        (-82, -200), (-88, -240), (-80, -280), (-60, -315), (-30, -350),
        (0, -380), (35, -395), (75, -398), (110, -390), (140, -370),
        (155, -345), (158, -290), (160, -262), (155, -235), (150, -210),
        (160, -193)]
ribbon("LoopRoad", catmull(loop, 4, closed=True), 7.5, M_road, 0.03, R)
R2([(162, -196), (170, -172)], 7)
# gate road + south road
R2([(-93, -430), (-112, -450), (-127, -463), (-112, -430), (-88, -400)], 9)
R2([(-88, -400), (-40, -402), (20, -404), (80, -404), (130, -406), (168, -406)], 8)
# connector ring<->junction and east exit road
R2([(196, -66), (180, -84), (172, -108), (177, -136)], 9)
R2([(188, -150), (235, -122), (285, -98), (335, -86), (400, -76)], 8)
# north back-gate dirt track
ribbon("NorthTrack", catmull([(157, 207), (151, 150), (149, 80), (151, 10)], 2), 4.5,
       mat("Dirt", (0.50, 0.42, 0.30), rough=1.0), 0.025, R)

# roundabouts: campus ring with lawn, junction roundabout
for cx, cy, rr, nm in [(230, -56, 37, "RingAbut"), (175, -155, 20, "JuncAbut")]:
    ring_pts = [(cx + rr * math.cos(a), cy + rr * math.sin(a)) for a in
                [i / 36 * 2 * math.pi for i in range(36)]]
    ribbon(nm, ring_pts + [ring_pts[0]], 8, M_road, 0.03, R, closed=False)
    lawn = [(cx + (rr - 8) * 0.92 * math.cos(a), cy + (rr - 8) * 0.92 * math.sin(a))
            for a in [i / 32 * 2 * math.pi for i in range(32)]]
    slab(nm + "Lawn", lawn, M_grass, 0.045, R)
    # radial paths on the big lawn
    if rr > 30:
        for k in range(3):
            a = k * 2 * math.pi / 3 + 0.5
            box(nm + "Path%d" % k, (2.2, (rr - 8) * 0.85, 0.06),
                (cx + math.cos(a) * (rr - 8) * 0.45, cy + math.sin(a) * (rr - 8) * 0.45, 0.05),
                M_pave, rot=(0, 0, a), cname=R)
        cyl(nm + "CenterBed", 4, 0.1, (cx, cy, 0.05), mat("FlowerBed", (0.35, 0.20, 0.10)), cname=R)

# parking slabs with painted stalls + cars
def parking(name, e0, e1, n0, n1, rows=1):
    slab(name, [(e0, n0), (e1, n0), (e1, n1), (e0, n1)], M_pave, 0.035, R)
    iy = (n0 + n1) / 2
    stall_dir = 1 if (e1 - e0) > (n1 - n0) else 0
    if stall_dir:  # stalls along E
        for row in range(rows):
            yy = n0 + 3 + row * 5.6
            x = e0 + 2
            while x < e1 - 2:
                box("%s_line%d" % (name, x), (0.15, 5.2, 0.012), (x, yy, 0.045), M_line, cname=R)
                x += 2.9
            # parked cars
            x = e0 + 3.4
            while x < e1 - 3:
                if random.random() < 0.55:
                    cc = random.choice(M_car)
                    car = box("%s_car" % name, (4.4, 1.8, 1.35), (x + random.uniform(-.3, .3), yy, 0.72), cc, cname="Cars")
                    box(name + "_carg", (2.3, 1.7, 0.65), car.location.x, M_carwind, cname="Cars") if False else None
                    box(name + "_cw", (2.2, 1.6, 0.55), (car.location.x - 0.2, yy, 1.55), M_carwind, cname="Cars")
                x += 2.9
    else:
        for row in range(rows):
            xx = e0 + 3 + row * 5.6
            y = n0 + 2
            while y < n1 - 2:
                box("%s_line%d" % (name, y), (5.2, 0.15, 0.012), (xx, y, 0.045), M_line, cname=R)
                y += 2.9
            y = n0 + 3.4
            while y < n1 - 3:
                if random.random() < 0.5:
                    cc = random.choice(M_car)
                    car = box("%s_car" % name, (1.8, 4.4, 1.35), (xx, y + random.uniform(-.3, .3), 0.72), cc, cname="Cars")
                    box(name + "_cw", (1.6, 2.2, 0.55), (xx, y - 0.2, 1.55), M_carwind, cname="Cars")
                y += 2.9

parking("ParkN1", -110, -20, -118, -131)          # north of E-W road, west part
parking("ParkN2", -14, 140, -118, -131)           # north of E-W road, east part
parking("ParkS1", -55, 140, -148, -163)           # south of E-W road
parking("ParkAvW", 146, 161, -165, -390)          # avenue west bay
parking("ParkAvE", 179, 195, -165, -390)          # avenue east bay
parking("ParkHall", 128, 185, -95, -117)          # white hall forecourt plaza
parking("ParkGate", -150, -100, -480, -445)       # gate forecourt

# painted circles on the hall plaza (seen in imagery)
for cx, cy in [(163, -131), (141, -136)]:
    ring_pts = [(cx + 7 * math.cos(a), cy + 7 * math.sin(a)) for a in
                [i / 24 * 2 * math.pi for i in range(24)]]
    ribbon("PlazaCircle%d" % cx, ring_pts + [ring_pts[0]], 1.2, M_line, 0.045, R)
    slab("PlazaLawn%d" % cx, [(cx + 5.5 * math.cos(a), cy + 5.5 * math.sin(a)) for a in
                              [i / 24 * 2 * math.pi for i in range(24)]], M_grass, 0.05, R)

# lawns
L = "Lawns"
slab("LawnBlocks", [(-23, -50), (45, -50), (45, -95), (-23, -95)], M_grass, 0.02, L)
slab("LawnWestKidney", [(-80, -282), (-62, -320), (-38, -352), (-5, -375), (28, -388),
                        (55, -378), (60, -350), (45, -320), (15, -295), (-20, -278),
                        (-50, -270)], M_grass, 0.02, L)
slab("LawnEastStrip", [(126, -180), (152, -185), (158, -230), (155, -290), (148, -345),
                       (132, -372), (120, -350), (125, -290), (122, -230)], M_grass, 0.02, L)
slab("LawnHall", [(95, -40), (128, -40), (128, -92), (95, -92)], M_grass, 0.02, L)
slab("LawnGate", [(-140, -478), (-105, -478), (-105, -498), (-140, -498)], M_grass, 0.02, L)
slab("LawnNE", [(200, -95), (255, -100), (260, -160), (205, -158)], M_grass, 0.02, L)
slab("SandyPlot", [(10, -195), (120, -215), (118, -360), (30, -368), (0, -300)], M_sandp, 0.015, L)
slab("LawnEntrance", [(-95, -175), (-40, -180), (-42, -205), (-93, -200)], M_grass, 0.02, L)

# ---------------------------------------------------------------- buildings
B = "Buildings"

def window_band(e0, e1, n0, n1, z, h, face, m=M_glass):
    """ribbon window band on one face ('S','N','E','W') of a box"""
    if face == 'S':
        box("wb", (e1 - e0 - 3, 0.14, h), ((e0 + e1) / 2, n0 - 0.05, z), m, cname=B)
    elif face == 'N':
        box("wb", (e1 - e0 - 3, 0.14, h), ((e0 + e1) / 2, n1 + 0.05, z), m, cname=B)
    elif face == 'E':
        box("wb", (0.14, n1 - n0 - 3, h), (e1 + 0.05, (n0 + n1) / 2, z), m, cname=B)
    else:
        box("wb", (0.14, n1 - n0 - 3, h), (e0 - 0.05, (n0 + n1) / 2, z), m, cname=B)

def bar_building(name, e0, e1, n0, n1, h, floors=3, colonnade_s=False, cname=B, wall=M_wallc):
    body = box(name, (e1 - e0, n1 - n0, h), ((e0 + e1) / 2, (n0 + n1) / 2, h / 2), wall, cname=cname)
    box(name + "_par", (e1 - e0, n1 - n0, 0.9), ((e0 + e1) / 2, (n0 + n1) / 2, h + 0.45), M_roofp, cname=cname)
    box(name + "_cornice", (e1 - e0 + 0.5, n1 - n0 + 0.5, 0.4), ((e0 + e1) / 2, (n0 + n1) / 2, h - 0.2), M_salmon, cname=cname)
    for f in range(floors):
        z = 1.6 + f * 3.4
        window_band(e0, e1, n0, n1, z, 1.9, 'S')
        window_band(e0, e1, n0, n1, z, 1.9, 'N')
        window_band(e0, e1, n0, n1, z, 1.9, 'E')
        window_band(e0, e1, n0, n1, z, 1.9, 'W')
    # salmon colonnade posts on the south face
    if colonnade_s:
        x = e0 + 2.5
        while x < e1 - 2:
            cyl(name + "_colS%d" % x, 0.32, 4.2, (x, n0 - 1.1, 2.1), M_salmon, verts=10, cname=cname)
            x += 4.0
        box(name + "_colBeam", (e1 - e0, 0.5, 0.6), ((e0 + e1) / 2, n0 - 1.1, 4.5), M_salmon, cname=cname)
    # rooftop AC units
    for k in range(max(2, int((e1 - e0) * (n1 - n0) / 260))):
        box(name + "_ac%d" % k, (1.8, 1.4, 1.1),
            (random.uniform(e0 + 4, e1 - 4), random.uniform(n0 + 4, n1 - 4), h + 1.0), M_roof, cname=cname)
    return body

# Academic Block I (west, courtyard)
bar_building("AB1_N", -79, -23, -50, -72, 11.5)
bar_building("AB1_S", -79, -23, -86, -107, 11.5, colonnade_s=True)
bar_building("AB1_W", -79, -69, -72, -86, 11.5)
bar_building("AB1_E", -33, -23, -72, -86, 11.5)
bar_building("AB1_Wing", -48, -28, -40, -50, 8.5, floors=2)
box("AB1_court", (30, 8, 0.05), (-51, -79, 0.03), M_pave, cname=B)
# entrance canopy south
box("AB1_canopy", (10, 4, 0.4), (-51, -110.5, 3.6), M_salmon, cname=B)
for xx in (-55.5, -46.5):
    cyl("AB1_cnp%d" % xx, 0.3, 3.6, (xx, -111, 1.8), M_salmon, verts=10, cname=B)

# Academic Block II (east)
bar_building("AB2", 45, 118, -58, -92, 11.5, colonnade_s=True)
bar_building("AB2_Wing", 55, 85, -45, -58, 8.5, floors=2)
box("AB2_canopy", (9, 3.6, 0.4), (81, -94.5, 3.6), M_salmon, cname=B)

# White hall (convocation / examination hall)
box("Hall", (50, 50, 12), (156, -55, 6), M_white, cname=B)
box("Hall_roof", (51, 51, 0.8), (156, -55, 12.4), M_roofw, cname=B)
box("Hall_entr", (28, 13, 7), (154, -86.5, 3.5), M_white, cname=B)
box("Hall_entr_roof", (30, 15, 0.6), (154, -86.5, 7.3), M_roofw, cname=B)
for f in range(2):
    z = 2.2 + f * 4.2
    window_band(134, 178, -30, -80, z, 2.6, 'S')
    window_band(134, 178, -30, -80, z, 2.6, 'N')
    window_band(134, 178, -30, -80, z, 2.6, 'E')
    window_band(134, 178, -30, -80, z, 2.6, 'W')
window_band(142, 166, -93, -80, 2.6, 2.6, 'S')

# Central block inside the loop (H-shaped)
bar_building("CB_N", -50, -12, -197, -222, 10.5)
bar_building("CB_S", -38, -8, -238, -262, 10.5, colonnade_s=True)
bar_building("CB_W", -50, -38, -222, -238, 10.5)
bar_building("CB_E", -18, -8, -222, -238, 10.5)
box("CB_court", (24, 10, 0.05), (-38, -230, 0.03), M_pave, cname=B)

# East departmental blocks (two C-shaped clusters)
bar_building("ED1_N", 205, 258, -186, -214, 11.5)
bar_building("ED1_S", 205, 258, -228, -255, 11.5, colonnade_s=True)
bar_building("ED1_E", 244, 258, -214, -228, 11.5)
box("ED1_court", (32, 7, 0.05), (224, -221, 0.03), M_pave, cname=B)
bar_building("ED2_N", 198, 260, -300, -330, 11.5)
bar_building("ED2_S", 195, 250, -345, -372, 11.5, colonnade_s=True)
bar_building("ED2_E", 246, 260, -330, -345, 11.5)
box("ED2_court", (36, 8, 0.05), (222, -337, 0.03), M_pave, cname=B)
box("Hut", (12, 12, 3.5), (274, -233, 1.75), M_wallc, cname=B)
box("Hut_roof", (13, 13, 0.5), (274, -233, 3.75), M_roofw, cname=B)

# ---------------------------------------------------------------- main gate
GT = "Gate"
# gate road passes through at bearing ~40deg; gate spans E-W across it
box("Gate_pylonW", (5, 6, 7.5), (-136, -467, 3.75), M_gate, cname=GT)
box("Gate_pylonE", (5, 6, 7.5), (-114, -467, 3.75), M_gate, cname=GT)
box("Gate_beam", (27, 3.4, 2.6), (-125, -467, 8.6), M_gate, cname=GT)
box("Gate_sign", (20, 0.5, 2.2), (-125, -468.6, 8.6), M_gate, cname=GT)
text3d("Gate_text", "UNIVERSITY OF SWABI", 1.15, (-125, -469.0, 8.6), (radians(90), 0, 0), M_gold)
# three arched openings (side arches solid visually via recessed dark + arch)
for gx, gr in [(-130.5, 2.6), (-119.5, 2.6)]:
    cyl("Gate_arch%d" % gx, gr, 1.2, (gx, -467, 2.4), M_gate, rot=(radians(90), 0, 0), verts=24, cname=GT)
    box("Gate_dark%d" % gx, (gr * 2, 0.6, 2.6), (gx, -467, 1.3), mat("Dark", (0.03, 0.03, 0.03)), cname=GT)
cone("Gate_capW", 3.6, 0.2, 1.8, (-136, -467, 9.3), M_gate, verts=4, cname=GT)
cone("Gate_capE", 3.6, 0.2, 1.8, (-114, -467, 9.3), M_gate, verts=4, cname=GT)
box("Gate_pav", (6, 5, 3.2), (-125, -467, 10.7), M_gate, cname=GT)
sphere("Gate_dome", 2.4, (-125, -467, 12.6), M_gate, scale=(1, 1, 0.75))
cyl("Gate_fin", 0.08, 1.2, (-125, -467, 15.0), M_gold, verts=8, cname=GT)
# gate side walls
ribbon("GateWallW", catmull([(-139, -468), (-180, -480), (-240, -502), (-300, -522)], 2), 0.6, M_gate, 1.1, GT)
ribbon("GateWallE", catmull([(-111, -468), (-98, -495), (-88, -525)], 2), 0.6, M_gate, 1.1, GT)
# boundary wall of the tract (north + east, as traced)
ribbon("WallNorth", catmull([(-330, 303), (-120, 296), (-64, 209), (310, 209), (315, -170)], 2), 0.6, M_wallc, 1.1, GT)
for wx in range(-320, 310, 26):
    box("WallPil%d" % wx, (0.9, 0.9, 2.0),
        (wx if wx > -70 else wx + 40, 209 if wx > -70 else 296 if wx > -120 else 302, 1.0), M_wallc, cname=GT)
# back gate (north)
box("BackGate", (10, 4, 4), (157, 209, 2.0), M_gate, cname=GT)

# ---------------------------------------------------------------- trees
N = "Nature"
trunk_p = cyl("TrunkP", 0.22, 2.4, (0, 0, 1.2), M_trunk, verts=8)
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=1, radius=2.0)
fol_p = _finish("FolP", bm, M_leafA, N, smooth=True)
leaf = [M_leafA, M_leafB, M_leafC]

EXCL = [
    (-82, -8, -40, -112),    # AB1
    (42, 121, -48, -96),     # AB2
    (128, 184, -27, -95),    # hall
    (-53, -5, -194, -265),   # central block
    (202, 262, -183, -258),  # ED1
    (192, 263, -297, -375),  # ED2
    (266, 283, -246, -220),  # hut
    (-140, -110, -476, -456),  # gate
    (-115, 190, -200, -105),  # E-W road corridor
    (140, 200, -410, -100),   # avenue corridor
    (185, 280, -180, 10),     # ring/roundabout zone
    (155, 195, -50, -100),
    (-330, -60, 195, 320),    # wall corridor north
    (-100, 100, -480, -390),  # south road
    (-270, 420, -700, -640),  # M1 corridor rough
]

def tree(x, y, s, i):
    if any(x0 < x < x1 and y0 < y < y1 for x0, x1, y0, y1 in EXCL):
        return
    link(box("tr", (0.35 * s, 0.35 * s, 2.4 * s), (x, y, 1.2 * s), M_trunk), N)
    link(sphere("fo", 1.0, (x, y, 2.9 * s), leaf[i % 3], scale=(2.0 * s, 2.0 * s, 1.8 * s)), N)

ti = 0
# dense rows along the loop road outside edge
for k in range(len(loop)):
    a = loop[k]
    b = loop[(k + 1) % len(loop)]
    for t in (0.25, 0.75):
        x = a[0] + (b[0] - a[0]) * t
        y = a[1] + (b[1] - a[1]) * t
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        s = 0.85 + random.random() * 0.5
        tree(x + nx * 8 * random.uniform(0.7, 1.3), y + ny * 8 * random.uniform(0.7, 1.3), s, ti); ti += 1
# avenue rows
for yy in range(-175, -395, -18):
    tree(139 + random.uniform(-2, 2), yy, 0.9 + random.random() * 0.4, ti); ti += 1
    tree(201 + random.uniform(-2, 2), yy, 0.9 + random.random() * 0.4, ti); ti += 1
# lawns scatter
for _ in range(110):
    x = random.uniform(-85, 160)
    y = random.uniform(-395, -175)
    if 0 < x < 125 and -370 < y < -195:
        continue  # sandy plot stays bare
    tree(x, y, 0.7 + random.random() * 0.7, ti); ti += 1
for _ in range(30):
    x = random.uniform(-120, 45)
    y = random.uniform(-100, -40)
    tree(x, y, 0.7 + random.random() * 0.6, ti); ti += 1
for _ in range(45):
    x = random.uniform(90, 300)
    y = random.uniform(-160, -30)
    tree(x, y, 0.7 + random.random() * 0.6, ti); ti += 1
# along north wall
for xx in range(-300, 300, 16):
    tree(xx, 222 + random.uniform(-3, 3), 0.8 + random.random() * 0.5, ti); ti += 1
# M1 median + shoulders — sparse, like the satellite (occasional trees, not a hedge)
try:
    for x, y in m1[::10]:
        tree(x + nx * 2, y + ny * 2 + random.uniform(-2, 2), 0.9 + random.random() * 0.4, ti); ti += 1
        tree(x + nx * (14 + random.uniform(-4, 4)), y + ny * 14, 1.0 + random.random() * 0.5, ti); ti += 1
        tree(x - nx * (14 + random.uniform(-4, 4)), y - ny * 14, 1.0 + random.random() * 0.5, ti); ti += 1
except Exception:
    pass
# streambed tree rows north of wall
for yy in range(215, 400, 14):
    tree(162 + random.uniform(-6, 6), yy, 0.9 + random.random() * 0.5, ti); ti += 1
    tree(190 + random.uniform(-6, 6), yy, 0.9 + random.random() * 0.5, ti); ti += 1
# gate rows
for t in range(6):
    tree(-150 - t * 16, -470 - t * 9, 0.9, ti); ti += 1

bpy.data.objects.remove(trunk_p)
bpy.data.objects.remove(fol_p)

# street lights along avenue and E-W road
for yy in range(-170, -395, -26):
    box("lamp%d" % yy, (0.16, 0.16, 5.5), (163.5, yy, 2.75), M_pole, cname=N)
    box("lampa%d" % yy, (1.4, 0.12, 0.1), (164.8, yy, 5.45), M_pole, cname=N)
for xx in range(-240, 170, 30):
    box("lampE%d" % xx, (0.16, 0.16, 5.5), (xx, -143.5, 2.75), M_pole, cname=N)

# ---------------------------------------------------------------- sun & world
sun = bpy.data.lights.new("Sun", type='SUN')
sun.energy = 4.0
sun.angle = radians(1.5)
sun.color = (1.0, 0.94, 0.85)
sun_o = bpy.data.objects.new("Sun", sun)
scene.collection.objects.link(sun_o)
sun_o.rotation_euler = (radians(52), 0, radians(70))  # morning sun from ESE -> shadows WNW

world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
sky = wnt.nodes.new("ShaderNodeTexSky")
sky.sky_type = 'NISHITA'
sky.sun_disc = False
sky.sun_elevation = radians(35)
sky.sun_rotation = radians(110)
bgc = wnt.nodes.new("ShaderNodeBackground")
bgc.inputs["Strength"].default_value = 1.0  # camera rays see the full Nishita sky
bgl = wnt.nodes.new("ShaderNodeBackground")
bgl.inputs["Strength"].default_value = 0.07
lp = wnt.nodes.new("ShaderNodeLightPath")
mx = wnt.nodes.new("ShaderNodeMixShader")
ow = wnt.nodes.new("ShaderNodeOutputWorld")
wnt.links.new(sky.outputs[0], bgc.inputs["Color"])
wnt.links.new(sky.outputs[0], bgl.inputs["Color"])
wnt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
wnt.links.new(bgl.outputs["Background"], mx.inputs[1])
wnt.links.new(bgc.outputs["Background"], mx.inputs[2])
wnt.links.new(mx.outputs["Shader"], ow.inputs["Surface"])

# ---------------------------------------------------------------- cameras
CAM_CLIP = 20000  # far clip: aerial views must see the full 10km ground slab

def look_at(obj, target):
    d = (target[0] - obj.location.x, target[1] - obj.location.y, target[2] - obj.location.z)
    from mathutils import Vector
    obj.rotation_euler = Vector(d).to_track_quat('-Z', 'Y').to_euler()

cam = bpy.data.cameras.new("Hero")
cam.lens = 34
cam.clip_end = CAM_CLIP
cam_o = bpy.data.objects.new("Hero", cam)
scene.collection.objects.link(cam_o)
cam_o.location = (370, -620, 225)
look_at(cam_o, (25, -235, 0))
scene.camera = cam_o

camw = bpy.data.cameras.new("Wide")
camw.lens = 42
camw.clip_end = CAM_CLIP
camw_o = bpy.data.objects.new("Wide", camw)
scene.collection.objects.link(camw_o)
camw_o.location = (540, -780, 400)
look_at(camw_o, (-60, -190, 0))

topd = bpy.data.cameras.new("TopOrtho")
topd.type = 'ORTHO'
topd.ortho_scale = 900
topd.clip_end = CAM_CLIP
top_o = bpy.data.objects.new("TopOrtho", topd)
scene.collection.objects.link(top_o)
top_o.location = (-40, -130, 700)
top_o.rotation_euler = (0, 0, 0)

# ---------------------------------------------------------------- render
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 40 if DRAFT else 110
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 8
scene.render.resolution_x = 840 if DRAFT else 1600
scene.render.resolution_y = 470 if DRAFT else 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.exposure = -0.05

try:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("SAVED:", BLEND)
except Exception as e:
    print("SAVE FAILED:", e)

def render(camobj, fname):
    scene.camera = camobj
    scene.render.filepath = os.path.join(PREVIEWS, fname)
    bpy.ops.render.render(write_still=True)
    print("rendered", fname)

suffix = "draft" if DRAFT else "final"
if TOP:
    rx, ry, smp = scene.render.resolution_x, scene.render.resolution_y, scene.cycles.samples
    scene.render.resolution_x = scene.render.resolution_y = 1000 if DRAFT else 1400
    scene.cycles.samples = 36 if DRAFT else 90
    render(top_o, "top_%s.png" % suffix)
    scene.render.resolution_x, scene.render.resolution_y, scene.cycles.samples = rx, ry, smp
render(cam_o, "hero_%s.png" % suffix)
render(camw_o, "wide_%s.png" % suffix)

import time
with open(MARKER, "w") as f:
    f.write("done %s draft=%s top=%s\n" % (time.strftime("%H:%M:%S"), DRAFT, TOP))
print("MARKER WRITTEN")
