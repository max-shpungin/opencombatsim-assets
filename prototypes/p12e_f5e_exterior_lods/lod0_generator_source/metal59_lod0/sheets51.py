# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D01. Sheet boundaries fitted to the final barrel, both hands.
Use the actual wing to place the joint below the round service port.
No transverse step in the skin beside the light or above the root.
"""
from data49 import *
from rootband49 import top_edge
from scipy.interpolate import PchipInterpolator

front,back=1606.,1937.
def station(u):
    return 7200.+(np.asarray(u)-18.)/.56

def tube(reg):
    p=reg.p
    hand='R' if p.rh else 'L'
    with np.load(scratch/'formed'/('WingBox_'+hand+'.npz')) as f:
        lift=f['r'][np.isin(f['m'],[22,79]),:,:3]+[0,0,7.3405]
    grid=np.linspace(290.,1872.,321)
    height=top_edge(lift,station(grid)/1000.)*1000.
    assert height.min()>1325 and height.max()<1440
    wing=reg.wing=PchipInterpolator(grid,height)
    # Two visible fields meet under the lip of the door bank. Extend the
    # wing datum on the last 116 mm of skin, beyond its trailing edge.
    u=np.r_[np.arange(front,1872.,4.),1872.,back]
    y=wing(np.minimum(u,1872.))+8.5-.093*np.maximum(0,u-1872.)/.56
    pts=p.skin.side(np.c_[y,station(u)],([1570,2110],[1961,2250]))
    assert abs(pts[:,0]-u).max()<.003
    bottom=reg.bottom=PchipInterpolator(u,pts[:,1])
    # The only two through-cuts over the continuous front sheet. The
    # forward lap ends on the underside, the second runs into the root.
    for u,high,w in [(305.,1836.,1.03),(1390.,1816.,.99)]:
        # The seam gets lost in the shoulder bend. Fade the section
        # depth and lacquer response together before the top of the fold.
        zone=np.s_[:,int(high)-5:int(high)+38,int(u)-6:int(u)+7]
        blank=p.fields[zone].copy()
        reg.trip('inlet wrap' if u<500 else 'wing wrap',[(u,high),(u,2370.)],width=w)
        t=np.clip((np.arange(blank.shape[1])-5.)/28.,0.,1.)
        p.fields[zone]=blank+(p.fields[zone]-blank)*(t*t*(3.-2.*t))[None,:,None]
    # Dedicated, low perimeter. Do not join the access lids aft of the
    # movable leaves to an artificial longitudinal seam.
    q=[[front,1822.],*map(list,pts),[back,2327.]]
    reg.trip('service front and foot',q[:-1],width=1.19)
    reg.trip('auxiliary forward surround',[(back,1822.),(back,2327.)],width=1.17)
    reg.trip('auxiliary rear surround',[(2231.,1822.),(2231.,2327.)],width=1.16)
    reg.trip('service top land',[(front,1822.),(2231.,1822.)],width=.77)
    p.audit.append(dict(part='service lower border',coordinates=pts.tolist(),
                         clearance_mm=8.5,station_end_mm=station(1872.)))
    return (back,2327.)

def access(p,label):
    # The IHQ hatches are not a copy of the mechanism on the museum jet.
    # Independent rounded lids, two screw pitches and a separate latch.
    # Retain the actual tangent-plane nacelle and pivot seats from P-12d.
    from coat49 import panel
    saved=p.a
    if not p.rh and label=='upper nacelle access':
        path=[(2789.,2078.),(2794.,2073.),(2882.,2073.),(2887.,2078.),
              (2887.,2106.),(2883.,2113.),(2799.,2160.),(2792.,2159.),(2789.,2154.)]
        bolts=[(2797.,2082.),(2797.,2111.),(2797.,2146.),(2877.,2105.)]
        p.a=.91
        p.fill(path,-3,17,7,1)
        p.line(path+path[:1],0,w=1.16)
        inner=panel(2856.,2091.,42.,13.,4.)
        p.fill(inner,-48,21,-10)
        p.line(inner+inner[:1],0,w=1.19)
        p.fill(panel(2861.,2091.,27.,8.,2.),-3,-13,4)
    else:
        # At the starboard maintenance bank retain the smaller lower
        # inspection square and a short third lid on its own land.
        if p.rh:
            item={'engine inspection':(2357.,1937.,126.,131.,5,5),
                  'oil service':(2628.,1915.,159.,142.,6,6),
                  'upper nacelle access':(2930.,1908.,129.,124.,5,5),
                  'right lower check':(2445.,2153.,83.,117.,3,5)}
        else:
            item={'engine inspection':(2496.,1945.,149.,134.,6,6),
                  'oil service':(2935.,1918.,132.,129.,5,6),
                  'electrical access':(2296.,2128.,96.,345.,4,11)}
        x,y,w,h,n,m=item[label]
        p.a=1.04
        path=panel(x,y,w,h,11.)
        a,b=w*.5-10.,h*.5-11.
        bolts=[(u,y+j*b) for j in (-1,1) for u in np.linspace(x-a,x+a,n)]
        bolts+=[(x+i*a,v) for i in (-1,1) for v in np.linspace(y-b,y+b,m)[1:-1]]
        p.fill(path,-2.7 if label!='engine inspection' else 1.7,11,7,1)
        p.line(path+path[:1],0,w=1.12)
    for x,y in bolts:
        assert p.skin.find(x,y)[1]>-.001
        p.head(x,y,2.68,True)
    p.audit.append(dict(part=label,perimeter=path,heads=bolts))
    p.a=saved
