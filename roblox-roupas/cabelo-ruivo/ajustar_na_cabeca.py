# Encaixa o cabelo na cabeca do manequim Classic do Roblox (cabeca dentro da touca, franja acima dos olhos).
# Uso: python ajustar_na_cabeca.py -- <ClassicMannequin.fbx> <cabelo.fbx> <pasta_saida> <nome> [escala_xy] [escala_z] [folga] [giro_graus] [x_simetria]
# Este cabelo: escala_xy 3.8, escala_z 3.2, folga 0.04, giro -22, x_simetria 0.024
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
MAN, HAIR, OUT, NAME = argv[:4]
SXY = float(argv[4]) if len(argv) > 4 else 3.3
SZ = float(argv[5]) if len(argv) > 5 else SXY
MARG = float(argv[6]) if len(argv) > 6 else 0.07
YAW = float(argv[7]) if len(argv) > 7 else 0.0   # giro em torno do eixo vertical para endireitar o cabelo
X0 = float(argv[8]) if len(argv) > 8 else None   # plano de simetria do cabelo (unidades do arquivo, depois do giro)
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=MAN)
for o in list(bpy.data.objects):
    if o.type != 'MESH' or not o.name.endswith('_Geo'):
        bpy.data.objects.remove(o, do_unlink=True)
body = list(bpy.data.objects)
head = bpy.data.objects['Head_Geo']
bpy.ops.import_scene.fbx(filepath=HAIR)
hair = [o for o in bpy.data.objects if o.type == 'MESH' and o not in body][0]
for o in list(bpy.data.objects):
    if o not in body and o is not hair:
        bpy.data.objects.remove(o, do_unlink=True)
hair.parent = None
# frente do cabelo (+X) -> frente do manequim (-Y); escala
M0 = Matrix.Diagonal((SXY, SXY, SZ, 1)) @ Matrix.Rotation(math.radians(YAW), 4, 'Z') @ Matrix.Rotation(math.radians(-90), 4, 'Z') @ hair.matrix_world
hair.data.transform(M0)
hair.matrix_world = Matrix.Identity(4)
hair.data.update()


def arr(o):
    return np.array([list(o.matrix_world @ v.co) for v in o.data.vertices])


def bvh(o, V):
    return BVHTree.FromPolygons([Vector(v) for v in V], [tuple(p.vertices) for p in o.data.polygons])


HV = arr(head); hb = bvh(head, HV)
RV = arr(hair); rb = bvh(hair, RV)
o_c = Vector(((HV[:, 0].min() + HV[:, 0].max()) / 2, (HV[:, 1].min() + HV[:, 1].max()) / 2, (HV[:, 2].min() + HV[:, 2].max()) / 2))
ztop = HV[:, 2].max()
# centro da touca em x: centroide da parte alta
hi = RV[RV[:, 2] > RV[:, 2].min() + 0.75 * (RV[:, 2].max() - RV[:, 2].min())]
tx = -float(hi[:, 0].mean()) if X0 is None else -X0 * SXY
N = 1400
dome, back = [], []
for i in range(N):
    z = 1 - 2 * (i + 0.5) / N
    r = math.sqrt(1 - z * z)
    a = i * math.pi * (3 - math.sqrt(5))
    d = Vector((r * math.cos(a), r * math.sin(a), z))
    if d.z > 0.5:
        dome.append(d)
    elif d.y > 0.35 and d.z > 0.0:
        back.append(d)


def rhead(d):
    h = hb.ray_cast(o_c + d * 8, -d)
    return 8 - h[3]


RD = [rhead(d) for d in dome]; RB = [rhead(d) for d in back]


def clear(t):
    # folga minima entre a superficie de fora do cabelo e a cabeca (cabelo deslocado por t)
    mn = 9
    for ds, rs, must in ((dome, RD, True), (back, RB, False)):
        for d, r in zip(ds, rs):
            h = rb.ray_cast(o_c + d * 8 - t, -d)
            if h[0] is None or 8 - h[3] < 0:
                if must and (d.z > 0.8 or d.y > 0.1):
                    return -9
                continue
            mn = min(mn, 8 - h[3] - r)
    return mn


best = None
for ty in np.arange(-0.5, 0.51, 0.05):
    last = None
    for tz in np.arange(ztop + 1.5, ztop - 2.0, -0.02):
        t = Vector((tx, o_c.y + ty, tz - RV[:, 2].max()))  # topo do cabelo em tz
        if clear(t) >= MARG:
            last = (tz, t.copy())
        elif last is not None:
            break
    if last and (best is None or last[0] < best[0] - 1e-6):
        best = (last[0], last[1], ty)
if best is None:
    print('SEM SOLUCAO'); sys.exit()
tz, t, ty = best
print('melhor: topo do cabelo em', tz, 'ty', ty, 't', t, 'folga', clear(t))
hair.data.transform(Matrix.Translation(t)); hair.data.update()
RV = arr(hair); rb = bvh(hair, RV)
# altura do topo da touca (sem orelhas) e base da franja
crown = rb.ray_cast(Vector((0, o_c.y, ztop + 5)), Vector((0, 0, -1)))
franja = None
for z in np.arange(ztop + 0.3, ztop - 1.2, -0.01):
    hits = 0
    for x in (-0.2, -0.1, 0.0, 0.1, 0.2):
        hh = rb.ray_cast(Vector((x, -4, z)), Vector((0, 1, 0)))
        hd = hb.ray_cast(Vector((x, -4, z)), Vector((0, 1, 0)))
        if hh[0] is not None and (hd[0] is None or hh[3] < hd[3]):
            hits += 1
    if hits >= 3:
        franja = z
    elif franja is not None:
        break
bb0, bb1 = RV.min(0), RV.max(0)
top = np.array([0, o_c.y, ztop])
rep = {'escala_xy': SXY, 'escala_z': SZ, 'folga_min': clear(Vector((0, 0, 0))),
       'touca_acima_do_topo_da_cabeca': float(ztop + 5 - crown[3] - ztop) if crown[0] is not None else None,
       'franja_abaixo_do_topo_da_cabeca': float(ztop - franja) if franja is not None else None,
       'olhos_abaixo_do_topo': float(ztop - 2.05),
       'acima_do_topo': float(bb1[2] - ztop), 'abaixo_do_topo': float(ztop - bb0[2]),
       'frente': float(top[1] - bb0[1]), 'atras': float(bb1[1] - top[1]), 'meia_largura': float(max(-bb0[0], bb1[0])),
       'tris': sum(len(p.vertices) - 2 for p in hair.data.polygons)}
print(json.dumps(rep, indent=1))
json.dump(rep, open(os.path.join(OUT, NAME + '_ajuste.json'), 'w'), indent=1)
hair.name = NAME; hair.data.name = NAME
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, NAME + '_com_manequim.blend'))
bpy.ops.object.select_all(action='DESELECT')
hair.select_set(True); bpy.context.view_layer.objects.active = hair
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, apply_scale_options='FBX_SCALE_UNITS',
                         add_leaf_bones=False, path_mode='COPY', embed_textures=True, bake_anim=False, object_types={'MESH'})
