"""Northrop mechanism witnesses measured on the installed, exported model.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The geometry and the matrices are independently measured in glTF millimetres.
A second run accepts the matrices recorded by the offline reviewer, including
the passive braces, both commands for the linked grips and the spring shoe.
"""
import numpy as np
from trim_checks import Rig, bvh, clearance, intersecting, turn


def point(frame):
    return frame[:3,3]*1000


def packet_matrix(flat):
    pose=np.reshape(flat,(4,4)).T.copy()
    pose[:3,3]*=1000
    return pose


def local(frame):
    pose=frame.copy()
    pose[:3,3]*=1000
    return pose


def delta(pivot,degrees):
    result=turn(0,degrees)
    result[:3,3]=pivot-result[:3,:3]@pivot
    return result


def proved(key,actual,expected):
    error=np.abs(actual-expected)
    assert error[:3,:3].max()<.000002 and error.max()<.002,(key,error)
    return actual


def bearing(labels,inner,outer,center,spans,limits=(.075,1.05),axis=0):
    offset=np.eye(3)[axis]
    a,b=clearance(inner,outer,[center+offset*k for k in spans],axis,0)
    assert limits[0]<a<=b<limits[1],(labels,center,a,b)
    return a,b


def clear(name,step,moving,obstruction):
    hits=moving.overlap(obstruction)
    assert not hits,(name,step,len(hits),hits[:4])


