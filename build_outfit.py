"""Outfit module: funnel-neck oversized pullover, sleeves, pocket, emblem, drawstrings,
pleated skirt, thigh-high socks, chunky sneakers, neck headphones, halo."""
import bpy, math
import numpy as np
from mathutils import Vector
from noema_lib import *
from noema_materials import *
import build_body as B

def make_outfit_materials():
    return {
        'hoodie': toon('M_Pullover', C['hoodie'], C['hoodie_shade'], rim=0.22, band=0.40),
        'sleeve': stripe_mat('M_Sleeve', C['hoodie'], C['hoodie_shade'], C['rib'], 0.885, 1.01),
        'rib': rib_mat(),
        'skirt': stripe_mat('M_Skirt', C['skirt'], C['skirt_shade'], C['accent'], 0.905, 0.94),
        'sock': stripe_mat('M_Sock', C['sock'], C['sock_shade'], C['sock_band'], 0.025, 0.07),
        'shoe': toon('M_ShoeUpper', C['shoe'], C['shoe_shade'], rim=0.2, band=0.40),
        'sole': toon('M_Midsole', C['sole'], srgb('#B9B5C9'), rim=0.1, band=0.40),
        'outsole': toon('M_Outsole', C['navy'], srgb('#171A36'), rim=0.1),
        'navy': toon('M_Navy', C['navy'], srgb('#171A36'), rim=0.15),
        'accent': toon('M_Accent', C['accent'], C['accent_shade'], rim=0.3),
        'accent_glow': flat('M_AccentGlow', C['accent'], 2.2),
        'metal': toon('M_Metal', C['metal'], srgb('#8B90A3'), rim=0.4, spec=0.5),
        'phones': toon('M_Headphones', srgb('#FAFAFC'), srgb('#BFC3D6'), rim=0.3, spec=0.35),
        'halo': flat('M_Halo', C['halo'], 3.0), 'emblem': flat('M_Emblem', C['accent'], 1.2),
    }

def rib_mat():
    def fn(nt):
        N = nt.nodes; L = nt.links
        uv = N.new('ShaderNodeUVMap'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs[0], sep.inputs[0])
        mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 140.0
        L.new(sep.outputs[0], mul.inputs[0])
        sn = N.new('ShaderNodeMath'); sn.operation = 'SINE'; L.new(mul.outputs[0], sn.inputs[0])
        gt = N.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.6
        L.new(sn.outputs[0], gt.inputs[0])
        m1 = N.new('ShaderNodeMix'); m1.data_type = 'RGBA'; L.new(gt.outputs[0], m1.inputs['Factor'])
        m1.inputs['A'].default_value = C['rib']; m1.inputs['B'].default_value = srgb('#D5CBB8')
        m2 = N.new('ShaderNodeMix'); m2.data_type = 'RGBA'; L.new(gt.outputs[0], m2.inputs['Factor'])
        m2.inputs['A'].default_value = C['hoodie_shade']; m2.inputs['B'].default_value = srgb('#B2A895')
        return m1.outputs['Result'], m2.outputs['Result']
    return toon('M_Rib', C['rib'], C['hoodie_shade'], color_node_fn=fn, rim=0.2)

def solidify(ob, t=0.004, off=-1.0):
    s = ob.modifiers.new('Thickness', 'SOLIDIFY'); s.thickness = t; s.offset = off; s.use_even_offset = False; s.use_quality_normals = True
    return s

# ------------------------------------------------------------------ pullover
PULL_KEYS = {  # z : rx, ryF, ryB, n
    1.342: (0.064, 0.061, 0.064, 2.0), 1.330: (0.068, 0.063, 0.066, 2.0), 1.318: (0.090, 0.070, 0.070, 2.2),
    1.298: (0.146, 0.082, 0.076, 2.6), 1.265: (0.166, 0.100, 0.088, 2.5), 1.22: (0.163, 0.111, 0.090, 2.4),
    1.17: (0.157, 0.115, 0.090, 2.3), 1.10: (0.152, 0.108, 0.091, 2.3), 1.02: (0.155, 0.104, 0.093, 2.3),
    0.96: (0.163, 0.108, 0.101, 2.3), 0.935: (0.166, 0.110, 0.105, 2.3)}

