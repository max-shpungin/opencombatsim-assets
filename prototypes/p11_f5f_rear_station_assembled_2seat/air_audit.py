"""Check the indexed F-2 air fittings, release collets and both controls in series.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

All dimensions are world millimetres in glTF. Moving parents are tested
independently of their children. Test openings in geometry, not airflow.
"""
import numpy as np
from trim_checks import Rig, bvh, turn, clearance


def frames(r,key,n,axis,degrees,rest):
    """Local incremental turn from the installed basis, including nested axes."""
    e=r.extras[key]
    assert (e['ocs_axis'],e['ocs_range_deg'])==('xyz'[axis],degrees)
    assert abs(e['ocs_rest']-rest)+abs(e['ocs_shape_rest']-rest)<1.e-6
    assert e['ocs_control_kind']==('axis_lever' if axis==0 and degrees<0 else 'rotary')
    home=r.m.transforms[r.name[key]]
    measured={}
    if r.observed is not None:
        state=r.observed[key]
        for position,nums in zip(state['values'],state['frames'],strict=True):
            measured[position]=np.array(nums).reshape(4,4).T
        assert {0.,1.}<=measured.keys() and len(measured)>3
    result=[]
    for v in np.union1d(np.round(np.linspace(0,1,n),10),list(measured)):
        # Blender +Y is glTF -Z.
        expected=home@turn((0,2,1)[axis],(1,-1,1)[axis]*degrees*(v-rest))
        actual=measured.get(v,expected)
        assert np.max(abs(actual-expected))<.000002,(key,v,actual,expected)
        pose=actual@np.linalg.inv(home)
        pose[:3,3]*=1000
        result.append((float(v),pose))
    r.notes[key]=dict(positions=len(result),measured=len(measured))
    return result


def norms(x):
    return np.linalg.norm(x,axis=-1)


def local(r,key):
    return (r.xyz(key)-r.center(key))@r.m.transforms[r.name[key]][:3,:3]


def surface_distance(wire,tree):
    # The distance of the closest point on a triangle to the turn centre
    # need not occur at a vertex of that triangle.
    p,_,_,d=tree.find_nearest(wire)
    assert p is not None
    return d


def valve_opening(stator,rotor):
    """Sample concentric circles through the actual shutter, excluding the grille."""
    valve=bvh(np.concatenate((stator,rotor)))
    clear=0
    for j in range(360):
        a=np.radians(j+.293)
        for d in (3.,10.32,16.14,21.11):
            start=(d*np.cos(a),d*np.sin(a),2.2)
            clear+=int(valve.ray_cast(start,(0,0,1),1.5)[0] is None)
    return clear


def release_stroke(r,seat,end,az,ball,flow):
    """Check handle and stem across their full pull, including both retaining springs."""
    key='rear_canopy_jettison' if seat else 'canopy_jettison_handle'
    face=r.center(key)-[0,0,4.8]
    grip=r.xyz(key)
    socket=r.near(face,37.,key,az,ball,flow)
    tube=bvh(socket)
    shift=r.extras[key]['ocs_travel_mm']
    assert shift==9 and r.extras[key]['ocs_axis']=='z'
    assert abs((grip[:,:,2]-face[2]).min()+6.11)<.01
    worst=100.
    for dv in np.linspace(0.,shift,37):
        moved=grip+[0.,0.,dv]
        tree=bvh(moved)
        assert not tree.overlap(tube),(key,dv,'apron')
        # Two seats on the 8.64 mm collet, even with the handle extended.
        points=[face+[0,0,t] for t in (3.11,8.48)]
        lo,hi=clearance(tree,tube,points,2,4.9)
        assert .12<lo<=hi<.5,(key,dv,lo,hi)
        worst=min(worst,lo)
        # Entire T is radially separated from every swivel angle.
        reach=end[0]-moved[:,:,0].max()
        assert reach>38.,(key,reach)
    return dict(release_poses=37,collet_rays=37*2*48,min_collet_gap_mm=worst,
                full_extension_seated_mm=float(8.64+6.11-shift))