class Seat(Rig):
    def __init__(self,model,stem,states):
        super().__init__(model,states['shafts'] if states else None)
        self.station=stem
        self.flight=states['seats'][stem] if states else None
        self.pre=stem.lower()+'_'
        self.eye=np.array([0.,130.,1430.]) if stem=='Rear' else np.zeros(3)
        self.brace='EjectionSeat_braces_'+stem
        self.name[self.brace]=self.brace
        helper=next(n for n in model.nodes if n['name']==self.brace)
        link=helper['extras']
        assert link['ocs_grip_driver']==self.pre+'ejection_handgrip_l'
        assert link['ocs_unlock_deg']==12 and link['ocs_rise_deg']==41
        assert self.parent[self.brace]=='EjectionSeat_'+stem
        keys=('hbu_release','hbu_squeeze','seat_adjust','shoulder_harness_lock',
              'ejection_handgrip_l','ejection_handgrip_r','firing_trigger_l','firing_trigger_r')
        moving=[self.brace]+[self.name[self.pre+k] for k in keys]
        assert len(moving)==9,moving
        hull=intersecting(model.tri,self.eye+[-305,-850,-445],self.eye+[305,-431,34])
        self.fixed=bvh(model.tri[hull&~np.isin(self.tags,moving)])

    def at(self,key,x,y,z):
        center=self.center(key)
        assert np.max(abs(center-self.eye-[x,z,-y]))<.002,(key,center-self.eye)
        return center

    def read(self,key,pose,field,entry):
        if entry is None:return pose
        original=local(self.m.transforms[self.name[key]])
        return proved(key,packet_matrix(entry[field])@np.linalg.inv(original),pose)

    def suit(self):
        """The seat-mounted disconnect has a spring-loaded blanking lid.
        Test the moving journal against its real pin and both fixed ears.
        At full travel an inserted straight plug must see an open bore."""
        key=self.pre+'anti_g_dust_cap'
        pivot=self.at(key,-181,-73.55,-315.9)
        assert self.extras[key]['ocs_spring_rest']==0
        fixed=bvh(self.near(pivot,57,key))
        faces=self.xyz(key)
        matrices=self.matrices(key,108,0,-107)
        count=self.notes[key]['measured']
        gaps=[]
        for i,pose in enumerate(matrices):
            moving=bvh(self.move(faces,pose))
            clear(key,i,moving,fixed)
            gaps.extend(bearing(key,fixed,moving,pivot,[-3.,-.043,3.],(.22,.52)))
        closed=bvh(faces)
        seal=[]
        for angle in np.arange(24)*np.pi/12:
            # Start inside the annular lip. Higher up, the spring clamp
            # and hinge roots emerge from this same section.
            origin=self.eye+[-181+11*np.cos(angle),-313.62,56-11*np.sin(angle)]
            base=fixed.ray_cast(origin,(0,-1,0),25.)[-1]
            lid=closed.ray_cast(origin,(0,-1,0),25.)[-1]
            assert base and lid
            seal.append(lid-base)
            p=self.eye+[-181+7*np.cos(angle),-313.,56-7*np.sin(angle)]
            assert moving.ray_cast(p,(0,-1,0),80.)[0] is None
        assert .2<min(seal)<=max(seal)<.3,(key,seal)
        if self.flight:
            for index,label in ((0,'idle'),(-1,'lift')):
                self.read(key,matrices[index],label,self.flight['suit'])
            self.read(key,matrices[0],'release',self.flight['suit'])
        # The live line ends at a stationary valve on the console.
        # Measure the insertion of the locating lip into the panel.
        frame=self.eye+[-268,-533,16.57 if self.station=='Rear' else 83.25]
        region=intersecting(self.m.tri,frame-28.,frame+28.)
        seat=self.tags=='EjectionSeat_'+self.station
        northrop=np.array([p.material=='Northrop | Improved seat'
                           for p in self.m.parts])[self.m.owner]
        supply=northrop&~seat
        valve=self.m.tri[region&supply]
        block=bvh(valve)
        cover=bvh(self.m.tri[region&~northrop])
        # A solid cap behind the panel passes interior culling. Recover
        # its mounting plane from the *surviving* eight pierced walls
        # and test every edge near its ends and at its midpoint. Check
        # the nine interior sections too, including the actual cap on
        # builds where it has not been removed.
        ring=valve-frame
        wall=ring[np.ptp(ring[:,:,0],axis=1)>24.]
        assert len(wall)==16,(key,len(wall))
        rim=wall[np.sum(wall[:,:,0]<-14.,axis=1)==2]
        assert len(rim)==8
        ends=rim[rim[:,:,0]<-14.].reshape(8,2,3)
        edge,uses=np.unique(ends.reshape(-1,3),axis=0,return_counts=True)
        assert len(edge)==8 and np.all(uses==2)
        assert np.max(abs(edge[:,0]+14.11))<.002
        target=np.array([[0.,z,x] for z,x in (
            (-13.5,-11),(-13.5,11),(-7.7,-17),(-7.7,17),
            (3.4,-17),(3.4,17),(7.72,-11),(7.72,11))])
        assert np.min(np.linalg.norm(edge[:,None,1:]-target[None,:,1:],axis=2),axis=1).max()<.002
        back=-edge[:,0].mean()
        sections=[]
        for u,v in ends:
            for f in (.02,.5,.98):
                p=(1-f)*u+f*v
                d=cover.ray_cast(frame+[0,p[1],p[2]],(-1,0,0),24.)[-1]
                assert d and .11<-p[0]-d<1.15,(key,p,d)
                sections.append(-p[0]-d)
        depth=[]
        for x in (-9,0,9):
            for h in (-5,0,5):
                p=frame+[0,h,x]
                cap=block.ray_cast(p,(-1,0,0),24.)[-1]
                if cap is not None:
                    assert abs(back-cap)<.002
                d=cover.ray_cast(p,(-1,0,0),24.)[-1]
                assert d and .11<back-d<1.15,(key,back,d)
                depth.append(back-d)
        # The fixed supply stays with the valve while the receiver
        # belongs to the chair. The two meet inside the female swivel.
        port=self.eye+[-205,-256,168]
        local=intersecting(self.m.tri,port-28.,port+28.)
        plug=bvh(self.m.tri[local&supply])
        socket=bvh(self.m.tri[local&seat])
        clear(key,'seat disconnect',plug,socket)
        coupling=bearing(key,plug,socket,port,[-5.86,0.,4.71],(.34,1.09),1)
        origin=port+[0,6.71,0]
        face=plug.ray_cast(origin,(0,-1,0),9.)[-1]
        lip=socket.ray_cast(port+[11.21,-8.,0],(0,1,0),9.)[-1]
        assert face and lip and 14.71-face-lip>10.8,(key,face,lip)
        self.save(key,len(matrices),gaps,144*len(matrices),count,cap_rays=len(seal),
                  seal_gap_mm=min(seal),supply_sections=len(depth),rim_samples=len(sections),
                  valve_insert_mm=min(depth+sections),
                  coupling_radial_rays=144,coupling_clearance_mm=list(coupling),
                  coupling_engagement_mm=14.71-face-lip)

    def save(self,key,count,gaps,samples,measured,**kwargs):
        self.notes[key]=dict(positions=count,packets=measured,
            radial_samples=int(samples),min_gap_mm=min(gaps),max_gap_mm=max(gaps),**kwargs)

    def switches(self):
        for item,sign,size,height,x,z,stroke,gap in [
                ('seat_adjust',1,17,1.09,239,-646,18.,(.14,1.35)),
                ('shoulder_harness_lock',-1,24,1.69,-239,-647,32.78,(.23,2.61))]:
            key=self.pre+item
            pivot=self.at(key,x,267,z)
            matrices=self.matrices(key,2*size+1,0,2*sign*size,.5)
            samples=self.notes[key]['measured']
            faces=self.xyz(key)
            gaps=[]
            for i,pose in enumerate(matrices):
                mobile=bvh(self.move(faces,pose))
                clear(key,i,mobile,self.fixed)
                for c in self.braces:
                    clear(key,i,mobile,c)
                gaps.extend(bearing(key,mobile,self.fixed,pivot,
                                    [height-.07,height],gap,1))
            # Original glTF -Z is forward. At full deflection the
            # centroid of the grip must move in the documented direction.
            tip=pivot+[0,stroke,0]
            witness=[float(self.move(tip,pose)[2]-tip[2]) for pose in matrices[::len(matrices)-1]]
            assert sign*witness[0]<-5.2 and sign*witness[1]>5.2,(item,witness)
            if self.flight:
                labels=('DOWN','UP') if sign==1 else ('AUTO','LOCK')
                for j,label in zip((0,-1),labels):
                    self.read(key,matrices[j],label,self.flight['switches'])
            self.save(key,len(matrices),gaps,96*len(matrices),samples,
                      tip_aft_mm=witness,brace_pairs=len(self.braces)*len(matrices))

    def hands(self):
        """Both inputs must drive both supports and grips, never the other seat."""
        center=self.at(self.brace,0,157,-739)
        profile=self.xyz(self.brace)
        self.braces=[]
        brace_gaps=[]
        runs=self.flight['runs'] if self.flight else {}
        for side,sign in [('l',-1),('r',1)]:
            key=self.pre+'ejection_handgrip_'+side
            peer=self.extras[key]['ocs_linked_control']
            trigger=self.pre+'firing_trigger_'+side
            assert self.extras[peer]['ocs_linked_control']==key
            assert self.extras[trigger]['ocs_grip_required']==key
            assert self.parent[self.name[trigger]]==self.name[key]
            arm=self.at(key,sign*220,127,-650)
            pin=self.at(trigger,sign*220,143,-662)
            grip=self.xyz(key)
            finger=self.xyz(trigger)
            traced=runs[key] if self.flight else [None]*64
            assert len(traced)==64
            gaps=[]
            for angle,row in enumerate(traced):
                if row:assert row['degree']==angle
                fraction=max(angle-12,0)/51
                pose=self.read(self.brace,delta(center,41*fraction),'pair',row)
                if angle<=12:proved('lost motion',pose,np.eye(4))
                else:
                    # Forward lip comes up and aft. The two matching
                    # angular schedules prove the same lock on either side.
                    lip=center+[0,17,-188]
                    assert self.move(lip,pose)[1]>lip[1]
                    assert self.move(lip,pose)[2]>lip[2]
                if side=='l':
                    brace=bvh(self.move(profile,pose))
                    self.braces.append(brace)
                    clear(self.brace,angle,brace,self.fixed)
                    brace_gaps.extend(bearing(key,self.fixed,brace,center,
                                              [-259.2,-253.9,253.9,259.2]))
                brace=self.braces[angle]
                actual=self.read(key,delta(arm,angle),'left',row)
                self.read(peer,delta(self.center(peer),angle),'right',row)
                follows=self.read(trigger,delta(arm,angle),'blade',row)
                hand=bvh(self.move(grip,actual))
                blade=bvh(self.move(finger,follows))
                for member,t in [(key,hand),(trigger,blade)]:
                    clear(member,angle,t,self.fixed)
                    clear(member,angle,t,brace)
                gaps.extend(bearing(key,self.fixed,hand,arm,[-13.1,13.1]))
            self.save(key,64,gaps,64*96,64*int(bool(self.flight)),lock_deg=63)
            # A trigger only moves while the raised handle remains locked.
            # Replay that motion about the pin in the unfurled grip.
            traces={}
            if self.observed is not None:
                samples=self.observed[trigger]
                initial=local(self.m.transforms[self.name[trigger]])
                undo=np.linalg.inv(delta(arm,63))
                for val,sample in zip(samples['values'],samples['frames'],strict=True):
                    traces[val]=undo@packet_matrix(sample)@np.linalg.inv(initial)
                assert 0 in traces and 1 in traces
            gaps=[]
            hand=bvh(grip)
            raised=delta(arm,63)
            samples=np.union1d(np.linspace(0,1,39),list(traces))
            for val in samples:
                proper=delta(pin,val*3.8)
                pose=proved(trigger,traces.get(val,proper),proper)
                blade=bvh(self.move(finger,pose))
                clear(trigger,val,blade,hand)
                gaps.extend(bearing(trigger,hand,blade,pin,[-5.8,5.8]))
                active=bvh(self.move(finger,raised@pose))
                clear(trigger,val,active,self.fixed)
                clear(trigger,val,active,self.braces[-1])
            self.save(trigger,len(samples),gaps,len(samples)*96,len(traces),parent_deg=63)
        self.save(self.brace,64,brace_gaps,64*4*48,len(runs)*64,
                  lost_motion_deg=12,brace_rise_deg=41,handgrip_lock_deg=63)

    def release(self):
        key=self.pre+'hbu_release'
        catch=self.pre+'hbu_squeeze'
        assert self.extras[key]['ocs_release_catch']==catch
        assert self.parent[self.name[catch]]==self.name[key]
        assert abs(self.extras[catch]['ocs_travel_mm']+1.42)<.00001
        center=self.at(key,-3.11,93.9,-727.84)
        origin=self.at(catch,-3.11,112.62,-727.84)
        yoke=self.xyz(key)
        shoe=self.xyz(catch)
        barrel=bvh(yoke)
        records=self.flight['hbu'] if self.flight else [None]*59
        assert len(records)==59
        depress=np.eye(4)
        depress[1,3]=-1.42
        gaps=[]
        for angle,row in enumerate(records):
            if row:assert row['angle']==angle
            body=self.read(key,delta(center,angle),'body',row)
            plate=self.read(catch,delta(center,angle)@depress,'held',row)
            arm=bvh(self.move(yoke,body))
            clear(key,angle,arm,self.fixed)
            gaps.extend(bearing(key,self.fixed,arm,center,[-16,16]))
            for shift in (plate,body):
                clear(catch,angle,bvh(self.move(shoe,shift)),self.fixed)
        self.save(key,len(records),gaps,96*len(records),59*int(bool(self.flight)),rise_deg=58)
        samples={}
        if self.observed is not None:
            chart=self.observed[catch]
            home=local(self.m.transforms[self.name[catch]])
            for v,pose in zip(chart['values'],chart['frames'],strict=True):
                samples[v]=packet_matrix(pose)@np.linalg.inv(home)
        values=np.union1d(np.linspace(0,1,72),list(samples))
        gaps=[]
        floors=[]
        for v in values:
            reference=np.eye(4)
            reference[1,3]=-1.42*v
            pose=proved(catch,samples.get(v,reference),reference)
            active=bvh(self.move(shoe,pose))
            clear(catch,v,active,barrel)
            for z in (-6.81,0,6.81):
                a=origin+[0,1.4,z]
                for ray in ([-1.,0,0],[1.,0,0]):
                    inside,outside=[q.ray_cast(a,ray,22.)[-1] for q in (active,barrel)]
                    gaps.append(outside-inside)
                inside,outside=[q.ray_cast(a,[0,-1.,0],6.)[-1] for q in (active,barrel)]
                floors.append(outside-inside)
                assert inside<1.+v*1.43
        assert .2<min(gaps)<=max(gaps)<.4
        assert .35<min(floors)<=max(floors)<2.12
        self.save(catch,len(values),gaps,len(gaps),len(samples),stroke_mm=1.42,
                  min_floor_mm=min(floors),max_floor_mm=max(floors))


