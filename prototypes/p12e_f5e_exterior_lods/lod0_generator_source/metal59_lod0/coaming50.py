# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C05. Recessed fixed rail and flush continuation past the canopy."""
from cabin50 import *
from screen50 import rimlines
from perimeter import glass_grid

def lining(folder):
    a=np.load(scratch/'milled/Canopy.npz')  # optical datum before trimming the buried glass flange
    return glass_grid(a['r'][a['m']==21])

def free(t,m):
    p=t[:,:,:3];x,y,d=np.moveaxis(p,-1,0);v=t[:,:,7]*4096
    trim=np.isin(m,[6,7,11,15])&(d.min(1)>5059.9)&(d.max(1)<6475.1)&(y.min(1)>1958.49)
    band=np.isin(m,[9,77])&(v.min(1)>2691.9)&(v.max(1)<2772.1)&(d.min(1)>5059.9)&(d.max(1)<6475.1)
    tail=np.isin(m,[9,77])&(v.min(1)>316.35)&(v.max(1)<326.71)&(d.min(1)>6144.9)&(d.max(1)<7200.1)
    assert [trim.sum(),band.sum(),tail.sum()]==[1459,177,150]
    keep=~(trim|band|tail)
    return t[keep],m[keep]

def line(t,m,g,sign):
    # Shared shoulder edge. Bring the old 18 mm step back under the
    # moving rail. Its return now faces inward, below the compression seal.
    p=t[:,:,:3];x,y,d=np.moveaxis(p,-1,0)
    x=x*sign;u,v=np.moveaxis(t[:,:,6:8]*4096,-1,0)
    wall=(m[:,None]==(9 if sign<0 else 77))&(x>350)
    base=wall&(y>1958.)&(d>5059.9)&(d<7200.1)&(v>326.55)&(v<406.02)&(abs(d-5092.)>.001)&((d<6039)|(y>2010))
    stock=np.unique(p[base|(wall&(abs(d-7200.)<.01)&(abs(v-316.4)<.01))],axis=0)
    stock=stock[stock[:,2].argsort()]
    assert len(stock)==28,(len(stock),stock)
    outside=stock.copy()
    outside[:3]=np.array([[449.44,1960.91,5092.],[449.469,1961.36,5095.24],
                          [449.52,1965.91,5115.8]])*[sign,1,1]
    outside[3:17]=g[:,0]*[sign,1,1]+[8.135*sign,-2.43,0.]
    # Match the fore and aft corners exactly on the raised hood too.
    from heel51 import heel
    outside[16]=heel*[sign,1.,1.]
    outside[17:20,0]=stock[17:20,0]-9.865*sign
    outside[17:20,1]=[2037.813,2037.58,2037.32]
    # The shoulder is now one continuous sheet. Use the former inboard
    # edge as the datum for rejoining the upper and lower charts.
    dorsal=wall&(abs(v-316.4)<.02)&(d>6144.9)&(d<=7200.01)
    root=np.unique(p[dorsal],axis=0)
    root=root[np.argsort(root[:,2])]
    assert len(root)==9 and np.max(abs(stock[19:,2]-root[:,2]))<.01,(stock,root)
    k=1.-ease((root[:,2]-6145.)/1055.)
    outside[19:]=root+k[:,None]*[8.135*sign,2.32,0.]
    # Preserve the pressure bulkhead's two interfaces. Both copies of
    # its upper outline (including the keel of the arch) move together.
    mask=(m[:,None]==10)&(d>6144.9)&(d<6475.1)&(y>2035.05)&(x>=-.0001)
    edge=np.vstack([root[0],np.unique(p[mask],axis=0)])
    edge=edge[edge[:,1].argsort()]
    assert len(edge)==27
    # Carry the small change in beam gently into the spine, including
    # the aft edge where the movable skirt now runs directly into paint.
    source=p.copy()
    a=wall&(v<316.42)&(d>6144.9)&(d<7200.01)&(y>2014.)
    a|=(x>-.001)&(x<=350)&(m[:,None]==(9 if sign<0 else 77))&(v<=316.42)&(y>2014.)&(d>6144.9)&(d<7200.01)
    w=np.clip((x/430.),0.,1.)
    amp=(1.-ease((d-6145.)/1055.))*w**2.7
    amp[abs(v-316.4)<.02]=1.-ease((d[abs(v-316.4)<.02]-6145.)/1055.)
    t[a,0]+=sign*8.135*amp[a]
    t[a,1]+=2.32*amp[a]
    final=[]
    for i,b in enumerate(edge):
        match=(np.abs(source-b)<.001).all(2)
        assert a[match].any(),(i,b)
        pt=t[match&a,:3][0]
        t[match,:3]=pt
        final.append(pt)
    # Fair the short area immediately under the rail. The lower control
    # labels, placards, latches and door land below it remain undisturbed.
    for j,(old,new) in enumerate(zip(stock,outside)):
        same=(np.abs(source-old)<.001).all(2)&wall
        t[same,:3]=new
        # At 7200 the aft chart starts at u=18, the front ends at u=3742.
        # Both sides of the break share a point but not its UV.
        t[same&(v<1330.),6]=fore(new[2])/4096
    for old,new in zip(root,outside[19:]):
        same=(np.abs(source-old)<.001).all(2)
        t[same,:3]=new
    under=wall&(y>1870)&(d>5060.01)&(d<6890)&(v>406.05)&(v<510.)
    t[under,0]-=sign*4.6*ease((y[under]-1870.)/78.)*ease((6880.-d[under])/420.)
    # The stock return borrows the v=459.5 row from the lower side,
    # changing texel pitch by a factor of two within a single triangle.
    # Unwrap that land from its real elevation. Leave the fixed sill,
    # paint transfer islands and the separate upper lap undisturbed.
    on=wall&(v>=405.99)&(v<520.)&(y>1760.)&(d>6040.6)&(d<6760.)
    weight=ease((d-6040.6)/167.)*ease((6760.-d)/105.)*ease((y-1760.)/118.)
    target=369.5+(2034.-y)*.586
    t[on,7]=(v[on]+weight[on]*(target[on]-v[on]))/4096.
    # Preserve a rolled working edge below the compression rubber.
    rail=outside[3:17]
    radius=rail+[-.74*sign,.58,0]
    back=rail+[-11.8*sign,.42,0]
    foot=back+[0,-8.5,0.]
    pieces0=[]
    for z,(f,h) in enumerate([(rail,radius),(radius,foot)]):
        if z==0:
            uu=fore(rail[:,2])
            uv=[np.c_[uu,np.full_like(uu,b)] for b in (406.,403.)]
            pieces0.append(quad(f,h,9 if sign<0 else 77,(.62*sign,1,0),uv=uv))
        else:pieces0.append(quad(f,h,7,(0,1,0) if z==1 else (-sign,0,0)))
    # The return is bonded directly into the inside of the seal. A second
    # folded strip under the rubber would be concealed along the full rail.
    from bows50 import triangle
    pieces0.append(triangle(rail[0],radius[0],foot[0],7,[0.,0.,-1.]))
    return outside,np.array(final),pieces0

