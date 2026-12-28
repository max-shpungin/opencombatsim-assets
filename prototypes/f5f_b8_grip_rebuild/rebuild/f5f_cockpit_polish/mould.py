# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rolled edges and socket housings. All coordinates are millimetres from the joint."""
import numpy as np


def lands():
    points,faces,uv = [],[],[]

    def section(rows, n=20, slope=0., tile=(.0625,.9375), skew=0.):
        # Rounded annular cross sections. Each last course curls back into the die.
        base=len(points)
        for j,(x,y,z,w,d) in enumerate(rows):
            for k in range(n+1):
                a=2*np.pi*k/n
                u,v=np.cos(a),np.sin(a)
                points.append((x+w*u,y+d*v,z+slope*w*u+skew*d*v))
                uv.append((tile[0]+.092*(k/n-.5),tile[1]-.084*(j/(len(rows)-1)-.5)))
                if k and j:
                    i=len(points)-1
                    faces.extend([(i-n-2,i-n-1,i),(i-n-2,i,i-1)])
        # Weld the normal across the UV wrap.
        for j in range(len(rows)):
            wrap.append((base+j*(n+1),base+j*(n+1)+n))

    wrap=[]
    # Projecting release boss. Lower toe is more forward than the socket.
    section([(-17,29,118,1,1),(-20,29,118.3,7.6,8.5),(-20,29,119.2,9.1,9.6),
             (-20,29,121,10,10.5),(-24.1,25.5,146.9,10.45,10.85),
             (-24.1,25.5,148.3,10.22,10.55),(-24.1,25.5,149.0,9.61,9.93),
             (-24.1,25.5,149.19,8.5,8.5)],n=24)
    # Right-hand heel. A rolled rim is visible from both ends of the grip.
    section([(15,0,21.45,7.,11.),(16.2,.1,21.56,21.9,20.),(16.2,.1,22.1,23.,20.9),
             (16.2,.1,23.3,23.5,21.35),(16.2,.1,24.4,23.2,21.),
             (16.2,.1,25.05,22.35,20.25),(12,0,25.18,6.,11.)],
            n=20,slope=-.043,skew=.045)
    # Raise the wiper around the rocking cap with an inclined, stepped bezel.
    section([(-24.96,26.54,78.,8.9,8.9),(-24.96,26.54,81.7,9.,9.),
             (-24.96,26.54,82.4,8.5,8.5),(-24.96,26.54,82.6,6.8,6.8),
             (-24.96,26.54,82.15,4.,4.),(-24.96,26.54,80.,3.9,3.9)],
            n=16,slope=.18,tile=(.945,.827))

    xyz=np.asarray(points)
    tri=np.asarray(faces)
    a,b,c=xyz[tri].transpose(1,0,2)
    normal=np.cross(b-a,c-a)
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    smooth=np.zeros_like(xyz)
    for idx in tri.T:
        np.add.at(smooth,idx,normal)
    for a,b in wrap:
        smooth[a]=smooth[b]=smooth[a]+smooth[b]
    smooth/=np.linalg.norm(smooth,axis=1)[:,None]
    return xyz,smooth,np.array(uv),tri


