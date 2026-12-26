# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pose and read back the actual Interchange components and bone palette.

Adapted from the reviewed assembly49.py. Each assembly has its own folder and
preset. The source labels are captured before giving actors distinct UE names.
"""
import math
import struct

from reader import unpack, digest, interpolate
from paths10 import dump
import deformation

class Sequence:
    def __init__(self,path):
        if path.suffix == ".gz":
            from testdata import clips
            self.clips = clips()
            return
        d,b=unpack(path)
        self.clips=[]
        for anim in d['animations']:
            tracks={}
            for c in anim['channels']:
                s=anim['samplers'][c['sampler']]
                def read(i):
                    a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
                    assert a['componentType']==5126 and not v.get('byteStride')
                    width={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
                    off=v.get('byteOffset',0)+a.get('byteOffset',0)
                    return tuple(struct.iter_unpack('<'+'f'*width,b[off:off+v['byteLength']]))
                key=d['nodes'][c['target']['node']]['name'],c['target']['path']
                t=[a[0] for a in read(s['input'])]
                x=read(s['output']);assert len(x)==len(t)
                tracks[key]=t,x
            self.clips.append(tracks)
        assert len(self.clips)==3
    def pose(self,t,i=0):
        return {key:interpolate(tt,x,t,key[1]=='rotation') for key,(tt,x) in self.clips[i].items()}

def inspect_static(ue, model):
    """Inspect actual built UE vertex buffers during the shading diagnostic."""
    invalid = []
    for i in range(model.get_num_sections(0)):
        pos, ix, normal, uv, tangent = ue.ProceduralMeshLibrary.get_section_from_static_mesh(model, 0, i)
        for j, v in enumerate(tangent):
            tx = v.tangent_x
            if tx.x**2 + tx.y**2 + tx.z**2 < 1.e-8:
                invalid.append(dict(section=i, index=j,
                                    position=[pos[j].x, pos[j].y, pos[j].z],
                                    normal=[normal[j].x, normal[j].y, normal[j].z],
                                    uv=[uv[j].x, uv[j].y]))
    return invalid


def inventory(rig,parts,doc,folder):
    ue=rig.ue;objects={};tables={}
    for k,c in parts.items():
        who=objects[k]=dict(kind=c.get_class().get_name(),xyz=rig.scene.position(c.get_world_location()))
        user=c.get_asset_user_data_of_class(ue.InterchangeUserData)
        if user:
            who['metadata']={str(k):str(v) for k,v in user.get_editor_property('metadata').items() if str(k).startswith('ocs_')}
        if not isinstance(c,ue.MeshComponent):continue
        if isinstance(c,ue.SkeletalMeshComponent):
            who['bones']=[str(c.get_bone_name(j)) for j in range(c.get_num_bones())]
            model = c.get_skeletal_mesh_asset()
            who['asset']=model.get_name()
            subsystem = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
            who.update(vertices=subsystem.get_num_verts(model, 0), sections=subsystem.get_num_sections(model, 0))
        if isinstance(c,ue.StaticMeshComponent) and c.static_mesh:
            who['asset']=c.static_mesh.get_name()
            who['triangles']=c.static_mesh.get_num_triangles(0)
            who.update(vertices=c.static_mesh.get_num_vertices(0), sections=c.static_mesh.get_num_sections(0))
            if "shading" in rig.data["groups"]:
                who['flat_tangents'] = inspect_static(ue, c.static_mesh)
        who['slots']=[]
        for j in range(c.get_num_materials()):
            m=c.get_material(j)
            name=m.get_name() if m else None
            who['slots'].append(name)
            if not isinstance(m,ue.MaterialInstanceConstant) or name in tables:continue
            info=tables[name]={}
            for val in m.get_editor_property('texture_parameter_values'):
                a=val.parameter_value
                if isinstance(a,ue.Texture2D):
                    info[str(val.parameter_info.name)]=dict(name=a.get_name(),
                        size=[a.blueprint_get_size_x(),a.blueprint_get_size_y()],
                        srgb=a.get_editor_property('srgb'),flip_y=a.get_editor_property('flip_green_channel'),
                        compression=str(a.get_editor_property('compression_settings')))
    expected={n['name'] for n in doc['nodes']}
    imported=set(parts)|{n for a in objects.values() for n in a.get('bones',[])}
    report=dict(objects=objects,materials=tables,missing=sorted(expected-imported),
                textures=sorted(set(v['name'] for t in tables.values() for v in t.values())))
    dump(folder/'interchange.json',report)
    rig.data['stock']=dict(nodes=len(expected),missing=report['missing'],textures=report['textures'],
        slots=sum(len(s.get('slots',[])) for s in objects.values()),
        sections=sum(s.get('sections', 0) for s in objects.values()),
        vertices=sum(s.get('vertices', 0) for s in objects.values()))
    return report
def load_scene(rig,path,d,folder,first):
    ue=rig.ue
    parts={}
    def ingest(key,source):
        manager=ue.InterchangeManager.get_interchange_manager_scripted()
        params=ue.ImportAssetParameters()
        params.is_automated=True
        pipeline=rig.scene.lod0_stack(params)
        before=set(rig.actors.get_all_level_actors())
        src=manager.create_source_data(str(source))
        ok=manager.import_scene('/Game/P11/'+rig.token+'_'+folder.name,src,params)
        del pipeline
        ue.AutomationLibrary.finish_loading_before_screenshot()
        rig.data['scene_result']=ok
        for a in rig.actors.get_all_level_actors():
            if a in before:continue
            c=a.get_component_by_class(ue.SceneComponent)
            if c:c.set_mobility(ue.ComponentMobility.MOVABLE);parts[a.get_actor_label()]=c
        assert ok
        inventory(rig,parts,d,folder)
        for label,c in parts.items():
            c.get_owner().set_actor_label(folder.name+'_'+label,False)
        return list(rig.meshes(parts).values())
    rig.import_kit=ingest
    if first:
        rig.initialize(path)
    else:
        ingest("assembly",path)
    return parts

def get_tree(ue,doc,pose):
    # Build the file hierarchy in UE's pre-yaw import basis. TRS is
    # composed from the delivered file, including the extra shell leaves.
    out={}
    def visit(i,parent):
        n=doc['nodes'][i];key=n['name']
        def tr(field,default):
            return pose.get((key,field),n.get(field,default))
        x,y,z=tr('translation',[0,0,0])
        a,b,c,d=tr('rotation',[0,0,0,1])
        u,v,w=tr('scale',[1,1,1])
        local=ue.Transform()
        local.translation=ue.Vector(100*x,100*z,100*y)
        local.rotation=ue.Quat(-a,-c,-b,d)
        local.scale3d=ue.Vector(u,w,v)
        out[key]=local*parent
        for k in n.get('children',[]):visit(k,out[key])
    for i in doc['scenes'][doc['scene']]['nodes']:visit(i,ue.Transform())
    return out

def error(a,b):
    t=math.dist([getattr(a.translation,k) for k in 'xyz'],[getattr(b.translation,k) for k in 'xyz'])
    q=[[getattr(v.rotation,k) for k in 'xyzw'] for v in (a,b)]
    dq=min(math.dist(q[0],q[1]),math.dist(q[0],[-x for x in q[1]]))
    sc=max(abs(getattr(a.scale3d,k)-getattr(b.scale3d,k)) for k in 'xyz')
    return t,dq,sc

def create_poseable(ue,c):
    actor=c.get_owner()
    sub=ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    handles=sub.k2_gather_subobject_data_for_instance(actor)
    params=ue.AddNewSubobjectParams(parent_handle=handles[0],new_class=ue.PoseableMeshComponent)
    handle,reason=sub.add_new_subobject(params)
    p=actor.get_component_by_class(ue.PoseableMeshComponent)
    assert p,str(reason)
    p.set_mobility(ue.ComponentMobility.MOVABLE)
    p.set_skinned_asset_and_update(c.get_skeletal_mesh_asset(),True)
    p.set_editor_property('visibility_based_anim_tick_option',
        ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    for j in range(c.get_num_materials()):p.set_material(j,c.get_material(j))
    assert p.get_num_materials()==c.get_num_materials()
    c.set_visibility(False,False)
    return p


class Assembly:
    def __init__(self,rig,d,parts,folder):
        self.ue=ue=rig.ue
        self.doc=d
        self.rig=rig
        self.parts=parts
        self.axis=ue.Transform()
        self.axis.rotation=ue.Rotator(yaw=90).quaternion()
        self.rigid={n['name'] for n in d['nodes'] if 'mesh'in n and 'skin'not in n}
        self.markers={'PilotSocket_0','DesignEye_0',*('Station_'+str(k) for k in range(1,8))}
        sk,=d['skins']
        self.joints=[d['nodes'][i]['name'] for i in sk['joints']]
        self.bspace=ue.BoneSpaces.COMPONENT_SPACE
        bat=parts['Batch_joint']
        assert self.rigid<=set(parts)
        self.batch=create_poseable(ue,bat)
        self.batch.set_world_transform(self.axis,False,True)
        self.views=[self.batch]+[parts[n] for n in sorted(self.rigid)]
        deformation.BINDINGS={}
        prior=rig.out
        rig.out=folder
        deformation.bind(rig,d,parts)
        rig.out=prior
        self.tyres=deformation.BINDINGS
        self.log=dict(meshes=len(self.views),
            joints=len(self.joints),native_slots=sum(p.get_num_materials() for p in self.views),
            visible_mobile_shells=sorted(n for n in self.rigid if n.startswith('Shell_')),
            morph=self.tyres,markers=sorted(self.markers),tests=0,errors={},maxima={})
        rig.data['assembly']=self.log
        self.toggle(True)
        # Retain UE's own rest basis. Apply source-space deltas relative
        # to it, in case the importer rebases a local joint orientation.
        base=get_tree(ue,d,{})
        self.offset={}
        ext=[str(self.batch.get_bone_name(i)) for i in range(self.batch.get_num_bones())]
        assert set(self.joints)<=set(ext)
        self.joints=[k for k in ext if k in self.joints]
        for k in self.joints:
            a=self.batch.get_bone_transform_by_name(k,self.bspace)
            self.offset[k]=ue.MathLibrary.make_relative_transform(a,base[k])
            self.diff('rest',k,0,a,base[k])
        assert self.markers<=set(parts)|set(self.joints)
        self.driven=self.rigid | ((self.markers | {"TailplanePivot"})-set(self.joints))
        self.log['original_positions_cm']={k:rig.scene.position(parts[k].get_world_location())
            for k in sorted(self.driven)}
    def place(self, offset):
        self.axis.translation = self.rig.scene.cm([1000*v for v in offset])
        self.batch.set_world_transform(self.axis, False, True)

    def measured(self, name):
        if name in self.joints:
            return self.batch.get_socket_transform(name, self.ue.RelativeTransformSpace.RTS_COMPONENT)
        assert name in self.driven, name
        return self.ue.MathLibrary.make_relative_transform(self.parts[name].get_world_transform(), self.axis)

    def toggle(self,on):
        for c in self.views:c.set_visibility(on,False)
        assert all(c.is_visible()==on for c in self.views)
    def diff(self,kind,k,t,a,b):
        e=error(a,b)
        self.log['tests']+=1
        for name,val in zip(('cm','quaternion','scale'),e):
            key=kind+'_'+name
            if self.log['maxima'].get(key,[-1])[0]<val:self.log['maxima'][key]=[val,k,t]
        if kind!='rest' and (e[0]>.005 or e[1]>.00005 or e[2]>.00005):
            self.log['errors'].setdefault(k,[t,list(e)])
    def set(self,pose):
        import deformation
        tree=self.tree=get_tree(self.ue,self.doc,pose)
        for k in self.joints:
            self.batch.set_bone_transform_by_name(k,self.offset[k]*tree[k],self.bspace)
        # Offscreen editor worlds have no ordinary game tick. Force an
        # evaluated render update on the transient component, just as on
        # the morphable tyres. Read the resulting socket space separately.
        key='visibility_based_anim_tick_option'
        self.batch.set_editor_property(key,self.batch.get_editor_property(key),
                      notify_mode=self.ue.PropertyAccessChangeNotifyMode.ALWAYS)
        for k,tr in tree.items():
            if k in self.driven:self.parts[k].set_world_transform(tr*self.axis,False,True)
        deformation.BINDINGS=self.tyres
        for k in self.tyres:
            deformation.set_weight(self.ue,self.parts[k],k,pose[k,'weights'][0])
    def readback(self,t):
        for k in self.joints:
            a=self.batch.get_bone_transform_by_name(k,self.bspace)
            self.diff('joint',k,t,a,self.offset[k]*self.tree[k])
            render=self.batch.get_socket_transform(k,self.ue.RelativeTransformSpace.RTS_COMPONENT)
            self.diff('socket',k,t,render,self.offset[k]*self.tree[k])
        for k in self.driven:
            self.diff('part',k,t,self.parts[k].get_world_transform(),self.tree[k]*self.axis)


def fixtures(rig,path):
    """Import only external helper volumes. Read back all seven world transforms."""
    ue=rig.ue
    mgr=ue.InterchangeManager.get_interchange_manager_scripted()
    params=ue.ImportAssetParameters()
    params.is_automated=True
    pipeline=rig.scene.lod0_stack(params)
    before=set(rig.actors.get_all_level_actors())
    src=mgr.create_source_data(str(path))
    assert mgr.import_scene('/Game/P11/'+rig.token+'_fit',src,params)
    del pipeline
    ue.AutomationLibrary.finish_loading_before_screenshot()
    parts={}
    for a in rig.actors.get_all_level_actors():
        if a in before:continue
        name=a.get_actor_label()
        c=a.get_component_by_class(ue.StaticMeshComponent)
        if not c:continue
        assert name.startswith('Gauge_') and c.static_mesh,name
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        parts[name]=c
    assert set(parts)=={'Gauge_'+str(i)for i in range(1,8)},list(parts)
    info=dict(source_sha256=digest(path),reads={})
    rig.data.update(aircraft_only=False,external_fit_gauges=info)
    def place(key,v,assembly):
        log=info['reads'][key]={}
        for n,c in parts.items():
            who='Station_'+n[-1]
            target=assembly.parts[who].get_world_transform()
            c.set_world_transform(target,False,True)
            c.set_visibility(v.get('with_fixture',False),False)
            actual=c.get_world_transform()
            dt,dr,ds=error(actual,assembly.tree[who]*assembly.axis)
            assert dt<.001 and dr<.00001 and ds<.00001
            log[who]=dict(position_cm=rig.scene.position(actual.translation),translation_mm=10*dt,rotation=dr,scale=ds,
                        visible=c.is_visible(),triangles=c.static_mesh.get_num_triangles(0))
            assert log[who]['visible']==v.get('with_fixture',False)
    return place
