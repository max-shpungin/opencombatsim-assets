# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the first stage against its fixed inlet in exported keys and UE images."""
import math,sys
from PIL import Image
import numpy as np
from reader import Clip,unpack,interpolate
from inventory import array
from records import *

N=28


def spin(ch,t):
    x,y,z,w=interpolate(*ch,t,True)
    assert x==y==0.
    return 2*math.atan2(z,w)


def compare(ch,times):
    rotor=np.unwrap([spin(ch,t) for t in times])
    degrees=np.degrees(rotor)
    delta=np.diff(degrees)
    assert delta.min()>-.0001
    return dict(count=len(rotor),degrees=float(degrees[-1]-degrees[0]),
                min_step_deg=float(delta.min()),max_step_deg=float(delta.max()),
                over_half_pitch=int((delta>180/N).sum()))


def imagespace(view,rfu):
    eye=np.array(view['eye_rfu_mm'])*.001
    forward=np.array(view['aim_rfu_m'])-eye
    forward/=np.linalg.norm(forward)
    right=np.cross(forward,[0.,0.,1.])
    right/=np.linalg.norm(right)
    up=np.cross(right,forward)
    ray=rfu-eye
    focal=960./math.tan(math.radians(view['hfov']*.5))
    return np.array([960.,540.])+focal*(ray@np.column_stack((right,-up)))/(ray@forward)[...,None]


def sample(view,origin):
    # Project a ring of sample points through the fixed camera. The stator
    # and splitter occlude part of the wheel. Keep the unobscured arc, then
    # measure the phase of the 28-blade pattern independently on each radius.
    theta=np.arange(1008)*(2*math.pi/1008)
    r=np.linspace(.081,.153,31)[:,None]
    row=np.broadcast_to(theta,r.shape[:1]+theta.shape)
    rfu=origin+np.stack([r*np.cos(theta),0*row+.041,r*np.sin(theta)],axis=-1)
    xy=imagespace(view,rfu)-.5
    x,y=np.moveaxis(xy,-1,0)
    keep=(x<1092)&(x>748)
    mask=keep.astype(float)
    mask*=np.minimum(1.,np.maximum(0.,(1092.-x)/18.))
    assert np.all((xy>1)&(xy<[1918.,1078.]))
    u,v=x.astype(int),y.astype(int)
    f,g=x-u,y-v
    freq=mask*np.exp(1j*N*row)
    def signal(path):
        with Image.open(path) as file:
            assert file.size==(1920,1080)
            a=np.asarray(file.convert('L')).astype(float)
        b=(1-g)*((1-f)*a[v,u]+f*a[v,u+1])+g*((1-f)*a[v+1,u]+f*a[v+1,u+1])
        mean=(b*mask).sum(1)/mask.sum(1)
        return ((b-mean[:,None])*freq).sum(1)/mask.sum(1)
    return signal


def measure(job,ch,hub,point):
    frame=load(job.path/'details'/'index.json')
    cut=next(c for c in frame['cuts'] if c['view']=='bore')
    view=job.frames[cut['key']]
    t=np.arange(cut['count'])/frame['rate']+cut['start']
    assert cut['speed']==1. and t[-1]<10.6
    signal=sample(view,hub)
    phase=np.unwrap([spin(ch,s) for s in t])
    observed=np.array([signal(job.path/'details'/f"f{i:05d}.png") for i in range(cut['offset'],cut['offset']+len(t))])
    relative=np.sum(observed[1:]*np.conj(observed[:-1]),axis=1)
    measured=np.degrees(np.angle(relative)/N)
    expected=np.degrees(np.diff(phase))
    yy=point[0]*np.sin(phase)+point[1]*np.cos(phase)
    xx=point[0]*np.cos(phase)-point[1]*np.sin(phase)
    trace=imagespace(view,hub+np.stack([xx,yy*0-point[2],yy],axis=1))
    frames=[dict(index=i+cut['offset'],t=float(k),witness_px=xy.tolist(),
                 commanded_delta_deg=None if i==0 else expected[i-1],
                 observed_delta_deg=None if i==0 else measured[i-1]) for i,(k,xy) in enumerate(zip(t,trace))]
    result=dict(camera='bore',station='Compressor_R',first_frame=cut['offset'],count=len(t),index_base=0,
            mean_error_deg=float(np.abs(measured-expected).mean()),max_error_deg=float(np.abs(measured-expected).max()),
            command_range_deg=[float(expected.min()),float(expected.max())],
            measured_range_deg=[float(measured.min()),float(measured.max())],
            observed_reverse_steps=int((measured<0).sum()),observations=frames)
    return result


def main(movie=None,clock=None):
    d,b=unpack(OUT/MOVE)
    clip=Clip(OUT/MOVE)
    data=dict(source=digest(OUT/'F5E.glb'),animation=digest(OUT/MOVE),
              pitch_deg=360/N,half_pitch_deg=180/N,rotors={})
    for side in 'LR':
        name='Compressor_'+side
        ch=clip.channels[name,'rotation']
        node=next(n for n in d['nodes'] if n['name']==name)
        mesh=d['meshes'][node['mesh']]
        m=next(p for p in mesh['primitives'] if d['materials'][p['material']]['name']=='Rotor_Witness')
        point=array(d,b,m['attributes']['POSITION']).mean(axis=0)
        assert np.linalg.norm(point[:2])>.08 and m['indices'] is not None
        values={str(rate):compare(ch,np.arange(14*rate+1)/rate) for rate in (24,30,60)}
        assert all(abs(r['degrees']-360)<.0001 and not r['over_half_pitch'] for r in values.values())
        data['rotors'][name]=dict(local_edge_xyz_m=point.tolist(),at_fps=values)
        print(name,values['30'])
        if side=='R' and movie:
            primary=Job(movie,'v8',load(OUT/'audit.json'))
            x,z,ny=node['translation']
            result=measure(primary,ch,np.array([x,-ny,z]),point)
            data['editor']=result
            print({k:v for k,v in result.items() if k!='observations'})
        if clock:
            live=folder(clock)
            record={}
            for group in ('run','slow','run_angles','slow_angles'):
                file=load(live/group/'index.json')
                assert file['motion']==data['animation']
                rows=[]
                for c in file['cuts']:
                    if c['start']>=13 or c['end']<=4.95:continue
                    rows.append(dict(view=c['view'],start=c['start'],end=c['end'],
                                     **compare(ch,[c['start']]+c['clock'])))
                record[group]=rows
            data['rotors'][name]['clock']=record
    if movie:dump(OWNER/'Technical'/'indexing.json',data)


if __name__=='__main__':
    main(*sys.argv[1:])
