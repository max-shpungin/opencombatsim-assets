# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Refine the reduced intake in place using the measured wing, lamp and lip datums.
Distances in millimetres. Port is negative x, up positive y, d increases aft.
"""
from data49 import np,normalize
from scipy.interpolate import CubicSpline,PchipInterpolator
from hood52 import transfer
from cowl50 import ease
origin=np.array([0.,0.,7340.5])
# Hold the 7.2 m butt joint to the front barrel and 10.69 m door frame.
# Carry the intake's fullness over the front spar. The taper and the
# shorter return have different rates. Only the upper part of the carrier
# sheet moves. The structural floor and lower perimeter keep their fit.
flank=CubicSpline(
    [7200,7400,7650,7800,8000,8200,8400,8600,8800,9000,9200,9400,9600,9800,10000,10200,10445,10690],
    [0,13,32,42,47,45,39,28,14,4,-12,-25,-27,-22,-9,8,22,0],
    bc_type='clamped')
def sweep(x,y,d):
    dx=flank(np.clip(d,7200.,10690.))
    side=ease((abs(x)-495.)/199.)*ease((1880.-y)/186.)
    # Behind the wheel opening, hold the entire return through the lower
    # wing intersection. Accommodate the turn inside the closed root.
    root=ease((d-9460.)/235.)*ease((10150.-d)/252.)
    lower=1262.+79.*root
    return np.sign(x)*dx*side*ease((y-lower)/(1370.+2.*root-lower))

# Follow the manufactured rolled edge, with separate rise and blend
# lengths across the round. The lamp tangent is fixed at both ends.
line=PchipInterpolator([535,575,625,675,725,755,800,842,864,877,901,920],
                       [6025,6054,6098,6140,6184,6210,6248,6277,6300,6316,6345,6374])
gain=PchipInterpolator([535,560,600,645,680,730,755,795,825,847,870,888,905,930],
                       [0,0,2,3.8,5,7.6,9.7,11.1,10.6,8.4,4.8,1.4,0,0])
rise=CubicSpline([0,72,147,230,274,333,405,502],
                 [0,.45,1.,1.08,1.,.78,.36,0],bc_type='clamped')
def crown(x,y,d):
    a=np.abs(x)
    l=d-line(a.clip(535.,920.))
    smooth=gain(a.clip(535.,930.))*rise(l.clip(0.,502.))*ease((y-1520.)/68.)
    # The two staggered triangles through the roll need the earlier lift
    # at the larger buttock. Carry this into the accelerating rise aft.
    bridge=np.interp(d,[6300.,6380.,6410.,6500.,6535.,6630.,6680.],
                       [0.,.25,.2,2.1,2.6,.7,0.])
    bridge+=1.55*ease((a-840.)/20.)*ease((d-6320.)/90.)*ease((6520.-d)/90.)
    return np.where(smooth<.05,0.,smooth+bridge*ease((a-660.)/110.)*
                    ease((900.-a)/30.)*ease((y-1550.)/40.))

def roof(t,m):
    # Only the external roof. Preserve the entire inner vault and lip.
    p,mask,dy=transfer(t,m,crown,origin,(m==77)[:,None],axis=1)
    x,y,d=np.moveaxis(p,-1,0)
    rim=(m[:,None]==42)&(y>1550.)&(d<6380.)
    for q in np.unique(p[rim],axis=0):
        assert not np.any(mask&np.all(p==q,axis=2))
    # Match the analytic rising tangent across the metal/rim seam,
    # where the stored normals still described the old reverse slope.
    a=np.abs(x)
    l=d-line(a.clip(535.,920.))
    v=t[:,:,3:6]
    join=((m[:,None]==77)|rim)&(np.abs(l)<3.0)&(y>1590.)&(v[:,:,1]>.65)
    active=(mask|join)&(a>640.)&(a<891.)&(v[:,:,1]>.52)
    w=ease((a-640.)/105.)*ease((891.-a)/24.)*ease((6740.-d)/100.)
    n=v[active]
    grade=np.interp(d[active],[6050.,6220.,6310.,6400.,6500.,6560.,6650.,6730.],
                    [.016,.018,.021,.026,.042,.062,.100,.13])
    delta=w[active]*(-grade*n[:,1]-n[:,2])
    n[:,2]+=delta
    # Hold the tangent along the swept perimeter when setting its grade.
    n[:,0]-=np.sign(x[active])*delta*line(a[active],1)*ease((120.-l[active])/100.)
    v[active]=normalize(n)

# Continue only the buried inboard edge of the upper sheet on its
# existing tangent. Move the station UV by the same metric distance.
cove=CubicSpline([8900.,9055.,9126.,9275.,9424.,9562.,9700.,9745.,9838.,9976.],
                 [0.,1.2,5.2,12.,16.8,16.3,10.8,8.,2.8,0.],bc_type='clamped')
def root_fillet(x,y,d):
    # Roll the last strip of upper skin over the installed well. Match
    # the tangent outboard before the first intact rib. No wall, wheel,
    # door, underside, flap, spar or outboard section is translated.
    return ease((867.-np.abs(x))/177.)*cove(d.clip(8900.,9976.))
def lap(t,m,s):
    k=22 if s<0 else 79
    a=t[:,:,0]*1000.*s
    d=t[:,:,2]*1000.+7340.5
    use=(m[:,None]==k)&(d>8900.)&(d<9900.)&(a<np.where(d<9640.,756.,771.))
    xx=a[use]
    end=np.interp(d[use],[8977.,9055.,9126.,9275.,9424.,9562.,9700.,9745.,9838.],
                  [713.,714.,713.,710.,710.,718.,729.,735.,748.])
    delta=(xx-end)*.001
    assert len(np.unique(d[use].round(1)))==9 and delta.min()>.004
    t[use,0]-=s*delta
    t[use,1]+=s*delta*t[use,3]/t[use,4]
    t[use,7]-=1230.*delta/4096.
    transfer(t,m,root_fillet,origin,(m==k)[:,None],axis=1)

def starboard_support(t,m):
    # Opposite reductions left different fans across the 9.745 m station.
    # Carry the existing port butt line to the right. Keep all eight edge
    # attributes on the starboard island. Insert just the central support
    # at the same station and chart knot as the port skin under the wing.
    from collections import Counter
    port=[5017,5018,5024,14224,14250,14251,14273,14274]
    right=[10127,10128,14462,14482,14483,14484]
    assert np.all(m[right]==77) and np.all(m[port]==9)
    old=t[right]
    patch=t[port,::-1].copy()
    patch[:,:,[0,3,8,11]]*=-1.
    def rim(p):
        edges=Counter((tuple(a),tuple(b)) for tri in p[:,:,:3]
                      for a,b in zip(tri,np.roll(tri,-1,axis=0)))
        assert max(edges.values())==1
        return {e for e in edges if e[::-1] not in edges}
    for row in np.unique(old.reshape(-1,old.shape[-1]),axis=0):
        use=np.linalg.norm(patch[:,:,:3]-row[:3],axis=2)<1.e-6
        assert use.any() and np.abs(patch[use,6:8]-row[6:8]).max()*4096.<.002
        patch[use]=row
    assert rim(old)==rim(patch)
    knot=patch[0,1]
    assert np.linalg.norm(knot[:3]*1000.+origin-[775.,1337.18,10000.])<.02
    assert np.linalg.norm(knot[6:8]*4096.-[1586.,2204.])<.002
    t[right]=patch[:6]
    return np.concatenate([t,patch[6:]]),np.r_[m,np.array([77,77],dtype=m.dtype)]

def form(n,t,m):
    if n=='Airframe':
        t,m=starboard_support(t,m)
        transfer(t,m,sweep,origin,np.isin(m,[9,77])[:,None],axis=0)
    if n.startswith('WingBox_'):
        lap(t,m,-1 if n.endswith('_L') else 1)
    if n.startswith('Duct_'):
        from lip55 import lower
        t,m=lower(n[-1],t,m)
        roof(t,m)
    return t,m
def apply(folder):
    for n in ('Airframe','Duct_L','Duct_R','WingBox_L','WingBox_R'):
        path=folder/(n+'.npz')
        with np.load(path) as src:t,m=form(n,src['r'],src['m'])
        np.savez(path,r=t,m=m)
