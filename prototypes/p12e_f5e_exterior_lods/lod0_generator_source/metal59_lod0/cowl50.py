# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Form the paired intake housings and lap the fixed wing on its unchanged profile."""
from data49 import *
from scipy.interpolate import PchipInterpolator
from surface import Surface

# Station, measured roof of the old outer surface, new shoulder.
# The first solid lip, web, toe and engine are not translated. Extend
# the rise well past the light before easing it into the aft decking.
roof=np.array([[6.,1659,1659],[6.22,1664,1664],[6.30,1678,1675],
 [6.394,1696,1683],[6.525,1747.4,1695.2],[6.693,1806.8,1711],
 [6.862,1862.9,1727],[7.031,1904.3,1743],[7.20,1919.8,1759],
 [7.4,1917,1778],[7.8,1912,1816],[8.2,1907,1853],
 [8.6,1905,1884],[8.97,1901,1899],[9.14,1900,1900],[10,1900,1900]])
settle=PchipInterpolator(roof[:,0],(roof[:,1]-roof[:,2])*.001)
crown=PchipInterpolator(roof[:,0],roof[:,1]*.001)
# In plan use a single broad inflection from the straight entry to the
# waist and another one on the return into the louver frame. These are
# offsets to the released station loft, in millimetres, not a photo trace.
waist=PchipInterpolator([6.,6.91,7.2,7.6,8.,8.4,8.63,8.84,9.2,9.6,9.98,10.26,10.48,10.69,11.],
                        [0.,0.,-4.,-19.,-39.,-54.,-60.,-61.,-47.,-11.,18.,15.,6.,0.,0.])

def ease(v):
    u=np.clip(v,0.,1.)
    return u*u*(3-2*u)

def section(p):
    x,y,d=np.moveaxis(p,-1,0)
    w=np.abs(x)
    d=d+7.3405
    ref=d.clip(6.,9.14)
    # Scale the height above the straight side. Carry the lower shoulder
    # into the spine's foot but keep the actual sill and backbone fixed.
    u=(y-1.436)/(crown(ref)-1.436)
    u=np.maximum(u,0.)
    f=np.minimum(u,1.)+np.minimum(np.maximum(u-1.,0.),.05)*.37
    land=ease((w-.322)/.159)*ease((2.033-y)/.123)
    fall=settle(ref)*f*land
    # The skin below the wing is the datum for the doors and brake bay.
    # End the shear within the foil, clear of the lower exposed surface.
    shape=ease((w-.366)/.325)*ease((1.996-y)/.166)
    offset=waist(d.clip(6.,10.69))*.001*shape*ease((y-1.256)/.132)
    return np.stack([x+np.sign(x)*offset,y-fall,d-7.3405],axis=-1)

def loft(t):
    p=t[:,:,:3];v=t[:,:,3:6]
    use=(p[:,:,2]>6.219-7.3405)&(p[:,:,2]<10.69001-7.3405)&(np.abs(p[:,:,0])>.321)&(p[:,:,1]>1.255)&(p[:,:,1]<2.034)
    x=p[use].copy()
    # Inverse transpose of this deformation field preserves the rolled
    # corners and separate hard lands under a grazing light.
    h=1.e-5
    J=np.stack([(section(x+a*h)-section(x-a*h))/(2*h) for a in np.eye(3)],axis=1)
    assert np.linalg.det(J).min()>.29
    v[use]=normalize(np.linalg.solve(J,v[use,...,None])[:,:,0])
    p[use]=section(x)

def match_splice(a,b,frame,duct,sign):
    # The duct terminates in subdivisions of the *linear* receiving ring.
    # Re-interpolate those fractions on the new chord, otherwise even
    # a smooth analytic deformation leaves fine slits at the T junctions.
    i=(abs(a[:,:,2]+.1405)<1.e-6)&(a[:,:,0]*sign>.49)
    j=(abs(b[:,:,2]+.1405)<1.e-6)&(b[:,:,0]*sign>.49)
    nodes,index=np.unique(a[i],axis=0,return_index=True)
    sort=nodes[:,1].argsort()
    old=nodes[sort]
    new=frame[i][index[sort]]
    y=b[j,1]
    a0=np.clip(np.searchsorted(old[:,1],y)-1,0,len(old)-2)
    f=((y-old[a0,1])/(old[a0+1,1]-old[a0,1]))[:,None]
    # At the flat top/bottom the inboard end can be a sliver beyond
    # the receiving edge. Constrain only actual shared knots.
    near=np.linalg.norm(old[a0]*(1-f)+old[a0+1]*f-b[j],axis=1)<.00001
    changed=duct[j]
    changed[near]=new[a0[near]]*(1-f[near])+new[a0[near]+1]*f[near]
    duct[j]=changed
    assert near.sum()>=14

