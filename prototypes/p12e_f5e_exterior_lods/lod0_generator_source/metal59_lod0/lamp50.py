# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C09. A conforming intake pad on each actual duct and a rigid optical assembly."""
from cabin50 import *
from surface import Surface

def wall(t,m,sign):
    use=(m==77)&(sign*t[:,:,0].mean(1)>700.)
    duct=Surface(t[use],(1,2),sign)
    def sample(y,d):
        p=duct.sample(np.column_stack([y,d]))[:,0]
        assert np.isfinite(p).all()
        return sign*p
    return sample

def axis(d):return 868.-.035*(d-6837.)

def fit(folder):
    # Keep the ball, both seal rings, cup and lens rigid relative to one
    # another. Use the long cheek's tangent. Tuck both tips through the
    # final duct, without pushing the outer lens below the rubber rings.
    t,m=read(folder,'Fittings')
    # Project optical UVs in the unswung local axes so the pixel
    # coordinates themselves are invariant to the installation angle.
    with np.load(folder/'Fittings.npz') as raw:
        p=raw['r'][:,:,:3]
        np.savez(scratch/'optical-space.npz',**{str(k):p[m==k] for k in (44,45,46,47)})
    sets=pieces(t)
    for side,sign in [('L',-1),('R',1)]:
        face=wall(*read(folder,'Duct_'+side),sign)
        pieces1=[i for i in sets if sign*t[i,:,0].mean()>850. and abs(t[i,:,2].mean()-6910.)<250. and abs(t[i,:,1].mean()-1472.)<55.]
        shell,lens,pad=sorted(pieces1,key=lambda x:-len(x))
        assert [len(shell),len(lens),len(pad)]==[684,336,60]
        assert set(m[shell])=={7,44,45} and set(m[lens])=={46 if sign<0 else 47}
        k=np.r_[shell,lens]
        # Fit the shared tangent across the cap and shoulder.
        d=np.linspace(6747.08,7071.8,129)
        traverse=np.linspace(6767.,6944.,42)
        span=np.zeros_like(traverse)+1472.
        slope=np.mean(face(span+21.,traverse)-face(span-21.,traverse))/42.
        angle=np.arctan(slope)
        c,s=np.cos(angle),np.sin(angle)*sign
        A=np.array([[c,-s,0],[s,c,0],[0.,0.,1.]])
        delta=np.max(axis(d)-face(np.full_like(d,1472.),d))+.75
        about=np.array([sign*868.,1472.,6837.])
        t[k,:,:3]=(t[k,:,:3]-about)@A+about-[delta*sign,0,0]
        t[k,:,3:6]=t[k,:,3:6]@A
        # The dry dark elastomer foot is an independent compressed part.
        # Place its inboard and outboard lands from the sampled duct face.
        q=t[pad]
        u,v,d=np.moveaxis(q[:,:,:3].reshape(-1,3),-1,0)
        q[:,:,0]=(sign*(face(v,d)+1.17*(sign*u-axis(d)+.82))).reshape(-1,3)
        t[pad]=smooth(q)
        print('Nav',side,'tangent deg',round(float(np.degrees(angle)),4),'inset',round(float(delta),3))
    save(folder,'Fittings',t,m)
