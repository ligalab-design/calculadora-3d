"""Desenhos técnicos cotados (cortes reais das malhas) -> ../drawings/*.png e desenhos_tecnicos.pdf"""
import bpy, os, json, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
OUT = os.path.join(ROOT, 'drawings'); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'blender', 'macaron_charger_case.blend'))
REP = json.load(open(os.path.join(ROOT, 'report', 'checks.json')))
P = REP['params']; DV = REP['derived']; CAV = REP['cavity']

def tris(ob):
    me = ob.data; me.calc_loop_triangles()
    V = np.array([v.co[:] for v in me.vertices])
    T = np.array([t.vertices[:] for t in me.loop_triangles])
    return V, T

def section(V, T, axis, val):
    a = V[T][:, :, axis] - val              # (n,3)
    segs = []
    s = np.sign(a); s[s == 0] = 1e-9
    mask = ~((s[:, 0] > 0) & (s[:, 1] > 0) & (s[:, 2] > 0) | (s[:, 0] < 0) & (s[:, 1] < 0) & (s[:, 2] < 0))
    other = [i for i in range(3) if i != axis]
    for tri, d in zip(V[T][mask], a[mask]):
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if (d[i] > 0) != (d[j] > 0):
                t = d[i]/(d[i]-d[j]); p = tri[i] + t*(tri[j]-tri[i]); pts.append(p[other])
        if len(pts) == 2:
            segs.append(pts)
    return np.array(segs)

def outline(V, T, axis):
    """silhueta aproximada: arestas de contorno (todas as arestas projetadas, cinza claro)"""
    other = [i for i in range(3) if i != axis]
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    return V[E][:, :, other]

def dim(ax, p0, p1, off, text, horiz=True, fs=7):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    if horiz:
        y = off
        ax.plot([p0[0], p0[0]], [p0[1], y], lw=0.4, c='k'); ax.plot([p1[0], p1[0]], [p1[1], y], lw=0.4, c='k')
        ax.annotate('', (p0[0], y), (p1[0], y), arrowprops=dict(arrowstyle='<->', lw=0.6))
        ax.text((p0[0]+p1[0])/2, y, text, ha='center', va='bottom', fontsize=fs, backgroundcolor='white')
    else:
        x = off
        ax.plot([p0[0], x], [p0[1], p0[1]], lw=0.4, c='k'); ax.plot([p1[0], x], [p1[1], p1[1]], lw=0.4, c='k')
        ax.annotate('', (x, p0[1]), (x, p1[1]), arrowprops=dict(arrowstyle='<->', lw=0.6))
        ax.text(x, (p0[1]+p1[1])/2, text, ha='left', va='center', fontsize=fs, rotation=90, backgroundcolor='white')

