# Chocolate Bar Charger Case - LIGA LAB (carregador Xiaomi 67W)
# Gera o modelo completo no Blender.
#   blender -b -P build_case.py -- [--render]
# Saidas (pasta ../): chocolate_charger_case.blend, STLs e preview.png
# Unidade: 1 unidade Blender = 1 mm. Eixos: X largura, Y profundidade (frente = -Y), Z altura.
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, ".."))
RENDER = "--render" in sys.argv

# ---------------- medidas (mm) ----------------
W, H = 55.5, 92.0                 # externo
R_FRONT = 6.0                     # raio dos cantos vistos de frente
EDGE = 2.0                        # arredondamento das arestas
RELIEF = 2.6                      # altura dos gomos (bem saltados)
TAPER = 1.5                       # recuo da lateral inclinada do gomo (forma)
Y_BASE = -15.4                    # face frontal entre gomos
Y_FRONT = Y_BASE - RELIEF         # topo dos gomos (-18.0)
Y_BACK = 16.0                     # traseira
D = Y_BACK - Y_FRONT              # profundidade total (34.0)
CW, CD = 49.8, 28.4               # cavidade (carregador 49.3 x 28.0)
CHG_H = 54.7
TOP = 2.0                         # parede superior
MARGIN, GAP = 3.2, 1.6            # gomos (medidas na base)
COLS, ROWS = 3, 4
GW = (W - 2 * MARGIN - (COLS - 1) * GAP) / COLS      # 15.03
GH = (H - 2 * MARGIN - (ROWS - 1) * GAP) / ROWS      # 19.90
SEAM = MARGIN + GH + GAP / 2                          # 24.1 (emenda no sulco)
LOGO_W, LOGO_DEPTH = 9.6, 1.0     # monograma gravado no topo de cada gomo
SL_GAP, SL_WALL, SL_H = 0.2, 1.4, 7.0                 # lingueta da tampa
SNAP_Z = SEAM + 3.5
CAP_FLOOR = 2.5

LOGO = json.load(open(os.path.join(HERE, "logo.json")))
FONT = os.path.join(HERE, "Montserrat-SemiBold.ttf")

# ---------------- utilidades ----------------
def rrect(w, h, r, cx=0.0, cy=0.0, seg=10, corners=(1, 1, 1, 1)):
    """retangulo arredondado (ccw). corners = (sup-dir, sup-esq, inf-esq, inf-dir)"""
    pts = []
    cs = [(cx + w/2, cy + h/2, 0), (cx - w/2, cy + h/2, 90), (cx - w/2, cy - h/2, 180), (cx + w/2, cy - h/2, 270)]
    for (x, y, a0), use in zip(cs, corners):
        if not use or r <= 0:
            pts.append((x, y)); continue
        sx = -1 if x > cx else 1; sy = -1 if y > cy else 1
        ox, oy = x + sx * r, y + sy * r
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts

def add_prism(bm, pts, a0, a1, plane="XZ"):
    """extruda poligono 2D. XZ: (x,z) extrudado em Y de a0 a a1. XY: (x,y) em Z."""
    def v3(p, t):
        return Vector((p[0], t, p[1])) if plane == "XZ" else Vector((p[0], p[1], t))
    vb = [bm.verts.new(v3(p, a0)) for p in pts]
    vt = [bm.verts.new(v3(p, a1)) for p in pts]
    n = len(pts)
    bm.faces.new(vb); bm.faces.new(vt)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

def add_loft(bm, p0, a0, p1, a1):
    """tronco entre dois poligonos XZ (mesmo numero de pontos), em Y de a0 a a1"""
    vb = [bm.verts.new(Vector((x, a0, z))) for x, z in p0]
    vt = [bm.verts.new(Vector((x, a1, z))) for x, z in p1]
    n = len(p0); bm.faces.new(vb); bm.faces.new(vt)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

