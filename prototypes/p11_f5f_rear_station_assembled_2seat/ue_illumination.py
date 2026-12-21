"""Distant sky and shadow-casting local sources for the F-2 editor proof.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import math
import unreal as ue

from ue_materials import Graph, vector


def xyz(gltf):
    x,y,z=gltf
    return ue.Vector(-z,x,y)


def color(rgb):
    return ue.LinearColor(*rgb,1.)


def place(scene,actor,kind,pos=ue.Vector(),rot=ue.Rotator()):
    a=scene.actors.spawn_actor_from_class(actor,pos,rot,transient=True)
    c=a.get_component_by_class(kind)
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    a.set_actor_location_and_rotation(pos,rot,False,True)
    return c


def aperture():
    """First-order sky access for the diffuse directional component.

    A disc with the same projected area as a 0.80 x 1.35 m rail opening
    covers R²/(R²+h²) of a Lambertian upward hemisphere at depth h.
    Vary the reference height over the inter-seat rise continuously.
    """
    g=Graph(unlit=True,two_sided=False)
    g.material.set_editor_property('material_domain',ue.MaterialDomain.MD_LIGHT_FUNCTION)
    g.inputs['PositionCM']=g.node('WorldPosition')
    field=g.custom("""
        float rise=.13*smoothstep(.44,.74,-.01*PositionCM.x);
        float h=max(.034,.046+rise-.01*PositionCM.z);
        float r2=1.08/3.14159265;
        return r2/(r2+h*h);
    """,'PositionCM',1)
    g.assign(field,'EMISSIVE_COLOR')
    return g.compile()


def projected_area():
    """Avoid a point singularity close to a diffusing flood or reflector.

    Multiply the standard inverse-square term by d²/(d²+area) using the
    instantaneous source position. Area is a representative near-field
    value for the visual study, in cm², from the WebGL lighting fixture.
    """
    g=Graph(unlit=True,two_sided=False)
    g.material.set_editor_property('material_domain',ue.MaterialDomain.MD_LIGHT_FUNCTION)
    g.inputs['PositionCM']=g.node('WorldPosition')
    g.param('OriginCM')
    g.param('AreaCM2',110.)
    field=g.custom("""
        float3 delta=OriginCM-PositionCM;
        float r2=dot(delta,delta);
        return r2/(r2+AreaCM2);
    """,'OriginCM PositionCM AreaCM2',1)
    g.assign(field,'EMISSIVE_COLOR')
    return g.compile()


class Environment:
    def __init__(self,scene,mounts):
        self.scene=scene
        # The sky surrounds an isolated cockpit. Put the planet below the
        # camera so rays aimed down through an open hood see a ground
        # hemisphere and air, instead of starting just inside the planet.
        self.air=place(scene,ue.SkyAtmosphere,ue.SkyAtmosphereComponent,ue.Vector(0,0,-180000))
        self.air.set_editor_property('transform_mode',ue.SkyAtmosphereTransformMode.PLANET_TOP_AT_COMPONENT_TRANSFORM)
        self.air.set_editor_property('ground_albedo',ue.Color(130,125,111,255))
        self.sun=place(scene,ue.DirectionalLight,ue.DirectionalLightComponent)
        self.sun.set_atmosphere_sun_light(True)
        self.sun.set_cast_shadows(True)
        self.sun.set_dynamic_shadow_distance_movable_light(520.)
        self.sun.set_dynamic_shadow_cascades(4)
        self.sun.set_shadow_bias(.77)
        self.sun.set_shadow_slope_bias(.95)
        self.sun.set_editor_property('contact_shadow_length_in_ws',True)
        self.sun.set_editor_property('contact_shadow_length',1.1)
        # The harness has no indirect bounce. Approximate the broad
        # overhead opening by its first diffuse moment. It carries no
        # solar disk, highlights, hard second shadow or night fixtures.
        sky_aim=ue.MathLibrary.find_look_at_rotation(xyz((0.,.87,.49)),ue.Vector())
        self.scatter=place(scene,ue.DirectionalLight,ue.DirectionalLightComponent,rot=sky_aim)
        self.scatter.set_cast_shadows(False)
        self.scatter.set_atmosphere_sun_light(False)
        self.scatter.set_specular_scale(0.)
        self.gate=aperture()
        self.scatter.set_light_function_material(self.gate)
        self.sky=place(scene,ue.SkyLight,ue.SkyLightComponent,ue.Vector(0,0,200))
        self.sky.set_editor_property('source_type',ue.SkyLightSourceType.SLS_CAPTURED_SCENE)
        self.sky.set_real_time_capture(False)
        self.sky.set_editor_property('sky_distance_threshold',500.)
        self.last=None
        self.floods=[[],[]]
        self.utility=[]
        self.area=projected_area()
        self.radiators={}
        for seat in (0,1):
            def install(pos,direction,area,*,utility=False):
                p=xyz(pos)
                rot=ue.MathLibrary.find_look_at_rotation(ue.Vector(),xyz(direction))
                light=place(scene,ue.SpotLight,ue.SpotLightComponent,p,rot)
                light.set_intensity_units(ue.LightUnits.CANDELAS)
                light.set_intensity(0.)
                light.set_attenuation_radius(69.)
                light.set_cast_shadows(True)
                light.set_source_radius(.77)
                light.set_specular_scale(.39)
                # Keep the cast contact on shallow fittings beneath
                # each brow. The utility beam hits the wall at grazing
                # angles and needs more separation to avoid striping.
                light.set_shadow_bias(.34 if utility else .10)
                light.set_shadow_slope_bias(.39 if utility else .13)
                material=ue.MaterialLibrary.create_dynamic_material_instance(scene.world,self.area)
                self.radiators[light]=material
                material.set_scalar_parameter_value('AreaCM2',area)
                vector(material,'OriginCM',scene.position(p))
                light.set_light_function_material(material)
                return light
            for i,source in enumerate(mounts['fixed'][seat]):
                axis=source['axis']
                pos=[100.*(x+source['offset']*v) for x,v in zip(source['foot'],axis)]
                bulb=install(pos,axis,110. if i<2 else 160.)
                bulb.set_inner_cone_angle(source['inner'])
                bulb.set_outer_cone_angle(source['outer'])
                self.floods[seat].append((bulb,.046 if i<2 else .036))
            for light,_ in self.floods[seat]:
                light.set_light_color(color((1.,.895,.758)))
            self.utility.append(install((38.5,-34.7,7.4),(0.,0.,-1.),64.,utility=True))

    def apply(self,state,components):
        source=state['source']
        if self.last!=source:
            ray=xyz(source['sunDir'])
            rot=ue.MathLibrary.find_look_at_rotation(ray,ue.Vector())
            self.sun.get_owner().set_actor_rotation(rot,False)
            strength=max(source['sunCol'])
            self.sun.set_intensity(strength)
            self.sun.set_light_color(color([x/strength for x in source['sunCol']]))
            diffuse=max(source['skyCol'])
            self.scatter.set_light_color(color([.22+.78*v/diffuse for v in source['skyCol']]))
            self.scatter.set_intensity(2.72*diffuse)
            # Re-capture only the sky. The scene pass for real time skies
            # is unavailable in the offscreen SceneCapture2D harness.
            self.sky.set_lower_hemisphere_color(color([.31*v for v in source['gndCol']]))
            altitude=source['sunDir'][1]
            gain=1.12+1.6*max(0.,.7-altitude)
            self.air.set_editor_property('sky_luminance_factor',color([gain]*3))
            self.sky.set_intensity(.99*max(source['skyCol'])/max(.012,strength*.36))
            ue.AutomationLibrary.finish_loading_before_screenshot()
            self.sky.recapture_sky()
            ue.SystemLibrary.execute_console_command(self.scene.world,'r.SkylightRecapture')
            self.last=source
        for prefix,lightset,sock,levels,lamp in zip(('Front','Rear'),self.floods,self.utility,
                                                     state['lights'],state['utility']):
            for light,power in lightset:
                light.set_intensity(levels['flood']*power)
            sock.set_light_color(color((1.,.885,.69) if lamp['white'] else (1.,.018,.004)))
            head=components['UtilityLens_'+prefix]
            direction=head.get_right_vector()*(-1.)
            position=head.get_world_location()+direction*.6
            rot=ue.MathLibrary.find_look_at_rotation(ue.Vector(),direction)
            sock.get_owner().set_actor_location_and_rotation(position,rot,False,True)
            vector(self.radiators[sock],'OriginCM',self.scene.position(position))
            sock.set_inner_cone_angle(24.5 if lamp['flood'] else 5.7)
            sock.set_outer_cone_angle(67.7 if lamp['flood'] else 14.3)
            sock.set_intensity(.071*lamp['core'][0])
