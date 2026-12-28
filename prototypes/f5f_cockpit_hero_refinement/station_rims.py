# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Continuous rolled shoulders at the panel, gauge and spare socket.
glTF mm except the spare socket (local RFU). The original glass seat,
stem bore, pressure chord, scale and markings locate each piece.
"""
import numpy as np
from quadrants import Batch,join,place,F
from sill_fit import Station,bodies,strip,surface,head
from structure import unit
from turned_detail import spin
from turning import solid


def socket(st,rear):
    # Seat on the two original hoop chords and leave the receptacle empty.
    x,y,h=(383.505,1250,63.388) if rear else (377.058,574,-149.966)
    idx=np.where((abs(st.lo[:,0]-x)<.01)&(abs(st.lo[:,1]-y+5.83)<.01)&(st.count==10))[0]
    assert len(idx)==1
    mask=st.ids==idx[0]
    pad=st.v[np.unique(st.b.f[mask])]
    low,high=pad[pad[:,2].argmin()],pad[pad[:,2].argmax()]
    parts=[]
    angle=np.r_[tuple(np.linspace(i*np.pi/2,(i+1)*np.pi/2,7) for i in range(4))]
    arc=np.c_[np.cos(angle),np.sin(angle)]
    core=np.sign(arc+1e-8)*[4.52,10.39]
    for i,s in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        core[i*7:i*7+7]=np.array(s)*[4.52,10.39]
    # The contact pad drops into the frame at the original chord angle.
    def band(radius,depth,tilt,back=False):
        yz=core+radius*arc
        p=np.c_[np.full(len(yz),x+depth),yz+[y,h]]
        if back:
            fraction=yz[:,1]/23.4+.5
            p[:,0]=low[0]+fraction*(high[0]-low[0])
            p[:,2]=low[2]+fraction*(high[2]-low[2])
        a=np.radians(tilt)
        return p,np.c_[-np.cos(a)+0*angle,arc*np.sin(a)]
    p,n=band(.89,0,0)
    j=np.arange(len(p))
    vertices=np.vstack((p,[x,y,h]))
    parts.append(surface(vertices,np.tile([-1.,0.,0.],(len(vertices),1)),
                [1920,128]+(vertices[:,1:]-[y,h])*8.8,np.c_[j,np.roll(j,-1),j*0+len(j)]))
    def uv(depth):
        return np.c_[np.linspace(1812,2028,len(j)+1),np.full(len(j)+1,depth)]
    def wrap(a):return np.vstack((a,a[0]))
    last=18
    for r,d,angle2,v in [(1.10,.056,30,23),(1.254,.21,60,28),(1.31,.42,90,33),(1.31,1.,90,229)]:
        q,m=band(r,d,angle2,d==1.)
        parts.append(strip(wrap(p),wrap(q),wrap(n),wrap(m),uv(last),uv(v)))
        p,n,last=q,m,v
    st.fit(mask,join(*parts),1)
    for s in [-1,1]:
        z=h+s*9.1
        pick=st.match(1,x-.22,x,y-2.24,y+2.24,z-2.24,z+2.24)
        st.fit(pick,head(x+.017,y,h+s*9.55,1.965,.28+s*.21,28),1)
    ring=st.match(1,x-7.4,x,y-7.46,y+7.46,h-7.46,h+7.46)
    shoulder=[(7.46,-.05,56,0),(7.46,4.89,56,6),(7.415,5.19,56,14),
              (6.98,6.93,56,16),(6.85,7.20,56,40),(6.66,7.35,56,65),(6.42,7.4,56,90)]
    rim=[shoulder[-1],(5.65,7.40,56,90),(5.46,7.35,56,120),(5.33,7.22,56,150),(5.28,7.03,56,180)]
    inside=[rim[-1],(5.28,1.06,56,180),(5.18,.81,56,146),(4.94,.7,56,90)]
    j=np.arange(56)
    p=np.c_[4.94*np.cos(j*np.pi/28),4.94*np.sin(j*np.pi/28),j*0+.7]
    p=np.vstack((p,[0,0,.7]))
    cap=surface(p,np.tile([0.,0,1],(57,1)),[1664,128]+p[:,:2]*18,np.c_[j,(j+1)%56,j*0+56])
    turned=join(spin(shoulder,1152),spin(rim,(896,128,14)),spin(inside,1664),cap)
    st.fit(ring,place(turned,np.array([[0,0,-1],[-1,0,0],[0,1,0]]),[x,y,h]),1)
    st.b.end()


def retainer(v,center,lean=False):
    # The glass and printed dial keep their 32-point register. Double the
    # sampling around the visible arris and use a tangent fillet at each lip.
    r=np.linalg.norm(v[:,:2]-center,axis=1)
    zs=np.unique(v[:,2])
    def point(k):
        a=r[v[:,2]==zs[k]]
        assert np.ptp(a)<.01 and len(a)>=24
        return np.mean(a),zs[k]
    bottom=point(0)
    bore=point(1)
    end=point(2)
    lip=point(3)
    a,z=end
    b,h=lip
    assert bottom[0]>=a>b>bore[0]
    slope=np.degrees(np.arctan2(h-bore[1],bore[0]-b))
    R=a-b
    rows=[
        (*bottom,0),(a,z-.40*R,2),(a-.035*R,z-.16*R,21),
        (a-.105*R,z-.01*R,46),(a-.246*R,z+.126*R,69),
        (a-.46*R,h-.022*R,81),(b+.12*R,h,90),(*lip,98)]
    # Leave all 64 angular samples on the visible silhouette. Remove two
    # redundant intermediate cross sections along the sub-mm easing.
    if lean: rows=[rows[j] for j in (0,1,2,3,5,7)]
    body=solid([32]+[64]*(len(rows)-1),rows,[*center,0],[1070,10])
    cone=solid([64,32],[(*lip,slope),(*bore,slope)],[*center,0],[1070,10])
    # Snap the mating circles to the old casting's actual float coordinates.
    m=join(body,cone)
    for sl in (slice(32),slice(-32,None)):
        points=m[0][sl]
        d=np.linalg.norm(points[:,None]-v[None],axis=2)
        close=d.min(1)<.001
        assert close.sum()>=27
        points[close]=v[d[close].argmin(1)]
    return m


def plate(v,center):
    # Retain the bevel flats. Round their eight corners in the plane of
    # the casting and draw a quarter radius over its front shoulder.
    base,heel,front=np.unique(v[:,2])
    q=np.unique(v[v[:,2]==base,:2],axis=0)-center
    q=q[np.arctan2(q[:,1],q[:,0]).argsort()]
    assert len(q)==8
    tang=unit(np.roll(q,-1,0)-q)
    normals=tang[:,[1,0]]*[1,-1]
    mid=unit(normals+np.roll(normals,1,axis=0))
    w=np.linspace(0,1,4)[None,:,None]
    rad=unit((1-w)*np.roll(normals,1,axis=0)[:,None]+w*normals[:,None])
    radius=1.65
    c=q-radius*mid/(mid*normals).sum(1,keepdims=True)
    rad=rad.reshape(-1,2)
    c=np.repeat(c,4,axis=0)
    pieces=[]
    j=np.arange(len(c))
    for k,alpha in enumerate((0,0,22.5,45,67.5,90)):
        angle=np.radians(alpha)
        depth=(front-heel)*np.sin(angle)+heel if k else base
        xy=c+rad*(radius-(front-heel)*(1-np.cos(angle)))
        p=np.c_[xy+center,depth+0*j]
        n=np.c_[rad*np.cos(angle),np.sin(angle)+j*0]
        t=np.c_[2002+2*(j%2),10+j*0+k]
        if k:pieces.append(strip(prev,p,pn,n,pt,t,True))
        prev,pn,pt=p,n,t
    pieces.append(surface(np.vstack((p,[*center,front])),np.vstack((n,[0,0,1.])),
                      np.vstack((t,[2003,11])),np.c_[j,np.roll(j,-1),j*0+len(j)]))
    return join(*pieces)


def dial(a,name,lean=False):
    b=Batch(a,(name+'_Fittings',F))
    ids,c,l,h=bodies(b.v,b.f)
    runs=np.repeat(np.arange(len(b.runs)),[r[1] for r in b.runs])
    total=[0,0]
    for i in np.where((abs((h-l)[:,0]-(h-l)[:,1])<.03)&((h-l)[:,0]>45)&(h[:,2]<-610))[0]:
        mask=ids==i
        j=np.unique(b.f[mask])
        p=b.v[j]
        cen=(h[i]+l[i])[:2]/2
        if c[i] in (187,192) and len(np.unique(p[:,2]))==4 and abs(b.t[j,0]-1072).max()<3:
            mesh=retainer(p,cen,lean)
            total[0]+=1
        elif c[i]==38 and np.min(b.t[j,0])==2002:
            mesh=plate(p,cen)
            total[1]+=1
        else: continue
        src=np.unique(runs[mask])
        assert len(src)==1
        b.replace(mask,mesh,src[0])
    print(name,'bezels, plates',total)
    b.end()


def apply(a,lean=False):
    for i,frame in enumerate(('WindscreenBow_Front','InstructorCanopy_Frame')):
        socket(Station(a,frame),i)
    for seat in ('Pilot','Instructor'):
        dial(a,seat,lean)
