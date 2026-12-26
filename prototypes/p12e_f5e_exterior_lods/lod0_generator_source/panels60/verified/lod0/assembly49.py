# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""One fresh Interchange scene per run. No exploded meshes or lens substitutions.

Includes UE measurement routines rechecked from the archived native_ue.py:
poseable setup, frame transform, bone and scene-component readbacks. Camera
and light calibration follows P-12d v10 inspect10.py verbatim.
"""
import os,sys,struct,math,json
from pathlib import Path
from reader import unpack,digest,interpolate
import deformation
from inspect10 import check_render_mesh
from paths10 import dump,load
class Sequence:
    def __init__(self,path):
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

def inventory(rig,parts,doc):
    ue=rig.ue;objects={};tables={}
    for k,c in parts.items():
        who=objects[k]=dict(kind=c.get_class().get_name(),xyz=rig.scene.position(c.get_world_location()))
        user=c.get_asset_user_data_of_class(ue.InterchangeUserData)
        if user:
            who['metadata']={str(k):str(v) for k,v in user.get_editor_property('metadata').items() if str(k).startswith('ocs_')}
        if not isinstance(c,ue.MeshComponent):continue
        if isinstance(c,ue.SkeletalMeshComponent):
            who['bones']=[str(c.get_bone_name(j)) for j in range(c.get_num_bones())]
            who['asset']=c.get_skeletal_mesh_asset().get_name()
        if isinstance(c,ue.StaticMeshComponent) and c.static_mesh:
            who['asset']=c.static_mesh.get_name()
            who['triangles']=c.static_mesh.get_num_triangles(0)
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
    dump(rig.out/'interchange.json',report)
    rig.data['stock']=dict(nodes=len(expected),missing=report['missing'],textures=report['textures'],
        slots=sum(len(s.get('slots',[])) for s in objects.values()))
    return report
def load_scene(rig,path,d):
    ue=rig.ue
    parts={}
    def ingest(key,source):
        manager=ue.InterchangeManager.get_interchange_manager_scripted()
        params=ue.ImportAssetParameters()
        params.is_automated=True
        pipeline=rig.scene.lod0_stack(params)
        before=set(rig.actors.get_all_level_actors())
        src=manager.create_source_data(str(source))
        ok=manager.import_scene('/Game/P11/'+rig.token+'_49',src,params)
        del pipeline
        ue.AutomationLibrary.finish_loading_before_screenshot()
        rig.data['scene_result']=ok
        for a in rig.actors.get_all_level_actors():
            if a in before:continue
            c=a.get_component_by_class(ue.SceneComponent)
            if c:c.set_mobility(ue.ComponentMobility.MOVABLE);parts[a.get_actor_label()]=c
        inventory(rig,parts,d)
        return list(rig.meshes(parts).values())
    rig.import_kit=ingest
    rig.initialize(path)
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
    def __init__(self,rig,d,parts):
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
        deformation.bind(rig,d,parts)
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
        self.driven=self.rigid | (self.markers-set(self.joints))
        self.log['original_positions_cm']={k:rig.scene.position(parts[k].get_world_location())
            for k in sorted(self.driven)}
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


def fixtures(rig,assembly,path):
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
    def place(key,v):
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

def inspect(rig,case,scratch,views):
    ue=rig.ue
    groups=os.environ['F5_GROUPS'].split(',')
    runtime=scratch/'runtime'/'f5e_exterior_lod0.glb'
    path=runtime if case=='direct' else scratch/'Bound.glb'
    inspection=scratch/'F-5E-1986-IHQ-LOD0-Inspection.glb'
    entry=load(scratch/'identities.json')
    for f in [runtime,path,inspection]:assert digest(f)==entry[f.name]
    doc,blob=unpack(path)
    actual,b=unpack(runtime)
    assert blob[:len(b)]==b
    for key in ('nodes','meshes','skins','materials','accessors','textures'):
        assert doc[key]==actual[key],key
    rig.data.update(file=str(path),sha256=digest(path),source=digest(runtime),playback=digest(inspection),
                   groups=groups,case=case,aircraft_only=True)
    del b,blob,actual
    parts=load_scene(rig,path,doc)
    if case=='direct':
        dump(rig.out/'run.json',rig.data)
        return
    assert not rig.data['stock']['missing'],rig.data['stock']['missing']
    assembly=Assembly(rig,doc,parts)
    fit=fixtures(rig,assembly,scratch/'Gauges.glb') if 'fixtures' in groups else None
    clip=Sequence(inspection)
    update=silver=lambda *a:None
    illumination=lambda t:'material only'
    if case!='raw':
        import bow_glass
        update=bow_glass.apply({'Glazing':parts['Shell_fixed'],'Canopy':parts['Canopy']})
        # Both specular mirror faces are assigned to the last canopy slot.
        # No other part shares that particular slot on this component.
        from projection10 import silver as v10_silver
        component=parts['Canopy']
        mid,=[i for i in range(component.get_num_materials()) if component.get_material(i).get_name().startswith('IHQ_Reflectors')]
        class Both:
            def get_num_materials(self):return 1
            def get_material(self,i):return self
            def get_name(self):return 'MirrorSilver'
            def create_dynamic_material_instance(self,i,m):
                if not hasattr(self,'mirror'):self.mirror=component.create_dynamic_material_instance(mid,m)
                return self.mirror
        reflect=Both()
        silver=v10_silver({'Mirror_L':reflect,'Mirror_R':reflect})
        rig.data['analytic']='P-12d bow_glass and silver on the glazing and two mirrors only'
    if case=='neutral':
        from ue_materials import Graph
        g=Graph(False,False)
        g.assign(g.param('Chalk',(.34,.366,.39)),'BASE_COLOR')
        g.assign(g.param('Roughness',.53),'ROUGHNESS')
        neutral=g.compile()
        changed=[]
        for ci,comp in enumerate(assembly.views):
            for slot in range(comp.get_num_materials()):
                label=comp.get_material(slot).get_name()
                if label.startswith(('IHQ_Port','IHQ_Starboard','IHQ_Upper','IHQ_Lower_And_Fittings','IHQ_Gear')):
                    comp.set_material(slot,neutral)
                    changed.append([ci,slot,label])
        assert len(changed)>18
        rig.data['neutral']=dict(replaced=changed,base_linear=[.34,.366,.39],roughness=.53)
    if case=='power':
        import light49
        illumination=light49.install(rig,assembly)
    if 'taxi9' in groups or 'turns' in groups:
        from turn_editor import pavement
        pavement(rig)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    from ue_illumination import place
    bounce=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
               rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm((780,385,435)),ue.Vector()))
    bounce.set_light_color(ue.LinearColor(.91,.95,1.,1.))
    bounce.set_cast_shadows(False)
    bounce.set_specular_scale(.09)
    # Supplement the daylight canopy orbits and the sky-lit hood shots. Leave the registered
    # comparison rig untouched and make no change during either shot.
    apron_fill=None
    if 'apronlight' in groups:
        apron_fill=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
                 rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm((-810,290,405)),ue.Vector()))
        apron_fill.set_light_color(ue.LinearColor(.82,.91,1.,1.))
        apron_fill.set_cast_shadows(False)
        apron_fill.set_specular_scale(0.)
        rig.data['ramp_diffuse']=dict(from_rfu=[-810,290,405],rgb=[.82,.91,1.],specular=0.,shadow=False)
    hemisphere=[]
    def set_camera(key,v,size=(1920,1080)):
        rig.plane.set_actor_location(ue.Vector(0,0,(-11000 if 'luma' in v else -6000) if v['air'] else 0),False,True)
        bounce.set_intensity(v['light']*(.79 if v['rig']=='sky' else 0.))
        if v.get('ramp_fill'):assert apron_fill
        if apron_fill:apron_fill.set_intensity(v['light']*v.get('ramp_fill',0.))
        hangar=v['rig']=='hangar'
        if hangar and not hemisphere:
            for position in ((-850,450,305),(850,-450,-305),(-250,250,850),(250,-250,-850)):
                fill=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
                   rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm(position),ue.Vector()))
                fill.set_cast_shadows(False)
                fill.set_specular_scale(.04)
                hemisphere.append(fill)
        for fill in hemisphere:fill.set_intensity(.265*v['light'] if hangar else 0.)
        direction=v.get('direction',(-740,-500,210) if v['rig']=='rake' else (-460,320,840))
        main=rig.lights[0][0]
        # The 52 m front register lies beyond the original 50 m shadow
        # range. Keep the original light for comparisons and make a second
        # matched set with full receiver coverage and closer bias.
        ramp=v.get('apron',False)
        reach=8400. if ramp and v.get('range_m',0)>34. else 5000.
        main.set_dynamic_shadow_distance_movable_light(reach)
        main.set_shadow_bias(.29 if ramp else .5)
        main.set_world_rotation(ue.MathLibrary.find_look_at_rotation(rig.scene.cm(direction),ue.Vector()),False,True)
        rig.light(v['light'])
        if 'r4wing' in groups or 'Eprior' in groups:
            # Paired controls with the three existing light lobes and the
            # four existing hangar fills. Diffuse removes specular light
            # from the emitters only, restoring all standard values
            # on the opposite rakes. No material or exposure changes.
            assert len(rig.lights)==3
            diffuse=v.get('diffuse',False)
            for (source,_),amount in zip(rig.lights,(1.,.15,0.)):
                source.set_specular_scale(0. if diffuse else amount)
            for fill in hemisphere:fill.set_specular_scale(0. if diffuse else .04)
        silver(v['light'],[direction[1],direction[0],direction[2]])
        update(v['light'],[direction[1],direction[0],direction[2]])
        rig.view(key,None,v['eye_rfu_mm'],v['pitch'],v['hfov'],yaw=v['yaw'],size=size)
        if 'roll' in v:
            rig.camera.set_actor_rotation(ue.Rotator(pitch=v['pitch'],yaw=v['yaw'],roll=v['roll']),False)
        rig.data['frames'][key].update(v,shadow_range_m=reach/100,key_shadow_bias=.29 if ramp else .5)
        rig.data['project']=v.get('project',True)
        rig.data['primary_off']=key.startswith('lens_')
        rig.data['frames'][key]['lamps']=illumination(v['t'])

    last=None
    for group in groups:
        if group=='apronlight':continue
        if group=='buffers':
            check_render_mesh(rig,{k:parts[k] for k in assembly.rigid},True)
            continue
        for key,v in views(group).items():
            t=v['t'];index=v.get('clip',int(group=='taxi9'))
            if (index,t)!=last:
                assembly.set(clip.pose(t,index))
                last=(index,t)
            if fit:fit(key,v)
            set_camera(key,v,(3840,2160) if group=='portrait' or v.get('large') else (1920,1080))
            yield from rig.snap(key)
            assembly.readback(t)
    dump(rig.out/'run.json',rig.data)
