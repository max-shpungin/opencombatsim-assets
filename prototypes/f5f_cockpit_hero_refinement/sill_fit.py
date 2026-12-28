# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""P3. Formed sidewalls and canopy shoes. Station RFU, mm, on the original lands."""
import numpy as np
from quadrants import Batch,join
from structure import rfu,gltf,unit,SHELL
from tread import bell,field,indexed
from hoodtrim import foot


def bodies(v,f):
    # Topological components survive the compact export and its split normals.
    points,inv=np.unique(v,axis=0,return_inverse=True)
    ids=inv.reshape(-1)[f]
    g=np.arange(len(points))
    while True:
        old=g.copy()
        np.minimum.at(g,ids,g[ids].min(1)[:,None])
        g=g[g]
        if np.array_equal(g,old):
            break
    tags=g[ids[:,0]]
    keys,idx,count=np.unique(tags,return_inverse=True,return_counts=True)
    idx=idx.reshape(-1)
    lo=np.full((len(keys),3),np.inf)
    hi=-lo.copy()
    np.minimum.at(lo,idx,v[f].min(1))
    np.maximum.at(hi,idx,v[f].max(1))
    return idx,count,lo,hi


class Station:
    def __init__(self,a,name,base=(0,0,0)):
        self.b=Batch(a,(name,SHELL))
        self.base=np.array(base)
        self.v=rfu(self.b.v)+self.base
        self.ids,self.count,self.lo,self.hi=bodies(self.v,self.b.f)

    def match(self,side,x0,x1,y0,y1,z0,z1,eps=.11):
        box=np.array([[side*x0,y0,z0],[side*x1,y1,z1]])
        mask=(abs(self.lo-box.min(0))<eps).all(1)&(abs(self.hi-box.max(0))<eps).all(1)
        assert mask.sum()==1,(self.b.key,box,mask.sum())
        return mask[self.ids]

    def fit(self,mask,piece,side):
        p,n,t,f=piece
        orient=np.array([side,1,1])
        self.b.replace(mask,(gltf(p*orient-self.base),gltf(n*orient),t,f[:,::side]),0)


def surface(v,n,t,f):
    f=np.array(f,dtype=int)
    a,b,c=v[f].transpose(1,0,2)
    d=unit(np.cross(b-a,c-a))
    flip=(d*n[f].sum(1)).sum(1)<0
    f[flip]=f[flip,::-1]
    return v,n,t,f


def strip(p,q,n,m,t,u,loop=False):
    j=np.arange(len(p) if loop else len(p)-1)
    k=(j+1)%len(p)
    return surface(np.vstack((p,q)),np.vstack((n,m)),np.vstack((t,u)),
                   np.vstack((np.c_[j,k,k+len(p)],np.c_[j,k+len(p),j+len(p)])))


def ears(q):
    # Use the largest stable ear, including after quantisation of the chart.
    def cross(u,v):
        return u[...,0]*v[...,1]-u[...,1]*v[...,0]
    ids=list(range(len(q)))
    s=np.sign(cross(q,np.roll(q,-1,axis=0)).sum())
    faces=[]
    while len(ids)>2:
        best=None
        for j,k in enumerate(ids):
            a,b,c=tri=(ids[j-1],k,ids[(j+1)%len(ids)])
            e,w=q[b]-q[a],q[c]-q[a]
            area=s*cross(e,w)
            if area<.05:
                continue
            x=q[[i for i in ids if i not in tri]]-q[a]
            if ((s*cross(e,x)>=-.001)&(s*cross(x,w)>=-.001)&
                (s*cross(w-e,x-e)>=-.001)).any():
                continue
            score=area/(1+.02*np.dot(w,w))
            if not best or score>best[0]:
                best=(score,tri)
        assert best,(ids,q)
        faces.append(best[1])
        ids.remove(best[1][1])
    return np.array(faces)


def planar(x,q,t):
    v=np.c_[np.full(len(q),x),q]
    return surface(v,np.tile([-1.,0,0],(len(q),1)),t,ears(t))


