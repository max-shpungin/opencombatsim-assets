# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Transient UE materials for the F-2 Interchange lighting study."""
import json
import unreal as ue
from ue_materials import Graph, SAMPLER, vector
from ue_shading import spatial

SUN = (-.52, -.62, .59)  # UE world axes, from panel to source


def atlas(tex):
    g = Graph(two_sided=False)
    g.tex('Surface',tex['BaseColorTexture'],SAMPLER.SAMPLERTYPE_COLOR,False)
    g.tex('Energy',tex['EmissiveTexture'],SAMPLER.SAMPLERTYPE_COLOR,False)
    g.tex('Response',tex['MetallicRoughnessTexture'],SAMPLER.SAMPLERTYPE_LINEAR_COLOR,False)
    g.tex('Detail',tex['NormalTexture'],SAMPLER.SAMPLERTYPE_NORMAL,False)
    g.param('Level',0.)
    g.assign(g.inputs['Surface'],'BASE_COLOR')
    g.assign(g.inputs['Detail'],'NORMAL')
    for prop,channel in [('AMBIENT_OCCLUSION','R'),('ROUGHNESS','G'),('METALLIC','B')]:
        g.assign(g.inputs['Response'],prop,channel)
    g.assign(g.custom('return Energy*Level;', 'Energy Level'),'EMISSIVE_COLOR')
    return g.compile()


