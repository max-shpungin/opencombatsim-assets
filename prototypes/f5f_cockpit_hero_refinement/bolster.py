# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pilot sight shoulders and stationary windblast trim in glTF millimetres.

Use the installed contour, ear seat and upper hem from enclosure.py.
Study views 02, 03 and 09 show a rounded fold below the cassette.
The fitted foam and pressed lining reuse the existing coaming and
black paint charts. Neither the glass nor its mounting land moves.
"""
import numpy as np
from generate import unit
from structure import SHELL, FINISH, quad_indices


class Patch:
    """Collect additions in the original source run of one opaque primitive."""

    def __init__(self,a,material,coat,node="Pilot_Panels"):
        self.key=node,material
        self.v,self.n,self.t,self.f=a.unpack(self.key)
        self.keep=np.ones(len(self.f),bool)
        self.verts=[]
        self.faces=[]
        self.offset=len(self.v)
        self.coat=coat

    def add(self,p,n,t,f):
        p=np.reshape(p,(-1,3))
        n=np.broadcast_to(np.reshape(n,(-1,3)),p.shape)
        t=np.reshape(t,(-1,2))
        self.verts.append(np.c_[p,n,t])
        self.faces.append(f+self.offset)
        self.offset+=len(p)

    def finish(self,a,repack):
        rows=np.vstack([np.c_[self.v,self.n,self.t],*self.verts])
        added=np.vstack(self.faces)
        runs=a.parts[self.key]['extras']['source_runs']
        assert sum(name==self.coat for name,*_ in runs)==1
        p=rows[added,:3]
        normal=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
        assert (rows[added,3:6]*normal[:,None]).sum(2).min()>.65
        uv=rows[added,6:]
        det=np.linalg.det(np.diff(uv,axis=1))
        half=np.linalg.det(np.diff(uv.astype('f2').astype(float),axis=1))
        assert (det*half>0).all()
        repack(a,self.key,rows[:,:3],rows[:,3:6],rows[:,6:],self.f,self.keep,(self.coat,added))


def shoulder(skin,rubber,side):
    # Remove only the folded trim around one camera shoulder. Retain
    # the black steel return, the bolted lower shoe and both gussets.
    x,y,z=skin.v.T
    pad=((side*x>75.99)&(side*x<130.01)&(y>-117.41)&(y<-81.99)&
         (z>-695.01)&(z<-607.99)&(skin.t[:,0]>1288)&(skin.t[:,0]<1528))
    flat=(abs(side*x-121)<.001)&(z<-605)&(z>-705)
    cut=pad[skin.f].all(1)
    endcap=flat[skin.f].all(1)
    # The full generator still has the buried faces. The compact study
    # used for section measurements has already lost some of those.
    assert cut.sum() in ((171,185) if side<0 else (167,180)) and endcap.sum()==11
    skin.keep&=~(cut|endcap)

    # Tuck the folded strip inside the foam. The same 3.5 mm gauge
    # and three mounting points continue to the casting.
    tab=((abs(side*x-119)<.001)|(abs(side*x-122.5)<.001))&(y<-82.99)&(y>-102.01)
    tab&=(z<-611)&(z>-707)
    wall=tab[skin.f].all(1)
    assert wall.sum() in (18,20) and not np.isin(skin.f[wall],skin.f[~wall]).any()
    lip=tab&(abs(z+612)<.001)
    bend=tab&(abs(z+625)<.001)
    skin.v[lip,2]=-635.
    skin.v[bend,2]=-648.
    skin.v[bend,1]=-86.6
    face=abs(skin.n[:,0])>.999
    skin.t[(lip|bend)&face,0]+=23*2.479
    skin.t[bend&face,1]+=3.6*2.479
    # Restore the new normal of the short return up to the mounting edge.
    # The folded rim has two normal copies at this shared edge.
    # Only the upper strip turns with the adjustment. Keep the hard
    # lower mounting face and its original lighting direction.
    upper=tab&(abs(z+706)<.001)&~face&(skin.n[:,1]>.5)
    assert upper.sum()==2
    n1=unit(np.array([0.,13.,1.4]))
    n2=unit(np.array([0.,58.,2.6]))
    skin.n[upper]=n2
    skin.n[bend&~face]=unit(n1+n2)
    skin.n[lip&~face&(skin.n[:,1]>.5)]=n1

    # The new bend starts in the last complete course of the original
    # roll. Preserve both normals either side of the pressed groove.
    x,y,z=rubber.v.T
    v=rubber.t[:,1]
    edge=(side*x>120.99)&(side*x<133.97)&(v>=1934)&(v<=2016)&(y>-107)
    segment=edge[rubber.f].all(1)
    assert segment.sum()==24
    rubber.keep[segment]=False

    def station(width):
        ids=np.flatnonzero(edge&(abs(side*x-width)<.001))
        assert len(ids)==14
        return ids[np.lexsort((-rubber.n[ids,2],v[ids]))]
    root=station(133.962)
    stop=station(121)
    flip=np.array([side,1,1])
    p=rubber.v[root]*flip
    anchor=rubber.v[stop]*flip
    # Inner and outer tangent, depth at the nose of the cover and depth
    # at the underlying web. Narrow the section at the bolted end.
    curve=np.array([
        (126.,-81.2,131.25,-99.15,613.2,650.5),
        (121.3,-81.7,129.55,-99.8,611.7,648.9),
        (119.1,-83.7,128.55,-100.4,611.9,649.35),
        (118.25,-87.2,127.55,-101.4,613.1,652.6),
        (118.18,-92.65,126.65,-103.35,615.8,658.5),
        (117.85,-96.25,125.6,-105.35,619.1,666.2),
        (116.45,-100.3,123.20,-107.95,623.4,674.2),
        (113.55,-103.72,118.95,-111.75,629.95,680.4),
        (108.2,-105.85,113.45,-115.65,634.9,684.55),
        (101.25,-106.8,105.16,-120.7,636.64,686.7),
        (94.,-108.65,97.5,-125.16,635.33,686.9),
        (86.9,-112.8,88.79,-126.8,634.91,680.9),
        (80.65,-113.85,80.65,-121.1,637.45,671.)])
    # The recessed seam has a separate normal on each side.
    profile=np.array([.18,.026,0,.065,.065,.008,.039,.149,.393,.769,.923,1.,.972,.857])
    q=curve[:,None,:2]*(1-profile[:,None])+curve[:,None,2:4]*profile[:,None]
    d=curve[:,4:5]+[37.,24.,17.,14.,14.,10.,6.,2.,.08,.83,3.9,8.9,15.,37.]
    d[:,[0,-1]]=curve[:,5:6]
    shape=np.concatenate([q,-d[:,:,None]],axis=2)
    sections=np.concatenate([p[None],shape])
    sections[1,0,2]=-648.25
    sections[2,0]=anchor[0]
    sections[3,0]=[120.27,-87.36,-648.75]
    span=np.linalg.norm(np.diff(sections,axis=0),axis=2)
    tex=np.tile(rubber.t[root],(len(sections),1,1))
    tex[1:,:,0]-=side*np.cumsum(.55*span+.45*span[:,8:9],axis=0)
    tex[1:,1,1]=1945
    tex[1:4,-1,1]=[2019,2022,2025]
    tex[4:,-1,1]=2027
    for band in (slice(None,4),slice(4,None)):
        points=sections[:,band]
        tri=quad_indices(*points.shape[:2])[:,::-1]
        pos=points.reshape(-1,3)
        a,b,c=pos[tri].transpose(1,0,2)
        normals=unit(np.cross(b-a,c-a))
        acc=np.zeros_like(pos)
        for j in range(3):
            np.add.at(acc,tri[:,j],normals)
        normals=unit(acc).reshape(points.shape)
        normals[0]=rubber.n[root[band]]*flip
        rubber.add(points*flip,normals*flip,tex[:,band],tri[:,::side])
    # The free end compresses against the bolted ear. Close the end
    # in its own plane, keeping the narrow pressed crease in the boundary.
    end=sections[-1,np.r_[0:4,5:14]]
    caps=np.array([[0,1,12],[1,11,12],[1,2,11],[2,3,11],[3,10,11],
                   [3,4,10],[4,5,10],[5,9,10],[5,6,9],[6,7,9],[7,8,9]])
    skin.add(end*flip,[-side,0,0],[384,128]+(end[:,1:]+[118,650])*[3.5,-3.5],caps[:,::-side])

    # Fold the back over the elbow and into the two original deck edges.
    # Each back panel has its own planar projection, preserving the
    # crease without carrying the hem across exposed end sections.
    def cover(pts):
        a,b,c=pts
        x=unit(b-a)
        n=unit(np.cross(b-a,c-a))
        y=np.cross(n,x)
        uv=[384,128]+1.9*((np.array(pts)-a)@np.array([x,y]).T)
        skin.add(np.array(pts)*flip,n*flip,uv,np.array([[0,1,2]])[:,::side])
    upper=sections[:,0]
    lower=sections[:,-1]
    end=anchor[-1]
    cover([upper[0],upper[2],upper[1]])
    route=side*rubber.v[:,0]
    rear=np.flatnonzero((abs(route-121)<.001)&(abs(z+700.75)<.001)&(abs(y+93.9)<.001))
    assert len(rear)==1
    cover([end,upper[2],rubber.v[rear[0]]*flip])
    for j in range(2,5):
        cover([upper[j+1],upper[j],end])
    for j in range(5):
        cover([lower[j],lower[j+1],end])
    cover([upper[5],end,lower[5]])
    for j in range(5,len(sections)-1):
        cover([upper[j+1],upper[j],lower[j]])
        cover([lower[j],lower[j+1],upper[j+1]])


def deck_height(a,xz):
    # The instructor's deck differs from the shorter single-seat crown.
    # Use the installed ruled panels ahead of the roll. The narrow seam
    # overlays on this deck are not a structural seat.
    v,n,uv,f=a.unpack(('Instructor_Panels',SHELL))
    q=v[f]+[0.,130.,1430.]
    on=(q[:,:,2]>604.99)&(q[:,:,2]<704.01)&(q[:,:,1]>-110.)
    use=q[on.all(1)&(np.ptp(q[:,:,2],axis=1)>98.9)&(np.ptp(q[:,:,0],axis=1)>8.01)]
    T=np.c_[xz,np.ones(len(xz))]
    plane=np.concatenate([use[:,:,[0,2]],np.ones((*use.shape[:2],1))],axis=2)
    w=T@np.linalg.inv(plane)
    h=np.where(w.min(2)>-1e-6,(w*use[:,None,:,1]).sum(2),-np.inf).max(0)
    assert np.isfinite(h).all()
    return h


def carrier(a,part):
    # Leave all of the glazing and its raised seat in place. Develop two
    # faces of the fixed carrier from the complete lower windblast edge.
    v,f=part.v,part.f
    band=(v[:,2]>635)&(v[:,2]<710)
    shell=f[band[f].all(1)]
    assert len(shell)==502
    rows=[]
    for x in np.unique(v[band,0]):
        col=v[band&(v[:,0]==x)]
        base=col[abs(col[:,1]-col[:,1].min())<.001]
        rows.append(base[np.argsort(base[:,2])[[0,-1]]])
    rail=np.array(rows)
    # One reduction station near the right return lacks a lower
    # aft vertex. Preserve the actual straight edge there.
    keep=np.ptp(rail[:,:,2],axis=1)>14.99
    assert keep.sum()==36 and len(rail)==37
    bottom=np.isin(v[:,0],rail[:,0,0])&band
    base=v[bottom]
    low=rail[np.searchsorted(rail[:,0,0],base[:,0]),0,1]
    bottom[bottom]=abs(base[:,1]-low)<.001
    foot=bottom[f].all(1)
    assert foot.sum()==71
    part.keep[foot]=False
    knots=[0,6,10,13,14,18,22,23,26,30,36]
    knees=rail[knots].copy()
    knees[:,:,2]+=[-1.,1.]
    points=knees.reshape(-1,3)
    points[:,1]=deck_height(a,points[:,[0,2]])-1.25

    # Walk the actual two unequal boundaries, pairing the closest
    # breakpoints. Neither a hidden diagonal nor a junction is left open.
    for aft in (0,1):
        top=rail[keep if aft else np.ones(len(rail),bool),aft]
        low=knees[:,aft]
        p=np.vstack([top,low])
        m=len(top)
        rows=[]
        j=k=0
        while j+1<m or k+1<len(low):
            if k+1==len(low) or (j+1<m and top[j:j+2,0].sum()<=low[k:k+2,0].sum()):
                rows.append([j,m+k,j+1])
                j+=1
            else:
                rows.append([j,m+k,m+k+1])
                k+=1
        faces=np.array(rows)[:,::(2*aft-1)]
        aa,bb,cc=p[faces].transpose(1,0,2)
        g=unit(np.cross(bb-aa,cc-aa))
        assert (g[:,2]*(2*aft-1)>.76).all()
        norm=np.zeros_like(p)
        for h in range(3):
            np.add.at(norm,faces[:,h],g)
        # The central material seam stays in a flat section. Keep the
        # same millimetre scale in both halves of the black paint tile.
        assert not ((p[faces,0].min(1)<-.001)&(p[faces,0].max(1)>.001)).any()
        tex=[271,110]+np.c_[abs(p[:,0]),-p[:,1]]*.61
        # Split UV handedness at the centre while preserving the normal.
        n=unit(norm)
        for side in (-1,1):
            face=faces[p[faces,0].mean(1)*side>0]
            ids,idx=np.unique(face.ravel(),return_inverse=True)
            part.add(p[ids],n[ids],tex[ids],idx.reshape(-1,3))

    # Fold the heel under the deck to close the web.
    p=knees.reshape(-1,3)
    part.add(p,[0,-1,0],[271,110]+np.c_[abs(p[:,0]),p[:,2]-660]*.61,
             quad_indices(len(knees),2)[:,::-1])
    for i,side in ((0,-1),(-1,1)):
        p=np.vstack([rail[i],knees[i]])
        part.add(p,[side,0,0],[384,128]+(p[:,1:]+[58,-650])*3.,
                 np.array([[0,1,2],[1,3,2]])[:,::side])


def bridge(part,side):
    # Plan view of each fixed return, folding outboard under the post
    # above the aft end of the instructor's coaming. Keep the release
    # space around the carry-through pin and the front moving cleat.
    crown=np.array([
        (371.52,-40.35,646.95),(382.1,-40.24,645.1),(382.75,-45.33,801.3),
        (407.8,-52.87,802.07),(420.75,-56.83,801.46),(420.75,-57.27,810.75),
        (405.45,-53.23,809.59),(378.42,-46.27,809.45),
        (379.46,-40.31,657.58),(371.52,-40.35,654.62)])
    # The inner leg follows the coaming. The flared outer leg beds
    # against the fixed shoe above the end of the rolled edge.
    foot=np.array([
        (367.95,-69.25,646.95),(382.05,-78.1,645.65),(384.3,-71.45,776.9),
        (403.4,-83.65,777.9),(411.4,-88.8,801.88),(409.95,-87.4,805.11),
        (401.4,-83.85,782.6),(379.5,-68.8,781.52),
        (379.34,-75.9,657.58),(367.95,-69.15,654.62)])
    plane=np.array([[0,1,9],[1,8,9],[1,2,8],[2,7,8],[2,3,7],[3,6,7],[3,4,6],[4,5,6]])
    rows=np.array([crown,foot])
    signs=np.array([side,1,1])
    for row,step in ((crown,-1),(foot,1)):
        p=row[plane[:,::step]]
        n=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
        f=np.arange(p.size//3).reshape(-1,3)
        uv=[382,128]+(p[:,:,[0,2]]-[389,726])*1.12
        part.add(p*signs,np.repeat(n*signs,3,axis=0),uv,f[:,::side])
    for j in range(len(foot)):
        seg=rows[:,[j,(j+1)%len(foot)]].reshape(-1,3)
        f=quad_indices(2,2)
        p=seg[f]
        n=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
        normals=np.array([n[0],unit(n.sum(0)),unit(n.sum(0)),n[1]])
        across=unit((seg[3]-seg[2]+seg[1]-seg[0])*[1.,0.,1.])
        uv=[384,128]+1.18*(seg-seg.mean(0))@np.array([across,[0,1,0]]).T
        part.add(seg*signs,normals*signs,uv,f[:,::side])


def apply(a,sheet,repack):
    paint='F5E | Gull gray - castings and trim'
    skin=Patch(a,SHELL,paint)
    rubber=Patch(a,FINISH,'Black rubber')
    frame=Patch(a,SHELL,paint,'Intercockpit_Bulkhead')
    carrier(a,frame)
    for side in (-1,1):
        shoulder(skin,rubber,side)
        bridge(frame,side)
    for piece in (skin,rubber,frame):
        piece.finish(a,repack)