def pull_section(z):
    ks = sorted(PULL_KEYS)
    return [float(smooth_interp([(k, PULL_KEYS[k][i]) for k in ks], z)) for i in range(4)]

def fold(th, z):
    w = float(np.clip((1.12 - z)/0.12, 0, 1))
    return 1 + w*(0.016*math.sin(9*th + 0.7) + 0.008*math.sin(14*th + 2.1))

def build_pullover(cn, M, ol):
    zs = np.linspace(1.342, 0.935, 52)
    path = np.stack([np.zeros_like(zs), np.zeros_like(zs) + 0.004, zs], 1)
    def ring(t, th):
        z = 1.342 + (0.935 - 1.342)*t
        rx, ryf, ryb, n = pull_section(z)
        a, b = superellipse(th, rx, ryf if math.sin(th) > 0 else ryb, n)
        f = fold(th, z)
        return a*f, b*f
    body = loft('Pullover_Body', path, ring, cn, segs=96, cap_start=False, cap_end=False, subsurf=1)
    body.data.materials.append(M['hoodie']); solidify(body, 0.004); add_outline(body, ol, 0.0018)
    # ribbed hem band
    zs2 = np.linspace(0.945, 0.905, 6)
    p2 = np.stack([np.zeros_like(zs2), np.zeros_like(zs2) + 0.004, zs2], 1)
    def ring2(t, th):
        rx, ryf, ryb, n = pull_section(0.935)
        k = 1.006 - 0.05*t**2
        a, b = superellipse(th, rx*k, (ryf if math.sin(th) > 0 else ryb)*k, n)
        return a, b
    hem = loft('Pullover_HemRib', p2, ring2, cn, segs=96, cap_start=False, cap_end=False, subsurf=1)
    hem.data.materials.append(M['rib']); solidify(hem, 0.005); add_outline(hem, ol, 0.0018)
    # funnel collar rib band (top)
    zs3 = np.linspace(1.348, 1.312, 6)
    p3 = np.stack([np.zeros_like(zs3), np.zeros_like(zs3) + 0.004, zs3], 1)
    def ring3(t, th):
        r = 0.067 + 0.003*math.sin(math.pi*t)
        return r*math.cos(th), r*math.sin(th)*0.97
    collar = loft('Pullover_CollarRib', p3, ring3, cn, segs=64, cap_start=False, cap_end=False, subsurf=1)
    collar.data.materials.append(M['rib']); solidify(collar, 0.004); add_outline(collar, ol, 0.0016)
    return [body, hem, collar]

def sleeve_path(sx):
    arm = B.arm_path(sx)
    w = arm[-1]; tdir = (arm[-1] - arm[-3]); tdir /= np.linalg.norm(tdir)
    pts = [arm[3]] + [arm[i] for i in range(6, len(arm), 4)] + [w, w + tdir*0.032]
    return catmull(pts, 44)

def build_sleeves(cn, M, ol):
    obs = []
    for sx in (1, -1):
        P = sleeve_path(sx)
        def ring(t, th):
            r = float(smooth_interp([(0, 0.066), (0.12, 0.064), (0.38, 0.059), (0.55, 0.056), (0.74, 0.060),
                                     (0.84, 0.057), (0.885, 0.041), (0.94, 0.0385), (1, 0.0375)], t))
            # bunching wrinkles above the cuff and at the elbow crease
            bunch = 0.0035*math.sin(t*70)*math.sin(3*th + 1.0)*float(np.clip((t-0.58)/0.1, 0, 1)*np.clip((0.87-t)/0.05, 0, 1))
            elbow = -0.004*math.exp(-((t-0.52)/0.04)**2)*max(0, -math.sin(th))
            r = r + bunch + elbow
            return r*math.cos(th), r*math.sin(th)
        ob = loft('Sleeve_' + ('L' if sx > 0 else 'R'), P, ring, cn, segs=48, u_hint=(sx, 0, 0),
                  cap_start=False, cap_end=False, subsurf=1)
        ob.data.materials.append(M['sleeve']); solidify(ob, 0.004); add_outline(ob, ol, 0.0016)
        obs.append(ob)
    return obs

