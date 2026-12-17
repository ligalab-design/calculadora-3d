# Carimbo Personalizado LIGA LAB - modelo multipartes
#   blender -b -P build_stamp.py -- [--render]
# Saidas em ../ : carimbo_liga_lab.blend, STLs e renders.
# 1 unidade Blender = 1 mm. X = comprimento (150), Y = profundidade (90, frente em -Y), Z = altura.
# z = 0 e a face que carimba.
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, ".."))
RENDER = "--render" in sys.argv
LOGO = json.load(open(os.path.join(HERE, "logo.json")))
FONT = os.path.join(HERE, "Montserrat-SemiBold.ttf")

# ---------------- medidas (mm) ----------------
L, P = 150.0, 90.0          # base: comprimento x profundidade (= area de impressao)
RC = 10.0                   # raio dos cantos vistos de cima
# matriz (TPU)
RELIEF = 2.0                # altura do desenho
DIE_T = 3.0                 # espessura do dorso da matriz
DIE_L, DIE_P = 146.0, 86.0  # dorso (entra no rebaixo da placa)
LIP = 0.6                   # aba de retencao do rebaixo (por lado)
LIP_H = 0.6                 # altura da aba
# placa de fixacao
PLATE_T = 8.5
POCKET = 2.5                # profundidade do rebaixo
# empilhamento em Z
Z_DIE0 = 0.0
Z_BACK0 = RELIEF                         # 2.0  dorso da matriz
Z_PLATE0 = Z_BACK0 + DIE_T - POCKET      # 2.5  fundo da placa
Z_PLATE1 = Z_PLATE0 + PLATE_T            # 11.0 topo da placa
Z_BODY1 = 50.0                           # topo do corpo (altura da base = 50)
FILLET_TOP = 10.0
COLLAR_R, COLLAR_H = 20.0, 3.0           # anel no topo do corpo
PEG_R, PEG_FLAT, PEG_H = 9.0, 6.0, 12.0  # pino em "D" que recebe o pegador
SOCK_GAP = 0.15
Z_TOTAL = 95.0                           # altura total
KNOB_RELIEF = 1.2
# pinos-guia corpo/placa
DOWEL_D, DOWEL_L = 6.0, 14.0
DOWEL_POS = [(sx * 62, sy * 32) for sx in (-1, 1) for sy in (-1, 1)]
HOLE_BODY, HOLE_BODY_DEPTH = 6.1, 10.0   # justo (pode colar)
HOLE_PLATE, HOLE_PLATE_DEPTH = 6.3, 4.5  # removivel

# ---------------- utilidades ----------------
def rrect(w, h, r, cx=0.0, cy=0.0, seg=12):
    pts = []
    r = max(min(r, w/2 - 1e-3, h/2 - 1e-3), 0.05)
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox, oy = cx + sx * (w/2 - r), cy + sy * (h/2 - r)
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts

def add_rings(bm, rings, cap0=True, cap1=True):
    """rings: lista de [(x,y,z)...] com mesmo numero de pontos"""
    vs = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap0: bm.faces.new(list(reversed(vs[0])))
    if cap1: bm.faces.new(vs[-1])

def add_prism(bm, pts, z0, z1):
    add_rings(bm, [[(x, y, z0) for x, y in pts], [(x, y, z1) for x, y in pts]])

def rounded_slab(bm, w, d, rc, z0, z1, r_bot=0.0, r_top=0.0, steps=8, cx=0, cy=0):
    """bloco com cantos arredondados e arestas superior/inferior com filete circular"""
    zs = []
    for i in range(steps + 1 if r_bot > 0 else 1):
        t = i / steps if r_bot > 0 else 1
        a = math.radians(90 * t)
        zs.append((z0 + r_bot * (1 - math.cos(a)), r_bot * (1 - math.sin(a))))
    for i in range(steps + 1 if r_top > 0 else 1):
        t = i / steps if r_top > 0 else 1
        a = math.radians(90 * (1 - t))
        zs.append((z1 - r_top * (1 - math.cos(a)), r_top * (1 - math.sin(a))))
    if r_bot <= 0: zs[0] = (z0, 0.0)
    if r_top <= 0: zs[-1] = (z1, 0.0)
    rings = [[(x, y, z) for x, y in rrect(w - 2 * ins, d - 2 * ins, rc - ins, cx, cy)] for z, ins in zs]
    add_rings(bm, rings)

