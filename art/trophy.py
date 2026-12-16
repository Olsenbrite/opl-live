"""OPL trophy: original gold cup, modelled and rendered from scratch (no assets).
blender -b -P trophy.py -- <out.png> <cup|icon|floor|badge> <height px> <samples>
cup = transparent, icon = same wider, floor = icon plus its mirror floor, badge = flat front view for the silhouette. Then run export.py."""
import bpy, sys, math
import numpy as np
from mathutils import Vector

out, mode, size, samples = sys.argv[sys.argv.index('--') + 1:]
size, samples = int(size), int(samples)
TAU = 2 * math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene


# ---------- geometry ----------
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def spline(pts, n=60):
    """Catmull-Rom through the points (any dimension)."""
    p = np.array(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    seg = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
           for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.vstack(seg + [p[-2:-1]])


def fillet(pts, rad):
    """Polyline with rounded corners, so every edge catches light."""
    p = np.array(pts, float); o = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = a - b, c - b
        r = min(rad, .48 * np.linalg.norm(u), .48 * np.linalg.norm(v))
        s, e = b + u / np.linalg.norm(u) * r, b + v / np.linalg.norm(v) * r
        t = np.linspace(0, 1, 9)[:, None]
        o += list((1 - t)**2 * s + 2 * t * (1 - t) * b + t * t * e)
    return np.array(o + [p[-1]])


def resample(p, n):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, p[:, k]) for k in range(p.shape[1])], 1)


def mesh(name, V, mat, cav=None):
    """Grid of rows x columns (columns wrap round) to a smooth mesh."""
    m, n, _ = V.shape
    i = np.arange(m * n).reshape(m, n); j = np.roll(i, -1, 1)
    q = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(m * n); me.vertices.foreach_set('co', V.reshape(-1).astype('f4'))
    me.loops.add(q.size); me.loops.foreach_set('vertex_index', q.reshape(-1).astype('i4'))
    me.polygons.add(len(q)); me.polygons.foreach_set('loop_start', np.arange(0, q.size, 4, dtype='i4'))
    me.update(calc_edges=True)
    at = me.attributes.new('cav', 'FLOAT', 'POINT')
    at.data.foreach_set('value', (np.zeros(m * n) if cav is None else cav.reshape(-1)).astype('f4'))
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    ob = bpy.data.objects.new(name, me); S.collection.objects.link(ob); me.materials.append(mat)
    return ob


def lathe(name, prof, mat, n=512, rows=300, relief=None):
    """Revolve (r,z); relief(theta, r, z, row share) gives (height along the normal, cavity 0-1)."""
    p = resample(prof, rows)
    t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nr, nz = t[:, 1:2], -t[:, :1]
    th = np.linspace(0, TAU, n, endpoint=False)[None]
    r, z = p[:, :1], p[:, 1:]
    h, c = relief(th, r, z, np.linspace(0, 1, rows)[:, None]) if relief else (0, None)
    R, Z = r + nr * h, z + nz * h
    R, Z = np.broadcast_to(R, (rows, n)), np.broadcast_to(Z, (rows, n))
    if c is not None: c = np.broadcast_to(c, (rows, n))
    return mesh(name, np.stack([R * np.cos(th), R * np.sin(th), Z], -1), mat, c)