def verify_seats(model,states=None):
    proof={}
    for station in ('Front','Rear'):
        rig=Seat(model,station,states)
        rig.hands()
        rig.switches()
        rig.release()
        rig.suit()
        assert len(rig.notes)==10
        proof.update(rig.notes)
    return proof


def attachment_graph(body):
    """Every isolated metal, plastic or rubber shell on the static seat
    must be carried by the seat itself or by one of the captive rollers.
    Find connected components before and after testing actual surfaces.
    Leave intentional concentric clearance to the bearing/strap tests."""
    from collections import defaultdict
    mesh=body.obj.data
    points=np.array([v.co[:] for v in mesh.vertices])*1000+np.asarray(body.pivot)
    faces=np.array([f.vertices[:] for f in mesh.loop_triangles])
    labels=mesh.attributes['seat_part'].data
    tags=[body.parts[labels[f.polygon_index].value] for f in mesh.loop_triangles]
    parent=list(range(len(mesh.vertices)))

    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return int(i)

    def pair(a,d):
        a,d=root(a),root(d)
        parent[max(a,d)]=min(a,d)

    for a,d,e in faces:
        pair(a,d)
        pair(a,e)
    shells=[root(a) for a in faces[:,0]]
    tris=points[faces]
    hull=bvh(tris)
    for i,j in hull.overlap(hull):
        if i>=j:continue
        if shells[i]!=shells[j]:
            pair(shells[i],shells[j])
        else:
            edge=np.linalg.norm(tris[i,:,None,:]-tris[j,None,:,:],axis=-1)
            assert edge.min()<.001,(body.name,tags[i],i,j,'self-intersection')
    assemblies=defaultdict(set)
    for tag,start in zip(tags,shells):assemblies[root(start)].add(tag)
    if body.name=='SuitLead':
        assert len(assemblies)==1,(body.name,assemblies)
        return dict(shells=len(set(shells)),attached_to='suit valve')
    main=root(shells[tags.index('bucket')])
    webbing=rollers=0
    for group,names in assemblies.items():
        if group==main:continue
        if len(names)==1 and next(iter(names)).endswith('webbing'):
            webbing+=1
        else:
            guides=sum(name.endswith(' roller') for name in names)
            assert guides,(body.rig.suffix,names,'unsupported hardware')
            rollers+=guides
    assert (webbing,rollers)==(4,6),(webbing,rollers)
    return dict(shells=len(set(shells)),
                bucket_carried=len({j for j in shells if root(j)==main}),
                roller_assemblies=rollers,straps=webbing)


