"""Body module: head, ears, neck, torso, arms, hands, legs + projected anime face."""
import bpy, math
import numpy as np
from mathutils import Vector
from noema_lib import *
from noema_materials import *

HEAD_C = np.array([0.0, 0.0, 1.49])
CROWN, CHIN = 1.607, 1.362

def head_profile(z):
    """Return rx, ry_front, ry_back, point_k for a head cross-section at height z."""
    if z >= 1.49:
        f = math.sqrt(max(0.0, 1 - ((z - 1.49) / (CROWN - 1.49))**2))
        return 0.099*f, 0.104*f, 0.113*f, 0.0
    keys_z = [1.362, 1.366, 1.375, 1.39, 1.41, 1.43, 1.46, 1.49]
    rx  = [0.004, 0.017, 0.033, 0.055, 0.076, 0.089, 0.097, 0.099]
    ryf = [0.064, 0.068, 0.073, 0.080, 0.090, 0.097, 0.102, 0.104]
    ryb = [0.004, 0.020, 0.036, 0.058, 0.080, 0.096, 0.108, 0.113]
    pk  = [0.55, 0.55, 0.50, 0.42, 0.28, 0.14, 0.04, 0.0]
    kz = list(zip(keys_z, rx)); r = float(smooth_interp(kz, z))
    return (r, float(smooth_interp(list(zip(keys_z, ryf)), z)),
            float(smooth_interp(list(zip(keys_z, ryb)), z)), float(smooth_interp(list(zip(keys_z, pk)), z)))

def build_head(cn, mats):
    # ring heights: angular spacing over the cranium, linear over the face
    phis = np.linspace(0.06, math.pi/2, 26)
    zs = list(1.49 + (CROWN - 1.49)*np.cos(phis))
    zs += list(np.linspace(1.49, CHIN, 30)[1:])
    zs = np.array(zs)
    path = np.stack([np.zeros_like(zs), np.zeros_like(zs), zs], 1)
    def ring(t, th, _zs=zs):
        z = float(np.interp(t, np.linspace(0, 1, len(_zs)), _zs))
        rx, ryf, ryb, k = head_profile(z)
        c, s = math.cos(th), math.sin(th)
        if s > 0:   # front half: V-taper toward chin, slightly flattened brow/eye plane
            a = rx*c*(1 - k*s**1.3)
            b = ryf*np.sign(s)*abs(s)**(2/2.25)
        else:
            a = rx*c; b = ryb*s
        # gentle cheek fullness below the eyes
        if 1.40 < z < 1.46 and s > 0:
            a += 0.0035*math.exp(-((z-1.43)/0.018)**2)*abs(c)*s
        return a, b
    ob = loft('Head', path, ring, cn, segs=72, cap_start=True, cap_end=True, subsurf=2)
    ob.data.materials.append(mats['skin'])
    apply_modifiers(ob)
    face_normals(ob)
    return ob

def face_normals(ob, c=(0.0, 0.012, 1.475), r=(0.100, 0.112, 0.128)):
    """Anime face-shading trick: replace the shading normals of the face with those of a smooth
    ellipsoid so the cel terminator draws one clean shape instead of tracing the jaw/cheek ridges."""
    me = ob.data
    c = np.array(c); r = np.array(r)
    lnorms = []
    for loop in me.loops:
        p = np.array(me.vertices[loop.vertex_index].co)
        n = (p - c)/r**2; n /= np.linalg.norm(n)
        lnorms.append(tuple(n))
    me.normals_split_custom_set(lnorms)

def build_ears(cn, mats):
    obs = []
    for sx in (1, -1):
        base = np.array([0.093*sx, 0.012, 1.462])
        path = catmull([base + [0.0, 0, 0.022], base + [0.007*sx, 0.004, 0.006], base + [0.006*sx, 0.006, -0.012], base + [0.002*sx, 0.004, -0.022]], 12)
        prof = lambda t, th: (0.0045*math.cos(th), (0.014 - 0.006*abs(t-0.4))*math.sin(th))
        ob = loft('Ear_' + ('L' if sx > 0 else 'R'), path, prof, cn, segs=20, u_hint=(sx, 0, 0), subsurf=1)
        ob.data.materials.append(mats['skin']); obs.append(ob)
    return obs

def build_neck(cn, mats):
    path = catmull([(0, 0.014, 1.43), (0, 0.012, 1.36), (0, 0.008, 1.30), (0, 0.004, 1.255)], 16)
    def ring(t, th):
        rx = float(smooth_interp([(0, 0.040), (0.55, 0.039), (0.8, 0.046), (1, 0.062)], t))
        ry = float(smooth_interp([(0, 0.040), (0.55, 0.038), (0.8, 0.042), (1, 0.050)], t))
        return rx*math.cos(th), ry*math.sin(th)
    ob = loft('Neck', path, ring, cn, segs=40, subsurf=2)
    ob.data.materials.append(mats['skin']); return ob

