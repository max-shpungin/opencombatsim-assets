# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Export one runtime level. Preserve the complete v10 control tree.

The reference shell is immutable. A selector [source node, original finish,
number of triangles, controlling node] in draw order records every rigid range.
The production file has no animation or embedded PNG. Both inspection variants
reuse its geometry, materials, skeleton, control data and exact buffer prefix.
"""
from atlas49 import *
from scipy.spatial.transform import Rotation
from collections import defaultdict,Counter
runtime=rootout/'f5e_exterior_lod0.glb'
bound=scratch/'Bound.glb'
review=scratch/'F-5E-1986-IHQ-LOD0-Inspection.glb'
basis='F5E_1986'
def globals_at(ob,pose={}):
    glob={}
    def visit(n):
        a=ob.nodes[n]
        if n not in glob:
            assert 'matrix' not in a
            get=lambda k,d:pose.get((n,k),a.get(k,d))
            x=np.eye(4)
            x[:3,:3]=Rotation.from_quat(get('rotation',[0,0,0,1])).as_matrix()*np.array(get('scale',[1,1,1]))
            x[:3,3]=get('translation',[0,0,0])
            glob[n]=visit(ob.parents[n])@x if n in ob.parents else x
        return glob[n]
    for n in ob.nodes:visit(n)
    return glob
def clip(ob):
    a,=ob.d['animations']
    data={}
    for ch in a['channels']:
        tar=ch['target'];n=ob.d['nodes'][tar['node']]['name']
        sm=a['samplers'][ch['sampler']]
        assert sm.get('interpolation','LINEAR')=='LINEAR'
        data[n,tar['path']]=(ob.arr(sm['input']).ravel(),ob.arr(sm['output']))
    assert len(a['channels'])==len(data)
    return data
def roles(ob,cues):
    mobile={n for n,k in cues}|{n for n,a in ob.nodes.items() if 'ocs_motion' in a.get('extras',{})}
    mobile.discard(basis)
    def owner(n):
        while n not in mobile and n in ob.parents:n=ob.parents[n]
        return n
    loose={n for n in mobile if n.startswith(('Aileron_','Stabilator_','SpeedBrake_','GunGasDeflector_',
                                               'Rudder','Station_','Carcass_','Chute_Link','Canopy'))}
    assert all(n in ob.mesh for n in loose)
    joints=set()
    for n in ob.mesh:
        k=owner(n)
        if k==basis or k in loose:continue
        while k not in joints:
            joints.add(k)
            if k not in ob.parents:break
            k=ob.parents[k]
    assert not (loose&joints) and len(joints)<=255
    return owner,loose,[n for n in ob.nodes if n in joints]
def flat_uv(m,g,p,a,normal,part=None):
    # Use a real projected chart for plain surfaces so each vertex retains a
    # stable tangent basis, including machined edges that had no UV channel.
    if g==7: x,y=lenses[m];width=34/512;center=np.array([x,y])/512
    else:width=85/4096;center=np.array(chip(m))/4096
    bounds=np.ptp(p,axis=(0,1))
    mid=(p.max((0,1))+p.min((0,1)))*.5
    from pad52 import develop
    q=develop(part,m,p)
    if q is None:q=(p-mid)/np.maximum(bounds,1.e-6)
    dom=np.abs(normal).argmax(1)
    for i in range(3):
        pick=dom==i
        if not pick.any():continue
        uv=q[pick][:,:,[ (i+1)%3,(i+2)%3 ]] *width
        a[pick]=center+uv
def fix(n,m,g,r,stats,reference=None):
    p=r[:,:,:3];v=r[:,:,3:6];uv=r[:,:,6:8]
    f=normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    # Never flip face order to hide a poor interpolant. Rebuild the shading
    # where collapsing a hard bevel left a normal facing through the new face.
    v[:]=normalize(v)
    dot=(v*f[:,None]).sum(2)
    bad=dot<.04
    if bad.any():
        stats['refit_normals']+=int(bad.sum())
        normals=np.broadcast_to(f[:,None],v.shape)
        v[bad]=normals[bad]
    if g in (7,9) or (g==3 and m not in (9,22,78,81,84,85,86,90,91,92,93,94,95,96,97,98)):
        page=m+23 if m in (59,60) and n.startswith('Light_Form_') else {87:40,89:41}.get(m,m)
        if n=='Fittings' and m in (44,45,46,47):
            with np.load(scratch/'optical-space.npz') as poses:q=poses[str(m)]
            assert q.shape==p.shape
            ref=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
            flat_uv(page,g,q,uv,ref)
        elif n.startswith('Light_Form_'):
            # Retain the shared development of both lamp clusters. Only
            # the aft emitter and its mounting shoe changed position.
            from launch52 import shift
            q=p.copy()
            q[np.abs(q[:,:,0])>3.96,2]-=shift
            flat_uv(page,g,q,uv,f)
        elif reference is not None:
            ref=normalize(np.cross(reference[:,1]-reference[:,0],reference[:,2]-reference[:,0]))
            flat_uv(page,g,reference,uv,ref,n)
        else:flat_uv(page,g,p,uv,f,n)
    # Keep the little dark bottom land in its dedicated pad.
    if g in [0,1]:
        sel=(np.abs(uv-16/4096).max((1,2))<1.e-5)
        if sel.any():uv[sel]=np.array([[11,11],[21,11],[16,21]])/4096
    for attempt in range(2):
        a=uv.astype('f').astype('d')
        du,dv=(a[:,1:]-a[:,:1]).transpose(1,0,2)
        det=du[:,0]*dv[:,1]-du[:,1]*dv[:,0]
        bad=abs(det)<1.e-12
        if not bad.any():break
        stats['uv_refit_'+str(g)]+=int(bad.sum())
        pad=1.1/4096
        uv[bad]=np.clip(a[bad].mean(1,keepdims=True),2*pad,1-2*pad)+pad*np.array([[-1.,-.7],[1.,-.7],[0.,1.2]])
    assert not bad.any(),n
    assert np.all((uv>=-1.e-6)&(uv<=1.+1.e-6)),(n,m,uv.min(),uv.max())
    if r.shape[-1]>12:
        # Recompute the small normal delta relative to the corrected base.
        nv=normalize(r[:,:,15:18]+v)
        q=p+r[:,:,12:15]
        alt=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
        neg=(nv*alt[:,None]).sum(2)<.04
        nv[neg]=np.broadcast_to(alt[:,None],v.shape)[neg]
        r[:,:,15:18]=nv-v
    return r
def tangents(r,joint):
    # Corner-angle-weighted derivatives, splitting reflected charts at the
    # same positions. Reorthogonalize after quantizing the final UVs.
    a,b,c=r[:,:,:8].transpose(1,0,2)
    x,y=(b-a).astype('d'),(c-a).astype('d')
    sign=np.sign(x[:,6]*y[:,7]-x[:,7]*y[:,6])
    u=normalize((x[:,:3]*y[:,7:8]-y[:,:3]*x[:,7:8])*sign[:,None])
    v=normalize((y[:,:3]*x[:,6:7]-x[:,:3]*y[:,6:7])*sign[:,None])
    assert np.all(sign)
    p=r[:,:,:3].astype('d')
    q=np.roll(p,1,1)-p;s=np.roll(p,-1,1)-p
    angles=np.arctan2(np.linalg.norm(np.cross(q,s),axis=2),(q*s).sum(2))
    n=r[:,:,3:6]
    w=np.where((np.cross(n,u[:,None])*v[:,None]).sum(2)<0,-1.,1.)
    r[:,:,8:11]=0;r[:,:,11]=w
    extra=np.broadcast_to(joint[:,None,None],(len(r),3,1)).astype('f')
    flat,idx=uniquep(np.concatenate([r,extra],axis=2))
    t=np.zeros((len(flat),3))
    np.add.at(t,idx.ravel(),(angles[:,:,None]*u[:,None]).reshape(-1,3))
    n=flat[:,3:6].astype('d')
    t=t-n*(t*n).sum(1,keepdims=True)
    z=np.linalg.norm(t,axis=1)<1e-7
    t[z]=np.cross(n[z],np.eye(3)[abs(n[z]).argmin(1)])
    flat[:,8:11]=normalize(t)
    return flat[:,:-1].copy(),idx,flat[:,-1].astype(int)
def prep(ob,cues):
    owner,loose,bones=roles(ob,cues)
    glob=globals_at(ob);numbers={n:i for i,n in enumerate(ob.nodes)}
    assert np.allclose(glob[basis],np.eye(4))
    groups=defaultdict(lambda:defaultdict(list));stats=Counter()
    blind=load(scratch/'blind.json')
    with np.load(scratch/'pad-space57.npz')as src:
        anchors={n:src[n]for n in src.files}
    for n in ob.mesh:
        c=owner(n);raw=np.load(scratch/'formed'/(n+'.npz'))
        t,m=raw['r'],raw['m']
        ref=anchors.get(n)
        if n in blind['faces']:
            assert digest(scratch/'formed'/(n+'.npz'))==blind['inputs'][n],n
            keep=np.ones(len(t),bool);keep[blind['faces'][n]]=False
            stats['fully_occluded']+=int((~keep).sum())
            t,m=t[keep],m[keep]
            if ref is not None:ref=ref[keep]
        if n in ('Fittings','Diverter_L','Diverter_R'):
            from stand51 import alter
            t,m=alter(n,t,m)
            if n in ('Diverter_L','Diverter_R'):
                # The inner web uses a depth projection in stand51. Project its
                # original unbent coordinates, then transport that chart with
                # the lower folds. Recompute tangents on the finished geometry.
                from seed58 import baseline,require
                rel='temp/formed/'+n+'.npz'
                prior=baseline/'refined/lod0'/rel
                assert digest(prior)==require()['formed'][rel]
                with np.load(prior)as raw_web:
                    web,tags=alter(n,raw_web['r'],raw_web['m'])
                assert np.array_equal(tags,m) and (m==9).sum()==61
                assert np.array_equal(t[:,:,[0,2]],web[:,:,[0,2]])
                t[m==9,:,6:8]=web[m==9,:,6:8]
            from returns59 import installed
            t,m=installed(n,t,m)
        if c==basis:key='Shell_fixed'
        elif c in loose:key=c
        else:key='Batch_joint'
        joint=bones.index(c) if key=='Batch_joint' else 0
        g=glob[n] if key not in loose else np.linalg.inv(glob[c])@glob[n]
        if c==n and key in loose:g=np.eye(4)
        assert np.max(abs(g[:3,:3].T@g[:3,:3]-np.eye(3)))<1e-6
        for k in np.unique(m).tolist():
            a=t[m==k].copy()
            if n in ('Duct_L','Duct_R') and k==9:
                from returns59 import common_wall
                inside_ids,wall=common_wall(t[m==11],n[-1])
                a=np.vstack([a,wall])
            mat=remap(n,k,a)
            # Retain the construction coordinates for the lamp pad,
            # lateral aperture and the fixed parts of each bearing.
            coords=None
            if ref is not None and ((n=='Fittings' and k==7) or n.startswith('AuxBearing_') or
                                    (n.startswith('Duct_') and k==11) or
                                    (n=='Airframe' and k in (3,4,12,13))):
                coords=ref[m[:len(ref)]==k]
                assert coords.shape==a[:,:,:3].shape
            if k==77 and n in ('Duct_L','Duct_R','Diverter_L','Diverter_R','Fittings'):
                from layout60 import register
                register(n,a)
            a=fix(n,k,mat,a,stats,coords)
            if n in ('Duct_L','Duct_R') and k==11:
                a=np.delete(a,inside_ids,axis=0)
            if n=='Fittings' and k==52:
                # Recessed metal, using an existing neutral metal swatch.
                assert mat==3
                a[:,:,6:8]+=(np.array(chip(0))-np.array(chip(52)))/4096.
            if n=='Fittings' and k in (4,6):
                from stand51 import oldmask
                # Preserve the complete parent projection bounds until
                # flat_uv has run, including on the other metal fittings.
                a=a[~oldmask(a,np.full(len(a),k))]
            a[:,:,:3]=a[:,:,:3]@g[:3,:3].T+g[:3,3]
            a[:,:,3:6]=a[:,:,3:6]@g[:3,:3].T
            info=[numbers[n],k,len(a),numbers[c]]
            groups[key][mat].append((a,joint,info))
    return bones,groups,dict(stats)
def export(ob,cues):
    srcdoc=ob.d
    d=deepcopy({k:srcdoc[k] for k in ('asset','scene','scenes','nodes','samplers')})
    d['asset'].update(generator='OCS Track B / P-12e / 1986 IHQ F-5E Tiger II (Shark Nose) LOD0',extras=dict(master=hashes[0],lod=0))
    d.update(accessors=[],bufferViews=[],meshes=[],skins=[],images=[],textures=[],materials=descriptors(ob))
    for a in d['nodes']:a.pop('mesh',None)
    b=bytearray()
    for g,k in textures:
        name=key(g,k)
        d['textures'].append(dict(sampler=0,source=len(d['images'])))
        d['images'].append(dict(name=name,uri='maps/'+name+'.ktx2',mimeType='image/ktx2'))
    ids={n:i for i,n in enumerate(ob.nodes)};glob=globals_at(ob)
    bones,groups,stats=prep(ob,cues)
    ibm=np.array([np.linalg.inv(glob[n]).T.reshape(16) for n in bones])
    d['skins'].append(dict(name='F5E_rigid',joints=[ids[n] for n in bones],skeleton=ids[basis],
                           inverseBindMatrices=put(d,b,ibm)))
    for name in ('Shell_fixed','Batch_joint'):
        ids[name]=len(d['nodes'])
        d['nodes'].append(dict(name=name))
    d['nodes'][ids[basis]]['children'].append(ids['Shell_fixed'])
    d['nodes'][ids['Batch_joint']]['skin']=0
    d['scenes'][0]['nodes'].append(ids['Batch_joint'])
    count=Counter()
    def emit(rows,mat):
        r=np.concatenate([a.astype('f') for a,j,i in rows])
        joint=np.repeat([j for a,j,i in rows],[len(a) for a,j,i in rows])
        x,f,jj=tangents(r,joint)
        stats.setdefault('draws',[]).append([name,mat,len(r),len(x)])
        attr={k:put(d,b,x[:,i:j],mm=i==0) for k,i,j in [('POSITION',0,3),('NORMAL',3,6),('TEXCOORD_0',6,8),('TANGENT',8,12)]}
        idx=put(d,b,f.ravel(),5123 if len(x)<65536 else 5125)
        p=dict(attributes=attr,indices=idx,material=mat,extras={'rigidRanges':[i for a,j,i in rows]})
        if name=='Batch_joint':
            packed=np.zeros((len(x),4),dtype='B')
            packed[:,0]=jj
            attr['JOINTS_0']=put(d,b,packed,5121)
            packed[:,0]=255
            attr['WEIGHTS_0']=put(d,b,packed,5121,norm=True)
        if x.shape[1]>12:
            assert name.startswith('Carcass') and x.shape[1]==18
            p['targets']=[dict(POSITION=put(d,b,x[:,12:15],mm=True),NORMAL=put(d,b,x[:,15:18]))]
        count.update(draws=1,triangles=len(r),vertices=len(x))
        return p
    for name,by_mat in groups.items():
        mesh=dict(name=name+'_Mesh',primitives=[])
        for mat,rows in sorted(by_mat.items()):mesh['primitives'].append(emit(rows,mat))
        if name.startswith('Carcass'):
            mesh['extras']=deepcopy(ob.mesh[name]['extras'])
            mesh['weights']=deepcopy(ob.mesh[name]['weights'])
        d['nodes'][ids[name]]['mesh']=len(d['meshes'])
        d['meshes'].append(mesh)
    save(d,b,runtime)
    count.update(materials=len(d['materials']),textures=len(d['textures']),bones=len(bones),meshes=len(d['meshes']),glb=runtime.stat().st_size)
    print(dict(count),flush=True)
    stats.update(summary=dict(count),sha256=digest(runtime))
    dump(scratch/'geometry.json',stats)
    assert count['triangles']<=150000 and count['draws']<=55 and count['glb']<=20*1024*1024
    return d,b
def embed(d,b):
    pack=load(scratch/'packed.json')
    for i,im in enumerate(d['images']):
        srcfile=rootout/im.pop('uri')
        p=pngs/(im['name']+'.png')
        assert digest(srcfile)==pack[i]['sha256'] and digest(p)==pack[i]['png_sha256']
        im.update(bufferView=view(d,b,p.read_bytes()),mimeType='image/png')
    save(d,b,bound)
def animate(d,b,clips):
    ids={r['name']:i for i,r in enumerate(d['nodes'])}
    fields=sorted(set().union(*(set(c) for c in clips)))
    cache={}
    def acc(x,is_time):
        k=(is_time,x.shape,x.astype('f').tobytes())
        if k not in cache:cache[k]=put(d,b,x,mm=is_time)
        return cache[k]
    d['animations']=[]
    for title,end,tracks in zip(('01 Exterior inspection','02 Ground turn','03 Parked reset'),(118,16,1),clips+[{}]):
        a=dict(name=title,channels=[],samplers=[])
        for n,field in fields:
            if (n,field) in tracks:time,value=tracks[n,field]
            else:
                default={'rotation':[0,0,0,1],'translation':[0,0,0],'scale':[1,1,1],'weights':[0]}[field]
                rest=d['nodes'][ids[n]].get(field,default)
                time=np.array([0.,end]);value=np.array([rest,rest])
            chan=dict(sampler=len(a['samplers']),target=dict(node=ids[n],path=field))
            a['channels'].append(chan)
            a['samplers'].append(dict(input=acc(time,True),output=acc(value,False),interpolation='LINEAR'))
        d['animations'].append(a)
    save(d,b,review)
def build():
    check()
    ob=Read()
    clips=[]
    for f in files[1:]:
        q=Read(f)
        assert ob.d['nodes']==q.d['nodes']
        clips.append(clip(q))
    from contour57 import relocate,banks
    assert not any((n,'translation') in item for item in clips for n in banks)
    relocate(ob)
    d,b=export(ob,set(clips[0])|set(clips[1]))
    embed(d,b)
    animate(d,b,clips)
    result={f.name:digest(f) for f in [runtime,bound,review]}
    print(result)
    dump(scratch/'identities.json',result)
if __name__=='__main__':build()
