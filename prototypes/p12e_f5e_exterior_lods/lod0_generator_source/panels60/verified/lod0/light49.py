# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Separately labelled powered state diagnostic. No substitutions in the main run.
Use the importing editor's own texture samples and the exported UV addresses.
All energy and spot sources below are transient demonstrations.
"""
import unreal as ue
from ue_materials import Graph,SAMPLER,vector
from events import power
from ue_illumination import place
def field(comp,target):
    slot,=[i for i in range(comp.get_num_materials()) if comp.get_material(i).get_name().startswith(target)]
    mat=comp.get_material(slot)
    tex,=[v.parameter_value for v in mat.get_editor_property('texture_parameter_values')
          if str(v.parameter_info.name)=='BaseColorTexture']
    assert tex.get_editor_property('srgb')
    return slot,tex
def material(tex,glass):
    g=Graph(False,False,ue.BlendMode.BLEND_TRANSLUCENT if glass else None)
    g.inputs['Coord']=g.node('TextureCoordinate',coordinate_index=0)
    g.inputs['Eye']=g.node('CameraVectorWS')
    base=g.tex('Paint',tex,SAMPLER.SAMPLERTYPE_COLOR,False)
    g.assign(base,'BASE_COLOR')
    g.assign(g.node('Constant',r=.084 if glass else .162),'ROUGHNESS')
    g.assign(g.node('Constant',r=.13 if glass else .18),'METALLIC')
    if glass:g.assign(base,'OPACITY','A')
    g.param('Nav',(0.,0.,0.))
    g.param('Aux',(0.,0.,0.))
    g.param('Lamp',(0.,0.,0.))
    if glass:
        # The upper row carries the position glasses. Leave the lower
        # row (gasket, clear lamp and sight) without any emission.
        code="""
            float gain=(Coord.y < .5 ? Nav.x : 0.);
            float3 tint=Paint/max(max(Paint.r,Paint.g),max(Paint.b,.03));
            return gain*tint;
        """
    else:
        code="""
            float2 cell=round((4096.*Coord-float2(140.,2194.))/float2(192.,222.));
            int key=int(cell.x+10.*cell.y);
            float3 v=normalize(Eye);
            float scan=pow(saturate(dot(v,float3(cos(Lamp.y),sin(Lamp.y),0))),11.);
            float gain=0.;
            if (key==51) gain=Lamp.z*(.033+scan*11.);
            if (key==53 || key==82 || key==83) gain=Aux.x;
            if (key==54) gain=Lamp.x;
            if (key==56) gain=Aux.y;
            if (key==57) gain=Nav.z;
            if (key>=58 && key<=60) gain=Nav.y;
            float3 tint=Paint/max(max(Paint.r,Paint.g),max(Paint.b,.03));
            return gain*tint;
        """
    g.assign(g.custom(code,'Coord Eye Paint Nav Aux Lamp'),'EMISSIVE_COLOR')
    return g.compile()
def install(rig,a):
    # The mirror and cockpit trim are separate components. Open only the
    # fixed glass and reflector slots plus the two moving beam reflectors.
    shell=a.parts['Shell_fixed']
    scenes=[]
    for comp,key,glass in [(shell,'IHQ_Lens',True),(shell,'IHQ_Reflectors',False),(a.batch,'IHQ_Reflectors',False)]:
        i,tex=field(comp,key)
        name=tex.get_name()
        assert ('Optics_Color' if glass else 'Lower_') in name,name
        graph=material(tex,glass)
        mid=comp.create_dynamic_material_instance(i,graph)
        scenes.append((comp,i,name,mid))
    rig.data['lamp_test']=dict(kind='Transient UE graph over original texture samples. No emission in ordinary captures.',
        addresses=[dict(actor=c.get_owner().get_actor_label(),slot=i,texture=name) for c,i,name,mid in scenes])
    spots=[]
    for side in 'LR':
        lamp=place(rig.scene,ue.SpotLight,ue.SpotLightComponent)
        lamp.set_intensity_units(ue.LightUnits.CANDELAS)
        lamp.set_attenuation_radius(5400.)
        lamp.set_cast_shadows(True)
        lamp.set_affect_translucent_lighting(False)
        lamp.set_source_radius(4.8)
        lamp.set_light_color(ue.LinearColor(1.,.873,.74,1.))
        lamp.set_specular_scale(.55)
        spots.append((lamp,'Light_Landing_'+side))
    def drive(t):
        k=power(t)
        for c,i,name,mid in scenes:
            vector(mid,'Nav',[3.45*k['primary'],1.75*k['auxiliary'],1.75*k['tail']])
            vector(mid,'Aux',[.735*k['formation'],1.75*k['fuselage'],0.])
            vector(mid,'Lamp',[k['level'],k['sweep_rad'],1.65*k['beacon']])
        axes=[]
        for lamp,key in spots:
            w=a.batch.get_socket_transform(key,ue.RelativeTransformSpace.RTS_WORLD)
            src=ue.MathLibrary.transform_location(w,ue.Vector(0.,8.5,-1.95))
            dst=ue.MathLibrary.transform_location(w,ue.Vector(0.,8.5,-2.95))
            axes.append([getattr(dst,j)-getattr(src,j) for j in 'xyz'])
            lamp.set_world_location(src,False,True)
            lamp.set_world_rotation(ue.MathLibrary.find_look_at_rotation(src,dst),False,True)
            land=k['beam']=='landing'
            q=max(0.,min(1.,(85.-k['angle_deg'])/12.)) if not land else 0.
            lamp.set_outer_cone_angle(6.5+7.5*q)
            lamp.set_inner_cone_angle(4.5+3.5*q)
            cd=(1370. if land else 65.) if k['level'] and rig.data['project'] else 0.
            lamp.set_intensity(cd)
        return dict(k,axes=axes,cd=cd)
    return drive

