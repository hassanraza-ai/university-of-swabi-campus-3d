"""Rebuild the Anbar main campus in Blender 4.3. Run from any working directory."""
import math
import random
from pathlib import Path
import bpy
from mathutils import Vector
from math import sin, cos, pi, sqrt

ROOT = Path(__file__).resolve().parents[1]
rng = random.Random(341)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.name = 'University of Swabi | Anbar'
scene['Imagery reference'] = 'Esri World Imagery / Vantor, WorldView-2. Academic precinct captured 23 November 2022.'
scene['Ground imagery'] = 'Contains modified Copernicus Sentinel data 2026. Sentinel-2 L2A, 28 October 2026.'
scene['Coordinates'] = 'Local metres east and north. Approximate origin 34.0628N, 72.3926E.'


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


def material(name, color, rough=.7, metal=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color, 1)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    return m


brick = material('Kiln-fired brick | running bond', (.42, .118, .063))
n = brick.node_tree.nodes
lk = brick.node_tree.links.new
br = n.new('ShaderNodeTexBrick')
for key, val in {'Scale': 1., 'Brick Width': .235, 'Row Height': .078, 'Mortar Size': .0027, 'Mortar Smooth': .65, 'Color1': (.49, .125, .073, 1), 'Color2': (.31, .075, .044, 1), 'Mortar': (.39, .24, .17, 1)}.items():
    br.inputs[key].default_value = val
lk(n.new('ShaderNodeTexCoord').outputs['UV'], br.inputs['Vector'])
bs = n.get('Principled BSDF')
lk(br.outputs['Color'], bs.inputs['Base Color'])
bump = n.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = .18
bump.inputs['Distance'].default_value = .009
bump.invert = True
lk(br.outputs['Fac'], bump.inputs['Height'])
lk(bump.outputs[0], bs.inputs['Normal'])
cream = material('Warm limestone trim', (.79, .71, .53))
plaster = material('Arcade soffit', (.68, .55, .38))
roof = material('Weathered roof screed', (.44, .405, .34))
metal = material('Dark anodised frame', (.077, .082, .077), .37, .65)
glass = material('Glazing | smoke blue', (.052, .091, .116), .16, .52)
stone = material('Pale terrazzo', (.57, .51, .43))
white = material('Warm white paint', (.81, .8, .72))
gold = material('Brass', (.65, .42, .14), .32, .65)
asphalt = material('Bituminous paving', (.105, .112, .112))
yellow = material('Ochre kerb paint', (.68, .42, .041))
black = material('Charcoal kerb paint', (.045, .046, .044))
grass = material('Mown grass', (.146, .203, .072))
soil = material('Dry planting soil', (.29, .226, .135))
wood = material('Bark', (.137, .091, .055))
leaf = [material('Leaf | ' + str(i), c) for i, c in enumerate([(.044, .105, .029),
                                                               (.10, .174, .048), (.155, .218, .067), (.075, .141, .035), (.206, .259, .094)])]