def wallnormals(t,m):
    x,y,d=np.moveaxis(t[:,:,:3],-1,0)
    v=t[:,:,7]*4096
    use=np.isin(m,[9,77])&(d.max(1)>4770)&(d.min(1)<7300)&(y.max(1)>1800)&(v.max(1)<820)
    q=t[use]
    q=smooth(q)
    p=q[:,:,:3];x,y,d=np.moveaxis(p,-1,0)
    w=ease((d-4920)/165)*ease((7200.-d)/150)*ease((y-1845)/110.)
    w*=np.clip(1.-ease((y-2140.)/80.),0,1)
    old=t[use,:,3:6]
    t[use,:,3:6]=normalize(old+(q[:,:,3:6]-old)*w[:,:,None])

def shoulder(t,m):
    # A narrow change of section between the windshield foot and deck
    # landing originally shared a single triangle fan at station 4695.
    # Fair the radial normal field over this formed shoulder in the
    # developed cross section. Leave the edge of the glass and sill alone.
    x,y,d=np.moveaxis(t[:,:,:3],-1,0)
    side=np.sign(x)
    height=y+.9*(450.-abs(x))
    v=t[:,:,7]*4096.
    ok=(np.isin(m,[9,77])[:,None]&(v<525.)&(d>4287.51)&(d<5070.)&(y>1760.)&(abs(x)>300.))
    u=d[ok]
    reference=PchipInterpolator([4287.,4405.,4555.,4695.,4848.,4955.,5070.],
                                [1833.,1845.,1868.,1899.,1940.,1967.,2005.])
    delta=height[ok]-reference(u)
    angle=PchipInterpolator([-120.,-65.,-40.,-25.,0.,22.,48.,95.,200.],
                             [1.6,3.,7.,15.,32.,43.,52.,62.,78.])(delta.clip(-120,200))
    # The changing normal to the turn also follows the rising deck.
    # Preserve its measured tangent on the two edges and on the flat.
    a=np.radians(angle)
    dx=side[ok]*np.cos(a)
    dy=np.sin(a)
    pitch=PchipInterpolator([4287.,4420.,4550.,4695.,4800.,4970.,5070.],
                            [.18,.18,.233,.291,.262,.145,.051])(u)
    dz=-pitch*dy-.012
    n=normalize(panel(dx,dy,dz))
    old=t[ok,3:6]
    w=(ease((u-4288.)/174.)*ease((5070.-u)/209.)*
       ease((delta+75.)/42.)*ease((delta*(-1.)+96.)/43.))
    t[ok,3:6]=normalize(old+(n-old)*w[:,None])

def rebuild(folder,t,m):
    g=lining(folder)
    t,m=free(t,m)
    import bows50
    bows50.inside(folder)
    parts=[]
    for s in [-1,1]:
        out,edge,q=line(t,m,g,s)
        parts.extend(q)
        parts.extend(bows50.front(s,out))
        parts.extend(bows50.back(s,out,edge,g))
    t,m=join(t,m,*parts)
    wallnormals(t,m)
    shoulder(t,m)
    return t,m
