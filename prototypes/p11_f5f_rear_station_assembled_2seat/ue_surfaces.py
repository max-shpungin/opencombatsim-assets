"""Replay the P-11 review fixture on the imported UE components.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Only scene inputs, kinematics and assigned addresses cross renderers.
All vertices and textures come from the actual GLB imported in this run.
"""
import hashlib
import json
import math

import unreal as ue

from ue_materials import vector
from ue_illumination import Environment
from ue_mirrors import Mirrors
from ue_shading import lit, glass


PROCESS={1:(.24,.24,.068),2:(.67,.67,.09),3:(.24,2.75,.108),
         4:(.68,.68,.076),5:(.31,.31,.085),6:(1.1,1.1,.119)}
RELIEF_MM={1:.012,2:.033,3:.009,4:.029,5:.018,6:.067}
# Match radiant red from the ruby lens and passive acrylic guide in
# UE scene units. One emitter efficiency for both seats and all states.
WHEEL_GAIN=.46
# Source calibration for direct views through printed ruby stencils and
# the two lamp lenses. No change to irradiance from the UE spotlights.
RED_STENCIL_GAIN=.76
UTILITY_GAIN=.46


def vector_ue(gltf):
    return (-gltf[2],gltf[0],gltf[1])


def local_pose(values):
    x,y,z,qx,qy,qz,w=values
    return (ue.Vector(x*100,z*100,y*100),ue.Quat(-qx,-qz,-qy,w).rotator())


def local_frame(rot):
    # Normalization of a rotator may exchange roll/yaw at a pole.
    yaw,pitch,roll=map(math.radians,(rot.yaw,rot.pitch,rot.roll))
    c,s=math.cos(yaw),math.sin(yaw)
    p,q=math.cos(pitch),math.sin(pitch)
    a,b=math.cos(roll),math.sin(roll)
    return (c*p,s*p,q,-c*q*a-s*b,-s*q*a+c*b,p*a)


def verify_textures(source,material,doc):
    tex={str(p.parameter_info.name):p.parameter_value for p in source.get_editor_property('texture_parameter_values')}
    pbr=material['pbrMetallicRoughness']
    for key,slot in (('BaseColorTexture',pbr.get('baseColorTexture')),
                     ('MetallicRoughnessTexture',pbr.get('metallicRoughnessTexture')),
                     ('OcclusionTexture',material.get('occlusionTexture')),
                     ('NormalTexture',material.get('normalTexture'))):
        assert bool(slot)==(key in tex),(source,key)
        if not slot:
            continue
        texture=doc['textures'][slot['index']]
        image=doc['images'][texture['source']]['name']
        sampler=doc['samplers'][texture['sampler']] if 'sampler' in texture else {}
        assert all(sampler.get(k,10497)==10497 for k in ('wrapS','wrapT')),(image,sampler)
        item=tex[key]
        assert item.get_name()==image
        assert all(item.get_editor_property(k)==ue.TextureAddress.TA_WRAP
                   for k in ('address_x','address_y')),image
        assert item.get_editor_property('srgb')==(key=='BaseColorTexture')
        assert item.get_editor_property('flip_green_channel')==(key=='NormalTexture')
    if tex:
        assert tex['MetallicRoughnessTexture']==tex['OcclusionTexture']
    return tex