def mottled(m, scale, lo, hi, dist):
    nt = m.node_tree
    no = nt.nodes.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = scale
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'], no.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    for e, v in zip(ramp.color_ramp.elements, (lo, hi)):
        e.color = tuple(min(1, x * v) for x in m.diffuse_color[:3]) + (1,)
    nt.links.new(no.outputs[0], ramp.inputs[0])
    b = nt.nodes.get('Principled BSDF')
    nt.links.new(ramp.outputs[0], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Distance'].default_value = dist
    bp.inputs['Strength'].default_value = .23
    nt.links.new(no.outputs[0], bp.inputs['Height'])
    nt.links.new(bp.outputs[0], b.inputs['Normal'])


for m, s, low, hi, dist in [(asphalt, 18, .66, 1.25, .018), (grass, 1.7, .6, 1.35, .07), (roof, 1, .75, 1.12, .025), (stone, 7, .86, 1.08, .014), (cream, 15, .88, 1.08, .007)]:
    mottled(m, s, low, hi, dist)

# All traces below use pixels of the half-size working copy of campus_clean2.png.
M = .9894
def site(u, v): return ((u - 599) * M, (395 - v) * M)


class Part:
    """Batch editable faces in a named local frame, with metre-scale brick UVs."""

    def __init__(self):
        self.v = []
        self.f = []
        self.indices = []
        self.mats = []

    def solid(self, vs, fs, m):
        k = len(self.v)
        self.v.extend(vs)
        if m not in self.mats:
            self.mats.append(m)
        self.f.extend(tuple(k + i for i in f) for f in fs)
        self.indices.extend([self.mats.index(m)] * len(fs))

    def box(self, x, y, z, w, d, h, m):
        a = w / 2
        b = d / 2
        self.solid([(x + i * a, y + j * b, z + k * h) for k in (0, 1) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]],
                   [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)

    def profile(self, points, y, depth, m):
        # Counterclockwise profile in the local x/z plane.
        count = len(points)
        face = list(range(count))
        self.solid([(x, t, z) for t in (y, y + depth) for x, z in points],
                   [face, [n + count for n in reversed(face)]] +
                   [(i, i + count, (i + 1) % count + count, (i + 1) % count) for i in face], m)

    def rod(self, p, q, r, m, r2=None, sides=8):
        p, q = Vector(p), Vector(q)
        v = (q - p).normalized()
        a = v.cross(Vector((0, 1, 0)) if abs(v.y) < .9 else Vector((1, 0, 0))).normalized()
        b = v.cross(a)
        vs = [tuple(pt + rad * (a * cos(i * 2 * pi / sides) + b * sin(i * 2 * pi / sides)))
              for pt, rad in [(p, r), (q, r if r2 is None else r2)] for i in range(sides)]
        self.solid(vs, [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))] +
                   [(i, (i + 1) % sides, (i + 1) % sides + sides, i + sides) for i in range(sides)], m)

    def object(self, name, c, pos=(0, 0), angle=0, uv=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        mesh.update()
        for m in self.mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', self.indices)
        if uv:
            layer = mesh.uv_layers.new()
            for poly in mesh.polygons:
                norm = poly.normal
                for i in poly.loop_indices:
                    x, y, z = self.v[mesh.loops[i].vertex_index]
                    layer.data[i].uv = (x, y) if abs(norm.z) > .7 else ((x if abs(norm.y) > .7 else y), z)
        ob = bpy.data.objects.new(name, mesh)
        c.objects.link(ob)
        ob.location.xy = pos
        ob.rotation_euler.z = angle
        return ob


def outline(cx, base, w, spring, peak):
    # Two circular arcs for lancets, with a shallow pointed profile for broad spans.
    half = w / 2
    rise = peak - spring
    r = (half * half + rise * rise) / (2 * half)

    def ht(x):
        if rise < half:
            return spring + rise * max(0, 1 - abs(x) / half)**.68
        return spring + sqrt(max(0, r * r - (abs(x) + r - half)**2))
    return [(cx - half, base)] + [(cx + x, ht(x)) for x in [half * (i / 10 - 1) for i in range(21)]] + [(cx + half, base)]


def arch(p, x, y, base, w, spring, peak, band, depth, top=None):
    inner = outline(x, base, w, spring, peak)
    outer = outline(x, base, w + 2 * band, spring, peak + band)
    for i in range(len(inner) - 1):
        p.profile([inner[i], inner[i + 1], outer[i + 1], outer[i]], y, depth, cream)
    if top:
        for (x1, z1), (x2, z2) in zip(outer[1:-2], outer[2:-1]):
            p.profile([(x1, z1), (x2, z2), (x2, top), (x1, top)], y + .035, depth - .035, brick)


def pane(p, x, y, z, w, h):
    p.box(x, y, z, w, .13, h, metal)
    p.box(x, y - .079, z + .075, w - .13, .045, h - .15, glass)
    p.box(x, y - .118, z, .045, .055, h, cream)
    p.box(x, y - .118, z + h * .68, w, .055, .055, cream)


def cornice(p, x, y, z, w, d):
    for dz, over, h, mat in [(0, .12, .15, brick), (.15, .32, .16, cream), (.31, .45, .09, cream)]:
        p.box(x, y, z + dz, w + over, d + over, h, mat)


def finial(p, x, y, z):
    p.box(x, y, z, .42, .42, .16, cream)
    p.box(x, y, z + .16, .29, .29, .69, brick)
    p.box(x, y, z + .85, .4, .4, .1, cream)
    p.rod((x, y, z + .95), (x, y, z + 1.22), .23, cream, .018)


def railing(p, x1, x2, y, z):
    count = max(1, round((x2 - x1) / 2.9))
    for i in range(count + 1):
        finial(p, x1 + (x2 - x1) * i / count, y, z)
    for h in (.42, .69):
        p.box((x1 + x2) / 2, y, z + h, x2 - x1, .055, .045, cream)


def entry(p, x, y, w, h):
    curve = outline(x, .35, w, h * .76, h)
    p.profile(list(reversed(curve)), y, .12, glass)
    arch(p, x, y - .14, .32, w, h * .76, h, .28, .27)
    for i in range(-2, 3):
        xx = w * i / 6
        p.box(x + xx, y - .08, .32, .058, .09, h * (1 - .14 * abs(i) / 2) - .35, metal)
    for zz in [2.45, 4.75, 7., 9.2]:
        if zz < h * .79:
            p.box(x, y - .09, zz, w, .1, .065, metal)


def stairs(p, x, y, w, n=4):
    for i in range(n):
        p.box(x, y - .38 * (n - i) / 2, 0, w + .15 * (n - i), .38 * (n - i), .135 * (i + 1), stone)


def academic(name, u, v, angle, w, depth, signature=True):
    c = collection(name)
    pos = site(u, v)
    p = Part()
    # Front range and short wings run up either side of an open rear court.
    h = 12.35 if signature else 10.7
    frontdepth = 14 if signature else 11
    wing = min(w * .29, 17)
    central = 9.4 if signature else 7
    p.box(0, frontdepth / 2, 0, w, frontdepth, h, brick)
    for side in [-1, 1]:
        x = side * (w - wing) / 2
        p.box(x, (frontdepth + depth) / 2, 0, wing, depth - frontdepth, h - .55, brick)
        p.box(x, (frontdepth + depth) / 2, h - .55, wing, depth - frontdepth, .13, roof)
        for xx in [x - wing / 2 + .13, x + wing / 2 - .13]:
            p.box(xx, (frontdepth + depth) / 2, h - .45, .23, depth - frontdepth, .55, brick)
        p.box(x, depth - .12, h - .45, wing, .23, .55, brick)
        for j in range(1, int(depth / 4)):
            yy = 2 + j * 3.8
            for wallx in [side * w / 2, side * (w / 2 - wing)]:
                if abs(wallx) < w / 2 - .1 and yy < frontdepth:
                    continue
                for level in range(3):
                    wz = 1.25 + level * 3.45
                    p.box(wallx, yy, wz, .15, 1.5, 1.55, cream)
                    p.box(wallx + (.09 if wallx == side * w / 2 else -.09)
                          * side, yy, wz + .09, .08, 1.31, 1.35, glass)
                    p.box(wallx, yy, wz - .08, .48, 1.74, .12, stone)
        for j in range(4):
            for level in range(3):
                xx = x + (j - 1.5) * wing / 4
                p.box(xx, depth + .04, 1.1 + level * 3.45, 1.7, .15, 1.65, cream)
                p.box(xx, depth + .14, 1.2 + level * 3.45, 1.49, .08, 1.44, glass)
    p.box(0, frontdepth / 2, h, w, frontdepth, .13, roof)
    p.box(0, frontdepth - .12, h + .1, w, .26, .53, brick)
    # Raised end towers, central entrance bay and arcaded verandas.
    end = 4.9 if signature else 3.2
    for x, ww in [(-w / 2 + end / 2, end), (0, central), (w / 2 - end / 2, end)]:
        p.box(x, 2.1, 0, ww, 6.2, h + 1.65, brick)
        cornice(p, x, 2.1, h + 1.65, ww, 6.2)
        railing(p, x - ww / 2 + .23, x + ww / 2 - .23, -.98, h + 2.05)
    entry(p, 0, -1.10, central * .67, h * .91)
    # Rectangular limestone surround enclosing the arched entrance bay.
    for xx in [-central * .38, central * .38]:
        p.box(xx, -1.12, .4, .13, .23, h * .91, cream)
    p.box(0, -1.12, .4 + h * .91, central * .78, .23, .16, cream)
    for xx in [-1.04, 1.04]:
        pane(p, xx, -1.32, .68, 1.96, 2.67)
        p.box(xx * .38, -1.57, 1.42, .045, .18, .67, gold)
    stairs(p, 0, -1.18, central + 1, 5)
    for side in [-1, 1]:
        lo = central / 2 + .12
        hi = w / 2 - end
        span = hi - lo
        count = max(3, round(span / 2.8))
        mid = side * (lo + hi) / 2
        step = span / count
        cornice(p, mid, -1.3, 8.15, span, 2.68)
        railing(p, mid - span / 2 + .1, mid + span / 2 - .1, -2.59, 8.55)
        p.box(mid, -1.3, .03, span, 2.7, .39, stone)
        for j in range(count * 3):
            p.box(mid - span / 2 + (j + .5) * span / (count * 3), -.05, h - .14, .17, .25, .26, cream)
        for j in range(count):
            x = side * (lo + (j + .5) * step)
            for level in [1.12, 4.52]:
                pane(p, x, -.08, level, step * .60, 2.15)
            p.box(x - step / 2 + .17, -2.47, .4, .34, .53, 7.85, cream)
            p.box(x - step / 2 + .17, -2.47, .39, .47, .63, .32, cream)
            arch(p, x + .17, -2.765, .71, step - .73, 6.31, 7.73, .19, .58, 8.15)
            # Upper pierced-looking lancet windows above the veranda.
            peak = h - .98
            upper = outline(x, 9.14, step * .60, peak - .45, peak)
            p.profile(upper[::-1], -.083, .09, glass)
            arch(p, x, -.16, 9.14, step * .60, peak - .45, peak, .095, .09)
            p.box(x, -.19, 9.13, step * .68, .19, .10, cream)
            p.box(x, -.142, 9.12, .045, .06, peak - 9.20, metal)
        cornice(p, mid, frontdepth / 2, h, span, frontdepth)
        railing(p, mid - span / 2 + .2, mid + span / 2 - .2, .03, h + .4)
    # Roof access and ribbed water tanks.
    for side in [-1, 1]:
        x = side * (w - wing) / 2
        p.box(x, depth * .78, h - .41, 3.4, 3, 2.1, brick)
        p.box(x, depth * .78, h + 1.69, 3.7, 3.3, .14, roof)
        for off in (-1., 1.):
            yy = depth * .47
            p.rod((x + off, yy, h), (x + off, yy, h + 1.25), .69, metal)
            for z in (.18, .55, .94):
                p.rod((x + off, yy, h + z), (x + off, yy, h + z + .055), .72, metal)
    return p.object(name + ' | masonry, openings and roofs', c, pos, angle, True)


academic('01 · Western academic block', 569, 507, math.radians(17), 73, 48)
academic('02 · Academic Block II', 672, 488, math.radians(10), 74, 47)
academic('04 · Eastern block, north court', 812, 626, math.radians(-93), 69, 46, False)
academic('05 · Eastern block, south court', 798, 738, math.radians(-101), 73, 47, False)
academic('06 · Central courtyard block', 594, 642, math.radians(43), 36, 31, False)
c = collection('03 · Multipurpose Hall')
hall_pos = site(765, 477)
ang = .045
p = Part()
p.box(0, 24, 0, 38, 50, 11.4, brick)
p.box(0, -1.075, 8.8, 37.5, .18, 2.6, glass)
for x in range(-18, 19, 2):
    p.box(x, -1.205, 8.8, .065, .1, 2.6, metal)
p.box(0, 24, 11.45, 40.5, 52.4, 2.5, brick)
# Barrel vault, front clerestory and standing seams.
for i in range(40):
    a, b = [-19.65 + (i + j) * 39.3 / 40 for j in (0, 1)]
    za, zb = [14 + 3.65 * (1 - (k / 19.65)**2) for k in (a, b)]
    p.profile([(a, 13.94), (b, 13.94), (b, zb), (a, za)], -.93, 51, glass)
    p.profile([(a, za), (b, zb), (b, zb + .2), (a, za + .2)], -1.13, 51.4, white)
    if i % 2 == 0:
        p.box(a, -.99, 13.94, .12, .1, max(.12, za - 13.94), cream)
    if i % 3 == 0:
        p.box(a, 24.5, za + .14, .055, 51.25, .14, white)
p.box(0, -4, 0, 24, 8, 6.1, brick)
cornice(p, 0, -4, 6.1, 24, 8)
railing(p, -11.5, 11.5, -7.92, 6.5)
for x in [-7.2, 7.2]:
    pane(p, x, -8.1, 2.22, 2.86, 2.36)
    sh = outline(x, 2.22, 2.86, 4.2, 4.85)
    p.profile(sh[::-1], -8.205, .08, glass)
    arch(p, x, -8.31, 2.22, 2.86, 4.2, 4.85, .15, .12)
pane(p, 0, -8.12, 1.35, 5.1, 3.7)
for x in [-1.28, 1.28]:
    p.box(x, -8.28, 1.35, .064, .09, 3.68, cream)
for x in [-8.05, -.08, 8.05]:
    for i in range(5):
        yy = -8.8 - i * .8
        zz = 1.4 - i * .28
        p.rod((x, yy, zz), (x, yy, zz + .85), .037, metal)
    p.rod((x, -8.8, 2.25), (x, -12, 1.13), .044, metal)
for x in [-4, 4]:
    stairs(p, x, -8.25, 7.8, 10)
p.box(0, -8.8, 0, 23.5, 2.1, 1.35, stone)
p.object('Barrel roof, clerestory and entrance terrace', c, hall_pos, ang, True)

gate = collection('07 · Main entrance')
gp = site(453, 853)
ga = -pi / 4
p = Part()
blue = material('Cobalt painted arch moulding', (.017, .055, .18), .45)
for x in (-7.5, 7.5):
    w = 12.9
    arch(p, x, -1.58, 0, w, 4.6, 7.0, .17, 3.17, 8.79)
    # Painted frame follows the two-centred opening.
    inner = outline(x, 0, w + .35, 4.6, 7.18)
    outer = outline(x, 0, w + .61, 4.6, 7.32)
    for i in range(len(inner) - 1):
        p.profile([inner[i], inner[i + 1], outer[i + 1], outer[i]], -1.604, .055, blue)
    p.box(x, -1.58, 8.38, 13.6, .14, .10, blue)
    # Wrought iron sliding gates, partly open.
    outside = 1 if x > 0 else -1
    mid = x + outside * 3.4
    for i in range(25):
        xx = mid + (i - 12) * .227
        h = 3.34 + .42 * cos((i - 12) * pi / 24)
        p.rod((xx, -.53, .13), (xx, -.53, h), .033, metal, sides=5)
        p.rod((xx, -.53, h), (xx, -.53, h + .18), .076, metal, .006, sides=4)
    for z in [.25, .65, 2.75, 3.13]:
        p.box(mid, -.53, z, 5.55, .08, .064, metal)
for x, w in [(-14.95, 2.05), (0, 2.1), (14.95, 2.05)]:
    p.box(x, 0, 0, w, 3.08, 8.8, brick)
    p.box(x, 0, 0, w + .18, 3.22, .42, stone)
cornice(p, 0, 0, 8.80, 32, 3.6)
p.box(0, 0, 9.18, 32.4, 3.94, .20, cream)
for x in range(-15, 16, 2):
    p.box(x, -1.67, 8.45, .25, .62, .35, cream)
railing(p, -15.75, 15.75, -1.72, 9.38)
p.rod((0, 0, 9.36), (0, 0, 10.31), 1.97, plaster, sides=48)
for i in range(16):
    a, b = [(i + j) * pi / 32 for j in (0, 1)]
    p.rod((0, 0, 10.31 + 1.73 * sin(a)), (0, 0, 10.31 + 1.73 * sin(b)),
          1.99 * cos(a), cream, max(.008, 1.99 * cos(b)), 48)
p.rod((0, 0, 12.04), (0, 0, 12.8), .12, gold, .02)
p.box(0, -1.64, 3.45, 1.38, .4, 2.75, cream)
p.box(0, -1.86, 3.64, .93, .1, 2.12, glass)
p.box(0, -1.87, 5.97, 1.66, .8, .19, cream)
p.object('Twin entrance portals, dome and ironwork', gate, gp, ga, True)


def label(body, x, y, z, size, pos, angle, c, mat):
    font = bpy.data.curves.new(body, 'FONT')
    font.body = body
    font.size = size
    font.extrude = .012
    font.align_x = 'CENTER'
    ob = bpy.data.objects.new(body, font)
    c.objects.link(ob)
    ob.rotation_euler = (pi / 2, 0, angle)
    ob.location = (pos[0] + cos(angle) * x - sin(angle) * y, pos[1] + sin(angle) * x + cos(angle) * y, z)
    font.materials.append(mat)


label('ACADEMIC BLOCK II', 0, -1.22, 12.4, .36, site(672, 488),
      math.radians(10), bpy.data.collections['02 · Academic Block II'], metal)
label('UNIVERSITY', -6.3, -1.63, 7.72, .78, gp, ga, gate, cream)
label('OF SWABI', 6.3, -1.63, 7.72, .78, gp, ga, gate, cream)

terrain = collection('08 · Ground and valley')


def aerial_ground(name, img, ul, lr, z):
    m = material(name, (.27, .25, .17), 1)
    nt = m.node_tree
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(str(ROOT / 'reference' / img))
    im.image.pack()
    nt.links.new(im.outputs['Color'], nt.nodes.get('Principled BSDF').inputs['Base Color'])
    x1, y1 = site(*ul)
    x2, y2 = site(*lr)
    p = Part()
    p.solid([(x1, y2, z), (x2, y2, z), (x2, y1, z), (x1, y1, z)], [(0, 1, 2, 3)], m)
    ob = p.object(name, terrain)
    uv = ob.data.uv_layers.new()
    for i, val in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = val


aerial_ground('Agricultural land · Sentinel-2', 'valley.jpg', (-1792, -1536), (2304, 2560), -.11)
aerial_ground('Main campus ground · Sentinel-2', 'campus-ground.jpg', (0, 0), (1280, 1152), -.042)
# Distant relief sampled from Terrarium elevation tiles.
import json
relief = json.loads((ROOT / 'reference' / 'relief.json').read_text())
p = Part()
nv = relief['size']
vs = relief['xyz']
faces = [(j * nv + i, j * nv + i + 1, (j + 1) * nv + i + 1, (j + 1) * nv + i)
         for j in range(nv - 1) for i in range(nv - 1)]
p.solid(vs, faces, material('Distant foothills in haze', (.27, .33, .36), 1))
ob = p.object('Peshawar basin and surrounding relief', terrain)
for f in ob.data.polygons:
    f.use_smooth = True

roads = collection('09 · Roads, paths and planting beds')


def smooth(points):
    out = []
    for k in range(len(points) - 1):
        a, b, c, d = [Vector(points[min(len(points) - 1, max(0, k + j))]) for j in (-1, 0, 1, 2)]
        for i in range(max(2, int((c - b).length / 2))):
            t = i / max(2, int((c - b).length / 2))
            out.append((2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d)
                       * t * t + (-a + 3 * b - 3 * c + d) * t**3) / 2)
    return out + [Vector(points[-1])]


