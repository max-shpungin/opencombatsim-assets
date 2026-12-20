"""Measured MS25224 journals and MIL-DTL-3950 detent carriages, millimetres.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import numpy as np

from trim_checks import Rig,bvh,clearance,turn,intersecting


def feedback(rig,key,base,position):
    """Return every independent shaft measurement in its neutral local frame."""
    if rig.observed is None:
        return {}
    samples={}
    marked=rig.observed[key]
    for value,f in zip(marked['values'],marked['frames'],strict=True):
        local=np.linalg.inv(base)@np.reshape(f,(4,4)).T
        local[:3,3]*=1000
        error=abs(local-position(value))
        assert error[:3,:3].max()<1.e-5 and error[:3,3].max()<.001,(key,value,local)
        samples[value]=local
    assert 0. in samples and 1. in samples,key
    return samples


def fitted(rig,key,limits):
    base=rig.m.transforms[rig.name[key]]
    o=1000*base[:3,3]
    radius=np.array(limits)
    station='Instructor' if rig.extras[key]['ocs_seat_id'] else 'Pilot'
    rest=rig.m.tri[rig.tags==station+'_Panels']
    fixed=rest[intersecting(rest,o-radius,o+radius)]
    def local(data):
        return (data-o)@base[:3,:3]
    return base,local(fixed),local(rig.xyz(key))


def moved(data,t):
    return data@t[:3,:3].T+t[:3,3]


def journal(rig,key):
    """Sweep the actual folded skin through both constrained journals.
    Look inside the 2 mm pin at four axial cuts (two per cheek).
    """
    base,mount,piece=fitted(rig,key,(14,51,51))
    ctrl=rig.extras[key]
    assert ctrl['ocs_axis']=='x' and ctrl['ocs_range_deg']==-105.
    def target(value):
        return turn(0,-105*value)
    measured=feedback(rig,key,base,target)
    ring=np.unique(np.round(abs(piece[:,:,0]).ravel(),3))
    assert ring[-1]==8.7 and 7.1 in ring,(key,ring)
    pin=bvh(mount)
    # Check the actual end of the pin on each fixed ear, then probe
    # the floor directly under all four corners and the central web.
    seated=[]
    for side in (-1,1):
        cap=pin.ray_cast((side*11.52,.031,-.027),(-side,0,0),.8)[0]
        assert cap and 11.17<abs(cap.x)<11.184,(key,cap)
        for x in (8.891,10.,11.08):
            for z in (-2.629,.031,2.629):
                hit=pin.ray_cast((x*side,-4.24,z),(0,-1,0),.65)[0]
                assert hit and abs(hit.y+4.76)<.001,(key,x,z,hit)
                seated.append(hit.y)
    points=[np.array([i,0.,0.]) for i in (-8.57,-7.24,7.24,8.57)]
    values=np.union1d(np.linspace(0,1,106),list(measured))
    gaps=[]
    for v in values:
        angle=measured.get(v,target(v))
        cover=bvh(moved(piece,angle))
        # No hinge exclusion here. Both physical journals must clear.
        pairs=pin.overlap(cover)
        assert not pairs,(key,v,pairs[:3])
        gaps.extend(clearance(pin,cover,points,0,0.))
    assert min(gaps)>.185 and max(gaps)<.37,(key,min(gaps),max(gaps))
    row=dict(positions=len(values),measured=len(measured),wall_mm=1.6,
             ear_beds=len(seated),peened_heads=2,plate_recess_mm=.56,
             radial_samples=len(values)*len(points)*48,
             min_gap_mm=min(gaps),max_gap_mm=max(gaps))
    if 'fuel_shutoff' in key:
        name=key.removesuffix('_guard')+'_sw'
        data=rig.extras[name]
        assert (data['ocs_axis'],data['ocs_legend'],data['ocs_rest'])==('x','CLOSED,OPEN',1.)
        assert data['ocs_direction']==-1 and data['ocs_range_deg']==34.
        def bat_angle(value):
            return turn(0,17.-34.*value)
        home=rig.m.transforms[rig.name[name]]
        poses=feedback(rig,name,home,bat_angle)
        heights=[]
        for v in (0.,1.):
            t=home@poses.get(v,bat_angle(v))
            heights.append(float(t[1,1]*17.5))
        assert heights[0]<-5. and heights[1]>5.,(name,heights)
        row.update(bat=name,bat_measured=len(poses),
                   closed_tip_height_mm=heights[0],open_tip_height_mm=heights[1])
    return row


def detent(rig,key):
    """Combine pull and swivel continuously. Each switch keeps its own joint."""
    e=rig.extras[key]
    pull=e['ocs_coaxial']
    assert e['ocs_unlock_mm']==2.4 and rig.extras[pull]['ocs_travel_mm']==2.5
    assert rig.parent[rig.name[key]]==rig.name[pull]
    base,mount,plunger=fitted(rig,pull,(19,19,32))
    home=rig.m.transforms[rig.name[key]]
    assert np.allclose(base,home,atol=1.e-6),(key,base,home)
    shell=(rig.xyz(key)-1000*home[:3,3])@home[:3,:3]
    nut=bvh(mount)
    rod=bvh(plunger)
    assert e['ocs_axis']=='x' and e['ocs_range_deg']==34.
    direction=-1 if key=='select_jett_sw' else 1
    assert e['ocs_direction']==direction
    def slide(v):
        pose=np.eye(4)
        pose[1,3]=v*2.5
        return pose
    def swing(v):
        return turn(0,(34.*v-17.)*direction)
    pulls=feedback(rig,pull,base,slide)
    raised=feedback(rig,key,home,lambda v:slide(1.)@swing(v))
    shifts=np.union1d(np.linspace(0,1,26),list(pulls))
    stops=np.union1d(np.linspace(0,1,35),list(raised))
    tested=[]
    reaches=[]
    # Check the head against the inside of the hollow stem and the
    # bottom of each cap against the locking cup. The cup is fixed.
    for v in stops:
        tilt=swing(v)
        if v in raised:
            tilt=np.linalg.inv(slide(1.))@raised[v]
        arm=moved(shell,tilt)
        contact=rod.overlap(bvh(arm))
        assert not contact,(key,v,contact[:4])
        extends=plunger.reshape(-1,3)@tilt[:3,:3]
        reaches.append(float(extends[:,1].max()-shell[:,:,1].min()))
        for d in shifts:
            shift=pulls.get(d,slide(d))
            pairs=nut.overlap(bvh(moved(arm,shift)))
            assert not pairs,(key,float(v),float(d),pairs[:4])
            tested.append((d,v))
    gaps=[]
    support=[]
    for d in shifts:
        shaft=moved(plunger,pulls.get(d,slide(d)))
        disk=bvh(shaft)
        assert not nut.overlap(disk),(pull,d)
        low=shaft[:,:,1].min()
        # Identify the end of the guide by its 2.82 mm diameter, then
        # section the actual bore through two places inside the overlap.
        p=mount.reshape(-1,3)
        rim=p[abs(np.hypot(p[:,0],p[:,2])-1.41)<.003,1]
        assert len(rim)>=20 and -.865<rim.max()<-.855
        support.append(float(rim.max()-low))
        points=[np.array([0.,z,0.]) for z in (low+.05,rim.max()-.05)]
        gaps.extend(clearance(disk,nut,points,1,0.))
    assert min(reaches)>.96 and min(support)>.798,(key,min(reaches),min(support))
    assert .19<min(gaps)<max(gaps)<.4,(key,min(gaps),max(gaps))
    return {key:dict(poses=len(tested),measured=len(raised),
                     engagement_mm=min(reaches),clearance_poses=len(stops)),
            pull:dict(poses=len(shifts),measured=len(pulls),min_gap_mm=min(gaps),
                      max_gap_mm=max(gaps),engagement_mm=min(support),
                      radial_samples=len(shifts)*96)}


def verify_switches(model,observed=None):
    rig=Rig(model,observed)
    result={}
    for key,e in rig.extras.items():
        if e['ocs_control_kind']=='guard' and 'preset_chart' not in key:
            result[key]=journal(rig,key)
    assert len(result)==9
    for key in ('fuel_auto_balance_sw','select_jett_sw'):
        result.update(detent(rig,key))
    result.update(regulators(model,observed))
    result.update(toggles(rig))
    return result

def regulators(model,observed=None):
    """Probe the drum and the wall of each through-slot on both sides.

    Six lines per stop pass through the actual controller below the
    engraved face. At each end of travel the drum remains between the
    cheeks. Check actual packet matrices against the printed direction.
    """
    rig=Rig(model,observed)
    result={}
    for key,meta in rig.extras.items():
        name=key.removeprefix('rear_')
        if not name.startswith('oxygen_') or not name.endswith('_lever'):continue
        role=name.split('_')[1]
        labels=dict(supply='OFF,ON',diluter='NORMAL OXYGEN,100% OXYGEN',
                    emergency='EMERGENCY,NORMAL,TEST MASK')[role]
        assert meta['ocs_legend']==labels
        reach,span=dict(emergency=(28.3,44.),supply=(29.4,-36.),diluter=(30.2,-36.))[role]
        base,mount,blade=fitted(rig,key,(15,36,26))
        seat=bvh(mount)
        points=blade.reshape(-1,3)
        crown=points[points[:,1]>reach-.003]
        assert len(crown)>=4,(key,crown)
        point=np.array([0.,reach,0.])
        assert np.min(crown[:,2])<0<np.max(crown[:,2])
        assert abs(meta['ocs_range_deg'])==abs(span)
        signs=feedback(rig,key,base,lambda u:turn(0,(u-.5)*span))
        values=np.union1d(np.linspace(0,1,1+int(abs(span))),list(signs))
        gaps=[]
        depths=[]
        stops={}
        for u in values:
            t=signs.get(u,turn(0,(u-.5)*span))
            moving=moved(blade,t)
            wheel=bvh(moving)
            hits=wheel.overlap(seat)
            assert not hits,(key,u,hits[:5])
            depths.append(float(4.15-moving[:,:,1].min()))
            for h in (1.37,3.68):
                for x in (-1.,1.):
                    for z in (-2.13,.02,2.13):
                        dist=[tree.ray_cast((0,h,z),(x,0.,0.),6.)[-1] for tree in (wheel,seat)]
                        assert None not in dist,(key,u,x,h,z,dist)
                        gaps.append(dist[1]-dist[0])
            if u in (0.,.5,1.) and (role=='emergency' or u!=.5):
                # Positive panel Y is forward, negative glTF Z.
                endpoint=t[:3,:3]@point
                label=labels.split(',')[round(u*(2 if role=='emergency' else 1))]
                stops[label]=float(-endpoint[2])
        lo,hi=min(gaps),max(gaps)
        assert min(depths)>4. and .045<lo<hi<.055,(key,min(depths),lo,hi)
        for word,d in stops.items():
            if word=='NORMAL':assert abs(d)<.001
            elif word in ('EMERGENCY','100% OXYGEN','ON'):assert d>9.,(key,d)
            else:assert d<-9.,(key,d)
        result[key]=dict(poses=len(values),measured=len(signs),radial_pairs=len(gaps),
                         clearance_mm=lo,depth_mm=min(depths),forward_tip_mm=stops)
    assert len(result)==6
    return result


def toggles(rig):
    """Check both slotted gates and every plain MIL-DTL-3950 centre.

    Each bat emerges through a 5.36 mm octagonal seal below the rolled
    lip. Two sets of radial sections resolve the sloping contact land.
    The 1.4 mm shank remains below that seal even on the diagonal gate.
    """
    result={}
    for key,e in rig.extras.items():
        base_key=key.removeprefix('rear_').removeprefix('front_')
        if not e['ocs_control_kind'].startswith('toggle_') or e.get('ocs_range_deg')!=34:
            continue
        if e.get('ocs_alias_of') or e.get('ocs_coaxial') or e.get('ocs_branch_of'):
            continue
        if base_key in ('seat_adjust','altimeter_mode_sw','panel_bit_test_sw'):
            continue
        branch=e.get('ocs_branch_id')
        base,mount,rod=fitted(rig,branch or key,(12,12,12))
        raw=rod.reshape(-1,3)
        root=raw[raw[:,1]<-1.395]
        assert len(root)>=8 and abs(root[:,1]+1.4).max()<.001,key
        if branch:
            def numbers(name):
                return [float(t) for t in e[name].split(',')]
            lateral=rig.extras[branch]['ocs_range_deg']
            gate={s:(a,(.5-b)*lateral) for s,a,b in zip(
                numbers('ocs_stops'),numbers('ocs_gate_deg'),numbers('ocs_branch_stops'),strict=True)}
            def desired(v):
                a,b=gate[v]
                return turn(0,a)@turn(2,b)
            measured=feedback(rig,key,base,desired)
            path=[turn(0,a*u)@turn(2,b*u) for a,b in gate.values() for u in np.linspace(
                  0.,1.,1+max(1,int(abs(a)),int(abs(b))))]
            if measured:
                row=rig.observed[branch]
                reverse=[np.linalg.inv(base)@np.reshape(f,(4,4)).T for f in row['frames']]
                assert len(reverse)==3
                for m in reverse:
                    assert min(np.max(abs(m-desired(v))) for v in gate)<.000002,branch
                    m[:3,3]*=1000.
                path.extend(reverse)
        else:
            side=e['ocs_axis']=='y'
            assert side or e['ocs_axis']=='x'
            sign=-1 if side or e['ocs_control_kind']=='toggle_2pos' else 1
            if not side:sign=e.get('ocs_direction',sign)
            def desired(v):
                return turn(2 if side else 0,34.*sign*(v-.5))
            measured=feedback(rig,key,base,desired)
            path=[desired(v) for v in np.linspace(0.,1.,35)]
        path.extend(measured.values())
        fixed=bvh(mount)
        gaps=[]
        laps=[]
        for i,t in enumerate(path):
            moving=bvh(moved(rod,t))
            assert not moving.overlap(fixed),(key,i)
            # The centre of the inboard circular land, below the
            # sloping seat. Record the axial inset and the radial fit.
            laps.append(float(-.28-moved(root,t)[:,1].mean()))
            points=[np.array([0.,y,0.]) for y in (-.263,-.237)]
            gaps.extend(clearance(moving,fixed,points,1,0.))
        assert .25<min(gaps)<max(gaps)<1.92,(key,min(gaps),max(gaps))
        assert min(laps)>.96,(key,min(laps))
        result[key]=dict(positions=len(path),measured=len(measured),radial_samples=len(path)*96,
            min_gap_mm=min(gaps),max_gap_mm=max(gaps),engagement_mm=min(laps))
        if branch:
            result[branch]=dict(result[key],measured=3 if measured else 0,gate=key)
    assert len(result)==62
    return result