def mesh_obj(name, builders):
    bm = bmesh.new()
    for b in builders:
        b(bm)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def bake(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data; ob.modifiers.clear(); ob.data = me
    bpy.data.meshes.remove(old)
    return ob

def bevel(ob, width, seg=6, angle=40, profile=0.5):
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width = width; m.segments = seg; m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle); m.profile = profile; m.harden_normals = False
    return bake(ob)

def boolean(ob, cutter, op, keep=False):
    m = ob.modifiers.new("bool", "BOOLEAN")
    m.operation = op; m.solver = "EXACT"; m.object = cutter
    bake(ob)
    if not keep:
        bpy.data.objects.remove(cutter, do_unlink=True)
    return ob

def copy(ob, name):
    c = ob.copy(); c.data = ob.data.copy(); c.name = name
    bpy.context.scene.collection.objects.link(c); return c

def box(name, x0, x1, y0, y1, z0, z1):
    return mesh_obj(name, [lambda bm: add_prism(bm, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, "XY")])

def cyl(bm, r, center, axis, length, seg=24):
    pts = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    cx, cy, cz = center
    if axis == "Y":
        add_prism(bm, [(cx + a, cz + b) for a, b in pts], cy - length/2, cy + length/2, "XZ")
    else:  # Z
        add_prism(bm, [(cx + a, cy + b) for a, b in pts], cz - length/2, cz + length/2, "XY")

def logo_polys(width, cx, cz, mirror=False):
    s = width; m = -1 if mirror else 1
    out = []
    for poly in LOGO["polys"]:
        p = [(cx + m * x * s, cz + y * s) for x, y in poly]
        if mirror: p.reverse()
        out.append(p)
    return out

def gomo_centers(rows):
    for r in rows:
        for c in range(COLS):
            yield (-W/2 + MARGIN + GW/2 + c * (GW + GAP), MARGIN + GH/2 + r * (GH + GAP))

def text_mesh(name, txt, size, cx, cz, y0, depth, spacing=1.0):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = txt
    cu.font = bpy.data.fonts.load(FONT); cu.size = size; cu.space_character = spacing
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.extrude = depth / 2
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90), 0, math.radians(180))   # legivel olhando a traseira
    ob.location = (cx, y0, cz)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.002)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    mo = bpy.data.objects.new(name + "_m", me); bpy.context.scene.collection.objects.link(mo)
    mo.matrix_world = ob.matrix_world.copy()
    bpy.data.objects.remove(ob, do_unlink=True)
    return mo

# ---------------- cena ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = 0.001; sc.unit_settings.length_unit = "MILLIMETERS"

# casca externa: silhueta arredondada (XZ) + arestas arredondadas
outer = mesh_obj("outer", [lambda bm: add_prism(bm, rrect(W, H, R_FRONT, 0, H/2, seg=12), Y_BASE, Y_BACK)])
bevel(outer, EDGE, seg=6, angle=40)

# gomos (bloco com borda chanfrada/arredondada)
def gomos_builder(bm):
    for x, z in gomo_centers(range(ROWS)):
        add_loft(bm, rrect(GW, GH, 2.5, x, z, seg=8), Y_BASE + 1.0,
                     rrect(GW - 2 * TAPER, GH - 2 * TAPER, 1.8, x, z, seg=8), Y_FRONT)
gomos = mesh_obj("gomos", [gomos_builder])
bevel(gomos, 0.9, seg=5, angle=40)
boolean(outer, gomos, "UNION")

# monograma LG em cada gomo (rebaixo) + pecas de inlay p/ multicor
def logos_builder(y0, y1, rows):
    def b(bm):
        for x, z in gomo_centers(rows):
            for p in logo_polys(LOGO_W, x, z):
                add_prism(bm, p, y0, y1)
    return b
logo_cut = mesh_obj("logo_cut", [logos_builder(Y_FRONT - 1.0, Y_FRONT + LOGO_DEPTH, range(ROWS))])
boolean(outer, logo_cut, "DIFFERENCE")