def scarf(t,m,sign):
    # Continue the exact upper sheet at the inboard boundary. None of the
    # old triangles move. The old normals determine the camber extension.
    k=22 if sign<0 else 79
    rows=t[m==k].reshape(-1,12)
    _,idx=np.unique(rows[:,:3],axis=0,return_index=True)
    e=rows[idx]
    d=e[:,2]+7.3405
    use=(d>7.22)&(d<9.735)&(abs(e[:,0])<.850)
    edge=e[use]
    edge=edge[np.argsort(edge[:,2])]
    d=edge[:,2]+7.3405
    assert np.diff(d).min()>.04 and np.diff(d).max()<.19,(d,)
    assert np.max(abs(edge[:,7]*4096-52-(abs(edge[:,0])-.7)*1230))<.005
    inset=(np.maximum(0.,-waist(d))+.005)*.001
    inset[1:-1]+=.009
    inset[[0,-1]]=0.
    inner=edge.copy()
    inner[:,0]-=sign*inset
    inner[:,1]+=sign*inset*edge[:,3]/edge[:,4]
    inner[:,7]-=1230*inset/4096.
    tris=[]
    for i in range(len(edge)-1):
        if i>0:tris.append([edge[i],inner[i],edge[i+1]])
        if i<len(edge)-2:tris.append([edge[i+1],inner[i],inner[i+1]])
    patch=np.array(tris)[:,::sign]
    p=patch[:,:,:3]
    assert np.all(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])[:,1]>0)
    return np.vstack((t,patch)),np.r_[m,np.full(len(patch),k,np.int32)]

def cutback(t,m,wing,sign):
    # The old well plane (1388 mm) is higher than the skin at the aft
    # edge. Continue the original side sheet down along its local tangent,
    # under the upper skin by 3 mm. Keep the outside of the aperture,
    # the wing profile and every moving land in their original positions.
    p=t[:,:,:3];d=p[:,:,2]+7.3405
    use=(p[:,:,0]*sign>.68)&(np.abs(p[:,:,1]-1.388)<.000002)&(d>9.25)&(d<9.746)
    q=t[use]
    assert len(np.unique(q[:,:3],axis=0))==3
    top=Surface(wing,(0,2),1)
    aim=top.sample(q[:,[0,2]])[:,1]-.00325
    assert np.all(np.isfinite(aim)),q[:,:3]
    dy=np.minimum(aim-q[:,1],0.)
    q[:,1]+=dy
    q[:,0]+=sign*dy*.108
    q[:,7]-=dy*460./4096
    t[use]=q
    print('Aft lip',np.unique((q[:,1]*1000.).round(3)))

def fit(folder):
    def get(n):
        with np.load(folder/(n+'.npz')) as f:return f['r'],f['m']
    def put(n,r,m):np.savez(folder/(n+'.npz'),r=r,m=m)
    f,m=get('Airframe')
    from stations50 import redo,reduce_ring
    f,m=redo(f,m)
    old=f[:,:,:3].copy()
    loft(f)
    for side,sign in [('L',-1),('R',1)]:
        name='WingBox_'+side
        wing,wm=scarf(*get(name),sign)
        put(name,wing,wm)
        cutback(f,m,wing[wm==(22 if sign<0 else 79)],sign)
        for prefix in ('Duct_','Diverter_'):
            n=prefix+side;t,a=get(n)
            if prefix=='Duct_':t,a=reduce_ring(t,a,side)
            oldduct=t[:,:,:3].copy()
            loft(t)
            if prefix=='Duct_':match_splice(old,oldduct,f[:,:,:3],t[:,:,:3],sign)
            if prefix=='Duct_':duct,md=t,a
            else:
                from blend50 import union
                union(f,m,duct,md,t,sign,oldduct)
                put('Duct_'+side,duct,md)
                put(n,t,a)
    put('Airframe',f,m)
