# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5F moving hardware in local glTF millimetres. Run after backs and refresh.

Shorten only the recessed course of non-pulling adjusters. A separate
test admits selected planar backs only when the *retained* fixed shell
or the one-sided material hides the entire swept face from every origin.
No visibility decision is carried forward from a different export.
"""
import json

import numpy as np

import backs


def tandem(*names):
    return tuple(prefix+name for name in names for prefix in ('','Rear_'))


# The cage knob can be pulled out. Its complete index family stays intact.
ROOTS=(
    (60,tandem(*(f'radar_{s}_knob' for s in ('bright','cursor','pers','pitch','scale','video')))
        +('Rear_video_trim',)),
    (48,tandem('adi_pitch_trim_knob','altimeter_baro_knob','clock_aux_knob','clock_set_knob')
        +('rwr_audio_knob','rwr_dim_knob','rwr_int_knob')),
)

# Axis in the GLB, triangle count in the flat back, entire shared family.
# Do not include any part with a telescoping or coaxial shaft. The little
# exposed tips of the pointer bars retain their ivory inlays in run two.
PLATES=(
    (2,6,('MasterCaution','Rear_master_caution_btn')+tuple(
        f'rwr_{s}_btn' for s in ('handoff','launch','low_alt','mode','pwr',
                                 'search','sep','sys_test','t','unknown'))),
    (2,18,('adi_fast_erect_btn',)),
    (2,14,('sight_panel_light_btn',)),
    (1,6,('armt_light_knob',)),
    (1,5,('cabin_temp_knob',)),
    (1,6,('external_stores_knob',)),
    (1,6,tandem('uhf_volume_knob')),
    (0,30,tandem('radar_elev_wheel')),
)


def family(a,names,material):
    # Different copies may share just the indices, or also some corners.
    # Compact all copies with one remap. No other primitive may own a stream.
    keys=[(name,material) for name in names]
    indices=a.parts[keys[0]]['indices']
    attrs=set()
    for key in keys:
        p=a.parts[key]
        assert p['indices']==indices
        mat=a.doc['materials'][p['material']]
        assert not mat.get('doubleSided') and mat.get('alphaMode','OPAQUE')=='OPAQUE'
        attrs.update(p['attributes'].values())
    for key,p in a.parts.items():
        if isinstance(key,tuple) and key not in keys:
            assert p['indices']!=indices and attrs.isdisjoint(p['attributes'].values())
    return keys


def shoulder(v,n,t,f,count):
    # Replace each successive pair of three-triangle shoulder sectors
    # by five triangles. A and C are the existing inner knots straddling
    # B. b,c,d,e,g are the unmodified crests and valleys above them.
    assert np.array_equal(v[f,2].min(1)<0,np.arange(len(f))<count)
    u=f[:count].reshape(-1,6,3)
    A,c,b=u[:,0].T
    B,C,g=u[:,4].T
    d=u[:,1,2]
    e=u[:,3,1]
    assert np.allclose(t[C,0]-t[A,0],42)  # Stay within each unrolled flute repeat.
    strip=np.stack([np.c_[A,c,b],np.c_[A,d,c],np.c_[A,C,d],
                    np.c_[C,e,d],np.c_[C,g,e]],axis=1).reshape(-1,3)
    chord=.5*(v[A]+v[C])
    error=np.linalg.norm(v[B]-chord,axis=1).max()
    assert error<.347 and np.allclose(chord[:,2],v[B,2])
    # Retain the full circumradius and clear the .66 R spindle test rays.
    assert np.linalg.norm(chord[:,:2],axis=1).min()>.66*np.linalg.norm(v[:,:2],axis=1).max()
    assert (backs.normals(v[strip])[:,None]*n[strip]).sum(2).min()>.85
    def areas(indices):
        tex=t[indices].astype('float16').astype(float)
        x,y=(tex[:,1:]-tex[:,:1]).transpose(2,0,1)
        return x[:,0]*y[:,1]-x[:,1]*y[:,0]
    old,new=areas(f[:count]),areas(strip)
    assert (new*np.sign(old[0])>200).all() and abs(new.sum()-old.sum())<1e-6
    keep=np.ones(len(f),bool)
    f[:len(strip)]=strip
    keep[len(strip):count]=False
    # Rejoin coincident normal/chart splits. The only boundary is the
    # original open seating edge, now eight or ten sides.
    welded=np.unique(v,axis=0,return_inverse=True)[1].ravel()[f[keep]]
    edges=np.vstack([welded[:,[i,(i+1)%3]] for i in range(3)])
    assert len(np.unique(edges,axis=0))==len(edges)
    degree=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)[1]
    assert degree.max()==2 and (degree==1).sum()==count//6
    retained=v[f[keep]].reshape(-1,3)
    assert np.array_equal(retained.min(0),v.min(0)) and np.array_equal(retained.max(0),v.max(0))
    return keep,error


def carve(poly, triangle):
    # Subtract a counterclockwise triangle from a convex polygon. At
    # each edge only the inside fragment continues to the next edge.
    for i in range(3):
        x,y=triangle[i-1]
        dx,dy=triangle[i]-triangle[i-1]
        signed=[dx*(q-y)-dy*(p-x) for p,q in poly]
        if min(signed)>=0:
            continue
        if max(signed)<=0:
            yield poly
            return
        inner=[]
        outer=[]
        for j,(p,q) in enumerate(poly):
            a,b=signed[j-1],signed[j]
            if a*b<0:
                u,v=poly[j-1]
                w=a/(a-b)
                pt=(u+w*(p-u),v+w*(q-v))
                inner.append(pt)
                outer.append(pt)
            if b>=0: inner.append((p,q))
            if b<=0: outer.append((p,q))
        yield outer
        poly=inner


def significant(poly):
    # Ignore floating-point residue on shared projected edges (mm^2).
    x,y=poly[0]
    return abs(sum((u-x)*(poly[j-1][1]-y)-(v-y)*(poly[j-1][0]-x)
                   for j,(u,v) in enumerate(poly)))>1e-9


def shield(eye,tri,low,high):
    # Back plane nearest to the observer. The projection of the swept
    # box is contained in the bounding rectangle of its two end planes.
    xy=eye[:2]
    r=(low[2]-eye[2])/(high[2]-eye[2])
    u,v=np.minimum(low[:2],xy+r*(low[:2]-xy))
    w,h=np.maximum(high[:2],xy+r*(high[:2]-xy))
    q=tri-eye
    q=q[q[:,:,2].min(1)>.02]
    # Reject blockers crossing the observer plane. All accepted blockers
    # are also strictly in front of the closest possible control surface.
    p=xy+q[:,:,:2]*((low[2]-eye[2])/q[:,:,2:])
    x,y=p.transpose(2,0,1)
    keep=(x.max(1)>=u)&(x.min(1)<=w)&(y.max(1)>=v)&(y.min(1)<=h)
    # Right-handed frame. A front face winds clockwise looking along Z.
    keep&=(x[:,1]-x[:,0])*(y[:,2]-y[:,0]) < (x[:,2]-x[:,0])*(y[:,1]-y[:,0])
    outside=[[(u,v),(w,v),(w,h),(u,h)]]
    for face in p[keep,::-1]:
        outside=[piece for poly in outside for piece in carve(poly,face)
                 if significant(piece)]
        if not outside:
            return True
        if len(outside)>96:
            return False
    return False


def covered(eyes,support,pose,ax,q,travel,spin):
    # Enclose the full stroke in both directions and the entire swept
    # circle for a rotary or a button carried on a rotary. All surfaces
    # face local -Z in this right-handed frame. Pad every bound by .02 mm.
    basis=np.roll(pose[:3,:3],2-ax,axis=1)
    centre=1000*pose[:3,3]
    q=np.roll(q,2-ax,axis=1)
    low=q.min(0)-[.02,.02,travel+.02]
    high=q.max(0)+[.02,.02,travel+.02]
    if spin:
        high[:2]=np.linalg.norm(q[:,:2],axis=1).max()+.02
        low[:2]=-high[:2]
    view=(eyes-centre)@basis
    view=view[view[:,2]<high[2]]
    if not len(view):
        return True
    if view[:,2].max()>=low[2]-.02:
        return False
    # Near large opaque stock only. Ignoring other cover can veto a cut.
    tri=(support-centre)@basis
    z=tri[:,:,2]
    tri=tri[(z.max(1)<low[2]-.02)&(z.min(1)>low[2]-170)]
    for eye in view[np.argsort(view[:,2])[::-1]]:
        if not shield(eye,tri,low,high):
            return False
    return True


def apply(a,sheet,repack):
    from check_pass3 import Export
    assert not a.pending
    model=Export(a.encode(),read_art=False)
    meta={node['name']:node.get('extras',{}) for node in a.doc['nodes']}
    prior=json.loads(backs.PRIOR.read_bytes())['run']['frames']
    eyes=np.array([frame['eye_rfu_mm'] for frame in prior.values()])[:,[0,2,1]]*[1,1,-1]
    eyes=np.unique(np.vstack([eyes,backs.interior(),backs.extra_origins(a)]),axis=0)
    shell=backs.shell(a,backs.STATIC)
    static=np.vstack([tri for tri,_ in shell.values()])
    # Restrict certificates to substantial faces (>30 mm^2), largest first.
    area=np.linalg.norm(np.cross(static[:,1]-static[:,0],static[:,2]-static[:,0]),axis=1)
    order=np.argsort(-area,kind='stable')
    support=static[order[area[order]>60]]
    saved=0
    error=0.
    for count,names in ROOTS:
        for k in family(a,names,'F2_hardware_Paint_PBR'):
            ex=meta[k[0]]
            assert ex['ocs_control_kind']=='rotary' and ex['ocs_axis']=='y'
            assert not ex.get('ocs_coaxial') and not ex.get('ocs_pull_mm')
            v,n,t,f=a.unpack(k)
            keep,loss=shoulder(v,n,t,f,count)
            error=max(error,loss)
            repack(a,k,v,n,t,f,keep)
            saved+=int((~keep).sum())
    assert saved==218
    print('24 adjuster roots',-saved,'peak inset mm',round(float(error),5),flush=True)

    costs={}
    for ax,size,names in PLATES:
        keys=family(a,names,'F2_Finishes')
        masks=[]
        for k in keys:
            v,n,t,f=a.unpack(k)
            ex=meta[k[0]]
            assert ex['ocs_axis']=='xzy'[ax] and not ex.get('ocs_coaxial')
            kind=ex['ocs_control_kind']
            assert kind==('momentary' if ax==2 else 'rotary')
            travel=abs(ex['ocs_travel_mm']) if kind=='momentary' else 0.
            spin=kind=='rotary' or k[0]=='sight_panel_light_btn'
            mask=backs.normals(v[f])[:,ax]<-.99999
            assert mask.sum()==size and not mask[a.parts[k]['extras']['source_runs'][0][1]:].any()
            q=v[f[mask]].reshape(-1,3)
            assert np.ptp(q[:,ax])<1e-6
            if ax==0:
                # Only the outboard cheek, never a bore triangle. Every
                # origin must stay inboard even without any panel cover.
                assert abs(q[0,0]+3.6)<.001
                pose=model.transforms[k[0]]
                if ((eyes-1000*pose[:3,3])@pose[:3,0]).min()<=-3.58:
                    break
            if not covered(eyes,support,model.transforms[k[0]],ax,q,travel,spin):
                break
            masks.append(mask)
        if len(masks)<len(keys):
            print('Retained backs',names[0],flush=True)
            continue
        assert all(np.array_equal(mask,masks[0]) for mask in masks)
        for k in keys:
            v,n,t,f=a.unpack(k)
            kept=v[f[~masks[0]]].reshape(-1,3)
            assert np.array_equal(kept.min(0),v.min(0)) and np.array_equal(kept.max(0),v.max(0))
            repack(a,k,v,n,t,f,~masks[0])
        costs[names[0]]=size*len(keys)
    print('Rigid backs',len(eyes),'origins',costs,'total saving including roots',
          saved+sum(costs.values()),flush=True)