TORSO_KEYS = {  # z : rx, ry_front, ry_back, superellipse n
    1.335: (0.050, 0.044, 0.046, 2.0), 1.305: (0.135, 0.062, 0.058, 2.6), 1.27: (0.158, 0.080, 0.068, 2.5),
    1.22: (0.150, 0.090, 0.068, 2.3), 1.17: (0.136, 0.092, 0.066, 2.2), 1.12: (0.120, 0.078, 0.064, 2.2),
    1.06: (0.106, 0.066, 0.060, 2.2), 1.01: (0.110, 0.066, 0.064, 2.2), 0.95: (0.135, 0.072, 0.076, 2.3),
    0.89: (0.150, 0.078, 0.086, 2.4), 0.84: (0.146, 0.074, 0.082, 2.4), 0.80: (0.120, 0.060, 0.066, 2.2),
    0.775: (0.06, 0.04, 0.04, 2.0)}

def torso_section(z):
    ks = sorted(TORSO_KEYS)
    vals = [float(smooth_interp([(k, TORSO_KEYS[k][i]) for k in ks], z)) for i in range(4)]
    return vals

def build_torso(cn, mats):
    zs = np.linspace(1.335, 0.775, 46)
    path = np.stack([np.zeros_like(zs), np.zeros_like(zs) + 0.004, zs], 1)
    def ring(t, th):
        z = 1.335 + (0.775 - 1.335)*t
        rx, ryf, ryb, n = torso_section(z)
        a, b = superellipse(th, rx, ryf if math.sin(th) > 0 else ryb, n)
        # modest bust volume on the front at chest height
        bust = 0.012*math.exp(-((z-1.19)/0.035)**2)
        if math.sin(th) > 0:
            for sx in (1, -1):
                b += bust*math.exp(-((a - sx*0.055)/0.035)**2)
        return a, b
    ob = loft('Torso', path, ring, cn, segs=64, subsurf=1)
    ob.data.materials.append(mats['skin']); return ob

def arm_path(sx):
    pts = [(0.105, 0.004, 1.292), (0.160, 0.006, 1.282), (0.198, 0.012, 1.17), (0.228, 0.022, 1.035),
           (0.255, 0.012, 0.92), (0.281, -0.006, 0.805)]
    return catmull([(sx*x, y, z) for x, y, z in pts], 40)

def arm_radius(t):
    rx = float(smooth_interp([(0, 0.055), (0.12, 0.047), (0.35, 0.039), (0.55, 0.031), (0.68, 0.035), (1, 0.025)], t))
    ry = float(smooth_interp([(0, 0.055), (0.12, 0.046), (0.35, 0.037), (0.55, 0.031), (0.68, 0.032), (1, 0.020)], t))
    return rx, ry

def build_arms(cn, mats):
    obs = []
    for sx in (1, -1):
        P = arm_path(sx)
        ring = lambda t, th: (arm_radius(t)[1]*math.cos(th), arm_radius(t)[0]*math.sin(th))
        ob = loft('Arm_' + ('L' if sx > 0 else 'R'), P, ring, cn, segs=36, u_hint=(sx, 0, 0), subsurf=1)
        ob.data.materials.append(mats['skin']); obs.append(ob)
    return obs