def radial_bound(mesh,a,b,axis=2):
    """Minimum axis-to-skin distance in a finite slab, including edge intersections."""
    xyz=np.roll(mesh,2-axis,axis=-1)
    best=np.inf
    for face in xyz[(xyz[:,:,2].max(1)>=a)&(xyz[:,:,2].min(1)<=b)]:
        polygon=face
        for h,d in ((a,1),(b,-1)):
            if not len(polygon): break
            new=[]
            for i,t in enumerate(polygon):
                s=polygon[i-1]
                prev=d*(s[2]-h)>=0.
                current=d*(t[2]-h)>=0.
                if prev!=current:
                    new.append(s+(t-s)*((h-s[2])/(t[2]-s[2])))
                if current:
                    new.append(t)
            polygon=new
        if len(polygon)<2:
            if len(polygon): best=min(best,np.linalg.norm(polygon[0][:2]))
            continue
        p=np.array(polygon)[:,:2]
        q=np.roll(p,-1,axis=0)
        area=p[:,0]*q[:,1]-p[:,1]*q[:,0]
        # For edge-on facets the polygon can collapse to a line.
        if abs(area.sum())>1.e-10 and (min(area)>=-1.e-10 or max(area)<=1.e-10):
            return 0.
        u=q-p
        t=np.clip(-np.sum(u*p,axis=1)/np.maximum(1.e-14,np.sum(u*u,axis=1)),0,1)
        best=min(best,norms(p+t[:,None]*u).min())
    return float(best)


def limits(moving,tilt):
    """Conservative cylinder of revolution about the azimuth spindle.
    The extrema of radius (convex) and depth occur at triangle vertices.
    Allow arbitrary circumferential and valve phase, up to full tilt.
    """
    q=moving.reshape(-1,3)
    r=norms(q[:,:2])
    d=q[:,2]
    a=np.minimum(np.arctan2(abs(d),r),np.radians(tilt))
    radius=(np.cos(a)*r+np.sin(a)*abs(d)).max()
    # The signed depth of a rotated point is bounded below by
    # -r*sin(max tilt) + min(d, d*cos(max tilt)).
    low=np.minimum(d,d*np.cos(np.radians(tilt)))-r*np.sin(np.radians(tilt))
    return float(radius),float(low.min()),float(norms(q).max())


def radial_slice(tree,c,depth,axis=2,r0=0.):
    length=[]
    for j in range(96):
        angle=(j+.317)*np.pi/48
        v=np.roll([np.cos(angle),np.sin(angle),0.],axis-2)
        p=c+np.eye(3)[axis]*depth+r0*v
        d=tree.ray_cast(p,v,45.)[-1]
        assert d is not None,(p,v)
        length.append(r0+d)
    return np.array(length)