def draw_view(ax, V, T, axis, cutval, title, light=True):
    if light:
        O = outline(V, T, axis)
        step = max(1, len(O)//40000)
        for s in O[::step]:
            ax.plot(s[:, 0], s[:, 1], lw=0.15, c='0.8')
    S = section(V, T, axis, cutval)
    for s in S:
        ax.plot(s[:, 0], s[:, 1], lw=0.9, c='k')
    ax.set_aspect('equal'); ax.set_title(title, fontsize=8); ax.tick_params(labelsize=6); ax.grid(lw=0.2, alpha=0.5)

def sheet(name, ob, notes, dims_fn, cuts=None):
    V, T = tris(ob)
    mn, mx = V.min(0), V.max(0); c = (mn+mx)/2
    cuts = cuts or dict(z=c[2], y=0.0 if mn[1] < 0 < mx[1] else c[1], x=0.0 if mn[0] < 0 < mx[0] else c[0])
    fig = plt.figure(figsize=(16.5, 11.7))
    fig.suptitle(f'LIGA LAB · Macaron Charger Case · {name}   (mm, escala real; cortes gerados da malha)', fontsize=11, x=0.02, ha='left')
    a1 = fig.add_axes([0.04, 0.52, 0.42, 0.40]); a2 = fig.add_axes([0.52, 0.52, 0.42, 0.40]); a3 = fig.add_axes([0.04, 0.05, 0.42, 0.40])
    draw_view(a1, V, T, 2, cuts['z'], f'Vista superior (XY) · corte em z={cuts["z"]:.1f}')
    draw_view(a2, V, T, 1, cuts['y'], f'Vista frontal (XZ) · corte em y={cuts["y"]:.1f}')
    draw_view(a3, V, T, 0, cuts['x'], f'Vista lateral (YZ) · corte em x={cuts["x"]:.1f}')
    dims_fn(a1, a2, a3, mn, mx)
    at = fig.add_axes([0.52, 0.05, 0.44, 0.40]); at.axis('off')
    txt = f'Envelope (X × Y × Z): {mx[0]-mn[0]:.2f} × {mx[1]-mn[1]:.2f} × {mx[2]-mn[2]:.2f}\n\n' + '\n'.join(notes)
    at.text(0, 1, txt, va='top', fontsize=9, family='monospace')
    fig.savefig(os.path.join(OUT, name + '.png'), dpi=110)
    PDF.savefig(fig); plt.close(fig)

def bbox_dims(a1, a2, a3, mn, mx):
    dim(a1, (mn[0], mn[1]), (mx[0], mn[1]), mn[1]-6, f'{mx[0]-mn[0]:.1f}')
    dim(a1, (mx[0], mn[1]), (mx[0], mx[1]), mx[0]+4, f'{mx[1]-mn[1]:.1f}', horiz=False)
    dim(a2, (mn[0], mn[2]), (mx[0], mn[2]), mn[2]-5, f'{mx[0]-mn[0]:.1f}')
    dim(a2, (mx[0], mn[2]), (mx[0], mx[2]), mx[0]+4, f'{mx[2]-mn[2]:.1f}', horiz=False)
    dim(a3, (mn[1], mn[2]), (mx[1], mn[2]), mn[2]-5, f'{mx[1]-mn[1]:.1f}')
    dim(a3, (mx[1], mn[2]), (mx[1], mx[2]), mx[1]+4, f'{mx[2]-mn[2]:.1f}', horiz=False)
    for a in (a1, a2, a3):
        a.margins(0.12)

PDF = PdfPages(os.path.join(OUT, 'desenhos_tecnicos.pdf'))
ob = lambda n: bpy.data.objects[n + '_IMPRESSAO']

def sleeve_dims(a1, a2, a3, mn, mx):
    bbox_dims(a1, a2, a3, mn, mx)
    Wi, Ti = DV['Wi'], DV['Ti']
    dim(a1, (-Wi/2, Ti/2), (Wi/2, Ti/2), Ti/2+3, f'interno {Wi:.1f}')
    dim(a1, (-Wi/2+4, -Ti/2), (-Wi/2+4, Ti/2), -Wi/2+6, f'interno {Ti:.1f}', horiz=False)
sheet('P01_Capinha', ob('P01_Capinha'), [
    f"Largura/espessura internas: {DV['Wi']:.1f} × {DV['Ti']:.1f} (folga {P['fit']} por lado)",
    f"Largura/espessura externas: {DV['Wo']:.1f} × {DV['To']:.1f}  · parede mínima {P['wall']}",
    f"Raio interno dos cantos: {DV['ri']:.1f} · raio externo: {DV['ro']:.1f} (curvatura do cabo)",
    f"Altura: {P['sleeve_H']} · lábio inferior {P['lip_w']} × {P['lip_h']} (batente / acesso USB-A)",
    f"Abertura superior livre (chanfro 0,8) · nada avança sobre plugue/pinos",
    f"Ressaltos de trava: Ø{2*P['bump_r']:.1f}, altura {P['bump_h']} (z=1,5 e z=45,5)",
    "Impressão: lábio na mesa, sem suporte, 3 perímetros (parede 1,2 = 3 × 0,4)",
], sleeve_dims, dict(z=30, y=0, x=0))
sheet('P02_Guia_inferior_com_docas', ob('P02_Guia_inferior_com_docas'), [
    f"Banda: folga {P['fit']} sobre a capinha, espessura {P['band_t']}, encaixe por ressalto",
    f"Flange: alcance {P['flange_reach']} além da face da capinha (cabo Ø{P['cable_d']}),",
    "  face inferior a 45° (sem suporte), borda arredondada R1,2",
    f"Doca USB-A (+X): berço {P['usba'][0]}×{P['usba'][1]} + folga {P['fit']}, presilhas sobrepõem {P['lip_over']}",
    "  apenas sobre o corpo plástico (metal livre)",
    f"Doca USB-C (−X): berço {P['usbc'][0]}×{P['usbc'][1]} + folga {P['fit']}",
    "Impressão: banda na mesa; a extremidade inferior da doca USB-A precisa",
    "  de suporte pequeno (ou 'support enforcer') - ver relatório",
], bbox_dims, dict(z=4.5, y=0, x=38))
sheet('P03_Guia_superior', ob('P03_Guia_superior'), [
    "Mesma seção da guia inferior, sem docas.",
    f"Zona de enrolamento entre flanges: {P['zone_len']} mm",
    "Impressão: banda na mesa (flange 45° para cima), sem suporte",
], bbox_dims, dict(z=4.5, y=0, x=0))
sheet('P04_Anel_recheio', ob('P04_Anel_recheio'), [
    f"Altura {2*P['g']-0.1:.1f} · parede estrutural {P['ring_wall']} · cor creme",
    f"Diâmetro interno (eixo Y): {2*(CAV['Rc']+P['spig_t']+P['fit']):.1f} · oval k={CAV['k']}",
    f"Ranhura para o cordão da espiga: profundidade {P['bead']+0.15:.2f}, a {P['spig_depth']/2} da face",
    f"Folga radial espiga/anel: {P['fit']} · encaixe {P['spig_depth']} mm por lado",
    "Impressão: deitado, sem suporte",
], bbox_dims, dict(z=0.5, y=0, x=0))
for n in ('P05_Casquinha_superior', 'P06_Casquinha_inferior'):
    sheet(n, ob(n), [
        f"Cavidade: Rc={CAV['Rc']:.2f} (Y) × {CAV['Rc']*CAV['k']:.2f} (X), cúpula superelíptica p={CAV['p']}",
        f"Altura interna da cúpula acima do anel: {CAV['Hd']:.2f} · parede ≥ {P['shell_wall']} (medida ≥ {REP['shell_wall_min_sampled']:.2f})",
        f"Espiga: espessura {P['spig_t']}, profundidade {P['spig_depth']}, cordão {P['bead']} (interferência 0,3),",
        "  8 fendas → 8 travas flexíveis",
        "Pé crespo irregular (ruído procedural) e textura fina 0,2 mm",
        "Postes de apoio Ø5 tocando a capinha com folga 0,5",
        "Monograma LG em baixo-relevo 0,6 (só casquinha superior)",
        "Impressão: borda aberta na mesa; suportes em árvore somente sob a",
        "  abóbada interna e postes ('apenas na mesa'), invisíveis por fora",
    ], bbox_dims, dict(z=12, y=0, x=0))

# conjunto: corte lateral com carregador e cabo
fig = plt.figure(figsize=(16.5, 11.7)); fig.suptitle('Conjunto montado - corte no plano YZ (x=0) e XY (z=0)', fontsize=11, x=0.02, ha='left')
a1 = fig.add_axes([0.04, 0.08, 0.44, 0.82]); a2 = fig.add_axes([0.53, 0.08, 0.44, 0.82])
cols = {'P0': 'k', 'REF_Carregador': 'tab:blue', 'REF_Plugue': 'tab:blue', 'REF_Cabo': 'tab:red', 'REF_Con': 'tab:green'}
for o in bpy.data.objects:
    if o.type != 'MESH' or o.name.endswith('_IMPRESSAO') or o.name.startswith('T0') or not (o.name.startswith('P0') or o.name.startswith('REF')):
        continue
    col = next(v for k, v in cols.items() if o.name.startswith(k))
    V, T = tris(o); V = (np.array(o.matrix_world) @ np.c_[V, np.ones(len(V))].T).T[:, :3]
    for ax, axis in ((a1, 0), (a2, 2)):
        for s in section(V, T, axis, 0.0 if axis == 0 else 0.0):
            ax.plot(s[:, 0], s[:, 1], lw=0.7, c=col)
for ax, t in ((a1, 'Corte YZ (x=0): eixo vertical = eixo do macaron'), (a2, 'Corte XY (z=0): plano médio')):
    ax.set_aspect('equal'); ax.grid(lw=0.2); ax.set_title(t, fontsize=9); ax.tick_params(labelsize=6)
env = REP['macaron_envelope']
a2.text(0.01, 0.01, f"Envelope do macaron: {env['x']:.1f} (X) × {env['y']:.1f} (Y) × {env['z']:.1f} (Z)", transform=a2.transAxes, fontsize=9)
fig.savefig(os.path.join(OUT, 'Conjunto_cortes.png'), dpi=110); PDF.savefig(fig); plt.close(fig)

# mesa de impressão (vista de cima, 256 x 256)
fig, axs = plt.subplots(1, 3, figsize=(16.5, 6)); fig.suptitle('Orientação e posicionamento na mesa (Bambu Lab P2S, 256 × 256 mm)', fontsize=11)
plates = [['P05_Casquinha_superior'], ['P06_Casquinha_inferior'], ['P04_Anel_recheio', 'P01_Capinha', 'P02_Guia_inferior_com_docas', 'P03_Guia_superior']]
offs = {'P04_Anel_recheio': (-68, 0), 'P01_Capinha': (60, 0), 'P02_Guia_inferior_com_docas': (60, -62), 'P03_Guia_superior': (60, 58)}
lay = json.load(open(os.path.join(ROOT, 'report', 'print_layout.json')))
colors = {'P05': '#F2B8C6', 'P06': '#F2B8C6', 'P04': '#F4E9D3', 'P01': '#BBB6B0', 'P02': '#DDDDDD', 'P03': '#CCCCCC'}
for ax, pl in zip(axs, plates):
    ax.add_patch(plt.Rectangle((-128, -128), 256, 256, fc='0.15', ec='k'))
    for n in pl:
        V, T = tris(ob(n)); o = offs.get(n, (0, 0)) if len(pl) > 1 else (0, 0)
        P2 = V[:, :2] + o
        ax.triplot(P2[:, 0], P2[:, 1], T[::3], lw=0.05, color=colors[n[:3]])
        ax.text(o[0], o[1], n.split('_', 1)[0], color='w', ha='center', fontsize=8)
    ax.set_xlim(-130, 130); ax.set_ylim(-130, 130); ax.set_aspect('equal')
    ax.set_title(' / '.join(f"{n.split('_',1)[0]}: {lay[n]['orient']}" for n in pl), fontsize=6.5, wrap=True)
fig.savefig(os.path.join(OUT, 'Mesa_impressao_layout.png'), dpi=110); PDF.savefig(fig); plt.close(fig)
PDF.close(); print('drawings ok')
