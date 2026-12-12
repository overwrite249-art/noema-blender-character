"""noema_lib.py - procedural modelling helpers for the Noema character build.
All geometry is generated analytically (lofts, projected decals, bezier strands)
so the build is fully reproducible from code."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# ------------------------------------------------------------------ scene utils
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    return sc

_COLS = {}
def col(name, parent=None):
    """Get/create a collection, nested under parent name."""
    if name in _COLS:
        return _COLS[name]
    c = bpy.data.collections.new(name)
    (bpy.data.collections[parent].children if parent else bpy.context.scene.collection.children).link(c)
    _COLS[name] = c
    return c

def link(ob, cname):
    col(cname).objects.link(ob) if cname in _COLS else bpy.context.scene.collection.objects.link(ob)
    return ob

def mesh_object(name, verts, faces, cname, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.validate(clean_customdata=False)
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li, vi in zip(poly.loop_indices, poly.vertices):
                uvl.data[li].uv = (float(uvs[vi][0]), float(uvs[vi][1]))
    me.update()
    ob = bpy.data.objects.new(name, me)
    link(ob, cname)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return ob

def add_subsurf(ob, levels=1, render=2):
    m = ob.modifiers.new("Subsurf", 'SUBSURF'); m.levels = levels; m.render_levels = render
    return m

def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob

def bvh_of(obs, solid_only=False):
    """World-space BVH of one or several evaluated objects."""
    obs = list(obs) if isinstance(obs, (list, tuple)) else [obs]
    hidden = []
    for ob in obs:   # outlines are render-only shells: never collide/project against them
        for m in ob.modifiers:
            if (m.name == 'Outline' or (solid_only and m.type == 'SOLIDIFY')) and m.show_viewport:
                m.show_viewport = False; hidden.append(m)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys, off = [], [], 0
    for ob in obs:
        ev = ob.evaluated_get(dg); me = ev.to_mesh()
        mw = ob.matrix_world
        verts += [mw @ v.co for v in me.vertices]
        polys += [[i + off for i in p.vertices] for p in me.polygons]
        off += len(me.vertices); ev.to_mesh_clear()
    for m in hidden: m.show_viewport = True
    return BVHTree.FromPolygons(verts, polys)

# ------------------------------------------------------------------ smooth profiles
def smooth_interp(keys, t):
    """Monotone cubic (PCHIP-like) interpolation through (t,v) keys."""
    k = np.array(sorted(keys)); xs, ys = k[:, 0], k[:, 1]
    t = np.clip(np.asarray(t, float), xs[0], xs[-1])
    n = len(xs); h = np.diff(xs); d = np.diff(ys) / h
    m = np.zeros(n)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i-1] * d[i] <= 0: m[i] = 0
        else:
            w1, w2 = 2*h[i] + h[i-1], h[i] + 2*h[i-1]
            m[i] = (w1 + w2) / (w1 / d[i-1] + w2 / d[i])
    idx = np.clip(np.searchsorted(xs, t) - 1, 0, n - 2)
    x0, hh = xs[idx], h[idx]; s = (t - x0) / hh
    h00 = 2*s**3 - 3*s**2 + 1; h10 = s**3 - 2*s**2 + s; h01 = -2*s**3 + 3*s**2; h11 = s**3 - s**2
    return h00*ys[idx] + h10*hh*m[idx] + h01*ys[idx+1] + h11*hh*m[idx+1]

def catmull(points, n):
    """Resample a polyline through control points with a Catmull-Rom spline."""
    P = np.array(points, float)
    P = np.vstack([2*P[0]-P[1], P, 2*P[-1]-P[-2]])
    seg = len(P) - 3
    out = []
    for i in range(n):
        u = i / (n - 1) * seg; k = min(int(u), seg - 1); s = u - k
        p0, p1, p2, p3 = P[k], P[k+1], P[k+2], P[k+3]
        out.append(0.5*((2*p1) + (-p0+p2)*s + (2*p0-5*p1+4*p2-p3)*s*s + (-p0+3*p1-3*p2+p3)*s**3))
    return np.array(out)

# ------------------------------------------------------------------ loft
def transport_frames(path, u_hint):
    P = np.asarray(path, float)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    U = np.zeros_like(P); u = np.asarray(u_hint, float)
    for i in range(len(P)):
        u = u - np.dot(u, T[i]) * T[i]; u /= np.linalg.norm(u); U[i] = u
    V = np.cross(T, U)
    return T, U, V

def loft(name, path, ring_fn, cname, segs=48, u_hint=(1, 0, 0), cap_start=True, cap_end=True,
         smooth=True, subsurf=1):
    """Sweep a parametric cross-section along a path.
    ring_fn(t, theta) -> (a, b): offset along U (side) and V (= T x U, 'front')."""
    P = np.asarray(path, float); N = len(P)
    T, U, V = transport_frames(P, u_hint)
    th = np.linspace(0, 2*np.pi, segs, endpoint=False)
    verts, uvs = [], []
    for i in range(N):
        t = i / (N - 1)
        for j, a in enumerate(th):
            da, db = ring_fn(t, a)
            verts.append(P[i] + U[i]*da + V[i]*db); uvs.append((j/segs, t))
    faces = []
    for i in range(N - 1):
        for j in range(segs):
            a, b = i*segs + j, i*segs + (j+1) % segs
            faces.append((a, b, b + segs, a + segs))
    if cap_start:
        c = len(verts); verts.append(P[0] - T[0]*0.0); uvs.append((0.5, 0))
        faces += [(c, (j+1) % segs, j) for j in range(segs)]
    if cap_end:
        c = len(verts); verts.append(P[-1]); uvs.append((0.5, 1))
        base = (N-1)*segs
        faces += [(c, base + j, base + (j+1) % segs) for j in range(segs)]
    ob = mesh_object(name, verts, faces, cname, smooth, uvs)
    fix_normals(ob)
    if subsurf: add_subsurf(ob, subsurf, subsurf + 1)
    return ob

def fix_normals(ob):
    """Make winding consistent and outward-facing (needed for inverted-hull outlines)."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free(); ob.data.update()

