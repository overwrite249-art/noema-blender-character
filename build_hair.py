"""Hair module: scalp cap + ~110 hand-authored ribbon strands (lens cross-section, cupped, tapered)
laid on a ray-cast head shell, then collision-relaxed against head, collar, headphones and back."""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector
from noema_lib import *
from noema_materials import *

HC = np.array([0.0, 0.0, 1.49])
TILT = math.radians(18)    # crown whorl sits slightly behind the top of the skull

def sph_dir(theta, phi):
    """theta: polar angle from the (tilted) crown pole, phi: azimuth (0 = face front, +90 = her left/+x)."""
    x, y, z = math.sin(theta)*math.sin(phi), -math.sin(theta)*math.cos(phi), math.cos(theta)
    ca, sa = math.cos(TILT), math.sin(TILT)
    return np.array([x, y*ca + z*sa, -y*sa + z*ca])

class Shell:
    def __init__(self, head):
        self.bvh = bvh_of(head)
    def at(self, theta, phi, off):
        d = sph_dir(theta, phi); o = Vector(HC + d*0.5)
        loc, nrm, i, dist = self.bvh.ray_cast(o, Vector(-d))
        if nrm.dot(Vector(d)) < 0: nrm = -nrm
        return np.array(loc + nrm*off)
    def face_front(self, x, z, off):
        loc, nrm, i, d = self.bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
        if loc is None: return None
        if nrm.y > 0: nrm = -nrm
        return np.array(loc + nrm*off)

def push_out(p, bvhs, margin, reach=0.07):
    """Resolve penetration against each collider separately (a union BVH is ambiguous where
    garments interpenetrate, e.g. sleeve/pullover armholes)."""
    for _ in range(3):
        moved = False
        for bvh in bvhs:
            loc, nrm, idx, d = bvh.find_nearest(Vector(p), reach)
            if loc is None: continue
            if (Vector(p) - loc).dot(nrm) < margin:
                p = np.array(loc + nrm*margin); moved = True
        if not moved: break
    return p

def relax(P, bvhs, margin, fixed=2, iters=4):
    P = P.copy()
    for it in range(iters):
        for i in range(fixed, len(P)):
            P[i] = push_out(P[i], bvhs, margin)
        if it < iters - 1:   # laplacian smoothing between collision passes
            Q = P.copy()
            for i in range(fixed, len(P) - 1):
                Q[i] = 0.25*P[i-1] + 0.5*P[i] + 0.25*P[i+1]
            P = Q
    return P

def ribbon(name, P, widths, thick, cn, mat, cup=0.18, segs=12, bvh=None, skin=0.0016):
    """Mesh ribbon: width direction tangent to the hair volume, thickness along its outward normal."""
    N = len(P)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    verts, uvs = [], []
    prevU = None
    W = np.interp(np.linspace(0, 1, N), np.linspace(0, 1, len(widths)), widths)
    wmax = max(W.max(), 1e-6)
    for i in range(N):
        z = P[i][2]
        c = np.array([0.0, 0.006, min(z, 1.49)])
        o = P[i] - c; o /= max(np.linalg.norm(o), 1e-9)
        if bvh is not None:   # lie flat on whatever surface the strand rests on (shoulders, back, collar)
            loc, nrm, idx, dist = bvh[0].find_nearest(Vector(P[i]))
            if loc is not None and dist < 0.035:
                k = (1 - dist/0.035)**1.5
                o = (1 - k)*o + k*np.array(nrm); o /= np.linalg.norm(o)
        U = np.cross(T[i], o); n = np.linalg.norm(U)
        U = U/n if n > 1e-6 else prevU
        if prevU is not None and np.dot(U, prevU) < 0: U = -U
        prevU = U
        V = np.cross(T[i], U)
        if np.dot(V, o) < 0: V = -V
        for j in range(segs):
            th = 2*math.pi*j/segs
            a = 0.5*W[i]*math.cos(th)
            b = 0.5*thick*(W[i]/wmax)**0.5*math.sin(th) - cup*W[i]*math.cos(th)**2*0.25
            verts.append(P[i] + U*a + V*b); uvs.append((j/segs, i/(N-1)))
    if bvh is not None:   # vertex-level collision: no ribbon edge may sink into the body/garments
        for vi, p in enumerate(verts):
            verts[vi] = push_out(np.array(p), bvh[1], skin, reach=0.05)
    faces = []
    for i in range(N - 1):
        for j in range(segs):
            a, b = i*segs + j, i*segs + (j+1) % segs
            faces.append((a, b, b + segs, a + segs))
    c0 = len(verts); verts.append(P[0]); uvs.append((0.5, 0.0))
    faces += [(c0, (j+1) % segs, j) for j in range(segs)]
    ob = mesh_object(name, verts, faces, cn, True, uvs)
    fix_normals(ob)
    ob.data.materials.append(mat)
    add_subsurf(ob, 1, 2)
    return ob