# ---------------- CORPO ----------------
body = copy(outer, "Corpo")
boolean(body, box("k", -40, 40, -30, 30, SEAM, 100), "INTERSECT")
cav = mesh_obj("cav", [lambda bm: add_prism(bm, rrect(CW, H - TOP - 10, 2.5, 0, (H - TOP + 10) / 2, seg=10, corners=(1, 1, 0, 0)), -CD/2, CD/2)])
bevel(cav, 1.2, seg=4, angle=40)
boolean(body, cav, "DIFFERENCE")
slot = mesh_obj("slot", [lambda bm: add_prism(bm, rrect(30, 11, 5.5, seg=10), H - TOP - 1, H + 1, "XY")])
boolean(body, slot, "DIFFERENCE")
grooves = mesh_obj("grooves", [lambda bm: [cyl(bm, 0.8, (s * (CW/2 - SL_GAP), 0, SNAP_Z), "Y", 14) for s in (-1, 1)]])
boolean(body, grooves, "DIFFERENCE")
# nervuras de pressao que seguram o carregador
z_chg = H - TOP - CHG_H - 0.3
ribs = mesh_obj("ribs", [lambda bm: [cyl(bm, 0.5, (s * (CW/2 + 0.15), y, z_chg + CHG_H/2), "Z", CHG_H - 6, 16) for s in (-1, 1) for y in (-7, 7)]])
boolean(body, ribs, "UNION")
# traseira: monograma + LIGA LAB. (rebaixo 0.5)
back_cut_builder = lambda y0, y1: (lambda bm: [add_prism(bm, p, y0, y1) for p in logo_polys(16, 0, 62, mirror=True)])
back_logo = mesh_obj("back_logo", [back_cut_builder(Y_BACK - 0.5, Y_BACK + 1)])
back_txt = text_mesh("back_txt", "LIGA LAB.", 5.2, 0, 47.5, Y_BACK + 0.25, 1.5)
back_sub = text_mesh("back_sub", "DESIGN & OBJETOS", 2.1, 0, 42.43, Y_BACK + 0.25, 1.5, spacing=1.35)
for c in (back_logo, back_txt, back_sub):
    boolean(body, c, "DIFFERENCE")

# ---------------- TAMPA ----------------
cap = copy(outer, "Tampa")
boolean(cap, box("k", -40, 40, -30, 30, -10, SEAM), "INTERSECT")
sw, sd = CW - 2 * SL_GAP, CD - 2 * SL_GAP
sleeve = mesh_obj("sleeve", [lambda bm: add_prism(bm, rrect(sw, sd, 2.0, seg=8), SEAM - 0.5, SEAM + SL_H, "XY")])
boolean(cap, sleeve, "UNION")
bumps = mesh_obj("bumps", [lambda bm: [cyl(bm, 0.8, (s * (sw/2 - 0.35), 0, SNAP_Z), "Y", 12) for s in (-1, 1)]])
boolean(cap, bumps, "UNION")
iw, idp = sw - 2 * SL_WALL, sd - 2 * SL_WALL
inner = mesh_obj("inner", [lambda bm: add_prism(bm, rrect(iw, 60, 4.0, 0, CAP_FLOOR + 30, seg=10, corners=(0, 0, 1, 1)), -idp/2, idp/2)])
bevel(inner, 1.0, seg=4, angle=40)
boolean(cap, inner, "DIFFERENCE")
slits = mesh_obj("slits", [lambda bm: [add_prism(bm, rrect(4, 1.2, 0, s * sw/2, y), SEAM + 0.9, SEAM + SL_H + 1, "XY") for s in (-1, 1) for y in (-7.5, 7.5)]])
boolean(cap, slits, "DIFFERENCE")

# ---------------- inlays (multicor) ----------------
lg_body = mesh_obj("Corpo_LG", [logos_builder(Y_FRONT, Y_FRONT + LOGO_DEPTH, range(1, ROWS)), back_cut_builder(Y_BACK - 0.5, Y_BACK)])
for t, z, sz, sp in (("LIGA LAB.", 47.5, 5.2, 1.0), ("DESIGN & OBJETOS", 42.43, 2.1, 1.35)):
    tm = text_mesh("t", t, sz, 0, z, Y_BACK - 0.25, 0.5, spacing=sp)
    boolean(tm, box("k", -40, 40, Y_BACK - 0.5, Y_BACK, 0, 100), "INTERSECT")
    boolean(lg_body, tm, "UNION")