def build_hands(cn, mats):
    """Relaxed hands, palms facing the thighs, fingers gently curled; partly hidden by sweater cuffs."""
    obs = []
    for sx in (1, -1):
        w = np.array([sx*0.281, -0.006, 0.805])
        palm_path = catmull([w + [0, 0, 0.01], w, w + [sx*0.006, -0.004, -0.035], w + [sx*0.008, -0.006, -0.062]], 14)
        def palm(t, th):
            half_w = float(smooth_interp([(0, 0.020), (0.3, 0.021), (0.75, 0.024), (1, 0.021)], t))
            half_t = float(smooth_interp([(0, 0.014), (0.5, 0.012), (1, 0.009)], t))
            return superellipse(th, half_t, half_w, 2.6)
        pob = loft('Palm_' + ('L' if sx > 0 else 'R'), palm_path, palm, cn, segs=32, u_hint=(sx, 0, 0), subsurf=1)
        pob.data.materials.append(mats['skin']); parts = [pob]
        knuck_z = w[2] - 0.058
        for i, (dy, ln) in enumerate([(-0.016, 0.040), (-0.005, 0.045), (0.006, 0.043), (0.016, 0.035)]):
            k = np.array([w[0] + sx*0.008, w[1] - 0.006 + dy, knuck_z])
            curl = 0.010 + 0.002*i
            fp = catmull([k + [0, 0, 0.006], k, k + [-sx*0.002, -0.001, -ln*0.5], k + [-sx*curl, -0.002, -ln*0.85], k + [-sx*(curl+0.008), -0.002, -ln]], 14)
            r0 = 0.0072 - 0.0007*abs(i-1.5)
            fring = lambda t, th, r0=r0: ((r0*(1-0.35*t))*0.9*math.cos(th), (r0*(1-0.35*t))*math.sin(th))
            f = loft('Finger%d_%s' % (i, 'L' if sx > 0 else 'R'), fp, fring, cn, segs=16, u_hint=(sx, 0, 0), subsurf=1)
            f.data.materials.append(mats['skin']); parts.append(f)
        tb = np.array([w[0] - sx*0.002, w[1] - 0.020, w[2] - 0.022])
        tp = catmull([tb + [0, 0.006, 0.01], tb, tb + [-sx*0.006, -0.010, -0.018], tb + [-sx*0.012, -0.012, -0.032]], 14)
        tring = lambda t, th: (0.0085*(1-0.3*t)*math.cos(th), 0.0085*(1-0.3*t)*math.sin(th))
        th_ob = loft('Thumb_' + ('L' if sx > 0 else 'R'), tp, tring, cn, segs=16, u_hint=(sx, 0, 0), subsurf=1)
        th_ob.data.materials.append(mats['skin']); parts.append(th_ob)
        obs += parts
    return obs

def leg_path(sx):
    return catmull([(sx*0.074, 0.006, 0.895), (sx*0.081, 0.004, 0.80), (sx*0.076, 0.000, 0.62), (sx*0.070, -0.004, 0.46),
                    (sx*0.068, 0.002, 0.30), (sx*0.066, 0.008, 0.12), (sx*0.066, 0.010, 0.06)], 50)

def leg_radius(t):
    # t from hip (0) to ankle (1)
    rx = float(smooth_interp([(0, 0.068), (0.15, 0.074), (0.35, 0.062), (0.52, 0.047), (0.58, 0.045), (0.70, 0.048), (0.88, 0.032), (1, 0.029)], t))
    ryf = float(smooth_interp([(0, 0.068), (0.15, 0.074), (0.35, 0.062), (0.52, 0.048), (0.58, 0.047), (0.70, 0.044), (0.88, 0.032), (1, 0.031)], t))
    ryb = float(smooth_interp([(0, 0.070), (0.15, 0.072), (0.35, 0.060), (0.52, 0.045), (0.58, 0.046), (0.68, 0.056), (0.88, 0.034), (1, 0.030)], t))
    return rx, ryf, ryb

def build_legs(cn, mats):
    obs = []
    for sx in (1, -1):
        P = leg_path(sx)
        def ring(t, th):
            rx, ryf, ryb = leg_radius(t)
            return rx*math.cos(th), (ryf if math.sin(th) > 0 else ryb)*math.sin(th)
        ob = loft('Leg_' + ('L' if sx > 0 else 'R'), P, ring, cn, segs=40, subsurf=1)
        ob.data.materials.append(mats['skin']); obs.append(ob)
    return obs

# ------------------------------------------------------------------ face
def eye_outline(sx):
    upper = [(0.017, 1.454), (0.024, 1.474), (0.034, 1.483), (0.048, 1.484), (0.058, 1.477), (0.063, 1.467)]
    lower = [(0.063, 1.467), (0.058, 1.452), (0.048, 1.443), (0.036, 1.441), (0.025, 1.445), (0.017, 1.454)]
    U = catmull(upper, 24); Lw = catmull(lower, 24)
    O = np.vstack([U[:-1], Lw[:-1]])
    O[:, 0] *= sx
    return O, upper, lower

def ellipse(cx, cz, rx, rz, n=40, rot=0.0):
    a = np.linspace(0, 2*np.pi, n, endpoint=False)
    x, z = rx*np.cos(a), rz*np.sin(a)
    return np.stack([cx + x*math.cos(rot) - z*math.sin(rot), cz + x*math.sin(rot) + z*math.cos(rot)], 1)