def ribbon(name, path, width, thick, twist, mat, n=700):
    """Sweep a keeled blade along a curve. width/thick/twist are key values spread evenly along it."""
    c = resample(spline(path), n); u = np.linspace(0, 1, n)
    key = lambda k: resample(spline([(a / (len(k) - 1), b) for a, b in enumerate(k)]), 400)
    f = lambda k: np.interp(u, *key(k).T)[:, None]
    T = np.gradient(c, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    B = np.array([0, 1, 0]) - T * T[:, 1:2]; B /= np.linalg.norm(B, axis=1)[:, None]
    N = np.cross(T, B); a = f(twist)
    E1, E2 = N * np.cos(a) + B * np.sin(a), B * np.cos(a) - N * np.sin(a)
    k = np.linspace(0, TAU, 96, endpoint=False)[None]
    e = 1.35                                                    # 1 = ellipse, 2 = diamond: a soft keel splits the highlight
    sx = np.sign(np.cos(k)) * np.abs(np.cos(k))**e; sy = np.sign(np.sin(k)) * np.abs(np.sin(k))**e
    W, H = np.maximum(f(width), .002), np.maximum(f(thick), .002)
    V = c[:, None] + (W * sx)[..., None] * E1[:, None] + (H * sy)[..., None] * E2[:, None]
    return mesh(name, V, mat)


# ---------- materials ----------
def material(name, color, rough, metal, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k.replace('_', ' ')].default_value = v
    return m, nt, b


def node(nt, typ, **kw):
    n = nt.nodes.new(typ)
    for k, v in kw.items(): setattr(n, k, v)
    return n


gold, nt, b = material('gold', (1., .675, .255), .09, 1.)
b.inputs['Specular Tint'].default_value = (1., .93, .75, 1)
# polishing marks and handling: roughness varies a little, engraving holds darker rough patina
co = node(nt, 'ShaderNodeTexCoord'); ns = node(nt, 'ShaderNodeTexNoise')
ns.inputs['Scale'].default_value = 2.2; ns.inputs['Detail'].default_value = 8
nt.links.new(co.outputs['Object'], ns.inputs['Vector'])
mr = node(nt, 'ShaderNodeMapRange'); mr.inputs['From Min'].default_value = .35; mr.inputs['From Max'].default_value = .7
mr.inputs['To Min'].default_value = .055; mr.inputs['To Max'].default_value = .15
nt.links.new(ns.outputs['Fac'], mr.inputs['Value'])
at = node(nt, 'ShaderNodeAttribute', attribute_name='cav')
ad = node(nt, 'ShaderNodeMath', operation='MULTIPLY_ADD'); ad.inputs[1].default_value = .28
nt.links.new(at.outputs['Fac'], ad.inputs[0]); nt.links.new(mr.outputs['Result'], ad.inputs[2])
nt.links.new(ad.outputs[0], b.inputs['Roughness'])
mx = node(nt, 'ShaderNodeMix', data_type='RGBA')
mx.inputs['A'].default_value = (1., .675, .255, 1); mx.inputs['B'].default_value = (.34, .15, .035, 1)
nt.links.new(at.outputs['Fac'], mx.inputs['Factor']); nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
n2 = node(nt, 'ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 3.5; n2.inputs['Detail'].default_value = 2
nt.links.new(co.outputs['Object'], n2.inputs['Vector'])
bp = node(nt, 'ShaderNodeBump'); bp.inputs['Strength'].default_value = .035; bp.inputs['Distance'].default_value = .05
nt.links.new(n2.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])

onyx, nt, b = material('onyx', (.004, .005, .008), .07, 0., Coat_Weight=1., Coat_Roughness=.03)
co = node(nt, 'ShaderNodeTexCoord'); w = node(nt, 'ShaderNodeTexWave')
w.inputs['Scale'].default_value = .55; w.inputs['Distortion'].default_value = 9; w.inputs['Detail'].default_value = 6
w.inputs['Detail Scale'].default_value = 1.1
nt.links.new(co.outputs['Object'], w.inputs['Vector'])
cr = node(nt, 'ShaderNodeValToRGB'); e = cr.color_ramp.elements
e[0].position, e[0].color = .985, (.004, .005, .008, 1); e[1].position, e[1].color = 1., (.16, .13, .09, 1)
nt.links.new(w.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])


# ---------- the cup ----------
HEX, B0, B1 = 26, 2.86, 3.24        # hexagon cells round the band, band bottom and top


def hexcells(u, v):
    """Distance to the nearest cell edge of a hexagon tiling with unit cell width (0 edge, .5 centre)."""
    h = math.sqrt(3)
    def local(a, b): return a - np.round(a), b - h * np.round(b / h)
    d = lambda a, b: np.maximum(np.abs(a), np.abs(a) * .5 + np.abs(b) * h / 2)
    return .5 - np.minimum(d(*local(u, v)), d(*local(u - .5, v - h / 2)))


