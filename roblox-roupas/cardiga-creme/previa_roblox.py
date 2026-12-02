# Previa de uma roupa estatica (.glb) no manequim Classic (corpo de blocos) do Roblox.
# Uso: python previa_roblox.py -- <ClassicMannequin.fbx> <roupa.glb> <pasta_saida> <res> <sx> <sy> <sz> <z_topo> <dy> <braco_graus> [cabelo.fbx]
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]
MAN, GLB, OUT = argv[:3]
RES = int(argv[3]); SX, SY, SZ, ZTOP, DY, ARM = [float(x) for x in argv[4:10]]
HAIR = argv[10] if len(argv) > 10 else None
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=MAN)
for o in list(bpy.data.objects):
    if o.type != 'MESH' or not o.name.endswith('_Geo'):
        bpy.data.objects.remove(o, do_unlink=True)
bm = bpy.data.materials.new('Corpo'); bm.use_nodes = True
b = [n for n in bm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
b.inputs['Base Color'].default_value = (0.62, 0.63, 0.66, 1); b.inputs['Roughness'].default_value = 0.7
for o in bpy.data.objects:
    o.data.materials.clear(); o.data.materials.append(bm)
    o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)
# bracos: gira as tres pecas de cada lado em torno do ombro
for side, sg in (('Left', 1), ('Right', -1)):
    ua = bpy.data.objects[side + 'UpperArm_Geo']
    V = np.array([list(v.co) for v in ua.data.vertices])
    top = V[V[:, 2] > V[:, 2].max() - 0.12]
    piv = Vector((float(top[:, 0].mean()), float(top[:, 1].mean()), float(V[:, 2].max() - 0.15)))
    R = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(sg * ARM), 4, 'Y') @ Matrix.Translation(-piv)
    for part in ('UpperArm', 'LowerArm', 'Hand'):
        bpy.data.objects[side + part + '_Geo'].data.transform(R)
    print(side, 'ombro', [round(x, 3) for x in piv])
body = list(bpy.data.objects)
BV = np.concatenate([np.array([list(v.co) for v in o.data.vertices]) for o in body])
print('corpo bb', BV.min(0).round(3), BV.max(0).round(3))
# roupa
bpy.ops.import_scene.gltf(filepath=GLB)
cl = [o for o in bpy.data.objects if o not in body and o.type == 'MESH'][0]
cl.parent = None
V = np.array([list(cl.matrix_world @ v.co) for v in cl.data.vertices])
rng = np.random.default_rng(0)
Q = V[rng.choice(len(V), min(1500, len(V)), replace=False)]


def sym(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    X = Q @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]).T
    best = (9, 0); c0 = (X[:, 0].min() + X[:, 0].max()) / 2
    for dx in np.arange(-0.02, 0.021, 0.005):
        Yv = X.copy(); Yv[:, 0] = 2 * (c0 + dx) - Yv[:, 0]
        d = np.sqrt(((X[:, None, :] - Yv[None, :, :]) ** 2).sum(-1)).min(1)
        e = float(np.mean(np.sort(d)[:int(len(d) * 0.85)]))
        if e < best[0]: best = (e, c0 + dx)
    return best


(err, x0), YAW = min((sym(math.radians(a)), a) for a in np.arange(-118, -101.5, 1.0))
cl.data.transform(Matrix.Rotation(math.radians(YAW), 4, 'Z') @ cl.matrix_world); cl.matrix_world = Matrix.Identity(4)
V = np.array([list(v.co) for v in cl.data.vertices])
T = Matrix.Translation((0, DY, ZTOP)) @ Matrix.Diagonal((SX, SY, SZ, 1)) @ Matrix.Translation((-x0, -(V[:, 1].min() + V[:, 1].max()) / 2, -V[:, 2].max()))
cl.data.transform(T); cl.data.update()
V = np.array([list(v.co) for v in cl.data.vertices])
print('giro', YAW, 'roupa bb', V.min(0).round(3), V.max(0).round(3))

# ajuste ao corpo: empurra para fora, a partir do eixo do tronco e de cada braco, os pontos da roupa
# que ficam dentro do corpo (aproxima o que as cages do Roblox fazem quando a roupa em camadas veste um corpo de blocos)
from mathutils.bvhtree import BVHTree
CLEAR = 0.04


