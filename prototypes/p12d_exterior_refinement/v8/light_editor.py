# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Transient editor photometry for the Fig 1-65 lighting inspection."""
import unreal as ue
import math
from events import power
from ue_materials import Graph, vector
from ue_illumination import place

COLOUR={'Lens_Beam':(1.,.835,.625),'Ruby':(1.,.004,.004),'Emerald':(.002,.972,.26),
        'Lens_White':(1.,.931,.79),'Lens_Form':(.943,.96,.845),'Red':(1.,.002,.001)}
COLOUR.update(Lens_Red=COLOUR['Ruby'],Lens_Green=COLOUR['Emerald'],
              Lens_Tail=COLOUR['Lens_White'],Lens_Belly=COLOUR['Lens_White'])


def light_material():
    g=Graph(False,False)
    g.param('GlassTint',(.3,.3,.3))
    g.param('Spectrum',(1.,1.,1.))
    g.param('Power',0.)
    g.param('Scan',0.)
    g.param('Beacon',0.)
    g.param('Forward',0.)
    g.param('Aim',(1.,0.,0.))
    g.inputs['Eye']=g.node('CameraVectorWS')
    g.inputs['Normal']=g.node('PixelNormalWS')
    g.assign(g.inputs['GlassTint'],'BASE_COLOR')
    g.assign(g.node('Constant',r=.158),'ROUGHNESS')
    g.assign(g.node('Constant',r=.228),'METALLIC')
    g.assign(g.custom("""
        float3 E=normalize(Eye);
        float3 axis=normalize(Aim);
        float sweep=pow(saturate(dot(E,float3(cos(Scan),sin(Scan),0))),11.);
        float gain=lerp(1.,.033+sweep*11.,Beacon);
        float level=lerp(1.,.21+2.32*pow(saturate(dot(E,axis)),12.),Forward);
        float f=saturate(abs(dot(E,normalize(Normal))));
        return Spectrum*Power*gain*level*(.21+.79*f);
    """,'Spectrum Power Scan Beacon Forward Aim Eye Normal'),'EMISSIVE_COLOR')
    return g.compile()


def install(rig,parts,doc,taxi=False):
    graph=light_material()
    slots=[]
    for node in doc['nodes']:
        if 'mesh' not in node: continue
        n=node['name']
        c=parts[n]
        for i,prim in enumerate(doc['meshes'][node['mesh']]['primitives']):
            mat=doc['materials'][prim['material']]
            key=mat['name']
            if key not in COLOUR or (key=='Red' and n!='VerticalFin'):continue
            assert c.get_material(i).get_name().startswith(key),(n,key,c.get_material(i).get_name())
            mid=c.create_dynamic_material_instance(i,graph)
            vector(mid,'Spectrum',COLOUR[key])
            vector(mid,'GlassTint',mat['pbrMetallicRoughness']['baseColorFactor'][:3])
            mid.set_scalar_parameter_value('Beacon',float(key=='Red'))
            mid.set_scalar_parameter_value('Forward',float(key=='Lens_Beam'))
            slots.append((n,key,c,mid))
    assert len(slots)==17,len(slots)
    for side,colour in (('L','Lens_Red'),('R','Lens_Green')):
        assert {key for n,key,_,_ in slots if n=='Light_Form_'+side}=={'Lens_Form',colour}
    rig.data['lamp_slots']=[[name,key] for name,key,c,mid in slots]
    spots=[]
    for key in ('L','R'):
        source=place(rig.scene,ue.SpotLight,ue.SpotLightComponent)
        source.set_intensity_units(ue.LightUnits.CANDELAS)
        source.set_attenuation_radius(5400.)
        source.set_cast_shadows(True)
        # The translucent forward lighting volume leaks through the nose
        # onto the markings. Keep these inspection beams on opaque surfaces.
        source.set_affect_translucent_lighting(False)
        source.set_source_radius(4.8)
        source.set_light_color(ue.LinearColor(1.,.873,.74,1.))
        source.set_specular_scale(.55)
        spots.append((source,parts['Light_Landing_'+key]))
    def update(t):
        state=power(8.5 if taxi else t)
        if taxi:state['sweep_rad']+=t*math.tau*.95
        for n,key,c,mid in slots:
            if key=='Red':
                value=1.65*state['beacon']
                mid.set_scalar_parameter_value('Scan',state['sweep_rad'])
            elif key=='Lens_Beam':
                value=state['level']
                v=c.get_up_vector()
                vector(mid,'Aim',(-v.x,-v.y,-v.z))
            elif n.startswith('Light_Form_'): value=.735*state['formation']
            elif key in ('Ruby','Emerald'):value=3.45*state['primary']
            elif key=='Lens_Tail':value=1.75*state['tail']
            elif key=='Lens_Belly':value=1.75*state['fuselage']
            else:
                assert key in ('Lens_White','Lens_Red','Lens_Green')
                value=1.75*state['auxiliary']
            mid.set_scalar_parameter_value('Power',float(value))
        axes=[]
        for s,c in spots:
            tr=c.get_world_transform()
            origin=ue.MathLibrary.transform_location(tr,ue.Vector(0.,8.5,-1.95))
            v=c.get_up_vector()
            axes.append([-v.x,-v.y,-v.z])
            rot=ue.MathLibrary.find_look_at_rotation(ue.Vector(),ue.Vector(-v.x,-v.y,-v.z))
            s.set_world_location(origin,False,True)
            s.set_world_rotation(rot,False,True)
            land=state['beam']=='landing'
            s.set_outer_cone_angle(6.5 if land else 14.)
            s.set_inner_cone_angle(4.5 if land else 8.)
            s.set_intensity((1370. if land else 65.) if state['level'] else 0.)
        return dict(state,world_axes=axes)
    return update