def bowl_relief(th, r, z, s):
    outer = s < .52
    ph = 9 * th + 2.1 * (z - 1.7)                                # 18 swirling lobes
    lobe = np.abs(np.cos(ph))
    top = 2.50 + .22 * lobe**.7
    g = ss(0, .10, top - z) * ss(1.74, 1.95, z)
    h = .060 * g * (lobe - .25)
    cav = g * (1 - ss(0, .16, lobe)) * .8
    cell = hexcells(th / TAU * HEX, (z - (B0 + B1) / 2) * HEX / (TAU * .80))
    inb = ss(B0, B0 + .012, z) * ss(0, .012, B1 - z)
    line = 1 - ss(.035, .085, cell)
    h = h - .020 * inb * line + .006 * inb * ss(.085, .3, cell)
    return h * outer, np.maximum(cav, inb * line) * outer


outer = spline([(.10, 1.70), (.24, 1.745), (.47, 1.92), (.66, 2.20), (.755, 2.55), (.785, 2.9), (.805, 3.2), (.86, 3.5), (.985, 3.80)])
lip = [(1.005, 3.825), (1.012, 3.85), (1.0, 3.873), (.975, 3.878), (.952, 3.865)]
inner = spline([(.935, 3.81), (.815, 3.5), (.76, 3.2), (.74, 2.9), (.70, 2.5), (.55, 2.1), (.3, 1.88), (.001, 1.82)])
lathe('bowl', np.vstack([outer, lip, inner]), gold, 2080, 1100, bowl_relief)


def ring(name, r, z, a, b=None, **kw):
    k = np.linspace(-math.pi, math.pi, 40)
    lathe(name, np.stack([r + a * np.cos(k), z + (b or a) * np.sin(k)], 1), gold, 720, 40, **kw)


ring('band_lo', .795, B0 - .022, .024); ring('band_hi', .822, B1 + .022, .024)
ring('band_lo2', .785, B0 - .066, .011); ring('band_hi2', .832, B1 + .066, .011)


def polygon(n, soft):
    """Relief that turns a round profile into an n-sided nut with softened corners."""
    def f(th, r, z, s):
        a = (th % (TAU / n)) - math.pi / n
        flat = math.cos(math.pi / n) / np.cos(a)
        return r * (np.minimum(flat, soft) - 1), None
    return f


def teeth(n, depth):
    def f(th, r, z, s):
        w = ss(-.35, .35, np.sin(n * th))
        return -depth * (1 - w), (1 - w) * .55
    return f


# stem: flared foot, gear collar, hexagon nut knop
lathe('foot', np.vstack([fillet([(.001, .86), (.60, .86), (.60, .90), (.565, .925)], .012),
                         spline([(.55, .93), (.40, .985), (.245, 1.10), (.155, 1.26), (.125, 1.40)])]), gold, 1440, 500,
      lambda th, r, z, s: (-.028 * (g := ss(.955, 1.0, z) * ss(0, .16, 1.36 - z)) * (1 - np.abs(np.cos(9 * th - 1.6 * z))) * (r / .4)**.5,
                           g * (1 - ss(0, .14, np.abs(np.cos(9 * th - 1.6 * z)))) * .7))
ring('collar1', .13, 1.40, .035, .022)
lathe('nut', fillet([(.12, 1.425), (.20, 1.435), (.245, 1.475), (.245, 1.575), (.20, 1.615), (.12, 1.625)], .02), gold, 720, 160, polygon(6, .975))
ring('collar2', .13, 1.65, .035, .022)
lathe('neck', spline([(.115, 1.64), (.105, 1.68), (.16, 1.725), (.10, 1.76)]), gold, 360, 60)

