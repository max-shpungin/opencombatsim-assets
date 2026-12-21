"""Live offscreen specular captures for the two moving F-2 hoods.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import math
import struct

import unreal as ue

from ue_materials import Graph, slots, vector


def vec(v):
    return (v.x,v.y,v.z)


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def mul(a,k):
    return tuple(x*k for x in a)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def unit(a):
    return mul(a,1/max(1e-9,math.sqrt(dot(a,a))))


def reflect(a,b):
    return sub(a,mul(b,2*dot(a,b)))


def axes(component):
    return tuple(vec(v()) for v in (component.get_forward_vector,component.get_up_vector,
                                    component.get_right_vector))


def rotate(axes,value):
    return tuple(sum(row[i]*v for row,v in zip(axes,value)) for i in range(3))


def vertices(doc,data,node,index):
    """Read the delivered silver's local positions in glTF axes, in cm."""
    primitive=doc['meshes'][node['mesh']]['primitives'][index]
    a=doc['accessors'][primitive['attributes']['POSITION']]
    view=doc['bufferViews'][a['bufferView']]
    assert a['type']=='VEC3' and a['componentType']==5126 and not view.get('byteStride')
    origin=28+int.from_bytes(data[12:16],'little')+view.get('byteOffset',0)+a.get('byteOffset',0)
    return [mul(struct.unpack_from('<fff',data,origin+12*i),100) for i in range(a['count'])]


def bounds(rays,right,up,axis):
    projected=[]
    for ray in rays:
        d=max(.002,dot(ray,axis))
        projected.append((dot(ray,right)/d,dot(ray,up)/d))
    def extent(seq):
        a,b=min(seq),max(seq)
        margin=.04*(b-a)+.003
        return a-margin,b+margin
    return [extent(row) for row in zip(*projected)]


def projection(x,y,near):
    # Unreal row vectors, reversed Z, infinite far plane. Align the
    # capture camera with the plane normal and shift its sensor instead
    # of clipping in the stock global plane path. This keeps scene depth
    # a positive axial distance even in the asymmetrical frustum.
    sx,sy=2/(x[1]-x[0]),2/(y[1]-y[0])
    return ue.Matrix(ue.Plane(sx,0,0,0),ue.Plane(0,sy,0,0),
                     ue.Plane(-.5*sx*sum(x),-.5*sy*sum(y),0,1),ue.Plane(0,0,near,0))


def reflection_graph(neutral):
    graph=Graph(unlit=True)
    graph.inputs['PointCM']=graph.node('WorldPosition')
    graph.inputs['EyeCM']=graph.node('CameraPositionWS')
    for name in ('Port','Starboard'):
        graph.tex(name,neutral)
        for key in ('Origin','Axis','Pupil','Across','Vertical','Bias'):
            graph.param(name+key)
    src=graph.custom("""
        bool leftSide=PointCM.y<0;
        float3 axis=leftSide ? PortAxis : StarboardAxis;
        float3 origin=leftSide ? PortOrigin : StarboardOrigin;
        float3 pupil=leftSide ? PortPupil : StarboardPupil;
        float3 lateral=leftSide ? PortAcross : StarboardAcross;
        float3 vertical=leftSide ? PortVertical : StarboardVertical;
        float3 bias=leftSide ? PortBias : StarboardBias;
        float3 offset=PointCM-origin;
        float3 normal=normalize(axis+(offset-dot(axis,offset)*axis)/72.0);
        float3 reflected=reflect(normalize(PointCM-EyeCM),normal);
        float3 start=PointCM-pupil;
        float3 test=start+94.0*reflected;
        float2 uv=bias.xy+float2(dot(test,lateral),dot(test,vertical))/max(.0001,dot(test,axis));
        float zm=leftSide ? Texture2DSampleLevel(Port,PortSampler,saturate(uv),0).a
                          : Texture2DSampleLevel(Starboard,StarboardSampler,saturate(uv),0).a;
        float travel=(zm-dot(axis,start))/max(.0001,dot(reflected,axis));
        float3 corrected=(zm>=2000.0 || zm<1.0) ? reflected : start+clamp(travel,.1,2000.0)*reflected;
        uv=bias.xy+float2(dot(corrected,lateral),dot(corrected,vertical))/max(.0001,dot(corrected,axis));
        float3 light=leftSide ? Texture2DSampleLevel(Port,PortSampler,saturate(uv),0).rgb
                              : Texture2DSampleLevel(Starboard,StarboardSampler,saturate(uv),0).rgb;
        return light*float3(.858,.887,.89);
    """,list(graph.inputs))
    graph.assign(src,'EMISSIVE_COLOR')
    graph.compile()
    return graph