def head_support(groups):
    """Sagittal sections of the upholstered bell and fastened crown.
    The forming jig uses nominal pad depths of 22–44 mm. Use the actual
    relaxed, subdivided surface for the engagement measurements."""
    shell=bvh(groups['canister'])
    pad=bvh(groups['head pad'])
    land=bvh(groups['breaker feet'])
    blade=bvh(groups['breaker blades'])
    support=[]
    thickness=[]
    for x in (-56,-28,.017,28,56):
        for z in (-141,-103,-58,-10,19,62,84):
            origin=(x,0,z)
            front=pad.ray_cast(origin,(0,-1,0),250.)[0]
            back=pad.ray_cast((x,-256,z),(0,1,0),150.)[0]
            seat=shell.ray_cast(origin,(0,-1,0),250.)[0]
            assert front and back and seat
            thickness.append(front.y-back.y)
            support.append(seat.y-back.y)
    assert min(support)>5 and 26<min(thickness) and 41<max(thickness)<45,(
        min(support),min(thickness),max(thickness))
    for lead in ('rear elbow','braided line'):
        assert bvh(groups[lead]).overlap(bvh(groups['fairlead']))
    for tube in ('rear lead','braided line'):
        assert bvh(groups[tube]).overlap(bvh(groups['line sockets']))
    assert not bvh(groups['rear lead']).overlap(bvh(groups['braided line']))
    feet=[]
    roots=[]
    for x in (-50,50):
        for dx in (-12,0,12):
            for y in (-249,-239,-216,-200):
                p=shell.ray_cast((x+dx,y,110),(0,0,-1),20)[0]
                q=land.ray_cast((x+dx,y,97),(0,0,1),12)[0]
                assert p and q,(x,dx,y)
                feet.append(p.z-q.z)
        for y in (-242,-236,-221,-211,-207):
            p=land.ray_cast((x,y,110),(0,0,-1),10)[0]
            q=blade.ray_cast((x,y,101),(0,0,1),10)[0]
            assert p and q,(x,y)
            roots.append(p.z-q.z)
    assert min(feet)>.65 and min(roots)>.55,(min(feet),min(roots))
    for key in ('breaker feet','breaker blades'):
        assert not bvh(groups[key]).overlap(pad)
    height=groups['breaker blades'][:,:,2].max()
    assert abs(height-138.5)<.001
    return dict(pad_sections=len(thickness),depth_mm=[min(thickness),max(thickness)],
                min_support_mm=min(support),mounts=len(feet),min_bedding_mm=min(feet),
                roots=len(roots),min_heel_mm=min(roots),crown_mm=float(height))


