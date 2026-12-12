"""Lighting rig, world, ground and camera/render helpers."""
import bpy, math
from mathutils import Vector
from noema_lib import col, link
from noema_materials import toon, srgb, flat

def setup_render(sc, res=(1080, 1350)):
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    import os
    sc.eevee.taa_render_samples = int(os.environ.get('NOEMA_SAMPLES', '16'))
    try: sc.eevee.use_shadows = True
    except Exception: pass

def world(sc):
    w = bpy.data.worlds.new('W_Studio'); sc.world = w
    nt = w.node_tree; bg = nt.nodes['Background']
    bg.inputs[0].default_value = srgb('#2B2A45'); bg.inputs[1].default_value = 0.6

def area(name, loc, target, energy, color, size, cn='Lights'):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.color = color[:3]; l.size = size
    ob = bpy.data.objects.new(name, l); ob.location = loc; link(ob, cn)
    d = Vector(target) - Vector(loc); ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob

def lighting():
    col('Lights')
    key = area('Key_Light', (-1.6, -2.2, 2.4), (0, 0, 1.2), 320, srgb('#FFF1E2'), 1.6)
    fill = area('Fill_Light', (2.0, -1.8, 1.4), (0, 0, 1.1), 90, srgb('#C9D8FF'), 2.5)
    rimL = area('Rim_Light_L', (-1.4, 1.8, 2.0), (0, 0, 1.3), 260, srgb('#9EF2E6'), 0.8)
    rimR = area('Rim_Light_R', (1.5, 1.7, 1.9), (0, 0, 1.3), 220, srgb('#D0C4FF'), 0.8)
    top = area('Hair_Top_Light', (0.0, 0.6, 3.0), (0, 0, 1.5), 120, srgb('#FFFFFF'), 1.0)
    return [key, fill, rimL, rimR, top]

def ground():
    import bmesh
    col('Stage')
    me = bpy.data.meshes.new('Stage_Disc'); bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=1.1)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('Stage_Disc', me); link(ob, 'Stage')
    ob.data.materials.append(toon('M_Stage', srgb('#3B3A5E'), srgb('#24233D'), rim=0, band=0.35))
    ring = bpy.data.meshes.new('Stage_Ring'); bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=False, segments=128, radius=1.1)
    bm.to_mesh(ring); bm.free()
    r = bpy.data.objects.new('Stage_Ring', ring); link(r, 'Stage'); r.location.z = 0.001
    sk = r.modifiers.new('Skin', 'WIREFRAME'); sk.thickness = 0.01
    r.data.materials.append(flat('M_StageRing', srgb('#3CCFC0'), 2.0))
    return ob

def camera(name, loc, target, lens=50, cn='Cameras'):
    col(cn)
    c = bpy.data.cameras.new(name); c.lens = lens
    ob = bpy.data.objects.new(name, c); ob.location = loc; link(ob, cn)
    d = Vector(target) - Vector(loc); ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob

VIEWS = {
    'front':      ((0.0, -4.2, 0.95), (0, 0, 0.86), 72),
    'three_quarter': ((-2.75, -3.2, 1.15), (0, 0, 0.86), 72),
    'side':       ((-4.2, 0.0, 0.95), (0, 0, 0.86), 72),
    'back':       ((0.0, 4.2, 0.95), (0, 0, 0.86), 72),
    'face':       ((-0.22, -0.95, 1.50), (0, 0, 1.47), 85),
    'face_front': ((0.0, -0.9, 1.48), (0, 0, 1.475), 85),
    'hero':       ((-1.55, -3.0, 1.30), (0, 0, 0.90), 62),
    'hand':       ((-0.95, -0.95, 0.90), (-0.285, 0, 0.78), 90),
    'upper_34':   ((-0.75, -1.35, 1.42), (0, 0, 1.30), 70),
}

def render_views(sc, outdir, names=None, res=None):
    import os
    os.makedirs(outdir, exist_ok=True)
    for n, (loc, tgt, lens) in VIEWS.items():
        if names and n not in names: continue
        cam = bpy.data.objects.get('CAM_' + n) or camera('CAM_' + n, loc, tgt, lens)
        sc.camera = cam
        if res: sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = os.path.join(outdir, n + '.png')
        bpy.ops.render.render(write_still=True)
