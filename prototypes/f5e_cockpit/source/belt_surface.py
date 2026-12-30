# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Small formed-metal and woven pieces for the existing Northrop 2K atlas."""
import numpy as np
from geometry import unit,face

X,Y,Z=np.eye(3)
V=np.array
steel,bronze,dark,grey=(1280,1216),(1888,1928),(1280,512),(1792,512)


class Surface:
    def __init__(self):
        self.groups={}

    def patch(self,name,q,t,uv,n=None):
        q,t=V(q,float),V(t,int)
        fn=face(q[t])
        if n is None:
            n=np.zeros_like(q)
            for i in t.T:
                np.add.at(n,i,fn)
            n=unit(n)
        assert np.isfinite(n).all() and (np.sum(np.asarray(n)[t]*fn[:,None],axis=-1)>.02).all(),(name,q)
        self.groups.setdefault(name,[]).append((q,n,uv,t))

    def flat(self,name,points,n,mat=steel,soft=.12):
        # Convex faces only. A single affine map covers each whole plane.
        q=V(points,float)
        if np.cross(q[1]-q[0],q[2]-q[0])@n<0:
            q=q[::-1]
        t=[[0,k,k+1] for k in range(1,len(q)-1)]
        normal=unit(V(n,float))
        side=unit(q[1]-q[0])
        local=q-q.mean(0)
        uv=local@V([side,np.cross(normal,side)]).T
        uv=uv*min(4.,(90 if mat==bronze else 165)/abs(uv).max())+mat
        shade=unit(normal+soft*unit(local))
        self.patch(name,q,t,uv,shade)

    def block(self,name,a,b,side,deep,mat=steel,bevel=.16):
        # Half vectors on the two end planes. The connecting section may
        # slope in plan. Width direction follows the neutral axis.
        axis=unit(b-a)
        side=unit(side-axis*(side@axis))*np.linalg.norm(side)
        deep=unit(np.cross(axis,side))*deep
        ring=V([-side-deep,side-deep,side+deep,-side+deep])
        self.flat(name,a+ring,-axis,mat,bevel)
        self.flat(name,b+ring,axis,mat,bevel)
        for j in range(4):
            x,y=ring[j-1],ring[j]
            self.flat(name,[a+x,a+y,b+y,b+x],x+y,mat,bevel)

    def die(self,name,origin,u,v,polygon,height,mat=steel):
        """Convex forged face. Roll the normals at each clipped corner."""
        # The side has two normals at true inside shoulders. Low-angle
        # bends inherit the tangent of the next side of the forging.
        axis=unit(np.cross(u,v))
        ring=V(polygon)@V([u,v])
        if np.cross(ring[1]-ring[0],ring[2]-ring[1])@axis<0:
            ring=ring[::-1]
        radial=unit(np.cross(np.roll(ring,-1,axis=0)-ring,axis))
        bevel=unit(radial+np.roll(radial,1,axis=0))
        a=origin+ring-height*axis
        b=origin+ring+height*axis
        for points,d in [(a,-1),(b,1)]:
            uv=mat+4*(points-points.mean(0))@V([u,v]).T
            indices=V([[0,i,i+1] for i in range(1,len(ring)-1)])[:,::d]
            self.patch(name,points,indices,uv,unit(d*axis+.25*bevel))
        for i,surf in enumerate(radial):
            j=(i+1)%len(ring)
            x=unit(a[j]-a[i])
            pts=V([a[i],a[j],b[j],b[i]])
            uv=mat+4*(pts-pts.mean(0))@V([x,axis]).T
            shading=[]
            for k,d in [(i,-1),(j,-1),(j,1),(i,1)]:
                w=.94 if surf@bevel[k]>.81 else .21
                shading.append(unit(w*bevel[k]+(1-w)*surf+.28*d*axis))
            self.patch(name,pts,[[0,1,2],[0,2,3]],uv,V(shading))

    def cylinder(self,name,o,u,v,length,r,mat=steel,count=8,cap=True):
        axis=np.cross(u,v)
        a,b=o-axis*(length/2),o+axis*(length/2)
        th=(np.arange(count)+.37)*np.pi*2/count
        radial=np.outer(np.cos(th),u)+np.outer(np.sin(th),v)
        ex=np.r_[np.arange(count),0]
        q=np.vstack([p+r*radial[ex] for p in (a,b)])
        n=np.tile(radial[ex],(2,1))
        u0=np.linspace(-np.pi*r,np.pi*r,count+1)
        uv=mat+3.6*np.vstack([np.c_[u0,0*u0+x] for x in (-length/2,length/2)])
        f=[[i,i+1,i+count+1] for i in range(count)]+[[i+1,i+count+2,i+count+1] for i in range(count)]
        self.patch(name,q,f,uv,n)
        if cap:
            self.flat(name,a+r*radial,-axis,mat)
            self.flat(name,b+r*radial, axis,mat)

    def eye(self,name,c,width,ro,ri,mat=steel,count=9):
        th=np.arange(count)*np.pi*2/count
        rad=np.outer(np.cos(th),Y)+np.outer(np.sin(th),Z)
        a,b=c-X*(width/2),c+X*(width/2)
        for r,d in [(ro,1),(ri,-1)]:
            ex=np.r_[np.arange(count),0]
            q=np.vstack([p+r*rad[ex] for p in (a,b)])
            n=unit(np.vstack([d*rad[ex]+s*.21*X for s in (-1,1)]))
            u0=np.linspace(-np.pi*r,np.pi*r,count+1)
            uv=mat+3*np.vstack([np.c_[u0,0*u0+x] for x in (-width/2,width/2)])
            f=[[i,i+1,i+count+1] for i in range(count)]+[[i+1,i+count+2,i+count+1] for i in range(count)]
            self.patch(name,q,V(f)[:,::d],uv,n)
        for x,d in [(a,-1),(b,1)]:
            q=np.vstack([x+rad*r for r in (ro,ri)])
            n=unit(np.vstack([d*X+s*.24*rad for s in (1,-1)]))
            uv=mat+6*(q-x)[:,1:]
            f=[[i-1 if i else count-1,i,i+count] for i in range(count)]
            f+=[[(i-1)%count,i+count,(i-1)%count+count] for i in range(count)]
            self.patch(name,q,V(f)[:,::d],uv,n)

    def emit(self):
        for name,pieces in self.groups.items():
            q,n,uv,t=zip(*pieces)
            off=np.r_[0,np.cumsum(list(map(len,q)))[:-1]].astype(int)
            yield name,np.vstack(q),np.vstack(n),np.vstack(uv),np.vstack([i+j for i,j in zip(t,off)])