class Capture:
    def __init__(self,scene,frame,points,seat,side,material):
        self.scene,self.frame,self.seat,self.side,self.material=scene,frame,seat,side,material
        self.key='Port' if side<0 else 'Starboard'
        self.points=[p for p in points if p[0]*side>0]
        assert len(self.points)>=105
        self.camera=scene.actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(),transient=True)
        self.lens=self.camera.get_component_by_class(ue.SceneCaptureComponent2D)
        lens=self.lens
        lens.capture_every_frame=lens.capture_on_movement=False
        lens.capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_SCENE_DEPTH
        self.target=ue.RenderingLibrary.create_render_target2d(scene.world,512,512,
                                                               ue.TextureRenderTargetFormat.RTF_RGBA16F)
        lens.texture_target=self.target
        lens.set_editor_property('use_custom_projection_matrix',True)
        lens.set_editor_property('override_custom_near_clipping_plane',True)

    def update(self,eye,view,tan):
        basis,origin=axes(self.frame),vec(self.frame.get_world_location())
        def transform(local):
            return add(origin,rotate(basis,local))
        center=transform((self.side*35.1*math.cos(math.radians(40.5)),
                          21.8373437 if self.seat else 2.9720064,-120.9 if self.seat else -127.6))
        angle=math.radians(10 if self.seat else 8)
        axis=unit(rotate(basis,(-self.side*math.sin(angle),0,math.cos(angle))))
        incident=sub(center,eye)
        aim=unit(reflect(incident,axis))
        pupil=sub(center,mul(aim,1/(1/max(.001,math.dist(center,eye))+2/72)))
        near=dot(sub(center,pupil),axis)+.115
        if near<=.115:
            return None
        points=[transform(p) for p in self.points]
        f,u,r=view
        def outside(p):
            v=sub(p,eye)
            depth=dot(v,f)
            return (int(depth<.01) | 2*int(dot(v,r)>depth*tan) | 4*int(-dot(v,r)>depth*tan)
                    |8*int(dot(v,u)>depth*tan/1.5) | 16*int(-dot(v,u)>depth*tan/1.5))
        mask=31
        for p in points:
            mask &= outside(p)
        if mask:
            return None
        rot=ue.MathLibrary.find_look_at_rotation(ue.Vector(*pupil),ue.Vector(*add(pupil,axis)))
        self.camera.set_actor_location_and_rotation(ue.Vector(*pupil),rot,False,True)
        f,up,right=axes(self.lens)
        assert math.dist(axis,f)<1e-5
        rays=[]
        for point in points:
            v=sub(point,center)
            n=unit(add(axis,mul(sub(v,mul(axis,dot(v,axis))),1/72)))
            rays.extend((sub(point,pupil),reflect(sub(point,eye),n)))
        x,y=bounds(rays,right,up,axis)
        lens=self.lens
        lens.fov_angle=math.degrees(2*math.atan(max(map(abs,(*x,*y)))))
        lens.set_editor_property('custom_projection_matrix',projection(x,y,near))
        lens.set_editor_property('custom_near_clipping_plane',near)
        lens.capture_scene()
        uniform=dict(Origin=center,Axis=axis,Pupil=pupil,Across=mul(right,1/(x[1]-x[0])),
                     Vertical=mul(up,-1/(y[1]-y[0])),Bias=(-x[0]/(x[1]-x[0]),y[1]/(y[1]-y[0]),0))
        for key,value in uniform.items():
            vector(self.material,self.key+key,value)
        return dict(eye_cm=eye,sensor_slope=[x,y],near_cm=near,**uniform)


class Mirrors:
    def __init__(self,scene,components):
        self.scene=scene
        self.neutral=ue.RenderingLibrary.create_render_target2d(scene.world,4,4,
                                                               ue.TextureRenderTargetFormat.RTF_RGBA16F)
        ue.RenderingLibrary.clear_render_target2d(scene.world,self.neutral,ue.LinearColor(0,0,0,1))
        self.graph=reflection_graph(self.neutral)
        self.lenses={}
        for node,component,i,material in slots(scene.doc,components):
            if material['name']!='Silvered mirror':
                continue
            seat={'PilotCanopy_Frame':0,'InstructorCanopy_Frame':1}[node['name']]
            mid=component.create_dynamic_material_instance(i,self.graph.material)
            assert mid
            points=vertices(scene.doc,scene.raw,node,i)
            for j,side in enumerate((-1,1)):
                self.lenses[2*seat+j]=Capture(scene,component,points,seat,side,mid)
        assert sorted(self.lenses)==[0,1,2,3]
        ue.AutomationLibrary.finish_loading_before_screenshot()

    def update(self,lens):
        """Use the actual head position on every call, including profile offsets."""
        eye=vec(lens.get_world_location())
        view=axes(lens)
        tan=math.tan(math.radians(lens.fov_angle*.5))
        # Never sample a target being written. No previous-eye returns and
        # no recursion. Other surfaces on the same frame remain visible.
        for item in self.lenses.values():
            item.material.set_texture_parameter_value(item.key,self.neutral)
        active={}
        for slot,item in self.lenses.items():
            report=item.update(eye,view,tan)
            if report:
                active[slot]=report
        for slot in active:
            item=self.lenses[slot]
            item.material.set_texture_parameter_value(item.key,item.target)
        return active

    def release(self):
        for item in self.lenses.values():
            ue.RenderingLibrary.release_render_target2d(item.target)
        ue.RenderingLibrary.release_render_target2d(self.neutral)