def ribbon(p, pts, width, z, mat):
    verts = []
    for i, pt in enumerate(pts):
        v = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        n = Vector((-v.y, v.x)) * width / 2
        verts.extend([(*list(pt + n), z), (*list(pt - n), z)])
    p.solid(verts, [(i, i + 1, i + 3, i + 2) for i in range(0, len(verts) - 2, 2)], mat)


def route(name, pts, width, kerbs=True):
    p = Part()
    path = smooth([site(*pt) for pt in pts])
    ribbon(p, path, width, .025 + len(roads.objects) * .0004, asphalt)
    if kerbs:
        for side in [-1, 1]:
            for i, (a, b) in enumerate(zip(path, path[1:])):
                off = b - a
                n = Vector((-off.y, off.x)).normalized() * side
                corners = [a + n * (width / 2 - .10), b + n * (width / 2 - .10), b +
                           n * (width / 2 + .16), a + n * (width / 2 + .16)]
                vs = [(v.x, v.y, z) for z in (.026, .175) for v in corners]
                p.solid(vs, [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6)], yellow if i % 2 else black)
    return p.object(name, roads)


route('Entrance drive', [(414, 894), (453, 853), (499, 805), (535, 770)], 12, False)
route('Entrance lane · west', [(404, 893), (421, 871), (447, 847), (477, 822), (499, 805)], 10, False)
route('Entrance lane · east', [(411, 900), (433, 884), (459, 859), (486, 827), (499, 805)], 10, False)
route('Western loop', [(535, 772), (526, 735), (527, 704), (541, 675), (536, 646), (541, 621),
      (555, 600), (582, 587), (605, 588), (629, 595), (656, 580), (682, 576), (705, 578), (730, 556)], 9)