def build_pocket_emblem_strings(body, cn, M, ol):
    obs = []
    pj = Projector(bvh_of(body))
    # kangaroo pocket: trapezoid with rounded corners
    outline = catmull([(-0.090, 0.955), (-0.068, 1.045), (-0.040, 1.058), (0.040, 1.058), (0.068, 1.045), (0.090, 0.955),
                       (0.0, 0.952), (-0.090, 0.955)], 64)[:-1]
    pk = pj.fill('Pullover_Pocket', outline, cn, 0.0045, rings=6, mat=M['hoodie'], center=(0, 1.0))
    solidify(pk, 0.003); add_outline(pk, ol, 0.0014); obs.append(pk)
    for sx in (1, -1):  # pocket opening seams
        obs.append(pj.strip('Pocket_Seam_' + ('L' if sx > 0 else 'R'), [(sx*0.090, 0.957), (sx*0.072, 1.02), (sx*0.062, 1.047)],
                            [0.0016, 0.0016, 0.0016], cn, 0.0085, flat('M_Seam_%d' % sx, C['hoodie_shade']), n=16))
    # original emblem: three linked nodes around a core ("neural triad") on the chest
    E = []
    cx, cz, R = 0.0, 1.215, 0.022
    ring_pts = [(cx + R*math.cos(a), cz + R*math.sin(a)) for a in np.linspace(0, 2*math.pi, 41)]
    E.append(pj.strip('Emblem_Ring', ring_pts, [0.0022]*41, cn, 0.0022, M['emblem'], n=80))
    nodes = [(cx + R*0.62*math.cos(a), cz + R*0.62*math.sin(a)) for a in (math.pi/2, math.pi/2 + 2.094, math.pi/2 + 4.189)]
    for i, (x, z) in enumerate(nodes):
        E.append(pj.strip('Emblem_Link%d' % i, [(cx, cz), (x, z)], [0.0016, 0.0016], cn, 0.0024, M['emblem'], n=6))
        E.append(pj.strip('Emblem_Edge%d' % i, [nodes[i], nodes[(i+1) % 3]], [0.0010, 0.0010], cn, 0.0023, M['emblem'], n=6))
        E.append(pj.fill('Emblem_Node%d' % i, B.ellipse(x, z, 0.0042, 0.0042, 24), cn, 0.0028, rings=2, mat=M['emblem']))
    E.append(pj.fill('Emblem_Core', B.ellipse(cx, cz, 0.0050, 0.0050, 24), cn, 0.0028, rings=2, mat=M['emblem']))
    obs += E
    # drawstrings exit eyelets under the collar rib and hang on the chest
    for sx in (1, -1):
        s = 'L' if sx > 0 else 'R'
        obs.append(pj.strip('Eyelet_' + s, [(sx*0.024 + 0.0045*math.cos(a), 1.300 + 0.0045*math.sin(a)) for a in np.linspace(0, 2*math.pi, 17)],
                            [0.0018]*17, cn, 0.0015, M['metal'], n=32))
        cps = [(sx*0.024, 1.300), (sx*0.027, 1.275), (sx*0.031, 1.240), (sx*0.033, 1.205), (sx*0.034, 1.182)]
        pts3 = [pj.hit(x, z, 0.0035 + 0.0006*k) for k, (x, z) in enumerate(cps)]
        P = catmull([tuple(p) for p in pts3], 24)
        cord = loft('Drawstring_' + s, P, lambda t, th: (0.0024*math.cos(th), 0.0024*math.sin(th)), cn, segs=12, subsurf=1)
        cord.data.materials.append(M['accent']); add_outline(cord, ol, 0.0008); obs.append(cord)
        d = (P[-1] - P[-2]); d /= np.linalg.norm(d)
        AP = np.array([P[-1] - d*0.002, P[-1] + d*0.014])
        ag = loft('Aglet_' + s, catmull(AP, 6), lambda t, th: (0.0030*math.cos(th), 0.0030*math.sin(th)), cn, segs=12, subsurf=1)
        ag.data.materials.append(M['metal']); add_outline(ag, ol, 0.0008); obs.append(ag)
    return obs