def folded(x,deep,q,uv,closed=False,r=.96):
    # Flange follows the actual curve length. A tight rounded return sits
    # between the painted centre and the edge, with its own tangent chart.
    q=np.array(q,float)
    delta=np.diff(np.vstack((q,q[0])) if closed else q,axis=0)
    length=np.linalg.norm(delta,axis=1)
    d=delta/length[:,None]
    sign=np.sign((q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1)).sum())
    normal=sign*d[:,[1,0]]*[1,-1]
    b=unit(normal+np.roll(normal,1,0)) if closed else unit(np.vstack((normal[:1],normal))+np.vstack((normal,normal[-1:])))
    face=planar(x,q,uv)
    if closed:
        b=np.vstack([b,b[0]])
        q=np.vstack([q,q[0]])
    a=np.c_[np.full(len(q),x),q]
    bevel=np.c_[np.full(len(q),x+r),q+r*b]
    end=bevel.copy()
    end[:,0]=deep
    flat=np.tile([-1.,0,0],(len(a),1))
    wall=np.c_[np.zeros(len(b)),b]
    u=1809+222*np.r_[0,length.cumsum()]/length.sum()
    def at(y):
        return np.c_[u,np.full(len(u),y)]
    n=unit(.24*flat+wall)
    return join(face,strip(a,bevel,flat,n,at(104),at(107)),
                strip(bevel,end,n,wall,at(107),at(107+2*(deep-x-r))))


def head(x,y,z,r,phase,count=12):
    # Shallow spherical crown. Original clocked recess and bright seat.
    angle=np.arange(count)*(2*np.pi/count)
    d=np.c_[np.cos(angle),np.sin(angle)]
    v=np.vstack(([x-.36,y,z],np.c_[np.full(count,x-.018),[y,z]+d*r]))
    n=unit(np.vstack(([-1.,0,0],np.c_[-np.ones(count),d*.37])))
    t=np.vstack(([1928,696],[1928,696]+113*np.c_[np.cos(angle+phase),np.sin(angle+phase)]))
    i=np.arange(count)
    return surface(v,n,t,np.c_[np.zeros(count,int),i+1,(i+1)%count+1])


def screws(st,side,x,centres,r,seat=None,offset=0.):
    for y,z in centres:
        mask=st.match(side,x-.22,x,y-r,y+r,z-r,z+r,.37)
        assert mask.sum()==8
        i=np.unique(st.b.f[mask])
        vector=st.v[i,1:]-[y,z]
        j=np.argmax(vector[:,0])
        d=st.b.t[i[j]]-[1928,696]
        phase=np.arctan2(d[1],d[0])-np.arctan2(*vector[j,::-1])
        st.fit(mask,head(x if seat is None else seat,y+offset,z,r,phase),side)


def sill(st,side):
    for a,b,h in ((-223,7,-321),(165,326,-310),(513,681,-297)):
        q=np.array([(a,-269.7),(a+6,-271.7),(a+18,h+25),(a+23,h+23.2),
                    (a+27,h+19),(a+31,h+10.5),(a+34,h+6.3),(a+38,h+3.7),
                    (a+44,h+2),(b-33,h+2),(b-27,h+3.25),(b-21,h+6.2),
                    (b-16,h+11),(b-12,h+18),(b-8,-275.5),(b-4,-271.4),(b,-269.7)])
        if h==-297:
            q[0,0]+=3
            q[1:4,1]=[-272.05,-272.9,-274.1]
        # Retain the long flats. One tangent spans each shallow approach.
        q=np.delete(q,[2,7] if h==-297 else [1,7,15],axis=0)
        t=np.c_[1291+230*(q[:,0]-a)/(b-a),199+49*(-q[:,1]-269.7)/(-h-271.7)]
        mask=st.match(side,426.2,434.5,a,b,h-.7,-268.5)
        st.fit(mask,folded(428.55,434.94,q,t),side)
        screws(st,side,426.2,[(a+43,h+11),(b-34,h+11)],3.4,428.55)


