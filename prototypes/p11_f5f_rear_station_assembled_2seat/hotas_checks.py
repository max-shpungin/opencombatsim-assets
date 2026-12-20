"""Individual F-2 pedal, radar hand, power, gear and stick engagement.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Use glTF coordinates in millimetres. Recover each pivot from the actual
delivery. World transforms recorded by the offline controls are checked
against independently specified signs and depths. Test those frames as
well as the dense intermediate positions.
"""
import numpy as np
from trim_checks import Rig,bvh,intersecting,turn,clearance


def frame(v):
    q=np.asarray(v).reshape(4,4).T.copy()
    assert np.max(np.abs(q[3]-[0,0,0,1]))<.000001
    return q


def bearing_points(triangles,faces,pairs):
    """Resolve each BVH contact segment, not the intersecting triangle's
    bounding box. Work in local millimetres to retain sub-micron precision.
    """
    i,j=np.asarray(pairs).T
    left=triangles[i]
    right=faces[j]
    def dot(a,b):
        return (a*b).sum(axis=-1)
    sections=[]
    resolved=np.zeros(len(pairs),bool)
    for a,b in ((left,right),(right,left)):
        normal=np.cross(b[:,1]-b[:,0],b[:,2]-b[:,0])
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        edge=np.roll(a,1,axis=1)-a
        den=dot(edge,normal[:,None,:])
        mask=np.abs(den)>1.e-10
        u=np.divide(dot(b[:,0:1]-a,normal[:,None,:]),den,
                    where=mask,out=np.zeros_like(den))
        mask&=(u>=-1.e-6)&(u<=1.000001)
        pts=a+u[:,:,None]*edge
        for n in range(3):
            v=b[:,n]-b[:,n-1]
            inside=np.cross(normal,v)
            e=dot(pts-b[:,n:n+1],inside[:,None])
            mask&=e>=-1.e-5*np.linalg.norm(v,axis=1)[:,None]
        resolved|=mask.any(axis=1)
        sections.append(pts[mask])
    assert resolved.all(),('unclassified contact',len(i),left[~resolved][:2],right[~resolved][:2])
    return np.concatenate(sections)


def socket_joint(local):
    """Measure the two courses of the chaff button's bore at the join.
    Both need an entire ring in the button plane. A reversed lip or a
    band shared by both finishes can still pass a radial travel check.
    """
    axial=local[:,:,0]
    radius=np.linalg.norm(local[:,:,1:],axis=-1)
    tube=(abs(radius-6.72)<.001).all(axis=1)&(np.ptp(axial,axis=1)>1.)
    a=local[tube&(abs(axial.min(axis=1)+2.36)<.001)]
    b=local[tube&(abs(axial.max(axis=1)-2.22)<.001)]
    step=np.arange(16)*np.pi/8
    target=6.72*np.column_stack([np.zeros_like(step),np.cos(step),np.sin(step)])
    error=0.
    for strip,edge in ((a,np.max),(b,np.min)):
        assert len(strip)==32,(len(a),len(b))
        at=edge(strip[:,:,0],axis=1)
        assert np.max(abs(at))<.001,(at.min(),at.max())
        rim=strip[abs(strip[:,:,0])<.001]
        d=np.linalg.norm(target[:,None]-rim,axis=-1)
        error=max(error,float(d.min(1).max()),float(d.min(0).max()))
    assert error<.001,error
    return error


