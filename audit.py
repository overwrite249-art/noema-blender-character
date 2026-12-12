"""Geometry audit: layered-clothing containment, hair/accessory penetration, symmetry, bounds.
Signed distances are measured against the *base* surfaces (outline + thickness modifiers disabled)."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def base_bvh(names):
    obs = [bpy.data.objects[n] for n in names]
    saved = []
    for ob in obs:
        for m in ob.modifiers:
            if m.type == 'SOLIDIFY' and m.show_viewport: m.show_viewport = False; saved.append(m)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    V, F, off = [], [], 0
    for ob in obs:
        ev = ob.evaluated_get(dg); me = ev.to_mesh()
        V += [ob.matrix_world @ v.co for v in me.vertices]; F += [[i + off for i in p.vertices] for p in me.polygons]
        off += len(me.vertices); ev.to_mesh_clear()
    for m in saved: m.show_viewport = True
    return BVHTree.FromPolygons(V, F)

def verts(name, evaluated=True):
    ob = bpy.data.objects[name]
    saved = [m for m in ob.modifiers if m.type == 'SOLIDIFY' and m.show_viewport]
    for m in saved: m.show_viewport = False
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg); me = ev.to_mesh()
    P = np.array([tuple(ob.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
    for m in saved: m.show_viewport = True
    return P

def signed(bvh, P):
    out = np.zeros(len(P))
    for i, p in enumerate(P):
        loc, nrm, idx, d = bvh.find_nearest(Vector(p))
        out[i] = (Vector(p) - loc).dot(nrm) if loc is not None else 1.0
    return out

def run():
    R = {}
    cache = {}
    def bv(n):
        if n not in cache: cache[n] = base_bvh([n])
        return cache[n]
    def contain(label, inner, outer, zmin, zmax, tol=0.0):
        """inner vertices within [zmin,zmax] must be inside at least one outer surface."""
        P = np.vstack([verts(n) for n in inner])
        P = P[(P[:, 2] > zmin) & (P[:, 2] < zmax)]
        sd = np.min(np.stack([signed(bv(o), P) for o in outer]), 0)
        bad = sd > -tol
        R[label] = {'checked': len(P), 'violations': int(bad.sum()), 'worst_mm': round(float(sd.max())*1000, 2)}
        if bad.any(): R[label]['bad_z_range'] = [round(float(P[bad, 2].min()), 3), round(float(P[bad, 2].max()), 3)]
    def clear(label, obs, solids, margin=0.0, near=0.03):
        """obs vertices must stay outside every solid (only points within 'near' of that solid's surface count)."""
        res = {}; tot = 0; worst = 1.0
        for s in solids:
            per = {}
            for n in obs:
                P = verts(n); sdv = []
                for p in P:
                    loc, nrm, idx, d = bv(s).find_nearest(Vector(p))
                    if loc is None or d > near: continue
                    sdv.append((Vector(p) - loc).dot(nrm))
                if sdv and min(sdv) < margin:
                    per[n] = round(min(sdv)*1000, 2)
            if per:
                key = sorted(per.items(), key=lambda kv: kv[1])[:4]
                res[s] = {'objects': len(per), 'worst': key}
                tot += len(per); worst = min(worst, key[0][1]/1000)
        R[label] = {'objects_checked': len(obs), 'penetrating_pairs': tot, 'worst_mm': round(worst*1000, 2), 'detail': res}
    contain('torso_skin_inside_pullover', ['Torso'], ['Pullover_Body'], 0.95, 1.29)
    contain('skirt_top_inside_pullover', ['Skirt_Pleated'], ['Pullover_Body'], 0.94, 1.01)
    contain('hip_skin_inside_skirt', ['Torso'], ['Skirt_Pleated'], 0.80, 0.94)
    contain('arm_skin_inside_sleeves', ['Arm_L', 'Arm_R'], ['Sleeve_L', 'Sleeve_R', 'Pullover_Body', 'Torso'], 0.80, 1.36)
    contain('leg_skin_inside_socks', ['Leg_L', 'Leg_R'], ['Sock_L', 'Sock_R'], 0.12, 0.55)
    contain('thigh_inside_skirt_top', ['Leg_L', 'Leg_R'], ['Skirt_Pleated', 'Torso'], 0.80, 0.93)
    contain('sock_bottom_inside_shoe', ['Sock_L', 'Sock_R'], ['Shoe_Upper_L', 'Shoe_Upper_R', 'Shoe_Midsole_L', 'Shoe_Midsole_R'], 0.0, 0.085)
    hair = [o.name for o in bpy.data.objects if o.name.startswith('Hair_') and o.type == 'MESH' and o.name != 'Hair_Cap']
    clear('hair_vs_head_body', hair, ['Head', 'Neck', 'Pullover_Body', 'Pullover_CollarRib', 'Headphone_Band', 'Headphone_Cup_L', 'Headphone_Cup_R'], 0.0, near=0.02)
    ph = [o.name for o in bpy.data.objects if o.name.startswith('Headphone_')]
    clear('headphones_vs_body', ph, ['Head', 'Neck', 'Pullover_Body', 'Pullover_CollarRib'], 0.0, near=0.02)
    clear('halo_vs_head', [o.name for o in bpy.data.objects if o.name.startswith('Halo_')], ['Head'], 0.02, near=0.05)
    clear('hands_vs_skirt', [o.name for o in bpy.data.objects if o.name.startswith(('Palm_', 'Finger', 'Thumb_'))], ['Skirt_Pleated', 'Leg_L', 'Leg_R'], 0.0)
    clear('skirt_vs_legs', ['Skirt_Pleated'], ['Leg_L', 'Leg_R', 'Torso'], 0.0)
    # pullover surface inside the arm is fine only where the sleeve hides it (drop-shoulder armhole)
    Pp = verts('Pullover_Body')
    inarm = np.min(np.stack([signed(bv(n), Pp) for n in ('Arm_L', 'Arm_R')]), 0) < 0
    insl = np.min(np.stack([signed(bv(n), Pp[inarm]) for n in ('Sleeve_L', 'Sleeve_R')]), 0) < 0 if inarm.any() else np.array([])
    R['armhole_hidden_by_sleeve'] = {'pullover_verts_in_arm': int(inarm.sum()), 'visible_(not_in_sleeve)': int((~insl).sum()) if len(insl) else 0}
    clear('socks_shoes_vs_ground', ['Shoe_Outsole_L', 'Shoe_Outsole_R'], [], 0.0)
    # symmetry of the body shell
    sym = {}
    for n in ['Head', 'Torso', 'Pullover_Body', 'Skirt_Pleated']:
        P = verts(n); M = P*np.array([-1, 1, 1])
        from scipy.spatial import cKDTree as KD  # noqa
        d, _ = KD(P).query(M); sym[n] = round(float(d.max())*1000, 3)
    R['mirror_symmetry_max_dev_mm'] = sym
    # pair symmetry L/R
    pr = {}
    for a in ['Arm', 'Leg', 'Sleeve', 'Sock', 'Shoe_Upper', 'Headphone_Cup']:
        A, Bv = verts(a + '_L'), verts(a + '_R')
        pr[a] = round(float(np.abs(np.sort(A[:, 0]) + np.sort(Bv[:, 0])[::-1]).max())*1000, 3)
    R['left_right_pair_dev_mm'] = pr
    allP = np.vstack([verts(o.name) for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(('Stage', 'Halo'))])
    R['character_bounds_m'] = {'min': allP.min(0).round(4).tolist(), 'max': allP.max(0).round(4).tolist()}
    R['ground_contact_min_z_mm'] = round(float(allP[:, 2].min())*1000, 2)
    # exploded / runaway geometry guard
    R['objects_outside_character_volume'] = [o.name for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('Stage')
        and (lambda P: (np.abs(P[:, 0]).max() > 0.45 or np.abs(P[:, 1]).max() > 0.45 or P[:, 2].max() > 1.80 or P[:, 2].min() < -0.001))(verts(o.name))]
    R['object_count'] = len(bpy.data.objects)
    R['hair_strands'] = len(hair)
    return R

if __name__ == '__main__':
    import build_noema
    build_noema.build(True)
    R = run()
    print('AUDIT_JSON ' + json.dumps(R))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'audit_report.json'), 'w') as f:
        json.dump(R, f, indent=2)
