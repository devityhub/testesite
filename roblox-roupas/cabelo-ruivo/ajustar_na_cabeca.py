# Ajusta o cabelo a cabeca do manequim Classic do Roblox e exporta FBX pronto para o Accessory Fitting Tool.
# Uso: python fit.py -- <ClassicMannequin.fbx> <cabelo.fbx> <pasta_saida> <nome> [folga] [escala_extra]
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
MAN, HAIR, OUT, NAME = argv[:4]
CLEAR = float(argv[4]) if len(argv) > 4 else 0.02
FIXS = float(argv[5]) if len(argv) > 5 else 0.0
EXTRA = 1.0
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=MAN)
for o in list(bpy.data.objects):
    if o.type != 'MESH' or not o.name.endswith('_Geo'):
        bpy.data.objects.remove(o, do_unlink=True)
body = [o for o in bpy.data.objects]
head = bpy.data.objects['Head_Geo']
bpy.ops.import_scene.fbx(filepath=HAIR)
hair = [o for o in bpy.data.objects if o.type == 'MESH' and o not in body][0]
for o in list(bpy.data.objects):
    if o not in body and o is not hair:
        bpy.data.objects.remove(o, do_unlink=True)
hair.parent = None
# frente do cabelo (+X) -> frente do manequim (-Y)
M0 = Matrix.Rotation(math.radians(-90), 4, 'Z') @ hair.matrix_world
hair.data.transform(M0)
hair.matrix_world = Matrix.Identity(4)
hair.data.update()


def bvh_of(o):
    m = o.data
    vs = [o.matrix_world @ v.co for v in m.vertices]
    return BVHTree.FromPolygons(vs, [tuple(p.vertices) for p in m.polygons]), np.array([list(v) for v in vs])


hb, HV = bvh_of(head)
rb, RV = bvh_of(hair)
o_c = Vector(((HV[:, 0].min() + HV[:, 0].max()) / 2, (HV[:, 1].min() + HV[:, 1].max()) / 2, (HV[:, 2].min() + HV[:, 2].max()) / 2))
print('head center', o_c, 'head bb', HV.min(0), HV.max(0))
print('hair bb (rotated)', RV.min(0), RV.max(0))

# direcoes
N = 900
dirs = []
for i in range(N):
    z = 1 - 2 * (i + 0.5) / N
    r = math.sqrt(1 - z * z)
    a = i * math.pi * (3 - math.sqrt(5))
    d = Vector((r * math.cos(a), r * math.sin(a), z))
    if d.z > 0.45 or (d.y > 0.25 and d.z > -0.2) or (abs(d.x) > 0.75 and d.y > -0.1 and d.z > 0.0):
        dirs.append(d)
rh = []
for d in dirs:
    hit = hb.ray_cast(o_c + d * 5, -d)
    rh.append(5 - hit[3] if hit[0] is not None else 0.0)
rh = np.array(rh)
print('dirs', len(dirs), 'head r min/max', rh.min(), rh.max())


def score(c):
    rr = []
    miss = 0
    for d in dirs:
        hit = rb.ray_cast(c, d)
        if hit[0] is None:
            rr.append(np.nan); miss += 1
        else:
            rr.append(hit[3])
    rr = np.array(rr)
    ok = ~np.isnan(rr) & (rr > 1e-4)
    if ok.sum() < len(dirs) * 0.75:
        return 1e9, miss, None
    if FIXS:
        cl = FIXS * rr[ok] - rh[ok]
        return -float(np.percentile(cl, 4)), miss, cl
    need = (rh[ok] + CLEAR) / rr[ok]
    return float(need.max()), miss, need


mn, mx = RV.min(0), RV.max(0)
best = (1e9, None, 0)
for x in np.linspace(-0.04, 0.04, 5):
    for y in np.linspace(mn[1] * 0.5, mx[1] * 0.5, 15):
        for z in np.linspace(mn[2] + 0.45 * (mx[2] - mn[2]), mx[2] - 0.08 * (mx[2] - mn[2]), 22):
            c = Vector((x, y, z))
            s, miss, _ = score(c)
            if s < best[0]:
                best = (s, c, miss)
s0, c0, _ = best
step = Vector((0.02, 0.02, 0.02))
for it in range(4):
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = c0 + Vector((dx * step.x, dy * step.y, dz * step.z))
                s, miss, _ = score(c)
                if s < best[0]:
                    best = (s, c, miss)
    s0, c0, _ = best
    step *= 0.5
s, c, miss = best
s_, miss, need = score(c)
print('best scale', s, 'center', c, 'miss', miss, 'need pct', np.percentile(need, [50, 90, 99, 100]))
if FIXS:
    print('clearance pct', np.percentile(need, [0, 4, 25, 50, 90]))
    s = FIXS
T = Matrix.Translation(o_c) @ Matrix.Scale(s, 4) @ Matrix.Translation(-c)
hair.data.transform(T)
hair.data.update()
rb, RV = bvh_of(hair)
# verificacao: vertices da cabeca cobertos x fora
top = Vector((0, o_c.y, HV[:, 2].max()))
bb0, bb1 = RV.min(0), RV.max(0)
rep = {
    'escala': s, 'centro_cavidade': list(c), 'cabeca_topo': list(top),
    'cabelo_bb_min': bb0.tolist(), 'cabelo_bb_max': bb1.tolist(),
    'tamanho': (bb1 - bb0).tolist(),
    'acima_do_topo': float(bb1[2] - top.z), 'abaixo_do_topo': float(top.z - bb0[2]),
    'frente': float(top.y - bb0[1]), 'atras': float(bb1[1] - top.y), 'meia_largura': float(max(-bb0[0], bb1[0])),
    'centro_bbox_menos_topo': ((bb0 + bb1) / 2 - np.array(top)).tolist(),
    'tris': sum(len(p.vertices) - 2 for p in hair.data.polygons),
}
# cabeca atravessando o cabelo na regiao coberta
poke = 0; tot = 0
for d, r in zip(dirs, rh):
    hit = rb.ray_cast(o_c, d)
    if hit[0] is None:
        continue
    tot += 1
    if hit[3] < r:
        poke += 1
rep['direcoes_cobertas'] = tot; rep['direcoes_cabeca_atravessa'] = poke
print(json.dumps(rep, indent=1))
json.dump(rep, open(os.path.join(OUT, NAME + '_ajuste.json'), 'w'), indent=1)
hair.name = NAME
hair.data.name = NAME
for p in hair.data.polygons:
    p.use_smooth = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, NAME + '_com_manequim.blend'))
# exporta so o cabelo
bpy.ops.object.select_all(action='DESELECT')
hair.select_set(True)
bpy.context.view_layer.objects.active = hair
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, apply_scale_options='FBX_SCALE_UNITS',
                         add_leaf_bones=False, path_mode='COPY', embed_textures=True, bake_anim=False, object_types={'MESH'})
print('exported')