def woven(mesh,name,rows,across,width,tile=0,folds=(None,None),gauge=2.4,box=()):
    """A strip with welded, folded hems. Resolve the two radii of the
    turn separately to keep rolled corners from cutting through the pin."""
    rows=list(rows)
    q=[V(r[:3],float) for r in rows]
    wide=[unit(V(r[3] if len(r)>3 else across,float)) for r in rows]
    sizes=[r[4] if len(r)>4 else width for r in rows]
    thick=[None]*len(q)
    for i,f in enumerate(folds):
        if f is None:
            continue
        o,run,face0=f
        radius=5.04
        a=6
        rings=[]
        for distance,offset in ((24,radius),(12,radius)):
            rings.append((o+offset*face0-distance*run,face0))
        for theta in np.linspace(0.,np.pi,a+1):
            normal=face0*np.cos(theta)+run*np.sin(theta)
            rings.append((o+radius*normal,normal))
        # At 12 mm the folded tail meets the inner surface of the load
        # course for a twelve mm box stitch. Omit both coincident faces.
        for d,h,n in [(4.,-4.58,-face0-.38*run),(8.3,-.01,-face0-.92*run),
                      (12,radius-gauge,-face0),(24,radius-gauge,-face0)]:
            rings.append((o+h*face0-d*run,unit(n)))
        sign=np.sign(np.cross(across,run)@face0)*(1 if i else -1)
        pos=[v[0] for v in rings]
        normals=[v[1]*sign for v in rings]
        def extend(data,x):
            return data+x if i else x[::-1]+data
        q=extend(q,pos)
        wide=extend(wide,[across]*len(rings))
        sizes=extend(sizes,[width]*len(rings))
        thick=extend(thick,normals)
    q,wide,h=V(q),V(wide),V(sizes)[:,None]/2
    tangent=unit(np.diff(q,axis=0))
    t=unit(np.vstack([tangent[0],tangent])+np.vstack([tangent,tangent[-1]]))
    depth=unit(np.cross(wide,t))
    for i,v in enumerate(thick):
        if v is not None:
            depth[i]=v
    edge=wide*h
    layer=depth*gauge/2
    pts=np.stack([q-edge-layer,q+edge-layer,q+edge+layer,q-edge+layer],axis=1)
    caps={}
    hidden=set()
    for k,fold in enumerate(folds):
        if fold is None:
            continue
        e,step=(len(q)-1,-1) if k else (0,1)
        j=e+step*(len(rings)-1)
        for i in (0,1):
            a,b=e+step*i,j-step*i
            pairs=np.linalg.norm(pts[a,:,None]-pts[b],axis=2)<1e-6
            assert pairs.sum()==2
            ia,ib=np.nonzero(pairs)
            pts[a,ia]=pts[b,ib]
            ha,hb=int(ia.min()),int(ib.min())
        hidden.add((min(e,e+step),ha))
        hidden.add((min(j,j-step),hb))
        caps[min(e,e+step),2-ha]=bool(k)
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    v=1064.+dist*min(5.,810./dist[-1])
    left=648.25+192*tile
    for side in range(4):
        j=(side+1)%4
        pos=pts[:,[side,j]].reshape(-1,3)
        # Corresponding faces use the same diagonal through a twisted tape.
        f=[]
        for i in range(len(q)-1):
            if (i,side) in hidden:
                continue
            ii=V([0,2,3,1])+2*i
            pair=ii[[[0,1,2],[0,2,3]]] if side<2 else ii[[[0,1,3],[1,2,3]]]
            if (i,side) in caps or (not side%2 and i in box):
                direction=caps.get((i,side),True)
                table=[160,88] if direction else [88,160]
                uv=V([[u,yy] for yy in table for u in (1434.25,1609.75)])
                mesh.patch(name,pos[2*i:2*i+4],pair-2*i,uv)
            else:
                f.extend(pair)
        if not f:
            continue
        if side%2:
            u=[175.5,164.97] if side==1 else [10.53,0]
        else:
            u=[0,175.5][::1 if side==0 else -1]
        uv=np.c_[left+np.tile(u,len(v)),np.repeat(v,2)]
        if not side%2:
            n=unit(np.stack([(-1 if side==0 else 1)*(depth+s*.124*wide)
                             for s in (-1,1)],axis=1)).reshape(-1,3)
        else:
            # Width changes and bias cuts are real rather than UV stretch.
            fn=face(pos[V(f)])
            n=np.zeros_like(pos)
            for k in V(f).T:
                np.add.at(n,k,fn)
            n[n.sum(1)==0]=wide[0]
            n=unit(n)
        mesh.patch(name,pos,f,uv,n)
    for i,dirn in [(0,1),(-1,-1)]:
        # Crosswise cut-plane swatch includes the fused lip.
        uv=V([[1434.25,28],[1609.75,28],[1609.75,42],[1434.25,42]])
        mesh.patch(name,pts[i],V([[0,1,2],[0,2,3]])[:,::dirn],uv)
