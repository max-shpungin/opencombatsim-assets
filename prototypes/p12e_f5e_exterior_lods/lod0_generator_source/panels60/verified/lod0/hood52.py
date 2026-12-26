# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E01. Retain the optical section and installed kick at both lower corners.
The window cut is solved on the curved pane. Translate the entire tangent
and its two returns together. Fade into the fixed deck below the seals.
"""
from cabin50 import *

cutback=36.
crown=6022.
travel=124.
def shoulder(t,width,radius):
    # Unit rise with tangent-ended parabolas and a linear middle.
    q=np.clip(t,0.,width)
    frac=np.minimum(q,width-q)
    r=np.minimum(frac,radius)
    u=(frac-r+r*r/(2*radius))/(width-radius)
    return np.where(q<=width*.5,u,1.-u)

def slide(x,y,d):
    # The fixed D01 crown is already descending at the 6400 mm cut.
    # Bring the top land back inside that cut, clear of the dorsal lights.
    fade=shoulder(6410.-d,225.,25.)
    floor=ease((2138.-y)/91.)*ease((420.-np.abs(x))/63.)
    straight=np.clip((6410.-d)/225.,0.,1.)
    # The last carrying face of the aft stencil reaches station 5535.
    # Preserve it exactly with the film and the rest of the forebody.
    return travel*ease((d-5665.)/220.)*(fade+floor*(straight-fade))*ease((y-1942.)/31.)

def stationary(x,y,d):
    return slide(x,y,d)+2.32*ease((y-2253.)/95.)*ease((d-6175.)/40.)*ease((6500.-d)/110.)

def outer(x,y,d):
    # Leave the triangles under the rolled rail on their loft. Do not
    # drag their lower knots past neighbouring points of the return.
    blend=ease((y-1957.)/53.)*ease((d-5540.)/203.)+1.-ease((d-5540.)/203.)
    return stationary(x,y,d)*blend

def transfer(a,m,func,origin,selection=None,axis=2):
    # Single-coordinate transvection. Bring the original vertex normal
    # through its inverse transpose without disturbing any split normals.
    p=a[:,:,:3]*1000.+origin
    def f(p):return func(*np.moveaxis(p,-1,0))
    delta=f(p)
    # Do not renormalize stored frame vectors for floating-point noise
    # beyond a spline's terminal knot.
    mask=np.abs(delta)>1.e-9
    if selection is not None:mask&=np.broadcast_to(selection,mask.shape)
    if mask.any():
        step=np.eye(3)*.01
        jac=np.stack([(f(p[mask]+i)-f(p[mask]-i))/.02 for i in step],axis=-1)
        assert np.min(1+jac[:,axis])>.1
        n=a[mask,3:6]
        a[mask,3:6]=normalize(n-jac*(n[:,axis]/(1.+jac[:,axis]))[:,None])
        a[mask,axis]+=delta[mask]*.001
    return p,mask,delta

def saddle(a,m):
    # Form a single buried seat for the two original upper straps. Their
    # free length now runs to the longer bow. Leave the lower cross pin,
    # nuts and lifting mechanism at their original physical locations.
    from surface import Surface
    from shape49 import solid
    origin=np.array([0.,1960.,5950.])
    p=a[:,:,:3]*1000.+origin
    roof=Surface(p[-2464:][m[-2464:]==2],(0,2),-1)
    old=[]
    for f in pieces(a):
        v=p[f].reshape(-1,3)
        if min(v[:,1])>2329 and min(v[:,2])>5993. and max(v[:,2])<6250. and max(v[:,1])>2370.:
            old.extend(f)
    assert len(old)==2*44+2*10+2*8+66,len(old)
    hold=np.ones(len(m),bool);hold[old]=False
    extra=[]
    def inner(x,d):
        v=roof.sample(np.array([[x,d]],float))[0,1]
        assert np.isfinite(v)
        return v
    def metal(p,k):
        r,ids=solid((np.asarray(p)-origin)*.001,k)
        extra.append((r,np.array(ids,'i')))
    for s in (-1.,1.):
        # Radius of the transverse seat follows the actual inner lining.
        # The folded seat itself substitutes for the two buried round beads.
        sec=[]
        for x in (186.,229.,270.):
            sec.append([[x*s,inner(x*s,d)+z,d] for d,z in [(6146.,3.2),(6250.,3.2),(6250.,-6.8),(6146.,-6.8)]])
        metal(sec,[7,2,1,2])
        for x in (197.,253.):
            # Keep the machined lower ear, across the cross-shaft. Carry
            # the upper flanges aft to the common shoe behind the reveal.
            sec=[]
            for r in (x,x+8.):
                u=s*r
                sec.append([[u,2357.,6032.],[u,2326.,6061.],
                        [u,inner(u,6228.)-3.,6228.],[u,inner(u,6151.)-3.,6151.]])
            metal(sec,[2,2,2,1])
    return join(a[hold],m[hold],*extra)

def seam(t,m,pick):
    # Two long diagonals across a narrow pressure return straddle the
    # tangent change. Interpose a shared knot so its inside and outside
    # triangulations follow the same curvature as the visible arch.
    p=t[:,:,:3]*1000.+base
    edges=[]
    for i in (2497,2581):
        assert m[i]==7 and pick[i,0]
        u=p[i,:,2]
        edges.append((p[i,u.argmin()],p[i,u.argmax()]))
    add=[]
    for a,b in edges:
        i,j=[np.all(p==v,axis=2) for v in (a,b)]
        both=np.flatnonzero(i.any(1)&j.any(1))
        assert len(both)==2
        for k in both:
            assert pick[k,0] and m[k]==7
            r=t[k].copy()
            h,l=np.argmax(i[k]),np.argmax(j[k])
            q=r[h]+(r[l]-r[h])*((6195.-a[2])/(b[2]-a[2]))
            q[3:6]=normalize(q[None,3:6])[0]
            t[k,l]=q
            r[h]=q
            add.append(r)
    return np.vstack((t,add)),np.r_[m,np.full(len(add),7,m.dtype)],np.vstack([pick,np.ones((len(add),1),bool)])

def install(folder):
    for n in ('Canopy','Airframe','PressureBay','Fittings','SillSeal_L','SillSeal_R'):
        path=folder/(n+'.npz')
        with np.load(path) as data:a,m=data['r'],data['m']
        datum=np.array([0.,1960.,5950.]) if n=='Canopy' else base
        select=None
        if n=='Canopy':
            # The unmodified lift blocks and cylindrical pins locate the
            # hinges. Only the glass, dark perimeter and formed rim move.
            select=((np.arange(len(a))>=len(a)-2464)|np.isin(m,[21,24]))[:,None]
        if n=='Fittings':
            select=np.zeros((len(a),1),bool)
            for f in pieces(a):
                p=a[f,:,:3]*1000.+base
                if len(f) in (12,14,90,104,168) and p[:,:,1].min()>1900. and p[:,:,2].min()>4839. and p[:,:,2].max()<6410.:
                    select[f]=True
            a,m,select=seam(a,m,select)
        fn=slide if n=='Canopy' else (outer if n=='Airframe' else stationary)
        p,mask,delta=transfer(a,m,fn,datum,select)
        if n=='Canopy':
            # The high-density strip along the arch retains physical pitch.
            # Only the long, shallow coaming stretch needs extra fixings.
            def ruler(u):
                d=(u-54.)/1.29+5120.
                return u+1.29*slide(0.,2210.,d)-40.*ease((d-5665.)/220.)
            f=m==22
            a[f,:,6]=ruler(a[f,:,6]*4096.)/4096.
            v=scratch/'hood-lines.npy'
            guides=np.load(v)
            guides[:,:,0]=ruler(guides[:,:,0])
            np.save(v,guides)
            a,m=saddle(a,m)
        if n=='Airframe':
            panel=mask&np.isin(m,[9,77])[:,None]&(a[:,:,7]*4096<520.)
            a[panel,6]+=.56*delta[panel]/4096
            # The lower half of the shell has its own vertical pitch.
            # Continue its shoulder break on the fixed station axis while
            # the visible upper ends follow the arch. A rigid UV shift
            # here would compress a 78 mm strip into just a few texels.
            d=p[:,:,2]+delta
            seam_edge=panel&(p[:,:,1]>2035.)&(p[:,:,1]<2039.)&(
                a[:,:,7]*4096.>350.)&(d>6160.)&(d<6300.)
            # Both hands share these seven coordinates. Least squares
            # matches the pitch on either side of each split diagonal.
            a[seam_edge,7]=np.interp(d[seam_edge],[6179.,6249.,6269.],[384.90,372.53,370.44])/4096.
            blend_band=panel&(p[:,:,1]>1957.)&(p[:,:,1]<1961.)&(d>6060.)&(d<6190.)
            a[blend_band,7]=np.interp(d[blend_band],[6074.,6089.,6159.,6179.],
                                      [451.60,449.02,430.65,427.42])/4096.
        np.savez(path,r=a,m=m)
        print('arch',n,mask.sum())
