"""Renderizações (Cycles CPU) a partir do .blend gerado por build.py."""
import bpy, math, os, sys, json
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
OUT = os.path.join(ROOT, 'renders'); os.makedirs(OUT, exist_ok=True)
SAMPLES = int(os.environ.get('SAMPLES', '48'))
ONLY = os.environ.get('ONLY', '')

bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'blender', 'macaron_charger_case.blend'))
S = bpy.context.scene
S.render.engine = 'CYCLES'
S.cycles.device = 'CPU'
S.cycles.samples = SAMPLES
S.cycles.use_denoising = True
S.render.resolution_x, S.render.resolution_y = 1600, 1200
S.render.film_transparent = False
S.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in S.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'

OB = {o.name: o for o in S.objects}
PRINT = ['P01_Capinha', 'P02_Guia_inferior_com_docas', 'P03_Guia_superior', 'P04_Anel_recheio', 'P05_Casquinha_superior', 'P06_Casquinha_inferior']
REF = ['REF_Carregador_Xiaomi67W', 'REF_Plugue_extensao_e_pinos', 'REF_Cabo_USB_A_C', 'REF_Conector_USB_A', 'REF_Conector_USB_C']
ASM = PRINT + REF
for c in bpy.data.collections:
    if c.name in ('Orientacao_impressao', 'Prototipo_tolerancia'):
        c.hide_render = True

# mundo / luzes
w = S.world or bpy.data.worlds.new('W'); S.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.92, 0.90, 0.89, 1); bg.inputs[1].default_value = 0.35

def light(name, loc, energy, size=150, kind='AREA'):
    L = bpy.data.lights.new(name, kind); L.energy = energy
    if kind == 'AREA':
        L.size = size
    o = bpy.data.objects.new(name, L); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
light('key', (180, -220, 300), 9.0e5 * 0.38)
light('fill', (-260, -60, 140), 3.0e5 * 0.5)
light('rim', (60, 260, 200), 3.5e5 * 0.5)

# micro-textura (apenas render) na casquinha
pm = bpy.data.materials['Rosa_pastel_PETG']; nt = pm.node_tree
tex = nt.nodes.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 1.2; tex.inputs['Detail'].default_value = 8
bmp = nt.nodes.new('ShaderNodeBump'); bmp.inputs['Strength'].default_value = 0.25; bmp.inputs['Distance'].default_value = 0.3
nt.links.new(tex.outputs['Fac'], bmp.inputs['Height']); nt.links.new(bmp.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])
# chão
bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, -60))
floor = bpy.context.active_object; floor.name = 'floor'
fm = bpy.data.materials.new('floor'); fm.use_nodes = True
fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.86, 0.84, 0.83, 1)
fm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.8
floor.data.materials.append(fm)

cam_data = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_data); S.collection.objects.link(cam); S.camera = cam
cam_data.clip_start = 1; cam_data.clip_end = 5000

def look(loc, target=(0, 0, 0), lens=60, ortho=None):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if ortho:
        cam_data.type = 'ORTHO'; cam_data.ortho_scale = ortho
    else:
        cam_data.type = 'PERSP'; cam_data.lens = lens

ORIG = {n: OB[n].matrix_world.copy() for n in ASM}
def reset():
    for n in ASM:
        OB[n].matrix_world = ORIG[n]
        OB[n].hide_render = False
    floor.hide_render = False

def show(names):
    for n in ASM:
        OB[n].hide_render = n not in names

def render(fname):
    if ONLY and ONLY not in fname:
        return
    S.render.filepath = os.path.join(OUT, fname)
    bpy.ops.render.render(write_still=True)
    print('render', fname)

def offset(n, v):
    OB[n].matrix_world = Matrix.Translation(Vector(v)) @ ORIG[n]

# 1) macaron fechado realista
reset(); floor.location.z = -25.0
look((150, -210, 150), (0, 0, -2), 70)
render('10_macaron_fechado_realista.png')
look((0, -40, 330), (0, 0, 0), 60)
render('10b_macaron_fechado_topo_monograma.png')

# 2) modelo montado (interno, sem casquinha superior e sem anel)
reset(); show([n for n in ASM if n not in ('P05_Casquinha_superior',)])
look((150, -200, 190), (0, 0, 0), 60)
render('03_montado_casquinha_superior_removida.png')
show([n for n in ASM if n not in ('P05_Casquinha_superior', 'P06_Casquinha_inferior', 'P04_Anel_recheio')])
render('03b_conjunto_interno_carregador_cabo.png')

# 3) vista explodida
reset(); floor.location.z = -140
ex = {'P05_Casquinha_superior': (0, 0, 95), 'P04_Anel_recheio': (0, 0, 40), 'P06_Casquinha_inferior': (0, 0, -95),
      'P03_Guia_superior': (0, 30, 18), 'P02_Guia_inferior_com_docas': (0, -30, -12), 'P01_Capinha': (0, 0, 0),
      'REF_Carregador_Xiaomi67W': (0, 0, 0), 'REF_Plugue_extensao_e_pinos': (0, 0, 0),
      'REF_Cabo_USB_A_C': (0, 0, 0), 'REF_Conector_USB_A': (0, -30, -12), 'REF_Conector_USB_C': (0, -30, -12)}
for n, v in ex.items():
    offset(n, v)
OB['REF_Cabo_USB_A_C'].hide_render = True
look((330, -360, 170), (0, 0, 0), 55)
render('04_vista_explodida.png')