# ------------------------------------------------------------------ skirt
def build_skirt(cn, M, ol):
    zs = np.linspace(1.005, 0.690, 44)
    path = np.stack([np.zeros_like(zs), np.zeros_like(zs) + 0.004, zs], 1)
    NP = 28
    def ring(t, th):
        z = 1.005 + (0.690 - 1.005)*t
        if z > 0.90:
            rx, ryf, ryb, n = B.torso_section(z)
            rx += 0.011; ryf += 0.011; ryb += 0.011
        else:
            rx0, ryf0, ryb0, n = B.torso_section(0.90)
            k = (0.90 - z)/0.21
            rx = rx0 + 0.011 + 0.050*k; ryf = ryf0 + 0.011 + 0.050*k; ryb = ryb0 + 0.011 + 0.056*k; n = 2.3
        a, b = superellipse(th, rx, ryf if math.sin(th) > 0 else ryb, n)
        amp = 0.065*float(np.clip((0.905 - z)/0.12, 0, 1))**0.8
        u = (th*NP/(2*math.pi)) % 1.0
        saw = u**1.6           # knife pleat: slow rise, sharp fold back
        f = 1 + amp*saw
        return a*f, b*f
    ob = loft('Skirt_Pleated', path, ring, cn, segs=NP*10, cap_start=False, cap_end=False, subsurf=1)
    ob.data.materials.append(M['skirt']); solidify(ob, 0.0035); add_outline(ob, ol, 0.0016)
    return [ob]

# ------------------------------------------------------------------ socks & shoes
def build_socks(cn, M, ol):
    obs = []
    for sx in (1, -1):
        P = B.leg_path(sx); N = len(P)
        ts = np.linspace(0, 1, N)
        sel = [i for i in range(N) if P[i][2] < 0.565]
        t0 = ts[sel[0]]; Ps = P[sel]
        def ring(t, th, t0=t0):
            tt = t0 + (1 - t0)*t
            rx, ryf, ryb = B.leg_radius(tt)
            g = 0.0026 + 0.0018*math.exp(-(t/0.03)**2)    # slight cuff roll at the top
            return (rx + g)*math.cos(th), ((ryf if math.sin(th) > 0 else ryb) + g)*math.sin(th)
        ob = loft('Sock_' + ('L' if sx > 0 else 'R'), Ps, ring, cn, segs=40, cap_start=False, cap_end=True, subsurf=1)
        ob.data.materials.append(M['sock']); solidify(ob, 0.002); add_outline(ob, ol, 0.0014); obs.append(ob)
    return obs

