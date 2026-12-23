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
    g.param('PositionLamp',0.)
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
        float glass=lerp(.21+.79*f,.022+1.08*pow(f,3.5),PositionLamp);
        return Spectrum*Power*gain*level*glass;
    """,'Spectrum Power Scan Beacon Forward Aim Eye Normal PositionLamp'),'EMISSIVE_COLOR')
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
            mid.set_scalar_parameter_value('PositionLamp',float(key in ('Ruby','Emerald')))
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
            elif key in ('Ruby','Emerald'):value=0. if rig.data.get('primary_off') else 3.45*state['primary']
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
            # The switch changes voltage immediately. Open the inspection
            # beam with the head so the upper cut-off tracks the actual hinge.
            q=max(0.,min(1.,(85.-state['angle_deg'])/12.)) if not land else 0.
            outer=6.5+7.5*q
            inner=4.5+3.5*q
            s.set_outer_cone_angle(outer)
            s.set_inner_cone_angle(inner)
            cd=(1370. if land else 65.) if state['level'] and rig.data['project'] else 0.
            s.set_intensity(cd)
        return dict(state,primary_shader_power=0. if rig.data.get('primary_off') else 3.45*state['primary'],world_axes=axes,outer=outer,inner=inner,cd=cd)
    return update

def silver(parts):
    # The temporary scene has no reflection capture. Use the same analytic
    # sky and apron as the canopy, sampled along the curved glass normal.
    if not parts.get('Mirror_R'):return lambda *args:None
    g=Graph(False,False)
    g.inputs['Nrm']=g.node('PixelNormalWS')
    g.inputs['ToEye']=g.node('CameraVectorWS')
    g.param('KeyDir',(-.46,.32,.84))
    g.param('Level',1.)
    g.param('Coating',(.35,.42,.48))
    g.assign(g.inputs['Coating'],'BASE_COLOR')
    g.assign(g.node('Constant',r=.155),'ROUGHNESS')
    g.assign(g.node('Constant',r=.945),'METALLIC')
    g.assign(g.custom("""
        float3 N=normalize(Nrm), V=normalize(ToEye);
        float3 R=reflect(-V,N);
        float3 sky=lerp(float3(.48,.56,.63),float3(.12,.20,.34),pow(saturate(R.z),.54));
        float3 ramp=lerp(float3(.013,.016,.021),float3(.14,.13,.11),smoothstep(-.65,.01,R.z));
        float3 env=lerp(ramp,sky,smoothstep(-.030,.033,R.z));
        float spec=pow(saturate(dot(R,normalize(KeyDir))),40.);
        return Level*(env*.63+spec*.37)*float3(.89,.97,1.);
    """,'Nrm ToEye KeyDir Level'),'EMISSIVE_COLOR')
    material=g.compile()
    ms=[]
    for k in ('Mirror_L','Mirror_R'):
        c=parts[k]
        i,=[i for i in range(c.get_num_materials()) if c.get_material(i).get_name().startswith('MirrorSilver')]
        ms.append(c.create_dynamic_material_instance(i,material))
    def update(level,direction):
        for m in ms:
            vector(m,'KeyDir',direction)
            m.set_scalar_parameter_value('Level',level)
    return update