route('Eastern loop', [(534, 773), (561, 781), (590, 779), (611, 766), (624, 755), (648, 766),
      (683, 762), (708, 741), (717, 707), (711, 678), (727, 647), (726, 618), (727, 593), (746, 573)], 9)
route('Academic forecourt, north lane', [(550, 543), (598, 528),
      (636, 517), (690, 510), (749, 505), (782, 503)], 9)
route('Academic forecourt, south lane', [(551, 556), (602, 542),
      (649, 531), (699, 524), (740, 522), (776, 522)], 10)
route('Main avenue, eastern lane', [(763, 777), (775, 731),
      (786, 674), (792, 619), (791, 560), (785, 504)], 7)
route('Main avenue, western lane', [(750, 772), (763, 722), (773, 665), (778, 617), (778, 563)], 7)
route('Eastern approach', [(980, 605), (942, 568), (902, 528), (865, 492)], 10)
route('Hall roundabout', [(833 + 39 * cos(i * pi / 16), 461 + 40 * sin(i * pi / 16)) for i in range(33)], 10)
route('Hall access', [(773, 515), (780, 500), (801, 485)], 10, False)
route('Ceremonial approach | west', [(572, 510), (578, 523), (583, 542)], 4.7, False)
route('Ceremonial approach | east', [(673, 486), (676, 499), (678, 513)], 4.7, False)
# Mark and furnish the two principal forecourts.