def panel(r,seat):
    prefix='rear_' if seat else ''
    keys=[prefix+'cabin_air_'+s for s in ('azimuth','tilt','flow')]
    az,ball,flow=keys
    for parent,child in zip(keys,keys[1:]):
        assert r.parent[r.name[child]]==r.name[parent]
    c=r.center(az)
    for k in keys:
        assert norms(r.center(k)-c)<.001 and r.extras[k]['ocs_seat_id']==seat
    stationary=r.near(c,48,*keys)
    fixed=bvh(stationary)
    sleeve=local(r,az)
    sphere=local(r,ball)
    grille=local(r,flow)
    shell=bvh(r.xyz(az))
    radial,low,rmax=limits(sphere,20.)
    spray,back,reach=limits(grille,20.)
    # Every simultaneous combination of yaw, tilt and shutter. The actual
    # faceted swivel clears both the bounding sphere and the swept cylinder.
    gap_ball=surface_distance(c,shell)-rmax
    gap_jet=radial_bound(sleeve,-22.,40.)-spray
    gap_outer=radial_bound(stationary-c,min(low,back),max(reach,rmax))-max(radial,spray)
    assert min(gap_ball,gap_jet,gap_outer)>.18,(gap_ball,gap_jet,gap_outer)

    # Check the turned capture behind the back of the fixed hold-down
    # ring. Use the inscribed and circumscribed surfaces, even at the
    # corners. The swept shoulder has its own larger bearing land.
    inner=radial_bound(sleeve,-20.08,-19.99)
    socket=radial_slice(fixed,c,-17.11,r0=35.)
    grip=inner-socket.max()
    assert grip>.15 and np.ptp(socket)<.21
    z=sleeve[:,:,2]
    shoulder=norms(sleeve[:,:,:2])
    assert -20.08<z.min()<-20.06 and z.max()<11.61
    assert shoulder.max()<37.39 and shoulder[z>-18.99].max()<36.39
    assert (z[shoulder>36.39]<-20.06).all()
    assert radial_bound(stationary-c,-20.08,-18.94)>37.6
    assert radial_bound(stationary-c,-18.94,11.61)>36.65
    points=[c+[0,0,d] for d in (-17.2,-15.13)]
    play=[]
    for v,q in frames(r,az,181,1,360,.5):
        case=bvh(r.move(r.xyz(az),q))
        assert not case.overlap(fixed),(az,v)
        play.append(clearance(case,fixed,points,2,35.3))
    assert min(play)[0]>.20 and max(hi for lo,hi in play)<.90
    r.notes[az].update(min_play_mm=min(play)[0],capture_mm=float(grip),
               free_envelope_mm=float(gap_outer),**release_stroke(r,seat,c,*keys))

    # The two lips are both narrower than the sphere's actual equator.
    # Check the indexed surfaces for every half degree as well.
    for v,q in frames(r,ball,41,0,-20,.6):
        globe=bvh(r.move(r.xyz(ball),q))
        assert not (globe.overlap(shell) or globe.overlap(fixed)),(ball,v)
    yz=sphere.reshape(-1,3)
    ring=yz[abs(yz[:,2])<.001]
    assert len(ring)>28
    inside=norms(ring[:,:2]).min()*np.cos(np.pi/32)
    front=radial_slice(shell,c,11.57)
    rear=radial_slice(shell,c,-13.57)
    captive=inside-max(front.max(),rear.max())
    assert captive>.23,captive
    r.notes[ball].update(min_clearance_mm=float(gap_ball),capture_mm=float(captive))

    # Relative movement within the ball, independent of both upstream
    # attitudes. Test the two actual occluding sectors at every degree.
    pivot=r.m.transforms[r.name[flow]][:3,:3]
    globe=bvh(sphere)
    play=[]
    exposures=[]
    for v,q in frames(r,flow,91,1,-90,1.):
        moving=(r.move(r.xyz(flow),q)-c)@pivot
        valve=bvh(moving)
        assert not valve.overlap(globe),(flow,v)
        play.append(clearance(valve,globe,[(0,0,d) for d in (8.3,20.95)],2,23.))
        rays=valve_opening(sphere,moving)
        assert abs(rays-720*v)<1.,(flow,v,rays)
        exposures.append(rays)
    assert min(play)[0]>.12 and max(hi for lo,hi in play)<.98
    assert exposures[0]==0 and exposures[-1]==720
    depth=grille[:,:,2].min()
    assert .51<depth-2.71<.62
    r.notes[flow].update(min_play_mm=min(play)[0],rim_clearance_mm=float(gap_jet),
        closed=exposures[0],open=exposures[-1],cross_section_rays=1440*len(exposures),
        shutter_gap_mm=float(depth-2.71))



def port(r,seat):
    """The fixed-open port vane and its keeper travel with the same hood."""
    key=('rear_' if seat else '')+'canopy_air_vane'
    parent='InstructorCanopy_Frame' if seat else 'PilotCanopy_Frame'
    assert r.parent[r.name[key]]==parent
    c=r.center(key)
    shaft=r.xyz(key)
    assert r.extras[key]['ocs_seat_id']==seat
    mount=r.near(c,31.,key)
    fixed=bvh(mount)
    play=[]
    for v,q in frames(r,key,181,0,360,.5):
        jet=bvh(r.move(shaft,q))
        assert not jet.overlap(fixed),(key,v)
        play.append(clearance(jet,fixed,[c+[x,0,0] for x in (1.69,3.37)],0,15.9))
    lo=min(play)[0]
    hi=max(b for a,b in play)
    assert .18<lo<=hi<1.32,(key,lo,hi)
    # Verify retention from the exported cuff and throat, accounting
    # for the polygonal flat nearest the axis at every rotation.
    points=(shaft-c).reshape(-1,3)
    cuff=points[abs(points[:,0]-.49)<.001]
    hole=(mount-c).reshape(-1,3)
    lip=hole[abs(hole[:,0]-1.26)<.001]
    assert len(lip)>=16 and len(cuff)>=16
    capture=norms(cuff[:,1:]).min()*np.cos(np.pi/16)-norms(lip[:,1:]).min()
    assert .32<capture<.38,capture
    r.notes[key].update(min_gap_mm=lo,max_gap_mm=hi,seat=parent,capture_mm=float(capture))


def verify_air(model,observed=None):
    r=Rig(model,observed)
    for seat in (0,1):
        panel(r,seat)
        port(r,seat)
    assert len(r.notes)==8
    return r.notes