def group(names):
    vs, fs = [], []
    for o in body:
        if any(k in o.name for k in names):
            n0 = len(vs); vs += [v.co.copy() for v in o.data.vertices]
            fs += [tuple(n0 + i for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs), np.array([list(v) for v in vs])


def ends(V, ax=2, frac=0.12):
    lo = V[V[:, ax] < V[:, ax].min() + frac * (V[:, ax].max() - V[:, ax].min())].mean(0)
    hi = V[V[:, ax] > V[:, ax].max() - frac * (V[:, ax].max() - V[:, ax].min())].mean(0)
    return Vector(lo), Vector(hi)


groups = []
bv, V = group(('Torso',))
yc = float((V[:, 1].min() + V[:, 1].max()) / 2)
sh = float(np.percentile(V[np.abs(V[:, 0]) > 0.5][:, 2], 98))   # altura dos ombros
groups.append((bv, Vector((0, yc, V[:, 2].min() + 0.15)), Vector((0, yc, sh - 0.3))))
for side in ('Left', 'Right'):
    bv, V = group((side + 'UpperArm', side + 'LowerArm'))
    lo, hi = ends(V)
    groups.append((bv, hi + (lo - hi) * 0.08, hi + (lo - hi) * 0.95))
print('eixos', [(tuple(round(x, 2) for x in a), tuple(round(x, 2) for x in b_)) for _, a, b_ in groups])


def push_pass():
    moved = 0
    for v in cl.data.vertices:
        p = v.co.copy(); ch = False
        for _ in range(2):
            for bv, a0, a1 in groups:
                ab = a1 - a0
                tt = max(0.0, min(1.0, (p - a0).dot(ab) / ab.length_squared))
                a = a0 + ab * tt
                d = p - a
                r = d.length
                if r < 1e-5: continue
                d /= r
                far = 0.0; o = a.copy(); acc = 0.0
                for _k in range(8):
                    h = bv.ray_cast(o, d)
                    if h[0] is None: break
                    acc += h[3]; far = acc; o = h[0] + d * 1e-4; acc += 1e-4
                if far > 0 and r < far + CLEAR:
                    p = a + d * (far + CLEAR); ch = True
        if ch:
            moved += 1; v.co = p
    return moved


orig = [v.co.copy() for v in cl.data.vertices]
n1 = push_pass()
nb = [[] for _ in cl.data.vertices]
for e in cl.data.edges:
    a, b_ = e.vertices; nb[a].append(b_); nb[b_].append(a)
disp = [v.co - o for v, o in zip(cl.data.vertices, orig)]
for _ in range(3):
    disp = [(d * 0.5 + sum((disp[j] for j in nb[i]), Vector()) / len(nb[i]) * 0.5) if nb[i] else d for i, d in enumerate(disp)]
for v, o, d in zip(cl.data.vertices, orig, disp):
    v.co = o + d
n2 = push_pass()
cl.data.update()
print('pontos ajustados ao corpo:', n1, 'de', len(orig), '| segunda passada:', n2)
for p in cl.data.polygons: p.use_smooth = True
if HAIR:
    bpy.ops.import_scene.fbx(filepath=HAIR)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48 if RES >= 700 else 24; sc.cycles.use_denoising = True
sc.render.resolution_x = RES; sc.render.resolution_y = int(RES * 1.15); sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('W'); w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.42, 0.44, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
sc.world = w
cd = bpy.data.cameras.new('C'); cd.type = 'ORTHO'; cd.ortho_scale = 5.0
cam = bpy.data.objects.new('C', cd); sc.collection.objects.link(cam); sc.camera = cam
ld = bpy.data.lights.new('L', 'SUN'); ld.energy = 1.6; ld.angle = 0.3
L = bpy.data.objects.new('L', ld); sc.collection.objects.link(L)
center = Vector((0, 0, 0.75))
for k, d in (('frente', (0, -1, 0.08)), ('3q', (0.7, -1, 0.25)), ('lado', (1, 0, 0.08)), ('costas', (0, 1, 0.08))):
    d = Vector(d).normalized()
    cam.location = center + d * 12; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    right = d.cross(Vector((0, 0, 1))).normalized()
    L.rotation_euler = (-(d + right * 0.5 + Vector((0, 0, 0.7))).normalized()).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, k + '.png'); bpy.ops.render.render(write_still=True)