def shelf(st,side,rear):
    q=np.array([(578,-238.1),(701,-237.8),(701,-266.8),(676,-266.8),
                (672,-266.3),(667,-264.5),(652,-263.4),(646,-262.2),
                (637,-258.1),(630,-257.15),(601,-256.1),(595,-255.4),
                (590,-253.5),(584,-249.2),(580,-244.3)])
    if rear:
        # Clear the 6.8 mm head on the instructor rail at station 582.
        q[0,0]=589.4
        q[-5,0]=606
        q[-4:]=[(600,-255.8),(595.6,-253.8),(592.3,-250.2),(590.2,-244.5)]
    q=np.delete(q,4,axis=0)
    uv=np.c_[1289+1.9*(q[:,0]-578),200+1.57*(-q[:,1]-237.8)]
    if rear:
        uv=np.rint(uv)
    mask=st.match(side,418.2,426,577,702,-268,-236.7)
    st.fit(mask,folded(418.2,426.12,q,uv,True,1.12),side)
    screws(st,side,418.2,[(y,-248) for y in (604,639,678)],3.5)


def relief(st):
    # Leave the welded outer cutout in place. Round off the draw line from
    # there inward. Increasing the radius at the floor blends into the pan.
    mask=st.match(-1,435,448.5,565,685,-477,-307)
    p=np.array([(683,-477),(684,-411),(685,-336),(680,-318),(669,-310),
                (658,-307),(621,-307),(600,-312),(588,-323),(577,-351),
                (567,-396),(565,-449),(566,-468),(569,-477)],float)
    q=np.empty((27,2))
    q[::2]=p
    q[1::2]=(p[:-1]+p[1:])*.5
    q[2:-2:2]=.72*p[1:-1]+.14*(p[:-2]+p[2:])
    q[1:-1]=.66*q[1:-1]+.17*(q[:-2]+q[2:])
    tangent=unit(np.diff(q,axis=0))
    d=unit(np.vstack((tangent[:1],tangent))+np.vstack((tangent,tangent[-1:])))
    inside=d[:,::-1]*[-1,1]
    inside[22:,1]*=np.linspace(1,0,5)
    inside[0]=[-1,0]
    inside[-1]=[1,0]
    def row(x,width,slope,edge=False):
        v=p if edge else q+inside*width
        uv=[1399,9]+(v-[565,-307])*[1.06,-1]
        n=np.c_[-np.ones(len(q)),slope*inside]
        return np.c_[np.full(len(v),x),v],unit(n[::2] if edge else n),uv
    a,b,c=row(435,0,.025,True)
    v,n,t=row(437.1,5.5,.85)
    w,l,u=row(446.6,14,1.)
    z,m,s=row(448.5,19,0.)
    i=np.arange(13)
    j=14+2*i
    faces=np.vstack((np.c_[i,i+1,j+1],np.c_[i,j+1,j],np.c_[i+1,j+2,j+1]))
    lip=surface(np.vstack((a,v)),np.vstack((b,n)),np.vstack((c,t)),faces)
    sill=np.array([r[[0,-1]] for r in (a,v,w,z)]).reshape(-1,3)
    assert np.max(abs(sill[:,2]+477))<1e-4
    tex=[1809,91]+(sill[:,[1,0]]-[565,435])*1.8
    floor=surface(sill,np.tile([0,0,1.],(8,1)),tex,[(i,i+1,i+2) for i in range(6)])
    st.fit(mask,join(lip,strip(v,w,n,l,t,u),strip(w,z,l,m,u,s),
                     planar(448.5,z[:,1:],s),floor),-1)