def service_lines(rig,groups):
    """Prove the two ends, attachment and actual fit of each crew lead.

    Parts are still identifiable here, even where the GLB merges the
    connections into the static seat body or the fixed console batch.
    """
    labels=[]
    for key,tri in groups.items():
        labels.extend([key]*len(tri))
    fixed=np.vstack(list(groups.values()))
    assembly=bvh(fixed)
    support={
        'breathing hose':{'Adel clamp','oxygen','oxygen socket'},
        'retention strap':{'strap pin','hose bracket'},
        'headset cord':{'headset jack','back ribs'},
        'oxygen socket':{'breathing hose','headset jack'},
        'suit line':{'suit valve','suit supply plug'},
        'suit hose':{'suit barrel','suit end'},
        'suit spring':{'suit barrel','suit clamp'}}
    if rig.suffix=='Front':
        support['gas line']={'gas coupling','drogue cover'}
    else:
        assert 'gas line' not in groups
    contacts={}
    for key,expected in support.items():
        hits=[j for _,j in bvh(groups[key]).overlap(assembly) if labels[j]!=key]
        touching={labels[j] for j in hits}
        assert touching==expected,(rig.suffix,key,touching,expected)
        contacts[key]=sorted(touching)
        if key=='breathing hose':
            clamps={fixed[j,:,2].mean() < -400 for j in hits if labels[j]=='Adel clamp'}
            assert clamps=={True,False}
    tube=bvh(groups['breathing hose'])
    band=bvh(groups['retention strap'])
    gaps=[]
    for y in (60.4,64.,68.,72.,75.6):
        for a in np.linspace(.001,np.pi-.001,25):
            axis=[np.cos(a),0.,np.sin(a)]
            u,v=[b.ray_cast((167,y,-611),axis,25.)[-1] for b in (tube,band)]
            assert u and v
            gaps.append(v-u)
    assert .75<min(gaps)<=max(gaps)<1.75
    return dict(contacts=contacts,oxygen_clamps=len(clamps),strap_samples=len(gaps),
                strap_min_mm=min(gaps),strap_max_mm=max(gaps))