def scallops(pos, normals, uv, faces):
    # Quarter the long edges through the three finger saddles. Taper back
    # to the intact insert border without any unmatched edge subdivisions.
    x,y,z=pos.T
    field=(np.arange(len(x))<1467)&(abs(x)<11)&(y-.19*z>13)&(z>32)&(z<93)
    mask=field[faces].all(1)
    assert mask.sum()==40
    pts,tex,edges,new=[],[],{},[]
    def rail(i,j):
        if abs(x[i])>8 and abs(x[j])>8:
            return [i,j]
        if i>j:
            return rail(j,i)[::-1]
        if (i,j) not in edges:
            path=[i]
            for u in (.25,.5,.75):
                p=pos[i]*(1-u)+pos[j]*u
                # Sinusoidal easing over each half scallop. Preserve the
                # shared side rails and let the crest follow the 11 degree rake.
                w=max(0.,1.-(p[0]/10.6)**2)
                p[1]+=w*((1-np.cos(np.pi*u))*.5-u)*(y[j]-y[i]-.12*(z[j]-z[i]))
                path.append(len(pos)+len(pts))
                pts.append(p)
                tex.append(uv[i]*(1-u)+uv[j]*u)
            edges[i,j]=path+[j]
        return edges[i,j]
    for face in faces[mask]:
        a,b,c=np.roll(face,-np.argmin(abs(z[face]-z[np.roll(face,-1)])))
        l,r=rail(c,a),rail(c,b)
        if len(l)==2:
            new.extend((a,j,i) for i,j in zip(r[1:],r[2:]))
            new.append((c,a,r[1]))
        elif len(r)==2:
            new.extend((i,j,b) for i,j in zip(l[1:],l[2:]))
            new.append((c,l[1],b))
        else:
            new.append((c,l[1],r[1]))
            for k in range(1,4):
                new.extend([(l[k],l[k+1],r[k+1]),(l[k],r[k+1],r[k])])
    p=np.vstack([pos,pts])
    f=np.vstack([faces[~mask],new])
    # Angle-weighted normals shared at the central UV seam.
    n=np.vstack([normals,np.zeros_like(pts)])
    ids=np.flatnonzero(np.r_[field,np.ones(len(pts),bool)])
    ids=ids[(ids>=len(pos))|((abs(p[ids,0])<8)&(p[ids,2]>34)&(p[ids,2]<91))]
    totals={}
    for tri in new:
        for k in range(3):
            a,b,c=p[np.roll(tri,-k)]
            vec=np.cross(b-a,c-a)
            area=np.linalg.norm(vec)
            assert area>1e-5
            key=tuple(a.round(3))
            totals[key]=totals.get(key,0)+vec/area*np.arctan2(area,(b-a)@(c-a))
    for idx in ids:
        d=totals[tuple(p[idx].round(3))]
        n[idx]=d/np.linalg.norm(d)
    assert np.allclose(np.linalg.norm(n,axis=1),1.,atol=1.e-5)
    return p,n,np.vstack([uv,tex]),f


def extend(doc,binary,attrs,indices,origin,basis):
    def array(i,width,dtype='<f4'):
        a=doc['accessors'][i]
        v=doc['bufferViews'][a['bufferView']]
        return np.frombuffer(binary,dtype,a['count']*(1 if i==indices else width),
                             v['byteOffset']).reshape(-1,width)
    old=array(indices,3,'<u2')
    p,n,tex,f=scallops(array(attrs['POSITION'],3)@basis*1000-origin,
                       array(attrs['NORMAL'],3)@basis,array(attrs['TEXCOORD_0'],2),old)
    xyz,normal,uv,tri=lands()
    extra=[((np.vstack([p,xyz])+origin)@basis.T/1000).astype('<f4'),
           (np.vstack([n,normal])@basis.T).astype('<f4'),np.vstack([tex,uv]).astype('<f4'),
           np.vstack([f,len(p)+tri]).astype('<u2').reshape(-1)]
    # Keep existing positions verbatim, including signed zero at the shaft.
    original=array(attrs['POSITION'],3)
    extra[0][:len(original)]=original
    inserts={}
    for idx,values in zip([attrs['POSITION'],attrs['NORMAL'],attrs['TEXCOORD_0'],indices],extra):
        a=doc['accessors'][idx]
        a['count']=len(values)
        if 'min' in a:
            a['min']=np.minimum(a['min'],values.min(0)).tolist()
            a['max']=np.maximum(a['max'],values.max(0)).tolist()
        inserts[a['bufferView']]=values.tobytes()
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            if p['indices']==indices:
                p['extras']['source_runs'][0][1]=len(f)+len(tri)
    buf=bytearray()
    for j,view in enumerate(doc['bufferViews']):
        start=view['byteOffset']
        data=inserts.get(j,binary[start:start+view['byteLength']])
        view.update(byteOffset=len(buf),byteLength=len(data))
        buf.extend(data)
        buf.extend(bytes(-len(buf)%4))
    doc['buffers'][0]['byteLength']=len(buf)
    return buf
