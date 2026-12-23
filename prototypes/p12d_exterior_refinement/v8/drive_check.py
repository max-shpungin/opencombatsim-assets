# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify gear door spindle centres and rate continuity from the exported channels."""
import json
import math
import numpy as np
from reader import OUT,V7,MOVE,digest,unpack,Clip,interpolate
from events import DOORS
from inventory import array
from taxi import TURN


def angle(clip,n,t):
    x,y,z,w=interpolate(*clip.channels[n,'rotation'],t,True)
    return math.degrees(2.*math.atan2(math.hypot(x,y,z),abs(w)))


def steps(clip,n,first,last):
    # Use one common 30 fps display grid for both exports. Retain sign.
    a,b=int(30*first),int(30*last)
    seq=np.array([angle(clip,n,i/30) for i in range(a,b+1)])
    delta=np.diff(seq)
    # Ignore float32 clock rounding at an exact stop (under one ten-thousandth of a degree).
    members=np.flatnonzero(abs(delta)>.00010)
    runs=np.split(members,np.where(np.diff(members)>1)[0]+1)
    result=[]
    for run in runs:
        if not len(run):continue
        i,j=run[0],run[-1]+1
        assert np.max(delta[run])*np.min(delta[run])>0
        result.append(dict(start_s=(a+int(i))/30,end_s=(a+int(j))/30,
            start_degrees=float(seq[i]),end_degrees=float(seq[j]),
            pickup_dps=float(delta[i]*30),stop_dps=float(delta[j-1]*30),
            max_step_deg=float(np.max(abs(delta[run]))),
            max_change_dps=float(np.max(abs(np.diff(np.r_[0.,delta[run],0.])))*30)))
    return result


def drives(path):
    doc,raw=unpack(path)
    channels=Clip(path).channels
    obs={n['name']:n for n in doc['nodes']}
    parent={doc['nodes'][j]['name']:n['name'] for n in doc['nodes'] for j in n.get('children',())}
    def vertices(n):
        o=obs[n]
        assert 'matrix' not in o and 'skin' not in o and o.get('scale',[1]*3)==[1]*3
        assert parent[n]=='WingsGearStores'
        if n not in DOORS:
            assert o.get('rotation',[0,0,0,1])==[0,0,0,1]
        assert all(f=='rotation' and n in DOORS for k,f in channels if k==n)
        v=np.vstack([array(doc,raw,p['attributes']['POSITION']) for p in doc['meshes'][o['mesh']]['primitives']])
        return v.astype(float)+o.get('translation',[0.]*3)
    def ring(vertices,centre,radius,count,axis):
        p=vertices-centre
        r=np.linalg.norm(p,axis=1)
        subset=p[(abs(p[:,axis])<1.5e-6)&(abs(r-radius)<1.5e-6)]
        points=np.unique(subset.round(7),axis=0)
        assert len(points)==count,(n,len(points),count,centre)
        residual=np.linalg.norm(points.mean(0))
        lengths=np.linalg.norm(points,axis=1)
        a,b=np.delete(points,axis,axis=1).T
        theta=np.sort(np.arctan2(a,b))
        gaps=np.diff(np.r_[theta,theta[0]+2.*np.pi])
        assert residual<1.e-6 and abs(gaps-2.*np.pi/count).max()<.0005
        return residual,lengths.min()*np.cos(gaps.max()/2.),lengths.max()
    report={}
    for n in DOORS:
        side=n[-1]
        axis=0 if n=='NoseDoor_Aft' else 2
        u=np.eye(3)[axis]
        trunnion=n.startswith('Trunnion')
        scale=.66 if trunnion else 1.
        origin=np.array(obs[n]['translation'])
        name='CuffBearing_'+side if trunnion else 'InboardBearing_'+side
        span=.094 if trunnion else .196
        stations=[origin+u*k*span for k in (-1,1)]
        if n.startswith('Nose'):
            name='NoseBearing'
            stations=([origin+u*k*.089 for k in (-1,1)] if axis==0 else
                        [np.array([origin[0],origin[1],z]) for z in (-4.2435,-3.3895)])
        v,m=vertices(n),vertices(name)
        item=obs[n]
        keys=[item.get('rotation',[0,0,0,1])]+list(channels.get((n,'rotation'),[(),()])[1])
        assert all(np.linalg.norm(np.cross(u,q[:3]))==0. and abs(np.linalg.norm(q)-1.)<1.e-6 for q in keys)
        rows=[]
        for c in stations:
            spindle=[]
            bore=[]
            residual=[]
            for k in (-1,1):
                delta,_,r=ring(v,c+u*k*.027*scale,.005*scale,14,axis)
                spindle.append(r)
                residual.append(delta)
                for f in (.0165,.0255):
                    delta,r,_=ring(m,c+u*k*f*scale,.0058*scale,18,axis)
                    bore.append(r)
                    residual.append(delta)
            # Circumscribe the pin, inscribe the bore. A turn of any angle
            # preserves this radial bound, including between stored keys.
            gap=min(bore)-max(spindle)-.000002
            assert gap>.0004 and max(residual)<.000001
            rows.append(dict(centre_m=c.tolist(),radial_gap_mm=gap*1000,
                        max_centre_residual_um=max(residual)*1.e6))
        report[n]=dict(support=name,rotation_keys=len(keys)-1,stations=rows)
    return report


def main():
    before=V7/'F-5E-1986-Exterior-Motion-v7.glb'
    current=OUT/MOVE
    ground=OUT/TURN
    old,now=Clip(before),Clip(current)
    rate={}
    for n in DOORS:
        pairs={}
        for label,t1,t2 in [('up',15,21),('down',34,40),('service',61,68),
                            ('hiked',75,84),('alternate',85,103),('reset',103,105)]:
            v=steps(now,n,t1,t2)
            if label in ('up','down','hiked'):assert len(v)==(2 if DOORS[n][1] else 1)
            if label=='alternate':assert len(v)==1 and v[0]['end_degrees']>75
            if label=='reset':assert len(v)==int(DOORS[n][1])
            if label=='service':assert len(v)==2*int(n.startswith('MainDoor_Inboard'))
            assert all(max(abs(k['pickup_dps']),abs(k['stop_dps']))<6. for k in v)
            pairs[label]=v
        rate[n]=dict(v7=steps(old,n,15,21)+steps(old,n,34,40),v8=pairs)
    result=dict(before=digest(before),motion=digest(current),turn=digest(ground),
               rate_hz=30,strokes=rate,spindles=drives(current),ground=drives(ground))
    (OUT/'spindles.json').write_text(json.dumps(result,indent=2))
    print('LINKS',sum(len(x['stations']) for x in result['spindles'].values()))
    print(rate['TrunnionDoor_L']['v7'],rate['TrunnionDoor_L']['v8']['up'])


if __name__=='__main__':
    main()