def seat_detail(rig):
    """Record mechanical construction before batching discards face labels."""
    from contact_review import parallel
    from f5e_cockpit.ejection_seat import PAD,TILES,INSTALLED
    tiles={k:v for k,v in TILES.items() if k!='plate'}
    tiles.update(INSTALLED)
    carrier=rig.bodies['EjectionSeat']
    assert carrier.sewn_returns==10
    heads = {key:part.verify_heads() for key,part in rig.bodies.items() if part.flush}
    assert heads=={'EjectionSeat':46,'EjectionSeat_braces':8},(rig.suffix,heads)
    groups={}
    uv_count=0
    for item,body in rig.bodies.items():
        mesh=body.obj.data
        tags=mesh.attributes['seat_part'].data
        loops=mesh.loop_triangles
        tex=mesh.uv_layers.active.data
        uv=np.array([[tex[i].uv[:] for i in f.loops] for f in loops])
        # A valid, oriented UV triangle can still sample several
        # unrelated finishes if a local chart misses its atlas offset.
        pixel=(uv-[0,1])*[2048,-2048]
        lo,hi=pixel.min(1),pixel.max(1)
        matches=np.zeros(len(loops),int)
        for x,y,w,h in tiles.values():
            matches+=((lo>=[x+PAD,y+PAD])&(hi<=[x+w-PAD,y+h-PAD])).all(1)
        assert np.all(matches==1),(item,np.flatnonzero(matches!=1)[:10])
        def area(data):
            ab,ac=(data[:,1:]-data[:,:1]).transpose(1,0,2)
            return ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
        failures=np.flatnonzero(area(uv)*area(uv.astype('f2').astype('d'))<=0)
        assert not len(failures),(item,failures[:5])
        uv_count+=len(loops)
        for f in loops:
            tag=body.parts[tags[f.polygon_index].value]
            points=[body.pivot+mesh.vertices[i].co*1000 for i in f.vertices]
            groups.setdefault(tag,[]).append(points)
    groups={key:np.asarray(faces) for key,faces in groups.items()}
    union=np.vstack(list(groups.values()))
    twins=list(parallel(union))
    assert not twins,twins[:3]
    def part(key):return bvh(groups[key])
    straps={key:part(key+' webbing') for key in ('shoulder','lap')}
    cloth=bvh(np.vstack([groups[k+' webbing'] for k in straps]))
    fixed=np.vstack([v for k,v in groups.items() if not k.endswith('webbing') and k!='reel'])
    obstructions=cloth.overlap(bvh(fixed))
    assert not obstructions,(rig.suffix,obstructions[:4])
    # The short section inside each reel is the attachment. The two
    # metal guides retain clearance right around the fabric.
    entries=straps['shoulder'].overlap(part('reel'))
    ends=set(np.sign(groups['shoulder webbing'][i,:,0].mean()) for i,_ in entries)
    assert ends=={-1,1} and not straps['lap'].overlap(part('reel'))
    arbor=bvh(np.vstack([v for k,v in groups.items() if k.endswith(' roller')]))
    fit=[]
    for point,run,face in carrier.rollers:
        center=np.asarray(point)
        a,d=np.asarray(run),np.asarray(face)
        for offset in (-15.,0.,15.):
            origin=center+offset*np.cross(a,d)
            for angle in np.linspace(.034,np.pi-.034,33):
                ray=a*np.sin(angle)+d*np.cos(angle)
                inner,outer=[q.ray_cast(origin,ray,8.)[-1] for q in (arbor,cloth)]
                assert inner and outer,(rig.suffix,point,angle,offset)
                fit.append(outer-inner)
    assert len(fit)==10*3*33 and .06<min(fit)<=max(fit)<.67,(min(fit),max(fit))
    for strap in straps:
        cloth=groups[strap+' webbing']
        for i,j in straps[strap].overlap(straps[strap]):
            if i<j:
                distance=np.linalg.norm(cloth[i,:,None,:]-cloth[j,None,:,:],axis=-1)
                assert distance.min()<.001,(i,j)
    # The forged tang clears the link shank and is captive below the
    # stud head. Check that each stud is physically bedded in the key.
    tangs=part('shoulder tangs')
    posts=part('link stud')
    assert not tangs.overlap(part('lap catch')) and not tangs.overlap(posts)
    assert not tangs.overlap(part('anchor'))
    captive=posts.overlap(part('anchor'))
    assert set(np.sign(groups['link stud'][i,:,0].mean()) for i,_ in captive)=={-1,1}
    # The shoulders of the male blade have a relief at both corners.
    # Verify the blade actually enters the female fitting in section.
    tongue,receiver=part('Koch tongue'),part('Koch receiver')
    sections=[]
    for center,direction,normal in carrier.koch:
        for x in (-11,-6,0,6,11):
            start=np.asarray(center)+[x,0,0]
            a=tongue.ray_cast(start+9*np.asarray(direction),-direction,10)[-1]
            b=receiver.ray_cast(start-2*np.asarray(direction),direction,10)[-1]
            assert a and b and 11-a-b>3.8,(x,a,b)
            sections.append(11-a-b)
    assert len(sections)==10
    clearances={}
    pad=part('Nomex cushion')
    for key in ('shoulder webbing','lap webbing','lap catch','anchor'):
        samples=np.unique(groups[key].reshape(-1,3),axis=0)
        gaps=[]
        for p in samples[(samples[:,2]<-715)&(samples[:,1]>-5)]:
            floor=pad.ray_cast([p[0],p[1],-700.],[0,0,-1])[0]
            assert floor is not None
            gaps.append(p[2]-floor.z)
        assert 0<min(gaps)<5,(rig.suffix,key,min(gaps))
        clearances[key]=float(min(gaps))
    return dict(half_triangles=uv_count,single_tile_triangles=uv_count,flush_heads=heads,
                parallel_overlaps=len(twins),
                receiver_sections=len(sections),min_koch_insertion_mm=min(sections),
                returns=len(carrier.rollers),radial_samples=len(fit),
                min_roller_mm=min(fit),max_roller_mm=max(fit),
                cushion_clearance_mm=clearances,support=attachment_graph(carrier),
                supply=attachment_graph(rig.bodies['SuitLead']),
                head=head_support(groups),services=service_lines(rig,groups))
