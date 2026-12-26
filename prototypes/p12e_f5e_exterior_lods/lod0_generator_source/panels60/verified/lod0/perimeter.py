# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Moving hood. A swept closed section follows both coamings, both rails
and the two arches. Millimetres in the installed frame, glTF axes.
The original optical surface is the loft datum. Never move the hinge.
"""
from scan49 import *
from math import sin,cos,pi
def glass_grid(t):
    v,f=uniquep(t[:,:,:3]);v=v*1000+[0,1960,5950]
    band=np.isclose(v[:,2],5120.,atol=.001,rtol=0)
    seen=band.copy();grid=[]
    while band.any():
        r=v[band & (v[:,0]>-.001)]
        assert len(r)==27
        grid.append(r[r[:,1].argsort()])
        near=f[band[f].any(1)].ravel()
        band[near]=True
        band&=~seen
        seen|=band
    g=np.array(grid)
    assert g.shape==(14,27,3)
    g[:,-1,0]=0.
    # Correct the two shortened, buried corners to the actual back wall.
    g[-1,:2,2]=6040.57,6041.49
    g[-1,2,2]=6046.37
    g[-1,3:,2]+=.6
    return g

def hood(ob,t,m):
    # Retain the pane, its laminated edge, link and mirror hardware. Remove
    # the old stepped rail, hoop, interrupted shoes, redundant gaskets and
    # their stud geometry. Flush heads belong to the developed metal now.
    g=glass_grid(t[m==21])
    keep=np.ones(len(t),bool)
    for i in pieces(t):
        if (len(i)>140 and m[i[0]]!=21) or 84 in m[i] or 86 in m[i]:keep[i]=False
    # Narrow circular cover fasteners on the high part of the skirt.
    for i in pieces(t):
        if len(i)==24 and set(m[i])=={4,7}:keep[i]=False
        if len(i)==4 and set(m[i]) in ({2},{7}):keep[i]=False
    t=t[keep];m=m[keep]
    # At the upper ends of the lift brackets, four short internal straps
    # followed the old shoulder. Seat them below the preserved pane and
    # inside the new arch. Both pivot blocks and links stay on datum.
    straps=0
    for i in pieces(t):
        p=t[i,:,:3]+[0,1.96,5.95]
        if (set(m[i])=={2} and p[:,:,2].min()>6.12 and p[:,:,2].max()<6.25
              and p[:,:,1].min()>2.37 and abs(p[:,:,0]).max()<.27):
            t[i,:,1]-=.0064
            straps+=1
    assert straps==4
    # Unwrap each half of the shell. The pair (station, hoop index)
    # controls each side of the strip independently. End sections turn
    # into the rail with a radius, leaving the optical rim unbroken.
    def evalp(d,j,h):
        i=min(25,int(j));a=g[:,i]+(g[:,i+1]-g[:,i])*(j-i)
        q=np.array([np.interp(d,a[:,2],a[:,k]) for k in (0,1)]+[d])
        phi=j*pi/52
        return q+h*np.array([cos(phi),sin(phi),0.])
    def back(j):return np.interp(j,np.arange(27),g[-1,:,2])
    lines=[]
    for j in range(26,1,-1):
        lines.append((5120.055,j,5162,j+2.2*(26-j)/24))
    lines.extend([(5120.055,1,5162.7,3.26),(5120.10,.67,5165,2.83),
                  (5120.3,.41,5169,2.48),(5121.2,.236,5175,2.23),
                  (5123.1,.11,5184,2.04),(5126,.04,5196,1.95),
                  (5130.5,.012,5213,1.90),(5138,.006,5238,1.89)])
    for d,b in [(5160,5265) ,(5258,5318),(5356,5392),(5452.27,5460),(5535.3,5520),
                (5606.1,5577),(5663.7,5630),(5717.2,5681),(5769.5,5733),
                (5823.6,5784),(5882.5,5827),(5955.1,5859),(5994,5872.5)]:
        lines.append((d,.006,b,1.89))
    lines.extend([(6017,.006,5884,1.94),(6024,.009,5894,2.035),
                  (6030.8,.026,5904,2.20),(6035,.073,5913,2.45),
                  (6038,.19,5919.5,2.80),(6039.4,.51,5923,3.22)])
    # D03. In the closed pose the centre of the exposed glass border
    # must be aft of both starts. Solve on the rolled edge rather than
    # on the concealed end of the optical surface.
    # Carry the exposed window around its corners, within the structural hoop.
    # Solve before the rigid aft relocation on the installed pressure surfaces.
    from hood52 import cutback,crown
    lines=[(d,j,b+cutback*min(1.,max(0.,(b-5520.)/308.)),l) for d,j,b,l in lines]
    def reveal(b,j):
        u=(j-1)/25.
        l=j+2.71*(1.-u)
        d=back(j)-.68
        stretch=np.hypot(b-d,26*(l-j))
        f=1.-3.4/stretch
        wing=max(0.,1.-j/4.)**2
        return evalp(d+(b-d)*f,j+(l-j)*f,5.43+1.29*wing)
    x,_,z=reveal(5924.+cutback,1)
    radius=(x*x+(crown-z)**2)/(2*(crown-z))
    for j in range(1,27):
        window=5924.+cutback
        for k in range(8):
            x,_,d=reveal(window,j)
            step=crown-radius+np.sqrt(radius**2-x**2)-d
            window+=step
        assert abs(step)<1.e-6
        lines.append((back(j)-.68,j,window,j+2.71*(1-(j-1)/25)))
    from shape49 import plain
    ring=[];uv=[]
    for d,j,b,l in lines:
        # The gasket bears on the unmodified pressure bow, isolated from
        # the rigid turned edge. End its outer flank in a short rolled lip.
        # Keep the width of the painted metal independent of the reveal.
        wing=max(0.,1.-j/4.)**2
        stretch=np.hypot(b-d,26*(l-j))
        def row(f,h):
            u=d+(b-d)*f;q=j+(l-j)*f
            return evalp(u,q,h),np.array([54+1.29*(u-5120),1486-22.4*q])
        seq=[row(0,-7.7-8*wing),row(0,1.85+2.2*wing),
             row(1.58/stretch,4.1+2.9*wing),row(2.86/stretch,5.85+2.5*wing),
             row(1-5.4/stretch,6.04+1.31*wing),row(1-3.4/stretch,5.43+1.29*wing),
             row(1,1.25),row(1,-9.5-7.4*min(1.,2*wing))]
        r,u=map(np.array,zip(*seq))
        # At the sill turn the horizontal flange just above the painted
        # fixed lip. Recess the gasket below its witness edge.
        r[:2,1]+=.42*wing
        if d>6000:
            r[0,2]-=min(1.,(d-6000)/32.)*17.5
        elif d<5140:
            r[0,2]+=min(1.,(5140-d)/12.)*3.9
        ring.append(r);uv.append(u)
    R=np.array(ring);U=np.array(uv)
    from heel51 import hidden,skirt
    t,m=hidden(t,m,g)
    skirt(R,U)
    # Complete the other hand. Share the two crown sections exactly.
    R[[0,-1],:,0]=0
    R=np.concatenate([R,R[-2:0:-1]*[-1,1,1]])
    U=np.concatenate([U,U[-2:0:-1]])
    xyz=[];coords=[];shades=[];idx=[]
    for i in range(len(R)):
        b=(i+1)%len(R)
        for k,mat in enumerate([7,7,22,22,22,7,7,2]):
            c=(k+1)%len(R[i])
            # The opposed side is wound the other way. Keep the same
            # physical panel diagonal on each half of the adjusted hoop,
            # including both rolls, for submillimetre trim registration.
            pairs=(((i,k),(i,c),(b,c)),((b,c),(b,k),(i,k)))
            if len(lines)-1<=i<len(R)-33:
                pairs=(((i,k),(i,c),(b,k)),((b,c),(b,k),(i,c)))
            for a in pairs:
                xyz.append([R[f,v] for f,v in a]);coords.append([U[f,v] for f,v in a])
                idx.append(k);shades.append(mat)
    x=np.array(xyz)*.001-[0,1.96,5.95];tex=np.array(coords)/4096
    if (np.cross(x[:,0],x[:,1])*x[:,2]).sum()<0:x=x[:,::-1];tex=tex[:,::-1]
    r=plain(x);ids=np.array(shades,'i');band=np.array(idx)
    r[ids==22,:,6:8]=tex[ids==22]
    # Angle-weighted normals along each independent lip. Keep the breaks
    # between painted lands and the compressed seal sharp.
    for k in range(8):
        pick=band==k
        p,f=uniquep(r[pick,:,:3])
        v=np.zeros_like(p)
        np.add.at(v,f,r[pick,:,3:6])
        r[pick,:,3:6]=normalize(v)[f]
    # Store the developed screw courses for the paint maker.
    guides=np.array([U[:len(lines),3],U[:len(lines),4]])
    np.save(scratch/'hood-lines.npy',guides)
    print('Moving rim',len(r),'hood',len(t)+len(r))
    return np.vstack([t,r]),np.r_[m,ids]

def corner(sign):
    # A short compressed block on the stationary coaming, inside the
    # radius of the rolled return. The glazing sets the inboard limit.
    # Leave a slight crush against the elastomer at closure.
    from shape49 import solid
    sections=[]
    for z,d,x in [(2037.2,6007,441.2),(2039.7,6012,441.4),
                  (2040.6,6021,441.1),(2042.,6027,440.6),
                  (2044.8,6032,440.),(2049.,6036.2,439.6),
                  (2055.,6038.9,439.1),(2062.,6040.4,438.7)]:
        sections.append([[sign*a*.001,z*.001,b*.001-7.3405] for a,b in
                        [(x-1.16,d-2.25),(x+.13,d-.54),(x+.13,6045.5),(x-1.16,6045.5)]])
    return solid(sections,[7,7,7,7])