def wprofile(w, root=0.85, peak_t=0.45, tip_len=0.35):
    ts = np.linspace(0, 1, 30)
    out = []
    for t in ts:
        if t < peak_t: v = root + (1 - root)*math.sin(0.5*math.pi*t/peak_t)
        else: v = 1.0
        if t > 1 - tip_len: v *= max(0.0, (1 - t)/tip_len)**0.85
        out.append(w*v)
    return out

def hairline(phi):
    """Height of the frontal hairline as a function of azimuth (front=0)."""
    a = abs(math.degrees(phi))
    return float(np.interp(a, [0, 40, 70, 90, 120, 180], [1.553, 1.545, 1.515, 1.47, 1.42, 1.40]))

def shell_run(shell, phi, th0, z_stop, off0, off1, maxth=2.6, n=6):
    """March down the shell along constant azimuth from th0 until z < z_stop."""
    pts = []
    ths = np.linspace(th0, maxth, 120)
    end = maxth
    for th in ths:
        if shell.at(th, phi, off0)[2] < z_stop:
            end = th; break
    for k, th in enumerate(np.linspace(th0, end, n)):
        f = k/(n - 1)
        pts.append(shell.at(th, phi, off0 + (off1 - off0)*f))
    return pts

def build_cap(head, cn, mat, ol):
    me = head.data.copy(); ob = bpy.data.objects.new('Hair_Cap', me); link(ob, cn)
    ob.data.materials.clear(); ob.data.materials.append(mat)
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
    for v in bm.verts: v.co += v.normal*0.0072
    kill = []
    for v in bm.verts:
        x, y, z = v.co
        phi = math.atan2(x, -y)
        if z < hairline(phi) - 0.004: kill.append(v)
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(me); bm.free()
    add_outline(ob, ol, 0.0012)
    return ob