def bolster(st,side,rear):
    # Fair the top line of the rolled boot. The existing bolt and seal
    # seats remain fixed. Split the longest spans of the inboard highlight.
    data,_=foot(rear)
    rows=rfu(data[:99,:3]).reshape(9,11,3)[:,:10]
    low=rows.min((0,1))
    high=rows.max((0,1))
    mask=st.match(side,low[0],high[0],low[1],high[1],low[2],high[2])
    i,f=np.unique(st.b.f[mask],return_inverse=True)
    f=f.reshape(-1,3)
    p=st.v[i]*[side,1,1]
    n=rfu(st.b.n[i])*[side,1,1]
    t=st.b.t[i].copy()
    k=np.linalg.norm(rows.reshape(-1,3)[None]-p[:,None],axis=2).argmin(1)
    a,b=k//10,k%10
    axis=rows[:,0,1]
    # Interpolate the section curves with dimensioned tangents. Avoid
    # overshoot at the very thin aft termination.
    grad=np.gradient(rows,axis,axis=0)
    grad[:,[0,1,9],:]=0
    edges={}
    faces=[]
    vp,vn,vt=list(p),list(n),list(t)
    for tri in f:
        ring=[]
        for j,h in zip(tri,np.roll(tri,-1)):
            ring.append(j)
            if a[j]==a[h] or min(a[j],a[h]) not in (2,4):
                continue
            edge=tuple(sorted((j,h)))
            if edge not in edges:
                lo,hi=sorted(edge,key=lambda g:a[g])
                y=a[lo]
                dt=(axis[y+1]-axis[y])*.125
                corr=dt*(grad[y]-grad[y+1])
                corr[:,1]=0
                shift=(corr[b[j]]+corr[b[h]])*.5
                edges[edge]=len(vp)
                vp.append(.5*(p[j]+p[h])+shift)
                vn.append(unit(n[j]+n[h]))
                vt.append((t[j]+t[h])*.5)
            ring.append(edges[edge])
        if len(ring)==3:
            faces.append(tri)
        else:
            r=next(k for k in range(5) if ring[k]>=len(p) and ring[k-2]>=len(p))
            l,u,v,w,x=np.roll(ring,-r)
            faces.extend(((l,u,v),(l,v,w),(l,w,x)))
    # Where the adjacent triangle survives, the two triangles on the
    # divided diagonal share a centre on a single new section. Remove
    # the diagonal centre and connect the new row to the old ones.
    faces=np.array(faces)
    live=np.ones(len(faces),bool)
    extra=[]
    for (j,k),m in edges.items():
        if b[j]==b[k]:
            continue
        hit=(faces==m).any(1)
        if hit.sum()!=6 or not live[hit].all():
            continue
        nbr=np.unique(faces[hit])
        old=nbr[nbr<len(p)]
        new=nbr[(nbr>=len(p))&(nbr!=m)]
        if len(old)!=4 or len(new)!=2:
            continue
        l=old[a[old]==a[old].min()]
        h=old[a[old]==a[old].max()]
        if len(l)!=2 or len(h)!=2:
            continue
        ll,lr=l[np.argsort(b[l])]
        hl,hr=h[np.argsort(b[h])]
        ml,mr=new[np.argsort([np.linalg.norm(vp[q]-p[ll]) for q in new])]
        if not np.allclose((p[ll]+p[hl])[1]*.5,vp[ml][1]):
            continue
        if tuple(sorted([ll,hl])) not in edges or tuple(sorted([lr,hr])) not in edges:
            continue
        ml,mr=(edges[tuple(sorted(pair))] for pair in ((ll,hl),(lr,hr)))
        if sorted([ml,mr])!=sorted(new):
            continue
        live[hit]=False
        extra.extend(((ll,lr,ml),(lr,mr,ml),(ml,mr,hl),(mr,hr,hl)))
    if extra:
        faces=np.vstack((faces[live],extra))
    idx,faces=np.unique(faces,return_inverse=True)
    st.fit(mask,surface(np.array(vp)[idx],np.array(vn)[idx],np.array(vt)[idx],faces.reshape(-1,3)),side)