# 4) vista em corte (plano YZ, metade x>0 removida)
reset(); floor.location.z = -25.0
cutbox = None
cut_objs = []
for n in ASM:
    o = OB[n]
    c = o.copy(); c.data = o.data.copy(); S.collection.objects.link(c); c.name = n + '_corte'
    bpy.ops.mesh.primitive_cube_add(size=1, location=(100, 0, 0)); cb = bpy.context.active_object
    cb.scale = (200, 400, 400)
    m = c.modifiers.new('cut', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = cb; m.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(c.evaluated_get(dg)); c.modifiers.clear(); c.data = me
    bpy.data.objects.remove(cb)
    cut_objs.append(c); o.hide_render = True
look((260, -150, 90), (0, 0, 0), 55)
render('05_vista_em_corte_iso.png')
look((300, 0, 0), (0, 0, 0), ortho=150)
render('05b_vista_em_corte_lateral.png')
for c in cut_objs:
    c.hide_render = True
reset()

# 5) vistas ortográficas do conjunto fechado
floor.hide_render = True
views = {'06a_vista_frontal.png': ((0, -400, 0), 150), '06b_vista_lateral.png': ((400, 0, 0), 150),
         '06c_vista_superior.png': ((0, 0.01, 400), 150), '06d_vista_inferior.png': ((0, 0.01, -400), 150)}
for f, (loc, sc) in views.items():
    look(loc, (0, 0, 0), ortho=sc)
    render(f)
floor.hide_render = False

# 6) etapas de montagem
steps = [
    ('08_etapa1_carregador_na_capinha.png', ['REF_Carregador_Xiaomi67W', 'REF_Plugue_extensao_e_pinos', 'P01_Capinha'], {'REF_Carregador_Xiaomi67W': (0, -40, 0), 'REF_Plugue_extensao_e_pinos': (0, -40, 0)}),
    ('08_etapa2_guias_encaixadas.png', ['REF_Carregador_Xiaomi67W', 'REF_Plugue_extensao_e_pinos', 'P01_Capinha', 'P02_Guia_inferior_com_docas', 'P03_Guia_superior'], {'P02_Guia_inferior_com_docas': (0, -35, 0), 'P03_Guia_superior': (0, 35, 0)}),
    ('08_etapa3_cabo_enrolado_conectores_presos.png', ['REF_Carregador_Xiaomi67W', 'REF_Plugue_extensao_e_pinos', 'P01_Capinha', 'P02_Guia_inferior_com_docas', 'P03_Guia_superior', 'REF_Cabo_USB_A_C', 'REF_Conector_USB_A', 'REF_Conector_USB_C'], {}),
    ('08_etapa4_na_casquinha_inferior_com_anel.png', [n for n in ASM if n != 'P05_Casquinha_superior'], {'P04_Anel_recheio': (0, 0, 30)}),
    ('08_etapa5_fechar_casquinha_superior.png', ASM, {'P05_Casquinha_superior': (0, 0, 45)}),
    ('08_etapa6_fechado_transporte.png', ASM, {}),
]
for f, names, offs in steps:
    reset(); show(names)
    for n, v in offs.items():
        offset(n, v)
    look((190, -230, 200), (0, 0, 5), 55)
    render(f)
reset()

# 7) orientação de impressão (mesa 256 x 256)
for n in ASM:
    OB[n].hide_render = True
pc = bpy.data.collections['Orientacao_impressao']; pc.hide_render = False
pos = {'P05_Casquinha_superior': (0, 0), 'P06_Casquinha_inferior': (0, 0), 'P04_Anel_recheio': (0, 0),
       'P01_Capinha': (0, 0), 'P02_Guia_inferior_com_docas': (0, 0), 'P03_Guia_superior': (0, 0)}
plates = [['P05_Casquinha_superior'], ['P06_Casquinha_inferior'], ['P04_Anel_recheio', 'P01_Capinha', 'P02_Guia_inferior_com_docas', 'P03_Guia_superior']]
bpy.ops.mesh.primitive_plane_add(size=256, location=(0, 0, 0.01)); bed = bpy.context.active_object; bed.name = 'mesa_256'
bm_ = bpy.data.materials.new('bed'); bm_.use_nodes = True
bm_.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.08, 0.08, 0.09, 1)
bed.data.materials.append(bm_)
floor.location.z = -1
layouts = {
    0: {'P05_Casquinha_superior_IMPRESSAO': (0, 0)},
    1: {'P06_Casquinha_inferior_IMPRESSAO': (0, 0)},
    2: {'P04_Anel_recheio_IMPRESSAO': (0, 0), 'P01_Capinha_IMPRESSAO': (-2, 0), 'P02_Guia_inferior_com_docas_IMPRESSAO': (0, -0), 'P03_Guia_superior_IMPRESSAO': (0, 0)},
}
# placa 3: anel por fora, peças internas dentro do anel? ficam dentro do furo do anel
ins = {'P04_Anel_recheio_IMPRESSAO': (-68, 0), 'P01_Capinha_IMPRESSAO': (60, 0), 'P02_Guia_inferior_com_docas_IMPRESSAO': (60, -62), 'P03_Guia_superior_IMPRESSAO': (60, 58)}
mats = {'P05': 'Rosa_pastel_PETG', 'P06': 'Rosa_pastel_PETG', 'P04': 'Creme_PETG', 'P01': 'Cinza_claro_PETG', 'P02': 'Branco_PETG', 'P03': 'Branco_PETG'}
for o in pc.objects:
    o.data.materials.clear(); o.data.materials.append(bpy.data.materials[mats[o.name[:3]]])
for i, lay in layouts.items():
    for o in pc.objects:
        o.hide_render = o.name not in lay
    for n, xy in lay.items():
        if i == 2 and n in ins:
            xy = ins[n]
        OB2 = bpy.data.objects[n]; OB2.location = (xy[0], xy[1], 0)
    look((0, -230, 260), (0, 0, 0), 50)
    render(f'09_mesa_impressao_placa{i+1}.png')
print('OK')
