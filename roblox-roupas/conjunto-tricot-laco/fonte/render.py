# Renderiza previas do .blend gerado pelo build.py
# Uso: python render.py -- <arquivo.blend> <pasta_saida> [views] [pose]
import bpy, sys, os, math
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
BLEND, OUT = argv[0], argv[1]
VIEWS = argv[2].split(',') if len(argv) > 2 else ['front', 'back']
POSE = argv[3] if len(argv) > 3 else 'a'
RES = int(argv[4]) if len(argv) > 4 else 900
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
arm = bpy.data.objects['Armature']
icage = [o for o in bpy.data.objects if o.name.endswith('_InnerCage')][0]
ocage = [o for o in bpy.data.objects if o.name.endswith('_OuterCage')][0]
garment = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm and not o.name.endswith('_Att')][0]
SHOW_CAGE = 'cage' in POSE

# manequim de apoio = copia da cage interna, com pesos rigidos simples para testar poses
body = icage.copy()
body.data = icage.data.copy()
body.name = 'BodyProxy'
sc.collection.objects.link(body)
mw = icage.matrix_world.copy()
body.parent = None
body.matrix_world = mw
for p in body.data.polygons:
    p.use_smooth = True
bm = bpy.data.materials.new('BodyMat')
bm.use_nodes = True
b = [n for n in bm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
b.inputs['Base Color'].default_value = (0.36, 0.37, 0.40, 1)
b.inputs['Roughness'].default_value = 0.6
body.data.materials.clear()
body.data.materials.append(bm)
segs = {}
for bn in arm.data.bones:
    h = arm.matrix_world @ bn.head_local
    kids = [c for c in bn.children]
    t = arm.matrix_world @ kids[0].head_local if kids else h + (arm.matrix_world.to_3x3() @ (bn.tail_local - bn.head_local)).normalized() * 0.45
    if bn.name in ('UpperTorso',):
        t = Vector((0, h.y, 1.6))
    if bn.name == 'LowerTorso':
        h = Vector((0, 0, -0.25)); t = Vector((0, 0, 0.26))
    if bn.name in ('Root', 'HumanoidRootNode'):
        continue
    segs[bn.name] = (h, t)


def seg_dist(p, a, b):
    ab = b - a
    t = max(0, min(1, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


for name in segs:
    body.vertex_groups.new(name=name)
for v in body.data.vertices:
    p = mw @ v.co
    ds = sorted(((seg_dist(p, *segs[n]), n) for n in segs))[:2]
    w = [1 / max(d, 1e-3) ** 6 for d, n in ds]
    for (d, n), x in zip(ds, w):
        body.vertex_groups[n].add([v.index], x / sum(w), 'REPLACE')
md = body.modifiers.new('Armature', 'ARMATURE')
md.object = arm
icage.hide_render = True
ocage.hide_render = not SHOW_CAGE
if SHOW_CAGE:
    cm = bpy.data.materials.new('CageMat')
    cm.use_nodes = True
    cb = [n for n in cm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    cb.inputs['Base Color'].default_value = (0.1, 0.5, 0.9, 1)
    cb.inputs['Alpha'].default_value = 0.35
    ocage.data.materials.clear()
    ocage.data.materials.append(cm)
    for p in ocage.data.polygons:
        p.use_smooth = True
for o in bpy.data.objects:
    if o.name.endswith('_Att'):
        o.hide_render = True
if 'nobody' in POSE:
    body.hide_render = True

# pose
if 'down' in POSE or 'tpose' in POSE or 'wave' in POSE:
    AI = arm.matrix_world.inverted()

    def rot_bone(name, axis_world, deg):
        pb = arm.pose.bones[name]
        piv = arm.matrix_world @ pb.bone.head_local
        R = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, axis_world) @ Matrix.Translation(-piv)
        pb.matrix = AI @ R @ arm.matrix_world @ pb.matrix
        bpy.context.view_layer.update()

    Y = Vector((0, 1, 0))
    if 'down' in POSE:
        rot_bone('LeftUpperArm', Y, 28)
        rot_bone('RightUpperArm', Y, -28)
    if 'tpose' in POSE:
        rot_bone('LeftUpperArm', Y, -50)
        rot_bone('RightUpperArm', Y, 50)
    if 'wave' in POSE:
        rot_bone('LeftUpperArm', Y, -95)
        rot_bone('LeftLowerArm', Y, -40)
        rot_bone('RightUpperArm', Vector((1, 0, 0)), -35)

# cena
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 96 if RES >= 900 else 40
sc.cycles.use_denoising = True
sc.render.resolution_x = RES
sc.render.resolution_y = int(RES * 1.1)
sc.render.film_transparent = False
sc.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('W')
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.045, 0.043, 0.045, 1)
bg.inputs[1].default_value = 1.0
sc.world = world


def light(name, loc, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.size = size
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    o.location = loc
    sc.collection.objects.link(o)
    d = Vector((0, 0, 0.8)) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o


cam_d = bpy.data.cameras.new('Cam')
cam_d.type = 'ORTHO'
cam = bpy.data.objects.new('Cam', cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
TGT = {'front': (0, -1, 0.05), 'back': (0, 1, 0.05), 'side': (1, 0, 0.05), 'q': (0.75, -1, 0.25), 'qb': (-0.75, 1, 0.3),
       'top': (0, -0.45, 1), 'low': (0.5, -1, -0.55), 'close': (0.15, -1, 0.1)}
for vname in VIEWS:
    d = Vector(TGT[vname]).normalized()
    center = Vector((0, 0, 0.72))
    cam_d.ortho_scale = 4.3
    if vname == 'close':
        center = Vector((0, 0, 0.95))
        cam_d.ortho_scale = 1.9
    cam.location = center + d * 8
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o, do_unlink=True)
    right = d.cross(Vector((0, 0, 1))).normalized()
    light('key', center + d * 5 + right * 3.5 + Vector((0, 0, 3.5)), 900, 4)
    light('fill', center + d * 5 - right * 4 + Vector((0, 0, 0.5)), 420, 6)
    light('rim', center - d * 4 + Vector((0, 0, 4)), 400, 4)
    sc.render.filepath = os.path.join(OUT, f'{vname}_{POSE}.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', sc.render.filepath)
