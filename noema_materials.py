"""Toon (cel) material system for EEVEE: Diffuse -> ShaderToRGB -> constant ramp -> lit/shade blend + fresnel rim."""
import bpy

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    lin = [x/12.92 if x <= 0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return (*lin, 1.0)

PALETTE = {
    'skin': '#FCE6DC', 'skin_shade': '#EDB4AA', 'blush': '#F28C9A',
    'hair': '#D7D2F0', 'hair_shade': '#9C93D1', 'hair_tip': '#5ED6C8', 'hair_tip_shade': '#2E9C9F',
    'iris_top': '#1C3F5C', 'iris_mid': '#1F8F9A', 'iris_bot': '#7FF0DC', 'pupil': '#0D1B2A',
    'sclera': '#FFFFFF', 'lash': '#2A2140', 'brow': '#7A6FA8', 'mouth': '#B5596A',
    'hoodie': '#F1EBDD', 'hoodie_shade': '#C9BFAE', 'rib': '#E4DCCB',
    'skirt': '#232846', 'skirt_shade': '#141729', 'accent': '#3CCFC0', 'accent_shade': '#21877F',
    'sock': '#1D1B26', 'sock_shade': '#0D0C12', 'sock_band': '#B6AEE3',
    'shoe': '#F7F7F5', 'shoe_shade': '#C7C9D2', 'sole': '#E9E6EE', 'navy': '#2B3160',
    'metal': '#DADDE6', 'halo': '#FFE3A3', 'outline': '#2A2238',
}
C = {k: srgb(v) for k, v in PALETTE.items()}

def _base(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out

def toon(name, lit, shade, rim=0.25, rim_color=None, band=0.42, color_node_fn=None, spec=0.0):
    """Two-tone cel shader. color_node_fn(nt) -> (lit_socket, shade_socket) for textured variants."""
    m, nt, out = _base(name)
    N = nt.nodes; L = nt.links
    dif = N.new('ShaderNodeBsdfDiffuse'); s2r = N.new('ShaderNodeShaderToRGB')
    L.new(dif.outputs[0], s2r.inputs[0])
    bw = N.new('ShaderNodeRGBToBW'); L.new(s2r.outputs[0], bw.inputs[0])
    ramp = N.new('ShaderNodeMapRange'); ramp.inputs['From Min'].default_value = band - 0.03
    ramp.inputs['From Max'].default_value = band + 0.03; L.new(bw.outputs[0], ramp.inputs['Value'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    L.new(ramp.outputs[0], mix.inputs['Factor'])
    if color_node_fn:
        a, b = color_node_fn(nt); L.new(b, mix.inputs['A']); L.new(a, mix.inputs['B'])
    else:
        mix.inputs['A'].default_value = shade; mix.inputs['B'].default_value = lit
    col = mix.outputs['Result']
    if rim > 0:
        lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
        rr = N.new('ShaderNodeMapRange'); rr.inputs['From Min'].default_value = 0.62; rr.inputs['From Max'].default_value = 0.66
        L.new(lw.outputs['Facing'], rr.inputs['Value'])
        mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = rim
        L.new(rr.outputs[0], mul.inputs[0])
        # rim only on lit side
        mul2 = N.new('ShaderNodeMath'); mul2.operation = 'MULTIPLY'
        L.new(mul.outputs[0], mul2.inputs[0]); L.new(ramp.outputs[0], mul2.inputs[1])
        add = N.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'SCREEN'
        L.new(mul2.outputs[0], add.inputs['Factor']); L.new(col, add.inputs['A'])
        add.inputs['B'].default_value = rim_color or (1, 1, 1, 1)
        col = add.outputs['Result']
    if spec > 0:
        g = N.new('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value = 0.25
        s2 = N.new('ShaderNodeShaderToRGB'); L.new(g.outputs[0], s2.inputs[0])
        bw2 = N.new('ShaderNodeRGBToBW'); L.new(s2.outputs[0], bw2.inputs[0])
        st = N.new('ShaderNodeMapRange'); st.inputs['From Min'].default_value = 0.55; st.inputs['From Max'].default_value = 0.6
        L.new(bw2.outputs[0], st.inputs['Value'])
        sm = N.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; sm.inputs[1].default_value = spec
        L.new(st.outputs[0], sm.inputs[0])
        add2 = N.new('ShaderNodeMix'); add2.data_type = 'RGBA'; add2.blend_type = 'ADD'
        L.new(sm.outputs[0], add2.inputs['Factor']); L.new(col, add2.inputs['A']); add2.inputs['B'].default_value = (1, 1, 1, 1)
        col = add2.outputs['Result']
    em = N.new('ShaderNodeEmission'); L.new(col, em.inputs[0])
    L.new(em.outputs[0], out.inputs[0])
    return m

def flat(name, color, strength=1.0, alpha=1.0):
    """Unlit flat colour (decals, highlights, emissive accents)."""
    m, nt, out = _base(name)
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = color; em.inputs[1].default_value = strength
    if alpha < 1.0:
        tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
        mx.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])
        m.surface_render_method = 'BLENDED'
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    return m

def outline_mat():
    m = flat('M_Outline', C['outline'])
    m.use_backface_culling = True
    return m

def v_gradient(stops, attr='UVMap', axis=1, radial=False):
    """Return color_node_fn building a UV ramp (lit) and a darkened copy (shade)."""
    def fn(nt):
        N = nt.nodes; L = nt.links
        uv = N.new('ShaderNodeUVMap'); uv.uv_map = attr
        sep = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs[0], sep.inputs[0])
        cr = N.new('ShaderNodeValToRGB'); r = cr.color_ramp
        r.elements[0].position, r.elements[0].color = stops[0]
        r.elements[1].position, r.elements[1].color = stops[-1]
        for p, c in stops[1:-1]:
            e = r.elements.new(p); e.color = c
        L.new(sep.outputs[axis], cr.inputs[0])
        dark = N.new('ShaderNodeMix'); dark.data_type = 'RGBA'; dark.blend_type = 'MULTIPLY'
        dark.inputs['Factor'].default_value = 1.0
        L.new(cr.outputs[0], dark.inputs['A']); dark.inputs['B'].default_value = (0.62, 0.58, 0.82, 1)
        return cr.outputs[0], dark.outputs['Result']
    return fn

def iris_mat():
    """Anime iris: vertical gradient (dark top -> bright bottom), darker limbal ring, inner sparkle band."""
    m, nt, out = _base('M_Iris'); N = nt.nodes; L = nt.links
    uv = N.new('ShaderNodeUVMap'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs[0], sep.inputs[0])
    cr = N.new('ShaderNodeValToRGB'); r = cr.color_ramp
    r.elements[0].position, r.elements[0].color = 0.0, C['iris_bot']
    e = r.elements.new(0.45); e.color = C['iris_mid']
    r.elements[1].position, r.elements[1].color = 0.85, C['iris_top']
    L.new(sep.outputs[1], cr.inputs[0])
    # radial distance from uv centre for limbal ring
    sub = N.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = (0.5, 0.5, 0)
    L.new(uv.outputs[0], sub.inputs[0])
    ln = N.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; L.new(sub.outputs[0], ln.inputs[0])
    ring = N.new('ShaderNodeMapRange'); ring.inputs['From Min'].default_value = 0.40; ring.inputs['From Max'].default_value = 0.47
    L.new(ln.outputs['Value'], ring.inputs['Value'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    L.new(ring.outputs[0], mx.inputs['Factor']); L.new(cr.outputs[0], mx.inputs['A']); mx.inputs['B'].default_value = C['iris_top']
    em = N.new('ShaderNodeEmission'); L.new(mx.outputs['Result'], em.inputs[0]); L.new(em.outputs[0], out.inputs[0])
    return m

def stripe_mat(name, lit, shade, stripe, lo, hi, axis=1):
    """Cel material with a coloured band where UV[axis] is in [lo,hi] (skirt hem stripe, sock bands)."""
    def fn(nt):
        N = nt.nodes; L = nt.links
        uv = N.new('ShaderNodeUVMap'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs[0], sep.inputs[0])
        a = N.new('ShaderNodeMath'); a.operation = 'GREATER_THAN'; a.inputs[1].default_value = lo
        b = N.new('ShaderNodeMath'); b.operation = 'LESS_THAN'; b.inputs[1].default_value = hi
        L.new(sep.outputs[axis], a.inputs[0]); L.new(sep.outputs[axis], b.inputs[0])
        f = N.new('ShaderNodeMath'); f.operation = 'MULTIPLY'; L.new(a.outputs[0], f.inputs[0]); L.new(b.outputs[0], f.inputs[1])
        m1 = N.new('ShaderNodeMix'); m1.data_type = 'RGBA'; L.new(f.outputs[0], m1.inputs['Factor'])
        m1.inputs['A'].default_value = lit; m1.inputs['B'].default_value = stripe
        m2 = N.new('ShaderNodeMix'); m2.data_type = 'RGBA'; L.new(f.outputs[0], m2.inputs['Factor'])
        m2.inputs['A'].default_value = shade; m2.inputs['B'].default_value = tuple(c*0.65 for c in stripe[:3]) + (1,)
        return m1.outputs['Result'], m2.outputs['Result']
    return toon(name, lit, shade, color_node_fn=fn)

def add_outline(ob, mat, thickness=0.0016):
    """Inverted-hull outline: outward solidify with flipped normals + backface-culled dark material."""
    ob.data.materials.append(mat)
    idx = len(ob.data.materials) - 1
    s = ob.modifiers.new('Outline', 'SOLIDIFY')
    s.thickness = thickness; s.offset = 1.0; s.use_flip_normals = True; s.use_rim = False
    s.material_offset = idx; s.use_quality_normals = True
    return s