def build_shoes(cn, M, ol):
    obs = []
    for sx in (1, -1):
        s = 'L' if sx > 0 else 'R'
        yaw = sx*math.radians(7)
        def place(p):
            x, y, z = p
            return (sx*0.066 + x*math.cos(yaw) - y*math.sin(yaw), 0.012 + x*math.sin(yaw) + y*math.cos(yaw), z)
        base = [place((0, y, 0.032)) for y in np.linspace(0.062, -0.180, 40)]
        def rnd(t):  # rounded heel & toe
            return math.sqrt(max(0, 1 - ((0.5 - t)/0.5)**12))**0.6
        def upper(t, th):
            w = float(smooth_interp([(0, 0.038), (0.25, 0.043), (0.62, 0.050), (0.85, 0.046), (1, 0.036)], t))*rnd(t)
            h = float(smooth_interp([(0, 0.082), (0.22, 0.084), (0.45, 0.068), (0.7, 0.045), (1, 0.030)], t))*max(rnd(t), 0.35)
            c, sn = math.cos(th), math.sin(th)
            a = w*np.sign(c)*abs(c)**(2/2.8)
            b = h*np.sign(sn)*abs(sn)**(2/2.2) if sn > 0 else 0.004*sn
            return a, b
        up = loft('Shoe_Upper_' + s, base, upper, cn, segs=48, u_hint=(1, 0, 0), subsurf=1)
        up.data.materials.append(M['shoe']); add_outline(up, ol, 0.0015); obs.append(up)
        def mid(t, th):
            w = (float(smooth_interp([(0, 0.038), (0.25, 0.043), (0.62, 0.050), (0.85, 0.046), (1, 0.036)], t)) + 0.006)*max(rnd(t), 0.05)
            c, sn = math.cos(th), math.sin(th)
            a = w*np.sign(c)*abs(c)**(2/4.5)
            b = (0.008 if sn > 0 else 0.020)*np.sign(sn)*abs(sn)**(2/4.5) - 0.004
            return a, b
        ms = loft('Shoe_Midsole_' + s, base, mid, cn, segs=48, u_hint=(1, 0, 0), subsurf=1)
        ms.data.materials.append(M['sole']); add_outline(ms, ol, 0.0015); obs.append(ms)
        def outs(t, th):
            w = (float(smooth_interp([(0, 0.038), (0.25, 0.043), (0.62, 0.050), (0.85, 0.046), (1, 0.036)], t)) + 0.0065)*max(rnd(t), 0.05)
            c, sn = math.cos(th), math.sin(th)
            a = w*np.sign(c)*abs(c)**(2/5)
            b = 0.0055*np.sign(sn)*abs(sn)**(2/5) - 0.0265
            return a, b
        os_ = loft('Shoe_Outsole_' + s, base, outs, cn, segs=48, u_hint=(1, 0, 0), subsurf=1)
        os_.data.materials.append(M['outsole']); add_outline(os_, ol, 0.0015); obs.append(os_)
        # ankle collar padding
        ank = np.array(place((0, 0.012, 0.0)))
        cp = [(ank[0] + 0.038*math.cos(a), ank[1] + 0.036*math.sin(a), 0.104 + 0.010*math.sin(a)) for a in np.linspace(0, 2*math.pi, 33)]
        cring = loft('Shoe_Collar_' + s, catmull(cp, 64), lambda t, th: (0.0075*math.cos(th), 0.0085*math.sin(th)), cn, segs=14,
                     u_hint=(0, 0, 1), cap_start=False, cap_end=False, subsurf=1)
        cring.data.materials.append(M['navy']); add_outline(cring, ol, 0.0012); obs.append(cring)
        # laces + side accent projected on the upper
        pjt = Projector(bvh_of(up), 'top')
        for k, yy in enumerate(np.linspace(-0.035, -0.095, 4)):
            a = [place((-0.020, yy, 0))[:2], place((0.020, yy - 0.004, 0))[:2]]
            obs.append(pjt.strip('Lace%d_%s' % (k, s), a, [0.0042, 0.0042], cn, 0.0025, M['accent'], n=8))
        pjs = Projector(bvh_of(up), 'side+' if sx > 0 else 'side-')
        o = place((0, 0, 0))[1]
        acc = [(o + 0.045, 0.050), (o + 0.005, 0.062), (o - 0.030, 0.048), (o - 0.070, 0.056)]
        obs.append(pjs.strip('Shoe_Accent_' + s, acc, [0.004, 0.006, 0.006, 0.0015], cn, 0.0015, M['accent'], n=24))
    return obs

# ------------------------------------------------------------------ headphones & halo
def build_headphones(collide, cn, M, ol):
    obs = []
    bvh = bvh_of(collide, solid_only=True)
    def clearance(points):
        worst = 1.0
        for p in points:
            loc, nrm, i, d = bvh.find_nearest(Vector(p))
            sd = (Vector(p) - loc).dot(nrm)
            worst = min(worst, sd)
        return worst
    cz = 1.338
    # lift the whole set until it rests on (not in) the collar/shoulders
    for _ in range(40):
        cup_pts = [(sx*(0.080 + dx), -0.012 + 0.030*math.cos(a), cz + 0.030*math.sin(a)) for sx in (1, -1) for dx in (0, 0.028) for a in np.linspace(0, 2*math.pi, 16)]
        cush = [(sx*(0.078 + 0.0065*math.cos(b)), -0.012 + (0.024 + 0.0065*math.sin(b))*math.cos(a), cz + (0.024 + 0.0065*math.sin(b))*math.sin(a))
                for sx in (1, -1) for a in np.linspace(0, 2*math.pi, 16) for b in np.linspace(0, 2*math.pi, 8)]
        if clearance(cup_pts + cush) > 0.0015: break
        cz += 0.002
    for sx in (1, -1):
        s = 'L' if sx > 0 else 'R'
        P = np.array([(sx*0.080, -0.012, cz), (sx*0.108, -0.012, cz)])
        def cup(t, th):
            r = 0.030*(1 - 0.10*(abs(2*t - 1))**4)
            return r*math.cos(th), r*math.sin(th)
        c = loft('Headphone_Cup_' + s, catmull(P, 10), cup, cn, segs=40, u_hint=(0, 0, 1), subsurf=2)
        c.data.materials.append(M['phones']); add_outline(c, ol, 0.0014); obs.append(c)
        cushion = [(sx*0.078, -0.012 + 0.024*math.cos(a), cz + 0.024*math.sin(a)) for a in np.linspace(0, 2*math.pi, 33)]
        cu = loft('Headphone_Cushion_' + s, catmull(cushion, 64), lambda t, th: (0.0065*math.cos(th), 0.0065*math.sin(th)), cn,
                  segs=14, u_hint=(1, 0, 0), cap_start=False, cap_end=False, subsurf=1)
        cu.data.materials.append(M['navy']); add_outline(cu, ol, 0.001); obs.append(cu)
        glow = [(sx*0.1095, -0.012 + 0.019*math.cos(a), cz + 0.019*math.sin(a)) for a in np.linspace(0, 2*math.pi, 33)]
        g = loft('Headphone_GlowRing_' + s, catmull(glow, 64), lambda t, th: (0.0022*math.cos(th), 0.0022*math.sin(th)), cn,
                 segs=10, u_hint=(1, 0, 0), cap_start=False, cap_end=False, subsurf=1)
        g.data.materials.append(M['accent_glow']); obs.append(g)
        # yoke from cup to band
        yk = catmull([(sx*0.094, -0.012, cz + 0.030), (sx*0.098, 0.004, cz + 0.036), (sx*0.096, 0.030, cz + 0.030)], 12)
        y = loft('Headphone_Yoke_' + s, yk, lambda t, th: (0.004*math.cos(th), 0.006*math.sin(th)), cn, segs=12, subsurf=1)
        y.data.materials.append(M['metal']); add_outline(y, ol, 0.001); obs.append(y)
    band = [(0.098*math.sin(a), 0.012 + 0.080*math.cos(a), cz + 0.020 + 0.008*math.cos(a)) for a in np.linspace(-1.25, 1.25, 25)]
    bd = loft('Headphone_Band', catmull(band, 60), lambda t, th: superellipse(th, 0.0065, 0.011, 3.0), cn, segs=20,
              u_hint=(0, 0, 1), subsurf=1)
    bd.data.materials.append(M['phones']); add_outline(bd, ol, 0.0014); obs.append(bd)
    return obs

