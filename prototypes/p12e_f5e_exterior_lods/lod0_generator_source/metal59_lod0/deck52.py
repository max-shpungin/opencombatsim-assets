# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E02 and E03. Local fairing in the installed frame, millimetres.
Keep the wall of the splitter, wing seats, well and aft fixtures as datums.
"""
from hood52 import transfer,shoulder
from cabin50 import *
from cowl50 import match_splice

# Measured cut at the bright rim, clear of the last outboard roll.
nominal=PchipInterpolator([513.6,520.,543.,620.,650.,675.,700.,730.,750.,770.,790.,810.,830.,850.,860.,870.,878.],
        [6040.57,6044.76,6062.3,6119.94,6144.27,6164.97,6186.64,6212.79,6231.01,6249.48,6265.45,6280.16,6294.08,6308.07,6315.56,6324.83,6342.52])
bulk=PchipInterpolator([5880.,6080.,6325.,6370.,6500.,6695.,7000.,7200.,7590.,7980.,8440.,8840.],
                       [45.,45.,47.,52.,69.,69.,69.,69.,50.,32.,10.,0.])
def flare(x):return ease((x-537.)/313.)
def mouth(x,y,d):
    # Reduce the curved fore-and-aft run in plan. Keep the final section
    # of the turn rounded and the interior depth in the existing throat.
    # The lip, backing, web and corresponding return on the divider share
    # the same displacement and its first derivative.
    a=np.minimum(861.,np.maximum(520.,abs(x)))
    mark=nominal(a)
    final=6006.57+.813*(a-513.6+flare(a)*bulk(mark))
    shift=-34.+(final-mark+34.)*ease((a-520.)/55.)
    return shift*shoulder(mark+251.-d,204.,32.)

def haunch(x,y,d):
    # Do not drag the floor of the bay outboard at the wing root.
    # End the deformation on the closed, rigid interior of the wing.
    a=np.abs(x)
    f=bulk(np.clip(d,5880.,8840.))*flare(a)
    floor=1.-(1.-ease((y-1238.)/152.))*ease((d-6580.)/600.)
    return np.sign(x)*f*floor*ease((2040.-y)/175.)*ease((d-5590.)/300.)

breadth=PchipInterpolator([6860.,7250.,7880.,8350.,9080.,9750.,10340.,10940.,11450.,12190.,12450.,12780.,13140.,13465.],
                          [0.,26.,69.,86.,96.,98.,102.,104.,103.,97.,93.,63.,0.,0.])
def back(x,y,d):
    # The whole outer fold translates into the deck. A continuously
    # varying transverse scale avoids a flat spot on the centreline.
    a=np.abs(x)
    peak=np.interp(d,[6860.,8700.,10100.,11500.,12500.,13465.],[265.,228.,185.,150.,139.,128.])
    k=np.clip(a/peak,0.,1.)
    weight=k*(1.5-.5*k*k)*ease((534.-a)/(534.-peak))
    return np.sign(x)*breadth(np.clip(d,6860.,13465.))*weight*ease((y-1780.)/137.)

def cloth(t,m,name):
    # The throat's longitudinal pitch and exposed outer return remain
    # on the aircraft datum. Leave the unwrapped circumferential roll
    # continuous. The mounting faces of the stays are aft of the fade.
    p,sel,d=transfer(t,m,mouth,base)
    if name.startswith('Duct_'):
        ext=sel&(m[:,None]==77)
        t[ext,6]+=.93*d[ext]/4096.
        transfer(t,m,haunch,base,axis=0)
        from root52 import fair
        fair(t,m)
    else:
        ext=sel
        t[ext,6]+=.802*d[ext]/4096.
    return p

def port_return(r,m):
    # At the upper end of the port splitter roll three consecutive rim
    # points are almost collinear. Splitting to the opposite witness from
    # the middle point keeps the entire perimeter and all four attribute
    # tuples, with no sub-micron sliver for the engine to re-tangent.
    i,j=1756,1757
    assert m[i]==m[j]==11
    assert np.array_equal(r[i,[0,2]],r[j,:2])
    def facet(tri):
        p=tri[:,:3]*1000.
        return np.cross(p[1]-p[0],p[2]-p[0])
    assert np.linalg.norm(facet(r[i]))<.01
    a,b,c=r[i].copy()
    d=r[j,2].copy()
    r[i]=[a,b,d]
    r[j]=[b,c,d]
    for k in (i,j):
        face=facet(r[k])
        assert np.linalg.norm(face)>100.
        assert np.min(r[k,:,3:6]@normalize(face))>.8

def dress(folder):
    def get(n):
        with np.load(folder/(n+'.npz')) as f:return f['r'],f['m']
    t,m=get('Airframe')
    old=t[:,:,:3].copy()
    # Airframe includes the upper splice and exposed side of each duct.
    # Keep all hardware on the underside and around the cockpit stationary.
    use=np.isin(m,[9,77])[:,None]
    transfer(t,m,haunch,base,use,axis=0)
    transfer(t,m,back,base,use,axis=0)
    for h,s in [('L',-1),('R',1)]:
        for n in ('Duct_'+h,'Diverter_'+h):
            a,b=get(n)
            src=a[:,:,:3].copy()
            cloth(a,b,n)
            if n.startswith('Duct_'):
                match_splice(old,src,t[:,:,:3],a[:,:,:3],s)
                if h=='L':port_return(a,b)
            from intake54 import split
            split(a,b,base)
            np.savez(folder/(n+'.npz'),r=a,m=b)
    np.savez(folder/'Airframe.npz',r=t,m=m)
