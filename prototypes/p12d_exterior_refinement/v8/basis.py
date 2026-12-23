# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Deterministic corner-angle integration of the seat and airframe tangent frames after splitting."""
from pathlib import Path
import numpy as np
from reader import unpack,save
from inventory import array


def unit(vec):
    return vec/np.maximum(np.linalg.norm(vec,axis=-1,keepdims=True),1.e-25)


def basis(pos,n,uv,idx):
    p=pos[idx]
    w=uv[idx]
    (a,b),(c,d)=(w[:,1]-w[:,0]).T,(w[:,2]-w[:,0]).T
    det=a*d-b*c
    assert np.all(abs(det)>0)
    diff=p[:,1:]-p[:,:1]
    u=unit((diff[:,0]*d[:,None]-diff[:,1]*b[:,None])*np.sign(det)[:,None])
    v=unit((diff[:,1]*a[:,None]-diff[:,0]*c[:,None])*np.sign(det)[:,None])
    normal=n[idx]
    ts=unit(u[:,None]-normal*np.sum(normal*u[:,None],axis=2,keepdims=True))
    ss=unit(v[:,None]-normal*np.sum(normal*v[:,None],axis=2,keepdims=True))
    q,r=unit(np.roll(p,1,axis=1)-p),unit(np.roll(p,2,axis=1)-p)
    angle=np.arctan2(np.linalg.norm(np.cross(q,r),axis=2),(q*r).sum(2))[:,:,None]
    x=np.zeros_like(n)
    y=np.zeros_like(n)
    np.add.at(x,idx,ts*angle)
    np.add.at(y,idx,ss*angle)
    t=unit(x-n*np.sum(x*n,axis=1,keepdims=True))
    hand=np.where((np.cross(n,t)*y).sum(1)<0,-1.,1.)
    assert np.all(np.linalg.norm(t,axis=1)>.9999)
    return np.column_stack([t,hand])


def inward_corners(pos,n,idx):
    # Split indices identify one smoothing fan. Inherited custom cowl
    # normals cover both the outer skin and its inboard closing faces.
    # Restore a fan's own angle-weighted mean where the latter inherited
    # the former. Keep the same split, UV, position and mirror sense.
    q=pos[idx]
    f=unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    mask=(n[idx]*f[:,None]).sum(2)<=0
    if not mask.any():return np.array([],dtype=int)
    select=np.unique(idx[mask])
    r,s=unit(np.roll(q,1,axis=1)-q),unit(np.roll(q,2,axis=1)-q)
    w=np.arctan2(np.linalg.norm(np.cross(r,s),axis=2),(r*s).sum(2))
    fan=np.zeros_like(pos)
    np.add.at(fan,idx,f[:,None]*w[:,:,None])
    n[select]=unit(fan[select])
    assert np.all((n[idx]*f[:,None]).sum(2)>0.)
    return select


def hood_return(doc,blob,node):
    # A three-face fan at the starboard bow return is within 0.000003
    # of an exporter rounding boundary. Derive its tangent in double
    # precision and round once to the rest of the moulding's precision.
    # Locate the fan in space so a change in draw order is immaterial.
    rim=next(p for p in doc['meshes'][node['mesh']]['primitives']
             if doc['materials'][p['material']]['name']=='Gunmetal')
    attr=lambda key:array(doc,blob,rim['attributes'][key])
    p=attr('POSITION').astype(float)
    ref=np.array([.442548,.079578,-.806])
    chosen=np.flatnonzero(np.linalg.norm(p-ref,axis=1)<.000002)
    if not len(chosen):return
    tri=array(doc,blob,rim['indices']).reshape(-1,3)
    assert len(chosen)==1 and np.count_nonzero(tri==chosen[0])==3
    v=basis(p,unit(attr('NORMAL').astype(float)),attr('TEXCOORD_0').astype(float),tri)
    t=attr('TANGENT')
    xyz=np.round(v[chosen,:3],4)
    xyz[xyz==0]=0.
    assert np.max(np.abs(xyz-t[chosen,:3]))<.000101
    t[chosen,:3]=xyz


def finish(path):
    doc,blob=unpack(path)
    blob=bytearray(blob)
    carcasses=0
    # Retain the loaded rest shape in every reader. A nonzero serialized
    # default puts the unloaded outside radius below the parked datum.
    for n in doc['nodes']:
        if not n['name'].startswith('Carcass_'):continue
        mesh=doc['meshes'][n['mesh']]
        assert mesh['extras']['targetNames']==['Airborne'] and 'weights' not in n
        print('Resting deformation',n['name'],mesh.get('weights'),'-> [0]')
        mesh['weights']=[0.]
        carcasses+=1
    assert carcasses==3
    for node in doc['nodes']:
        if node['name']=='Canopy':hood_return(doc,blob,node)
        duct=node['name'] in ('Duct_L','Duct_R')
        if not duct and node['name'] not in ('EjectionSeat_Front','Airframe'):continue
        for p in doc['meshes'][node['mesh']]['primitives']:
            a=p['attributes']
            def attr(k):return array(doc,blob,a[k])
            tri=array(doc,blob,p['indices']).reshape(-1,3)
            t=attr('TANGENT')
            pos=attr('POSITION').astype(float)
            sel=inward_corners(pos,attr('NORMAL'),tri)
            if duct and not len(sel):continue
            out=basis(pos,unit(attr('NORMAL').astype(float)),
                      attr('TEXCOORD_0').astype(float),tri)
            print('Corner frame',node['name'],len(t),np.percentile(np.sum(t[:,:3]*out[:,:3],axis=1),[0,1,50]))
            # Blender emits glTF V downward for OpenGL textures. Retain
            # split handedness through the mirrored boundaries.
            handed=t[:,3].copy()
            if duct:t[sel,:3]=out[sel,:3].astype('<f4')
            else:t[:,:3]=out[:,:3].astype('<f4')
            assert (handed==t[:,3]).all()
    save(doc,blob,path)
