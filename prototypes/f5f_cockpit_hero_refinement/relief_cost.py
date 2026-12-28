# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reallocate the unmarked inner courses of small controls and indicators.
Keep the principal bounds, centre, lettering and panel bearings registered. The
movable needles are tested separately against the retained opaque shell.
"""
import json
import numpy as np

import backs
import rebalance as rb
from relief_backs import tandem, covered, carve, significant
from wheel_backs import separate
from land_stock import zip_sectors


def bridge(a,b):
    if len(b)==1:
        return np.array([(u,v,b[0]) for u,v in zip(a,np.roll(a,-1))])
    ids=(a,b)
    return np.array([[ids[k][j%len(ids[k])] for k,j in tri]
                     for tri in zip_sectors(len(a),len(b))])


def cap(ids):
    return np.array([(ids[0],ids[i+1],ids[i]) for i in range(1,len(ids)-1)])


def radial(v,n,z,count):
    take=np.flatnonzero(np.isclose(v[:,2],z,rtol=0,atol=1.e-5))
    r=np.linalg.norm(v[take,:2],axis=1)
    i=take[r.argmax()]
    radius=r.max()
    theta=np.arange(count)*(2*np.pi/count)
    normal=n[i]
    axis=np.clip(normal[2],-1.,1.)
    xy=np.stack([np.cos(theta),np.sin(theta)],axis=1)
    return np.c_[xy*radius,np.full(count,z),xy*np.sqrt(1.-axis*axis),np.full(count,axis)]


def die(piece,uv):
    # Tiny constant swatches. Use a proper non-degenerate chart on
    # every triangle. Reuse positions and normals across split charts.
    return np.concatenate([piece, np.broadcast_to(uv,piece.shape[:2]+(2,))],axis=2)


def curved(a):
    # The lamp has two separate materials. Its slim oxide ferrule
    # retains the small tangent break at the base of the clear cap.
    for name in tandem('Gear_lens_l','Gear_lens_n','Gear_lens_r','gear_downlock_override'):
        lens='Gear_lens_' in name
        k=name,'F2_Annunciators' if lens else 'F2_Finishes'
        v,n,t,f=a.unpack(k)
        groups=a.parts[k]['extras']['source_runs']
        levels=np.unique(v[:,2])
        assert len(levels)==(6 if lens else 4)
        sizes=(20,20,20,16,8) if lens else (24 if len(f)==166 else 20,20,12,8)
        rings=[radial(v,n,z,m) for z,m in zip(levels,sizes)]
        if lens:
            rings[1]=radial(v[:28],n[:28],levels[1],20)
        rings.append(np.array([[0.,0.,levels[-1],0.,0.,1.]]))
        starts=np.cumsum([0]+list(sizes)+[1])
        bounds=[np.arange(i,j) for i,j in zip(starts,starts[1:])]
        knots=np.vstack(rings)
        chain=[bridge(i,j) for i,j in zip(bounds,bounds[1:])]
        if lens:
            dome=np.vstack(chain[1:])
            sleeve=knots[chain[0]].copy()
            sleeve[:,:,3:5]=sleeve[:,:,:2]/8.2
            sleeve[:,:,5]=0.
            piece=np.vstack([die(knots[dome],t[f[0]]),die(sleeve,t[f[-1]])])
            groups[0][1],groups[1][1]=len(dome),len(sleeve)
        else:
            if len(f)==166:
                rear=knots[cap(bounds[0])].copy()
                rear[:,:,3:]=[0.,0.,-1.]
            front=knots[np.vstack(chain)]
            piece=die(np.vstack([front,rear]) if len(f)==166 else front,t[f[0]])
            groups[0][1]=len(piece)
        points,index=np.unique(piece.reshape(-1,8),axis=0,return_inverse=True)
        assert np.allclose(v.min(0),points[:,:3].min(0),atol=.0001)
        assert np.allclose(v.max(0),points[:,:3].max(0),atol=.0001)
        a.put(k,points[:,:3],points[:,3:6],points[:,6:],index.reshape(-1,3))


def horizons(a,repack):
    # Keep every screen edge and all surviving UV coordinates.
    # Retain alternate meridians on the inner two bands.
    for name in tandem('Dial_Attitude_Ball','Dial_Standby_Ball'):
        k=name,'E3_Legends_PBR'
        v,n,t,f=a.unpack(k)
        assert len(v)==129 and len(f)==224
        bands=[np.arange(32,64),np.arange(64,96,2),np.arange(96,128,2),np.array([128])]
        g=np.vstack([f[:64]]+[bridge(i,j) for i,j in zip(bands,bands[1:])])
        keep=np.arange(len(f))<len(g)
        f[keep]=g
        repack(a,k,v,n,t,f,keep)


from relief_backs import carve,significant
def shadow(eyes,tri,pose,q,rise=0):
 ctr=1000*pose[:3,3]
 r=np.linalg.norm(q[:,:2],axis=1).max()+.1+rise
 assert np.max(abs(q[:,2]))<.00001
 if not np.allclose(pose[:3,:3],np.eye(3)):return False
 view=eyes[eyes[:,2]<ctr[2]+.01]-ctr
 if not len(view):return True
 z=tri[:,:,2]
 flat=tri[(np.ptp(z,axis=1)<.000001)&(z[:,0]<ctr[2]-.1)&(z[:,0]>ctr[2]+max(-170,view[:,2].max()+.1))]
 flat=flat[backs.normals(flat)[:,2]<-.99999]
 for top in np.unique(flat[:,0,2])[::-1]:
  masks=flat[flat[:,0,2]==top]
  ratio=((top-ctr[2])/view[:,2:])
  axis=ctr[:2]+ratio*view[:,:2]
  size=(1-ratio)*r
  # Cover full projected envelope
  u,v=(axis-size).min(0)
  w,h=(axis+size).max(0)
  outside=[[(u,v),(w,v),(w,h),(u,h)]]
  for face in masks[:,::-1,:2]:
   outside=[piece for poly in outside for piece in carve(poly,face) if significant(piece)]
   if len(outside)>144:break
   if not outside:return True
 return False


def pointers(a,repack):
    # A planar needle back has no front-facing point toward eyes on
    # its positive side, at any reading. For the other eyes project
    # its entire swept circle, with margin, against the retained shell.
    from check_pass3 import Export
    from handoff import covers
    model=Export(a.encode(),read_art=False)
    orig=np.array([s+[e[0],e[2],-e[1]] for i,s in enumerate(backs.STATIONS)
                   for e,_,_ in covers.poses(i).values()])
    prior=json.loads(backs.PRIOR.read_bytes())['run']['frames']
    eyes=np.array([frame['eye_rfu_mm'] for frame in prior.values()])[:,[0,2,1]]*[1,1,-1]
    eyes=np.unique(np.vstack([eyes,backs.interior(),backs.extra_origins(a),orig]),axis=0)
    static=np.vstack([t for t,_ in backs.shell(a,backs.STATIC).values()])
    area=np.linalg.norm(np.cross(static[:,1]-static[:,0],static[:,2]-static[:,0]),axis=1)
    order=np.argsort(-area,kind='stable')
    support=static[order[area[order]>60]]
    flat=support[backs.normals(support)[:,2]<-.999999]
    flat=flat[np.ptp(flat[:,:,2],axis=1)<1.e-8]
    masks={}
    for k in a.parts:
        if not isinstance(k,tuple):
            continue
        name,mat=k
        if mat!='F2_Finishes' or 'Needle_' not in name:
            continue
        v,n,t,f=a.unpack(k)
        mask=backs.normals(v[f])[:,2]<-.99999
        if not mask.any():
            continue
        pose=model.transforms[name]
        q=v[f[mask]].reshape(-1,3)
        if np.ptp(q[:,2])>.000001 or abs(q[0,2])>.0001: continue
        if not np.allclose(pose[:3,:3],np.eye(3)):continue
        assert not a.doc['materials'][a.parts[k]['material']].get('doubleSided')
        far=eyes[:,2]<pose[2,3]*1000.-600
        remaining=eyes[~far] if shadow(eyes[far],flat,pose,q) else eyes
        if not covered(remaining,support,pose,2,q,0.,True):
            continue
        masks[k]=mask
    print('Pointer backs',len(eyes),'origins',len(masks),'needles',sum(x.sum() for x in masks.values()),flush=True)

    # The tuner is an opaque cup, open only on the underside. Its
    # blind internal return ends inside the cap. For every ray into
    # that cup the entire opening must be screened by actual fixed
    # stock. Preserve the post, every exterior shoulder and the annulus.
    from wheel_backs import GROUPS
    support=static[order[area[order]>12]]
    meta={node['name']:node.get('extras',{}) for node in a.doc['nodes']}
    saved=0
    for size,ax,names in GROUPS[:2]:
        for name in names:
            k=name,'F2_Finishes'
            v,n,t,f=a.unpack(k)
            r=np.hypot(v[:,0],v[:,2])
            inside=(r<3.)&(v[:,1]<2.21)
            bore=inside[f].all(1)
            flat=backs.normals(v[f])[:,1]<-.99999
            assert ax==1 and bore.sum()==20 and flat.sum() in (0,size)
            assert np.allclose(np.unique(v[inside,1]),[.26,2.2],atol=.0001)
            assert np.max(r[inside])<np.min(r[~inside&(v[:,1]<9.95)])*.66
            # Prove the cup closed except at its seating plane. Edges
            # welded on the position channel must match in opposite pairs.
            p,back=np.unique(v.round(5),axis=0,return_inverse=True)
            retained=back.ravel()[f[~bore]]
            links=np.concatenate([retained[:,[i,(i+1)%3]] for i in range(3)])
            assert len(np.unique(links,axis=0))==len(links)
            edges,count=np.unique(np.sort(links,axis=1),axis=0,return_counts=True)
            assert count.max()==2
            rim=p[edges[count==1]].reshape(-1,3)
            assert len(rim) and np.max(abs(rim[:,1]-.26))<.0001
            ex=meta[name]
            assert ex['ocs_control_kind']=='rotary' and not ex.get('ocs_pull_mm')
            travel=3.5 if 'ocs_coaxial' in ex else 0.
            pose=model.transforms[name]
            if not covered(eyes,support,pose,1,rim,travel,True):
                continue
            radial=np.linalg.norm(((eyes-1000*pose[:3,3])@pose[:3,:3])[:,[0,2]],axis=1)
            assert radial.min()>8.3 or np.linalg.norm(eyes-1000*pose[:3,3],axis=1).min()>20.
            masks[k]=bore
            saved+=int(bore.sum())
    print('Blind tuner interiors',saved,flush=True)

    # Separate only when a sibling keeps its cap.
    separate(a,masks,[k for k in a.parts if isinstance(k,tuple) and k not in masks])
    for k,mask in masks.items():
        v,n,t,f=a.unpack(k)
        stock=v[f[~mask]].reshape(-1,3)
        assert np.array_equal(stock.min(0),v.min(0)) and np.array_equal(stock.max(0),v.max(0))
        repack(a,k,v,n,t,f,~mask)


def roundovers(a,repack):
    # Restrict contractions to small unmarked parts. Bevels retain
    # their original split shading, hard corners and open boundaries.
    edits={}
    for k in a.parts:
        if not isinstance(k,tuple):
            continue
        name,mat=k
        if name.startswith(('Pilot_','Instructor_','stick_roll_')):continue
        if not (name.endswith(('_guard','_guard_001','gear_flap_warning_silence',
                 'iff_reply_lamp','iff_test_lamp',))
                 or name.startswith('CabinAirTilt_')):
            continue
        v,n,t,f=a.unpack(k)
        runs=a.parts[k]['extras']['source_runs']
        if len(runs)>1:continue
        swatch=(t[:,1]<202) if mat=='F2_Finishes' else np.zeros(len(v),bool)
        fixed=np.zeros(len(v),bool)
        if 'fuel_shutoff' in name:
            for x,y in ((1776,1392),(1776,1632),(1056,1920),(1312,1920)):
                fixed |= ((t>[x,y])&(t<[x+240,y+96])).all(1)
        if mat=='F2_Annunciators':
            fixed=np.abs(v[:,1]-3.71)>.001
        weld=np.unique(v,axis=0)
        keep=np.ones(len(f),bool)
        for loss,cut,old,new,dst in rb.budget(v,n,t,f,.098,swatch,fixed):
            if loss>.098 or fixed[new].any():continue
            if np.linalg.norm(n[new]-n[old],axis=1).max()>.264:continue
            v[old]=weld[dst]
            n[old]=n[new]
            free=old[~swatch[old]]
            t[free]=t[new[~swatch[old]]]
            keep[cut]=False
        if not keep.all():
            edits[k]=(v,n,t,f,keep)
    print('small part economy',sum(int((~x[-1]).sum()) for x in edits.values()),flush=True)
    separate(a,edits,[k for k in a.parts if isinstance(k,tuple) and k not in edits])
    separate(a,[k for k in edits if 'fuel_shutoff' in k[0]],
             [k for k in edits if 'fuel_shutoff' not in k[0]])
    for k,p in edits.items():
        repack(a,k,*p)


def apply(a,sheet,repack):
    from finish import refresh
    assert not a.pending
    baseline=rb.count(a)
    pointers(a,repack)
    refresh(a)
    curved(a)
    horizons(a,repack)
    roundovers(a,repack)
    refresh(a)
    print('Indicator and small control recovery',baseline-rb.count(a),flush=True)