def revolve(bm, prof, seg=96):
    """perfil [(r,z)] de baixo p/ cima, r>0; fecha com tampas"""
    rings = [[(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for k in range(seg)] for r, z in prof]
    add_rings(bm, rings)

def catmull(pts, n=6):
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i-1], P[i], P[i+1], P[i+2]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * ((2*p1[j]) + (-p0[j]+p2[j])*t + (2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t*t + (-p0[j]+3*p1[j]-3*p2[j]+p3[j])*t**3) for j in range(2)))
    out.append(pts[-1])
    return out

def d_shape(r, flat, seg=64):
    """circulo de raio r cortado por reta x = flat"""
    pts = []
    a_lim = math.acos(flat / r)
    for k in range(seg + 1):
        a = a_lim + (2 * math.pi - 2 * a_lim) * k / seg
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts

def circle(r, cx=0, cy=0, seg=40):
    return [(cx + r * math.cos(2*math.pi*k/seg), cy + r * math.sin(2*math.pi*k/seg)) for k in range(seg)]

def mesh_obj(name, builders, coll=None):
    bm = bmesh.new()
    for b in builders: b(bm)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); (coll or bpy.context.scene.collection).objects.link(ob)
    return ob

def bake(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    me.transform(ob.matrix_world)
    old = ob.data; ob.modifiers.clear(); ob.data = me; ob.matrix_world = Matrix.Identity(4)
    bpy.data.meshes.remove(old)
    return ob

def boolean(ob, cutter, op):
    m = ob.modifiers.new("bool", "BOOLEAN"); m.operation = op; m.solver = "EXACT"; m.object = cutter; m.use_self = True
    bake(ob); bpy.data.objects.remove(cutter, do_unlink=True); return ob

def logo_polys(width, cx, cy):
    return [[(cx + x * width, cy + y * width) for x, y in poly] for poly in LOGO["polys"]]

def text_obj(name, txt, size, spacing=1.0):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = txt
    cu.font = bpy.data.fonts.load(FONT); cu.size = size; cu.space_character = spacing
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.extrude = 0.5
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.002)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    mo = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(mo)
    return mo  # texto no plano XY, centrado, z de -0.5 a +0.5

def place_text(ob, target_w=None, scale=None, height=1.0, loc=(0, 0, 0), front=False):
    """escala para largura target_w; espessura 'height'; front=True deita na face frontal (-Y)"""
    w = bounds(ob)[1].x - bounds(ob)[0].x
    s = scale if scale else target_w / w
    M = Matrix.Diagonal((s, s, height, 1))
    if front:
        M = Matrix.Rotation(math.radians(90), 4, "X") @ M
    ob.matrix_world = Matrix.Translation(Vector(loc)) @ M
    bake(ob)
    return ob, s

def bounds(ob):
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return (Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs))),
            Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs))))