def bow(st,side,y,h):
    # The two horizontal mounting lands, in the moving frame. The canted
    # rear termination has a different casting and stays on its own hinge.
    q=np.array([(-5.6,9),(-3.3,7.6),(2,7),(45.5,7),(50,7.65),(53,9.1),
                (54.55,11.7),(54.18,13.33),(52.42,15),(49,16.1),(36,16.75),
                (29,17.5),(23,19.4),(17,22.9),(12,27),(8,29.6),(4,30.8),
                (-5.3,29.2)])
    q=np.delete(q,[2,10],axis=0)
    t=[1290,179]+(q-[0,7])*[1.49,-1.45]
    q=q*[-1,1]+[y,h]
    mask=st.match(side,406.8,413.4,y-56,y+6,h+6,h+32)
    st.fit(mask,folded(406.8,413.4,q,t,True,.93),side)
    screws(st,side,406.8,[(y-d,h+12.5) for d in (22,46)],3.65)
    mask=st.match(side,398.8,405,y-7,y+7,h+21.2,h+34.8)
    # Projecting centre stud. Solid tangent shoulder below a burnished rim.
    count=20
    angle=np.arange(count)*2*np.pi/count
    d=np.c_[np.cos(angle),np.sin(angle)]
    def band(x,r,tilt):
        return (np.c_[np.full(count,x),[y,h+28]+r*d],
                unit(np.c_[np.full(count,-tilt),d]))
    a,b=band(405,7,0)
    v,n=band(399.88,7,.23)
    w,l=band(398.8,6.1,2.4)
    def ring(p,q,n,m,top,bottom):
        j=np.arange(count+1)%count
        u=np.linspace(1876,1964,len(j))
        return strip(p[j],q[j],n[j],m[j],np.c_[u,np.full(len(j),top)],
                     np.c_[u,np.full(len(j),bottom)])
    st.fit(mask,join(ring(a,v,b,n,100,111),ring(v,w,n,l,111,114),
                     head(398.818,y,h+28,6.1,.32*side,count)),side)
    mask=st.match(side,393.7,417,y-9.7,y+9.7,h+7,h+68)
    # Develop the vertical leg around the inboard radius. Use a common
    # distance along the painted flange in place of a chart on every face.
    f=st.b.f[mask]
    ids,idx=np.unique(f,return_inverse=True)
    x,u,z=(st.v[ids]*[side,1,1]-[403,y,h]).T
    cap=abs(st.b.n[ids,1])>.98
    chart=np.c_[u+np.sign(u)*.92*(x-.01+z*.204),-z]
    chart[cap]=np.c_[x[cap],u[cap]]
    st.b.t[ids]=np.array([368,178])+chart*2


def enamel(a,sheet):
    # Recover the margins of one neutral grip paint swatch. Keep its
    # central samples, with a new 8 px gutter all round. Nothing authored
    # here touches the engraved plates, placards or canopy airflow UVs.
    uses=set()
    for key,prim in a.parts.items():
        if key[1]!=SHELL:
            continue
        v,n,t,f=a.unpack(key)
        q=t[f]
        changed=((q.max(1)>[1280,0])&(q.min(1)<[1536,256])).all(1)
        if not changed.any():
            continue
        j=prim['attributes']['TEXCOORD_0']
        if j in uses:
            continue
        uses.add(j)
        i=np.unique(f[changed])
        assert not np.intersect1d(i,f[~changed]).size
        assert (t[i]>=[1288,8]).all() and (t[i]<=[1528,248]).all()
        t[i]=[1290,10]+(t[i]-[1289,9])*[.37,.46]
        a.put(key,v,n,t,f)
    assert len(uses)==5

    # Separate metallic lip, leg and shadowed gear well, each in physical
    # coordinates. Restrained stove enamel, polished at the rolled catches.
    for i,(x0,y0,w,h,base,rough,metal) in enumerate((
            (1392,0,144,188,(83,91,99),146,20),
            (1280,128,112,60,(111,119,125),135,51),
            (1280,188,256,68,(111,119,125),135,51))):
        y,x=np.indices((h,w),dtype=float)
        x+=.5
        y+=.5
        if i==0:
            # Follow the draw and its shoulder in forward/vertical space.
            shape=np.array([(683,-477),(684,-411),(685,-336),(680,-318),
                            (669,-310),(658,-307),(621,-307),(600,-312),
                            (588,-323),(577,-351),(567,-396),(565,-449),
                            (566,-468),(569,-477)])
            p=np.stack((565+(x-7)/1.06,-307-(y-9)),axis=-1)
            dist=np.full((h,w),200.)
            for b,e in zip(shape,shape[1:]):
                v=e-b
                t=np.clip(((p-b)*v).sum(2)/(v@v),0,1)
                dist=np.minimum(dist,np.linalg.norm(p-b-t[:,:,None]*v,axis=2))
            rub=bell((dist-4)/3.1)
            shade=bell((dist-17)/6.8)+.57*bell((y-177)/5)
        elif i==1:
            radius=np.minimum(np.hypot(x-42.8,y-43),np.hypot(x-78.54,y-43))
            shade=.93*bell((radius-5.45)/1.6)+.78*bell((x-12)/10)
            rub=bell((radius-7.4)/2.1)+.69*bell((y-50)/2)
        else:
            shade=bell((y-10)/4.6)
            rub=.70*bell((y-59)/3.7)
        dust=field(x,y,15,521+i)
        chips=field(x,y,2.8,663+i)
        haze=field(x,y,5,25+i)
        grain=field(x,y,1,59+i)
        brush=field(.32*x,y,1.6,307+i)
        wear=rub*np.clip(.79+.36*haze+.4*brush,.07,1.33)
        tone=1.35*dust+1.15*haze+.92*grain+.6*brush+9*wear-13*shade
        rgb=np.array(base)+np.rint(tone[...,None]/2)*2
        orm=np.stack((255-25*shade,rough+4*chips+5*dust-29*wear+9*shade,
                      metal+19*wear),axis=-1)
        dy,dx=np.gradient(.012*grain+.012*chips+.016*brush-.07*shade+.038*rub)
        norm=128+127*unit(np.dstack((-dx,dy,np.ones_like(dx))))
        for layer,payload in ((21,norm),(22,orm),(23,rgb)):
            indexed(sheet(a,layer),np.clip(np.rint(payload),0,255).astype('uint8'),x0,y0)