def yawbox(p, x, y, z, w, d, h, a, m):
    t = Part()
    t.box(0, 0, z, w, d, h, m)
    p.solid([(x + cos(a) * u - sin(a) * v, y + sin(a) * u + cos(a) * v, zz) for u, v, zz in t.v], t.f, m)


p = Part()
for u, v, a, num in [(619, 525, .25, 20), (690, 510, .12, 20), (776, 633, -1.64, 22)]:
    x, y = site(u, v)
    for k in range(num):
        off = (k - num / 2) * 3.05
        yawbox(p, x + cos(a) * off, y + sin(a) * off, .033, .085, 3.75, .012, a, white)
p.object('Painted parking bays', roads)
# Gatehouse wings and perimeter walls.
p = Part()
for side in [-1, 1]:
    x = side * 17.7
    p.box(x, .25, 0, 4.6, 3.6, 5.65, brick)
    cornice(p, x, .25, 5.65, 4.6, 3.6)
    sh = outline(x, 0, 2.65, 3.01, 4.36)
    p.profile(sh[::-1], -1.57, .06, metal)
    arch(p, x, -1.68, 0, 2.65, 3.01, 4.36, .17, .10)
    for i in range(9):
        xx = side * (21.9 + i * 4.2)
        p.box(xx, 1.1, 0, 4.2, .52, 3.72, brick)
        p.box(xx, 1.1, 3.72, 4.2, .65, .18, cream)
        p.box(xx + 2.03, 1.1, 0, .26, .72, 4, plaster)
