# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recover installed lengths, closed-body sections and hinge axes from exports."""
import json
import numpy as np
from reader import V7,OUT,MOVE,PARK,digest,unpack
from audit import cloud
from inventory import array
from taxi import TURN

def installed(path):
    d,b=unpack(path)
    parent={i:n for n,p in enumerate(d['nodes']) for i in p.get('children',[])}
    obs={}
    def world(i):
        if i not in obs:
            o=d['nodes'][i]
            assert 'matrix' not in o
            x,y,z,w=o.get('rotation',[0,0,0,1])
            m=np.eye(4)
            m[:3,:3]=[[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                       [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                       [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]]
            m[:3,:3]*=o.get('scale',[1]*3)
            m[:3,3]=o.get('translation',[0]*3)
            obs[i]=world(parent[i])@m if i in parent else m
        return obs[i]
    vertices={}
    centres={}
    for i,n in enumerate(d['nodes']):
        name=n['name']
        m=world(i)
        if name.startswith('Wheel_'):centres[name]=m[:3,3]
        if 'mesh' not in n:continue
        p=np.vstack([array(d,b,k['attributes']['POSITION']) for k in d['meshes'][n['mesh']]['primitives']])
        vertices[name]=p@m[:3,:3].T+m[:3,3]
    all_points=np.vstack(list(vertices.values()))
    lo,hi=all_points.min(0),all_points.max(0)
    by=[(min(vertices,key=lambda n:vertices[n][:,j].min()),
         max(vertices,key=lambda n:vertices[n][:,j].max())) for j in range(3)]
    star=centres['Wheel_Main_R']
    port=centres['Wheel_Main_L']
    forward=centres['Wheel_Nose']
    return dict(sha256=digest(path),minimum_m=lo.tolist(),maximum_m=hi.tolist(),
             bounding_nodes=by,extent_m=(hi-lo).tolist(),axles_m={k:v.tolist() for k,v in centres.items()},
             track_m=star[0]-port[0],wheelbase_m=.5*(star[2]+port[2])-forward[2],
             tailplane_m=np.ptp(np.r_[vertices['Stabilator_L'][:,0],vertices['Stabilator_R'][:,0]]))


def compare(now):
    earlier=V7/'F-5E-1986-Whole-Aircraft-v7.glb'
    v,f=unpack(earlier)
    d,b=unpack(now)
    fixed={}
    for name,slot,target in [('Airframe','Boot','Radome_Laminate'),
         *[(tag+'_'+s,m,m) for s in 'LR' for tag,m in
          [('Stabilator','Weathered alloy'),('LeadingEdgeFlap','Wing'),('GunGasDeflector','Weathered alloy')]]]:
        prior=cloud(v,f,name,slot)
        current=cloud(d,b,name,target)
        assert np.array_equal(prior,current),name
        fixed[name]=len(current)
    roots={}
    for side in 'LR':
        name='WingBox_'+side
        a=cloud(v,f,name,'Wing')
        c=cloud(d,b,name,'Wing')
        absent=np.array(sorted(set(map(tuple,a))-set(map(tuple,c))))
        change=np.array(sorted(set(map(tuple,c))-set(map(tuple,a))))
        assert len(absent)==len(change)==16
        points=np.vstack((absent,change)).astype(float)
        diff=np.linalg.norm(absent[:,None,:]-change[None,:,:],axis=2)
        # Confirm one-to-one nearest match at the local inlet fairing.
        assert len(set(diff.argmin(1)))==len(absent) and diff.min(1).max()<.0045
        assert np.max(abs(points[:,0]))<.87
        roots[side]=dict(shared=len(a)-len(absent),changed=len(absent),
            station_limits_m=(np.array([points[:,2].min(),points[:,2].max()])+7.3405).tolist(),
            max_shift_m=float(diff.min(1).max()))
    boot=cloud(d,b,'Airframe','Radome_Laminate').astype(float)
    stations=[dict(from_apex_mm=float((z-boot[:,2].min())*1000),
             from_probe_mm=float((z+7.3405)*1000),
             width_height_mm=(np.ptp(boot[boot[:,2]==z,:2],axis=0)*1000).tolist())
             for z in np.unique(boot[:,2])]
    return dict(before=digest(earlier),current=digest(now),equal_local_positions=fixed,
                fillet=roots,radome=stations)


def main():
    # The earlier motion derivative separates the wheel hubs into individual
    # nodes. Use the default transforms in both files, before playing either.
    result={'unit':'metre','axes':['right','up','aft'],
       'v7':installed(V7/'F-5E-1986-Exterior-Motion-v7.glb'),'shapes':compare(OUT/PARK)}
    for name in (PARK,MOVE,TURN):
        item=result[name]=installed(OUT/name)
        for key in ('extent_m','wheelbase_m','track_m','tailplane_m'):
            assert np.max(abs(np.array(item[key])-result['v7'][key]))<1.e-6
        for k,x in item['axles_m'].items():
            assert np.linalg.norm(np.array(x)-result['v7']['axles_m'][k])<1.e-6
    (OUT/'sections.json').write_text(json.dumps(result,indent=2))
    print(result[PARK]['extent_m'],result['shapes']['fillet'])


if __name__=='__main__':
    main()
