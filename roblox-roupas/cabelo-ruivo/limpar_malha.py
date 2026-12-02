# Merge by Distance + modificador Smooth num FBX, com render antes/depois
# Uso: python process.py -- entrada.fbx pasta_saida nome [dist] [fator] [repeticoes]
import bpy,sys,os,bmesh
import numpy as np
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]
SRC,OUT,NAME=a[0],a[1],a[2]
DIST=float(a[3]) if len(a)>3 else 1e-4
FAC=float(a[4]) if len(a)>4 else 0.5
REP=int(a[5]) if len(a)>5 else 2
os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
sc=bpy.context.scene
ob=[o for o in bpy.data.objects if o.type=='MESH'][0]
def stats(tag):
    bm=bmesh.new(); bm.from_mesh(ob.data)
    W=np.array([ob.matrix_world@v.co for v in ob.data.vertices])
    print(tag,'verts',len(bm.verts),'tris',sum(len(f.verts)-2 for f in bm.faces),'boundary',sum(1 for e in bm.edges if e.is_boundary),'nonmanifold',sum(1 for e in bm.edges if not e.is_manifold),'size',(W.max(0)-W.min(0)).round(4).tolist())
    bm.free(); return W
def setup_render():
    sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=48; sc.cycles.use_denoising=True
    sc.render.resolution_x=700; sc.render.resolution_y=700; sc.view_settings.view_transform='Standard'
    w=bpy.data.worlds.new('W'); w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(0.42,0.42,0.42,1); bg.inputs[1].default_value=0.9; sc.world=w
    cd=bpy.data.cameras.new('C'); cd.type='ORTHO'; cd.ortho_scale=1.2; cam=bpy.data.objects.new('C',cd); sc.collection.objects.link(cam); sc.camera=cam
    ld=bpy.data.lights.new('K','SUN'); ld.energy=3.0; ld.angle=0.3; L=bpy.data.objects.new('K',ld); sc.collection.objects.link(L)
    return cam,L
cam,L=setup_render()
def render(tag):
    for name,d in (('frente',(1,0,0.08)),('costas',(-1,0,0.08)),('lado',(0,-1,0.08)),('3q',(1,-0.75,0.3))):
        d=Vector(d).normalized(); cam.location=d*5; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
        ldir=(d+d.cross(Vector((0,0,1)))*0.9+Vector((0,0,0.9))).normalized(); L.rotation_euler=(-ldir).to_track_quat('-Z','Y').to_euler()
        sc.render.filepath=os.path.join(OUT,f'{tag}_{name}.png'); bpy.ops.render.render(write_still=True)
W0=stats('ANTES ')
render('antes')
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
# 1) Merge by Distance
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
r=bpy.ops.mesh.remove_doubles(threshold=DIST)
bpy.ops.object.mode_set(mode='OBJECT')
stats(f'MERGE dist={DIST}')
# 2) modificador Smooth (aplicado)
md=ob.modifiers.new('Smooth','SMOOTH'); md.factor=FAC; md.iterations=REP
bpy.ops.object.modifier_apply(modifier=md.name)
if ob.data.has_custom_normals:
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
for p in ob.data.polygons: p.use_smooth=True
W1=stats(f'SMOOTH fator={FAC} rep={REP}')
if len(W0)==len(W1):
    d=np.linalg.norm(W1-W0,axis=1); print('deslocamento medio %.4f max %.4f'%(d.mean(),d.max()))
render('depois')
ob.name=NAME; ob.data.name=NAME
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT,NAME+'.fbx'),use_selection=False,object_types={'MESH','ARMATURE','EMPTY'},apply_scale_options='FBX_SCALE_UNITS',add_leaf_bones=False,bake_anim=False,path_mode='COPY',embed_textures=True)
print('exportado',os.path.join(OUT,NAME+'.fbx'))
