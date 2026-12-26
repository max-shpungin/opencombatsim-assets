# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Receiver fit, exterior only. Two forward cheek covers and two aft wedges.

Read out the actual side skin first. A skirt below the local tangent and a
small rolled land above it make the interface track the curved sheet even
where the two hands have different LOD0 triangle diagonals. All dimensions
of the covers are visual estimates from multiple installations.
"""
from data49 import *

def sampler(carrier,hand):
    r,m=carrier['r'],carrier['m']
    p=r[m==(9 if hand<0 else 77),:,:3].copy()
    p[:,:,0]*=hand
    p[:,:,2]+=7.3405
    mask=((p[:,:,2].min(1)<2.4)|(p[:,:,2].max(1)>13.52))&(p[:,:,0].max(1)>.18)
    p=p[mask]
    y=p[:,:,1:];v=y[:,1:]-y[:,:1]
    ok=abs(np.linalg.det(v))>1.e-10
    inv=np.linalg.inv(v[ok]);p=p[ok]
    def skin(d,z):
        a=np.einsum('ij,ijk->ik',np.array([z,d])-p[:,0,1:],inv)
        b=np.column_stack((1-a.sum(1),a))
        sel=b.min(1)>-1.e-6
        assert sel.any(),(d,z)
        return (p[sel,:,0]*b[sel]).sum(1).max()
    return skin

def cheek(skin):
    # The mating profile is the existing tapered pear in side elevation.
    # The antenna sits on a diagonal plane at its forward end. Loft out
    # to the collar, then turn the small cover across the opening.
    def tape(n,sc,sv,lift):
        a=np.arange(n)*2*np.pi/n
        # Spend more samples around the two rounded ends than the flats.
        a-=.173*np.sin(2*a)
        s=.5-.5*np.cos(a)
        d=1.977+(.386*s-.148)*sc
        z=1.244+.019*(d-1.982)+.081*np.sin(a)*(1.02-.66*s)*sv
        x=np.array([skin(v,w) for v,w in zip(d,z)])+lift
        return np.column_stack([x,z,d-7.3405])
    c=np.array([skin(1.911,1.242)+.0385,1.242,1.911-7.3405])
    axis=np.array([.8139,0.,-.581])
    side=np.array([.581,0.,.8139])
    def nose(n,r,h):
        phase=np.arange(n)*2*np.pi/n
        p=c+h*axis
        return p+r*(np.sin(phase)[:,None]*[0,1,0]-np.cos(phase)[:,None]*side)
    skirt=tape(18,1,1,-.0063)
    outer=tape(34,.998,.989,.00315)
    inner=tape(34,.91,.811,.00693)
    def land(n,f,bump):
        a=tape(n,.91,.811,.00693)
        b=nose(n,.042,0.)
        q=a+(b-a)*f
        phase=np.arange(n)*2*np.pi/n
        q[:,0]+=bump*(.77-.23*np.cos(phase))
        return q
    loops=[skirt,outer,inner,land(28,.128,.0139),land(24,.436,.0141),
           nose(24,.042,0),nose(24,.0357,.00335),
           nose(24,.0347,.0052),nose(20,.0308,.0125),nose(13,.0207,.0183),
           nose(1,0,.0218)]
    sections=[(15,0),(95,1),(95,2),(95,2),(95,2),(12,4),(7,5),(87,6),(87,6),(87,6)]
    return loops,sections

def join(loops,closed):
    # Interleave angular samples so that each course can use its own
    # count. The final loop collapses to the apex without a degenerate.
    lower=0
    for k in range(len(loops)-1):
        n=len(loops[k]);m=len(loops[k+1]);upper=lower+n
        i=j=0
        while i<n-int(not closed) or j<m-int(not closed):
            a=lower+i%n;b=upper+j%m
            if m==1:
                yield k,[a,lower+(i+1)%n,b]
                i+=1
                if i==n:break
            elif (2*i+1)*m<=(2*j+1)*n:
                yield k,[a,lower+(i+1)%n,b]
                i+=1
            else:
                yield k,[a,upper+(j+1)%m,b]
                j+=1
        lower=upper

def aft(skin):
    # Physical cover, a returned plate and a raised dielectric lens. The
    # mating edges are sunk into the curved metal. Each next section
    # picks up more arc samples in proportion to the visible curvature.
    end=14.240
    x0=skin(end,1.654)
    half=np.array([[-4,-60],[13,-60.6],[29,-60.5],[45,-58.7],[61,-53.5],
                   [75,-44.4],[85,-31.5],[91.6,-16],[94,0.]])
    shape=np.vstack([half,half[-2::-1]*[1,-1]])
    nose=skin(13.696,1.654)
    def profile(d,w,n):
        h=np.linspace(0,16,n+1)
        edge=np.stack([np.interp(h,np.arange(17),a) for a in shape.T],axis=1)
        y=1.654+.001*w*edge[:,1]
        pad=np.array([skin(d,yy) for yy in y])
        blend=np.maximum(0.,1.-edge[:,0]/63.)**2
        peak=skin(d,1.654)+.094*w
        x=peak+w*(edge[:,0]-94)*.001
        x+=blend*(pad+edge[:,0]*.001*w-x)
        x[0]=pad[0]-.0058;x[-1]=pad[-1]-.0058
        return np.column_stack([x,y,np.full_like(x,d-7.3405)])
    point=np.array([[nose-.00175,1.654,13.696-7.3405]])
    # Start fair to the sheet at the supported forward station. Roll
    # into a full shoulder and short barrel before the raised end plate.
    loops=[point,profile(13.756,.445,4),profile(13.862,.765,6),
           profile(14.012,.978,10),profile(end,1.,16)]
    # The two intermediate points return the plate into the shroud.
    loops[-1]=np.vstack([loops[-1],[[skin(end,1.654+u)-.0044,1.654+u,end-7.3405]
                            for u in (.020,-.020)]])
    ctr=np.array([x0+.046,1.654,end-7.3405])
    def ring(r,h,n):
        a=np.arange(n)*np.pi*2/n-2.255
        return ctr+[0.,0.,h]+np.c_[np.cos(a),np.sin(a),np.zeros_like(a)]*r
    loops.extend([ring(.02865,0.,20),ring(.019,.0110,12),ring(0,.01595,1)])
    return loops,[(96,0)]*4+[(97,2),(89,6),(89,6)]

def metal(what,hand,carrier):
    loops,sections=what(sampler(carrier,hand))
    p=np.vstack(loops)*[hand,1.,1.]
    f=[];groups=[];m=[]
    def put(k,tri):
        material,group=sections[k]
        f.append(tri);groups.append(group);m.append(material)
    if what==cheek:
        for k,tri in join(loops,True):put(k,tri)
    else:
        for j in range(4):put(0,[0,j+2,j+1])
        base=1
        for k,(n,h) in enumerate(((4,6),(6,10),(10,16)),1):
            upper=base+n+1
            i=j=0
            while i<n or j<h:
                if (2*i+1)*h<=(2*j+1)*n:
                    put(k,[base+i,base+i+1,upper+j]);i+=1
                else:
                    put(k,[base+i,upper+j+1,upper+j]);j+=1
            base=upper
        for k,tri in join(loops[4:],True):put(k+4,[base+v for v in tri])
    assert len(f)==(468 if what==cheek else 139)
    f=np.array(f)
    xyz=p[f]
    a,b,c=xyz.transpose(1,0,2)
    if np.cross(b-a,c-a)[:,0].sum()*hand<0:
        f=f[:,::-1];xyz=p[f]
    ns=normalize(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))
    assert np.linalg.norm(ns,axis=1).min()>.9
    out=np.zeros((len(f),3,12))
    out[:,:,:3]=xyz
    # Preserve only genuine changes of section. Area weighting across a
    # fine rolled edge would make it disappear at grazing incidence.
    e1=normalize(xyz[:,[1,2,0]]-xyz)
    e2=normalize(xyz[:,[2,0,1]]-xyz)
    angle=np.arccos(np.clip((e1*e2).sum(2),-1,1))
    slot=f+len(p)*np.array(groups)[:,None]
    acc=np.zeros((slot.max()+1,3))
    np.add.at(acc,slot,angle[:,:,None]*ns[:,None])
    out[:,:,3:6]=normalize(acc[slot])
    if what==aft:
        # Smooth the buried tip up into the rounded shoulder.
        out[:4,0 if hand==1 else 2,3:6]=normalize(ns[:4]+[hand,0.,-.34])
        # Use analytic cap normals at the common rim, independent of
        # diagonal choice. Leave the surrounding pale plate flat.
        cap=np.array(m)==89
        v=xyz[cap]-loops[-1][0]*[hand,1.,1.]
        v[:,:,2]+=.034
        out[cap,:,3:6]=normalize(v)
    out[:,:,6:8]=[[.15,.15],[.85,.15],[.85,.85]]
    if what==cheek:
        use=np.array(m)==95
        out[use,:,6]=(xyz[use,:,2]+7.3405-2.022)*1000
        out[use,:,7]=(1.244-xyz[use,:,1])*1000
        # Develop the final rolled land over its own arc length. Straight
        # side projection here would fold at the lower tangent.
        collar=sum(len(q) for q in loops[:5])
        mask=use[:,None]&(f>=collar)
        out[mask,6:8]+=.165*(np.array([-111.,2.])-out[mask,6:8])
    else:
        # Develop the profile down each generator. Keep face coordinates
        # at true scale and concentric with the raised window.
        strip=np.zeros((len(p),2))
        strip[:,0]=(p[:,2]+7.3405-13.974)*1000
        start=1
        for n in (5,7,11,17):
            strip[start:start+n,1]=np.linspace(98,-98,n)
            start+=n
        use=np.array(m)==96
        out[use,:,6:8]=strip[f[use]]
        use=np.array(m)==97
        centre=loops[-1][0]
        out[use,:,6]=(xyz[use,:,0]*hand-centre[0])*1000
        out[use,:,7]=(centre[1]-xyz[use,:,1])*1000
    return out,np.array(m,np.int32)

def fit(folder):
    with np.load(folder/'Airframe.npz') as carrier:
        parts=[metal(q,h,carrier) for q in [cheek,aft] for h in [-1,1]]
    return np.concatenate([a for a,b in parts]),np.concatenate([b for a,b in parts])



