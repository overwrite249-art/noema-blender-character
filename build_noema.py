"""Master build: python3 build_noema.py [views] [--no-hair] [--save path]
Builds the full Noema character scene in Blender (bpy) and optionally renders views."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from noema_lib import *
from noema_materials import *
import build_body as B, build_outfit as O, scene_setup as S

def build(with_hair=True):
    sc = reset_scene()
    col('NOEMA'); col('Body', 'NOEMA'); col('Face', 'NOEMA'); col('Hair', 'NOEMA')
    col('Outfit_Top', 'NOEMA'); col('Outfit_Bottom', 'NOEMA'); col('Footwear', 'NOEMA'); col('Accessories', 'NOEMA')
    bm = B.make_body_materials(); om = O.make_outfit_materials(); ol = outline_mat()
    face_skin = toon('M_SkinFace', C['skin'], C['skin_shade'], rim=0.15, band=0.20)
    head = B.build_head('Body', bm); head.data.materials[0] = face_skin
    body = [head] + B.build_ears('Body', bm) + [B.build_neck('Body', bm), B.build_torso('Body', bm)] \
        + B.build_arms('Body', bm) + B.build_hands('Body', bm) + B.build_legs('Body', bm)
    for p in body: add_outline(p, ol, 0.0012)
    B.build_face(head, 'Face', bm)
    top = O.build_pullover('Outfit_Top', om, ol)
    top += O.build_sleeves('Outfit_Top', om, ol)
    top += O.build_pocket_emblem_strings(top[0], 'Outfit_Top', om, ol)
    bottom = O.build_skirt('Outfit_Bottom', om, ol) + O.build_socks('Outfit_Bottom', om, ol)
    feet = O.build_shoes('Footwear', om, ol)
    phones = O.build_headphones([top[0], top[2]], 'Accessories', om, ol)
    halo = O.build_halo('Accessories', om)
    hair = []
    if with_hair:
        import build_hair as H
        hair = H.build_hair(head, [head, bpy.data.objects['Neck'], top[0], top[2]] + [o for o in phones if 'Band' in o.name or 'Cup' in o.name]
                            + [bpy.data.objects['Sleeve_L'], bpy.data.objects['Sleeve_R']], 'Hair', ol)
    S.setup_render(sc); S.world(sc); S.lighting(); S.ground()
    return sc

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    sc = build(with_hair='--no-hair' not in args)
    if '--save' in args:
        bpy.ops.wm.save_as_mainfile(filepath=args[args.index('--save') + 1])
    views = [a for a in args if not a.startswith('--') and not a.endswith('.blend')]
    if views:
        out = os.environ.get('NOEMA_OUT', '/work/noema/renders/preview')
        res = tuple(int(v) for v in os.environ.get('NOEMA_RES', '560x700').split('x'))
        S.render_views(sc, out, names=views[0].split(','), res=res)
