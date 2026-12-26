# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Exercise all three actions on one independent Blender glTF import.

At each switch compare actual evaluated triangle corners, including skinning and
the three morphed tyres, with direct evaluation of the stored glTF channels.
"""
from pathlib import Path
import sys,bpy
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
f=scratch/'F-5E-1986-IHQ-LOD0-Inspection.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(f),import_pack_images=False)
sc=bpy.context.scene
ob=Read(f)
obj={o.name:o for o in sc.objects}
mesh={n:len(obj[n].data.polygons) for n in ob.mesh}
bones={n:len(o.data.bones) for n,o in obj.items() if o.type=='ARMATURE'}
act={a.name:list(a.frame_range) for a in bpy.data.actions}
imgs={i.name:list(i.size) for i in bpy.data.images}
result=dict(filename=f.name,sha256=digest(f),version=bpy.app.version_string,
            bones=bones,mesh=mesh,actions=act,images=imgs,materials=[i.name for i in bpy.data.materials],
            total=sum(mesh.values()),framerate=sc.render.fps)
assert result['total']==sum(ob.count(p) for m in ob.mesh.values() for p in m['primitives'])
assert len(act)==3 and len(imgs)==20 and len(bpy.data.materials)==10
for n,o in obj.items():
    if o.type!='MESH' or n in mesh:continue
    # Blender may create a guide for tiny bones in an excluded collection.
    used=sum(b.custom_shape==o for a in bpy.data.objects if a.type=='ARMATURE' for b in a.pose.bones)
    result.setdefault('importer_helpers',{})[n]=dict(vertices=len(o.data.vertices),
              triangles=len(o.data.polygons),visible=o.visible_get(),guide_for_bones=used)
    print('helper',n,result['importer_helpers'][n])
    assert used and not o.visible_get()
actions=[a['name'] for a in ob.d['animations']]
assert set(act)==set(actions)
targets=[]
for target in [*obj.values(),*bpy.data.shape_keys]:
    a=target.animation_data
    if not a:continue
    channels={t.name:t.strips[0] for t in a.nla_tracks}
    assert all(t.mute for t in a.nla_tracks) and set(channels)==set(act)
    targets.append((a,channels))
assert len(targets)==18
clips=[tracks(ob,i) for i in range(3)]
skin,=ob.d['skins']
joints=[ob.d['nodes'][i]['name'] for i in skin['joints']]
inv=ob.arr(skin['inverseBindMatrices']).astype('d').reshape(-1,4,4).transpose(0,2,1)
def test(index,t):
    for a,slots in targets:
        change=slots[actions[index]]
        a.action=change.action
        a.action_slot=change.action_slot
    tm=sc.render.fps*t
    sc.frame_set(int(tm),subframe=tm-int(tm))
    dg=bpy.context.evaluated_depsgraph_get()
    pose={key:interpolate(tt,v,t,key[1]=='rotation') for key,(tt,v) in clips[index].items()}
    tr=to_world(ob,pose)
    skinmat=np.array([tr[n] for n in joints])@inv
    tests={}
    for name,m in ob.mesh.items():
        e=obj[name].evaluated_get(dg)
        v=np.empty(len(e.data.vertices)*3,'f')
        e.data.vertices.foreach_get('co',v)
        ix=np.empty(len(e.data.loops),'i')
        e.data.loops.foreach_get('vertex_index',ix)
        xyz=apply(v.reshape(-1,3),np.array(e.matrix_world))
        got=xyz[ix][:,[0,2,1]]*[1.,1.,-1.]
        batches=[]
        for p in m['primitives']:
            a=p['attributes']
            x=ob.arr(a['POSITION']).astype('d')
            if p.get('targets'):
                w=pose[name,'weights'][0]
                x+=w*ob.arr(p['targets'][0]['POSITION'])
            if 'JOINTS_0' in a:
                weights=ob.arr(a['WEIGHTS_0'])
                assert np.all(weights[:,0]==255)
                mat=skinmat[ob.arr(a['JOINTS_0'])[:,0]]
                x=np.einsum('kij,kj->ki',mat[:,:3,:3],x)+mat[:,:3,3]
            else:x=apply(x,tr[name])
            batches.append(x[ob.arr(p['indices']).ravel()])
        expect=np.vstack(batches)
        assert expect.shape==got.shape
        tests[name]=float(np.linalg.norm(got-expect,axis=1).max()*1000)
    for n in ['PilotSocket_0','DesignEye_0',*('Station_'+str(i) for i in range(1,8))]:
        v=obj[n].evaluated_get(dg).matrix_world.translation
        tests[n]=float(np.linalg.norm(tr[n][:3,3]-[v.x,v.z,-v.y])*1000)
    print('sample',index,t,'worst mm',sorted(tests.items(),key=lambda u:-u[1])[:2])
    return dict(action=actions[index],time_s=t,mm=tests)
steps=[(2,0),(0,2.5),(0,7.5),(1,6.),(0,15.),(0,18.50),(0,21.5),(2,.5),
       (0,24.5),(0,31.5),(0,38.),(0,40.25),(1,11.),(0,0),(0,49.),(1,16.),(2,1.),(0,118.)]
result['steps']=[test(i,t) for i,t in steps]
result['max_error_mm']=max(max(k['mm'].values()) for k in result['steps'])
result['corners']=len(steps)*sum(mesh.values())*3
dump(scratch/'blender.json',result)
assert result['max_error_mm']<.07

