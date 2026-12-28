# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reclaim triangles on shallow arcs of the installed opaque castings.
Use existing points only. Weld position for topology, retain split normals and UVs.
Do not expose a missing wall, retriangulate an open seam or slide any surface.
"""
import numpy as np


def unit(x):
    return x/np.maximum(1e-12,np.linalg.norm(x,axis=-1,keepdims=True))


def determinant(p):
    X=p[:,1]-p[:,0]
    Y=p[:,2]-p[:,0]
    return X[:,0]*Y[:,1]-X[:,1]*Y[:,0]


def options(v,n,t,f,tolerance,swatch,protected):
    # A contraction must have two common neighbours and two incident
    # triangles. Do not consume vertices on a boundary of the welded mesh.
    V,back=np.unique(v,axis=0,return_inverse=True)
    F=back.ravel()[f]
    I=np.concatenate([np.roll(F,j,axis=1) for j in range(3)])
    J=np.concatenate([np.roll(f,j,axis=1) for j in range(3)])
    K=np.tile(np.arange(len(f)),3)
    L=len(V)
    edges,count=np.unique(np.sort(I[:,:2],axis=1),axis=0,return_counts=True)
    lock=np.zeros(L,bool)
    lock[edges[count!=2]]=True
    lock[back.ravel()[protected]]=True
    # Keep extreme support points on each part, including control bounds.
    for q in (*V.argmin(0),*V.argmax(0)):
        lock[q]=True
    # Avoid high valence, fan centres, long cuts and joints.
    degree=np.bincount(I[:,0])
    lock|=degree>12
    src,dst=np.vstack([edges,edges[:,::-1]]).T
    delta=V[dst]-V[src]
    pick=(~lock[src])&(np.linalg.norm(delta,axis=1)<9)
    src,dst,delta=src[pick],dst[pick],delta[pick]
    # Enumerate every face that would be changed.
    start=np.cumsum(degree)-degree
    steps=degree[src]
    ix=np.repeat(np.arange(len(src)),steps)
    row=np.argsort(I[:,0],kind='stable')[start[src[ix]]+np.arange(len(ix))-(np.cumsum(steps)-steps)[ix]]
    first,second,third=I[row].T
    a,b,c=J[row].T
    target=dst[ix]
    remove=(target==second)|(target==third)
    tri=v[J[row]]
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normal=unit(cross)
    p=V[target]
    nextcross=np.cross(tri[:,1]-p,tri[:,2]-p)
    nextnormal=unit(nextcross)
    alignment=(normal*nextnormal).sum(1)
    deviation=np.abs((delta[ix]*nextnormal).sum(1))
    # No change in winding or shading polarity. Bound the removed
    # vertex's distance from every replacement plane incident on it.
    fail=~remove&((alignment<.90)|(deviation>tolerance)|
              ((nextnormal*n[b]).sum(1)<.04)|((nextnormal*n[c]).sum(1)<.04)|
              (np.linalg.norm(nextcross,axis=1)<.01))
    # The same two neighbours must be the only common ones.
    lookup=np.sort(I[:,0]*L+I[:,1])
    neighbour=np.isin(target*L+second,lookup)
    bad=np.bincount(ix,weights=neighbour,minlength=len(src))!=2
    bad[ix[fail]]=True
    # Check the destination against the previous fan as well.
    masked=np.abs((delta[ix]*normal).sum(1))
    bad[ix[masked>tolerance*1.92]]=True
    # Retain the exact UVs on constant paint swatches. On continuous
    # charts require a matching index from the same edge and UV chart.
    remap=np.where(target==second,b,c)
    code=ix*len(v)+a
    keys=code[remove]
    order=np.argsort(keys)
    pos=np.searchsorted(keys[order],code)
    if not len(order):
        return []
    j=order[np.minimum(pos,len(order)-1)]
    mapped=remap[remove][j]
    mapped=np.where(keys[j]!=code,a,mapped)
    split=(keys[j]!=code)|(remove&(remap!=mapped))
    wrong=split & ~swatch[J[row]].all(1)
    newuv=t[J[row]].copy()
    newuv[:,0]=np.where(swatch[J[row]].all(1)[:,None],t[a],t[mapped])
    half=newuv.astype('float16').astype(float)
    oldarea=determinant(t[J[row]])
    newarea=determinant(half)
    wrong|=~remove&((newarea*oldarea<=0)|(np.abs(newarea)<.02)|
                      ((nextnormal*n[mapped]).sum(1)<.04))
    bad[ix[wrong]]=True
    # Shallow arcs can retain their smooth normal progression. Do not
    # bridge a crease, a fold or the back side of thin sheet.
    cos=(n[a]*n[mapped]).sum(1)
    bad[ix[cos<.8]]=True
    loss=np.zeros(len(src))
    np.maximum.at(loss,ix,np.where(remove,0,deviation+.4*(1-alignment))+.13*(1-cos))
    hits=np.flatnonzero(~bad)
    offsets=np.cumsum(steps)-steps
    return [(loss[k],K[row[s:e]],a[s:e],mapped[s:e],remove[s:e],src[k],dst[k])
            for k in hits for s,e in [(offsets[k],offsets[k]+steps[k])]]


def budget(v,n,t,f,tolerance,swatch,protected):
    blocked=set()
    used=np.zeros(len(f),bool)
    for score,faces,old,new,skip,src,dst in sorted(options(v,n,t,f,tolerance,swatch,protected),key=lambda q:q[0]):
        if src in blocked or dst in blocked or used[faces].any() or skip.sum()!=2:
            continue
        blocked.update((src,dst))
        used[faces]=True
        yield score,faces[skip],old,new,dst


PAINT={'F2_Finishes','E3_shell_Paint_PBR','Northrop_Albedo_PBR','F2_hardware_Paint_PBR'}


def count(a):
    return sum(a.doc['accessors'][p['indices']]['count']//3
               for node in a.doc['nodes'] if 'mesh' in node
               for p in a.doc['meshes'][node['mesh']]['primitives'])


def pass_once(a,repack,tolerance,target=249980,prior=None):
    from collections import defaultdict
    from layout import intercom
    by_stream=defaultdict(list)
    for key,p in a.parts.items():
        if isinstance(key,tuple):
            for i in [p['indices'],*p['attributes'].values()]:
                by_stream[i].append(key)
    offers=[]
    groups={}
    for stream,names in by_stream.items():
        key=names[0]
        node,mat=key
        pr=a.parts[key]
        if (stream!=pr['indices'] or mat not in PAINT or
            a.doc['accessors'][stream]['count']<280 or
            any(s in node for s in ('Hood','RadarScope','Dial_','lighting_','microphone_button','ChaffFlareBtn',
                                    'Rudder_','_guard','UtilityLight_','UtilityDimmer_','flap_thumb_switch','speed_brake_switch','ejection_sequence'))):
            continue
        if any(by_stream[u]!=names for u in pr['attributes'].values()):
            continue
        v,n,t,f=a.unpack(key)
        # F2 uses tiny flat paint swatches on both rows. The shell uses
        # continuous paint in its upper strip. Leave other charts connected.
        swatch=(t[:,1]<202) if mat=='F2_Finishes' else (
                (t[:,1]<250) if mat=='E3_shell_Paint_PBR' else np.zeros(len(t),bool))
        protected=np.zeros(len(v),bool)
        if mat=='F2_Finishes':
            protected|=(t[:,1]>615)
        # Protect paint on shallow raised inlays. A very small displacement
        # relative to its seat can break the silhouette or hide the lettering.
        start=0
        for material,length in pr['extras']['source_runs']:
            if any(k in material for k in ('WHITE','miniature','YELLOW','IVORY','ORANGE')):
                protected[f[start:start+length]]=True
            start+=length
        if node.endswith('_Fittings'):
            x,y,z=v.T
            rear=node.startswith('Instructor')
            for u,w,r in ((-158 if rear else -217,-197,40),(-71 if rear else -130,-197,45),
                          (-126 if rear else -182.5,-363,24),(-242 if rear else -278,-354 if rear else -285,22)):
                protected|=np.hypot(x-u,y-w)<r
        if node=='WindscreenBow_Front':
            protected|=(np.hypot(v[:,0]-124,v[:,1]-65)<37)
        if node=='Pilot_Panels':
            protected|=intercom(v,mat)
            # Fixed flare cover pin, bore and both hinge supports.
            protected|=np.linalg.norm(v-[-311.,-506.2,-117.5],axis=1)<13.
        if node.startswith('CockpitTub'):
            protected|=(v[:,1]<-831)
            protected|=(np.abs(v[:,0])>272)&(np.abs(v[:,0])<283)&(v[:,2]<-545)
        if node.startswith('EjectionSeat_'):
            protected|=(v[:,1]>580)
        if node in ('Pilot_Panels','Instructor_Panels'):
            protected|=(v[:,1]<-817)
        if prior is not None:
            # The second reduction must never consume new parts or the
            # registration of the locked features in the cockpit.
            if key not in prior or any(s in node for s in ('Throttle','ArrestingHook','CanopyAir','BreakerPin','CanopyHandle')):
                continue
            unchanged=np.isin(stamp(v,n,t),prior[key])
            protected|=~unchanged
            protected[np.unique(f[(~unchanged)[f].any(1)])]=True
            if node.endswith('_Fittings'):
                protected|=v[:,1]>-125
            if node.endswith('_Panels'):
                protected|=(v[:,1]>-146)|(abs(v[:,2]+675)<32)&(v[:,0]<-280)
                # Preserve both ACQ and flap lever seats during refitting.
                for pivot in ([-356.4,-479.4,-200.738],[-404.5,-469.,-322.]):
                    protected|=np.linalg.norm(v-pivot,axis=1)<14.
        data=list(budget(v,n,t,f,tolerance,swatch,protected))
        if not data:
            continue
        kept=np.ones(len(f),bool)
        groups[key]=(v,n,t,f,kept,swatch,names,np.unique(v,axis=0))
        for score,gone,old,new,dst in data:
            offers.append((score,key,gone,old,new,dst))
    spare=count(a)-target
    print('available',sum(len(row[2])*len(groups[row[1]][6]) for row in offers),flush=True)
    peak=0
    for score,key,gone,old,new,dst in sorted(offers,key=lambda x:x[0]):
        if spare<=0:
            break
        v,n,t,f,kept,swatch,names,V=groups[key]
        v[old]=V[dst]
        n[old]=n[new]
        move=~swatch[old]
        t[old[move]]=t[new[move]]
        kept[gone]=False
        spare-=len(gone)*len(names)
        peak=score
    print('reserve gap',spare,'of',count(a),flush=True)
    for key,(v,n,t,f,kept,swatch,names,V) in groups.items():
        if kept.all():
            continue
        repack(a,key,v,n,t,f,kept)
        # The index stream is shared. Keep the material-run counts in
        # every copy consistent with the new length.
        for sibling in names[1:]:
            assert [x[0] for x in a.parts[key]['extras']['source_runs']]==[
                x[0] for x in a.parts[sibling]['extras']['source_runs']]
            a.parts[sibling]['extras']['source_runs']=[x.copy() for x in a.parts[key]['extras']['source_runs']]
    print('Opaque casting contractions, peak score',round(float(peak),4),flush=True)

def apply(a,repack):
    from finish import refresh
    # Use the smallest plane errors first. Recompute topology after every
    # disjoint group rather than editing neighbouring fans in one operation.
    for tolerance in (.26,.35,.38,.32,.38,.38,.40):
        pass_once(a,repack,tolerance)
        refresh(a)
        if count(a)<=249980:
            return
    # Additional station-specific geometry is accounted for after fitting.
    # Preserve the binding area and the newly authored surface boundaries.


def stamp(v,n,t):
    return np.ascontiguousarray(np.column_stack((v,n,t)),dtype='<f4').view('V32').ravel()


def inventory(a):
    return {k:stamp(*a.unpack(k)[:3]) for k in a.parts if isinstance(k,tuple) and k[1] in PAINT}


def fit(a,repack,prior):
    from finish import refresh
    for tol in (.405,.425,.445,.46,.475,.485,.50,.51,.525,.54,.55,.56,.565,.575,.58,.59,.60,.61,.62,.63,.64):
        if count(a)<=249980:
            break
        pass_once(a,repack,tol,prior=prior)
        refresh(a)
    if count(a)>250000:
        raise ValueError(f'Triangle reserve exhausted at {count(a)}')
