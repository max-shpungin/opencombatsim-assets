# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the exported bytes independently of the intermediate geometry data."""
from build49 import *
from bc49 import verify as ktx_verify
from scipy.spatial.transform import Slerp
import io,math
from ihq import apex,origin,delta,length,exit_plane
standard={'rotation':[0,0,0,1],'translation':[0,0,0],'scale':[1,1,1],'weights':[0]}
def check_files(o,f,m):
    assert 'animations' not in o.d and 'animations' not in f.d
    for n in ['meshes','nodes','scene','scenes','materials','samplers','textures','skins']:
        assert o.d[n]==f.d[n]==m.d[n],n
    assert all(o.d['accessors']==s.d['accessors'][:len(o.d['accessors'])]for s in (f,m))
    assert o.b==f.b[:len(o.b)] and f.b==m.b[:len(f.b)]
    assert m.d['images']==f.d['images']
    for a in [o,f,m]:
        assert a.d['buffers'][0]['byteLength']==len(a.b)
        for z in a.d['bufferViews']:
            assert z['buffer']==0 and z.get('byteOffset',0)+z['byteLength']<=len(a.b)
        for i in range(len(a.d['accessors'])):assert np.isfinite(a.arr(i)).all()
    assert o.d['asset']['extras']==dict(master=hashes[0],lod=0)
    assert o.d['materials']==descriptors(Read())
    assert all(not d.get('doubleSided',False) for d in o.d['materials'])
    assert not any(k in json.dumps(o.d['nodes']).lower() for k in ('01549','usaf','527th','gauge_','aggressor','insignia'))
    return dict(model=digest(runtime),conversion=digest(bound),inspection=digest(review),
                unchanged_geometry_bytes=len(o.b),parked_control_bytes=len(f.b))
def check_maps(o,f):
    known=load(scratch/'packed.json')
    rows=[]
    from PIL import Image
    assert len(o.d['textures'])==len(o.d['images'])==len(known)==len(textures)==20
    assert o.d['samplers'][0]['minFilter']==9987
    for i,(g,k) in enumerate(textures):
        im=o.d['images'][i]
        saved=known[i]
        assert o.d['textures'][i]['source']==i and im['uri']=='maps/'+key(g,k)+'.ktx2'
        p=rootout/im['uri']
        assert im['mimeType']=='image/ktx2'
        q=f.d['images'][i]
        assert q['name']==im['name'] and q['mimeType']=='image/png'
        raw=f.bytes(q['bufferView'])
        assert hashlib.sha256(raw).hexdigest()==saved['png_sha256']
        view=Image.open(io.BytesIO(raw))
        top,meta=ktx_verify(p,k,view.mode)
        for a,v in meta.items():assert saved[a]==v,(p,a,v)
        assert top.tobytes()==view.tobytes() and top.size==view.size
        assert meta['width']=={'Optics':512,'Gear':2048,'Cabin':4096 if k=='C' else 2048,'Markings':2048}.get(g,4096)
        meta.update(mips=len(meta['mip_bytes']),png_sha256=saved['png_sha256'],name=im['name'])
        if k=='N':
            v=np.asarray(top)
            assert v.shape[2]==3 and v[:,:,2].min()>=127
            meta['convention']='OpenGL +Y, positive Z reconstructed from BC5'
        rows.append(meta)
        del top,view
    return dict(levels=sum(m['mips']for m in rows),bcn_bytes=sum(m['gpu']for m in rows),
                disk_bytes=sum(m['disk']for m in rows),external_maps=rows)