def build_halo(cn, M):
    obs = []
    C0 = np.array([0.0, 0.175, 1.585]); R = 0.128; tilt = math.radians(-14)
    def onring(a, r=R):
        x, z = r*math.cos(a), r*math.sin(a)
        return C0 + np.array([x, -z*math.sin(tilt)*0 + 0, 0]) + np.array([0, z*math.sin(tilt), z*math.cos(tilt)])
    pts = [onring(a) for a in np.linspace(0, 2*math.pi, 65)]
    ring = loft('Halo_Ring', catmull(pts, 128), lambda t, th: (0.0032*math.cos(th), 0.0032*math.sin(th)), cn, segs=12,
                u_hint=(0, 1, 0), cap_start=False, cap_end=False, subsurf=1)
    ring.data.materials.append(M['halo']); obs.append(ring)
    K = 7
    angs = [math.pi/2 + 2*math.pi*k/K for k in range(K)]
    for k, a in enumerate(angs):
        p = onring(a)
        nd = loft('Halo_Node%d' % k, np.array([p + [0, 0, 0.0095], p, p - [0, 0, 0.0095]]),
                  lambda t, th: (0.0095*math.sin(math.pi*t)*math.cos(th), 0.0095*math.sin(math.pi*t)*math.sin(th)), cn, segs=20, subsurf=2)
        nd.data.materials.append(M['halo']); obs.append(nd)
    inner = [onring(a, R*0.80) for a in np.linspace(0, 2*math.pi, 65)]
    ir = loft('Halo_InnerRing', catmull(inner, 128), lambda t, th: (0.0012*math.cos(th), 0.0012*math.sin(th)), cn, segs=8,
              u_hint=(0, 1, 0), cap_start=False, cap_end=False, subsurf=1)
    ir.data.materials.append(M['halo']); obs.append(ir)
    for k in range(K):  # short synapse spokes linking each outer node to the inner ring
        p, q = onring(angs[k], R*0.93), onring(angs[k], R*0.80)
        ch = loft('Halo_Spoke%d' % k, catmull([p, (p+q)/2, q], 8), lambda t, th: (0.0012*math.cos(th), 0.0012*math.sin(th)), cn,
                  segs=8, subsurf=0, cap_start=False, cap_end=False)
        ch.data.materials.append(M['halo']); obs.append(ch)
    return obs
