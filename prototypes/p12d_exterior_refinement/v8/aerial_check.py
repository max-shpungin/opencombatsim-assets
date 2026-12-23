# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Bound the two doors for every interpolated angle using glTF local coordinates."""
import json
import numpy as np
from reader import OUT, V7, PARK, MOVE, unpack, digest, Clip
from inventory import array
from taxi import TURN

BLADES=('Blade_Aerial','Blade_Aerial_001')
DOORS=('NoseDoor_Forward','NoseDoor_Aft')
DATUM=7.3405


def bounds(path,old=False):
    d,b=unpack(path)
    obs={o['name']:o for o in d['nodes']}
    parents={d['nodes'][j]['name']:o['name'] for o in d['nodes'] for j in o.get('children',())}
    channels=Clip(path).channels if 'animations' in d else {}
    root='F5E_1986'
    def rigid(name):
        o=obs[name]
        assert 'matrix' not in o and o.get('scale',[1]*3)==[1]*3
        for (n,k) in channels:
            if n==name:
                assert k=='rotation' and n in DOORS
        if name not in DOORS:
            assert o.get('rotation',[0,0,0,1])==[0,0,0,1] and o.get('translation',[0]*3)==[0]*3

    def vertices(name):
        rigid(name)
        o=obs[name]
        mesh=d['meshes'][o['mesh']]
        assert not o.get('children') and 'skin' not in o and 'weights' not in mesh
        assert all('targets' not in p for p in mesh['primitives'])
        return np.concatenate([array(d,b,p['attributes']['POSITION']) for p in mesh['primitives']]).astype(float)

    if not old:
        assert [n for n,o in obs.items() if o.get('extras',{}).get('root_up')==-1 and n.startswith('Blade_Aerial')]==list(BLADES)
        for top,kids in [('TigerII',BLADES),('WingsGearStores',DOORS)]:
            assert parents[top]==root and all(parents[k]==top for k in kids)
            rigid(top)
        assert not parents.get(root) and obs[root].get('scale',[1]*3)==[1]*3
        assert 'matrix' not in obs[root] and (root,'scale') not in channels
    blades={}
    for name in BLADES:
        v=vertices(name)
        assert obs[name]['extras']['root_up']==-1
        blades[name]=dict(centre_x_m=float((v[:,0].max()+v[:,0].min())/2),
            from_tip_m=[float(DATUM+v[:,2].min()),float(DATUM+v[:,2].max())],
            depth_with_base_m=float(np.ptp(v[:,1])))
        if not old:
            label,at,width=('TACAN',2.202,.059) if name==BLADES[0] else ('UHF/IFF',2.752,.070)
            item=blades[name]
            tag=obs[name]['extras']
            assert tag['aerial']==label and tag['offset_m']==0. and tag['station_m']==at
            assert abs(.5*sum(item['from_tip_m'])-at)<.000001
            item.update(system=label,station_m=at,footprint_width_m=float(np.ptp(v[:,0])))
            assert abs(item['footprint_width_m']-width)<.0005
    result=dict(sha256=digest(path),blades=blades)
    if old:return result
    # There is no relative translation between assemblies. The z support
    # of the forward leaf is invariant under rotation about its hinge.
    # For the aft leaf, the y-z radius covers an entire revolution. Both
    # are bounds of the complete indexed mesh, including mount hardware.
    limits={}
    for name,axis in zip(DOORS,(2,0)):
        v=vertices(name)
        o=obs[name]
        rows=[o.get('rotation',[0,0,0,1])]+list(channels.get((name,'rotation'),([],[]))[1])
        mask=[i for i in range(3) if i!=axis]
        assert all(q[mask[0]]==q[mask[1]]==0. and abs(np.linalg.norm(q)-1.)<1.e-6 for q in rows)
        z=float(v[:,2].min()) if axis==2 else -float(np.linalg.norm(v[:,1:],axis=1).max())
        limits[name]=dict(from_tip_lower_bound_m=DATUM+o['translation'][2]+z,
                          rotation_keys=len(rows)-1,axis='Z' if axis==2 else 'X')
    gaps={name:{key:row['from_tip_lower_bound_m']-blade['from_tip_m'][1]
                for key,row in limits.items()} for name,blade in blades.items()}
    assert all(abs(blades[n]['centre_x_m'])<.00001 and min(gaps[n].values())>tol
               for n,tol in zip(BLADES,(.6584,.0989)))
    result.update(doors=limits,longitudinal_lower_bounds_m=gaps)
    return result


def main():
    data={p.name:bounds(p) for p in [OUT/'F5E.glb',OUT/PARK,OUT/MOVE,OUT/TURN]}
    for name in ('rolling','turn_clearance'):
        report=json.loads((OUT/(name+'.json')).read_bytes())
        item=data[MOVE if name=='rolling' else TURN]
        assert report['animated']==item['sha256']
        for n,r in item['longitudinal_lower_bounds_m'].items():
            assert abs(min(r.values())-report['antenna_separation_m'][n])<.000001
    data['v7']=bounds(V7/'F-5E-1986-Whole-Aircraft-v7.glb',True)
    (OUT/'aerial_bounds.json').write_text(json.dumps(data,indent=2))
    print(data[MOVE]['longitudinal_lower_bounds_m'])


if __name__=='__main__':
    main()