p.object('Entrance lodges and flanking walls', gate, gp, ga, True)
p = Part()
for path in [[(275, 145), (355, 148), (559, 192), (742, 188)], [(766, 188), (1024, 181)], [(275, 145), (278, 306), (238, 474), (194, 641), (424, 850)]]:
    for a, b in zip(path, path[1:]):
        va, vb = Vector(site(*a)), Vector(site(*b))
        length = (vb - va).length
        mid = (va + vb) * .5
        angle = math.atan2((vb - va).y, (vb - va).x)
        yawbox(p, *mid, 0, length, .35, 2., angle, plaster)
        for k in range(int(length / 4)):
            pt = va + (vb - va) * k / int(length / 4)
            yawbox(p, *pt, 0, .49, .48, 2.15, angle, cream)
p.object('Boundary walls following the aerial trace', gate)
land = collection('10 · Planting')


def bed(name, pts, mat):
    p = Part()
    v = [(*site(*a), .045) for a in pts]
    p.solid(v, [tuple(reversed(range(len(v))))], mat)
    p.object(name, land)


bed('Academic Block II forecourt turf', [(638, 498), (668, 492), (673, 501), (640, 510)], grass)
# The grass island between the parking lot and the loop dominates the forecourt view.
forecourt = [(549, 566), (572, 558), (606, 548), (650, 537), (697, 529), (712, 531), (719, 540),
             (713, 549), (700, 564), (681, 566), (656, 566), (630, 583), (605, 579), (581, 574), (559, 583)]
bed('Central forecourt grass island', forecourt, grass)


def inside(x, y, poly):
    hit = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            hit = not hit
    return hit


# Grass is instanced in patches so the near view has broken silhouettes at ground level.
grng = random.Random(811)
blades = Part()
for i in range(260):
    x = grng.gauss(0, .72)
    y = grng.gauss(0, .72)
    for k in range(4):
        angle = grng.uniform(0, 2 * pi)
        w = grng.uniform(.005, .014)
        h = grng.uniform(.025, .078)
        dx, dy = cos(angle), sin(angle)
        blades.solid([(x - dy * w, y + dx * w, 0), (x + dy * w, y - dx * w, 0), (x + dx *
                     h * .45, y + dy * h * .45, h)], [(0, 1, 2)], leaf[grng.randrange(1, 5)])
proto = blades.object('Grass patch source', land)
patch = proto.data
bpy.data.objects.remove(proto, do_unlink=True)
for i in range(1300):
    u, v = grng.uniform(576, 717), grng.uniform(527, 580)
    if inside(u, v, forecourt):
        ob = bpy.data.objects.new('Forecourt grass', patch)
        land.objects.link(ob)
        ob.location = (*site(u, v), .046)
        ob.rotation_euler.z = grng.uniform(0, 2 * pi)
        scale = grng.uniform(.5, 1.7)
        ob.scale = (scale, scale, grng.uniform(.5, 1.3))
bed('Hall lawn', [(681, 488), (738, 481), (738, 497), (684, 503)], grass)
bed('West academic lawn', [(532, 522), (563, 514), (567, 526), (541, 537)], grass)
# Branch networks and individual folded leaf sprays share meshes across plantings.


def tree_mesh(index):
    p = Part()
    height = rng.uniform(4.6, 6.5)
    radius = rng.uniform(1.8, 2.8)
    p.rod((0, 0, 0), (.12, .08, height * .78), .16, wood, .052)
    for k in range(20):
        theta = k * 2.4 + rng.random() * .48
        level = k / 21
        ext = radius * (.63 + .44 * sin(level * pi)) * (1 - .43 * level)
        start = Vector((.09, 0, height * (.28 + level * .49)))
        tip = Vector((cos(theta) * ext, sin(theta) * ext, height * (.53 + .49 * level)))
        p.rod(start, tip, .065, wood, .015, 6)
        for j in range(6):
            a = theta + rng.uniform(-1, 1)
            end = tip + Vector((cos(a) * .59, sin(a) * .59, rng.uniform(.1, .8)))
            p.rod(tip, end, .019, wood, .005, 4)
            for k2 in range(30):
                pos = end + Vector((rng.gauss(0, .37), rng.gauss(0, .37), rng.gauss(0, .32)))
                a = rng.random() * 2 * pi
                length = rng.uniform(.12, .31)
                dx, dy = cos(a) * length, sin(a) * length
                wx, wy = -dy * .42, dx * .42
                x, y, z = pos
                p.solid([(x - dx, y - dy, z + .038), (x + wx, y + wy, z + .072), (x + dx, y + dy, z - .06), (x -
                        wx, y - wy, z + .06), (x, y, z)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], rng.choice(leaf))
    ob = p.object('Tree form ' + str(index), land)
    mesh = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    return mesh


