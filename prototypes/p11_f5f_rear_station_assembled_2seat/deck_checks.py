"""Post-export checks for deck assembly, plate clocks and seated hardware.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
from pathlib import Path
from math import cos, sin, radians
import sys
import numpy as np


def surface(tri):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(tri.reshape(-1,3).tolist(),
        np.arange(tri.size//3).reshape(-1,3).tolist(),all_triangles=True)


def rake(degrees):
    """Independent expected rack-to-glTF rotation at the drawing datum."""
    a=radians(-degrees)
    return np.array([[1.,0.,0.],[0.,cos(a),-sin(a)],[0.,sin(a),cos(a)]])


def installed(model,observed=None):
    """Measure the real glTF vertices in mm, keyed to generated chart
    corners. Yaw, density and rating of each chart are assessed separately
    from its cap and locknut. No renderer-side orientation shortcuts.
    """
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/blender'))
    try:
        from f5e_cockpit import breaker_bank as board
    finally:
        sys.path.pop(0)
    names=('Pilot_Panels','Instructor_Panels')
    brass=[p for p in model.parts if p.material=='F-2 hardware' and p.node in names]
    assert len(brass)==2
    uv=np.concatenate([p.uv*2048 for p in brass])
    xyz=np.concatenate([p.xyz for p in brass])

    def tile(key):
        x,y,w,h,d=board.finish.TILES[key]
        center=np.array([x+8+w*.5,y+8+h*.5])
        delta=uv-center
        ix=np.max(abs(delta)-np.array([w*.5,h*.5]),axis=1)<.1
        return xyz[ix],(delta[ix]/d)*[1,-1]
    data=tile('breaker')[0]
    ratings={r:tile('amp_'+str(i)) for i,r in enumerate(board.RATINGS)}
    actual=Counter()
    placements={
        'port_dc':  ([-355,-510.4,215.125], [0,0,-1],[-1,0,0],22,0),
        'star_ac':  ([355,-510.4,226.9375], [0,0,1],[1,0,0],9,6),
        'aft_port': ([-355,-380.4,1600.7875], [0,0,-1],[-1,0,0],28,2),
        'aft_star': ([355,-380.4,1626.575], [0,0,1],[1,0,0],22,8),
        'service_bus':([284,-82,1669], [1,0,0],[0,0,-1],17,2),
        'pedestal': ([0,-699.996,-608.889], [1,0,0],
                      [0,sin(radians(76)),-cos(radians(76))],12,0)}
    align={}
    for name,(datum,u,v,count,empty) in placements.items():
        t=board.pedestal() if name=='pedestal' else board.chart(name)
        assert len(t.caps)==count and len(t.blanks)==empty
        axis=np.array([u,v,np.cross(u,v)])
        if name in ('star_ac','aft_star'):
            ref=np.array([0.,-515.,0.])
            if name=='aft_star':
                ref+=[0,130.,1430.]
            datum=ref+rake(8.5)@(datum-ref)
            axis=axis@rake(8.5).T
        if name!='pedestal':
            corners,xy=tile(name)
            assert len(corners)==4,name
            error=np.linalg.norm(corners-(datum+xy@axis[:2]),axis=1)
            assert max(error)<.003,(name,error)
        for x,y,rating in t.caps:
            center=datum+np.array([x,y,0])@axis
            actual[rating]+=1
            # Circumscribed witness radii. The hexagon touches its real
            # face at six points, round moulding at ten sectors above it.
            local=(data-center)@axis.T
            ring=local[np.linalg.norm(local[:,:2],axis=1)<8]
            for p,r,n in ((-.048,7.72,6),(2.42,5.19,10),(7.55,4.65,10)):
                rim=ring[abs(ring[:,2]-p)<.002,:2]
                radii=np.linalg.norm(rim,axis=1)
                assert len(rim)>=n and np.max(abs(radii-r))<.002,(name,center,p,rim)
            points,art=ratings[rating]
            local=(points-center)@axis.T
            i=np.linalg.norm(local[:,:2],axis=1)<5
            assert i.sum()==10 and max(abs(local[i,2]-7.55))<.002,(name,center)
            expected=local[i,:2]
            if name=='pedestal' or (name=='port_dc' and x>0):
                expected=expected[:,::-1]*[1,-1]
            error=np.max(abs(art[i]-expected))
            assert error<.004,(name,rating,error)
        for x,y in t.blanks:
            p=datum+np.array([x,y,0])@axis
            assert np.linalg.norm(data-p,axis=1).min()>10.,(name,x,y)
        align[name]=[count,empty]
    assert sum(len(v[0]) for v in ratings.values())==1100
    assert actual=={'1':7,'1-1/2':2,'1/2':4,'10':3,'15':1,'3':1,'5':55,'7-1/2':37}
    points,art=tile('aj5')
    apex=points[np.linalg.norm(art,axis=1)<.005]
    distances=np.linalg.norm(apex[:,None]-apex[None,:],axis=2)
    distances[np.diag_indices_from(distances)]=1e6
    assert distances.min()>10.55,distances.min()
    studs=[]
    normals=[]
    sections=Counter()
    for x,y,z in apex:
        if min(abs(abs(x)-u) for u in (286.7375,423.2625))>.015:
            continue
        row=1 if z>655 else 0
        world=np.array((x,y,z))
        local=world-np.array([0.,130.*row,1430.*row])
        turn=np.eye(3)
        if x>0:
            turn=rake(8.5)
            datum=np.array([0.,-515.,0.])
            section='right'
        elif local[2]<-275.7:
            turn=rake(15.25)
            datum=np.array([0.,-510.4,-275.7])
            section='box'
        else:
            datum=np.zeros(3)
            section='port'
        ref=(local-datum)@turn+datum
        if abs(-509.25-ref[1])>.002:
            continue
        pitch=(532.875+ref[2])/9.525-.5
        assert abs(pitch-round(pitch))<.0002,(world,ref,pitch)
        studs.append(world)
        normals.append(turn)
        sections[section+str(row)]+=1
    deck=np.array(studs)
    assert len(deck)>=124 and min(sections.values())>=6 and len(sections)==6,sections
    gaps=np.linalg.norm(deck[:,None]-deck[None,:],axis=2)
    gaps[np.diag_indices_from(gaps)]=1e6
    assert gaps.min()>28.57
    # Reconstruct the fitted normals in glTF and test the complete
    # crown, including the raised fore and aft ends of the two rails.
    xyz_fixed=np.concatenate([q.xyz[q.faces] for q in model.parts if q.node in names])
    eye=surface(xyz_fixed)
    widths=[]
    for p,turn in zip(deck,normals):
        for i in range(11):
            a=i*np.pi/5
            r=3.29 if i else 0
            org=p+turn@[r*cos(a),-1.09,r*sin(a)]
            d=eye.ray_cast(org,-turn[:,1],1.1)[3]
            assert d is not None and d<.53,(p,i,d)
            widths.append(d)
    return dict(aj5=len(apex),deck_aj5=len(deck),stud_rays=len(widths),sections=sections,
                deck_pitch_min_mm=round(float(gaps.min()),3),
                head_gap_min_mm=round(float(distances.min()-9.5),3),
                breakers=align,amps=dict(sorted(actual.items())),
                service=service(model,observed))


def service(model,measured):
    """The shelf sketch is oriented for preflight from the rear edge.
    Upper position means forward. Test every printed position from the
    model transforms or the reviewer's measured absolute transforms.
    """
    stations={
        'rear_missile_select_sw':('AIM-9B,AIM-9J,AIM-9E',.5),
        'rear_iff_ant_test_sw':('AFT,BOTH,FWD',.5),
        'rear_aux_inlet_test_sw':('GND TEST,FLIGHT',1.),
        'rear_att_hdg_power_sw':('OFF,ON',1.)}
    result={}
    for n in model.nodes:
        e=n.get('extras',{})
        key=e.get('ocs_control_id')
        if key not in stations:
            continue
        assert e['ocs_seat_id']==1 and e['ocs_axis']=='x'
        assert (e['ocs_legend'],e['ocs_rest'])==stations[key]
        stops=np.fromstring(e['ocs_detents'],sep=',')
        frame=model.transforms[n['name']]
        assert abs(frame[2,3]-1.690)<.0001
        if measured:
            info=measured[key]
            assert np.allclose(info['values'],stops)
            axes=np.array([np.reshape(m,(4,4)).T[:3,1] for m in info['frames']])
            assert np.allclose(axes[:,0],0,atol=.0001)
            assert (axes[:,1]>.95).all()
            angles=np.rad2deg(np.arctan2(axes[:,2],axes[:,1]))
        else:
            angles=e['ocs_direction']*e['ocs_range_deg']*(stops-.5)
        assert np.allclose(angles,(stops-.5)*34.,atol=.001),(key,angles)
        result[key]=dict(legend=e['ocs_legend'],angles=angles.round(5).tolist())
    assert result.keys()==stations.keys()
    return result
