# reimporta o FBX exportado e confere contra o molde original
import bpy,sys
import numpy as np
argv=sys.argv[sys.argv.index('--')+1:]
def load(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=p)
    d={}
    for o in bpy.data.objects:
        e=dict(type=o.type,parent=o.parent.name if o.parent else None,ptype=o.parent_type,pbone=o.parent_bone)
        if o.type=='MESH':
            W=np.array([o.matrix_world@v.co for v in o.data.vertices])
            e.update(v=len(W),tris=sum(len(p.vertices)-2 for p in o.data.polygons),mn=W.min(0).round(3).tolist(),mx=W.max(0).round(3).tolist(),W=W,
                     uv=[u.name for u in o.data.uv_layers],vg=[g.name for g in o.vertex_groups],mats=[m.name for m in o.data.materials],
                     maxinf=max((len(v.groups) for v in o.data.vertices),default=0),
                     uvs=np.array([l.uv[:] for l in o.data.uv_layers[0].data]) if o.data.uv_layers else None,
                     imgs=[n.image.name+':'+str(tuple(n.image.size))+(':packed' if n.image.packed_file else ':file') for m in o.data.materials if m and m.use_nodes for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image])
        if o.type=='ARMATURE':
            e.update(bones={b.name:(o.matrix_world@b.head_local).to_tuple(3) for b in o.data.bones}, mw=[tuple(round(x,3) for x in r) for r in o.matrix_world])
        d[o.name]=e
    return d
ref=load(argv[0]); new=load(argv[1])
for k,e in new.items():
    print(k,{a:b for a,b in e.items() if a not in('W','bones','uvs','vg')})
A=new['Armature']; B=ref['Armature']
print('bones equal:',A['bones']==B['bones'],'| armature matrix equal:',A['mw']==B['mw'],'| nbones',len(A['bones']))
ic=[k for k in new if k.endswith('_InnerCage')][0]; oc=[k for k in new if k.endswith('_OuterCage')][0]
ric=[k for k in ref if k.endswith('_InnerCage')][0]
print('inner cage identical to template:',new[ic]['v']==ref[ric]['v'] and float(np.abs(new[ic]['W']-ref[ric]['W']).max())<1e-4,'| cage uv identical:',float(np.abs(new[ic]['uvs']-ref[ric]['uvs']).max())<1e-6, float(np.abs(new[oc]['uvs']-ref[ric]['uvs']).max())<1e-6)
print('outer-inner max disp',float(np.linalg.norm(new[oc]['W']-new[ic]['W'],axis=1).max()).__round__(3),'moved',int((np.linalg.norm(new[oc]['W']-new[ic]['W'],axis=1)>1e-4).sum()))
g=[k for k,e in new.items() if e['type']=='MESH' and not k.endswith(('Cage','_Att'))][0]
print('garment',g,'tris',new[g]['tris'],'max bone influences',new[g]['maxinf'],'uv range',new[g]['uvs'].min(0).round(3).tolist(),new[g]['uvs'].max(0).round(3).tolist(),'groups used',new[g]['vg'])
print('names ok:',ic==g+'_InnerCage',oc==g+'_OuterCage')