trees = [tree_mesh(i) for i in range(3)]


def plant(u, v, s):
    mesh = rng.choice(trees)
    ob = bpy.data.objects.new('Canopy planting', mesh)
    land.objects.link(ob)
    ob.location.xy = site(u, v)
    ob.rotation_euler.z = rng.random() * 2 * pi
    ob.scale = (s, s, s * rng.uniform(.87, 1.12))


for a, b, count, size in [((537, 532), (564, 522), 6, .56), ((595, 516), (629, 508), 7, .58), ((644, 506), (668, 500), 5, .46), ((688, 497), (735, 490), 8, .56), ((558, 562), (710, 531), 14, .51), ((757, 756), (781, 593), 18, .65), ((554, 765), (606, 753), 5, .58), ((413, 451), (513, 429), 17, 1.4), ((502, 418), (725, 401), 28, 1.35), ((798, 354), (871, 399), 12, 1.35), ((290, 149), (548, 197), 32, 1.07), ((245, 468), (302, 343), 16, 1.5), ((790, 187), (1001, 183), 34, 1.6), ((282, 305), (282, 148), 25, 1.4), ((65, 30), (850, 76), 85, 1.35)]:
    for j in range(count):
        f = (j + .4) / count
        plant(a[0] + (b[0] - a[0]) * f + rng.uniform(-1.1, 1.1), a[1] + (b[1] - a[1])
              * f + rng.uniform(-1.1, 1.1), size * rng.uniform(.72, 1.16))
for k in range(14):
    a = k * 2 * pi / 14
    plant(832 + 25 * cos(a), 461 + 25 * sin(a), rng.uniform(.39, .64))

furn = collection('11 · Site furnishings')
p = Part()
for u, v in [(553, 547), (599, 531), (642, 521), (695, 515), (744, 511), (782, 547), (784, 591), (781, 641), (774, 694), (763, 744), (453, 859), (703, 580)]:
    x, y = site(u, v)
    p.rod((x, y, 0), (x, y, 7.2), .125, metal, .065)
    for s in [-1, 1]:
        p.rod((x, y, 6.64), (x + s * 1.21, y, 7.46), .067, metal, .043)
        p.box(x + s * 1.24, y, 7.43, .66, .23, .13, metal)
p.object('Twin-arm street lighting', furn)
tail = material('Rear lamp lens', (.49, .015, .012), .25)


def car(name, paint):
    p = Part()
    # Cross-sections follow the bonnet, windscreen, cabin and boot.
    sections = [(-2.03, .76, .76), (-1.79, .87, .9), (-.89, .87, .95),
                (-.31, .70, 1.51), (.73, .70, 1.5), (1.38, .84, .94), (1.98, .81, .87)]
    for i, ((a, wa, ha), (b, wb, hb)) in enumerate(zip(sections, sections[1:])):
        p.solid([(a, -.85, .33), (a, .85, .33), (a, wa, ha), (a, -wa, ha), (b, -.85, .33), (b, .85, .33), (b, wb, hb),
                (b, -wb, hb)], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 4, 7, 3), (1, 2, 6, 5), (3, 7, 6, 2)], glass if i in (2, 4) else paint)
    for s in [-1, 1]:
        p.box(.1, s * .85, .42, 3.3, .05, .42, paint)
        for pts in [[(-.77, .855, .97), (-.28, .715, 1.425), (.10, .715, 1.434), (.10, .862, .97)],
                    [(.19, .862, .97), (.19, .715, 1.434), (.69, .715, 1.43), (1.23, .855, .97)]]:
            p.solid([(x, s * y, z) for x, y, z in pts], [(0, 1, 2, 3)], glass)
        for xx in [.02, .96]:
            p.box(xx, s * .865, .851, .147, .035, .036, metal)
        p.box(1.982, s * .55, .66, .055, .39, .155, tail)
        p.box(-.59, s * .93, 1.06, .24, .19, .12, paint)
    for xx in [-2.02, 1.99]:
        p.box(xx, 0, .50, .075, 1.55, .11, metal)
        p.box(xx * 1.017, 0, .67, .034, .39, .13, white)
    for s in [-1, 1]:
        for xx in (-1.27, 1.28):
            p.rod((xx, s * .77, .37), (xx, s * .92, .37), .325, black, sides=16)
            p.rod((xx, s * .91, .37), (xx, s * .93, .37), .176, metal, sides=14)
        p.box(-2.043, s * .55, .65, .05, .38, .14, white)
    ob = p.object(name, furn)
    mesh = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    return mesh


cars = [car('Parked saloon ' + str(i), material('Automotive enamel ' + str(i), c, .25, .48))
        for i, c in enumerate([(.78, .76, .70), (.36, .39, .40), (.045, .064, .088), (.27, .049, .034)])]
for u, v, a, count in [(615, 526, .25, 16), (701, 512, .12, 16), (777, 632, -1.64, 18)]:
    x, y = site(u, v)
    for k in range(count):
        if rng.random() < .5:
            continue
        off = (k - count / 2 + .5) * 3.05
        ob = bpy.data.objects.new('Parked vehicle', rng.choice(cars))
        furn.objects.link(ob)
        ob.location = (x + cos(a) * off, y + sin(a) * off, .03)
        ob.rotation_euler.z = a + pi / 2