def check_tracking(o,m):
    base=Read()
    ref=[clip(Read(x))for x in files[1:]]
    keys=set(ref[0])|set(ref[1])
    assert len(m.d['animations'])==3
    mat=globals_at(o)
    rows=[]
    for i,a in enumerate(m.d['animations']):
        copy=Read.__new__(Read)
        copy.b=m.b;copy.d=dict(m.d,animations=[a])
        tracks=clip(copy)
        assert set(tracks)==keys
        end=[118,16,1][i];must=ref[i] if i<2 else {}
        for key,(t,x) in tracks.items():
            n,k=key
            assert np.all(np.diff(t)>0) and t.min()>=0 and t.max()<=end+.0001
            if key in must:
                u,v=must[key]
                assert np.array_equal(t,u) and np.array_equal(x,v),key
            else:
                rest=np.array(base.nodes[n].get(k,standard[k]),'f')
                assert np.array_equal(t,[0.,end]) and (x==rest).all(),key
            if k=='rotation':assert np.max(abs(np.linalg.norm(x,axis=1)-1))<2e-5
        rows.append(dict(name=a['name'],tracks=len(tracks),source_tracks=len(must),padded_rest=len(tracks)-len(must),
                         duration_s=end,keys=sum(len(x) for x,v in tracks.values())))
    assert set(o.nodes)==set(base.nodes)|{'Batch_joint','Shell_fixed'}
    assert len(o.d['nodes'])==len(o.nodes)
    for n,a in base.nodes.items():
        b=o.nodes[n]
        assert o.parents.get(n)==base.parents.get(n)
        for k in ('translation','scale','rotation','extras'):assert a.get(k)==b.get(k),(n,k)
        assert np.max(abs(mat[n]-globals_orig[n]))<1.e-10,n
    return dict(preserved_nodes=len(base.nodes),animation=rows)
def elements(o):
    for name,mesh in o.mesh.items():
        for p in mesh['primitives']:
            attr={k:o.arr(a) for k,a in p['attributes'].items()}
            f=o.arr(p['indices']).astype(int).reshape(-1,3)
            yield name,p,attr,f
