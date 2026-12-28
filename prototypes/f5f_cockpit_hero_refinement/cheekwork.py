# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pedal-well cable anchor, radiused pressings and flush heel-pan fasteners.
The three fastener centres and the trunk cutout follow enclosure.pedal_bay.
Bend radii and bead depths are estimates. All distances in millimetres.
"""
import numpy as np
from generate import unit


def triangulate(points):
    # Clip a simple, concave pressing in its own plane.
    order=list(range(len(points)))
    def cross(a,b):
        return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    sign=np.sign(cross(points,np.roll(points,-1,axis=0)).sum())
    faces=[]
    while len(order)>3:
        tris=np.column_stack((np.roll(order,1),order,np.roll(order,-1)))
        q=points[tris]
        signed=sign*cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
        edges=np.roll(q,-1,axis=1)-q
        inner=sign*cross(edges[:,None],points[order][None,:,None]-q[:,None])
        ok=((inner>=-1e-6).all(2).sum(1)==3)&(signed>1.e-4)
        assert ok.any()
        k=np.argmax(np.where(ok,signed,-1))
        faces.append(tris[k])
        del order[k]
    return np.array([*faces,order])


def cheek():
    # Start at the original flange and roll over the leading corners
    # continuously. The cable bearing at y=735 stays on the flat.
    outline=np.array([(563,-646),(680,-643),(693,-554),(705,-540),
                      (752,-540),(760,-549),(758,-567),(721,-617),
                      (708,-647),(675,-677),(583,-682),(565,-670)],float)
    run=unit(np.roll(outline,-1,axis=0)-outline)
    curve=[]
    normals=[]
    for j,distance in enumerate([9,6,6,6,5,5,6,5,7,8,7,8]):
        a,b=run[j-1],run[j]
        p=outline[j]
        t=np.linspace(0.,1.,4 if j in [0,1,11] else 3)[:,None]
        curve.extend(p+distance*(-(1-t)**2*a+t*t*b))
        normals.extend(unit(a*(1-t)+b*t)[:,::-1]*[-1,1])
    return np.asarray(curve),np.asarray(normals)


def apply(a,sheet,repack):
    from tread import smooth, field, indexed, bell
    # The return under the crank is a recessed well, sheltered between
    # the heel tray and bulkhead. Chart the base separately from the
    # exposed trim. Use the same dimensions for both stations.
    j,i=np.indices((232,128))
    u=(i-9)*316/110
    forward=1090-(j-9)*1460/214
    inside=smooth((forward-824)/78)
    dirt=field(u,forward,9,714)+.47*field(u,forward,4,498)
    root=bell((forward-850)/21)+.6*bell((forward-1048)/43)
    well=inside*(.7+.25*bell((u-167)/101))
    colour=83-24*well+inside*dirt*2.2-11*root
    occlusion=255-59*well-37*root
    orm=np.stack([occlusion,141+26*well+4*inside*dirt,np.full_like(u,20)],axis=2)
    indexed(sheet(a,22),np.rint(orm).astype('uint8'),192,1368)
    indexed(sheet(a,23),np.rint(colour[:,:,None]+[0,7,13]).astype('uint8'),192,1368)
    indexed(sheet(a,21),np.full((*u.shape,3),[128,128,255],dtype='uint8'),192,1368)
    edge,outward=cheek()
    for station in ('Front','Rear'):
        key='CockpitTub_'+station,'E3_shell_Paint_PBR'
        v,n,t,f=a.unpack(key)
        x,y,z=v.T
        mount=((np.abs(abs(x)-277)<.001)|(np.abs(abs(x)-282.5)<.001))&(z<-562)&(z>-761)&(y<-539)&(y>-683)
        remove=mount[f].all(1)&(np.abs(np.abs(x[f])-277)<.001).any(1)
        assert remove.sum()==68,remove.sum()
        new,faces=[],[]
        def row(p,d,uv):
            i=len(new)
            new.extend(np.c_[p,d,uv])
            return np.arange(i,i+len(p))
        def bridge(one,two):
            l,r=one[:-1],two[:-1]
            faces.extend(np.c_[l,one[1:],r])
            faces.extend(np.c_[one[1:],two[1:],r])
        for side in (-1,1):
            last=None
            for x0,offset,angle,shade in [(282.5,0,90,24),(278.45,0,83,117),
                                         (277.25, .68,34,177),(277,1.65,0,233)]:
                q=edge-offset*outward
                pts=np.c_[np.full(len(q),side*x0),q[:,1],-q[:,0]]
                r=np.deg2rad(angle)
                axis=np.c_[np.full(len(q),-side*np.cos(r)),np.sin(r)*outward[:,1],-np.sin(r)*outward[:,0]]
                ids=row(np.vstack([pts,pts[0]]),np.vstack([axis,axis[0]]),
                        np.c_[np.linspace(1804,2035,len(q)+1),np.full(len(q)+1,shade)])
                if last is not None:
                    bridge(last,ids)
                last=ids
            ids=row(pts,axis,[1808,15]+(q-[563,-540])*[1.13,-1.57])
            faces.extend(ids[triangulate(q)])
            # Form a pressed stiffening bead along the unsupported leg,
            # between the bottom screw and the cable-bearing turn.
            angle=np.linspace(-np.pi/2,np.pi/2,7)
            c=np.r_[np.cos(angle),-np.cos(angle)]
            s=np.r_[np.sin(angle),-np.sin(angle)]
            last=None
            for x0,r,d in [(277.18,5.0,42),(275.52,3.43,0)]:
                u=np.repeat([662.,605.],len(angle))+r*c
                p=np.c_[np.full(len(s),side*x0),-662.3+r*s,-u]
                d=np.deg2rad(d)
                axis=np.c_[np.full(len(s),-side*np.cos(d)),np.sin(d)*s,-np.sin(d)*c]
                ids=row(p,axis,np.c_[1807+3.3*(u-599),128+s*r*20])
                if last is not None:
                    bridge(np.r_[last,last[0]],np.r_[ids,ids[0]])
                last=ids
            faces.extend(ids[triangulate(p[:,1:])])
            # Match all nine existing countersinks at the pedal end of the
            # floor. The rolled rim remains in the shell map. Recess the
            # lower ring into the skin and crown each painted head.
            theta=np.arange(12)*np.pi/6
            vec=np.c_[np.cos(theta),np.zeros(12),np.sin(theta)]
            for u in range(-60,61,15):
                ctr=np.array([176*side+u,-849.0,-837.])
                ids=row(ctr+np.vstack([[0,.32,0],1.98*vec-[0,.015,0]]),
                        np.vstack([[0,1,0],unit(.33*vec+[0,1,0])]),
                        [1920,128]+np.vstack([[0,0],vec[:,[0,2]]*64]))
                faces.extend(np.c_[np.full(12,ids[0]),ids[1:],np.roll(ids[1:],-1)])
            # Fold the ends of the vertical returns into the toe board.
            # Give the walls die draft, retaining the mounting web.
            back=-1064 if station=='Front' else -1014
            centres=np.unique(x[(abs(y+847.5)<.001)&(side*x>0)&(abs(z-back)<.001)]).reshape(2,2).mean(1)
            for centre in centres:
                mask=(abs(abs(x-centre)-10.5)<.002)&(abs(z-back)<.002)
                mask&=(abs(y+847.5)<.001)|(abs(y+232.5)<.001)
                assert mask.sum()>=4
                direction=np.sign(x[mask]-centre)
                v[mask,0]-=2.25*direction
                n[mask]=unit(n[mask]+np.c_[.18*direction,np.zeros(len(direction)),np.full(len(direction),.32)])
                foot=(abs(x-centre)<10.51)&(abs(y+847.5)<.001)&(abs(z-back+4)<4.01)
                v[foot,1]=-855.0
                for y0 in (-834,-758):
                    disk=np.c_[np.cos(theta),np.sin(theta),np.zeros(12)]
                    ids=row([centre,y0,back]+np.vstack([[0,0,.52],3.85*disk-[0,0,.025]]),
                            np.vstack([[0,0,1],unit(.24*disk+[0,0,1])]),
                            [1928,696]+np.vstack([[0,0],108*disk[:,:2]]))
                    faces.extend(np.c_[np.full(12,ids[0]),ids[1:],np.roll(ids[1:],-1)])
        data=np.asarray(new)
        F=np.asarray(faces)
        P=data[F,:3]
        dot=(np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0])[:,None,:]*data[F,3:6]).sum(2)
        assert ((dot.min(1)>0)|(dot.max(1)<0)).all()
        flip=dot[:,0]<0
        F[flip]=F[flip,::-1]
        ground=((abs(v[:,1]+857)<.001)&(n[:,1]>.7))[f].all(1)
        assert ground.sum()==(48 if station=='Front' else 4)
        # Split shared floor/wall UVs. Keep wall samples and normals.
        keep,rev=np.unique(f[ground],return_inverse=True)
        f[ground]=len(v)+rev.reshape(-1,3)
        tiles=np.c_[201+abs(v[keep,0])*110/316,1377+(1090+v[keep,2])*214/1460]
        v,n,t=np.vstack([v,v[keep]]),np.vstack([n,n[keep]]),np.vstack([t,tiles])
        source=a.parts[key]['extras']['source_runs'][0][0]
        repack(a,key,np.vstack([v,data[:,:3]]),np.vstack([n,data[:,3:6]]),
               np.vstack([t,data[:,6:]]),f,~remove,(source,F+len(v)))
