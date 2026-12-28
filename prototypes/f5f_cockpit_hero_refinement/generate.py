# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Re-form the installed camera and instrument hands in the approved B-8 export.
Run with Blender --background --factory-startup --python-exit-code 1 -P generate.py.
Measurements and forming profiles below use mm in the glTF local axes.
"""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE))
import pass1

# Interiors of existing constant-color finish cells, in 2048 sheet pixels.
BLACK, WHITE, STEEL, SATIN, EDGE, WELL = (1546,10),(1482,10),(1674,10),(1070,10),(1970,10),(230,182)
QUAD = np.array([(0,0),(1,1),(3,9),(2,4)])


def unit(v):
    return v / np.linalg.norm(v,axis=-1,keepdims=True)


class Assembly:
    """Preserve packed overlaps, indices into the document and the original image bytes."""
    def __init__(self):
        raw = pass1.GLB.read_bytes()
        assert sha256(raw).hexdigest()==pass1.EXPECTED
        size = struct.unpack_from('<I',raw,12)[0]
        self.doc = json.loads(raw[20:20+size])
        self.blob = raw[size+28:]
        self.pending = {}
        self.parts = {}
        for node in self.doc['nodes']:
            if 'mesh' in node:
                for p in self.doc['meshes'][node['mesh']]['primitives']:
                    if self.doc['materials'][p['material']]['name']=='F2_Finishes':
                        self.parts[node['name']]=p

    def array(self,i):
        a=self.doc['accessors'][i]
        v=self.doc['bufferViews'][a['bufferView']]
        assert 'byteStride' not in v and not a.get('byteOffset')
        dtype={5121:'u1',5123:'<u2',5126:'<f4'}[a['componentType']]
        data=np.frombuffer(self.blob,dtype,v['byteLength']//np.dtype(dtype).itemsize,v['byteOffset'])
        return data.reshape(a['count'],-1)

    def unpack(self,name):
        p=self.parts[name]
        v,n,t=[self.array(p['attributes'][k]).astype(float) for k in ('POSITION','NORMAL','TEXCOORD_0')]
        return v*1000,n,t*2048,self.array(p['indices']).reshape(-1,3).astype(int)

    def put(self,name,v,n,t,f):
        assert len(v)==len(n)==len(t) and 0<=f.min() and f.max()<len(v)
        p=self.parts[name]
        assert sum(r[1] for r in p['extras']['source_runs'])==len(f)
        for i,x in zip([p['attributes'][k] for k in ('POSITION','NORMAL','TEXCOORD_0')]+[p['indices']],
                       [v*.001,n,t/2048,f.reshape(-1,1)]):
            a=self.doc['accessors'][i]
            old=self.array(i)
            value=x.astype(old.dtype)
            if np.array_equal(value,old):
                continue
            if old.dtype.kind=='u':
                assert np.array_equal(value,x)
            if i in self.pending:
                # Both RPM sides and both stations intentionally share streams.
                assert self.pending[i]==value.tobytes(),(name,i)
                continue
            self.pending[i]=value.tobytes()
            if 'min' in a:
                a.update(min=value.min(0).tolist(),max=value.max(0).tolist())

    def encode(self):
        views=self.doc['bufferViews']
        data=bytearray(self.blob)
        jobs=[]
        for i,value in self.pending.items():
            a=self.doc['accessors'][i]
            v=views[a['bufferView']]
            a['count']=len(value)//self.array(i).strides[0]
            start,end=v['byteOffset'],v['byteOffset']+v['byteLength']
            assert not any(w is not v and w['byteOffset']<end and w['byteOffset']+w['byteLength']>start
                           for w in views)
            jobs.append((start,end,value,v))
        for start,end,value,v in sorted(jobs,reverse=True):
            padded=value+bytes(-len(value)%4)
            old_end=(end+3)//4*4
            assert not any(end<=w['byteOffset']<old_end for w in views)
            data[start:old_end]=padded
            v['byteLength']=len(value)
            for w in views:
                if w['byteOffset']>=end:
                    w['byteOffset']+=len(padded)-(old_end-start)
        self.doc['asset']['generator']='OpenCombatSim / F-5F hero pass 2 with frozen OTTO B-8'
        self.doc['buffers'][0]['byteLength']=len(data)
        head=json.dumps(self.doc,separators=(',',':'),allow_nan=False).encode()
        head+=b' '*(-len(head)%4)
        return (struct.pack('<4sIII4s',b'glTF',2,len(head)+len(data)+28,len(head),b'JSON')+
                head+struct.pack('<I4s',len(data),b'BIN\0')+data)


def attitude_rims(name,v,t,f):
    # Primary and standby cups share the respective ring section in both
    # stations. Keep the crystal seat and relief cuts. Use the existing
    # anodized edge on the roll and non-reflective well inside the bore.
    rear=name=='Instructor_Fittings'
    for x,y,r,count in [(-71 if rear else -130,-197,37.70,70),
                        (-126 if rear else -182.5,-363,26.415,72)]:
        radii=np.linalg.norm(v[f][:,:,:2]-[x,y],axis=2)
        lo,hi=radii.min(1),radii.max(1)
        bevel=(abs(lo-r-1.53)<.04)&(abs(hi-r-2.35)<.04)
        well=(hi<r+.035)&(lo>r-1.09)&(np.ptp(v[f][:,:,2],axis=1)>1)
        assert bevel.sum()==64 and well.sum()==count
        for mask,paint in [(bevel,EDGE),(well,WELL)]:
            ids=np.unique(f[mask])
            assert not np.isin(ids,f[~mask]).any()
            assert set(t[ids,0])=={1070,1071,1072}
            t[ids]+=np.subtract(paint,SATIN)


def camera(a):
    name='sight_camera_load_lock'
    v,n,t,f=a.unpack(name)
    # Turn a broad polished chamfer around the blind bore. Retain the drill,
    # slot clearance, shoulder, cap radius and the complete 6.3 mm stroke.
    r=np.linalg.norm(v[:,:2],axis=1)
    v[np.isclose(r,4.62)&np.isclose(v[:,2],5.82),2]=5.44
    v[np.isclose(r,4.05),:2]*=3.81/4.05
    v[np.isclose(r,1.24),:2]*=1.66/1.24
    u=unit(v[:,:2])
    for face in f:
        q=v[face]
        if np.ptp(q[:,2])<.01:
            continue
        dz=q[:,2].max()-q[:,2].min()
        dr=np.linalg.norm(q[q[:,2].argmin(),:2])-np.linalg.norm(q[q[:,2].argmax(),:2])
        sign=-1 if r[face].max()<2 else 1
        n[face]=sign*unit(np.column_stack([u[face]*dz,np.full(3,dr)]))
    a.put(name,v,n,t,f)

    name='Pilot_Fittings'
    v,n,t,f=a.unpack(name)
    attitude_rims(name,v,t,f)
    q=v[f]
    band=np.where(np.isclose(q[:,:,1].min(1),-95.4)&np.isclose(q[:,:,1].max(1),-92.6)&
                  (q[:,:,2].max(1)<-557.9)&(q[:,:,2].min(1)>-705))[0]
    assert len(band)==40 and np.all(np.diff(band)==1)
    # The 20 original quads ran straight from the plinth to the shell.
    # Replace this chamfer by a return, a rolled lip and a recessed seam.
    # Preserve both mating perimeters, including the radiused corners.
    rings=[(-95.4,1.),(-94.6,.18),(-93.94,.12),(-93.45,.47),(-92.6,0.)]
    blocks=[]
    faces=[]
    free=sorted(set(f[band].flatten()))
    assert len(free)==80 and not set(free).intersection(np.delete(f,band,axis=0).flatten())
    for i in band[::2]:
        a0,b0,c0=f[i]
        a1,c1,d0=f[i+1]
        assert a0==a1 and c0==c1 and v[b0,1]<v[c0,1]
        bottom,top=v[[a0,b0]],v[[d0,c0]]
        def station(h,w):
            pair=top+(bottom-top)*w
            pair[:,1]=h
            return pair
        for k,paint in enumerate([EDGE,STEEL,BLACK,WELL]):
            pts=np.vstack([station(*rings[k]),station(*rings[k+1])[::-1]])
            normal=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
            start=len(blocks)*4
            blocks.append(np.column_stack([pts,np.tile(normal,(4,1)),QUAD+paint]))
            faces.extend(start+np.array([[0,1,2],[0,2,3]]))
    patch=np.vstack(blocks)
    ids=np.r_[free,np.arange(len(v),len(v)+len(patch)-len(free))]
    mesh=np.vstack([np.column_stack([v,n,t]),patch[len(free):]])
    mesh[ids]=patch
    f=np.vstack([f[:band[0]],ids[np.array(faces)],f[band[-1]+1:]])
    runs=a.parts[name]['extras']['source_runs']
    # The batch records original material provenance. Keep its triangle totals coherent.
    run=next(r for r in runs if r[0]=='Blue black anodized edges')
    run[1]+=len(f)-len(q)
    a.put(name,mesh[:,:3],mesh[:,3:6],mesh[:,6:],f)
    name="Instructor_Fittings"
    v,n,t,f=a.unpack(name)
    attitude_rims(name,v,t,f)
    a.put(name,v,n,t,f)


def blades(a):
    """Stamp the blades to their old radii and depths with separate paint at the shank."""
    for name,p in a.parts.items():
        if not name.startswith(('Needle_Altimeter_','Needle_AOA_','Needle_RPM_','Needle_EGT_','Needle_VSI_')):
            continue
        old,_,_,faces=a.unpack(name)
        pt=old[np.linalg.norm(old[:,:2],axis=1).argmax(),:2]
        forward=unit(pt)
        right=forward[::-1]*[1,-1]
        # (half width, fractional length) measured from the bearing axis.
        if 'Altimeter' in name:
            profile=[(.39,-.11),(.39,.615),(1.94,.668),(1.82,.887)]
        elif name.endswith('units'):
            profile=[(.57,-.08),(.64,.51),(.42,.81)]
        elif 'RPM' in name:
            profile=[(.45,-.18),(.45,.344),(1.63,.36),(.79,.857)]
        elif 'AOA' in name:
            profile=[(.52,-.18),(.52,.22),(1.83,.24),(.68,.87)]
        elif 'VSI' in name:
            profile=[(1.17,-.08),(1.13,.53),(.8,.90)]
        else:
            profile=[(1.34,-.08),(1.3,.55),(.82,.82)]
        outline=profile+[(0,1)]+[(-w,h) for w,h in reversed(profile)]
        # Start at the left end of the counterweight, then traverse CCW.
        outline=outline[-1:]+outline[:-1]
        points=np.array([w*right+h*pt for w,h in outline])
        count=len(points)
        # Two planar pieces per cap sharing a welded paint boundary.
        dark=count==9
        height=old[:,2].max()
        groups={BLACK:[],WHITE:[]}
        def patch(corners,paint):
            xyz=np.array([(*points[i],z) for i,z in corners])
            normal=unit(np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0]))
            uv=np.array([(0,0)]+[(1,1) if i%2 else (2,4) for i in range(1,len(corners))])
            groups[paint].append(np.column_stack([xyz,np.tile(normal,(len(xyz),1)),uv+paint]))
        for z,step in [(0,-1),(height,1)]:
            patch([(i,z) for i in [0,1,2,count-1][::step]],BLACK if dark else WHITE)
            # Triangulate from the tip so both shoulders stay inside the contour.
            tip=count//2+1
            contour=list(range(tip,count))+list(range(2,tip))
            patch([(tip,z)]+[(i,z) for i in contour[1:][::step]],WHITE)
        for i in range(count):
            j=(i+1)%count
            patch([(i,0),(j,0),(j,height),(i,height)],BLACK if dark and i in (0,1,count-1) else WHITE)
        chunks=[]
        indices=[]
        runs=[]
        size=0
        for paint,parts in groups.items():
            if not parts:
                continue
            start=len(indices)
            for block in parts:
                for j in range(1,len(block)-1):
                    indices.append((size,size+j,size+j+1))
                chunks.append(block)
                size+=len(block)
            runs.append(['FS_37038_INSIGNIA_FLAT_BLACK' if paint==BLACK else 'FS_37875_INSIGNIA_WHITE | Shell',
                         len(indices)-start])
        mesh=np.vstack(chunks)
        assert len(indices)==len(faces)
        for prefix in ('','Rear_'):
            peer=a.parts[prefix+name]
            assert peer['attributes']==p['attributes']
            peer['extras']['source_runs']=runs
        a.put(name,mesh[:,:3],mesh[:,3:6],mesh[:,6:],np.array(indices))


def standby(a):
    """Differentiate the small standby miniature. Keep its bead on zero and
    its two original guide shoes. No changes to either globe or trim law.
    """
    name='Dial_Standby_Aircraft'
    v,n,t,f=a.unpack(name)
    assert a.parts[name]['attributes']==a.parts['Rear_'+name]['attributes']
    x=abs(v[:,0])
    for start,end in [(5.073,4.42),(12.1752,5.28),(17.5018,10.61)]:
        mask=np.isclose(x,start,atol=.001)
        v[mask,0]=np.sign(v[mask,0])*end
    # Retain an unlit shoulder between the two short enamel bars and the W.
    # The dark outer carrier falls away to uncover the horizon dashes.
    bars=(x>12)&(x<18)&(v[:,2]>.35)
    v[bars,1]*=1.22
    shoulder=(x>5)&(x<6)
    v[shoulder,1]-=.62
    q=v[f]
    y=abs(q[:,:,0]).mean(1)
    paint=(q[:,:,2].min(1)>.30)&((y<4.43)|((y>5.27)&(y<10.62)))
    assert paint.sum()==18
    # Share no UVs across a paint change. Preserve the three distinct
    # corners of every original atlas island, also at half precision.
    coords=[]
    faces=[]
    counts=[]
    surface=unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    normals=np.zeros_like(n)
    for i in range(3):
        np.add.at(normals,f[:,i],surface)
    normals=unit(normals)
    metal=(np.arange(len(f))>=80)&(np.arange(len(f))<152)&~paint
    for group,color in [(~paint&~metal,BLACK),(metal,(1578,10)),(paint,WHITE)]:
        ids,local=np.unique(f[group].flatten(),return_inverse=True)
        shift=np.select([t[ids,0]>=1610,t[ids,0]>=1578],[1610,1578],default=1546)
        uv=t[ids]+np.array(color)-np.column_stack([shift,np.full(len(ids),10)])
        faces.append(local.reshape(-1,3)+sum(map(len,coords)))
        coords.append(np.column_stack([v[ids],normals[ids],uv]))
        counts.append(int(group.sum()))
    assert counts==[84,68,18]
    for prefix in ('','Rear_'):
        runs=a.parts[prefix+name]['extras']['source_runs']
        for row,count in zip(runs,counts,strict=True):
            row[1]=count
    mesh=np.vstack(coords)
    a.put(name,mesh[:,:3],mesh[:,3:6],mesh[:,6:],np.vstack(faces))


def generate():
    a=Assembly()
    camera(a)
    blades(a)
    standby(a)
    data=a.encode()
    print('Candidate',len(data),sha256(data).hexdigest())
    (HERE/'f5f_2seat.glb').write_bytes(data)


if __name__=='__main__':
    generate()