class Binding:
    def __init__(self,component,index,graph,params,material,tex,mounts):
        self.p=params
        self.mid=mid=component.create_dynamic_material_instance(index,graph.material)
        assert mid
        self.is_glass=material.get('alphaMode')=='BLEND'
        pbr=material['pbrMetallicRoughness']
        value=pbr.get('baseColorFactor',[1.,1.,1.,1.])
        self.body=value[:3]
        rough=pbr.get('roughnessFactor',1.)
        vector(mid,'Body',self.body)
        if self.is_glass:
            vector(mid,'Interface',(params['finish'],rough,value[3]))
            if params['role']==-13:
                assert material['name']=='Amber acrylic'
                assert params['control']==('rear_' if params['station'] else '')+'gear_handle'
            return
        vector(mid,'Factors',(pbr.get('metallicFactor',1.),rough,0.))
        if params['role']==-11:
            vector(mid,'Brow',mounts['fixed'][params['station']][1]['foot'])
        vector(mid,'Process',PROCESS.get(params['finish'],(0.,0.,0.)))
        mid.set_scalar_parameter_value('HeightMM',RELIEF_MM.get(params['finish'],0.))
        self.sampled=bool(tex)
        if tex:
            for name,key in [('Chart','BaseColorTexture'),('Detail','NormalTexture'),
                             ('Response','MetallicRoughnessTexture')]:
                mid.set_texture_parameter_value(name,tex[key])
            atlas=tex['BaseColorTexture'].get_name()
            mask={'Quadrant_Color':2,'Console_Color':1,'Instructor_Color':1}.get(atlas,0)
            mid.set_scalar_parameter_value('ChartMask',float(mask))

    def apply(self,state,sight):
        p=self.p
        mid=self.mid
        seat=p['station']
        if self.is_glass:
            sky=state['source']
            for key,name in (('Ceiling','skyCol'),('Ground','gndCol'),('KeyRGB','sunCol')):
                vector(mid,key,sky[name])
            vector(mid,'Beam',vector_ue(sky['sunDir']))
            vector(mid,'Line',vector_ue(state['focus']))
            mid.set_scalar_parameter_value('Brightness',state['scope']['reticle'] if sight else 0.)
            if p['role']==-13:
                key=('rear_' if seat else '')+'gear_warning_lamp'
                mid.set_scalar_parameter_value('WheelDuty',state['duty'][key]*WHEEL_GAIN)
            return
        if self.sampled:
            mid.set_scalar_parameter_value('Scroll',state['scroll'].get(p['node'],0.))
        role=p['role']
        signal=p['off']
        if p.get('lit'):
            level=state['duty'][p['control']]
            if role==-4:
                level*=WHEEL_GAIN
            elif role==-1 and p['on'][0]>3.*max(p['on'][1:]):
                level*=RED_STENCIL_GAIN
            signal=[v*level for v in p['on']]
            if min(p['on'])<0.:
                vector(mid,'Body',[-v for v in signal] if level else self.body)
                signal=[0.,0.,0.]
        if p.get('beam'):
            lamp=state['utility'][seat]
            signal=[v*UTILITY_GAIN for v in lamp['core']]
            role=-3 if lamp['flood'] else -2
        if role>0:
            self.scope(state,seat,role)
        if p['group'] or p.get('beam') or p.get('lit') or role or max(signal)>0.:
            vector(mid,'SignalRGB',signal)
            scale=state['fNumber'] if role==-12 else p.get('radius',0.)
            vector(mid,'Lamp',(role,state['lights'][seat].get(p['group'],0.),scale))

    def scope(self,state,seat,role):
        desk=state['desks'][seat]
        gain=state['scope']
        mid=self.mid
        if role==1:
            rad=math.radians(desk['rwr_bearing_deg'])
            r=desk['rwr_radius']
            vector(mid,'SignalXY',[r*math.sin(rad),r*math.cos(rad),desk['rwr_video']*gain['alr']])
            mid.set_scalar_parameter_value('Symbol',desk['rwr_symbol'])
        else:
            g=gain['apq'][seat]
            rad=math.radians(desk['radar_tilt'])
            vector(mid,'SignalXY',[desk['radar_x'],desk['radar_y'],desk['radar_video']*g['light']])
            vector(mid,'Bank',[math.cos(rad),math.sin(rad),desk['radar_pitch']])
            vector(mid,'Gain',[g['pitch'],g['cursor'],g['video']])
            mid.set_scalar_parameter_value('Symbol',desk['radar_cursor'])
            mid.set_scalar_parameter_value('Halo',g['halo'])
            mid.set_scalar_parameter_value('ScaleLight',g['scale'])


