"""
LIGA LAB - Macaron Charger Case
Gerador paramétrico (Blender 5.x / bpy).  Unidades: milímetros (1 BU = 1 mm).

Uso:
    python3 build.py            (bpy como módulo)  ou
    blender -b -P build.py

Gera: ../blender/macaron_charger_case.blend, ../stl/*.stl, ../report/checks.json
Todas as medidas não confirmadas estão no dicionário P - altere e rode novamente.
"""
import bpy, bmesh, math, json, os
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))

# ----------------------------------------------------------------- PARÂMETROS
P = dict(
    # carregador (H confirmada; demais provisórias)
    ch_H=54.7, ch_W=49.3, ch_T=28.0, ch_r=3.0,
    boss_W=34.0, boss_T=20.0, boss_r=6.0, boss_h=6.0,      # extensão plástica do plugue (estimada)
    pin_d=4.8, pin_L=19.0, pin_sp=19.0,                    # pinos Europlug (padrão)
    usb_port_w=13.0, usb_port_h=5.5,
    # capinha
    fit=0.3, wall=1.2, sleeve_H=54.7, sleeve_ro=8.0,       # sleeve_ro: raio externo dos cantos (curvatura do cabo)
    lip_w=2.0, lip_h=1.2,
    bump_r=1.0, bump_h=0.6,
    # cabo
    cable_d=4.0, cable_len=1000.0, pitch=4.5, cable_gap=0.05, tail_h=8.0, tail_drop=7.95,
    # guias
    band_h=3.0, band_t=1.6, flange_reach=5.5, zone_z0=6.0, zone_len=35.0,
    # conectores: (largura, espessura, comprimento plástico, comprimento metal)
    usba=(16.0, 8.0, 25.0, 12.0), usbc=(12.0, 6.5, 22.0, 8.0),
    clip_t=1.6, lip_over=1.0,
    # macaron
    shell_wall=2.0, clear_min=1.0, g=5.0, ring_wall=2.0, spig_t=1.6, spig_depth=3.0,
    bead=0.6, oval_min=0.85, tex_amp=0.22, ruffle=0.8, n_theta=192,
    monogram=True,
)

def D():
    d = dict(P)
    d['Wi'] = P['ch_W'] + 2*P['fit']; d['Ti'] = P['ch_T'] + 2*P['fit']; d['ri'] = P['ch_r'] + P['fit']
    d['Wo'] = d['Wi'] + 2*P['wall'];  d['To'] = d['Ti'] + 2*P['wall']
    d['ro'] = P['sleeve_ro']
    d['zone_z1'] = P['zone_z0'] + P['zone_len']
    d['cr'] = P['cable_d']/2
    d['coff'] = d['cr'] + P['cable_gap']            # offset do eixo do cabo em relação à face da capinha
    return d
d = D()

# ----------------------------------------------------------------- utilidades
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = 'METRIC'
    s.unit_settings.scale_length = 0.001
    s.unit_settings.length_unit = 'MILLIMETERS'

COLLS = {}
def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); COLLS[name] = c
    return COLLS[name]

def mk(name, verts, faces, c='Work'):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate(); me.update()
    ob = bpy.data.objects.new(name, me)
    coll(c).objects.link(ob)
    fix_normals(ob)
    return ob