def superellipse(theta, rx, ry, n=2.0):
    c, s = np.cos(theta), np.sin(theta)
    return rx*np.sign(c)*abs(c)**(2/n), ry*np.sign(s)*abs(s)**(2/n)

# ------------------------------------------------------------------ surface decals
class Projector:
    """Projects 2D (x,z) shapes onto a surface along +Y (front view) -> conforming decals."""
    def __init__(self, bvh, mode='front'):
        self.bvh = bvh; self.mode = mode
        self.d = Vector({'front': (0, 1, 0), 'top': (0, 0, -1), 'side+': (-1, 0, 0), 'side-': (1, 0, 0), 'back': (0, -1, 0)}[mode])
    def origin(self, p, q):
        return Vector({'front': (p, -2.0, q), 'top': (p, q, 3.0), 'side+': (2.0, p, q), 'side-': (-2.0, p, q), 'back': (p, 2.0, q)}[self.mode])
    def hit(self, x, z, offset):
        loc, nrm, idx, dist = self.bvh.ray_cast(self.origin(x, z), self.d)
        if loc is None: return None
        if nrm.dot(self.d) > 0: nrm = -nrm   # always offset toward the viewer side
        return loc + nrm * offset

    def fill(self, name, outline, cname, offset, rings=6, mat=None, center=None):
        """outline: (K,2) array of x,z around a star-shaped region."""
        O = np.asarray(outline, float); K = len(O)
        C = O.mean(0) if center is None else np.asarray(center, float)
        verts2 = [C]
        for r in range(1, rings + 1):
            f = r / rings
            verts2 += list(C + (O - C) * f)
        faces = [(0, 1 + (k+1) % K, 1 + k) for k in range(K)]
        for r in range(rings - 1):
            a0, a1 = 1 + r*K, 1 + (r+1)*K
            faces += [(a0 + k, a0 + (k+1) % K, a1 + (k+1) % K, a1 + k) for k in range(K)]
        return self._make(name, verts2, faces, cname, offset, mat)

    def strip(self, name, pts, widths, cname, offset, mat=None, n=40):
        """Variable-width ribbon along a 2D polyline (lashes, brows, mouth)."""
        Pp = catmull(pts, n); W = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(widths)), widths)
        T = np.gradient(Pp, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
        Nn = np.stack([-T[:, 1], T[:, 0]], 1)
        verts2 = []
        for i in range(n):
            verts2.append(Pp[i] + Nn[i]*W[i]*0.5); verts2.append(Pp[i] - Nn[i]*W[i]*0.5)
        faces = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(n-1)]
        return self._make(name, verts2, faces, cname, offset, mat)

    def _make(self, name, verts2, faces, cname, offset, mat):
        V2 = np.asarray(verts2); lo, hi = V2.min(0), V2.max(0)
        verts, uvs = [], []
        for x, z in V2:
            p = self.hit(x, z, offset)
            if p is None: raise RuntimeError('decal %s: projection missed at %.4f,%.4f' % (name, x, z))
            verts.append(p); uvs.append(((x-lo[0])/max(hi[0]-lo[0], 1e-6), (z-lo[1])/max(hi[1]-lo[1], 1e-6)))
        ob = mesh_object(name, verts, faces, cname, True, uvs)
        if mat: ob.data.materials.append(mat)
        return ob

# ------------------------------------------------------------------ hair strands
def strand_curve(name, pts, radii, cname, bevel_ob, mat=None, tilt=None, resolution=6):
    """Bezier hair strand with an object bevel profile (lens shaped ribbon) and per-point taper."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.resolution_u = resolution; cu.bevel_mode = 'OBJECT'; cu.bevel_object = bevel_ob
    cu.use_fill_caps = True; cu.twist_mode = 'MINIMUM'
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for i, (p, r) in enumerate(zip(pts, radii)):
        bp = sp.bezier_points[i]; bp.co = Vector(p); bp.radius = float(r)
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
        if tilt is not None: bp.tilt = float(tilt[i])
    ob = bpy.data.objects.new(name, cu); link(ob, cname)
    if mat: cu.materials.append(mat)
    return ob

def lens_profile(name, w=1.0, t=0.28, cname=None):
    """Closed lens/almond cross-section used as hair bevel object (unit width)."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'
    sp = cu.splines.new('POLY'); K = 24; sp.points.add(K - 1)
    for k in range(K):
        a = 2*math.pi*k/K
        x = 0.5*w*math.cos(a); y = 0.5*t*math.sin(a)*(0.55 + 0.45*abs(math.cos(a))**0.3)
        sp.points[k].co = (x, y, 0, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    link(ob, cname) if cname else bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = True; ob.hide_viewport = True
    return ob