class Flight(Rig):
    def __init__(self,m,observed):
        super().__init__(m,observed)
        self.mesh={}

    def xyz(self,k):
        if k not in self.mesh:
            self.mesh[k]=super().xyz(k)
        return self.mesh[k]

    def sweep(self,key,n,axis=0,span=0.,initial=0.,stroke=(0,0,0),offset=None):
        mount=self.m.transforms[self.name[key]]
        meta=self.extras[key]
        if span:
            assert abs(meta['ocs_range_deg'])==abs(span),(key,span)
        measured={}
        if self.observed is not None:
            row=self.observed[key]
            assert np.max(abs(frame(row['zero'])-mount))<.000002,key
            for value,tr in zip(row['values'],row['frames'],strict=True):
                measured[value]=frame(tr)
            assert min(measured)==0. and max(measured)==1.
        path=[]
        worst=0.
        inv=np.linalg.inv(mount)
        zero=np.asarray(offset) if offset is not None else np.zeros(3)
        travel=np.asarray(stroke)
        for value in np.union1d(np.linspace(0,1,n),list(measured)):
            local=turn(axis,initial+span*value)
            local[:3,3]=.001*(zero+value*travel)
            expected=mount@local
            pose=measured.get(value,expected)
            err=np.max(np.abs(pose-expected))
            assert err<.000002,(key,value,pose,expected)
            worst=max(worst,float(err))
            q=pose@inv
            q[:3,3]*=1000
            path.append(q)
        self.notes[key]=dict(positions=len(path),measured=len(measured),max_error=worst)
        if span:
            self.notes[key].update(axis='xyz'[axis],angle_deg=[initial,initial+span])
        else:
            self.notes[key].update(local_mm=travel.tolist(),start_mm=zero.tolist())
        return path

    def surroundings(self,center,extent,*ids):
        names=[self.name[k] for k in ids]
        extent=np.asarray(extent)
        fixed=self.m.tri[~np.isin(self.tags,names)]
        near=fixed[intersecting(fixed,center-extent,center+extent)]
        assert len(near)
        return near

    def pedals(self,pre,side):
        crank=pre+'rudder_pedal_'+side
        toe=pre+'toe_brake_'+side
        foot=self.center(crank)
        axle=self.center(toe)
        assert self.parent[self.name[toe]]==self.name[crank]
        assert np.linalg.norm(axle-foot-[0,78,0])<.002
        mine=self.xyz(crank)
        pan=self.xyz(toe)
        others=bvh(self.surroundings(foot+[0,110,0],[122,155,184],crank,toe))
        swing=self.sweep(crank,33,0,-32.,16.)
        brake=self.sweep(toe,14,0,-13.)
        toe_paths=[self.move(pan,t) for t in brake]
        head=bvh(mine)
        pedal_gaps=[]
        samples=[axle+[x,0.,0.] for x in (-74.,-7.45,7.45,74.)]
        for i,t in enumerate(toe_paths):
            mobile=bvh(t)
            hits=head.overlap(mobile)
            assert not hits,(toe,i,hits[:4])
            pedal_gaps.extend(clearance(head,mobile,samples,0,0.))
        heel_gaps=[]
        lands=[foot+[x,0.,0.] for x in (-102.35,-93.25,93.25,102.35)]
        for i,t in enumerate(swing):
            wheel=bvh(self.move(mine,t))
            hits=wheel.overlap(others)
            assert not hits,(crank,i,hits[:4])
            heel_gaps.extend(clearance(wheel,others,lands,0,0.))
            for j,f in enumerate(toe_paths):
                hits=bvh(self.move(f,t)).overlap(others)
                assert not hits,(toe,i,j,hits[:4])
        for key,path,gaps in ((crank,swing,heel_gaps),(toe,brake,pedal_gaps)):
            lo,hi=min(gaps),max(gaps)
            assert .2<lo<hi<.7,(key,lo,hi)
            self.notes[key].update(radial_samples=len(path)*192,
                    min_gap_mm=lo,max_gap_mm=hi,combinations=len(swing)*len(brake))
        a=mine.reshape(-1,3)-axle
        b=pan.reshape(-1,3)-axle
        land=abs(a[a[:,1]>-33,0]).min()
        axial=float(land-abs(b[:,0]).max())
        assert .5<axial<.61,axial
        # A full input advances the toe, along negative Z in glTF.
        tip=axle+[0.,148.,-20.]
        advance=float(axle[2]-self.move(axle,swing[-1])[2])
        stroke=float(tip[2]-self.move(tip,brake[-1])[2])
        assert advance>20. and stroke>30.
        self.notes[crank].update(advance_mm=advance,min_land_mm=float(lands[-1][0]-lands[-2][0]))
        self.notes[toe].update(advance_mm=stroke,end_play_mm=axial,min_land_mm=float(samples[-1][0]-samples[0][0]))

    def palm(self,prefix):
        """Three hand controller stations share four actuator axes.
        Hold the wheel at 181 one-degree steps. Check both slew axes
        together through the inclined angular socket and its inner cup.
        """
        push=prefix+'radar_acq_btn'
        wheel=prefix+'radar_elev_wheel'
        az=prefix+'radar_tdc_slew_az'
        cap=prefix+'radar_tdc_slew_cap'
        assert self.parent[self.name[cap]]==self.name[az]
        for k,positions,points,inside in [
            (push,self.sweep(push,19,stroke=(-1.8,0.,0.)),(.65,1.37),True),
            (wheel,self.sweep(wheel,181,0,180.,-90.),(-3.45,0.,3.45),False)]:
            origin=self.center(k)
            fixed=self.surroundings(origin,17,k)
            self.clear(k,self.xyz(k),fixed,positions,
                [origin+[x,0.,0.] for x in points],0,inside)
            self.notes[k]['min_land_mm']=max(points)-min(points)
        origin=self.center(az)
        bias=turn(0,-45.)[:3,:3]
        def upright(data):
            return (data-origin)@bias
        assert np.linalg.norm(upright(self.center(cap))-[0.,1.28,0.])<.002
        fixed=bvh(upright(self.surroundings(origin,19,az,cap)))
        pocket=self.xyz(az)
        slide=self.xyz(cap)
        cup=bvh(upright(pocket))
        paths=self.sweep(az,15,2,-14.,7.)
        tilts=self.sweep(cap,15,0,-14.,7.)
        insets=[self.move(slide,t) for t in tilts]
        bore=[]
        for j,data in enumerate(insets):
            stem=bvh(upright(data))
            hits=stem.overlap(cup)
            assert not hits,(cap,j,hits[:4])
            bore.extend(clearance(stem,cup,[np.array([0.,h,0.]) for h in (.98,1.74)],1,0.))
        gland=[]
        for i,p in enumerate(paths):
            barrel=bvh(upright(self.move(pocket,p)))
            hits=fixed.overlap(barrel)
            assert not hits,(az,i,hits[:4])
            # The 45-degree mounting plane limits the common axial
            # interval of all 48 sections at maximum lateral travel.
            gland.extend(clearance(barrel,fixed,[np.array([0.,1.137,0.])],1,3.85))
            for j,f in enumerate(insets):
                hits=bvh(upright(self.move(f,p))).overlap(fixed)
                assert not hits,(az,cap,i,j,hits[:4])
        for k,run,gaps,n in [(az,paths,gland,48),(cap,tilts,bore,96)]:
            lo,hi=min(gaps),max(gaps)
            assert .12<lo<hi<.96,(k,lo,hi)
            self.notes[k].update(radial_samples=n*len(run),
                  min_gap_mm=lo,max_gap_mm=hi,combinations=len(insets)*len(paths))

    def wheel(self,key,lamp,o,hub):
        """Check the rigid wheel in a frame recovered from the export.
        The signed lever sweep tests this whole group against the gear
        gate. Here, check contacts within that group and every layer of
        the optical stack. Identify them by dimensions, not paint names.
        """
        assert self.parent[self.name[lamp]]==self.name[key]
        x=np.array([1.,0.,0.])
        y=(o-hub)/np.linalg.norm(o-hub)
        basis=np.column_stack([x,y,np.cross(x,y)])
        assert np.max(abs(basis.T@basis-np.eye(3)))<1.e-5
        def local(t):
            return (t-hub)@basis
        all_parts=[p for p in self.m.parts if p.node==self.name[key]]
        body=local(np.concatenate([p.xyz[p.faces] for p in all_parts if p.opaque]))
        casting,=[local(p.xyz[p.faces]) for p in all_parts if not p.opaque]
        light=local(self.xyz(lamp))
        def radial(t):
            return np.linalg.norm(t[...,1:],axis=-1)
        # Preserve the MS25165 mould dimensions, grooves and rib pitch.
        r=radial(casting)
        hw=np.max(abs(casting[...,0]))
        assert abs(hw-6.90)<.002
        assert abs(r.max()-18.25)<.002 and abs(r.min()-9.75)<.002
        for side in (-1,1):
            crest=casting[(r>18.24)&(side*casting[:,:,0]>3.18)]
            angles=np.arctan2(crest[:,2],crest[:,1])*18/(2*np.pi)
            assert set(np.rint(angles)%18)==set(range(18))
        radius=radial(body)
        X=abs(body[:,:,0])
        bar=body[(X.max(1)<3.51)&(X.max(1)>2.)&
                 (body[:,:,1].min(1)>9.36)&(body[:,:,1].max(1)<44.06)]
        band=body[(radius.min(1)>14.91)&(X.max(1)<.62)]
        assert len(bar) and len(band) and len(light)
        assert abs(radial(band).max()-17.22)<.002
        assert abs(np.ptp(band[:,:,0])-1.22)<.002
        solid=bvh(body)
        clear=bvh(casting)
        arm=bvh(bar)
        ring=bvh(band)
        ruby=bvh(light)
        for i,j in ((ruby,solid),(ruby,clear),(ring,clear),(arm,ring),(arm,clear)):
            hits=i.overlap(j)
            assert not hits,(key,'wheel',hits[:3])
        # The shank crosses the casing through the radial opening. Measure
        # both side gaps at successive depths, then check the end contacts.
        gaps=[]
        for d in np.linspace(10.,16.8,17):
            for ray in ([1,0,0],[-1,0,0],[0,0,1],[0,0,-1]):
                a,b=[t.ray_cast([0,d,0],ray,12.)[-1] for t in (arm,clear)]
                assert a is not None and b is not None,(key,d,ray)
                gaps.append(b-a)
        assert .09<min(gaps)<=max(gaps)<1.03,(key,min(gaps),max(gaps))
        def seat(t,edge):
            points=np.unique(edge.reshape(-1,3),axis=0)
            assert len(points)>2
            gap=max(t.find_nearest(p)[-1] for p in points)
            assert gap<.002,(key,gap,points[:3])
            return gap
        contacts=[]
        for target,fn in ((body[radius.max(1)<9.58],np.min),
                          (body[body[:,:,1].min(1)>44.04],np.max)):
            end=fn(bar[:,:,1])
            contacts.append(seat(bvh(target),bar[abs(bar[:,:,1]-end)<.002]))
        # All four small fasteners sit on the flat cheek. Both centre
        # crowns meet the separate hub faces. Test rims, not just tips.
        outer=body[(X.min(1)>6.89)&(radius.min(1)>10.)]
        inner=body[(X.min(1)>7.50)&(radius.max(1)<4.)]
        washer=bvh(body[(radius.min(1)>5.4)&(radius.max(1)<9.58)])
        for side in (-1,1):
            cap=inner[inner[:,0,0]*side>0]
            # The hub face extends to the centre, under the screw.
            contacts.append(seat(washer,cap[abs(cap[:,:,0]*side-7.51)<.002]))
            for end in (-1,1):
                cap=outer[(outer[:,0,0]*side>0)&(outer[:,0,1]*end>0)]
                assert cap.size and np.max(cap[:,:,0]*side)>hw+.5
                contacts.append(seat(clear,cap[abs(cap[:,:,0]*side-hw)<.002]))
        self.notes[key].update(wheel_socket_samples=len(gaps),wheel_contact_sets=len(contacts),
                               socket_min_mm=min(gaps),socket_max_mm=max(gaps),
                               mounting_gap_mm=max(contacts),acrylic_triangles=len(casting))

    def gear(self,prefix):
        """Signed 42-degree LG and full travel of the 80-degree flap gate."""
        key=prefix+'gear_handle'
        lamp=prefix+'gear_warning_lamp'
        o=self.center(key)
        travel=self.sweep(key,43,0,-42.)
        group=np.concatenate([self.xyz(k) for k in (key,lamp)])
        wall=self.surroundings(o,[27,56,78],key,lamp)
        points=[o+[x,0,0] for x in (-6.05,-4.86,4.86,6.05)]
        self.clear(key,group,wall,travel,points,0)
        hub=self.center(lamp)
        assert abs(np.linalg.norm(hub-o)-49)<.002
        self.wheel(key,lamp,o,hub)
        carry=np.array([self.move(hub,t) for t in travel])
        assert np.min(np.diff(carry[:,1]))>0
        reach=float(carry[-1,1]-carry[0,1])
        assert 35.<reach<35.3
        self.notes[key].update(wheel_rise_mm=reach,min_land_mm=1.19)
        line=prefix+'flap_lever'
        origin=self.center(line)
        paths=self.sweep(line,161,0,-80.,40.)
        points=[origin+[x,0,0] for x in (-3.26,-2.85,2.85,3.26)]
        self.clear(line,self.xyz(line),self.surroundings(origin,72,line),paths,points,0)
        tip=origin+[0,3.,34.5]
        arc=np.array([self.move(tip,t) for t in paths])
        assert np.min(np.diff(arc[:,1]))>0
        self.notes[line].update(min_land_mm=.41,rise_mm=float(arc[-1,1]-arc[0,1]))

    def power(self,pre,prefix):
        """Journal sections at each cross shaft and both lift cheeks,
        plus local fits of all the controls on the rotating hands.
        """
        for side in ('l','r'):
            lever=pre+'throttle_'+side
            anchor=self.center(lever)
            keys=['missile_uncage_switch'] if side=='l' else [
                'microphone_button','speed_brake_switch','flap_thumb_switch',
                'sight_cage_button','chaff_flare_release_button']
            children=[prefix+k for k in keys]
            if not prefix:children.append(pre+'finger_lift_'+side)
            for k in children:
                parent=self.parent[self.name[k]]
                if parent!=self.name[lever]:
                    # P-02 lift under a binding-only compatibility alias.
                    assert self.parent[parent]==self.name[lever]
                    assert self.extras['rear_finger_lift_'+side]['ocs_alias_of']==k
            cast=self.xyz(lever)
            mount=self.surroundings(anchor,[100,135,143],lever,*children)
            travel=self.sweep(lever,59,0,-58.,29.)
            group=np.concatenate([cast,*[self.xyz(k) for k in children]])
            cuts=[anchor+[x,0.,0.] for x in (-4.48,-1.,1.,4.48)]
            self.clear(lever,group,mount,travel,cuts,0,False)
            reach=np.array([self.move(anchor+[0.,82.,0.],p) for p in travel])
            assert np.max(np.diff(reach[:,2]))<0
            self.notes[lever].update(advance_mm=float(reach[0,2]-reach[-1,2]),
                                     min_land_mm=8.96)
            for key in children:
                k=key.removeprefix(prefix)
                if 'finger_lift' in key:
                    paths=self.sweep(key,21,0,20.)
                    pts=[self.center(key)+[x,0.,0.] for x in (-3.6,-1.,1.,3.6)]
                    self.clear(key,self.xyz(key),cast,paths,pts,0,False)
                    self.notes[key]['min_land_mm']=7.2
                elif k in ('speed_brake_switch','flap_thumb_switch','sight_cage_button'):
                    paths=self.press(key,cast,k)
                else:
                    out=k=='missile_uncage_switch'
                    turns=[-1.35,2.45] if out else (
                        [1.98,2.42] if k=='microphone_button' else [-.19,1.91])
                    paths=self.sweep(key,19,stroke=(1.8 if out else -1.8,0.,0.))
                    mount_at=self.center(key)
                    rot=self.m.transforms[self.name[key]][:3,:3]
                    local=(cast-mount_at)@rot
                    if k=='chaff_flare_release_button':
                        self.notes[key]['bore_seat_error_mm']=socket_joint(local)
                    fixed=bvh(local)
                    pts=[np.array([x,0.,0.]) for x in turns]
                    gaps=[]
                    for mat in paths:
                        mobile=bvh((self.move(self.xyz(key),mat)-mount_at)@rot)
                        assert not mobile.overlap(fixed),key
                        gaps.extend(clearance(mobile,fixed,pts,0,0.))
                    lo,hi=min(gaps),max(gaps)
                    assert .09<lo<hi<.68,(key,lo,hi)
                    self.notes[key].update(min_gap_mm=lo,max_gap_mm=hi,
                        radial_samples=96*len(paths),min_land_mm=turns[-1]-turns[0])
                combined=0
                # Sweep every child against the stationary geometry in
                # its lever's full travel envelope, at every local stop.
                moving=np.array([self.move(self.xyz(key),q) for q in paths])
                # Use all nearby meshes here. The driver-pair audit
                # additionally tests independent strokes of the other lever.
                for angle,mat in enumerate(travel):
                    values=self.move(moving,mat)
                    low=values.min((0,1,2))
                    high=values.max((0,1,2))
                    near=mount[intersecting(mount,low,high)]
                    combined+=len(paths)
                    if len(near):
                        fixed=bvh(near)
                        for i,tri in enumerate(values):
                            hits=fixed.overlap(bvh(tri))
                            assert not hits,(lever,key,angle,i,hits[:2])
                self.notes[key].update(parent=lever,combinations=combined)

    def press(self,key,cast,role):
        """Inspect the moving face and its own aperture, including
        the retained root, not just the visible ends of each shoe.
        """
        o=self.center(key)
        fixed=bvh(cast)
        slide=role=='flap_thumb_switch'
        rock=role=='speed_brake_switch'
        if rock:
            paths=self.sweep(key,25,1,12.,-6.)
        elif slide:
            half=np.array([0.,4.2*np.tan(np.radians(16.)),4.2])
            paths=self.sweep(key,25,stroke=-2*half,offset=half)
        else:
            assert role=='sight_cage_button'
            paths=self.sweep(key,19,stroke=(0.,0.,1.8))
        data=self.xyz(key)
        gaps=[]
        seats=[]
        depths=[]
        for t in paths:
            f=self.move(data,t)
            body=bvh(f)
            hits=body.overlap(fixed)
            assert not hits,(key,hits[:4])
            def probe(pt,dp):
                a,b=(tree.ray_cast(o+pt,dp,12.)[-1] for tree in (body,fixed))
                assert a is not None and b is not None,(key,pt,dp,a,b)
                return b-a
            if slide:
                basis=turn(0,-16.)[:3,:3]
                for z in (-2.8,2.8):
                    for x in (1.33,2.2):
                        for sign in (-1.,1.):
                            gaps.append(probe(basis@[x,0.,z],basis@[0.,sign,0.]))
                    seats.append(probe(basis@[1.12,0.,z],[-1.,0.,0.]))
                for sign in (-1.,1.):
                    # Resolve the two retaining lips independently at
                    # the widest part of the foot.
                    gap=probe(basis@[1.25,3.01*sign,0.],[1.,0.,0.])
                    assert .16<gap<.18
                q=(f.reshape(-1,3)-o)@basis
                depths.append(float(np.max(abs(q[q[:,0]<1.8,1]))-2.8))
            elif rock:
                for z in (-3.54,3.54):
                    for sign in (-1.,1.):
                        gaps.append(probe([18.18,0.,z],[0.,sign,0.]))
                # The floor lies behind the turning body. The body
                # remains below the proud rolled edge at both stops.
                seats.append(probe([19.,0.,0.],[-1.,0.,0.]))
                left=body.ray_cast(o+[18.8,0.,0.],(-1.,0.,0.),9.)[-1]
                assert left
                depths.append(left+.27)
            else:
                for y in (-3.,3.):
                    for z in (-.5,-1.3):
                        for sign in (-1.,1.):
                            gaps.append(probe([0.,y,z],[sign,0.,0.]))
                    seats.append(probe([0.,y,-.5],[0.,0.,1.]))
                depths.append(4.4+float((f[:,:,2]-o[2]).max()))
        lo,hi=min(gaps),max(gaps)
        low,high=min(seats),max(seats)
        assert .117<lo<=hi<.54,(key,lo,hi)
        assert .069<low<=high<4.3,(key,low,high)
        assert min(depths)>(.57 if slide else 1.1 if rock else 4.36),(key,depths)
        self.notes[key].update(min_gap_mm=lo,max_gap_mm=hi,
               side_probes=len(gaps),floor_probes=len(seats),floor_mm=[low,high],
               retention_mm=min(depths))
        return paths

    def stick(self,pre):
        """All six contacts in each grip, simultaneous hat motion and
        complete pitch/roll sweep with every subordinate control pose.
        The duck seal and drilled bearing regions are the only bearing
        allowances. The limits are those of the independent P-10b jig.
        """
        pitch=pre+'stick_pitch_roll'
        roll=pre+'stick_roll'
        up=pre+'trim_pitch'
        side=pre+'trim_roll'
        parents=self.parent
        assert parents[self.name[roll]]==self.name[pitch]
        assert parents[self.name[side]]==self.name[up]
        assert np.linalg.norm(self.center(up)-self.center(side))<.001
        root=self.center(roll)
        assert np.linalg.norm(self.center(pitch)-root)<.001
        elev=self.sweep(pitch,23,0,22.,-11.)
        bank=self.sweep(roll,25,2,-24.,12.)
        hat=self.sweep(up,17,0,14.,-7.)
        trim=self.sweep(side,17,2,-14.,7.)
        nws=np.array([.54,-.05,-.84])
        runs={
            side:[t@q for t in hat for q in trim],
            pre+'stick_trigger':self.sweep(pre+'stick_trigger',17,0,-8.),
            pre+'radar_search':self.sweep(pre+'radar_search',27,0,26.,-13.),
            pre+'pitch_damper_cutoff':self.sweep(pre+'pitch_damper_cutoff',17,0,6.),
            pre+'weapon_release':self.sweep(pre+'weapon_release',27,stroke=(0.,-2.6,0.)),
            pre+'nosewheel_steering':self.sweep(pre+'nosewheel_steering',17,
                                        stroke=-1.5*nws/np.linalg.norm(nws))}
        tilt=np.array([0.,.88372,.468])
        tilt/=np.linalg.norm(tilt)
        grip=self.xyz(roll)
        grouped={}
        for key,poses in runs.items():
            parent=up if key==side else key
            assert parents[self.name[parent]]==self.name[roll]
            piece=self.xyz(key)
            contacts=[]
            extents=[]
            origin=self.center(key)
            others=bvh(np.concatenate([self.xyz(k) for k in runs if k!=key])-origin)
            shell=bvh(grip-origin)
            local=[]
            for i,t in enumerate(poses):
                data=self.move(piece,t)-origin
                mobile=bvh(data)
                assert not mobile.overlap(others),(key,i)
                hits=mobile.overlap(shell)
                assert len(hits),(key,i,'unseated')
                q=bearing_points(data,grip-origin,hits)
                x,y,z=q.T
                r=np.linalg.norm(q,axis=1)
                name=key.removeprefix(pre)
                if name=='trim_roll':
                    assert np.max(abs(q@tilt))<1.4 and r.max()<12.7
                elif name=='weapon_release':
                    assert y.max()<0 and r.max()<6
                elif name=='stick_trigger':
                    pin=(np.hypot(y,z)<1.66)&(abs(x)<6)
                    assert pin.any() and (~pin).any(),(key,i)
                    assert abs(y).max()<3.5 and r.max()<8
                elif name=='radar_search':
                    assert np.max(abs(y-.5))<.001 and np.hypot(x,z).max()<1.8
                elif name=='nosewheel_steering':
                    assert r.max()<5.2
                else:
                    assert name=='pitch_damper_cutoff'
                    assert np.hypot(y,z).max()<1.76 and abs(x).max()<4.31
                local.append(data+origin-root)
                contacts.append(len(q))
                extents.append(float(r.max()))
            local=np.stack(local)
            lo=local.min((0,1,2))
            hi=local.max((0,1,2))
            grouped[key]=(local,(hi+lo)*.5,float(np.linalg.norm(hi-lo)*.5))
            info=dict(contact_points=sum(contacts),min_seated_points=min(contacts),
                local_poses=len(local),reach_mm=max(extents),
                combinations=len(elev)*len(bank)*len(local))
            self.notes[key].update(info)
            if key==side:self.notes[up].update(info)
        self.gimbal(pre,grip,root,elev,bank,grouped)

    def gimbal(self,pre,grip,root,elev,bank,grouped):
        roll=pre+'stick_roll'
        pitch=pre+'stick_pitch_roll'
        ids=[self.name[k] for k in (pitch,roll,pre+'trim_pitch',*grouped)]
        panel='Pilot_Panels' if pre=='front_' else 'Instructor_Panels'
        boot=np.array([p.node==panel and p.material.startswith('MS25451 |')
                       for p in self.m.parts])[self.m.owner]
        socket=bvh(self.m.tri[boot]-root)
        rigid=~(boot|np.isin(self.tags,ids))
        obstacles=self.m.tri[rigid]-root
        maximum=max(np.linalg.norm(grip-root,axis=2).max(),
                    max(np.linalg.norm(c)+r for _,c,r in grouped.values()))
        near=obstacles[intersecting(obstacles,-maximum,maximum)]
        fixed=bvh(near)
        assert len(near) and np.count_nonzero(boot)>200
        seated=[]
        reach=[]
        for i,a in enumerate(elev):
            for j,b in enumerate(bank):
                q=a@b
                assert np.linalg.norm(self.move(root,q)-root)<.001
                body=self.move(grip,q)-root
                tree=bvh(body)
                hits=tree.overlap(fixed)
                assert not hits,(roll,i,j,hits[:4])
                contacts=tree.overlap(socket)
                assert contacts,(roll,i,j,'open seal')
                radius=float(np.linalg.norm(body[np.asarray(contacts)[:,0]],axis=2).max())
                assert radius<17.61,(roll,i,j,radius)
                seated.append(len(contacts))
                reach.append(radius)
                for key,(data,centroid,r) in grouped.items():
                    # The sphere encloses the complete child sweep, even
                    # both axes and intermediate states of the trim hat.
                    center=self.move(centroid+root,q)-root
                    for wall in (fixed,socket):
                        if wall.find_nearest(center,r+.002)[0] is not None:
                            for n,faces in enumerate(data):
                                trial=bvh(self.move(faces+root,q)-root)
                                assert not trial.overlap(wall),(key,i,j,n)
        for key in (pitch,roll):
            self.notes[key].update(combinations=len(seated),seal_mm=max(reach),
                         min_seated_contacts=min(seated),seal_contacts=sum(seated))


def verify_hotas(model,observed=None):
    """Check the installed pilot and instructor with signed local paths."""
    rig=Flight(model,observed)
    for pre,panel in (('front_',''),('rear_','rear_')):
        rig.stick(pre)
        rig.power(pre,panel)
        rig.gear(panel)
        rig.palm(panel)
        for side in ('l','r'):
            rig.pedals(pre,side)
    assert len(rig.notes)==56
    if observed is not None:
        for key,row in rig.notes.items():
            assert row['measured']==len(observed[key]['frames'])>=2,key
    return rig.notes