def shoulder(st,side):
    # The upright behind the pilot has a wide planar chord under the top
    # bend. Insert its tangent between existing margins, dying into the
    # last corner before the flange. No change to the rear canopy frame.
    p=st.v*[side,1,1]
    pairs=np.array([[[393+d,y,-244],[400+d,y,-239]] for y,d in
                    ((-355,0),(-316,0),(-301,1),(-294,4),(-290,9),(-288,15))])
    f=st.b.f
    mask=(np.linalg.norm(p[:,None]-pairs.reshape(-1,3)[None],axis=2).min(1)<.001)[f].all(1)
    assert mask.sum()==10
    ids=np.unique(f[mask])
    ii=np.linalg.norm(p[ids][None,None]-pairs[:,:,None],axis=3).argmin(2)
    points=p[ids[ii]]
    normals=rfu(st.b.n[ids])*[side,1,1]
    uv=st.b.t[ids[ii]]
    n=normals[ii]
    v=points.mean(1)
    v[:,0]-=.71
    v[:,2]+=.91
    mid=unit(n.sum(1))
    pieces=[]
    for j in (0,1):
        pieces.append(strip(points[:-1,j],v[:-1],n[:-1,j],mid[:-1],uv[:-1,j],uv[:-1].mean(1)))
    pieces.append(surface(np.vstack([points[-2],v[-2],points[-1]]),
                          np.vstack([n[-2],mid[-2],n[-1]]),
                          np.vstack([uv[-2],uv[-2].mean(0),uv[-1]]),
                          [(0,2,3),(2,4,3),(2,1,4)]))
    st.fit(mask,join(*pieces),side)


def rear_wall(st):
    # 888 x 468 mm bulkhead. Give the exposed forward skin a continuous
    # 0.97 texel/mm in both axes. Alternating the orientation keeps edge
    # samples exactly coincident across the blank stock, including mips.
    x,y,z=st.v.T
    plane=((abs(y+352)<.001)&(abs(abs(x)-444)<.001)&
           ((abs(z+227)<.001)|(abs(z+695)<.001)))[st.b.f].all(1)
    assert plane.sum()==2
    parts=[]
    for i in range(4):
        for j in range(2):
            u=np.array([0,1,1,0])
            w=np.array([0,0,1,1])
            v=np.c_[222*(i+u)-444,np.full(4,-352),-227-234*(w+j)]
            t=np.c_[20+216*(u if i%2==0 else 1-u),14+228*(w if j==0 else 1-w)]
            parts.append(surface(v,np.tile([0,1.,0],(4,1)),t,[(0,1,2),(0,2,3)]))
    st.fit(plane,join(*parts),1)