class Studio:
    def __init__(self,scene,components,path=None,*,before_materials=None):
        self.scene=scene
        self.components=components
        self.path=path or (scene.HERE/'_renders'/'p5bench'/'surfaces'/'driver.json')
        raw=self.path.read_bytes()
        self.driver=json.loads(raw)
        assert self.driver['model']==hashlib.sha256(scene.raw).hexdigest()
        self.version=hashlib.sha256(raw).hexdigest()
        self.lights=Environment(scene,self.driver['mounts'])
        if before_materials is not None:
            before_materials(self)
        self.mirrors=Mirrors(scene,components)
        self.graphs={}
        self.bindings=[]
        self.poses={}
        # UE property wrappers can alias live component memory. Save seven
        # plain numbers per original pose so a return to rest after actuation
        # never reuses a rotated or shifted property as its own datum.
        self.original={n['name']:n.get('translation',[0.,0.,0.])+n.get('rotation',[0.,0.,0.,1.])
                       for n in scene.doc['nodes']}
        self.previous=None
        self.activity={}
        coatings={(row['node'],row['material']):row for row in self.driver['coatings']}
        assert len(coatings)==len(self.driver['coatings'])
        addresses=set()
        for node,c,index,mat in self.imported(components):
            params=coatings.pop((node['name'],mat['name']))
            if mat['name']=='Silvered mirror':
                continue
            if params['lit']:
                assert params['control'] not in addresses
                addresses.add(params['control'])
            tex=verify_textures(c.get_material(index),mat,scene.doc)
            two_sided=bool(mat.get('doubleSided'))
            transparent=mat.get('alphaMode')=='BLEND'
            key=transparent,bool(tex),two_sided
            if key not in self.graphs:
                self.graphs[key]=glass(two_sided) if transparent else lit(tex,two_sided)
            self.bindings.append(Binding(c,index,self.graphs[key],params,mat,tex,self.driver['mounts']))
        assert not coatings
        assert len(addresses)>=110
        for state in self.driver['states'].values():
            assert set(state['duty'])==addresses
        self.addresses=sorted(addresses)
        ue.AutomationLibrary.finish_loading_before_screenshot()
        self.apply('pilot')

    def imported(self,components):
        # The mirror slots have already been verified by the optical
        # setup, before creation of the two scene-capture instances.
        for node in self.scene.doc['nodes']:
            if 'mesh' in node:
                c=components[node['name']]
                for i,primitive in enumerate(self.scene.doc['meshes'][node['mesh']]['primitives']):
                    yield node,c,i,self.scene.doc['materials'][primitive['material']]

    def apply(self,key):
        entry=self.driver['views'][key]
        signature=entry['signature']
        sight=entry.get('options',{}).get('sight',1)!=0
        if self.previous==(signature,sight):
            return
        stimulus=self.driver['states'][signature]
        poses=stimulus['poses']
        for name in sorted(set(poses)|set(self.poses)):
            if poses.get(name)==self.poses.get(name):
                continue
            c=self.components[name]
            loc,rot=local_pose(poses.get(name,self.original[name]))
            c.set_relative_location_and_rotation(loc,rot,False,True)
            assert math.dist(self.scene.position(c.relative_location),self.scene.position(loc))<.0001
            assert math.dist(local_frame(c.relative_rotation),local_frame(rot))<.00002,name
        self.poses=poses
        self.lights.apply(stimulus,self.components)
        for material in self.bindings:
            material.apply(stimulus,sight)
        self.previous=signature,sight

    def check_frame(self,key):
        """Compare each imported world transform against the live browser.

        This covers every attached mesh, including unchanged children of an
        actuator as well as returns to datum after a momentary press.
        """
        state=self.driver['states'][self.driver['views'][key]['signature']]
        transforms=self.driver['datum']|state['moved']
        assert set(transforms)=={n['name'] for n in self.scene.doc['nodes'] if 'mesh' in n}
        position=self.scene.position
        worst_translation=worst_orientation=0.
        for name,m in transforms.items():
            c=self.components[name]
            def target(j):
                return vector_ue(m[j:j+3])
            gap=math.dist([v*100. for v in target(12)],position(c.get_world_location()))
            delta=max(math.dist(target(i),position(v)) for i,v in (
                (0,c.get_forward_vector()),(8,c.get_right_vector()),(4,c.get_up_vector())))
            assert gap<.001 and delta<.00002,(key,name,gap,delta,m,position(c.get_world_location()))
            worst_translation=max(gap,worst_translation)
            worst_orientation=max(delta,worst_orientation)
        return dict(nodes=len(transforms),moved=len(state['moved']),
                    max_origin_uu=worst_translation,max_axis_delta=worst_orientation)

    def update(self,lens,key):
        self.activity[key]=self.mirrors.update(lens)

    def release(self):
        self.mirrors.release()
