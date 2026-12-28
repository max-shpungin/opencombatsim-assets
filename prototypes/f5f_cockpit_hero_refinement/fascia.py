# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 3. Resolve the fixed pedestal returns and the player-facing hardware.
glTF axes in local millimetres. Do not relocate a control, plate or optical datum.
"""
from collections import Counter
import numpy as np
from generate import unit


def replace_faces(a,repack,key,keep,added,material):
    v,n,t,f=a.unpack(key)
    pieces=[]
    for points,normals,uv,faces in added:
        pieces.append(faces+len(v))
        v,n,t=(np.vstack(pair) for pair in ((v,points),(n,normals),(t,uv)))
    assert sum(name==material for name,_ in a.parts[key]['extras']['source_runs'])==1
    repack(a,key,v,n,t,f,keep,(material,np.vstack(pieces)))


def lower_return(a,repack,station):
    # The lower lip at -708.64 ran back through the side at -707. Fold
    # the web to a point 1.96 mm behind the lip, then close BOTH ends.
    key=(station+'_Panels','E3_shell_Paint_PBR')
    v,n,t,f=a.unpack(key)
    x,y,z=v.T
    hit=((abs(x+282)<.01)|(abs(x+435)<.01))&(y<-600)&(y>-725)&(z<-643)&(z>-707)
    remove=hit[f].all(1)
    assert remove.sum()==16
    points=np.unique(v[hit],axis=0)
    course=np.array([[-708.64,-658.04],[-621.84,-680.04],[-621.84,-684],
                     [-627.64,-690],[-707,-690],[-707,-658.04]])
    sides=[]
    for xx in (-282,-435):
        dist=np.linalg.norm(points[:,None]-np.c_[np.full(6,xx),course],axis=2)
        assert max(dist.min(0))<.02
        wall=points[dist.argmin(0)]
        wall[-1,2]=-660
        sides.append(wall)
    pieces=[]
    tris=np.array([[0,5,1],[5,4,3],[5,3,1],[1,3,2]])
    for sign,p in zip((1,-1),sides):
        uv=np.c_[1880.4-2.48*(p[:,2]+658.04),235.6-2.48*(p[:,1]+708.64)]
        pieces.append((p,np.tile([sign,0,0],(6,1)),uv,tris[:,::sign]))
    for i in range(6):
        j=(i+1)%6
        p=np.vstack([sides[0][i],sides[0][j],sides[1][j],sides[1][i]])
        normal=unit(np.cross(p[1]-p[0],p[2]-p[0]))
        # Keep the original front, top, and sloped channel projections.
        uv=[]
        for q in p:
            mask=remove&(np.linalg.norm(v[f]-q,axis=2)<.001).any(1)
            rows=f[mask]
            if len(rows):
                r=v[rows]
                row=rows[np.argmax(unit(np.cross(r[:,1]-r[:,0],r[:,2]-r[:,0]))@normal)]
                uv.append(t[row[np.argmin(np.linalg.norm(v[row]-q,axis=1))]])
            else:
                uv.append(None)
        if i>=4:
            # Same folded-shell colour field as the two ends.
            uv=np.array([[1882,228],[1882,226],[1890,226],[1890,228]])
        pieces.append((p,np.tile(normal,(4,1)),uv,np.array([[0,1,2],[0,2,3]])))
    edges=Counter()
    for p,norm,uv,faces in pieces:
        xyz=p[faces]
        cross=unit(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))
        assert np.min(np.sum(cross*norm[faces[:,0]],axis=1))>.999
        for tri in xyz:
            for l,r in zip(tri,np.roll(tri,-1,axis=0)):
                edges[tuple(l),tuple(r)]+=1
    assert len(edges)==60 and all(edges[b,a0]==1 for a0,b in list(edges))
    run=a.parts[key]['extras']['source_runs'][0][0]
    replace_faces(a,repack,key,~remove,pieces,run)


def spindles(a):
    # All four dimensions of the red lip were cut down to a dodecagon
    # around the 20-sided optical filter. Match the filter's angular pitch.
    key=('ArrestingHook_Plunger','F2_Finishes')
    v,n,t,f=a.unpack(key)
    assert len(f)==144
    theta=np.arange(21)*np.pi/10
    radial=np.c_[np.cos(theta),np.sin(theta),np.zeros(21)]
    rows=[]; normals=[]; uv=[]
    # Four mm travel. Mouth still clears the 4.41 mm filter land.
    for r,z,tilt,line in [(7.45,.25,0,0),(7.45,5.21,8,1),(7.14,6.41,32,3),
                          (6.36,7.01,76,4),(4.88,7.01,108,6),(4.47,6.65,151,7),(4.47,5.68,180,9)]:
        rows.append(radial*r+[0,0,z])
        rad=np.deg2rad(tilt)
        normals.append(np.cos(rad)*radial+[0,0,np.sin(rad)])
        uv.append(np.c_[1386+np.arange(21)%2*3,np.full(21,10+line)])
    quads=np.arange(126).reshape(-1,21)[:,:-1].ravel()[:,None]+[0,1,22,21]
    faces=np.vstack([quads[:,[0,1,2]],quads[:,[0,2,3]]])
    for mesh in a.doc['meshes']:
        for part in mesh['primitives']:
            if part['indices']==a.parts[key]['indices']:
                part['extras']['source_runs'][0][1]=len(faces)
    a.put(key,np.vstack(rows),np.vstack(normals),np.vstack(uv),faces)


def fix_corners(a):
    # The rotary pointer and hub share a smooth normal across an inside
    # corner. Balance the normals only at that crease. Leave the physical position, picked
    # faces, UVs and index sharing within each control family unchanged.
    for key,prim in a.parts.items():
        if not isinstance(key,tuple) or key[1]!='F2_Finishes':
            continue
        v,n,t,f=a.unpack(key)
        xyz=v[f]
        ns=unit(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))
        cos=(n[f]*ns[:,None]).sum(2)
        if cos.min()>0:
            continue
        assert ('knob' in key[0] or 'selector' in key[0] or key[0].endswith(('_Panels','ThrottleLever_R'))),key
        for idx in np.unique(f[cos<=0]):
            group=ns[(f==idx).any(1)]
            value=n[idx]
            for _ in range(40):
                dot=group@value
                if dot.min()>.055:
                    break
                value=unit(value+(.08-dot.min())*group[dot.argmin()])
            if (group@value).min()>.04:
                n[idx]=value
                continue
            # Tight concave ridges can have opposed flanks. Split against
            # the flat side without changing indexed corner positions.
            assert key[0].endswith('_Panels')
            for face in np.flatnonzero((f==idx).any(1)&(ns@n[idx]<=0)):
                f[face,f[face]==idx]=len(v)
                v=np.vstack([v,v[idx]])
                n=np.vstack([n,ns[face]])
                t=np.vstack([t,t[idx]])
        a.put(key,v,n,t,f)


def camera_drive(v,n,t,f,a,sheet):
    # An old flat-colour tile folded one half of the seconds-drive end
    # over the other half. Give each broad plane a single affine chart.
    from forwardwork import swatch
    from tread import bell,field,smooth
    x,y,z=v.T
    box=(x>116.7)&(x<140.3)&(y>-74.1)&(y<-52.95)&(z>-668.1)&(z<-591.9)
    base=(abs(t[:,0]-2003)<2.5)
    for side,(axis,level,u,w,scale,mid) in enumerate((
            (2,-592,x-128.5,-y-63.51,4.,1588),
            (0,140.25,-y-63.51,-z-630,2.8,1756),
            (1,-53,x-128.5,-z-630,2.,1956))):
        active=(box&base&(abs(v[:,axis]-level)<.005))[f].all(1)
        ids=np.unique(f[active])
        assert active.sum()==2 and len(ids)==4 and not np.isin(ids,f[~active]).any()
        t[ids]=np.c_[64+scale*u[ids],mid+scale*w[ids]]
        # In each chart the edge highlight stops before the coating
        # returns onto the original chamfer. No hard-painted black lines.
        if side==1:
            t[ids,0]-=20
        if side==2:
            t[ids,0]+=20
    for left,top,width,height,mid,cx,pitch,hw,hh in (
            (8,1530,112,108,1588,64,4.,10.7,9.65),
            (8,1638,72,236,1756,44,2.8,9.25,37.2),
            (48,1874,72,164,1956,84,2.,10.49,37.2)):
        y0,x0=np.indices((height,width))
        uu=(x0+left+.5-cx)/pitch
        vv=(y0+top+.5-mid)/pitch
        edge=np.minimum(hw-abs(uu),hh-abs(vv))
        grain=field(x0,y0,1.75,mid)
        tide=field(x0,y0,9.,mid+17)
        nick=smooth(.12+.58*grain+.26*tide)*bell((edge-.25)/.35)
        footprint=np.zeros_like(edge)
        if cx==84:
            footprint=bell((np.hypot(uu,vv+26)-8.35)/.85)
        if cx==44:
            footprint=bell((np.hypot(uu+.86,vv+8)-4.7)/.54)
        tone=35+grain+1.5*tide+34*nick-15*footprint
        rgb=np.dstack([tone,tone+3,tone+6])
        orm=np.dstack([255-75*footprint,147+4*tide-35*nick,32+95*nick])
        swatch(a,sheet,(left,top),rgb,orm,.012*grain-.06*nick,1.6)


def camera_details(a,sheet,repack):
    key=('Pilot_Fittings','F2_Finishes')
    v,n,t,f=a.unpack(key)
    x,y,z=v.T
    camera_drive(v,n,t,f,a,sheet)
    # The magazine opening is a 6 mm straight land with circular ends.
    # Interpolate the return normal round the actual cut, including the
    # four tangent vertices. Keep the flat cover and bed independent.
    dx=x-np.clip(x,-55.5,55.5)
    dz=z-np.clip(z,-593,-587)
    r=np.hypot(dx,dz)
    inner=((abs(y+53)<.001)&(abs(r-10)<.01))|(((abs(y+54.2)<.001)|(abs(y+63)<.001))&(abs(r-9)<.01))
    for bevel in (False,True):
        mask=inner[f].all(1)&(np.ptp(y[f],axis=1)>.1)&((y[f].mean(1)>-55)==bevel)
        ids=np.unique(f[mask])
        assert len(ids)==80 and not np.isin(ids,f[~mask]).any()
        tilt=np.deg2rad(np.where(y[ids]>-54,59.,24.) if bevel else np.where(y[ids]>-55,15.,0.))
        d=-np.cos(tilt)/r[ids]
        n[ids]=np.c_[dx[ids]*d,np.sin(tilt),dz[ids]*d]
    # Mitre the two bearing plates. Inset the cheek at the casting edge,
    # keep the stud and pin lands and the through-glass offsets unchanged.
    parts=[]
    for sign in (-1,1):
        plate=(abs(x-sign*74.46)<.01)|(abs(x-sign*81.4)<.01)
        plate&=(y>=-51.01)&(y<16.01)&(z<-610)&(z>-690)&(abs(t[:,0]-760)<4)
        wall=plate[f].all(1)&(np.ptp(x[f],axis=1)>5)
        assert wall.sum()==40
        for xx,face_sign in [(74.46,-sign),(81.4,sign)]:
            end=plate&(abs(x-sign*xx)<.01)
            face=end[f].all(1)
            assert face.sum()==20
            q=np.unique(f[face])
            assert not np.isin(q,f[~face]).any()
            rim_ids=np.unique(f[wall])
            rim_ids=rim_ids[end[rim_ids]]
            normals={}
            for row in f[wall]:
                p=v[row]
                normal=unit(np.cross(p[1]-p[0],p[2]-p[0]))
                for h in row:
                    normals.setdefault(tuple(v[h]),{})[tuple(normal.round(5))]=normal
            inset={}
            for h in q:
                pt=tuple(v[h])
                dirs=np.array(list(normals[pt].values()))
                move=np.linalg.lstsq(dirs,np.full(len(dirs),-.43),rcond=None)[0]
                assert np.linalg.norm(move)<1.8
                if abs(y[h]+51)<.01:
                    move[1]=0
                inset[pt]=v[h]+move
            # Build a continuous 0.43 mm machined edge against the existing
            # side faces, with a small radius at each end of the bevel.
            for row in f[wall]:
                ids=row[end[row]]
                if len(ids)!=2:
                    continue
                i,j=ids
                if (list(row).index(i)+1)%3!=list(row).index(j):
                    i,j=j,i
                axis=np.array([face_sign,0,0])
                offset=.43*axis
                p=np.array([v[j]-offset,v[i]-offset,inset[tuple(v[i])],inset[tuple(v[j])]])
                outward=unit(np.cross(p[1]-p[0],p[2]-p[0]))
                assert outward@axis>0
                side=unit(outward-(outward@axis)*axis)
                norm=np.array([unit(side+.36*axis)]*2+[unit(.36*side+axis)]*2)
                uv=[[1740,533],[1950,533],[1950,554],[1740,554]]
                parts.append((p,norm,uv,np.array([[0,1,2],[0,2,3]])))
            v[q]=np.array([inset[tuple(v[h])] for h in q])
            v[rim_ids,0]-=.43*face_sign
    a.put(key,v,n,t,f)
    from finish import refresh
    refresh(a)
    replace_faces(a,repack,key,np.ones(len(f),bool),parts,'FS_37038_INSIGNIA_FLAT_BLACK')


def apply(a,sheet,repack):
    from finish import refresh
    for station in ('Pilot','Instructor'):
        lower_return(a,repack,station)
    spindles(a)
    refresh(a)
    camera_details(a,sheet,repack)
    refresh(a)
    fix_corners(a)
