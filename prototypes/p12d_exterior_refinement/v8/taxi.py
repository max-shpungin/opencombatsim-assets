# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Separate level-apron steering pass for the exterior inspection source.

RFU metres. Prescribe tyre rolling kinematics at the centres of the contact
patches. Neither lateral slip, sidewall torsion nor suspension loads are solved.
"""
from math import sin,cos,tan,atan2,hypot,radians,degrees,pi,dist
from reader import OUT,PARK,MOVE,Clip,save,unpack,digest
from events import FPS,pulse
import struct
import json

TURN='F-5E-1986-Ground-Turn-v8.glb'
SPAN=5.156
HALF_TRACK=1.905
MAIN_Y=-2.0595
DURATION=16
PITCH=1/FPS
TREAD={'Nose':.205,'Main_L':.29,'Main_R':.29}


def command(t):
    return radians(21.5*pulse(t,1.83,4.2,7.45,9.38)-15.5*pulse(t,9.38,10.84,12.1,14.07))


def run():
    x,y,h=0.,MAIN_Y,0.
    front=left=right=road=0.
    for i in range(DURATION*FPS+1):
        t=i*PITCH
        if i:
            w=t-.5*PITCH
            ds=1.875*pulse(w,.42,2.36,13.62,15.65)*PITCH
            steer=command(w)
            dh=ds*tan(steer)/SPAN
            x-=ds*sin(h+dh*.5)
            y+=ds*cos(h+dh*.5)
            h+=dh
            road+=ds
            front+=ds/cos(steer)
            left+=ds-HALF_TRACK*dh
            right+=ds+HALF_TRACK*dh
        yield dict(t=t,heading=h,steering=command(t),main=(x,y),road=road,
                   root=(x+MAIN_Y*sin(h),y-MAIN_Y*cos(h)),Nose=front,Main_L=left,Main_R=right)


def build():
    # Start from the actual stationary derivative, including its tyre rest shapes.
    asset=OUT/PARK
    doc,chunk=unpack(asset)
    assert not doc.get('animations')
    data=bytearray(chunk)
    index={n['name']:i for i,n in enumerate(doc['nodes'])}
    for label,x,y in [('Nose',0.,MAIN_Y+SPAN),('Main_L',-HALF_TRACK,MAIN_Y),('Main_R',HALF_TRACK,MAIN_Y)]:
        a=doc['nodes'][index['LandingGear_'+label]]['translation']
        b=doc['nodes'][index['Wheel_'+label]]['translation']
        assert dist(tuple(m+n for m,n in zip(a,b)),(x,TREAD[label],-y))<.000001
    clip=dict(name='F-5E 49 | loaded ground turn v8',samplers=[],channels=[])
    doc['animations']=[clip]
    path=list(run())
    def values(rows):
        width=len(rows[0])
        start=len(data)
        for row in rows:
            data.extend(struct.pack('<'+'f'*width,*row))
        a=dict(componentType=5126,count=len(rows),type={1:'SCALAR',3:'VEC3',4:'VEC4'}[width],
            bufferView=len(doc['bufferViews']),min=list(map(min,zip(*rows))),max=list(map(max,zip(*rows))))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=start,byteLength=len(data)-start))
        doc['accessors'].append(a)
        return len(doc['accessors'])-1
    clock=values([(k['t'],) for k in path])
    def channel(node,key,rows):
        clip['channels'].append(dict(target=dict(node=index[node],path=key),sampler=len(clip['samplers'])))
        clip['samplers'].append(dict(input=clock,output=values(rows),interpolation='LINEAR'))
    yaw=lambda a:(0.,sin(a/2),0.,cos(a/2))
    axle=lambda a:(sin(a/2),0.,0.,cos(a/2))
    channel('F5E_1986','translation',[(t['root'][0],0.,-t['root'][1]) for t in path])
    channel('F5E_1986','rotation',[yaw(t['heading']) for t in path])
    channel('NoseSlider','rotation',[yaw(t['steering']) for t in path])
    for n,r in TREAD.items():
        channel('Wheel_'+n,'rotation',[axle(-t[n]/r) for t in path])
    for side in 'LR':
        channel('Light_Landing_'+side,'rotation',[axle(radians(73.))]*len(path))
    save(doc,data,OUT/TURN)
    report=check(path)
    (OUT/'path.json').write_text(json.dumps(path,indent=1))
    (OUT/'taxi.json').write_text(json.dumps(report,indent=2))
    print(report)


def check(path):
    # Reconstruct the three axle tracks from decoded channels, including
    # mid-key poses. Compare the rolling rate and heading with those tracks.
    c=Clip(OUT/TURN)
    assert c.end==DURATION
    previous={}
    lateral=travel=0.
    lengths=dict.fromkeys(TREAD,0.)
    max_yaw=0.
    for i in range(DURATION*FPS*2+1):
        v=c.pose(i*PITCH/2.)
        x,_,z=v['F5E_1986','translation']
        def angle(name):
            q=v[name,'rotation']
            return 2*atan2(q[1],q[3])
        h=angle('F5E_1986')
        s=angle('NoseSlider')
        max_yaw=max(max_yaw,h)
        for n,offset in [('Main_L',-HALF_TRACK),('Main_R',HALF_TRACK),('Nose',0.)]:
            f=MAIN_Y+(SPAN if n=='Nose' else 0.)
            pos=(x+offset*cos(h)-f*sin(h),-z+offset*sin(h)+f*cos(h))
            a=h+(s if n=='Nose' else 0.)
            q=v['Wheel_'+n,'rotation']
            if i:
                p,b,r=previous[n]
                dx,dy=pos[0]-p[0],pos[1]-p[1]
                w=.5*(b+a)
                lateral=max(lateral,abs(dx*cos(w)+dy*sin(w)))
                distance=-2*TREAD[n]*atan2(q[0]*r[3]-q[3]*r[0],q[0]*r[0]+q[3]*r[3])
                travel=max(travel,abs(distance-(-dx*sin(w)+dy*cos(w))))
                lengths[n]+=distance
            previous[n]=(pos,a,q)
    assert lateral<.000035 and travel<.000035,(travel,lateral)
    assert max(abs(lengths[n]-path[-1][n]) for n in lengths)<.00003
    return dict(source=digest(OUT/'F5E.glb'),parked=digest(OUT/PARK),sha256=digest(OUT/TURN),
                duration=DURATION,fps=FPS,samples=i+1,wheelbase=SPAN,track=2*HALF_TRACK,
                centre_distance_m=path[-1]['road'],path_m=lengths,
                peak_heading_deg=degrees(max_yaw),final_heading_deg=degrees(path[-1]['heading']),
                max_lateral_per_step_m=lateral,max_longitudinal_per_step_m=travel)


if __name__=='__main__':
    build()
