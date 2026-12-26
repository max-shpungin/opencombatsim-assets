# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fasteners over the wing root, projected from the finished upper profile.
The two lower courses follow the crown of the wing rather than a UV row.
"""
from data49 import *
def top_edge(upper,stations):
    # At a given station take the highest point of the inner upper skin.
    # Work in aircraft coordinates, so both sides can be verified again
    # from the exported index and position accessors.
    use=(np.abs(upper[:,:,0]).min(1)<.96)
    q=upper[use]
    a=q.reshape(-1,3)
    b=q[:,[1,2,0]].reshape(-1,3)
    def height(d):
        keep=(a[:,2]>=d)!=(b[:,2]>=d)
        x=a[keep];y=b[keep]
        p=x+(y-x)*((d-x[:,2])/(y[:,2]-x[:,2]))[:,None]
        return p[:,1].max()
    return np.array([height(d) for d in stations])
def reinforce(p):
    from sheets51 import front,back,station
    from scipy.interpolate import PchipInterpolator
    wing,foot=p.reg.wing,p.reg.bottom
    audit=p.audit
    allpoints=[]
    def fix(x,y,r,slot=False,guard=4):
        i,j=int(x),int(y)
        if np.max(p.cut[j-guard:j+guard+1,i-guard:i+guard+1])>.065:return False
        if p.skin.find(x,y)[1]<-.001:return False
        p.head(x,y,r,slot)
        allpoints.append([x,y])
        return True
    def around(x,v0,v1,pitch,r,slot=False):
        # Integrate along the actual curved sheet. No skipped pitch
        # where the retired seam crossed the visible shoulder.
        v=np.linspace(v0,v1,161)
        xyz=np.array([p.reg.point(x,q) for q in v])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xyz,axis=0),axis=1))]
        run=np.linspace(0.,arc[-1],round(arc[-1]/pitch)+1)
        w=np.interp(run,arc,v)
        marks=[[x,q] for q in w if fix(x,q,r,slot)]
        return dict(u=x,pitch_mm=pitch,heads=marks,requested=len(w),r=r,slotted=slot)
    # At the port and the auxiliary doors the majority of the hardware
    # is removable. Each perimeter carries a visible, independent row.
    rows=[]
    for x,a,b,pitch,r,slotted in [
        (front-8,1833.,float(foot(front))-24.,26.,1.77,False),
        (front+8,1833.,float(foot(front))-10.,37.,2.65,True),
        (back-8,1833.,float(foot(back))-10.,39.,2.65,True),
        (back+8,1833.,2316.,35.,2.14,True),
        (2222.,1833.,2316.,35.,2.24,True),
        (2239.,1833.,2312.,36.,1.84,False),
        (1703.,1844.,float(foot(1703.))-31.,41.,1.72,False),
        (1843.,1844.,float(foot(1843.))-31.,41.,1.72,False)]:
        rows.append(around(x,a,b,pitch,r,slotted))
    audit.append(dict(part='service upright courses',columns=rows))
    for tag,lo,hi,level,spacing,r,slot in [
        ('service threshold',front+27.,back-27.,lambda x:foot(x)-10.,19.3,2.33,True),
        ('auxiliary threshold',back+25.,2210.,lambda x:2314.,28.,2.66,True),
        ('low aft lap',2258.,2748.,lambda x:2318.,17.,1.74,False),
        ('bank header',front+26.,2220.,lambda x:1831.,20.,1.66,False)]:
        x=np.linspace(lo,hi,round((hi-lo)/spacing)+1)
        marks=[[u,level(u)] for u in x if fix(u,level(u),r,slot)]
        audit.append(dict(part=tag,heads=marks))
    # Two tracks above the wing, both registered in physical elevation.
    # Stop on the forward sheet. The service lid has its own boundary.
    for k,(gap,a,b,r) in enumerate([(27.,313.,1583.,1.87),(52.,321.,1577.,1.76)]):
        x=np.linspace(a,b,round((b-a)/14.65)+1)
        path=p.skin.side(np.c_[wing(x)+gap,station(x)],([270,2010],[1670,2230]))
        marks=[q.tolist() for q in path if fix(*q,r)]
        assert len(marks)>.9*len(x)
        audit.append(dict(part='wing-root strip '+str(k+1),clearance_mm=gap,
                          perimeter=path.tolist(),heads=marks))
    # Two pairs straddle actual transverse seams. Elsewhere paired or
    # single rows have uncut metal between their countersinks.
    columns=[]
    for x in (297.,313.,401.,489.,577.,665.,753.,765.,849.,937.,1025.,
              1113.,1125.,1201.,1290.,1382.,1398.,1486.,1499.):
        end=p.skin.side([[float(wing(x)+77.),station(x)]],([260,1930],[1660,2200]))[0,1]
        size=1.91 if x in (313.,753.,1113.,1382.,1398.,1486.) else 1.73
        row=around(x,1864.,end,25.4,size)
        assert len(row['heads'])==row['requested'],row
        columns.append(row)
    audit.append(dict(part='wing-root frames',columns=columns))
    # Short-pitch crown doublers. Match the high curvature of the
    # intake independently of the longitudinal spine cover above it.
    tracks=[]
    for b,delta,r,end in [(1839.,0.,1.53,1587.),(1851.,7.,1.55,1581.),(1824.,3.,1.47,1278.)]:
        marks=[]
        for x in np.arange(313.+delta,end,13.6):
            y=b+np.interp(x,[313.,745.,1240.,1598.],[8.,-.5,-6.,-10.])
            if fix(x,y,r):marks.append([x,y])
        tracks.append(marks)
    audit.append(dict(part='shoulder doubler',rows=tracks))
    # Handling is concentrated at removable edges, occasional local
    # streaks softer than the countersink. Keep the forebody random
    # sequence independent of these newly fitted rows.
    rng=np.random.default_rng(8617+int(p.rh))
    for x,y in allpoints:
        heavy=abs(x-front)<10 or abs(x-back)<10 or 2230<x<2250
        chance=.23 if heavy else .054
        if rng.random()<chance:
            p.streak(x-1.,y+.5,rng.uniform(6,24),rng.uniform(.84,1.9),
                     rng.uniform(-.12,.18),rng.uniform(.13,.48) if heavy else rng.uniform(.09,.28))
    print('Wing root',len(allpoints),'fasteners',len(columns),'complete courses')