def build_face(head, cn, mats):
    pj = Projector(bvh_of(head))
    obs = []
    for sx in (1, -1):
        s = 'L' if sx > 0 else 'R'
        O, upper, lower = eye_outline(sx)
        obs.append(pj.fill('Sclera_' + s, O, cn, 0.0004, rings=5, mat=mats['sclera']))
        ic = (sx*0.0395, 1.4615)
        # iris clipped to the eye opening by keeping it slightly inside the lid lines
        obs.append(pj.fill('Iris_' + s, ellipse(*ic, 0.0128, 0.0190, 48), cn, 0.0008, rings=6, mat=mats['iris'], center=ic))
        obs.append(pj.fill('Pupil_' + s, ellipse(sx*0.0395, 1.4635, 0.0050, 0.0088, 32), cn, 0.0011, rings=3, mat=mats['pupil']))
        obs.append(pj.fill('HiliteA_' + s, ellipse(sx*0.0445 if sx > 0 else sx*0.0345, 1.4715, 0.0042, 0.0050, 24), cn, 0.0014, rings=2, mat=mats['hilite']))
        obs.append(pj.fill('HiliteB_' + s, ellipse(sx*0.0335 if sx > 0 else sx*0.0445, 1.4505, 0.0021, 0.0021, 16), cn, 0.0014, rings=2, mat=mats['hilite']))
        up = [(sx*x, z) for x, z in upper] + [(sx*0.068, 1.4705)]
        obs.append(pj.strip('LashUpper_' + s, up, [0.0022, 0.0042, 0.0058, 0.0062, 0.0058, 0.0046, 0.0012], cn, 0.0016, mats['lash'], n=48))
        obs.append(pj.strip('LashFlick_' + s, [(sx*0.058, 1.480), (sx*0.066, 1.481), (sx*0.071, 1.479)], [0.0022, 0.0016, 0.0003], cn, 0.0016, mats['lash'], n=12))
        lo = [(sx*x, z) for x, z in lower[:4]]
        obs.append(pj.strip('LashLower_' + s, lo, [0.0014, 0.0011, 0.0008, 0.0002], cn, 0.0012, mats['lash'], n=24))
        obs.append(pj.strip('Crease_' + s, [(sx*0.027, 1.4895), (sx*0.040, 1.4925), (sx*0.054, 1.4895)], [0.0003, 0.0009, 0.0003], cn, 0.0010, mats['crease'], n=16))
        obs.append(pj.strip('Brow_' + s, [(sx*0.020, 1.5045), (sx*0.034, 1.5105), (sx*0.050, 1.5115), (sx*0.063, 1.5055)], [0.0012, 0.0024, 0.0020, 0.0006], cn, 0.0010, mats['brow'], n=24))
        obs.append(pj.fill('Blush_' + s, ellipse(sx*0.052, 1.4295, 0.0145, 0.0060, 32), cn, 0.0006, rings=4, mat=mats['blush']))
        for k in range(3):
            x0 = sx*(0.044 + 0.0055*k)
            obs.append(pj.strip('BlushLine%d_%s' % (k, s), [(x0, 1.4325), (x0 - sx*0.0022, 1.4270)], [0.0007, 0.0003], cn, 0.0009, mats['blushline'], n=6))
    obs.append(pj.strip('Nose', [(0.0035, 1.4285), (0.0005, 1.4240)], [0.0012, 0.0005], cn, 0.0008, mats['nose'], n=8))
    obs.append(pj.strip('Mouth', [(-0.0105, 1.3965), (-0.004, 1.3935), (0.004, 1.3935), (0.0105, 1.3965)], [0.0006, 0.0013, 0.0013, 0.0006], cn, 0.0008, mats['mouth'], n=24))
    obs.append(pj.strip('MouthShade', [(-0.003, 1.3905), (0.003, 1.3905)], [0.0006, 0.0006], cn, 0.0007, mats['lipshade'], n=8))
    return obs

def make_body_materials():
    return {
        'skin': toon('M_Skin', C['skin'], C['skin_shade'], rim=0.18, band=0.40),
        'sclera': toon('M_Sclera', C['sclera'], srgb('#D9D6EE'), rim=0, band=0.3),
        'iris': iris_mat(), 'pupil': flat('M_Pupil', C['pupil']),
        'hilite': flat('M_EyeHighlight', (1, 1, 1, 1), 1.6),
        'lash': flat('M_Lash', C['lash']), 'crease': flat('M_Crease', srgb('#C98F8F')),
        'brow': flat('M_Brow', C['brow']), 'blush': flat('M_Blush', C['blush'], 1.0, 0.42),
        'blushline': flat('M_BlushLine', srgb('#E46F84'), 1.0, 0.8), 'nose': flat('M_Nose', srgb('#E0A39C')),
        'mouth': flat('M_Mouth', C['mouth']), 'lipshade': flat('M_LipShade', srgb('#E7A7A8'), 1.0, 0.6),
    }