def lining(a,sheet):
    # The opening charts leave the broad return under the rail untouched.
    # Retain scuffs, attachments and stamped metal, soften the old coarse
    # tonal steps in unmarked paint beyond the returns.
    from PIL import Image
    for k in range(4):
        y=955+274*k
        for x0,x1 in ((300,1013),(161,300)):
            box=(x0,y,x1,y+99)
            p=sheet(a,29)
            rgb=np.asarray(p.crop(box)).astype(float)
            orm=np.asarray(sheet(a,28).crop(box))
            r,g,b=rgb.transpose(2,0,1)
            mask=(g==r+8)&(b==g+7)&(r>=71)&(r<=94)&(orm[:,:,0]>=223)&(orm[:,:,2]<=25)
            # Keep clear of the pockets used by other fittings.
            for key in a.parts:
                if key[1]!='F2_Finishes':
                    continue
                v,n,t,f=a.unpack(key)
                q=t[f]
                other=(abs(abs(v[f,0])-435)>.002).any(1)
                hits=other&((q.max(1)>[x0-3,y-3])&(q.min(1)<[x1+3,y+102])).all(1)
                for tri in q[hits]:
                    u,w=np.floor(tri.min(0)-[x0+3,y+3]).astype(int).clip(0)
                    e,h=np.ceil(tri.max(0)-[x0-3,y-3]).astype(int).clip(0)
                    mask[w:h,u:e]=False
            rgb[mask]=np.rint(.45*rgb[mask]+.55*np.array([84,92,99]))
            p.paste(Image.fromarray(rgb.astype('uint8')),box)


def divider(a,tub):
    # The divider's aft flange and the upright overlapped by 0.9 mm.
    # End the flange inside the wall and carry the upright past its backer.
    b=Batch(a,('Intercockpit_Bulkhead',SHELL))
    x,z,y=b.v.T
    pick=(abs(y-1729.8)<.002)&(abs(x)>=400.99)&(abs(x)<456)&(z>-112.1)&(z<-96.4)
    assert len(np.unique(b.v[pick],axis=0))==8
    b.v[pick,2]=1732.25
    b.end()
    # Fair the cap into the existing vertical land. Its rear seam and the
    # frame opening remain at their previous stations.
    x,y,z=tub.v.T
    near=(abs(x)>388)&(abs(x)<421)&(y>-301.17)&(y<-299.51)&(z>=-301.01)&(z< -221.91)
    lift=np.clip((-299.35-y)/1.8,0,1)*np.clip((z+301)/26,0,1)
    tub.b.v[near,2]-=lift[near]*1.42

    # Replace the individually stretched trapezoids across the two uprights
    # with continuous projection in the unfolded width and vertical axes.
    for side in (-1,1):
        f=tub.b.f
        h=(side*x>387)&(side*x<437.01)&(y>-303.69)&(y<-264.5)&(z>-302)&(z< -221.9)
        front=h[f].all(1)&(tub.b.t[f,0]<250).all(1)&(tub.b.t[f,1]<250).all(1)
        assert front.sum()>=9
        ids,idx=np.unique(f[front],return_inverse=True)
        t=np.c_[70+1.73*(side*x[ids]-399+.61*(y[ids]+301)),30+1.67*(-z[ids]-222)]
        assert t.min()>9 and t.max()<247
        tub.b.replace(front,(tub.b.v[ids],tub.b.n[ids],t,idx.reshape(-1,3)),0)


def apply(a,sheet,repack):
    enamel(a,sheet)
    lining(a,sheet)
    import finish
    finish.refresh(a)
    for rear,name in enumerate(('Pilot','Instructor')):
        frame=Station(a,name+'Canopy_Frame',(0,-2114,-76) if rear else (0,-776,-36))
        tub=Station(a,'CockpitTub_'+('Rear' if rear else 'Front'))
        panel=Station(a,name+'_Panels')
        for side in (-1,1):
            bow(frame,side,*((-865,-88) if rear else (540,-218)))
            if not rear:
                shoulder(tub,side)
            # The old centres at 688 crossed the panel return at 687.
            # Keep the screw clear of the pressing and over the backing.
            screws(tub,side,435,[(688,-484)],3.5,offset=-18.)
            if rear:
                screws(tub,side,425,[(582,-249)],3.35)
            sill(tub,side)
            shelf(panel,side,rear)
            bolster(panel,side,rear)
        if not rear:
            relief(tub)
        if rear:
            divider(a,tub)
        rear_wall(tub)
        frame.b.end()
        tub.b.end()
        panel.b.end()