def chart(o):
    base=Read()
    mat=globals_at(o)
    skin,=o.d['skins']
    joints=[o.d['nodes'][j]['name']for j in skin['joints']]
    assert len(set(joints))==len(joints)==240
    ib=o.arr(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    err=float(np.max(abs(np.array([mat[n]for n in joints])@ib-np.eye(4))))
    assert err<1.e-6,err
    draws=triangles=verts=ranges=0
    transferred=Counter();skinned=0;hardware=Counter()
    corners={};allxyz=[];parts=set();tire_names=set()
    min_uv=1.;min_area=1.;dot=1.;lo=1.;hi=0.
    tangent=0.;angle=0.;usage=Counter()
    pins=[]
    source_ids=list(base.nodes)
    for name,p,attr,f in elements(o):
        a=attr['POSITION'].astype('d');uv=attr['TEXCOORD_0'].astype('d')
        n=attr['NORMAL'].astype('d');t=attr['TANGENT'].astype('d')
        assert all(len(z)==len(a) for z in attr.values())
        assert f.min()>=0 and f.max()<len(a) and p.get('mode',4)==4
        assert np.all(abs(t[:,3])==1.)
        assert max(np.max(abs(np.linalg.norm(v,axis=1)-1))for v in (n,t[:,:3]))<1.e-5
        tangent=max(tangent,float(abs((n*t[:,:3]).sum(1)).max()))
        lo=min(lo,float(uv.min()));hi=max(hi,float(uv.max()))
        u,v=(uv[f[:,1:]]-uv[f[:,:1]]).transpose(1,0,2)
        min_uv=min(min_uv,float(abs(u[:,0]*v[:,1]-u[:,1]*v[:,0]).min()))
        states=[(a,n)]
        if 'targets' in p:
            assert name.startswith('Carcass_')
            tire_names.add(name)
            z,=p['targets']
            states.append((a+o.arr(z['POSITION']),n+o.arr(z['NORMAL'])))
        for x,y in states:
            l,r=(x[f[:,1:]]-x[f[:,:1]]).transpose(1,0,2)
            cross=np.cross(l,r)
            area=np.linalg.norm(cross,axis=1)
            assert area.min()>1e-14,(name,p['material'],area.min())
            min_area=min(min_area,float(area.min()*.5))
            dot=min(dot,float(((cross/area[:,None])[:,None]*y[f]).sum(2).min()))
        if 'JOINTS_0' in attr:
            assert name=='Batch_joint' and o.d['accessors'][p['attributes']['WEIGHTS_0']]['normalized']
            assert (attr['WEIGHTS_0']==[255,0,0,0]).all() and (attr['JOINTS_0'][:,1:]==0).all()
            skinned+=len(f)
        draws+=1;triangles+=len(f);verts+=len(a)
        g=p['material'];usage[g]+=len(f)
        q=a@mat[name][:3,:3].T+mat[name][:3,3]+[0.,0.,origin]
        allxyz.append(q)
        first=0
        for kid,old,size,driver in p['extras']['rigidRanges']:
            key=source_ids[kid];owner=source_ids[driver]
            parts.add(key);ranges+=1
            sub=f[first:first+size];first+=size
            assert len(sub)==size
            if name=='Batch_joint':
                assert np.all(attr['JOINTS_0'][sub,0]==joints.index(owner)),(name,key)
            elif name=='Shell_fixed':assert owner==basis
            else:assert name==owner
            if g==6:transferred[key,old]+=size
            if g in (3,7) and old in (46,47,59,60,55,24,63):
                path=pngs/(o.d['images'][g*3 if g==3 else 19]['name']+'.png')
                corners.setdefault(path,[]).append((key,old,uv[sub],q[sub]))
            if key=='Airframe' and old==14:
                radome=q[sub];hardware['radome']=size
            if key=='Fittings' and q[sub,2].min()<apex:
                pins.append(q[sub][q[sub,2].max(1)<apex+.0001])
        assert first==len(f)
    assert tire_names=={'Carcass_Main_L','Carcass_Main_R','Carcass_Nose'}
    assert transferred=={('Markings',62):87}
    assert len(usage)==10 and tangent<.00001 and min_uv>=.999e-12 and dot>0.,(min_uv,dot,tangent)
    assert triangles<=150000 and draws<=55 and runtime.stat().st_size<=20*1024*1024
    assert lo>=-1e-6 and hi<=1.000001,(lo,hi)
    q=np.vstack(allxyz)
    zmin,zmax=q[:,2].min(),q[:,2].max()
    tip=np.vstack(pins)
    assert abs(tip[:,:,2].min()-delta)<1e-6 and abs(tip[:,:,2].max()-apex)<1e-6
    assert abs(zmin-delta)<1e-6 and abs(zmax-exit_plane)<1e-6 and abs(zmax-zmin-length)<1e-6
    rings=[]
    for d0 in (.0,.0010285,.00242,.00605,.01089,.01815,.0605,.1573,.3751,.81312,1.21):
        station=radome[abs(radome[:,:,2]-apex-d0)<1.e-6]
        x=np.unique(station[:,0].round(7))
        h=np.array([np.ptp(station[abs(station[:,0]-r)<1.e-7,1])for r in x])
        rings.append(dict(behind_mount_mm=round(d0*1000,4),width_mm=round(float(np.ptp(x)*1000),3),
                     depth_mm=round(float(np.ptp(station[:,1])*1000),3),
                     five_mm_inside_edge_mm=round(float(np.interp(x[-1]-.005,x,h)*1000),3)))
    assert all(b['width_mm']>a['width_mm'] and b['depth_mm']>a['depth_mm']for a,b in zip(rings,rings[1:]))
    lamps=[]
    for path,groups in corners.items():
        im=Image.open(path).convert('RGBA');img=np.asarray(im)
        for part,old,uv,q in groups:
            idx=np.floor(uv*im.width).astype(int)
            pixels=img[idx[:,:,1],idx[:,:,0]].reshape(-1,4)
            side='L' if q[:,:,0].max()<0 else 'R' if q[:,:,0].min()>0 else 'both'
            avg=pixels.mean(0)
            if old in (46,59):assert side=='L' and avg[0]>avg[1]*2.,(part,old,side,avg)
            if old in (47,60):assert side=='R' and avg[1]>avg[0]*2.,(part,old,side,avg)
            lamps.append(dict(part=part,sample=old,side=side,color=avg.round(2).tolist(),triangles=len(uv)))
    hardware['pitot']=len(tip)
    return dict(summary=dict(triangles=triangles,vertices=verts,draws=draws,materials=len(usage),textures=len(textures),
                glb=runtime.stat().st_size,meshes=len(o.mesh),rigid_ranges=ranges,
                represented_parts=len(parts),joints=len(joints),one_hot_triangles=skinned,tire_morphs=sorted(tire_names)),
                geometry=dict(min_area_m2=min_area,min_uv_det=min_uv,uv_span=[lo,hi],min_face_normal_dot=dot,
                max_normal_tangent_dot=tangent,max_inverse_bind_error=err,material_triangles=dict(usage)),
                lens_samples=lamps,forebody=dict(tip_station_m=float(zmin),exit_station_m=float(zmax),
                length_m=float(zmax-zmin),shorter_by_mm=delta*1000,triangles=dict(hardware),sections=rings))
globals_orig=globals_at(Read())
def run():
    check()
    o,f,m=map(Read,(runtime,bound,review))
    out=dict(identities=check_files(o,f,m),**check_tracking(o,m),**chart(o))
    print(out['summary'],out['geometry'],flush=True)
    out['interfaces']=interfaces(m)
    out['maps']=check_maps(o,f)
    print({k:v for k,v in out['maps'].items()if k!='external_maps'})
    dump(scratch/'export-check.json',out)


def interfaces(m):
    tmp=Read.__new__(Read);tmp.d=dict(m.d,animations=m.d['animations'][:1]);tmp.b=m.b
    c=clip(tmp)
    o=m
    def law(n):return json.loads(o.nodes[n]['extras']['ocs_motion'])
    def rot(n,s):
        a,b=c[n,'rotation']
        return Slerp(a,Rotation.from_quat(b))(s)
    def position(n,s=None):
        if s is None:return np.array(o.nodes[n].get('translation',[0.,0.,0.]))
        a,b=c[n,'translation']
        return np.column_stack([np.interp(s,a,u) for u in b.T])
    def angles(n,s):
        return np.rad2deg(rot(n,s).as_rotvec()@np.array(law(n)['axis']))
    def turn(n,d):
        prop=law(n)
        assert min(prop['travel'])<=d<=max(prop['travel'])
        return Rotation.from_rotvec(np.deg2rad(d)*normalize(np.array(prop['axis']))).as_quat()
    def error(x):
        return float(1000*np.max(np.linalg.norm(x,axis=1)))
    assert 'rotation' not in o.nodes['TailplanePivot'] and ('TailplanePivot','rotation') not in c
    assert {n for n,k in c if k=='scale'}=={'Chute_Link'}
    result={}
    commands=[]
    base=globals_at(o)
    for n in ['Stabilator_L','Stabilator_R']:
        assert law(n)['travel']==[-17,5] and o.parents[n]=='TailplanePivot'
    for l,r,d,brake,g in [(0,0,0,0,0),(14,-18.5,-8.5,30,39),(-18.5,14,-17,45,78),
                     (-35,25,5,45,78),(25,-35,2.5,30,39),(0,0,0,0,0)]:
        target={n+'_'+s:v for s,v0 in zip('LR',(l,r))for n,v in [('Aileron',v0),('Stabilator',d),('GunGasDeflector',g),('SpeedBrake',brake)]}
        state=globals_at(o,{(n,'rotation'):turn(n,v)for n,v in target.items()})
        assert np.allclose(state['TailplanePivot'],base['TailplanePivot'])
        read={}
        for n,v in target.items():
            assert n in o.mesh
            r=Rotation.from_matrix(state[n][:3,:3]@base[n][:3,:3].T).as_rotvec()
            actual=float(np.rad2deg(r@np.array(law(n)['axis'])))
            assert abs(v-actual)<.00005 and np.max(abs(state[n][:3,3]-base[n][:3,3]))<1.e-9
            read[n]=round(actual,4)
        commands.append(read)
    result['world_angles_deg']=commands
    times=[0.,15.,16.5,17.,18.,19.,21.,34.,35.,36.,37.,38.,39.,40.,41.,118.]
    result['gear']={'times_s':times,'reads_deg':{}}
    for tag,v in [('Nose',94.),('Main_L',-107.),('Main_R',107.)]:
        n='LandingGear_'+tag
        a=angles(n,times)
        assert np.max(abs(a[[0,1,12,13,14,15]]))<1e-4 and np.max(abs(a[[6,7]]-v))<1e-4
        assert np.min(np.diff(a[1:7]/v))>=-1.e-5 and np.max(np.diff(a[7:14]/v))<=1.e-5
        result['gear']['reads_deg'][n]=a.round(4).tolist()
    for n in ('NoseDoor_Aft','NoseDoor_Forward','TrunnionDoor_L','TrunnionDoor_R','MainDoor_Inboard_L','MainDoor_Inboard_R'):
        a=angles(n,times);p=law(n)
        assert np.max(abs(a[[0,1,13,14,15]]-p['rest_degrees']))<1.e-4,n
        assert np.max(abs(a[[2,3,4,5,9,10,11]]-p['open_degrees']))<1.e-4,n
        assert np.max(abs(a[[6,7]]))<1.e-4
        result['gear']['reads_deg'][n]=a.round(4).tolist()
    for side in 'LR':
        n='SpeedBrake_'+side;j='BrakeJack_'+side;rod='BrakeRod_'+side
        s=np.linspace(29.65,34.35,1129)
        p=law(j)['jack']
        anchor=position(j);pin=position(n)+rot(n,s).apply(p['pin'])
        shaft=np.linalg.norm(np.array(p['origin'])+np.array(p['pin']))
        axis=rot(rod,s).apply([0.,0.,1.])
        miss=error(position(rod,s)+axis*shaft-pin)
        bore=error(np.cross(axis,position(rod,s)-anchor))
        assert max(miss,bore)<.1,(j,miss,bore)
        assert abs(angles(n,32.)-45.)<1.e-4
        result[j]=dict(sampling_hz=240,peak_pin_mm=miss,peak_coaxial_mm=bore,length_mm=float(shaft*1000))
        s=np.linspace(5.,11.5,781)
        vectors=[];diff=[];errors=[];offset=[]
        for i in range(32):
            suffix=f'{side}_{i:02}'
            n='J85_Feather_'+suffix
            assert law(n)['group']=='Nozzle_'+side
            v=angles(n,s)
            vectors.append(v)
            assert abs(v.min()+7.5)<.0001 and abs(v[0])+abs(v[-1])<1.e-5
            if i%2:continue
            j='PetalJack_'+suffix;rod='PetalRod_'+suffix
            target=position(n)+rot(n,s).apply(position(rod)-position(n))
            errors.append(error(target-position(rod,s)))
            axis=rot(rod,s).apply([0.,0.,1.])
            diff.append(error(np.cross(target-position(j),axis)))
            offset.append(error(rot(j,s).apply([0.,0.,1.])-axis))
        spread=float(np.ptp(vectors,axis=0).max())
        assert spread<.001 and max(errors+diff+offset)<.1,(side,spread,max(errors),max(diff),max(offset))
        result['Nozzle_'+side]=dict(sampling_hz=120,grouped_leaves=len(vectors),end_deg=-7.5,spread_deg=spread,
                                jacks=len(errors),max_pin_mm=max(errors),max_coaxial_mm=max(diff))
        x=angles('GunGasDeflector_'+side,[0,20.95,21.33,22.8,118])
        assert np.max(abs(x-[0,78,78,0,0]))<.0001
        result['GunGasDeflector_'+side]=x.round(4).tolist()
    return result
if __name__=='__main__':run()
