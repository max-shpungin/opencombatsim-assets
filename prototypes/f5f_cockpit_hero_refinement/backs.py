# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""R6 rigid fit. Reclaim buried contact surfaces, never move a retained corner.

Use millimetres in the common glTF frame. The candidate list is determined
by the physical cabin and the facing of fixed opaque stock. Moving controls,
heads, removable hoods, glass, pupils and view frusta cannot hide anything.
A second test uses only surviving triangles and can veto any cut. Recheck
the additional stored inspection origins in that test, including both feet.
"""
import sys, json, subprocess, hashlib
from pathlib import Path
import numpy as np

P=Path(__file__).resolve().parent
OUT=P/'_renders/pass2'
sys.path.insert(0,str(P))
sys.dont_write_bytecode=True
from layout import intercom

if 'bpy' in sys.modules:
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector

STATIC=('Pilot_Panels','Pilot_Fittings','Instructor_Panels','Instructor_Fittings',
        'Intercockpit_Bulkhead','WindscreenBow_Front','CockpitTub_Front','CockpitTub_Rear')
PAINT={'F2_Finishes','F2_hardware_Paint_PBR','Northrop_Albedo_PBR','E3_shell_Paint_PBR'}
STATIONS=np.array([[0,0,0],[0,130,1430]])
HOODS=('PilotCanopy_Frame','InstructorCanopy_Frame')
GROUPS=(STATIC,('EjectionSeat_Front',),('EjectionSeat_Rear',),*((n,) for n in HOODS))
PRIOR=P/'installation_review.json'
GEOMETRY=OUT/'supports.npz'
REPORT=OUT/'backplates.json'


def sphere(n):
    i=np.arange(n)
    y=1-2*(i+.5)/n
    r=np.sqrt(1-y*y)
    return np.column_stack((r*np.cos(i*2.3999632297),y,r*np.sin(i*2.3999632297)))


def shell(a,nodes):
    ns=a.doc['nodes']
    parents={child:i for i,n in enumerate(ns) for child in n.get('children',[])}
    def offset(name):
        total=np.zeros(3)
        i=next(i for i,n in enumerate(ns) if n['name']==name)
        while i is not None:
            part=ns[i]
            assert not any(k in part for k in ('rotation','scale','matrix'))
            total+=np.asarray(part.get('translation',[0,0,0]))*1000
            i=parents.get(i)
        return total
    data={}
    for k,pr in a.parts.items():
        if not isinstance(k,tuple) or k[0] not in nodes:
            continue
        if a.doc['materials'][pr['material']].get('alphaMode','OPAQUE')!='OPAQUE':
            continue
        v,n,t,f=a.unpack(k)
        valid=np.full(len(f),k[1] in PAINT)
        if k[0]=='Pilot_Panels' and k[1] in ('F2_Finishes','F2_hardware_Paint_PBR'):
            valid&=~intercom(v,k[1])[f].any(1)
        if k[0] in ('Pilot_Fittings','Instructor_Fittings') and k[1]=='F2_Finishes':
            # Retain the complete foreground inlays and every miniature
            # corner regardless of sampled visibility behind the bezel.
            first=0
            for name,length in pr['extras']['source_runs']:
                if name in ('F-2 flight miniature','FS_37875_INSIGNIA_WHITE'):
                    valid[first:first+length]=False
                first+=length
            assert first==len(valid)
        if k[0] in HOODS and k[1]!='E3_shell_Paint_PBR':
            valid[:]=False
        xyz=v[f]+offset(k[0])
        if k[0] in ('Pilot_Fittings','Instructor_Fittings'):
            # Along the tapered edge, the outboard lips remain visible
            # exactly level with the plate. Keep both pilot and rear pairs.
            local=xyz-STATIONS[int(k[0]=='Instructor_Fittings')]
            outer=np.abs(local[:,:,0]).max(1)>418
            elbow=np.abs(local[:,:,2]+700).min(1)<25
            valid&=~(outer&elbow&(np.ptp(local[:,:,1],1)<.01))
        if k[0] in ('Pilot_Panels','Instructor_Panels',*HOODS) and k[1]=='E3_shell_Paint_PBR':
            # The upper lip of the gasket sits on the panel assembly,
            # above the sheet on the tub. Its sidewall closes the last
            # slanting ray between the lower fold and the hinged hoop.
            valid&=~((np.abs(xyz[:,:,0]).max(1)>445)&(xyz[:,:,1].max(1)>-228))
        if k[0] in ('CockpitTub_Front','CockpitTub_Rear'):
            # An outward face on the turned edge of the sill can be out
            # of sight from both seats and still be the sole barrier to
            # sunlight. Keep its full length, including the tapered nose.
            local=xyz-STATIONS[int(k[0]=='CockpitTub_Rear')]
            rim=(np.abs(local[:,:,0]).max(1)>417)&(local[:,:,1].max(1)>=-236.01)
            valid&=~rim
            if k[0]=='CockpitTub_Rear':
                # Keep the working inner wall of both corner posts along
                # the full transition down to the toe of the chine.
                x,y,z=local.transpose(2,0,1)
                post=((abs(x)>370.)&(z<-992.)&(z>-1029.)).all(1)
                web=(abs(x).min(1)<=397.01)&(y.min(1)<-700.)
                valid&=~(post&web)
                # The two rear bracket folds are tangentially visible
                # along the inboard sill. Keep the outer walls and the
                # full roofs of the stampings on both sides.
                outside=(abs(x).min(1)>392.9)&(abs(x).max(1)<440.1)
                level=((z>299.)&(z<306.)).all(1)&(y.min(1)>-291.)
                lower=((z>341.)&(z<359.)).all(1)&(y.min(1)>-363.)
                valid&=~(outside&(level|lower))
        if k[0]=='Intercockpit_Bulkhead':
            # The outer returns screen the seat posts from the sun.
            # These 12 faces need not be visible from inside the cabin.
            skin=(np.abs(np.abs(xyz[:,:,0])-457)<.001).all(1)
            valid&=~skin
            # Keep all walls around both moving rocker pockets. Narrow
            # oblique apertures exist at intermediate angles of the hood.
            pocket=(xyz[:,:,2].max(1)>1630)&(xyz[:,:,2].min(1)<2170)
            side=(np.abs(xyz[:,:,0]).max(1)>325)&(xyz[:,:,1].min(1)<-60)
            valid&=~(pocket&side)
        data[':'.join(k)]=(xyz,valid)
    return data


def tree(tri):
    return BVHTree.FromPolygons(tri.reshape(-1,3).tolist(),
        np.arange(tri.size//3).reshape(-1,3).tolist(),all_triangles=True)


def blocker(b,o,d,limit):
    # Account for one-sided opaque paint. From the inside, walk past the
    # wrong side of a sheet. Only an outward face can prevent a cut showing.
    p=o+d*.004
    for i in range(12):
        p,n,idx,t=b.ray_cast(p,d,limit)
        if p is None:
            return 1.e6
        if n.dot(d)>.0001:
            return (p-o).length
        p=p+d*.004
    return 1.e6


def interior():
    extended=np.array([[x,y,z] for y in [215,0,-225,-500,-715]
                         for z in [-390,-75,250,595] for x in (-360,0,360)])
    occupied=sphere(34)*[285,230,330]+[0,-48,-110]
    q=np.vstack([occupied,extended])
    return np.vstack([q+s for s in STATIONS])


def points(tri):
    c=tri.mean(0)
    return np.vstack((c,.998*tri+.002*c,.499*(tri+np.roll(tri,1,0))+.002*c))


def blocked(b,o,dirs,limit):
    return all(blocker(b,o,d,limit)<limit for d in dirs)


def testview(b,o,eyes):
    for target in eyes:
        d=target-o
        if blocker(b,o,d.normalized(),d.length)>=d.length-.008:
            return False
    return True


def normals(tris):
    n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    return n/np.linalg.norm(n,axis=1)[:,None]


def inner_back(key,face,n):
    if key.split(':')[0] not in STATIC or key.split(':')[1]!='E3_shell_Paint_PBR':
        return False
    # The convex support of both crew envelopes plus the well, fore and
    # aft reflecting edges, and the full available width between sills.
    # No freestanding hoods, levers, instruments, seats or outer top edges.
    if face[:,1].max()>-66:
        return False
    c=face.mean(0)
    for offset in STATIONS:
        for r,mid in (([411,337,621],[0,14,-62]),([381,329,831],[0,-415,-135])):
            if (offset+mid-c)@n+np.abs(n)@r>=-1:
                return False
    return True


def measure(data):
    b=tree(np.vstack([q[0] for q in data.values()]))
    ds=sphere(60)
    dirs=[Vector(d) for d in ds]
    env=interior()
    elist=[Vector(q) for q in env]
    masks={}
    for key,(tri,valid) in data.items():
        norm=normals(tri)
        rank=masks[key]=np.zeros(len(tri),int)
        for j in np.where(valid)[0]:
            face=tri[j]
            n=norm[j]
            center=face.mean(0)
            o=Vector(center)
            # Consider also returns set into deeper portions of the
            # cockpit. A single outward-facing layer may be pruned only
            # underneath the tub where the *entire* interior volume lies
            # on its invisible side, with margin, below the sill.
            contact=blocker(b,o,Vector(n),1650)
            here=np.flatnonzero((env-center)@n>-.01)
            if contact>1610:
                if len(here) or not inner_back(key,face,n):
                    continue
            here=here[np.argsort(np.sum((env[here]-center)**2,1))]
            eyes=[elist[i] for i in here]
            # Most open surfaces are eliminated at the nearest point.
            if not testview(b,o,eyes[:12]):
                continue
            ps=[Vector(x) for x in points(face)]
            if any(not testview(b,p,eyes[:12]) for p in ps[1:4]):
                continue
            rays=[dirs[i] for i in np.flatnonzero(ds@n>.34)]
            deep=blocked(b,o,rays,302)
            if contact>315 and len(here) and not blocked(b,o,rays,1610):
                continue
            if not testview(b,o,eyes[12:]):
                continue
            probes=eyes[:9]+eyes[9::4]
            if any(not testview(b,p,probes) for p in ps[1:]):
                continue
            tier=1
            if deep:
                tier=2
                if all(blocked(b,p,rays,302) for p in ps[1:4]):
                    tier=4 if contact<18 else 3
            if len(here)==0:
                tier=max(3,tier)
            rank[j]=tier
    return masks


def certify(data,active,env):
    # No cyclic masking. Even removing *every* proposed triangle must
    # leave independent solid support behind each sampled face. A failed
    # proposal is restored. Further restorations only add solid material.
    b=tree(np.vstack([q[active[k]==0] for k,(q,_) in data.items()]))
    elist=[Vector(q) for q in env]
    for key,(tris,valid) in data.items():
        rank=active[key]
        norm=normals(tris)
        for j in np.flatnonzero(rank):
            face=tris[j]
            n=norm[j]
            center=face.mean(0)
            eyes=[elist[i] for i in np.flatnonzero((env-center)@n>-.01)]
            if ((blocker(b,Vector(center),Vector(n),1650)>=1650 and
                     (eyes or not inner_back(key,face,n))) or
                    any(not testview(b,Vector(p),eyes) for p in points(face))):
                rank[j]=0


def extra_origins(a):
    # Capacities of both head volumes and the actual apertures of the
    # mirrors. Use a light-independent geometric test, never screen space.
    rng=np.random.default_rng(1357)
    scale=np.r_[np.ones(218),rng.random(165)**(1/3)]
    v=sphere(len(scale))*scale[:,None]*[313,258,366]+[0,-48,-92]
    origins=[v+s for s in STATIONS]
    import witness
    angles=[]
    for seat in (0,1):
        for tag in ('closed','mid','raised','inboard','firstStop'):
            for p,_,_ in witness.poses(seat,False,tag).values():
                angles.append(STATIONS[seat]+[p[0],p[2],-p[1]])
    origins.append(angles)
    from check_pass3 import Export
    model=Export(a.encode(),read_art=False)
    for k in a.parts:
        if k[1]!='Silvered mirror':
            continue
        t=model.transforms[k[0]]
        loc=a.unpack(k)[0]@t[:3,:3].T+t[:3,3]*1000
        for flank in (-1,1):
            side=loc[loc[:,0]*flank>0]
            origins.extend([side,side.mean(0,keepdims=True)])
    # Complete the geometric test in the working region between the
    # pilot's face and the panel and around the high and low sight lines.
    for j in (93,653):
        v=sphere(303+j%7)*[321,250,370]+[0,-58,-88]
        v[:,0]*=-1 if j==93 else 1
        origins.extend([v+s for s in STATIONS])
    # Keep the oblique volume from the separate shell test as a
    # regression set. Include the complete original sample. No face ids,
    # visible pixels or camera directions determine the restoration.
    rng=np.random.default_rng(51361)
    radii=np.r_[np.ones(316),rng.random(417)**(1/3)]
    v=sphere(len(radii))[:,[2,0,1]]*radii[:,None]*[302,246,355]+[0,-42,-97]
    origins.extend([v+s for s in STATIONS])
    # Pupils at the edge of a normal scan and occupied footwell at
    # the depth of the rudder horns, including both maintenance bays.
    for seat in STATIONS:
        origins.append(np.array([[x+ipd,y,z] for x in (-96,-40,0,40,96)
                        for y in (-75,-20,0,40) for z in (-130,-60,0,50)
                        for ipd in (-32,32)])+seat)
        origins.append(np.array([[x,y,z] for x in (-147,-94,0,94,147)
                        for y in (-745,-556,-430,-301) for z in (-921,-895,-863)])+seat)
        other=np.random.default_rng(14911)
        shift=sphere(691)[:,[1,2,0]]*other.uniform(.64,1,(691,1))
        origins.append(seat+shift*[294,246,353]+[0,-42,-99])
        origins.append(seat+np.array([[x,y,z] for x in (-116,-52,52,116)
                         for y in (-691,-494,-365) for z in (-907,-880)]))
    return np.unique(np.vstack(origins),axis=0)


def backing_votes(data,active,env):
    # Prefer an entire plate over removing its many smaller neighbours.
    # First reject proposals that are directly visible even on the uncut
    # model. A simultaneous trial can otherwise free a large common wall
    # and hence unnecessarily retain every screw and return behind it.
    b=tree(np.vstack([t for t,_ in data.values()]))
    eye=[Vector(x) for x in env]
    ids=[(k,j) for k,(t,_) in data.items() for j in range(len(t))]
    votes={}
    for key,(tri,_) in data.items():
        rank=active[key]
        normal=normals(tri)
        for j in np.flatnonzero(rank):
            face=tri[j]
            n=normal[j]
            center=face.mean(0)
            near=[eye[i] for i in np.flatnonzero((env-center)@n>-.01)]
            if any(not testview(b,Vector(x),near) for x in points(face)):
                rank[j]=0
                continue
            ray=Vector(n)
            point=Vector(center)+ray*.004
            for i in range(12):
                point,d,idx,_=b.ray_cast(point,ray,1650)
                if point is None:
                    break
                if d.dot(ray)>.0001:
                    target=ids[idx]
                    votes[target]=votes.get(target,0)+1
                    break
                point=point+ray*.004
    for (key,j),total in votes.items():
        if total>=2:
            active[key][j]=0


def moving_env(names,origins):
    # Use the rigid hood's own solid casting as its only support. Transform
    # the eyes to its frame for both ends, the middle and intermediate
    # stations. This includes raised hoods, even though their load paths
    # are different. Keep all glass, mirrors, moving pins and bearings.
    if names[0] not in HOODS:
        return origins
    sys.path.insert(0,str(P.parent/'p11_f5f_rear_station_assembled_2seat'))
    from hood_audit import rigid,LIMIT
    # Include both sides of each interval, the moving midpoints and the
    # near-limit attitudes of the installed audit. Long skirt edges are
    # particularly sensitive to a small change in the angle of the hood.
    field=[]
    for j in range(1,21):
        matrix=rigid(names[0],(j-.5)*LIMIT/20,True)
        source=origins if j in (1,10,20) else np.vstack((interior(),origins[j%12::12]))
        field.append((source-matrix[:3,3])@matrix[:3,:3])
    for j in range(21):
        matrix=rigid(names[0],j*LIMIT/20,True)
        source=origins if j%10==0 else np.vstack((interior(),origins[j%16::16]))
        field.append((source-matrix[:3,3])@matrix[:3,:3])
    return np.unique(np.vstack(field),axis=0)


def solve(j):
    # Each body can only occlude itself. Compute bodies independently.
    names=GROUPS[j]
    poses=json.loads(PRIOR.read_bytes())['run']['frames']
    witness=np.unique([p['eye_rfu_mm'] for p in poses.values()],axis=0)[:,[0,2,1]]*[1,1,-1]
    with np.load(GEOMETRY) as src:
        env=moving_env(names,np.vstack((interior(),witness,src['additional'])))
        data={key:(src[key],src['ok_'+key]) for key in src.files if key.split(':')[0] in names}
        active=measure(data)
        initial=sum(int(np.count_nonzero(q)) for q in active.values())
        if names[0] in HOODS:
            early=np.vstack((interior(),env[::79]))
        else:
            # All low and deep inspection angles plus the usual eyes.
            far=np.abs(env[:,2,None]-STATIONS[None,:,2]).min(1)
            early=np.vstack((env[(env[:,1]<-299)|(far>420)],witness,env[::13]))
        backing_votes(data,active,np.unique(early,axis=0))
        before=sum(int(np.count_nonzero(q)) for q in active.values())
        print('After common plates',names[0],before,flush=True)
        # A reinserted wall can change a grazing intersection at a
        # shared edge when the BVH is rebuilt. Certify the final set,
        # including every restoration, until the surviving stock is stable.
        while True:
            last=sum(int(np.count_nonzero(q)) for q in active.values())
            certify(data,active,env)
            retained=last-sum(int(np.count_nonzero(q)) for q in active.values())
            print('Restored on sweep',names[0],retained,flush=True)
            if not retained:
                break
        rows={k:[[int(i),int(q[i])] for i in np.flatnonzero(q)] for k,q in active.items() if q.any()}
        count=sum(map(len,rows.values()))
        print('Captive faces',names[0],count,'restored',initial-count,'origins',len(env),flush=True)
        result=dict(digest=str(src['token'+str(j)]),candidates=initial,restored=initial-count,
                    volume=len(env),witness=len(witness),accepted=rows)
    report_part(j).write_bytes((json.dumps(result,separators=(',',':'))+'\n').encode())


def report_part(j):
    return OUT/('body'+str(j)+'.json')


def protect(a,data):
    # Preserve solid bearings even when the pivot hides them. A wall
    # around a pin must remain a closed journal throughout its travel.
    from check_pass3 import Export
    model=Export(a.encode(),read_art=False)
    mounts={}
    for node in model.nodes:
        cid=node.get('extras',{}).get('ocs_control_id')
        if cid:
            mounts[cid]=1000*model.transforms[node['name']][:3,3]
    bearings=[(cid,p) for cid,p in mounts.items()
              if cid.endswith('_guard') or 'rudder_pedal_' in cid or cid.endswith('flap_lever')]
    for k,(tri,valid) in data.items():
        if not valid.any():
            continue
        low,high=tri.min(1),tri.max(1)
        center=tri.mean(1)
        for cid,p in bearings:
            if 'rudder_pedal' in cid:
                length,radius=111,15
            elif 'flap_lever' in cid:
                length,radius=18,15
            else:
                length,radius=(33 if 'chart' in cid else 16),8
            # Intersect the entire swept journal, including triangles
            # with a center past the end of the pin or outside the sleeve.
            delta=np.maximum(0,np.maximum(low-p,p-high))
            valid&=~((delta[:,0]<length)&(np.sum(delta[:,1:]**2,axis=1)<radius*radius))
        for cid,p in mounts.items():
            # The emergency jettison cups project beyond a normal sleeve.
            clearance=19 if cid.endswith('emer_all_jett_btn') else 12
            if ((p<low.min(0)-clearance)|(p>high.max(0)+clearance)).any():
                continue
            valid&=np.sum((center-p)**2,axis=1)>clearance**2


def apply(a,repack):
    from rebalance import count
    data={}
    for group in GROUPS:
        data.update(shell(a,group))
    protect(a,data)
    seed=hashlib.sha256(Path(__file__).read_bytes()+PRIOR.read_bytes())
    more=extra_origins(a)
    payload={'additional':more}
    seed.update(more.tobytes())
    token=seed.copy()
    jobs=[]
    for j,names in enumerate(GROUPS):
        sub=seed.copy()
        for k,(tri,valid) in data.items():
            if k.split(':')[0] not in names:
                continue
            sub.update(k.encode())
            sub.update(tri.tobytes())
            sub.update(valid.tobytes())
            payload[k]=tri
            payload['ok_'+k]=valid
        digest=payload['token'+str(j)]=sub.hexdigest()
        token.update(digest.encode())
        path=report_part(j)
        if not path.exists() or json.loads(path.read_bytes())['digest']!=digest:
            jobs.append(j)
    out=token.hexdigest()
    if jobs or not REPORT.exists() or json.loads(REPORT.read_bytes())['digest']!=out:
        np.savez(GEOMETRY,digest=out,**payload)
        procs=[subprocess.Popen(['blender','-b','--factory-startup','-t','1','--python-exit-code','1',
                                '-P',__file__,'--',str(i)]) for i in jobs]
        exits=[job.wait() for job in procs]
        assert not any(exits),exits
        parts=[json.loads(report_part(j).read_bytes()) for j in range(len(GROUPS))]
        assert all(group['digest']==payload['token'+str(j)] for j,group in enumerate(parts))
        result=dict(digest=out,volume=parts[0]['volume'],envelope=len(interior()),
                    witness=parts[0]['witness'],groups=parts)
        REPORT.write_bytes((json.dumps(result,separators=(',',':'))+'\n').encode())
    results=json.loads(REPORT.read_bytes())
    assert results['digest']==out
    rows=[]
    for group in results['groups']:
        for k,decisions in group['accepted'].items():
            xyz,valid=data[k]
            for face,tier in decisions:
                assert valid[face]
                width=np.linalg.norm(np.ptp(xyz[face],axis=0))
                rows.append((-tier,width,k,face))
    # Prefer the deepest and then the smallest contact faces. Preserve
    # the most substantial webs and long returns when space permits.
    # relief_backs will recover a further 218 shaft-root triangles
    # after this step, independent of the variable contact saving.
    need=count(a)-250180
    if len(rows)<need:
        print('Unallocated detail',need-len(rows),flush=True)
    cut={}
    for _,_,k,j in sorted(rows)[:max(0,need)]:
        cut.setdefault(k,[]).append(j)
    import visibility
    retained=visibility.restore(data,cut)
    print('Recess allowance',len(rows),'restored',retained,'planned',sum(map(len,cut.values())),flush=True)
    for k,drop in cut.items():
        key=tuple(k.split(':'))
        v,n,t,f=a.unpack(key)
        keep=np.ones(len(f),bool)
        keep[drop]=False
        assert keep.any()
        repack(a,key,v,n,t,f,keep)


if __name__=='__main__':
    solve(int(sys.argv[sys.argv.index('--')+1]))