def lightplate(tex):
    g = Graph(two_sided=False)
    spatial(g)
    g.param('Scroll',0.)
    g.param('Group',0.)
    g.param('Banks')
    g.param('LocalGain',0.)
    g.inputs['BaseUV'] = g.node('TextureCoordinate')
    uv = g.custom('return BaseUV+float2(0,Scroll);','BaseUV Scroll',2)
    for name,key,kind in [('Ink','BaseColorTexture',SAMPLER.SAMPLERTYPE_COLOR),
                          ('Pbr','MetallicRoughnessTexture',SAMPLER.SAMPLERTYPE_LINEAR_COLOR),
                          ('Detail','NormalTexture',SAMPLER.SAMPLERTYPE_NORMAL)]:
        t = g.tex(name,tex[key],kind,False)
        t.set_editor_property('sampler_source',ue.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        g.connect(uv,t,'UVs')
    g.assign(g.inputs['Ink'],'BASE_COLOR')
    g.assign(g.inputs['Detail'],'NORMAL')
    for prop,channel in [('AMBIENT_OCCLUSION','R'),('ROUGHNESS','G'),('METALLIC','B')]:
        g.assign(g.inputs['Pbr'],prop,channel)
    # Respect the coalesced panel. Partition its shared legend sheet in station
    # space. Never illuminate the entire panel backing, hardware or warning masks.
    g.assign(g.custom("""
        float g=LocalGain;
        float3 p=10.*PositionCM;
        bool rear=p.x<0.;
        float h=p.z-(rear?130.:0.);
        if(Group==1.) {
            bool engine=p.y>(rear?219.:206.) || (rear && h< -399. && p.y>87.);
            bool sight=!rear && abs(p.y)<79. && h> -213.;
            g=engine?Banks.y:(sight?LocalGain:Banks.x);
        }
        float peak=max(Ink.r,max(Ink.g,Ink.b));
        float coverage=smoothstep(.019,.19,peak);
        if(Group==1.) {
            // Exclude dull steel screw heads, the white drag handle and camera
            // body lettering. Leave only cockpit instruments and lightplates.
            coverage*=smoothstep(.075,.25,peak);
            // Passive stud and indexer-slot graphics share the E3 artwork
            // sheet with lit legends after batching. Exclude both tile IDs.
            float2 sheet=BaseUV*2048.;
            if(all(abs(sheet-float2(1483.,1581.))<37.) ||
               all(abs(sheet-float2(1984.,1440.))<49.)) coverage=0.;
            if(p.y< (rear?-198.:-264.) && h> -250. && h< -171.) coverage=0.;
            if(!rear && abs(p.y)<97. && h> -106.) coverage=0.;
        }
        if(Group==2. || Group==3. || Group==4.) {
            // Neutral engraved console ink. Reject blue-gray case paint, castings
            // and the grip/blank regions of the quadrant chart (P-11 stencil).
            float3 srgb=1.055*pow(max(Ink,.0001),1./2.4)-.055;
            float warm=srgb.r-srgb.b;
            coverage*=step(-.008,warm)*step(warm,.062)*step(abs(srgb.g-srgb.r),.038);
            float2 xy=BaseUV*2048.;
            // Both stowage lids use this single Console_Color_PBR tile.
            // The cream backing is printed stock, lit only by the floods.
            // Its antialiased dark lettering must not trigger lightplate gain.
            if(Group==4. && all(abs(xy-float2(523.,180.))<float2(38.,108.))) coverage=0.;
            if(Group==3. && (xy.x>=1920. || (xy.x>=1600. && xy.x<1664.)
                             || (xy.x>=960. && xy.y<1152.))) coverage=0.;
        }
        return float3(1.,.842,.637)*g*coverage*max(0.,Ink-.014);
    """,'Ink PositionCM Group Banks LocalGain BaseUV'),'EMISSIVE_COLOR')
    return g.compile()


def glazing(neutral):
    # UE alpha-composite uses premultiplied colour. Reflections use the imported
    # surface normal and the viewing ray, including the curved instrument covers.
    g = Graph(unlit=True,blend=ue.BlendMode.BLEND_ALPHA_COMPOSITE)
    spatial(g)
    for name in ('Body','Layer','Sun','Optical'):
        g.param(name)
    g.tex('Probe',neutral)
    for key in ('Origin','Facing','RightAxis','UpAxis'):
        g.param(key)
    g.param('Sky',0.)
    g.param('Reflectance',1.)
    g.inputs['Film'] = g.custom("""
        float3 v=normalize(PositionCM-CameraCM);
        float3 n=normalize(PixelN);
        float3 r=reflect(v,n);
        float nv=saturate(abs(dot(n,v)));
        float f=.039+.961*pow(1.-nv,5.);
        float sun=pow(saturate(dot(r,normalize(Sun))),1./max(.001,Layer.y*Layer.y*.185));
        float3 horizon=lerp(float3(.016,.019,.013),float3(.45,.61,.81),smoothstep(.01,.41,r.z));
        float3 sky=Sky*(horizon+float3(2.6,2.3,1.74)*sun);
        float opacity=Layer.z*(.64-.3*nv)+f*.82;
        float3 reflected=f*sky;
        if(Layer.x==1.) {
            // Crystal sees mostly dark instrument surround. Estimate the
            // visible opening at rail height and its obscuration by the arch.
            float dz=(PositionCM.x<0.?18.:5.)-PositionCM.z;
            float2 hit=PositionCM.xy+r.xy*max(0.,dz)/max(.02,r.z);
            float span=hit.x+(PositionCM.x<0.?143.:0.);
            float opening=smoothstep(.01,.13,r.z)*(1.-smoothstep(31.,42.,abs(hit.y)))
                         *(1.-smoothstep(51.,64.,abs(span-3.)));
            float bow=1.-.92*exp(-pow(abs(span-42.)/3.,2.));
            float fresnel=.032+.968*pow(1.-nv,5.);
            reflected=sky*fresnel*(.12+.88*opening*bow);
            opacity=.032+.81*fresnel;
        }
        if(Layer.x==2.) {
            // Interior acrylic looks back into the tub at grazing angles.
            reflected*=.22+.44*smoothstep(.01,.31,r.z);
            opacity=.022+.71*f;
        }
        if(Layer.x==3.) { opacity=.085+.8*f; reflected+=Sky*float3(.001,.005,.004); }
        if(Layer.x==4.) opacity=.48+.48*f;
        // Project the reflected ray into the matching station's HDR view,
        // correct once for scene depth, and feather toward the sky at its edges.
        float3 shift=PositionCM-Origin;
        float3 test=shift+64.*r;
        float2 uv=.5+.288675*float2(dot(test,RightAxis),-dot(test,UpAxis))/max(.01,dot(test,Facing));
        float depth=Texture2DSampleLevel(Probe,ProbeSampler,saturate(uv),0).a;
        float travel=(depth-dot(shift,Facing))/max(.01,dot(r,Facing));
        test=(depth>300. || travel<0.) ? r : shift+clamp(travel,.2,300.)*r;
        uv=.5+.288675*float2(dot(test,RightAxis),-dot(test,UpAxis))/max(.01,dot(test,Facing));
        float2 border=abs(uv-.5);
        float blend=(1.-smoothstep(.36,.498,max(border.x,border.y)))*smoothstep(.02,.30,dot(r,Facing));
        if(Layer.x==2.) {
            // A sample crossing a depth discontinuity can stretch a legend into
            // the outside view. Reject rays which miss the captured surface,
            // including returns from behind the pane and beyond the cockpit.
            float hitDepth=Texture2DSampleLevel(Probe,ProbeSampler,saturate(uv),0).a;
            float error=abs(hitDepth-depth)/max(8.,depth);
            blend*=(1.-smoothstep(.10,.35,error))*smoothstep(.5,6.,travel)
                  *(1.-smoothstep(125.,185.,travel))*(1.-smoothstep(125.,185.,depth));
        }
        float3 sceneLight=0.;
        float blur=(Layer.x==2.?.44:.14)*Layer.y*Layer.y;
        [unroll] for(int i=0;i<5;i++){
            float2 offset= i==0 ? float2(0.,0.) : float2(i<3?-1.:1.,(i%2)==1?-1.:1.)*blur;
            sceneLight+=.2*Texture2DSampleLevel(Probe,ProbeSampler,saturate(uv+offset),0).rgb;
        }
        if(depth>1.01 && Layer.x<4.) {
            float3 localRadiance=clamp(sceneLight,0.,2.);
            float3 localReturn=localRadiance*f*(Layer.x==1.?1.:(Layer.x==2.?.32:.54));
            reflected=lerp(reflected,localReturn,blend);
        }
        float3 rgb=Body*Layer.z*Sky*(Layer.x==4.?.24:.036)+reflected*Reflectance;
        if(Layer.x==3. && Optical.z>0. && v.x>0.) {
            float2 p=v.yz/v.x-Optical.xy;
            float d=length(p), w=max(.0001,.55*fwidth(d));
            float a=atan2(p.x,-p.y);
            float rim=1.-smoothstep(.00022,.00022+w,abs(d-tan(.025)));
            float pip=1.-smoothstep(.001,.001+w,d);
            float tick=(1.-smoothstep(.00028,.00028+w,abs(sin(6.*a))*d/6.))
                *step(.025,d)*step(d,.029)*step(0.,a);
            rgb+=float3(1.,.31,.024)*Optical.z*max(max(rim,pip),tick);
        }
        return float4(rgb,saturate(opacity));
    """,'Body Layer PositionCM CameraCM PixelN Sun Optical Sky Reflectance Probe Origin Facing RightAxis UpAxis',4)
    g.assign(g.custom('return Film.rgb;','Film'),'EMISSIVE_COLOR')
    g.assign(g.custom('return Film.a;','Film',1),'OPACITY')
    return g.compile()


def textures(c,i):
    return {str(p.parameter_info.name):p.parameter_value for p in
            c.get_material(i).get_editor_property('texture_parameter_values')}


class Surfaces:
    def __init__(self, rig, slots):
        from inspection_displays import tube
        self.glass, self.scopes, self.panels, self.wheels, self.lamps = [],[],[],{},{}
        layers = {'Domed instrument crystal':1, 'OCS_CANOPY_GLASS':2,'Blown acrylic':2,
                  'OCS_HUD':3, 'Laminated glass edge':4}
        self.views = ReflectionViews(rig)
        glass, scope = glazing(self.views.neutral), tube()
        panel = lamp = None
        channels = rig.scene.doc['extras']['lens_channels']
        for n,c,i,m in slots:
            mat,name = m['name'],n['name']
            e = n.get('extras',{})
            spec = json.loads(e.get('ocs_instrument','{}'))
            if mat=='F2_Annunciators' and 'ocs_atlas_id' in e:
                cid = e['ocs_atlas_id']
                assert cid not in self.lamps and channels[cid]['node']==name
                if lamp is None:
                    lamp = atlas(textures(c,i))
                self.lamps[cid] = c.create_dynamic_material_instance(i,lamp)
            elif mat in layers:
                p = m['pbrMetallicRoughness']
                body = p['baseColorFactor']
                mid = c.create_dynamic_material_instance(i,glass)
                vector(mid,'Body',body[:3])
                vector(mid,'Sun',SUN)
                vector(mid,'Layer',(layers[mat],p['roughnessFactor'],body[3]))
                self.views.attach(mid,name,layers[mat])
                self.glass.append(mid)
            elif mat in ('OCS_RADAR_SCOPE','OCS_RADAR_REPEATER'):
                self.scopes.append(c.create_dynamic_material_instance(i,scope))
            elif (not spec and (
                  (mat=='F2_Finishes' and name in (
                     'Pilot_Panels','Instructor_Panels','Pilot_Fittings','Instructor_Fittings',
                     'ThrottleFingerLift_L',
                     'ThrottleFingerLift_R','ThrottleLever_R','Rear_ThrottleLever_R')) or
                  (mat=='E3_shell_Paint_PBR' and name in ('CockpitTub_Front','CockpitTub_Rear')))):
                # Both heels cross a paint boundary between tub and panel.
                # Keep the physical response continuous under reflection.
                # The ASG support belongs to the physical fitting below
                # the three spindles. Its paint also meets the sight ink.
                # Painted stock adjoins the illuminated legend on the
                # same casting. Use the same linear ORM and tangent response
                # here as on the engraved part, with zero lamp energy. The
                # default Interchange surface and the lightplate graph give
                # different grazing highlights for identical input samples.
                maps=textures(c,i)
                if panel is None:
                    panel=lightplate(maps)
                mid=c.create_dynamic_material_instance(i,panel)
                for pin,key in [('Ink','BaseColorTexture'),('Pbr','MetallicRoughnessTexture'),('Detail','NormalTexture')]:
                    mid.set_texture_parameter_value(pin,maps[key])
                mid.set_scalar_parameter_value('Group',0.)
                mid.set_scalar_parameter_value('LocalGain',0.)
            elif (mat in ('E3_Legends_PBR','Console_Color_PBR','Instructor_Color_PBR','Quadrant_Color_PBR')
                  or (mat=='F2_Finishes' and spec) or name=='Dial_MagneticCompass'):
                maps = textures(c,i)
                if panel is None:
                    panel = lightplate(maps)
                mid = c.create_dynamic_material_instance(i,panel)
                for pin,key in [('Ink','BaseColorTexture'),('Pbr','MetallicRoughnessTexture'),('Detail','NormalTexture')]:
                    mid.set_texture_parameter_value(pin,maps[key])
                group = spec.get('group','console')
                if name.startswith(('Dial_Film','Dial_Camera')) or name.endswith('DragChute_Release_Insert'):
                    group='dark'
                if group=='scope':
                    group='dark'
                if name=='Dial_MagneticCompass':
                    group='compass'
                if mat=='E3_Legends_PBR' and name in ('Pilot_Panels','Instructor_Panels'):
                    group='sight'
                    mid.set_scalar_parameter_value('Group',1.)
                elif mat in ('Console_Color_PBR','Instructor_Color_PBR','Quadrant_Color_PBR'):
                    mid.set_scalar_parameter_value('Group',{'Quadrant_Color_PBR':3.,
                                                            'Console_Color_PBR':4.,
                                                            'Instructor_Color_PBR':2.}[mat])
                elif name.removeprefix('Rear_').startswith('Pointer_'):
                    group='engine'
                self.panels.append((mid,group))
                if 'v' in spec:
                    self.wheels[name]=mid
        assert channels.keys()==self.lamps.keys() and len(channels)==110
        assert len(self.glass)==13 and len(self.scopes)==2
        ue.AutomationLibrary.finish_loading_before_screenshot()

    def set(self,state,reflect=True):
        level = state['levels']
        for mid,group in self.panels:
            vector(mid,'Banks',(level['flight'],level['engine'],level['console']))
            mid.set_scalar_parameter_value('LocalGain',level.get(group,0.))
        gain = state['intensity']
        for mid in self.glass:
            mid.set_scalar_parameter_value('Sky',state['ambient'] if state['ambient']==1 else .018)
            mid.set_scalar_parameter_value('Reflectance',float(reflect))
            vector(mid,'Optical',(0.,-.001*state['values']['reticle_mils'],3.5*gain))
        for mid in self.scopes:
            mid.set_scalar_parameter_value('State',float(state['power']))
            mid.set_scalar_parameter_value('Gain',.91*gain)
        assert set(state['lamps']) <= self.lamps.keys()
        for cid,mid in self.lamps.items():
            mid.set_scalar_parameter_value('Level',state['lamp_power'] if cid in state['lamps'] else 0.)

def runway(rig):
    """A world-space offset runway and fields provide a stable sightline through the glass."""
    g = Graph(unlit=True,two_sided=False)
    g.inputs['Pos'] = g.node('WorldPosition')
    g.param('Day',1.)
    g.assign(g.custom("""
        float2 m=Pos.xy*.01;
        float2 local=float2(.968912*m.x+.247404*m.y,.968912*m.y-.247404*m.x);
        float x=local.x-785., y=abs(local.y);
        float dist=length(m);
        float2 uv=float2(.84*m.x+.54*m.y,.84*m.y-.54*m.x)/float2(163.,88.);
        float2 p=floor(uv);
        float h=frac(sin(dot(p,float2(12.7,47.3)))*4581.6);
        float2 edge=abs(frac(uv)-.5);
        float hedge=smoothstep(.465,.498,max(edge.x,edge.y));
        float3 grass=lerp(float3(.034,.058,.027),float3(.196,.182,.073),h);
        grass=lerp(grass,float3(.036,.059,.026),.7*hedge);
        grass*=.93+.07*cos(uv.y*41.);
        float3 col=lerp(grass,float3(.106,.13,.063),1.-smoothstep(84.,96.,y));
        float3 lamps=0.;
        if(x>=0. && x<2400. && y<30.) {
            col=float3(.047,.054,.064);
            bool paint=(y<.94 && frac(x/60.)<.5) || abs(y-28.)<.65 ||
                (x<41. && y>3. && y<26. && frac(y/4.)<.55) ||
                (x>275. && x<325. && y>9. && y<15.);
            if(paint) col=.56;
        }
        float size=max(1.15,.0013*dist);
        if(x>=0. && x<2400. && abs(y-29.)<size && frac(x/55.)<.32)
            lamps=float3(.72,.67,.54);
        if(abs(x)<8. && y<30.) lamps=float3(.04,.58,.26);
        if(x<0. && x> -430. && y<2. && frac(-x/38.)<.37) lamps=float3(.82,.49,.18);
        float haze=smoothstep(325.,4600.,dist);
        float3 day=lerp(col*1.42,float3(.42,.54,.64),haze);
        float3 night=lerp(col*float3(.024,.032,.052),float3(.011,.016,.026),haze);
        return lerp(night,day,Day)+lamps*(1.-.88*Day);
    """,'Pos Day'),'EMISSIVE_COLOR')
    return rig.plane.get_component_by_class(ue.StaticMeshComponent).create_dynamic_material_instance(0,g.compile())


class ReflectionViews:
    """One aft and one downward HDR/depth view per station, fixed in cockpit space."""
    def __init__(self,rig):
        self.rig = rig
        self.views = {}
        self.bindings = []
        def target(size):
            return ue.RenderingLibrary.create_render_target2d(
                rig.world,size,size,ue.TextureRenderTargetFormat.RTF_RGBA16F)
        self.neutral = target(4)
        ue.RenderingLibrary.clear_render_target2d(rig.world,self.neutral,ue.LinearColor(0,0,0,1))
        for seat in (0,1):
            for aft in (0,1):
                # Gauge covers see the tub and daylight above the rails.
                # The windscreen and canopy look down toward the instrument panel.
                loc = ue.Vector((47. if aft else 10.)-143.*seat,0.,(-24. if aft else 9.)+13.*seat)
                rot = ue.Rotator(yaw=180. if aft else 0.,pitch=6. if aft else -41.)
                actor = rig.actors.spawn_actor_from_class(ue.SceneCapture2D,loc,rot,transient=True)
                actor.set_actor_location_and_rotation(loc,rot,False,True)
                lens = actor.get_component_by_class(ue.SceneCaptureComponent2D)
                lens.capture_every_frame=lens.capture_on_movement=False
                lens.capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_SCENE_DEPTH
                lens.fov_angle=120.
                lens.texture_target=target(768)
                self.views[seat,aft] = lens

    def attach(self,mid,name,layer):
        seat = int(name.startswith(('Rear_','Instructor','Intercockpit')))
        lens = self.views[seat,int(layer==1)]
        for key,v in [('Origin',lens.get_world_location()),('Facing',lens.get_forward_vector()),
                      ('RightAxis',lens.get_right_vector()),('UpAxis',lens.get_up_vector())]:
            vector(mid,key,(v.x,v.y,v.z))
        self.bindings.append((mid,lens))

    def capture(self,mirrors):
        # Disconnect every sampled target before writing. No recursive views.
        for mid,lens in self.bindings:
            mid.set_texture_parameter_value('Probe',self.neutral)
        for item in mirrors.lenses.values():
            item.material.set_texture_parameter_value(item.key,mirrors.neutral)
        for lens in self.views.values():
            lens.capture_scene()
        for mid,lens in self.bindings:
            mid.set_texture_parameter_value('Probe',lens.texture_target)

    def release(self):
        for lens in self.views.values():
            ue.RenderingLibrary.release_render_target2d(lens.texture_target)
        ue.RenderingLibrary.release_render_target2d(self.neutral)


def floodlights(rig,fixed):
    from ue_illumination import xyz,place,projected_area
    lamps=[]
    graph=projected_area()
    for mounts in fixed:
        for i,m in enumerate(mounts):
            axis=m['axis']
            p=xyz([100.*(x+m['offset']*v) for x,v in zip(m['foot'],axis)])
            rot=ue.MathLibrary.find_look_at_rotation(ue.Vector(),xyz(axis))
            c=place(rig.scene,ue.SpotLight,ue.SpotLightComponent,p,rot)
            c.set_intensity_units(ue.LightUnits.CANDELAS)
            c.set_intensity(0.)
            c.set_light_color(ue.LinearColor(1.,.895,.758,1.))
            c.set_attenuation_radius(69.)
            c.set_inner_cone_angle(m['inner'])
            c.set_outer_cone_angle(m['outer'])
            c.set_cast_shadows(True)
            c.set_source_radius(.77)
            c.set_specular_scale(.39)
            c.set_shadow_bias(.10)
            c.set_shadow_slope_bias(.13)
            area=ue.MaterialLibrary.create_dynamic_material_instance(rig.world,graph)
            area.set_scalar_parameter_value('AreaCM2',110. if i<2 else 160.)
            vector(area,'OriginCM',rig.scene.position(p))
            c.set_light_function_material(area)
            lamps.append((c,.046 if i<2 else .036))
    return lamps