# Independently dated Sentinel-2 crops use the same geographic bounding box.
# Input coordinates are pixel centres on the 100 x 100 north-up reference.
changes = collection('13 · 2026 additions | approximate exterior volumes')
def recent_pixel(u, v):
    longitude = 72.3870 + u * .0096 / 100
    latitude = 34.0658 - v * .0081 / 100
    east = (longitude - 72.3926) * 111320 * cos(math.radians(34.0628))
    north = (latitude - 34.0628) * 110574
    return (599 + east / M, 395 - north / M)

def recent_volume(name, u, v, width, depth, height, angle=0, roof_finish=roof):
    p = Part()
    p.box(0, 0, 0, width, depth, height, brick)
    p.box(0, 0, height, width + .25, depth + .25, .16, roof_finish)
    for side in [-1, 1]:
        p.box(0, side * depth / 2, height + .13, width, .21, .38, plaster)
        p.box(side * width / 2, 0, height + .13, .21, depth, .38, plaster)
    ob = p.object(name, changes, site(*recent_pixel(u, v)), math.radians(angle), True)
    ob['Basis'] = 'Persistent bright roof signature in October and November 2026 Sentinel-2. Outline and height approximate.'
    return ob

recent_volume('Inner loop · elongated light roof', 66.0, 62.4, 54, 11, 3.8, roof_finish=white)
recent_volume('North precinct · rear range', 69.0, 32.1, 67, 12, 6.8)
recent_volume('North precinct · western wing', 64.7, 35.4, 15, 27, 6.8)
recent_volume('North precinct · middle wing', 70.35, 35.7, 16, 28, 6.8)
recent_volume('North precinct · eastern range', 76.0, 35.45, 34, 20, 6.8)
recent_volume('Northeast · light-roof range', 95.0, 35.4, 36, 13, 5.6, roof_finish=white)
recent_volume('Northeast · return', 95.7, 33.2, 12, 23, 5.6, roof_finish=white)
recent_volume('Southeast · south range', 90.3, 94.6, 43, 13, 5.8)
recent_volume('Southeast · return', 88.4, 91.9, 13, 34, 5.8)
for name, trace, width in [
        ('North approach', [(13, 64), (34, 50), (48, 43), (61, 39), (77, 40)], 6),
        ('North precinct access', [(77, 43), (80, 38), (79, 33), (74, 32), (65, 32)], 5),
        ('Eastern precinct access', [(84, 47), (90, 50), (91, 62), (90, 76), (88, 88)], 5)]:
    road = route(name, [recent_pixel(*pt) for pt in trace], width, False)
    changes.objects.link(road)
    roads.objects.unlink(road)
scene['Current comparison'] = 'Copernicus Sentinel-2 L2A, 28 October and 30 November 2026. Newer volumes in collection 13 are inferred from 10 m imagery.'

rig = collection('12 · Views and daylight')


def camera(name, eye, target, lens):
    data = bpy.data.cameras.new(name)
    ob = bpy.data.objects.new(name, data)
    rig.objects.link(ob)
    ob.location = (*site(*eye[:2]), eye[2])
    point = Vector((*site(*target[:2]), target[2]))
    ob.rotation_euler = (point - ob.location).to_track_quat('-Z', 'Y').to_euler()
    data.lens = lens
    data.clip_end = 85000
    return ob


hero = camera('Academic Block II · forecourt', (638, 563, 4.1), (670, 482, 7.0), 33)
aerial = camera('Main campus · aerial', (357, 1090, 394), (624, 695, 1), 28)
gateview = camera('Main entrance · approach', (419, 882, 2.4), (453, 853, 5.25), 32)
camera('Multipurpose Hall · entrance', (748, 540, 3.3), (765, 475, 7.8), 45)
camera('Academic precinct · aerial', (562, 620, 89), (666, 466, 2), 40)
scene.camera = hero
world = bpy.data.worlds.new('Hazy daylight over Anbar')
scene.world = world
world.use_nodes = True
sky = world.node_tree.nodes.new('ShaderNodeTexSky')
sky.sky_type = 'NISHITA'
sky.sun_elevation = .58
sky.sun_rotation = math.radians(222)
sky.air_density = 1.05
sky.dust_density = 1.25
sky.sun_disc = False
world.node_tree.links.new(sky.outputs[0], world.node_tree.nodes['Background'].inputs[0])
world.node_tree.nodes['Background'].inputs['Strength'].default_value = .25
sun = bpy.data.lights.new('Afternoon sun', 'SUN')
sun.energy = 3.0
sun.angle = .025
sun.color = (1, .89, .75)
ob = bpy.data.objects.new('Afternoon sun', sun)
rig.objects.link(ob)
ob.rotation_euler = Vector((.58, .66, -.68)).to_track_quat('-Z', 'Y').to_euler()
scene.render.engine = 'CYCLES'
scene.cycles.samples = 72
scene.cycles.sample_clamp_indirect = 3.
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 4
scene.render.threads_mode = 'FIXED'
scene.render.threads = 2
scene.render.resolution_x = 1500
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 94
scene.view_settings.view_transform = 'AgX'
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        space = area.spaces.active
        space.region_3d.view_perspective = 'CAMERA'
        space.region_3d.view_distance = 80
        space.region_3d.view_location = (*site(672, 488), 6)
        space.region_3d.view_rotation = hero.rotation_euler.to_quaternion()
        space.clip_end = 90000
        space.shading.color_type = 'TEXTURE'
        space.shading.show_shadows = True
        space.overlay.show_overlays = False
bpy.context.preferences.filepaths.save_version = 0
scene.render.filepath = '//renders/Academic Block II.jpg'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / 'University of Swabi.blend'), compress=False)