lg_cap = mesh_obj("Tampa_LG", [logos_builder(Y_FRONT, Y_FRONT + LOGO_DEPTH, [0])])
bpy.data.objects.remove(outer, do_unlink=True)

# ---------------- materiais ----------------
def mat(name, rgb, rough=0.45):
    m = bpy.data.materials.new(name); m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1); bsdf.inputs["Roughness"].default_value = rough
    return m
choc = mat("Chocolate", (0.10, 0.035, 0.015), 0.35); milk = mat("Ao leite (LG)", (0.55, 0.30, 0.15))
white = mat("Carregador", (0.85, 0.85, 0.85), 0.3); metal = mat("Pinos", (0.8, 0.8, 0.8), 0.15)
for o in (body, cap): o.data.materials.append(choc)
for o in (lg_body, lg_cap): o.data.materials.append(milk)
for o in (body, cap, lg_body, lg_cap):
    for p in o.data.polygons: p.use_smooth = False

# ---------------- carregador de referencia (nao imprimir) ----------------
ref = bpy.data.collections.new("Referencia (nao imprimir)"); sc.collection.children.link(ref)
chg = mesh_obj("Xiaomi_67W", [lambda bm: add_prism(bm, rrect(49.3, 28.0, 4, seg=8), z_chg, z_chg + CHG_H, "XY")])
bevel(chg, 2.5, seg=4, angle=40); chg.data.materials.append(white)
pins = mesh_obj("Pinos", [lambda bm: [cyl(bm, 2.4, (x, 0, z_chg + CHG_H + 9.5), "Z", 19) for x in (-9.5, 9.5)]])
pins.data.materials.append(metal)
for o in (chg, pins):
    sc.collection.objects.unlink(o); ref.objects.link(o)

# ---------------- exportar ----------------
def export(ob, fname):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.001)
    bmesh.ops.holes_fill(bm, edges=bm.edges, sides=4)   # fecha frestas de area ~0 do boolean
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_mesh.stl(filepath=os.path.join(OUT, fname), use_selection=True, global_scale=1.0, use_scene_unit=False, ascii=False)
export(body, "corpo.stl"); export(cap, "tampa.stl")
export(lg_body, "corpo_LG_inlay.stl"); export(lg_cap, "tampa_LG_inlay.stl")

for o in (body, cap, lg_body, lg_cap):
    print("DIM", o.name, [round(v, 2) for v in o.dimensions], "verts", len(o.data.vertices))

# vista explodida para a cena
for o in (cap, lg_cap):
    o.location.z = -18

# ---------------- render de preview ----------------
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 85
cam = bpy.data.objects.new("Camera", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (-150, -260, 150)
cam.rotation_euler = (Vector((0, 0, 38)) - cam.location).to_track_quat("-Z", "Y").to_euler()
for loc, e in (((-120, -150, 200), 3.5e6), ((180, -60, 80), 1.2e6), ((0, 200, 150), 1.5e6)):
    ld = bpy.data.lights.new("l", "POINT"); ld.energy = e; ld.shadow_soft_size = 40
    lo = bpy.data.objects.new("Luz", ld); lo.location = loc; sc.collection.objects.link(lo)
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.98, 0.93, 0.88, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "chocolate_charger_case.blend"))

if RENDER:
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 96; sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = 1000, 1100
    for view, (loc, tgt) in {"preview": ((-150, -260, 150), 38), "preview_traseira": ((170, 250, 120), 55)}.items():
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, tgt)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, view + ".png")
        bpy.ops.render.render(write_still=True)
    # versao 1 cor, fechada, vista de perfil
    for o in (lg_body, lg_cap, chg): o.hide_render = True
    for o in (cap, lg_cap): o.location.z = 0
    cam.location = (-215, -190, 80)
    cam.rotation_euler = (Vector((0, -4, 46)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, "preview_1cor.png")
    bpy.ops.render.render(write_still=True)
