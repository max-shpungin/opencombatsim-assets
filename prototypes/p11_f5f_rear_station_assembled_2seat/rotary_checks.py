"""Cockpit rotary spindle fits using the installed glTF geometry in millimetres.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import ceil

import numpy as np

from switch_checks import feedback, fitted, moved
from trim_checks import Rig, bvh, clearance, intersecting, turn


DIALS=('adi_pitch_trim_knob','airspeed_index_knob','altimeter_baro_knob',
       'clock_aux_knob','clock_set_knob','hsi_crs_knob','hsi_hdg_knob','stby_adi_cage_knob')
SCOPE=('radar_bright_knob','radar_cursor_knob','radar_pers_knob','radar_pitch_knob',
       'radar_scale_knob','radar_video_knob')
MISC=('rwr_int_knob','rwr_audio_knob','rwr_dim_knob','sight_mode_selector',
      'sight_reticle_int_knob','sight_reticle_depr_knob','rear_video_trim')


def spray(rays):
    theta=(np.arange(rays)+.113)*2*np.pi/rays
    return np.column_stack((np.cos(theta),np.sin(theta),np.zeros_like(theta)))


def measure(rig,key):
    meta=rig.extras[key]
    short=key.removeprefix('rear_')
    is_dial=short in DIALS
    cage=short=='stby_adi_cage_knob'
    home=rig.m.transforms[rig.name[key]]
    origin=rig.center(key)
    assert np.allclose(home[:3,:3],np.eye(3),atol=1.e-6),key
    assert meta['ocs_axis']=='y' and meta['ocs_control_kind']=='rotary'
    seat=meta['ocs_seat_id']
    backing=(('Rear_' if seat else '')+'RadarScope_APQ159' if short in SCOPE else
             ('Instructor_' if seat else 'Pilot_')+'Fittings')
    fixed=rig.m.tri[rig.tags==backing]
    local=fixed[intersecting(fixed,origin-16,origin+16)]-origin
    shell=rig.xyz(key)-origin
    verts=shell.reshape(-1,3)
    radii=np.linalg.norm(verts[:,:2],axis=1)
    floor=verts[:,2].min()
    root=radii[verts[:,2]<floor+.002].max()
    tip=verts[:,2].max()
    peak=radii.max()
    mount=bvh(local)
    assert 4.8<=peak<14.2 and tip>=11.99
    assert 3.5<=root<=8.4 and floor<-.29,(key,root,floor)
    degrees=meta['ocs_range_deg']
    rest=meta.get('ocs_shape_rest',meta.get('ocs_rest',.5))
    def travel(v):
        return turn(2,-degrees*(v-rest))
    actual=feedback(rig,key,home,travel)
    values=np.union1d(np.linspace(0,1,1+ceil(degrees)),list(actual))
    # Track one actual outer crest over the complete angular stroke.
    # Each measured and interpolated position must stay on the backing
    # plane, with the centre of the knob concentric to its spindle.
    witness=verts[np.argmax(radii)]
    for value in values:
        matrix=actual.get(value,travel(value))
        tip_at=(matrix[:3,:3]@witness)+matrix[:3,3]
        assert abs(tip_at[2]-witness[2])<.001,(key,value,tip_at)
        assert abs(np.hypot(*tip_at[:2])-peak)<.001,(key,value,tip_at)
    report=dict(support=backing,radius_mm=peak,projection_mm=tip,shaft_mm=root,
                steps=len(values),measured=len(actual))
    if not is_dial:
        # The castings include the actual APQ face rather than a separate
        # washer. Follow the first surface beneath every angular sector of
        # the shoulder, not just a single ray through a central pixel.
        heights=[]
        for radius in (.5*root,root,root*1.038):
            for direction in spray(64):
                q=mount.ray_cast(direction*radius+[0.,0.,.17],(0,0,-1),.201)[0]
                assert q is not None and abs(q.z)<.001,(key,radius,q)
                heights.append(q.z)
        report.update(axial_rays=len(heights),min_engagement_mm=min(heights)-floor)
        assert .299<report['min_engagement_mm']<.301
        return report

    # Read the two lips from the exported surfaces. A full turn amounts to
    # passing every tooth over every side of the stepped annulus. For the
    # standby knob the post remains inside the knob after leaving the ring.
    lip=mount.ray_cast((.88*peak,0,.32),(0,0,-1),.5)[0]
    assert lip and abs(lip.z+.1)<.001,(key,lip)
    engagement=lip.z-floor
    assert .939<engagement<.941,(key,engagement)
    report['min_engagement_mm']=engagement
    steps=[0.]
    if cage:
        pull=meta['ocs_coaxial']
        stroke=-rig.extras[pull]['ocs_travel_mm']
        assert stroke==2.4
        steps=np.linspace(0,stroke,25)
        end=mount.ray_cast((.61,.93,3.5),(0,0,-1),2)[0]
        assert end and abs(end.z-2.71)<.001,(key,end)
        report.update(pull=pull,stroke_mm=stroke,pull_steps=len(steps),
                      min_engagement_mm=end.z-stroke-floor)
        assert report['min_engagement_mm']>1.349
    mobile=bvh(shell)
    rim_rays=0
    min_gap,post_gap=10.,10.
    # Bound across all angles, including positions between packet samples.
    # Compare the maximum swept crest with the minimum measured bore.
    for axial in steps:
        if engagement-axial>.001:
            for z in np.linspace(floor+axial+.004,lip.z-.004,4):
                section=spray(96)
                outside=[mount.ray_cast(d*.66*peak+[0,0,z],d,3.)[3] for d in section]
                inside=[mobile.ray_cast(d*.66*peak+[0,0,z-axial],d,3.)[3] for d in section]
                assert None not in outside+inside,(key,axial,z)
                min_gap=min(min_gap,min(outside)-max(inside))
                rim_rays+=2*len(section)
        if cage:
            z=(max(floor+axial,-.4)+end.z)/2
            section=spray(96)
            outside=[mobile.ray_cast((0.,0.,z-axial),d,7.)[3] for d in section]
            inside=[mount.ray_cast((0.,0.,z),d,7.)[3] for d in section]
            assert None not in outside+inside,(key,axial,z)
            post_gap=min(post_gap,min(outside)-max(inside))
            rim_rays+=2*len(section)
    assert min_gap>.15,(key,min_gap)
    if cage:
        assert post_gap>.56,(key,post_gap)
        report['post_clearance_mm']=post_gap
    report.update(clearance_mm=min_gap,radial_rays=rim_rays)
    return report


def verify_rotary(model,observed=None):
    rig=Rig(model,observed)
    keys=[pre+k for pre in ('','rear_') for k in DIALS+SCOPE]+list(MISC)
    checks={k:measure(rig,k) for k in keys}
    for pre in ('','rear_'):
        for a,b in (('cursor','video'),('pers','bright'),('pitch','scale')):
            ids=[pre+'radar_'+label+'_knob' for label in (a,b)]
            x,y=map(rig.center,ids)
            assert abs(x[2]-y[2])<.001
            spacing=np.linalg.norm(x-y)
            gap=spacing-sum(checks[k]['radius_mm'] for k in ids)
            assert gap>(22.60 if pre else 12.17),(ids,spacing,gap)
            for k,other in (ids,ids[::-1]):
                checks[k].update(adjacent=other,spacing_mm=spacing,turning_gap_mm=gap)
    checks.update(channels(rig))
    return checks


def axial(mm):
    frame = np.eye(4)
    frame[1,3] = mm
    return frame


def press_fit(rig,key):
    """Read both faces of the rolled cup from the GLB. The button
    cylinder remains inside its guide even at the free stop.
    """
    base,plate,button = fitted(rig,key,(18.,18.,18.))
    travel = rig.extras[key]['ocs_travel_mm']
    selective = key=='select_jett_btn'
    assert abs(travel+1.8)<1.e-5
    frame = lambda v: axial(v*travel)
    observed = feedback(rig,key,base,frame)
    values = np.union1d(np.linspace(0,1,19),list(observed))
    point = plate.reshape(-1,3)
    radius = np.hypot(point[:,0],point[:,2])
    radius_mm = 4.17 if selective else (16.54 if key.startswith('rear_') else 14.54)
    ring = point[abs(radius-radius_mm)<.002]
    assert len(ring)>24,(key,len(ring))
    top = ring[:,1].max()
    tree = bvh(plate)
    gaps = []
    depths = []
    for v in values:
        transform = observed.get(v,frame(v))
        body = moved(button,transform)
        cap = bvh(body)
        pairs = tree.overlap(cap)
        assert not pairs,(key,v,pairs[:3])
        bottom = body[:,:,1].min()
        depths.append(top-bottom)
        points = [np.array([0.,y,0.]) for y in (bottom+.072,top-.072)]
        gaps.extend(clearance(cap,tree,points,1,0.))
    assert min(gaps)>.255 and max(gaps)<.72,(key,min(gaps),max(gaps))
    assert min(depths)>.665,(key,min(depths))
    return dict(stroke_mm=travel,steps=len(values),measured=len(observed),
                min_engagement_mm=min(depths),clearance_mm=min(gaps),radial_rays=192*len(values))


def spindle(rig,key):
    """Separate rotational and axial readings of a coupled shaft.

    At both ends of the overlap, verify with opposed radial rays. Use
    the measured inradius of the bore versus the post's circumradius as
    the conservative clearance at every rotation between samples.
    """
    base,plate,grip = fitted(rig,key,(14.,18.,18.))
    meta = rig.extras[key]
    suffix = key.removeprefix('rear_')
    slide = meta.get('ocs_coaxial')
    if key=='iff_selector_3':
        slide = 'iff_master_pull_btn'
    travel = preload = 0.
    strokes = {}
    if slide:
        e = rig.extras[slide]
        travel = e.get('ocs_pull_mm',e.get('ocs_travel_mm'))
        assert travel==(2.85 if key.startswith('iff') else 3.5)
        preload = travel*e.get('ocs_rest',0.)
        strokes = feedback(rig,slide,base,lambda v:axial(v*travel))
    def rot(v):
        if 'ocs_stops_deg' in meta:
            scale = list(map(float,meta['ocs_stops_deg'].split(',')))
            marks = list(map(float,meta['ocs_stops'].split(',')))
            angle = meta['ocs_pointer_deg']-np.interp(v,marks,scale)
        else:
            angle = -meta['ocs_range_deg']*(v-meta['ocs_shape_rest'])
        return axial(preload)@turn(1,angle)
    angles = feedback(rig,key,base,rot)
    limits = np.union1d(np.linspace(0,1,1+round(10*travel)),list(strokes))
    stops = np.union1d(np.linspace(0,1,1+ceil(meta['ocs_range_deg']/5)),list(angles))
    tuning = suffix.startswith(('tacan_channel_','uhf_'))
    post_radius = 2.64 if slide else 2.14
    bore_radius = 2.94 if slide else 2.45
    points = plate.reshape(-1,3)
    mask = abs(np.hypot(points[:,0],points[:,2])-post_radius)<.001
    rod = points[mask]
    assert len(rod)>=20,key
    sleeve = abs(np.hypot(grip[:,:,0],grip[:,:,2])-bore_radius)<.001
    ring = grip[sleeve.all(1)].reshape(-1,3)
    assert len(ring)>=20,key
    low,high = ring[:,1].min(),ring[:,1].max()
    end = rod[:,1].max()
    assert end>low+travel+.95,(key,end,low,travel)
    roots = np.unique(np.round(ring[abs(ring[:,1]-low)<.001][:,(0,2)],4),axis=0)
    assert len(roots)==10,(key,len(roots))
    roots = roots[np.argsort(np.arctan2(roots[:,1],roots[:,0]))]
    through = .5*(roots+np.roll(roots,1,axis=0))
    minimum = np.linalg.norm(through,axis=1).min()-np.hypot(rod[:,0],rod[:,2]).max()
    assert minimum>.151,(key,minimum)
    mount = bvh(plate)
    gaps = []
    depths = []
    count = 0
    for u in limits:
        pull = strokes.get(u,axial(u*travel))
        shaft = pull[1,3]
        bottom = low+shaft
        top = min(high+shaft,end)
        depths.append(top-bottom)
        section = [np.array([0.,y,0.]) for y in (bottom+.07,top-.07)]
        for v in stops:
            pose = pull@axial(-preload)@angles.get(v,rot(v))
            knob = bvh(moved(grip,pose))
            if tuning or shaft>.001:
                pairs = mount.overlap(knob)
                assert not pairs,(key,u,v,pairs[:4])
            if v in angles or v in (0.,.5,1.):
                gaps.extend(clearance(mount,knob,section,1,0.))
            count+=1
    assert min(gaps)>=minimum-.001 and max(gaps)<.51,(key,min(gaps),max(gaps),minimum)
    assert min(depths)>.95,(key,depths)
    row = dict(steps=count,measured=len(angles),min_engagement_mm=min(depths),
               clearance_mm=minimum,measured_gap_mm=min(gaps),radial_rays=96*len(gaps))
    if not slide:
        return {key:row}
    return {key:row,slide:dict(row,measured=len(strokes),stroke_mm=travel,
                               shaft=key,axial_steps=len(limits))}


def channels(rig):
    tuner = ('uhf_channel_knob','tacan_channel_units','tacan_channel_tens',
             'intercom_volume_knob')+tuple(f'uhf_tuning_{i}_knob' for i in range(1,6))
    result = {}
    for key in ('iff_selector_1','iff_selector_3',*tuner,*('rear_'+x for x in tuner)):
        result.update(spindle(rig,key))
    for key in ('emer_all_jett_btn','rear_emer_all_jett_btn','select_jett_btn'):
        result[key] = press_fit(rig,key)
    assert len(result)==29
    return result
