"""Measure the two right-side hardware sets in the installed glTF frame.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import numpy as np
from mathutils.bvhtree import BVHTree


def bvh(faces):
    return BVHTree.FromPolygons(faces.reshape(-1,3).tolist(),
        np.arange(faces.size//3).reshape(-1,3).tolist(),all_triangles=True)


def intersecting(data,lo,hi):
    return (data.min(1)<=hi).all(1)&(data.max(1)>=lo).all(1)


def turn(axis,degrees):
    a=np.radians(degrees)
    u,v=(axis+1)%3,(axis+2)%3
    mat=np.eye(4)
    mat[u,u]=mat[v,v]=np.cos(a)
    mat[v,u]=np.sin(a)
    mat[u,v]=-mat[v,u]
    return mat


def clearance(inner,outer,points,axis,from_radius):
    """Independent rays from within the pin and socket, avoiding shared edges."""
    gaps=[]
    for point in points:
        for j in range(48):
            theta=(j+.317)*np.pi/24
            direction=np.roll((0.,np.cos(theta),np.sin(theta)),axis)
            distances=[tree.ray_cast(point+from_radius*direction,direction,26.)[-1]
                       for tree in (inner,outer)]
            assert None not in distances,(point,j,distances)
            gaps.append(distances[1]-distances[0])
    return min(gaps),max(gaps)


class Rig:
    def __init__(self,m,observed):
        self.m=m
        self.parent={m.nodes[i]['name']:n['name'] for n in m.nodes for i in n.get('children',[])}
        self.nodes={n['extras']['ocs_control_id']:n for n in m.nodes
                    if 'ocs_control_id' in n.get('extras',{})}
        self.name={k:n['name'] for k,n in self.nodes.items()}
        self.extras={k:n['extras'] for k,n in self.nodes.items()}
        self.tags=np.array([p.node for p in m.parts])[m.owner]
        self.observed=observed
        self.notes={}

    def xyz(self,k):
        data=self.m.tri[self.tags==self.name[k]]
        assert len(data),k
        return data

    def center(self,k):
        return 1000*self.m.transforms[self.name[k]][:3,3]

    def near(self,center,radius,*excluded):
        names=[self.name[k] for k in excluded]
        return self.m.tri[intersecting(self.m.tri,center-radius,center+radius)&
                          ~np.isin(self.tags,names)]

    def matrices(self,k,count,axis,angle,rest=0.,stroke=None):
        node=self.extras[k]
        assert node['ocs_axis']=='xzy'[axis] and abs(abs(angle)-abs(node['ocs_range_deg']))<1e-5,k
        if stroke is not None:
            assert abs(stroke+node['ocs_travel_mm'])<1.e-5,k
        home=self.m.transforms[self.name[k]]
        assert np.allclose(home[:3,:3],np.eye(3),atol=1e-6)
        samples={}
        if self.observed is not None:
            row=self.observed[k]
            for val,raw in zip(row['values'],row['frames'],strict=True):
                samples[val]=np.reshape(raw,(4,4)).T
            assert 0. in samples and 1. in samples
        frames=[]
        for v in np.union1d(np.linspace(0,1,count),list(samples)):
            expected=home@turn(axis,angle*(v-rest))
            if stroke is not None:
                expected[2,3]+=v*stroke*.001
            actual=samples.get(v,expected)
            assert np.max(np.abs(actual-expected))<.000002,(k,v,actual,expected)
            q=actual@np.linalg.inv(home)
            q[:3,3]*=1000.
            frames.append(q)
        self.notes[k]=dict(positions=len(frames),measured=len(samples))
        return frames

    @staticmethod
    def move(tri,pose):
        return tri@pose[:3,:3].T+pose[:3,3]

    def clear(self,k,inside,outside,poses,points,axis,pin=True,from_radius=0.):
        fixed=bvh(outside)
        gaps=[]
        for j,pose in enumerate(poses):
            mobile=bvh(self.move(inside,pose))
            hits=mobile.overlap(fixed)
            assert not hits,(k,j,hits[:3])
            a,b=(mobile,fixed) if pin else (fixed,mobile)
            gaps.extend(clearance(a,b,points,axis,from_radius))
        assert .09<min(gaps)<=max(gaps)<1.02,(k,min(gaps),max(gaps))
        self.notes[k].update(min_gap_mm=min(gaps),max_gap_mm=max(gaps),
                             radial_samples=len(poses)*len(points)*48)


def position_plates(r,seat,paths):
    prefix='' if seat==0 else 'rear_'
    arm=prefix+'canopy_lever'
    tub='CockpitTub_'+('Front','Rear')[seat]
    flat=next(p for p in r.m.parts if p.node==tub and p.atlas.startswith('E3_shell_'))
    data=flat.xyz[flat.faces]
    forms=data[np.isclose(data[:,:,0],432.82,atol=.001).all(1)]
    assert len(forms)==4
    assert (np.cross(forms[:,1]-forms[:,0],forms[:,2]-forms[:,0])[:,0]<0).all()
    uv=flat.uv[flat.faces][np.isclose(data[:,:,0],432.82,atol=.001).all(1)]
    for xyz,tex in zip(forms,uv):
        # At the right window, looking out, aft is the viewer's right.
        # Image V is top-down in glTF.
        t=np.linalg.solve(np.column_stack((xyz[:,2],xyz[:,1],np.ones(3))),tex)
        assert t[0,0]>0 and t[1,1]<0 and abs(t[0,1])+abs(t[1,0])<1.e-7
    mount=np.array([0,130*seat,1430*seat])
    y,z,w,h=(407,-308,145,65) if seat else (432,-313,161,78)
    eyes=[mount+[dx,0,0] for dx in (-36,-32,-29,0,29,32,36)]
    target=[mount+[434.25,z+h*v,-y+w*u] for v in np.linspace(-.455,-.007,14)
            for u in np.linspace(-.309,.309,19)]
    rays=[(eye,pt-eye,np.linalg.norm(pt-eye)) for eye in eyes for pt in target]
    for j in (0,len(paths)-1):
        surface=bvh(r.move(r.xyz(arm),paths[j]))
        for eye,d,length in rays:
            assert surface.ray_cast(eye,d,length)[0] is None,(arm,j,eye,d)
    r.notes[arm].update(correction_cards=2,position_rays=2*len(rays))


def handle(r,seat):
    k=('rear_' if seat else '')+'canopy_lever'
    center=r.center(k)
    paths=r.matrices(k,46,0,45.)
    tri=r.xyz(k)
    grip=tri.reshape(-1,3)
    grip=grip[grip[:,0]<393]
    assert len(grip)>150
    location=np.asarray([r.move(grip,q) for q in paths])
    # Every exposed grip vertex, not only an average, moves aft. At
    # every step the derivative dZ/dtheta is positive in glTF.
    assert np.diff(location[:,:,2],axis=0).min()>.23,k
    assert (location[:,:,1]-center[1]).min()>19.,k
    positions=location.mean(1)-center
    assert positions[0,2]<-19 and positions[-1,2]>19
    r.notes[k].update(throw_aft_mm=float(positions[-1,2]-positions[0,2]),
                      minimum_step_mm=float(np.diff(location[:,:,2],axis=0).min()))
    points=[center+[x,0,0] for x in (-1,1.38,6.8)]
    r.clear(k,tri,r.near(center,155,k),paths,points,0,False)
    position_plates(r,seat,paths)


def lamp(r,seat):
    prefix=('rear_' if seat else '')+'utility_light_'
    tilt,cap,knob,press=ids=[prefix+k for k in ('tilt','lens','intensity','btn')]
    assert all(r.parent[r.name[k]]==r.name[tilt] for k in ids[1:])
    root=r.xyz(tilt)
    c=r.center(tilt)
    assert abs(c[0]-385)<.001
    paths=r.matrices(tilt,47,0,46.,.5)
    scale=r.matrices(knob,251,2,-250.)
    modes=r.matrices(cap,271,2,-270.)
    pushes=r.matrices(press,21,2,0.,stroke=-1.87)
    pos=r.near(c,82,*ids)
    r.clear(tilt,root,pos,paths,[c+[dx,0,0] for dx in (17.35,19,21.72)],0,False)
    r.clear(cap,r.xyz(cap),root,modes,[c+[0,0,-v] for v in (24.46,25.8,28.7)],2,False)
    # Start inside the stationary tube, beyond the independent plunger bore.
    r.clear(knob,r.xyz(knob),root,scale,[c+[0,0,v] for v in (27.2,29.5,32.)],2,False,7.)
    r.clear(press,r.xyz(press),np.concatenate([root,r.xyz(knob)]),pushes,
            [c+[0,0,v] for v in (31.1,31.7,32.)],2)
    # Button and dimmer never share radii at any turn or push depth.
    radial=lambda tri:np.linalg.norm(tri.reshape(-1,3)[:,:2]-c[:2],axis=1)
    gap=radial(r.xyz(knob)).min()*np.cos(np.pi/16)-radial(r.xyz(press)).max()
    assert gap>.32,gap
    r.notes[press]['min_dimmer_gap_mm']=float(gap)
    # Circumscribe the complete revolutions and push interval in the
    # trunnion frame. Transform every nearby triangle back into that
    # frame at each angle. A whole bounding-box exclusion proves the
    # combined stroke, not just the neutral child pose.
    for key,extra in ((cap,0.),(knob,0.),(press,-1.87)):
        tri=r.xyz(key)
        rho=radial(tri).max()+.002
        lo=np.array([c[0]-rho,c[1]-rho,tri[:,:,2].min()+extra-.002])
        hi=np.array([c[0]+rho,c[1]+rho,tri[:,:,2].max()+.002])
        overlap=0
        for q in paths:
            inv=(pos-q[:3,3])@q[:3,:3]
            overlap+=int(intersecting(inv,lo,hi).sum())
        assert overlap==0,(key,overlap)
        r.notes[key]['clear_full_envelope_at_angles']=len(paths)


def pin(r,seat):
    from hood_audit import (PILOT,AFT,CHAINS,LIMIT,partition,rigid)
    tags=partition(r.m.nodes)
    pin=('rear_' if seat else '')+'canopy_breaker_pin'
    parent=(PILOT,AFT)[seat]
    assert r.parent[r.name[pin]]==parent
    angles=[0,.02,.1,.5,*range(1,LIMIT+1)]
    lid=[rigid(parent,a,True) for a in angles]
    c=r.center(pin)
    paths=r.matrices(pin,121,2,0.,stroke=12.)
    tri=r.xyz(pin)
    tool=r.m.tri[r.tags==parent]
    tool=tool[intersecting(tool,c-58,c+58)]
    r.clear(pin,tri,tool,paths,[c+[0,0,-d] for d in (3.56,6.17,8.6)],2)
    # Project the sliding tip onto the butt end. It must remain within
    # the drilled retainer and extend into the grip after a full pull.
    depth=np.array([(c[2]-r.move(tri,q)[:,:,2].min()) for q in paths])
    tip=depth.min()-13.
    assert tip>2.5 and depth.max()<29,(pin,tip)
    r.notes[pin]['butt_engagement_mm']=float(tip)
    # Sweep every measured and intermediate pin position at every canopy
    # angle. AABB rejection avoids building the BVH in fully clear air.
    # Use the actual moving envelopes of each link. An open hood
    # must not be tested against a second copy of its stowed self.
    near=r.m.tri[~np.isin(r.tags,list(tags))]
    chain={n:r.m.tri[r.tags==n] for n in CHAINS[seat][:-1]}
    opposite={n:r.m.tri[np.isin(r.tags,[m for m,k in tags.items() if k==n])]
              for n in CHAINS[1-seat]}
    def moving(items,position):
        return [r.move(q,rigid(n,position,True)) for n,q in items.items()]
    far=np.concatenate([v for a in angles for v in moving(opposite,a)])
    zmin,zmax=near.min(1),near.max(1)
    samples=0
    hull=np.concatenate((tri,r.move(tri,paths[-1])))
    for i,a in enumerate(lid):
        v=r.move(hull,a)
        candidates=near[((zmin<=v.max((0,1)))&(zmax>=v.min((0,1)))).all(1)]
        extras=np.concatenate([far,*moving(chain,angles[i])])
        extra=extras[intersecting(extras,v.min((0,1)),v.max((0,1)))]
        candidates=np.concatenate([candidates,extra])
        if len(candidates):
            tree=bvh(candidates)
            for j,b in enumerate(paths):
                hits=tree.overlap(bvh(r.move(tri,a@b)))
                assert not hits,(pin,i,j,hits[:2])
        samples+=len(paths)
    r.notes[pin]['lid_pairs']=samples


def verify_trim(model,measured=None):
    r=Rig(model,measured)
    r.matrices('tandem_canopy',39,0,38.)
    for seat in (0,1):
        handle(r,seat)
        lamp(r,seat)
        pin(r,seat)
    assert len(r.notes)==13
    return r.notes
