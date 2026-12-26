# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C02. Two sector blanks in the original single-seat swivel frames.
Use the front mirror_blank outline in tools/blender/f5e_cockpit/f2_mirrors.py.
Retain the exterior's aim, toric sag, support positions and short pivots.
"""
from cabin50 import *
from math import sin,cos,radians

def blank(w,h):
    r=7.4+(w-22.56)*.65
    b=h-r
    c=np.pi*np.arange(1,4)/6.
    x=np.r_[np.full(11,w),w-r+r*np.cos(c)]
    z=np.r_[np.linspace(-b,b,11),b+r*np.sin(c)]
    x=np.r_[x[:-4:-1],x];z=np.r_[-z[:-4:-1],z]
    u=x[:,None]*np.arange(-1,2)
    a=z[:,None]/367.
    v=(367.+u*(1-.063*z[:,None]/78.))
    return np.stack([v*np.cos(a)-367.,v*np.sin(a)],axis=-1)

def basis(sign):
    cant,tilt=radians(16.5),radians(33.5)
    horizontal=np.array([sign*cos(cant),0,sin(cant)])
    back=np.array([sign*sin(cant),0,-cos(cant)])
    up=np.array([0,1.,0])
    u=horizontal*cos(tilt)+up*sin(tilt)
    v=up*cos(tilt)-horizontal*sin(tilt)
    return np.array([sign*337.,2157.,5188.5]),u,v,back

def per(a):
    return np.concatenate([a[0],a[1:-1,-1],a[-1,::-1],a[-2:0:-1,0]])

def shell(sign):
    centre,u,v,back=basis(sign)
    def plate(width,height,d,rear=False):
        q=blank(width,height)
        a,b=np.moveaxis(q,-1,0)
        if rear:
            # The two balls bed into the rounded back, not into the glass.
            z=d+4.26*(1.-(a/30.)**2)*(1.-(b/81.)**2)
        else:z=d+(a*a+b*b)/1440.
        p=centre+a[:,:,None]*u+b[:,:,None]*v+z[:,:,None]*back
        n=normalize(-back+(a[:,:,None]*u+b[:,:,None]*v)/720.)
        return p,q,n
    def skin(trees,face=True):
        p,q,n=trees
        ids=np.arange(p.size//3).reshape(p.shape[:2])
        f=[]
        for i in range(len(p)-1):
            for j in (0,1):
                a=ids[i,j];f+=[[a,a+1,a+4],[a+4,a+3,a]]
        f=np.array(f)
        r=p.reshape(-1,3)[f]
        if (normals(r)@back).mean()*(1 if face else -1)>0:f=f[:,::-1]
        t=np.zeros((len(f),3,12));t[:,:,:3]=p.reshape(-1,3)[f]
        t[:,:,6:8]=.5+q.reshape(-1,2)[f]/[82.,170.]
        if face:t[:,:,3:6]=n.reshape(-1,3)[f]
        else:smooth(t)
        return t,np.full(len(t),20 if face else 5,np.int32)
    stack=[plate(22.56,78.,0.),plate(22.56,78.,-.92),plate(24.28,79.96,-.97),
           plate(25.02,80.58,.71),plate(23.56,79.05,10.85,True)]
    silver=skin(stack[0])
    strips=[]
    rings=[per(a[0]) for a in stack]
    for i,k in enumerate([5,2,5,5]):
        a,b=rings[i:i+2]
        strip,ids=quad(np.vstack([a,a[0]]),np.vstack([b,b[0]]),k,reverse=sign<0)
        strips.append((strip,ids))
    # Adjacent sheets must have opposite edge directions. The back is
    # a full curved grid. A triangle fan here would bridge the inner arc.
    t,m=join(*silver,*strips,skin(stack[-1],False))
    p=t[:,:,:3]
    _,f=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    f=f.reshape(-1,3)
    e=np.stack([f,np.roll(f,-1,axis=1)],axis=2).reshape(-1,2)
    pairs,count=np.unique(e,axis=0,return_counts=True)
    assert count.max()==1 and set(map(tuple,e))==set(map(tuple,e[:,::-1]))
    x=p-centre
    v0=np.sum(np.cross(x[:,0],x[:,1])*x[:,2])/6.
    assert v0>0
    print('Swivel',sign,len(t),'shell volume',round(float(v0),3))
    return t,m

def fit(folder):
    from surface import Surface
    hoop,metals=read(folder,"Canopy")
    ob=Read()
    for name,sign in [('Mirror_L',-1),('Mirror_R',1)]:
        t,m=read(folder,name)
        ids=pieces(t)[0]
        assert len(ids)==258 and set(m[ids])=={2,5,20}
        keep=np.ones(len(t),bool);keep[ids]=False
        wall=Surface(hoop[(metals==2)&(hoop[:,:,0].mean(1)*sign>200)],(1,2),-sign)
        pads=[k for k in pieces(t) if len(k)==18 and set(m[k])=={2}]
        assert len(pads)==2
        for pad in pads:
            unit=t[pad]
            p=unit[:,:,:3].reshape(-1,3).copy()
            face=wall.sample(p[:,1:])[:,0]
            gap=sign*(face-p[:,0])
            seat=gap<4.
            assert max(gap[seat])<=3.8 and min(gap[~seat])>5.
            p[seat,0]=face[seat]+sign*1.25
            unit[:,:,:3]=p.reshape(-1,3,3)
            t[pad]=smooth(unit)
        r,k=shell(sign)
        r[:,:,:3]-=ob.tr(name)*1000.
        save(folder,name,*join(t[keep],m[keep],(r,k)))
