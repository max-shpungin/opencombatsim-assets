# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E02. Recut the two leading-edge extensions at the intake.
Model coordinates in mm. The fixed cuff, stations and moving leaves stay on
the first E04 construction. The crease at the outer end of the short 32 degree
edge is a real intersection of the two generators, not a lighting feature.
"""
from data49 import np, normalize

# Existing inboard, shoulder and outboard sections, measured in the local plane.
knee = 1104.916
neck = 905.
end = 1400.
run = 120.
extra = 80.
tan = np.tan(np.deg2rad(32.))

def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
def front(x,y,d):
    # Open the front of the bleed slot. Apply one offset across both the
    # duct and divider, including the two returns and the inset vanes.
    # The central linear run also preserves the triangular returns at
    # the upper inboard corner. Close the shift ahead of both stays.
    from hood52 import shoulder
    return np.sign(x)*30.*shoulder(6328.-d,326.,14.)

def lower(x,y,d):
    # Bring the lower edge back behind the top at the same half-breadth.
    # Hold the canopy datum at the upper inboard corner. The outer roll
    # has its own twist. Return it smoothly before the fixed wing lap.
    from hood52 import shoulder
    a=np.abs(x)
    high=shoulder(1618.-y,492.,17.)
    body=16.+.056*np.clip(a-548.,0.,390.)
    across=ease((a-770.)/110.)
    turn=across*.082*(1450.-y)
    stop=6300.+217.*ease((a-570.)/300.)
    fade=shoulder(stop-d,159.,28.)
    return (body*high+turn)*fade*ease((a-344.)/136.)

def split(t,m,o):
    from hood52 import transfer
    a,side,dx=transfer(t,m,front,o,axis=0)
    p,used,dd=transfer(t,m,lower,o)
    assert not np.any(side&(p[:,:,2]>6328.))
    assert not np.any(used&(p[:,:,2]>6517.))
    # Change only the two unfolded station charts. Cross-projected web
    # returns, radius trim and the perforated field retain their tuples.
    duct=42 in m
    key,scale=(64.,.93) if duct else (1525.,.802)
    station=key+(p[:,:,2]-6000.)*scale
    chart=(np.abs(t[:,:,6]*4096.-station)<1.e-4)&(m[:,None]==77)
    assert np.all(chart.all(1)==chart.any(1))
    if duct:assert np.array_equal(chart[:,0],m==77)
    before=t[:,:,6:8].copy()
    t[:,:,6][chart&used]+=scale*dd[chart&used]/4096.
    selected=(chart&used).any(1)
    def area(uv):
        z=uv[selected]
        return np.linalg.det(z[:,1:]-z[:,:1])
    ratio=area(t[:,:,6:8])/area(before)
    assert np.min(ratio)>.70 and np.max(ratio)<1.1
    # Fail on a folded face even at the small returns of the inner roll.
    prev=a-a[:,:1]
    change=(used|side).any(1)
    pts=t[:,:,:3]
    normal=normalize(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]))
    start=normalize(np.cross(prev[:,1],prev[:,2]))
    assert np.min((normal[change]*start[change]).sum(1))>.30
    assert np.min((normal[change,None]*t[change,:,3:6]).sum(2))>.20
    return t

def changes(x,d):
    a=np.abs(x)
    u=np.clip((a-neck)/(knee-neck),0.,1.)
    v=np.where(a>=end-.001,0.,np.clip((end-a)/(end-knee),0.,1.))
    start=np.where(a<=knee,6551.792+(np.maximum(870.,a)-knee)*tan,
                   6551.792+(a-knee)*(7980.93-6551.792)/(end-knee))
    # The forward land and nose roll move rigidly in the chord direction.
    # A smooth return inboard protects the root against the thinning throat.
    room=np.interp(a,[neck,knee,1200.,1320.,1400.],[498.,832.,560.,315.,200.])
    f=1.-ease((d-start-29.)/(room-29.))
    w=f*v
    # Preserve the buried mounting tongue and its original station at 6.405 m.
    # Lay the longer edge back from the existing 905 mm course.
    seat=np.clip((a-897.4)/7.60,0.,1.)
    return np.sign(x)*extra*u*w,(run+tan*extra*u)*w*seat

def frame(t,original,moved):
    # Carry artist normals by the change of the one-ring face frame.
    # Existing sharp edges and split normals remain separate.
    n=t[:,:,3:6]
    _,ix=np.unique(np.round(np.c_[original.reshape(-1,3),n.reshape(-1,3)],7),axis=0,return_inverse=True)
    ix=ix.reshape(-1,3)
    def basis(p):
        e=normalize(p[:,[1,2,0]]-p)
        f=normalize(p[:,[2,0,1]]-p)
        fn=normalize(np.cross(e,f))
        angle=np.arccos(np.clip((e*f).sum(2),-1.,1.))
        stack=np.zeros((ix.max()+1,3))
        np.add.at(stack,ix,angle[:,:,None]*fn)
        return normalize(stack)[ix]
    start=basis(original)[moved]
    stop=basis(t[:,:,:3])[moved]
    axis=np.cross(start,stop)
    scale=(start*stop).sum(1,keepdims=True)
    assert scale.min()>.40
    prev=n[moved]
    first=np.cross(axis,prev)
    n[moved]=normalize(prev+first+np.cross(axis,first)/(1.+scale))

def extend(t,m,offset):
    original=t[:,:,:3].copy()
    p=original*1000.+offset
    x,y,d=np.moveaxis(p,2,0)
    dx,dd=changes(x,d)
    moved=np.abs(dd)>.00001
    top=22 if x.mean()<0. else 79
    assert set(m[moved.any(1)])=={16,78,top}
    t[:,:,0][moved]+=dx[moved]*.001
    t[:,:,2][moved]+=dd[moved]*.001
    frame(t,original,moved)
    sheet=moved&np.isin(m,[78,top])[:,None]
    tex=t[:,:,6:8]
    before=tex.copy()
    tex[:,:,0][sheet]+=.85*dd[sheet]/4096.
    tex[:,:,1][sheet]+=1.23*(np.sign(x)*dx)[sheet]/4096.
    def signed(a):return np.linalg.det(a[:,1:]-a[:,:1])
    sel=sheet.any(1)
    ratios=signed(tex[sel])/signed(before[sel])
    assert np.isfinite(ratios).all() and min(ratios)>.24,(min(ratios),max(ratios))
    print('LEX',moved.any(1).sum(),'triangles, area ratios',ratios.min(),ratios.max())
    return t