# plinth: two onyx drums between gold rings, the upper ring cut as a gear
lathe('p1', fillet([(.001, 0), (.86, 0), (.86, .055), (.80, .085), (.5, .085)], .014), gold, 720, 200)
lathe('o1', fillet([(.70, .08), (.775, .08), (.735, .46), (.6, .46)], .012), onyx, 512, 120)
lathe('p2', fillet([(.6, .455), (.775, .455), (.775, .495), (.72, .52), (.5, .52)], .012), gold, 720, 160)
lathe('o2', fillet([(.6, .515), (.665, .515), (.645, .765), (.5, .765)], .012), onyx, 512, 120)
lathe('gear', fillet([(.5, .765), (.685, .765), (.695, .775), (.695, .855), (.685, .865), (.3, .865)], .008), gold, 2160, 200,
      lambda th, r, z, s: tuple(x * (r > .6) for x in teeth(44, .038)(th, r, z, s)))

# handles: two ribbons a side spiral round one another from the nut up to the rim
arc = resample(spline([(.17, 1.50), (.44, 1.55), (.82, 1.80), (1.12, 2.22), (1.27, 2.72), (1.27, 3.20), (1.14, 3.54), (.97, 3.63), (.86, 3.52)]), 200)
u = np.linspace(0, 1, 200)
tan = np.gradient(arc, axis=0); tan /= np.linalg.norm(tan, axis=1)[:, None]
for sgn in (1, -1):
    for k in (0, 1):
        ph = TAU * 1.0 * u + math.pi * k + .6
        rho = .105 * ss(0, .25, u) * ss(0, .22, 1 - u) + .012
        x, z = arc[:, 0] - tan[:, 1] * rho * np.cos(ph), arc[:, 1] + tan[:, 0] * rho * np.cos(ph)
        path = np.stack([sgn * x, sgn * rho * np.sin(ph), z], 1)[::8]
        ribbon(f'ribbon{k}', path, [.045, .075, .105, .115, .11, .085, .05], [.035, .04, .045, .045, .045, .04, .035],
               [sgn * q for q in (0, .3, .6, .9, 1.2, 1.5, 1.8)], gold)
    a = np.linspace(0, math.pi, 60)[:, None]; th = np.linspace(0, TAU, 120, endpoint=False)[None]      # boss over the joint with the bowl
    mesh('boss', np.stack([sgn * .895 + .06 * np.sin(a) * np.cos(th), .085 * np.sin(a) * np.sin(th), 3.545 + .075 * np.cos(a) + 0 * th], -1), gold)