def fix_normals(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free(); ob.data.update()

def rr_poly(W, T, r, n=10):
    cx, cy = W/2 - r, T/2 - r
    pts = []
    for k, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        for i in range(n+1):
            a = math.pi/2*k + math.pi/2*i/n
            pts.append((sx*cx + r*math.cos(a), sy*cy + r*math.sin(a)))
    return pts

def prism(name, poly, z0, z1, c='Work'):
    n = len(poly)
    v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    f = [list(range(n))[::-1], list(range(n, 2*n))]
    for i in range(n):
        j = (i+1) % n
        f.append([i, j, n+j, n+i])
    return mk(name, v, f, c)

def sweep(name, W, T, r, profile, n=10, c='Work'):
    """Varre um perfil fechado (d,z) ao redor de um retângulo arredondado deslocado de d."""
    rings = []
    for dd, z in profile:
        rings.append([(x, y, z) for x, y in rr_poly(W+2*dd, T+2*dd, r+dd, n)])
    m = len(rings[0]); k = len(rings)
    verts = [p for ring in rings for p in ring]
    faces = []
    for i in range(k):
        i2 = (i+1) % k
        for j in range(m):
            j2 = (j+1) % m
            faces.append([i*m+j, i*m+j2, i2*m+j2, i2*m+j])
    return mk(name, verts, faces, c)

def box(name, x0, x1, y0, y1, z0, z1, c='Work'):
    return prism(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, c)

def cyl(name, r, z0, z1, n=32, c='Work', center=(0, 0)):
    poly = [(center[0]+r*math.cos(2*math.pi*i/n), center[1]+r*math.sin(2*math.pi*i/n)) for i in range(n)]
    return prism(name, poly, z0, z1, c)

def sphere(name, r, loc, c='Work', seg=24):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg//2, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); coll(c).objects.link(ob)
    ob.location = loc; apply_tf(ob); return ob

def apply_tf(ob):
    M = Matrix.LocRotScale(ob.location, ob.rotation_euler.to_quaternion(), ob.scale)
    ob.data.transform(M)
    ob.location = (0, 0, 0); ob.rotation_euler = (0, 0, 0); ob.scale = (1, 1, 1)
    if M.determinant() < 0:
        ob.data.flip_normals()
    ob.data.update()

def boolean(target, cutter, op='DIFFERENCE', keep=False):
    m = target.modifiers.new('b', 'BOOLEAN'); m.operation = op; m.object = cutter; m.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    ev = target.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    target.modifiers.clear()
    old = target.data; target.data = me; bpy.data.meshes.remove(old)
    if not keep:
        bpy.data.objects.remove(cutter, do_unlink=True)
    fix_normals(target)
    return target

def union_all(target, others):
    for o in others:
        boolean(target, o, 'UNION')
    return target

def join(objs, name):
    bm = bmesh.new()
    for o in objs:
        me = o.data.copy(); me.transform(o.matrix_world); bm.from_mesh(me); bpy.data.meshes.remove(me)
    keep = objs[0]
    bm.to_mesh(keep.data); bm.free()
    keep.matrix_world = Matrix.Identity(4)
    for o in objs[1:]:
        bpy.data.objects.remove(o, do_unlink=True)
    keep.name = name; keep.data.name = name
    return keep

def move_to(ob, cname):
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll(cname).objects.link(ob)

def mat(name, rgb, rough=0.55, sss=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    if sss and 'Subsurface Weight' in b.inputs:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (1.0, 0.6, 0.5)
        b.inputs['Subsurface Scale'].default_value = 0.8
    m.diffuse_color = (*rgb, 1)
    return m

def setmat(ob, m):
    ob.data.materials.clear(); ob.data.materials.append(m)

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(((x+0.055)/1.055)**2.4 if x > 0.04045 else x/12.92 for x in c)

# ----------------------------------------------------------------- CARREGADOR (referência)
def build_charger():
    z0 = P['lip_h'] + 0.02              # carregador apoiado no lábio inferior da capinha
    body = prism('REF_Carregador_Xiaomi67W', rr_poly(P['ch_W'], P['ch_T'], P['ch_r']), z0, z0+P['ch_H'], 'Referencia')
    port = box('port', -P['usb_port_w']/2, P['usb_port_w']/2, -P['usb_port_h']/2, P['usb_port_h']/2, z0-1, z0+8)
    boolean(body, port)
    ztop = z0 + P['ch_H']
    boss = prism('boss', rr_poly(P['boss_W'], P['boss_T'], P['boss_r']), ztop-0.01, ztop+P['boss_h'], 'Referencia')
    pins = []
    for sx in (-1, 1):
        p = cyl('pin', P['pin_d']/2, ztop+P['boss_h']-0.5, ztop+P['boss_h']+P['pin_L']-1.0, 24, 'Referencia', (sx*P['pin_sp']/2, 0))
        tip = sphere('tip', P['pin_d']/2, (sx*P['pin_sp']/2, 0, ztop+P['boss_h']+P['pin_L']-1.0-0.01), 'Referencia', 16)
        tip.scale = (1, 1, 1)
        pins += [p, tip]
    plug = join([boss] + pins, 'REF_Plugue_extensao_e_pinos')
    move_to(body, 'Referencia'); move_to(plug, 'Referencia')
    return body, plug

# ----------------------------------------------------------------- CAPINHA
def build_sleeve():
    s = prism('P01_Capinha', rr_poly(d['Wo'], d['To'], d['ro']), 0, P['sleeve_H'])
    inner = prism('ci', rr_poly(d['Wi'], d['Ti'], d['ri']), P['lip_h'], P['sleeve_H']+5)
    boolean(s, inner)
    lip = prism('cl', rr_poly(d['Wi']-2*P['lip_w'], d['Ti']-2*P['lip_w'], max(0.5, d['ri']-P['lip_w'])), -1, P['lip_h']+0.5)
    boolean(s, lip)
    # chanfro de entrada na abertura superior
    ch = sweep('cch', d['Wi'], d['Ti'], d['ri'], [(0, P['sleeve_H']-0.8), (0.8, P['sleeve_H']+0.01), (0.8, P['sleeve_H']+2), (-0.5, P['sleeve_H']+2), (-0.5, P['sleeve_H']-0.8)])
    boolean(s, ch)
    bumps = []
    for zb in bump_z():
        for sy in (-1, 1):
            bumps.append(sphere('bump', P['bump_r'], (0, sy*(d['To']/2 + P['bump_h'] - P['bump_r']), zb), seg=20))
    union_all(s, bumps)
    return s

def bump_z():
    return [1.5, d['zone_z1'] + P['zone_z0'] - 1.5]

# ----------------------------------------------------------------- GUIAS
def guide_profile(top=False):
    """Perfil (d, z) da guia. d = afastamento da face externa da capinha. Flange inferior a 45 graus (sem suporte)."""
    f, bt, br, z0, rad = P['fit'], P['band_t'], P['flange_reach'], P['zone_z0'], 1.2
    zb = z0 - 2*rad
    zA = zb - ((br - rad) - (f + bt))
    pr = [(f+0.5, 0.0), (f+bt, 0.0), (f+bt, zA)]
    for i in range(0, 9):
        a = -math.pi/2 + math.pi*i/8
        pr.append((br-rad + rad*math.cos(a), z0-rad + rad*math.sin(a)))
    pr += [(f+0.4, z0), (f, z0-0.4), (f, 0.5)]
    if top:
        H = d['zone_z1'] + z0
        pr = [(x, H - z) for x, z in pr][::-1]
    return pr

def build_guides():
    gb = sweep('P02_Guia_inferior_com_docas', d['Wo'], d['To'], d['ro'], guide_profile(False))
    gt = sweep('P03_Guia_superior', d['Wo'], d['To'], d['ro'], guide_profile(True))
    for g, zb in ((gb, bump_z()[0]), (gt, bump_z()[1])):
        for sy in (-1, 1):
            c = cyl('gr', P['bump_r']+0.3, -8, 8, 24, center=(0, 0))
            c.rotation_euler = (0, math.pi/2, 0); c.location = (0, sy*(d['To']/2 + P['bump_h'] - P['bump_r']), zb); apply_tf(c)
            boolean(g, c)
    return gb, gt

# ----------------------------------------------------------------- CABO / CONECTORES
def perim_point(s, rc):
    """Ponto no contorno (retângulo arredondado, eixo do cabo), partindo do início do canto (+x,+y), sentido anti-horário."""
    a, b = d['Wo']/2 - d['ro'], d['To']/2 - d['ro']
    segs = [('arc', (a, b), 0.0), ('lin', (a, b+rc), (-a, b+rc)),
            ('arc', (-a, b), math.pi/2), ('lin', (-a-rc, b), (-a-rc, -b)),
            ('arc', (-a, -b), math.pi), ('lin', (-a, -b-rc), (a, -b-rc)),
            ('arc', (a, -b), 1.5*math.pi), ('lin', (a+rc, -b), (a+rc, b))]
    L = [math.pi/2*rc, 2*a, math.pi/2*rc, 2*b, math.pi/2*rc, 2*a, math.pi/2*rc, 2*b]
    Pm = sum(L)
    s = s % Pm
    for seg, l in zip(segs, L):
        if s <= l + 1e-9:
            if seg[0] == 'arc':
                ang = seg[2] + s/rc
                return (seg[1][0]+rc*math.cos(ang), seg[1][1]+rc*math.sin(ang))
            t = s/l if l else 0
            return (seg[1][0]+(seg[2][0]-seg[1][0])*t, seg[1][1]+(seg[2][1]-seg[1][1])*t)
        s -= l
    return segs[-1][2]

def perimeter(rc):
    a, b = d['Wo']/2 - d['ro'], d['To']/2 - d['ro']
    return 2*math.pi*rc + 4*a + 4*b

def bezier(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n+1):
        t = i/n
        out.append(tuple((1-t)**3*p0[k] + 3*(1-t)**2*t*p1[k] + 3*(1-t)*t**2*p2[k] + t**3*p3[k] for k in range(3)))
    return out

def polylen(pts):
    return sum((Vector(pts[i+1])-Vector(pts[i])).length for i in range(len(pts)-1))

def min_bend_radius(pts):
    rmin = 1e9
    for i in range(1, len(pts)-1):
        a, b, c = Vector(pts[i-1]), Vector(pts[i]), Vector(pts[i+1])
        ab, bc, ca = (b-a).length, (c-b).length, (a-c).length
        area2 = (b-a).cross(c-a).length
        if area2 > 1e-9:
            rmin = min(rmin, ab*bc*ca/(2*area2))
    return rmin

def connector_x(spec, side):
    w, t, lp, lm = spec
    base_out = d['Wo']/2 + P['flange_reach'] + 0.5 + P['clip_t']     # face externa da placa-base
    return side*(base_out + P['fit'] + t/2)

def plan_cable():
    rc = d['ro'] + d['coff']
    Pm = perimeter(rc)
    a, b = d['Wo']/2 - d['ro'], d['To']/2 - d['ro']
    zs = P['zone_z0'] + d['coff']                       # primeira volta
    zmax = d['zone_z1'] - d['coff']                     # topo útil
    xA = connector_x(P['usba'], +1); xC = connector_x(P['usbc'], -1)
    exitA = (xA, 0.0, zs + P['tail_drop'])
    p_start = (a+rc, b, zs)
    h = P['tail_h']
    tailA = bezier(exitA, (xA, 0, exitA[2]-h), (a+rc, b-h, zs), p_start)
    partial = math.pi*rc + 2*a                          # do início do canto (+,+) até o fim do canto (-,+)
    best = None
    for k in range(0, 20):
        s_end = k*Pm + partial
        z_end = zs + P['pitch']*s_end/Pm
        if z_end > zmax + 1e-6:
            break
        pe = (-a-rc, b, z_end)
        exitC = (xC, 0.0, z_end - P['tail_drop'])
        tailC = bezier(pe, (-a-rc, b-h, z_end), (xC, 0, exitC[2]+h), exitC)
        nseg = max(50, int(s_end))
        hel = []
        for i in range(nseg+1):
            s = s_end*i/nseg
            x, y = perim_point(s, rc)
            hel.append((x, y, zs + P['pitch']*s/Pm))
        L = polylen(tailA) + polylen(hel) + polylen(tailC)
        cand = dict(k=k, turns=s_end/Pm, s_end=s_end, z_end=z_end, exitA=exitA, exitC=exitC,
                    path=tailA[:-1] + hel + tailC[1:], L=L, L_helix=polylen(hel),
                    L_tails=polylen(tailA)+polylen(tailC), rbend_tails=min(min_bend_radius(tailA), min_bend_radius(tailC)))
        if best is None or L <= P['cable_len']:
            if L <= P['cable_len'] or best is None:
                best = cand
        cap = cand
    best['capacity_max'] = cap['L']
    best['turn_len'] = Pm; best['rc'] = rc
    best['n_turn_max_geom'] = (zmax - zs)/P['pitch']
    best['slack'] = P['cable_len'] - best['L']
    return best

def build_cable(plan):
    cu = bpy.data.curves.new('cabo', 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); pts = plan['path']
    sp.points.add(len(pts)-1)
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1)
    cu.bevel_depth = d['cr']; cu.bevel_resolution = 4; cu.use_fill_caps = True
    ob = bpy.data.objects.new('REF_Cabo_USB_A_C', cu); coll('Referencia').objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    ob = bpy.data.objects.new('REF_Cabo_USB_A_C', me); coll('Referencia').objects.link(ob)
    return ob

def build_connector(name, spec, x, zr, up):
    """Conector: plástico (preso pela presilha) + metal (livre). zr = cota da traseira (saída do cabo).
    up=True -> metal aponta +z."""
    w, t, lp, lm = spec
    s = 1 if up else -1
    zp0, zp1 = sorted((zr, zr + s*lp))
    zm0, zm1 = sorted((zr + s*lp, zr + s*(lp+lm)))
    pl = prism(name+'_pl', [(x+px, py) for px, py in rr_poly(t, w, min(2.5, t/2-0.5))], zp0, zp1, 'Referencia')
    mt = prism(name+'_mt', [(x+px, py) for px, py in rr_poly(t*0.55, w*0.75, 0.6)], zm0-0.01, zm1, 'Referencia')
    o = join([pl, mt], name)
    move_to(o, 'Referencia')
    return o, (zp0, zp1), (zm0, zm1)

def build_dock(gb, spec, side, zc0, zc1, leg):
    """Berço com presilhas para o corpo plástico do conector."""
    w, t, lp, lm = spec
    ct, lo, f = P['clip_t'], P['lip_over'], P['fit']
    xb0 = d['Wo']/2 + P['flange_reach'] + 0.5
    xb1 = xb0 + ct
    xh1 = xb1 + f + t                                    # face externa do conector
    xl0, xl1 = xh1 + f, xh1 + f + 1.25
    hw = w/2 + f
    parts = [box('db', xb0, xb1, -hw-ct, hw+ct, zc0, zc1)]
    for sy in (-1, 1):
        parts.append(box('dw', xb1-0.01, xl1, *sorted((sy*hw, sy*(hw+ct))), zc0, zc1))
        lipy = sorted((sy*(hw-lo), sy*(hw+0.01)))
        lp_ = prism('dl', [(xl0, lipy[0]), (xl1, lipy[0]), (xl1, lipy[1]), (xl0+0.0, lipy[1])], zc0, zc1)
        parts.append(lp_)
    # ligação com a flange
    xs = d['Wo']/2 + P['fit'] + P['band_t']
    if leg == 'full':
        parts.append(box('dbr', xs-0.3, xb0+0.5, -hw-ct, hw+ct, 1.5+1.0, P['zone_z0']-0.2))
    else:
        cable_out = d['Wo']/2 + P['cable_d'] + P['cable_gap'] + 0.35
        parts.append(box('dbr', xs-0.3, xb0+0.5, -hw-ct, -2.5, 2.5, P['zone_z0']-0.2))
        parts.append(box('dleg', cable_out, xb0+0.5, -hw-ct, -2.5, 2.5, zc0+3.0))
        parts.append(box('dwall', xb1-0.01, xl1, -hw-ct, -hw, 2.5, zc0+0.5))
    cuts = [p[1] for p in parts if isinstance(p, tuple)]
    solids = [p for p in parts if not isinstance(p, tuple)]
    if side < 0:
        for o in solids + cuts:
            o.scale = (-1, 1, 1); apply_tf(o); fix_normals(o)
    base = solids[0]
    union_all(base, solids[1:])
    for c in cuts:
        boolean(base, c)
    boolean(gb, base, 'UNION')

# ----------------------------------------------------------------- MACARON
def fmap(r, Rc, delta):
    rt = max(4.0*delta, 1e-6)
    r = np.asarray(r, float)
    u = np.clip(r/rt, 0, 1)
    return r - delta*(3*u**2 - 2*u**3)

def r_of(x, y, Rc, delta, iters=40):
    x = np.abs(x); y = np.abs(y)
    lo = np.zeros_like(x); hi = np.full_like(x, 200.0)
    for _ in range(iters):
        mid = (lo+hi)/2
        fm = np.maximum(fmap(mid, Rc, delta), 1e-9)
        G = (x/fm)**2 + (y/np.maximum(mid, 1e-9))**2 - 1
        lo = np.where(G > 0, mid, lo); hi = np.where(G > 0, hi, mid)
    return hi

def zin(r, Rc, Hd, p, g):
    q = np.clip(1 - (np.clip(r, 0, None)/Rc)**p, 0, None)
    return g + Hd*q**(1/p)

def optimize_cavity(pts):
    """pts: Nx3 em coordenadas do conjunto antes do deslocamento c (Y = altura do carregador)."""
    g = P['g']; cl = P['clear_min'] + 0.4
    # redução: grade de 1 mm em xy guardando |z| máximo
    key = np.round(pts[:, :2]).astype(int)
    order = np.lexsort((np.abs(pts[:, 2]), key[:, 1], key[:, 0]))
    k2 = key[order]; last = np.ones(len(order), bool); last[:-1] = np.any(k2[1:] != k2[:-1], axis=1)
    red = pts[order][last]
    X, Y0, Z = red[:, 0], red[:, 1], np.abs(red[:, 2])
    best = None
    for p in (2.5, 3.0, 4.0):
        for kk in (1.0, 0.95, 0.9, 0.85):
            if kk < P['oval_min']:
                continue
            for c in np.arange(25, 46, 0.5):
                Y = Y0 - c
                for Rc in np.arange(36, 62, 0.25):
                    delta = Rc*(1-kk)
                    r = r_of(X, Y, Rc, delta)
                    if np.max(r) + cl > Rc:
                        continue
                    # deslocamentos de folga (r, z)
                    need = 0
                    ok = True
                    for dr, dz in ((cl, 0), (0, cl), (0.71*cl, 0.71*cl)):
                        rr = r + dr; zz = Z + dz
                        if np.any(rr >= Rc):
                            ok = False; break
                        s = (1 - (rr/Rc)**p)**(1/p)
                        req = np.where(zz > g, (zz - g)/np.maximum(s, 1e-6), 0)
                        need = max(need, req.max())
                    if not ok:
                        continue
                    Hd = need
                    vol = Rc*(Rc*kk)*(g + Hd + P['shell_wall'])
                    if best is None or vol < best['vol']:
                        best = dict(p=p, k=kk, c=float(c), Rc=float(Rc), Hd=float(Hd), vol=float(vol), delta=float(delta))
                    break   # menor Rc viável para este (p,k,c) - Rc maior só diminui Hd; testa mais alguns
    # refinamento: para o melhor (p,k,c) testar Rc maiores (trade-off espessura/diâmetro)
    return best

def refine_cavity(pts, best):
    g = P['g']; cl = P['clear_min'] + 0.4
    X, Y, Z = pts[:, 0], pts[:, 1] - best['c'], np.abs(pts[:, 2])
    p, kk = best['p'], best['k']
    out = []
    for Rc in np.arange(best['Rc'], best['Rc']+10, 0.25):
        delta = Rc*(1-kk)
        r = r_of(X, Y, Rc, delta)
        need = 0; ok = True
        for dr, dz in ((cl, 0), (0, cl), (0.71*cl, 0.71*cl)):
            rr = r + dr; zz = Z + dz
            if np.any(rr >= Rc):
                ok = False; break
            s = (1 - (rr/Rc)**p)**(1/p)
            need = max(need, np.where(zz > g, (zz-g)/np.maximum(s, 1e-6), 0).max())
        if ok:
            out.append((Rc, need, Rc*Rc*kk*(g+need+P['shell_wall'])))
    Rc, Hd, vol = min(out, key=lambda t: t[2])
    best.update(Rc=float(Rc), Hd=float(Hd), vol=float(vol), delta=float(Rc*(1-kk)))
    return best

def revolve(name, prof, cav, c='Work', nth=None, disp=None):
    """Revolve perfil fechado (r,z) (r>=0) com mapeamento oval. disp(i_prof, theta, x,y,z)-> deslocamento radial."""
    nth = nth or P['n_theta']
    Rc, delta = cav['Rc'], cav['delta']
    verts, faces, idx = [], [], []
    for i, (r, z) in enumerate(prof):
        if r < 1e-6:
            idx.append([len(verts)]*nth); verts.append((0, 0, z)); continue
        row = []
        fr = float(fmap(r, Rc, delta))
        for j in range(nth):
            th = 2*math.pi*j/nth
            x, y = fr*math.cos(th), r*math.sin(th)
            if disp:
                dx, dy, dz = disp(i, th, x, y, z, r)
                x, y, zz = x+dx, y+dy, z+dz
            else:
                zz = z
            row.append(len(verts)); verts.append((x, y, zz))
        idx.append(row)
    n = len(prof)
    for i in range(n):
        i2 = (i+1) % n
        for j in range(nth):
            j2 = (j+1) % nth
            q = [idx[i][j], idx[i][j2], idx[i2][j2], idx[i2][j]]
            qq = []
            for v in q:
                if v not in qq:
                    qq.append(v)
            if len(qq) >= 3:
                faces.append(qq)
    return mk(name, verts, faces, c)

def offset_curve(rz, dist):
    out = []
    n = len(rz)
    for i in range(n):
        a = np.array(rz[max(0, i-1)]); b = np.array(rz[min(n-1, i+1)])
        t = b - a; t /= np.linalg.norm(t)
        nrm = np.array([t[1], -t[0]])       # perfil percorrido do centro para fora -> normal p/ fora (cima)
        out.append(tuple(np.array(rz[i]) + dist*nrm))
    return out

def shell_profile(cav):
    Rc, Hd, p, g = cav['Rc'], cav['Hd'], cav['p'], P['g']
    sp, dep, w = P['spig_t'], P['spig_depth'], P['shell_wall']
    # interior: do centro (r=0) até a borda
    rs = [Rc*(1-(1-t)**1.6) for t in np.linspace(0, 1, 60)]
    inner = [(r, float(zin(r, Rc, Hd, p, g))) for r in rs]
    inner[-1] = (Rc, g)
    w = w*1.18
    outer = offset_curve(inner, -w)          # interior percorrido 0->Rc; normal calculada aponta para baixo -> inverter
    outer = offset_curve(inner, w) if outer[0][1] < inner[0][1] else outer
    outer = [(max(0.0, r), z) for r, z in outer]
    outer[0] = (0.0, outer[0][1])
    zflat = outer[0][1] - 0.5
    outer = [(r, min(z, zflat)) for r, z in outer]
    # cortar parte externa abaixo de g+3 e emendar com o "pé"
    outer = [(r, z) for r, z in outer if z > g + 4.0 and r < Rc + 4.2]
    # pé + assento cônico 45° (autossuportado na impressão, autocentrante no anel)
    foot = [(Rc+4.5, g+3.7), (Rc+5.1, g+3.2), (Rc+5.35, g+2.5), (Rc+5.15, g+1.7), (Rc+4.8, g+1.4), (Rc+sp+1.4, g+1.4)]
    bead_z = g - dep/2
    spig = [(Rc+sp, g), (Rc+sp, bead_z+0.6), (Rc+sp+P['bead'], bead_z), (Rc+sp, bead_z-0.6),
            (Rc+sp, g-dep+0.4), (Rc+sp-0.4, g-dep), (Rc+0.4, g-dep), (Rc, g-dep+0.4)]
    # laço fechado: centro externo -> borda externa -> pé -> espiga -> interior (de fora p/ centro)
    loop = outer + foot + spig + inner[::-1]
    # remover pontos duplicados consecutivos
    clean = []
    for pnt in loop:
        if not clean or abs(pnt[0]-clean[-1][0]) + abs(pnt[1]-clean[-1][1]) > 1e-4:
            clean.append(pnt)
    if abs(clean[0][0]-clean[-1][0]) + abs(clean[0][1]-clean[-1][1]) < 1e-4:
        clean.pop()
    nfoot0 = len(outer); nfoot1 = nfoot0 + len(foot)
    ndome = len(outer)
    return clean, ndome, (nfoot0, nfoot1)

def ring_profile(cav):
    Rc, g0 = cav['Rc'], P['g']; g = g0 - 0.05
    ri = Rc + P['spig_t'] + P['fit']
    ro = ri + P['ring_wall']
    bz = g0 - P['spig_depth']/2
    gd = P['bead'] + 0.15
    pr = [(ro-0.3, -g0-1.35), (ro, -g0-0.95), (ro+0.45, -g*0.4), (ro+0.5, 0), (ro+0.45, g*0.4), (ro, g0+0.95), (ro-0.3, g0+1.35),
          (Rc+P['spig_t']+1.4+0.07, g0+1.35), (ri, g0+0.25), (ri, bz+0.8), (ri+gd*0.5, bz+0.6), (ri+gd, bz+0.2), (ri+gd, bz-0.2), (ri+gd*0.5, bz-0.6), (ri, bz-0.8),
          (ri, -bz+0.8), (ri+gd*0.5, -bz+0.6), (ri+gd, -bz+0.2), (ri+gd, -bz-0.2), (ri+gd*0.5, -bz-0.6), (ri, -bz-0.8), (ri, -g0-0.25), (Rc+P['spig_t']+1.4+0.07, -g0-1.35)]
    return pr, ri, ro

def build_macaron(cav, top=True):
    prof, ndome, (f0, f1) = shell_profile(cav)
    g = P['g']
    amp, ruf = P['tex_amp'], P['ruffle']
    def disp(i, th, x, y, z, r):
        if i < ndome and r > 1e-6:
            # textura fina: ruído aplicado na normal aproximada (para cima/para fora)
            n = noise.noise(Vector((x*0.55, y*0.55, z*0.55 + (0 if top else 50))))
            n2 = noise.noise(Vector((x*1.6, y*1.6, z*1.6 + 7)))
            a = amp*(0.5 + 0.35*n + 0.15*n2)
            return (0, 0, a) if r < cav['Rc']*0.6 else (a*0.6*x/max(math.hypot(x, y), 1e-6), a*0.6*y/max(math.hypot(x, y), 1e-6), a*0.8)
        if f0 <= i < f1:
            # pé crespo e irregular
            q = noise.noise(Vector((math.cos(th)*6, math.sin(th)*6, z*1.3 + (0 if top else 30))))
            q2 = noise.noise(Vector((math.cos(th)*17, math.sin(th)*17, z*2.5 + 11)))
            a = ruf*(0.55 + 0.45*q + 0.35*q2)
            a = max(a, 0.0)
            hh = math.hypot(x, y)
            return (a*x/hh, a*y/hh, 0)
        return (0, 0, 0)
    name = 'P05_Casquinha_superior' if top else 'P06_Casquinha_inferior'
    sh = revolve(name, prof, cav, disp=disp)
    # fendas nas espigas -> 8 travas flexíveis
    Rc = cav['Rc']
    for j in range(8):
        th = 2*math.pi*(j+0.5)/8
        b = box('slot', -0.8, 0.8, Rc-3, Rc+6, g-P['spig_depth']-1, g-P['spig_depth']+2.2)
        b.rotation_euler = (0, 0, th - math.pi/2); apply_tf(b)
        # ajustar ao oval: escala em x
        for v in b.data.vertices:
            rr = math.hypot(v.co.x, v.co.y)
        b.data.update()
        sx = float(fmap(Rc, Rc, cav['delta']))/Rc
        b.scale = (sx, 1, 1); apply_tf(b)
        boolean(sh, b)
    # postes de apoio (berço)
    for (px, py, ztop) in cav['posts']:
        zbase = float(zin(r_of(np.array([px]), np.array([py]), Rc, cav['delta'])[0], Rc, cav['Hd'], cav['p'], g)) + 0.8
        c = cyl('post', 2.5, ztop, zbase, 24, center=(px, py))
        boolean(sh, c, 'UNION')
    if top and P['monogram']:
        add_monogram(sh, cav)
    if not top:
        sh.scale = (1, 1, -1); apply_tf(sh); fix_normals(sh)
    return sh

def add_monogram(sh, cav):
    cu = bpy.data.curves.new('lg', 'FONT'); cu.body = 'LG'; cu.size = 13.0; cu.extrude = 2.0
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.space_character = 0.9
    ob = bpy.data.objects.new('lg', cu); coll('Work').objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    t = bpy.data.objects.new('lgm', me); coll('Work').objects.link(t)
    # topo plano externo
    vz = [v.co.z for v in sh.data.vertices]
    ztop = max(vz) - P['tex_amp']*0.9
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bm.to_mesh(me); bm.free()
    t.location = (0, 0, ztop - 0.6 + 0.0 - (-2.0)); apply_tf(t)  # texto com extrude ±2 -> base em ztop-0.6
    fix_normals(t)
    boolean(sh, t)

def build_ring(cav):
    pr, ri, ro = ring_profile(cav)
    def disp(i, th, x, y, z, r):
        if r > ro - 0.35:
            q = noise.noise(Vector((math.cos(th)*4, math.sin(th)*4, z*0.8)))
            a = 0.18*(0.5+0.5*q)
            hh = math.hypot(x, y); return (a*x/hh, a*y/hh, 0)
        return (0, 0, 0)
    return revolve('P04_Anel_recheio', pr, cav, disp=disp)

# ----------------------------------------------------------------- CHECAGENS
def bvh(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm); bm.free(); return t

def manifold_report(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    # duplicados
    nv = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    dup = nv - len(bm.verts)
    vol = bm.calc_volume(signed=True)
    bm.free()
    return dict(non_manifold_edges=nm, boundary_edges=bnd, duplicate_verts=dup, volume_mm3=round(vol, 1),
                normals_outward=bool(vol > 0), verts=nv)

def min_dist(a, b, n=6000):
    """Distância mínima aproximada entre superfícies (amostra vértices de a contra b e vice-versa)."""
    ta, tb = bvh(a), bvh(b)
    best = 1e9
    for src, tgt in ((a, tb), (b, ta)):
        vs = src.data.vertices
        step = max(1, len(vs)//n)
        mw = src.matrix_world
        for i in range(0, len(vs), step):
            loc, nrm, idx, dist = tgt.find_nearest(mw @ vs[i].co)
            if dist is not None and dist < best:
                best = dist
    return best

def inside(ob_tree, p):
    """ponto dentro de malha fechada: raio em +z, conta interseções"""
    cnt = 0; o = Vector(p); dirv = Vector((0.0123, 0.0071, 1)).normalized()
    while True:
        hit = ob_tree.ray_cast(o, dirv)
        if hit[0] is None:
            break
        cnt += 1; o = hit[0] + dirv*1e-4
        if cnt > 200:
            break
    return cnt % 2 == 1

# ----------------------------------------------------------------- MAIN
def main():
    clear_scene()
    rep = dict(params=P, derived={k: d[k] for k in ('Wi', 'Ti', 'Wo', 'To', 'ri', 'ro', 'zone_z1', 'coff')})
    charger, plug = build_charger()
    sleeve = build_sleeve()
    gb, gt = build_guides()
    plan = plan_cable()
    cable = build_cable(plan)
    # conectores e docas
    wa, ta, lpa, lma = P['usba']; wc, tc, lpc, lmc = P['usbc']
    xA = connector_x(P['usba'], +1); xC = connector_x(P['usbc'], -1)
    conA, plA, mtA = build_connector('REF_Conector_USB_A', P['usba'], xA, plan['exitA'][2], True)
    conC, plC, mtC = build_connector('REF_Conector_USB_C', P['usbc'], xC, plan['exitC'][2], False)
    build_dock(gb, P['usba'], +1, plA[0]-0.3, plA[1]+0.3, 'leg')
    build_dock(gb, P['usbc'], -1, max(0.0, plC[0]-0.3), plC[1]+0.3, 'full')
    for o in (sleeve, gb, gt):
        move_to(o, 'Pecas_imprimiveis')

    # --------- orientação: horizontal (eixo do macaron = espessura do carregador)
    R = Matrix.Rotation(math.radians(-90), 4, 'X')
    contents = [charger, plug, sleeve, gb, gt, cable, conA, conC]
    pts = []
    for o in contents:
        for v in o.data.vertices:
            pts.append(tuple(R @ v.co))
    pts = np.array(pts)
    # comparação com orientação vertical (eixo = altura do carregador)
    ptsV = np.array([tuple(v.co) for o in contents for v in o.data.vertices])
    vert_info = dict(
        footprint_xy=[float(np.ptp(ptsV[:, 0])), float(np.ptp(ptsV[:, 1]))],
        axial_len=float(np.ptp(ptsV[:, 2])),
    )
    vert_info['est_thickness'] = vert_info['axial_len'] + 2*(P['clear_min'] + P['shell_wall']) + 2
    vert_info['est_diameter'] = float(np.max(np.hypot(ptsV[:, 0], ptsV[:, 1])))*2 + 2*(P['clear_min']+P['shell_wall']+3.9)
    cav = optimize_cavity(pts)
    cav = refine_cavity(pts, cav)
    c = cav['c']
    T = Matrix.Translation((0, -c, 0)) @ R
    for o in contents:
        o.data.transform(T); o.data.update()
    # postes: sob a face da capinha acima da guia superior e sob a banda inferior
    zf = d['To']/2
    yA = (P['sleeve_H'] + d['zone_z1'] + 6.0)/2 - c    # região livre da capinha acima da guia superior
    yB = P['band_h']/2 - c
    posts = [(-14.0, yA, zf + 0.5), (14.0, yA, zf + 0.5)]
    cav['posts'] = [(x, y, z) for x, y, z in posts]
    top = build_macaron(cav, True)
    # casquinha inferior: mesma geometria espelhada (postes iguais por simetria)
    bot = build_macaron(cav, False)
    ring = build_ring(cav)
    for o in (top, bot, ring):
        move_to(o, 'Pecas_imprimiveis')

    # --------- materiais
    M = dict(pink=mat('Rosa_pastel_PETG', srgb('#F2B8C6'), 0.75, 0.15), cream=mat('Creme_PETG', srgb('#F4E9D3'), 0.6, 0.2),
             sleeve=mat('Cinza_claro_PETG', srgb('#D9D6D2'), 0.5), guide=mat('Branco_PETG', srgb('#F7F5F2'), 0.5),
             charger=mat('Carregador_branco', srgb('#F3F3F1'), 0.35), metal=mat('Metal', (0.7, 0.7, 0.72), 0.25),
             cable=mat('Cabo_branco', srgb('#EDEDED'), 0.45))
    M['metal'].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1.0
    for o, m in ((top, 'pink'), (bot, 'pink'), (ring, 'cream'), (sleeve, 'sleeve'), (gb, 'guide'), (gt, 'guide'),
                 (charger, 'charger'), (plug, 'charger'), (cable, 'cable'), (conA, 'charger'), (conC, 'charger')):
        setmat(o, M[m])
    for o in (top, bot, ring, gb, gt, sleeve, cable, conA, conC, charger, plug):
        for pgn in o.data.polygons:
            pgn.use_smooth = o in (top, bot, ring, cable)

    # --------- checagens
    printable = [sleeve, gb, gt, ring, top, bot]
    allparts = printable + [charger, plug, cable, conA, conC]
    rep['mesh'] = {o.name: manifold_report(o) for o in printable}
    pairs = {}
    for i in range(len(allparts)):
        for j in range(i+1, len(allparts)):
            a, b = allparts[i], allparts[j]
            ov = bvh(a).overlap(bvh(b))
            pairs[f'{a.name} x {b.name}'] = len(ov)
    rep['interference_face_pairs'] = pairs
    # folgas mínimas
    rep['clearances'] = {
        'cabo-casquinha_sup': min_dist(cable, top), 'cabo-casquinha_inf': min_dist(cable, bot),
        'pinos-casquinha_sup': min_dist(plug, top), 'pinos-casquinha_inf': min_dist(plug, bot),
        'pinos-anel': min_dist(plug, ring),
        'conectorA-casquinhas': min(min_dist(conA, top), min_dist(conA, bot)),
        'conectorC-casquinhas': min(min_dist(conC, top), min_dist(conC, bot)),
        'guia_inf-casquinhas': min(min_dist(gb, top), min_dist(gb, bot), min_dist(gb, ring)),
        'guia_sup-casquinhas': min(min_dist(gt, top), min_dist(gt, bot), min_dist(gt, ring)),
        'carregador-casquinhas': min(min_dist(charger, top), min_dist(charger, bot)),
        'capinha-casquinhas': min(min_dist(sleeve, top), min_dist(sleeve, bot)),
        'cabo-capinha': min_dist(cable, sleeve), 'cabo-guia_inf': min_dist(cable, gb), 'cabo-guia_sup': min_dist(cable, gt),
        'carregador-capinha': min_dist(charger, sleeve),
    }
    # espessura de parede da casquinha (amostra)
    tt = bvh(top)
    thick = []
    for v in list(top.data.vertices)[::7]:
        if v.co.z > P['g'] + 4 and v.normal.z > 0.2 and math.hypot(v.co.x, v.co.y) > 22:
            hit = tt.ray_cast(v.co - v.normal*0.01, -v.normal)
            if hit[0] is not None:
                thick.append((hit[0]-v.co).length)
    rep['shell_wall_min_sampled'] = float(min(thick)) if thick else None
    rep['shell_wall_p5_sampled'] = float(np.percentile(thick, 5)) if thick else None
    # dimensões globais
    allv = np.array([tuple(v.co) for o in (top, bot, ring) for v in o.data.vertices])
    rep['macaron_envelope'] = dict(x=float(np.ptp(allv[:, 0])), y=float(np.ptp(allv[:, 1])), z=float(np.ptp(allv[:, 2])))
    rep['orientation'] = dict(chosen='horizontal (espessura do carregador alinhada ao eixo do macaron)',
                              horizontal_thickness=rep['macaron_envelope']['z'], vertical_estimate=vert_info)
    rep['cavity'] = {k: v for k, v in cav.items()}
    rep['cable'] = {k: (v if not isinstance(v, (list, tuple)) or k in ('exitA', 'exitC') else None) for k, v in plan.items() if k != 'path'}
    rep['cable']['min_bend_radius_helix'] = plan['rc']
    rep['cable']['min_bend_radius_tails'] = plan['rbend_tails']
    rep['part_dims'] = {}
    for o in printable + [charger, plug]:
        vv = np.array([tuple(v.co) for v in o.data.vertices])
        rep['part_dims'][o.name] = [round(float(x), 2) for x in np.ptp(vv, axis=0)]
    # salvar transform info p/ renders
    rep['assembly_transform_c'] = c
    os.makedirs(os.path.join(ROOT, 'report'), exist_ok=True)
    with open(os.path.join(ROOT, 'report', 'checks.json'), 'w') as fh:
        json.dump(rep, fh, indent=2, ensure_ascii=False, default=float)

    # --------- coleção Montado já está; criar cópias para impressão e STLs
    export_stls(printable, cav)
    build_coupons(cav)
    # remover coleção de trabalho
    w = COLLS.get('Work')
    if w:
        for o in list(w.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(w)
    # texto do script embutido para editar
    tx = bpy.data.texts.new('build.py'); tx.from_string(open(__file__).read())
    tx2 = bpy.data.texts.new('PARAMETROS.json'); tx2.from_string(json.dumps(P, indent=2))
    bpy.context.scene['LIGA_LAB_params'] = json.dumps(P)
    os.makedirs(os.path.join(ROOT, 'blender'), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'blender', 'macaron_charger_case.blend'), compress=True)
    print(json.dumps({k: rep[k] for k in ('macaron_envelope', 'clearances', 'interference_face_pairs', 'mesh', 'shell_wall_min_sampled')}, indent=1, default=float))
    print('CAV', cav); print('CABLE', rep['cable'])

PRINT_ORIENT = {
    'P01_Capinha': ('lábio inferior na mesa', None),
    'P02_Guia_inferior_com_docas': ('banda na mesa, docas para cima', None),
    'P03_Guia_superior': ('flange (45°) para cima: banda na mesa', 'flipz'),
    'P04_Anel_recheio': ('deitado', None),
    'P05_Casquinha_superior': ('borda aberta na mesa, cúpula para cima; suporte interno apenas da mesa', None),
    'P06_Casquinha_inferior': ('borda aberta na mesa, cúpula para cima; suporte interno apenas da mesa', 'flipz'),
}

def export_stls(parts, cav):
    out = os.path.join(ROOT, 'stl'); os.makedirs(out, exist_ok=True)
    c = cav['c']
    R = Matrix.Rotation(math.radians(-90), 4, 'X')
    T = Matrix.Translation((0, -c, 0)) @ R
    Tinv = T.inverted()
    layout = {}
    for o in parts:
        me = o.data.copy()
        if o.name.startswith(('P01', 'P02', 'P03')):
            me.transform(Tinv)      # volta ao referencial do carregador (z = altura)
        how = PRINT_ORIENT[o.name][1]
        if how == 'flipz':
            me.transform(Matrix.Scale(-1, 4, (0, 0, 1)))
            me.flip_normals()
        vs = np.array([tuple(v.co) for v in me.vertices])
        mn = vs.min(axis=0); mx = vs.max(axis=0)
        me.transform(Matrix.Translation((-(mn[0]+mx[0])/2, -(mn[1]+mx[1])/2, -mn[2])))
        ob = bpy.data.objects.new(o.name + '_IMPRESSAO', me)
        coll('Orientacao_impressao').objects.link(ob)
        for oo in bpy.data.objects:
            oo.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.wm.stl_export(filepath=os.path.join(out, o.name + '.stl'), export_selected_objects=True, apply_modifiers=True)
        layout[o.name] = dict(size=[round(float(x), 2) for x in (mx-mn)], orient=PRINT_ORIENT[o.name][0])
        coll('Orientacao_impressao').hide_viewport = False
    with open(os.path.join(ROOT, 'report', 'print_layout.json'), 'w') as fh:
        json.dump(layout, fh, indent=2, ensure_ascii=False)

def build_coupons(cav):
    """Protótipos de tolerância: anel/espiga reduzidos (3 folgas) e trecho da capinha + banda de guia."""
    out = os.path.join(ROOT, 'stl'); os.makedirs(out, exist_ok=True)
    made = []
    small = dict(Rc=14.0, delta=0.0, Hd=0, p=2.5, c=0)
    # anel de teste (mesmo perfil, raio reduzido)
    pr, ri, ro = ring_profile(small)
    ring = revolve('T01_Anel_teste', pr, small, 'Prototipo_tolerancia', nth=96)
    made.append(ring)
    for k, ff in enumerate((0.2, 0.3, 0.4)):
        Rc = 14.0 + (P['fit'] - ff)       # muda a folga radial deslocando a espiga
        g = P['g']; sp, dep = P['spig_t'], P['spig_depth']; bz = g - dep/2
        prof = [(0, g+1.6), (Rc+sp+2.6, g+1.6), (Rc+sp+2.6, g), (Rc+sp, g), (Rc+sp, bz+0.6), (Rc+sp+P['bead'], bz), (Rc+sp, bz-0.6),
                (Rc+sp, g-dep+0.4), (Rc+sp-0.4, g-dep), (Rc+0.4, g-dep), (Rc, g-dep+0.4), (Rc, g), (0, g)]
        cap = revolve(f'T0{2+k}_Tampa_teste_folga_{ff:.1f}'.replace('.', '_'), prof, dict(Rc=Rc, delta=0), 'Prototipo_tolerancia', nth=96)
        for j in range(6):
            th = 2*math.pi*j/6
            b = box('slot', -0.8, 0.8, Rc-2, Rc+4, g-dep-1, g-dep+2.2); b.rotation_euler = (0, 0, th); apply_tf(b)
            boolean(cap, b)
        # marcação de folga: k+1 furinhos
        for m in range(k+1):
            h = cyl('mk', 1.0, g+1.0, g+3, 16, center=(-4 + 4*m, 0))
            boolean(cap, h)
        made.append(cap)
    # trecho da capinha (10 mm) com lábio e ressalto + banda da guia
    s = prism('T05_Capinha_trecho_teste', rr_poly(d['Wo'], d['To'], d['ro']), 0, 10.0, 'Prototipo_tolerancia')
    boolean(s, prism('ci', rr_poly(d['Wi'], d['Ti'], d['ri']), P['lip_h'], 20))
    boolean(s, prism('cl', rr_poly(d['Wi']-2*P['lip_w'], d['Ti']-2*P['lip_w'], max(0.5, d['ri']-P['lip_w'])), -1, P['lip_h']+0.5))
    union_all(s, [sphere('bump', P['bump_r'], (0, sy*(d['To']/2 + P['bump_h'] - P['bump_r']), P['band_h']/2), seg=20) for sy in (-1, 1)])
    made.append(s)
    gb = sweep('T06_Guia_trecho_teste', d['Wo'], d['To'], d['ro'], guide_profile(False), c='Prototipo_tolerancia')
    for sy in (-1, 1):
        cc = cyl('gr', P['bump_r']+0.3, -8, 8, 24); cc.rotation_euler = (0, math.pi/2, 0)
        cc.location = (0, sy*(d['To']/2 + P['bump_h'] - P['bump_r']), P['band_h']/2); apply_tf(cc); boolean(gb, cc)
    made.append(gb)
    # posicionar lado a lado
    xs = [-75, -38, 0, 38]
    for o, x in zip(made[:4], xs):
        o.data.transform(Matrix.Translation((x, 95, 0)))
    made[4].data.transform(Matrix.Translation((-40, 140, 0))); made[5].data.transform(Matrix.Translation((40, 140, 0)))
    rep = {}
    for o in made:
        rep[o.name] = manifold_report(o)
        me = o.data.copy()
        vs = np.array([tuple(v.co) for v in me.vertices]); mn = vs.min(axis=0)
        if o.name.startswith(('T02', 'T03', 'T04')):
            me.transform(Matrix.Scale(-1, 4, (0, 0, 1))); me.flip_normals()
            vs = np.array([tuple(v.co) for v in me.vertices]); mn = vs.min(axis=0)
        me.transform(Matrix.Translation((0, 0, -mn[2])))
        tmp = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(tmp)
        for oo in bpy.data.objects:
            oo.select_set(False)
        tmp.select_set(True); bpy.context.view_layer.objects.active = tmp
        bpy.ops.wm.stl_export(filepath=os.path.join(out, o.name + '.stl'), export_selected_objects=True)
        bpy.data.objects.remove(tmp)
    with open(os.path.join(ROOT, 'report', 'coupons_mesh.json'), 'w') as fh:
        json.dump(rep, fh, indent=2)
    coll('Prototipo_tolerancia').hide_render = True

if __name__ == '__main__':
    main()