def cleanup(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.001)
    bmesh.ops.holes_fill(bm, edges=bm.edges, sides=4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()

# ---------------- cena ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = 0.001; sc.unit_settings.length_unit = "MILLIMETERS"

# ================= 1) MATRIZ (TPU) =================
# dorso com degrau: parte de baixo passa pela aba, parte de cima trava acima dela
def die_back(bm):
    rounded_slab(bm, DIE_L - 2*LIP - 0.2, DIE_P - 2*LIP - 0.2, RC - 2 - LIP, Z_BACK0, Z_PLATE0 + LIP_H + 0.05, r_bot=0.6)
    rounded_slab(bm, DIE_L, DIE_P, RC - 2, Z_PLATE0 + LIP_H + 0.05, Z_BACK0 + DIE_T, r_top=0.8)
die = mesh_obj("Matriz", [die_back])
die_union = mesh_obj("tmp", [lambda bm: None])
# arte: monograma + LIGA LAB. (legivel no papel = olhando de cima)
art_w = 132.0
t = text_obj("art_txt", "LIGA LAB.", 10, spacing=1.12)
t, s = place_text(t, target_w=art_w, height=RELIEF + 0.4, loc=(0, 0, 0))
txt_h = bounds(t)[1].y - bounds(t)[0].y
gap = 7.0
logo_h = 76 - txt_h - gap
logo_w = logo_h / LOGO["aspect"]
block_h = logo_h + gap + txt_h
cy_logo = block_h / 2 - logo_h / 2
cy_txt = -block_h / 2 + txt_h / 2
# reposiciona texto (dimensoes do texto centrado no bbox)
b0, b1 = bounds(t); ty = (b0.y + b1.y) / 2
t.data.transform(Matrix.Translation((0, cy_txt - ty, (RELIEF + 0.4) / 2)))
art_logo = mesh_obj("art_logo", [lambda bm: [add_prism(bm, p, Z_DIE0, Z_BACK0 + 0.4) for p in logo_polys(logo_w, 0, cy_logo)]])
boolean(die, art_logo, "UNION")
boolean(die, t, "UNION")
bpy.data.objects.remove(die_union, do_unlink=True)
print("ARTE logo %.1f x %.1f  texto %.1f x %.1f (mm)" % (logo_w, logo_h, art_w, txt_h))

# ================= 2) PLACA DE FIXACAO =================
plate = mesh_obj("Placa_fixacao", [lambda bm: rounded_slab(bm, L, P, RC, Z_PLATE0, Z_PLATE1, r_bot=1.0, r_top=1.0)])
def pocket(bm):
    add_prism(bm, rrect(DIE_L - 2*LIP, DIE_P - 2*LIP, RC - 2 - LIP), Z_PLATE0 - 1, Z_PLATE0 + LIP_H)
    add_prism(bm, rrect(DIE_L + 0.1, DIE_P + 0.1, RC - 2), Z_PLATE0 + LIP_H, Z_PLATE0 + POCKET)
pk = mesh_obj("pocket", [pocket]); boolean(plate, pk, "DIFFERENCE")
# entalhes para tirar a matriz com a unha (nas pontas)
notch = mesh_obj("notch", [lambda bm: [add_prism(bm, rrect(12, 4, 1.5, sx * (L/2 - 2.6), 0), Z_PLATE0 - 1, Z_PLATE0 + POCKET) for sx in (-1, 1)]])
boolean(plate, notch, "DIFFERENCE")
holes_p = mesh_obj("hp", [lambda bm: [add_prism(bm, circle(HOLE_PLATE/2, x, y), Z_PLATE1 - HOLE_PLATE_DEPTH, Z_PLATE1 + 1) for x, y in DOWEL_POS]])
boolean(plate, holes_p, "DIFFERENCE")

# ================= 3) CORPO =================
body = mesh_obj("Corpo", [lambda bm: rounded_slab(bm, L, P, RC, Z_PLATE1, Z_BODY1, r_bot=1.0, r_top=FILLET_TOP)])
cp = mesh_obj("collar", [lambda bm: revolve(bm, [(COLLAR_R, Z_BODY1 - 2), (COLLAR_R, Z_BODY1 + COLLAR_H - 1.2), (COLLAR_R - 0.35, Z_BODY1 + COLLAR_H - 0.35), (COLLAR_R - 1.2, Z_BODY1 + COLLAR_H), (0.01, Z_BODY1 + COLLAR_H)])])
boolean(body, cp, "UNION")
peg = mesh_obj("peg", [lambda bm: add_rings(bm, [[(x, y, Z_BODY1 + COLLAR_H - 0.5) for x, y in d_shape(PEG_R, PEG_FLAT)],
                                                  [(x, y, Z_BODY1 + COLLAR_H + PEG_H - 0.8) for x, y in d_shape(PEG_R, PEG_FLAT)],
                                                  [(x * (PEG_R - 0.8) / PEG_R, y * (PEG_R - 0.8) / PEG_R, Z_BODY1 + COLLAR_H + PEG_H) for x, y in d_shape(PEG_R, PEG_FLAT)]])])
boolean(body, peg, "UNION")
holes_b = mesh_obj("hb", [lambda bm: [add_prism(bm, circle(HOLE_BODY/2, x, y), Z_PLATE1 - 1, Z_PLATE1 + HOLE_BODY_DEPTH) for x, y in DOWEL_POS]])
boolean(body, holes_b, "DIFFERENCE")

# relevo frontal (peca separada p/ multicor): monograma + LIGA LAB.
FR_Y, FR_T = -P / 2, 0.8
fz_logo, fh_logo = 33.5, 12.0
ft = text_obj("fr_txt", "LIGA LAB.", 10, spacing=1.12)
ft, _ = place_text(ft, target_w=62, height=FR_T, loc=(0, FR_Y - FR_T / 2 + 0.001, 20.5), front=True)
fr_logo = mesh_obj("Corpo_logo", [lambda bm: [add_rings(bm, [[(x, FR_Y + 0.001, z) for x, z in p], [(x, FR_Y - FR_T, z) for x, z in p]]) for p in logo_polys(fh_logo / LOGO["aspect"], 0, fz_logo)]])
boolean(fr_logo, ft, "UNION")

# ================= 4) PEGADOR =================
Z_K0 = Z_BODY1 + COLLAR_H
KH = Z_TOTAL - Z_K0 - KNOB_RELIEF
raw = [(18, 0), (17.6, 1.2), (16.2, 4), (14.6, 9), (14.2, 14), (15.2, 19), (18.5, 23.5), (22.8, 28), (24.6, 32.5), (24.4, 36.5), (22.4, 39.6), (18.5, 41.4), (12, 42), (0.01, 42)]
prof = catmull(raw[:-1], 6) + [raw[-1]]
prof = [(r, Z_K0 + z * KH / 42) for r, z in prof]
knob = mesh_obj("Pegador", [lambda bm: revolve(bm, prof, 128)])
sock = mesh_obj("sock", [lambda bm: add_prism(bm, [(x, y) for x, y in d_shape(PEG_R + SOCK_GAP, PEG_FLAT + SOCK_GAP)], Z_K0 - 1, Z_K0 + PEG_H + 0.5)])
boolean(knob, sock, "DIFFERENCE")
ribs = mesh_obj("ribs", [lambda bm: [add_prism(bm, circle(0.45, (PEG_R + SOCK_GAP + 0.2) * math.cos(math.radians(a)), (PEG_R + SOCK_GAP + 0.2) * math.sin(math.radians(a)), 16), Z_K0 + 1.0, Z_K0 + PEG_H) for a in (100, 180, 260)]])
boolean(knob, ribs, "UNION")
klogo = mesh_obj("klogo", [lambda bm: [add_prism(bm, p, Z_K0 + KH - 0.6, Z_TOTAL) for p in logo_polys(24, 0, 0)]])
boolean(knob, klogo, "UNION")

# ================= 5) PINO-GUIA =================
def dowel(bm, x=0, y=0, z=0):
    r = DOWEL_D / 2
    rings = []
    for zz, rr in ((0, r - 0.5), (0.5, r), (DOWEL_L - 0.5, r), (DOWEL_L, r - 0.5)):
        rings.append([(x + px, y + py, z + zz) for px, py in circle(rr, seg=32)])
    add_rings(bm, rings)
dowels = mesh_obj("Pinos_guia", [lambda bm: [dowel(bm, x, y, Z_PLATE1 - HOLE_PLATE_DEPTH + 0.3) for x, y in DOWEL_POS]])
dowel1 = mesh_obj("Pino_guia_1x", [lambda bm: dowel(bm)])

# ---------------- materiais ----------------
def mat(name, rgb, rough=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    return m
cream = mat("Creme (PLA/PETG)", (0.86, 0.76, 0.64)); pink = mat("Rosa", (0.75, 0.30, 0.28), 0.55)
tpu = mat("Rosa TPU", (0.72, 0.27, 0.26), 0.8); wood = mat("Pino", (0.80, 0.72, 0.62))
for o, m in ((body, cream), (plate, cream), (die, tpu), (knob, pink), (fr_logo, pink), (dowels, wood), (dowel1, wood)):
    o.data.materials.append(m)

# ---------------- exportar ----------------
def export(ob, fname, rot=None):
    cleanup(ob)
    tmp = ob.copy(); tmp.data = ob.data.copy(); sc.collection.objects.link(tmp)
    if rot:  # orientacao de impressao
        tmp.data.transform(rot)
    bpy.ops.object.select_all(action="DESELECT"); tmp.select_set(True); bpy.context.view_layer.objects.active = tmp
    bpy.ops.export_mesh.stl(filepath=os.path.join(OUT, fname), use_selection=True, global_scale=1.0, use_scene_unit=False)
    bpy.data.objects.remove(tmp, do_unlink=True)
flip = Matrix.Rotation(math.radians(180), 4, "X")
export(knob, "1_pegador.stl")
export(body, "2_corpo.stl")
export(fr_logo, "2_corpo_logo_relevo.stl")
export(plate, "3_placa_fixacao.stl", rot=flip)     # imprimir com o rebaixo para cima
export(die, "4_matriz_TPU.stl", rot=flip)           # imprimir com o desenho para cima
export(dowel1, "5_pino_guia_x4.stl")
bpy.data.objects.remove(dowel1, do_unlink=True)
for o in (knob, body, fr_logo, plate, die, dowels):
    b0, b1 = bounds(o); print("DIM", o.name, [round(v, 2) for v in (b1 - b0)], "z", round(b0.z, 2), round(b1.z, 2))

# ---------------- render ----------------
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("cam")); cam.data.lens = 70
sc.collection.objects.link(cam); sc.camera = cam
def aim(loc, tgt):
    cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
aim((-260, -380, 260), (0, 0, 45))
for loc, e in (((-250, -300, 400), 6e6), ((300, -150, 150), 2.0e6), ((0, 300, 300), 2.5e6)):
    ld = bpy.data.lights.new("l", "POINT"); ld.energy = e; ld.shadow_soft_size = 60
    lo = bpy.data.objects.new("Luz", ld); lo.location = loc; sc.collection.objects.link(lo)
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.97, 0.90, 0.85, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.5
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "carimbo_liga_lab.blend"))

if RENDER:
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 64; sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = 1200, 1000
    sc.render.filepath = os.path.join(OUT, "preview_montado.png"); bpy.ops.render.render(write_still=True)
    # vista explodida
    off = {knob: 55, body: 25, fr_logo: 25, dowels: 0, plate: -20, die: -50}
    for o, dz in off.items(): o.location.z = dz
    aim((-330, -430, 230), (0, 0, 25))
    sc.render.resolution_x, sc.render.resolution_y = 1100, 1200
    sc.render.filepath = os.path.join(OUT, "preview_explodido.png"); bpy.ops.render.render(write_still=True)
    # face da matriz (de baixo)
    for o in off: o.location.z = 0
    for o in (knob, body, fr_logo, dowels, plate): o.hide_render = True
    aim((0, -30, -300), (0, 0, 0)); cam.rotation_euler.rotate_axis("Z", math.pi)
    sc.render.resolution_x, sc.render.resolution_y = 1200, 800
    sc.render.filepath = os.path.join(OUT, "preview_matriz.png"); bpy.ops.render.render(write_still=True)