# ---------- studio ----------
def softbox(loc, w, h, power, color=(1, 1, 1), aim=(0, 0, 2.3), edge=.35):
    """Emissive panel with fall-off to its edges: that gradient is what makes metal look photographed."""
    me = bpy.data.meshes.new('box'); me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(); uv.data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1])
    ob = bpy.data.objects.new('box', me); S.collection.objects.link(ob)
    ob.location = loc; ob.scale = (w, h, 1)
    ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    ob.visible_camera = False
    m = bpy.data.materials.new('box'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tc = node(nt, 'ShaderNodeTexCoord'); sp = node(nt, 'ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['UV'], sp.inputs[0])
    fac = None
    for ax in 'XY':
        pp = node(nt, 'ShaderNodeMath', operation='PINGPONG'); pp.inputs[1].default_value = .5; nt.links.new(sp.outputs[ax], pp.inputs[0])
        r = node(nt, 'ShaderNodeMapRange', interpolation_type='SMOOTHERSTEP'); r.inputs['From Max'].default_value = edge
        nt.links.new(pp.outputs[0], r.inputs['Value'])
        if fac: mu = node(nt, 'ShaderNodeMath', operation='MULTIPLY'); nt.links.new(fac, mu.inputs[0]); nt.links.new(r.outputs[0], mu.inputs[1]); fac = mu.outputs[0]
        else: fac = r.outputs[0]
    st = node(nt, 'ShaderNodeMath', operation='MULTIPLY'); st.inputs[1].default_value = power; nt.links.new(fac, st.inputs[0])
    em = node(nt, 'ShaderNodeEmission'); em.inputs['Color'].default_value = (*color, 1); nt.links.new(st.outputs[0], em.inputs['Strength'])
    tr = node(nt, 'ShaderNodeBsdfTransparent'); ads = node(nt, 'ShaderNodeAddShader')     # see-through, so a panel's dim edge never blocks another light
    nt.links.new(em.outputs[0], ads.inputs[0]); nt.links.new(tr.outputs[0], ads.inputs[1])
    o = node(nt, 'ShaderNodeOutputMaterial'); nt.links.new(ads.outputs[0], o.inputs[0]); me.materials.append(m)


# the camera looks down, so upright and flared walls mirror what is BELOW the cup: the panels reach well under z = 0
softbox((-7.5, -6.5, -.5), 8.5, 16, 3.4, (1, .95, .88), edge=.5)  # big key, left
softbox((7.2, -4.6, -.5), 4.4, 16, 3.4, (1, .96, .91), edge=.5)   # narrower fill, right
softbox((-.9, -11, 0), .9, 13, 4, (1, .97, .93), edge=.5)                  # thin strip: the long highlight down the bowl
softbox((-4.2, 4.6, 2.6), 1.2, 8, 12, (.80, .90, 1))              # cool rims from behind
softbox((4.6, 4.2, 2.8), 1.4, 8, 12, (.85, .93, 1))
softbox((0, -1.5, 9.0), 7, 5, 5, (1, .97, .92), (0, 0, 3), .5)    # overhead
softbox((1.5, -5, -7), 11, 6, 1.5, (1, .88, .74), edge=.5)         # warm bounce from the table
S.world = bpy.data.worlds.new('w'); S.world.use_nodes = True
S.world.node_tree.nodes['Background'].inputs[0].default_value = (.034, .033, .036, 1)

cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); S.collection.objects.link(co); S.camera = co
flat = mode == 'badge'
tgt = Vector((0, 0, 2.08)); pos = Vector((0, -16, 2.08 if flat else 4.9))
co.location = pos; co.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24; cam.lens = 24 * (tgt - pos).length / 4.6
if not flat:                                                      # a few degrees off square, as a photographer would
    piv = bpy.data.objects.new('turn', None); S.collection.objects.link(piv)
    for o in list(S.objects):
        if o.type == 'MESH' and o.name.split('.')[0] != 'box': o.parent = piv
    piv.rotation_euler.z = math.radians(-14)

if mode in ('icon', 'floor'): cam.lens *= .93; cam.shift_y = -.02
if mode == 'floor':
    fl, nt, b = material('floor', (.0012, .0016, .0026), .30, 0.)
    me = bpy.data.meshes.new('floor'); me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 60, 0), (-40, 60, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(fl); fo = bpy.data.objects.new('floor', me); S.collection.objects.link(fo)
    fo.visible_glossy = False                                     # keep the low panels in the gold

S.render.engine = 'CYCLES'
pr = bpy.context.preferences.addons['cycles'].preferences
for dev in ('OPTIX', 'CUDA'):
    try: pr.compute_device_type = dev
    except TypeError: continue
    pr.get_devices()
    if any(d.type == dev for d in pr.devices):
        for d in pr.devices: d.use = d.type == dev
        S.cycles.device = 'GPU'; break
S.cycles.samples = samples; S.cycles.use_denoising = True; S.cycles.max_bounces = 14; S.cycles.glossy_bounces = 10
S.cycles.sample_clamp_indirect = 12; S.cycles.blur_glossy = .2
S.render.film_transparent = True
S.render.resolution_y = size; S.render.resolution_x = size if mode != 'cup' else round(size * .72)
S.view_settings.view_transform = 'Khronos PBR Neutral'; S.view_settings.exposure = .55    # keeps gold gold in the highlights, AgX turns it beige
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.image_settings.color_depth = '16'
S.render.filepath = out
bpy.ops.render.render(write_still=True)