def build_hair(head, colliders, cn, ol):
    rnd = random.Random(7)
    m_long = toon('M_Hair', C['hair'], C['hair_shade'], rim=0.3, rim_color=srgb('#E9FFFB'), band=0.42, spec=0.22,
                  color_node_fn=v_gradient([(0.0, C['hair']), (0.70, C['hair']), (0.88, srgb('#A9E6E8')), (1.0, C['hair_tip'])]))
    m_bang = toon('M_HairBangs', C['hair'], C['hair_shade'], rim=0.3, rim_color=srgb('#E9FFFB'), band=0.42, spec=0.22,
                  color_node_fn=v_gradient([(0.0, srgb('#C4BDE8')), (0.35, C['hair']), (1.0, srgb('#E4E0F6'))]))
    m_cap = toon('M_HairCap', C['hair'], C['hair_shade'], rim=0.2, band=0.45, spec=0.15)
    shell = Shell(head)
    bvh = [bvh_of([c], solid_only=True) for c in colliders]   # per-collider base (outer) surfaces
    nonhead = [c for c in colliders if c.name != 'Head']
    bvh_body = (bvh_of(nonhead, solid_only=True), [bvh_of([c], solid_only=True) for c in nonhead])
    obs = [build_cap(head, cn, m_cap, ol)]
    count = [0]
    def emit(kind, ctrl, w, thick, mat, n=30, margin=None, fixed=3, cup=0.18, tip_len=0.35, root=0.85):
        P = catmull(ctrl, n)
        P = relax(P, bvh, margin if margin is not None else thick*0.5 + 0.0045 + 0.08*w*0.25, fixed=fixed)
        count[0] += 1
        o = ribbon('Hair_%s_%03d' % (kind, count[0]), P, wprofile(w, root=root, tip_len=tip_len), thick, cn, mat, cup=cup,
                   bvh=bvh_body if kind not in ('BangA', 'BangB') else None)
        add_outline(o, ol, 0.0010)
        obs.append(o)
        return o

    tipz_keys = ([0, 0.012, 0.025, 0.05, 0.062, 0.075, 0.09, 0.11], [1.474, 1.482, 1.495, 1.499, 1.489, 1.462, 1.44, 1.43])
    def bang(phi, off_base, lift, width, mat, layer):
        th0 = 0.10 + 0.04*rnd.random()
        run = shell_run(shell, phi, th0, hairline(phi) + 0.004, off_base, off_base + 0.004, n=6)
        e = run[-1]
        xh = e[0]
        tipz = float(np.interp(abs(xh), *tipz_keys)) + lift
        hang = []
        zs = np.linspace(e[2] - 0.012, tipz, 4)
        for k, z in enumerate(zs):
            s = (k + 1)/len(zs)
            x = xh*(1 - 0.10*s) + (0.004*s if xh < 0 else -0.004*s)*(abs(xh) > 0.02)
            p = shell.face_front(x, z, off_base + 0.003 + 0.004*s)
            if p is None: p = np.array([x, e[1] - 0.003, z])
            hang.append(p)
        emit('Bang' + layer, run + hang, width, 0.0055, mat, n=30, fixed=2, tip_len=0.42, root=0.6)

    # --- bangs: two interleaved layers, parted softly at the front ---
    for i in range(15):
        phi = math.radians(-64 + 128*i/14 + rnd.uniform(-2, 2))
        bang(phi, 0.0125, rnd.uniform(-0.002, 0.003), 0.031 + rnd.uniform(-0.002, 0.003), m_bang, 'A')
    for i in range(14):
        phi = math.radians(-59.5 + 119*i/13 + rnd.uniform(-2, 2))
        bang(phi, 0.0085, 0.006 + rnd.uniform(0, 0.004), 0.035, m_bang, 'B')

    # --- face-framing side locks (two per side) ---
    for sx in (1, -1):
        for j, (deg, zt, w) in enumerate([(70, 1.235, 0.030), (80, 1.27, 0.034)]):
            phi = sx*math.radians(deg)
            run = shell_run(shell, phi, 0.12, 1.515, 0.0125, 0.013, n=6)
            e = run[-1]
            hang = [np.array([e[0]*1.02, e[1] - 0.006, 1.47]), np.array([e[0]*1.03, e[1] - 0.012, 1.42]),
                    np.array([sx*0.099, e[1] - 0.020, 1.37]), np.array([sx*0.104, e[1] - 0.028, 1.31]),
                    np.array([sx*0.098, e[1] - 0.036, zt + 0.02]), np.array([sx*0.090, e[1] - 0.040, zt])]
            emit('SideLock', run + hang, w, 0.0065, m_long, n=36, tip_len=0.3)
    # --- ear covers ---
    for sx in (1, -1):
        for deg in (90, 100, 110):
            phi = sx*math.radians(deg)
            run = shell_run(shell, phi, 0.12, 1.50, 0.0115, 0.0135, n=6)
            e = run[-1]
            d = np.array([e[0], 0, 0]); d /= np.linalg.norm(d)
            hang = [e + [0, 0.004, -0.035] + d*0.008, e + [0, 0.010, -0.075] + d*0.014, e + [0, 0.016, -0.11] + d*0.016]
            emit('EarCover', run + hang, 0.036, 0.0065, m_bang, n=30)
    # --- long back hair: outer and inner layers ---
    for layer, N, off, wbase, zbase in (('BackInner', 22, 0.0080, 0.060, 1.02), ('BackOuter', 34, 0.0150, 0.050, 0.99)):
        for i in range(N):
            u = i/(N - 1)
            phi = math.radians(112 + 136*u + rnd.uniform(-2, 2))
            run = shell_run(shell, phi, 0.06 + 0.10*rnd.random(), 1.44, off, off + 0.004, n=7)
            e = run[-1]
            back = abs(math.cos(phi))               # 1 at the back centre, ~0.4 at the sides
            tip = zbase - 0.06*back + rnd.uniform(-0.025, 0.025)
            hang = []
            for k, z in enumerate(np.linspace(e[2] - 0.05, tip, 6)):
                s = (k + 1)/6
                spread = 1 + 0.32*s*(1 - 0.4*back)
                wave = 0.006*math.sin(4.0*s + i)
                hang.append(np.array([e[0]*spread + wave, e[1] + 0.012*s + 0.004*back, z]))
            emit(layer, run + hang, wbase + rnd.uniform(-0.006, 0.008), 0.0075, m_long, n=40, tip_len=0.28)
    # --- ahoge (antenna strand) ---
    r = shell.at(0.22, 0.0, 0.010)
    ah = [r, r + [0.002, -0.006, 0.028], r + [0.006, -0.026, 0.056], r + [0.010, -0.052, 0.058], r + [0.012, -0.068, 0.042]]
    P = catmull(ah, 20)
    o = ribbon('Hair_Ahoge', P, wprofile(0.014, root=0.9, tip_len=0.5), 0.004, cn, m_bang, cup=0.0)
    add_outline(o, ol, 0.0008); obs.append(o)
    obs += build_clip(obs, cn, ol)
    return obs

def build_clip(hair_obs, cn, ol):
    """Two-bar hair clip on her left bangs (accent teal + lavender)."""
    bangs = [o for o in hair_obs if 'Bang' in o.name]
    pj = Projector(bvh_of(bangs))
    out = []
    for k, (dz, colr) in enumerate([(0.0, C['accent']), (-0.010, C['sock_band'])]):
        a = pj.hit(0.055, 1.536 + dz, 0.0035); b = pj.hit(0.079, 1.527 + dz, 0.0035)
        if a is None or b is None: continue
        P = catmull([tuple(a), tuple((a + b)/2), tuple(b)], 10)
        ob = loft('HairClip_%d' % k, P, lambda t, th: superellipse(th, 0.0026, 0.0018, 3.0), cn, segs=16, subsurf=1)
        ob.data.materials.append(toon('M_Clip%d' % k, colr, tuple(c*0.6 for c in colr[:3]) + (1,), rim=0.4, spec=0.4))
        add_outline(ob, ol, 0.0007); out.append(ob)
    return out
