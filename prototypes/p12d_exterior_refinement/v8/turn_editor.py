# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspection-only ground and cameras for the moving ground turn."""
from math import atan2,sin,cos,degrees,hypot
from taxi import DURATION,FPS,run
from functools import lru_cache


def pavement(rig):
    # The UE harness plane is 24 km wide. Its UV grid stays anchored in
    # the world so the projected joints provide a check on wheel slip.
    from ue_materials import Graph
    g=Graph(False,False)
    g.inputs['UV']=g.node('TextureCoordinate')
    g.assign(g.custom("""
        float2 m=(UV-.5)*24000.+float2(1.923,2.017);
        float2 f=frac(m/5.);
        float2 ix=floor(m/5.);
        float2 px=max(fwidth(m),.0018);
        float2 edge=min(f,1.-f)*5.;
        float2 groove=saturate((.009-edge)/px+.5)*min(.018/px,1.);
        float2 stain=1.-smoothstep(.003,.099+px,edge);
        float h=frac(sin(dot(ix,float2(51.78,21.93)))*10991.19)-.5;
        float t=lerp(1.,1.+.11*h-.45*max(groove.x,groove.y)-.05*max(stain.x,stain.y),
                     1.-smoothstep(46.,148.,length(m)));
        float2 grain=floor(m*81.);
        float k=frac(sin(dot(grain,float2(1.1576,36.36)))*1487.11)-.5;
        t+=.084*k*(1.-smoothstep(.004,.022,max(px.x,px.y)));
        return t*float3(.146,.148,.143);
    """,'UV'),'BASE_COLOR')
    g.assign(g.node('Constant',r=.87),'ROUGHNESS')
    c=rig.plane.get_component_by_class(rig.ue.StaticMeshComponent)
    rig.asphalt=c.create_dynamic_material_instance(0,g.compile())


@lru_cache
def track():
    return list(run())


def aim(name,t):
    # Follow between the exported 60 Hz keys, including clocked 1/4 speed.
    # A nearest-key camera introduces a small apparent wheel judder.
    samples=track()
    frame=max(0.,min(t*FPS,len(samples)-1))
    i=min(int(frame),len(samples)-2)
    p,q=samples[i:i+2]
    f=frame-i
    h=p['heading']*(1.-f)+q['heading']*f
    x,y=(a*(1.-f)+b*f for a,b in zip(p['root'],q['root']))
    def global_point(v):
        a,b,c=v
        return (x+cos(h)*a-sin(h)*b,y+sin(h)*a+cos(h)*b,c)
    if name=='tower':
        eye=(28.,23.,15.25)
        centre=(-5.,10.,1.3)
        fov=61
    elif name=='dolly':
        eye=global_point((-11.,12.9,3.42))
        centre=global_point((0.,.45,1.51))
        fov=52
    elif name=='tyre':
        eye=global_point((2.85,4.69,.36))
        centre=global_point((0.,3.10,.522))
        fov=39
    elif name=='mains':
        eye=global_point((-3.27,-6.30,.581))
        centre=global_point((-.475,-2.02,.626))
        fov=56
    else:
        assert name=='pass'
        eye=global_point((13.2,-12.5,4.81))
        centre=global_point((0.,-.15,1.59))
        fov=49
    x,y,z=[u-v for u,v in zip(eye,centre)]
    return dict(eye_rfu_mm=[1000*k for k in eye],aim_rfu_m=centre,range_m=hypot(x,y,z),
               hfov=fov,pitch=degrees(atan2(-z,hypot(x,y))),yaw=degrees(atan2(-x,-y)),
               light=1.54,t=t,air=False,rig='hangar',apron=True)


def cases(group):
    if group=='turn':return [(0.,16.,'tower','Ground turn',1.),(0.,3.8,'dolly','Ground roll',1.),
            (3.8,269/30,'tyre','Steering',1.),(269/30,13.2,'mains','Differential roll',1.),
            (13.2,16.,'pass','Straighten and stop',1.)]
    if group in ('turn_run','turn_slow'):
        return [(0.,16.,k,'Ground turn',.25 if group=='turn_slow' else 1.) for k in ['tower','tyre']]
    raise ValueError(group)
