# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Secondary riveted courses. No extra panel lines between structural frames."""
import numpy as np

def rows(p):
    # A15, A20, A22. Rivet-only runs, including the parallel band above
    # the wing. Let the access panels and the louver frame interrupt it.
    locations=[]
    def one(u,v,r):
        u,v=float(u),float(v)
        # Keep clear of the countersinks of the panels, hatches, and
        # neighboring courses, including the narrow transverse lap.
        x=int(u);y=int(v)
        if 1645.<v<1680. and u<3550.:return
        if np.max(p.cut[y-6:y+7,x-6:x+7])>.065:return
        p.head(u,v,r)
        locations.append([u,v])
    from rootband49 import reinforce
    reinforce(p)
    # No dotted trace at the deleted longitudinal runs. Where the metal
    # changes curvature behind the spine, the lower rows end separately.
    for u,a,b,pitch,scale in (
            (227,1683,1822,18.,1.51),(407,1679,1816,17.6,1.55),
            (570,1683,1818,17.4,1.52),(581,1683,1818,17.4,1.48),
            (758,1679,1810,16.5,1.59),(937,1681,1806,17.2,1.54),
            (1110,1679,1804,17.2,1.59),(1278,1678,1799,17.4,1.51),
            (1455,1680,1792,16.8,1.49),(1466,1680,1792,16.8,1.53),
            (1629,1680,1798,17.,1.55),(1812,1680,1805,17.,1.55),
            (2091,1685,1804,17.5,1.63),(2364,1682,1787,17.2,1.65),
            (2376,1682,1787,17.2,1.62),(2724,1685,1798,16.,1.58),
            (2923,1685,1789,18.,1.63),(3023,1879,1969,12.,1.89),
            (3128,1994,2321,18.,1.63),(3140,1994,2321,18.,1.61),
            (3469,1683,2324,16.,1.76),(3483,1683,2324,16.,1.85),
            (3522,1683,2341,16.,1.83)):
        for v in np.linspace(a,b,round((b-a)/pitch)+1):one(u,v,scale)
    # Local pairs, including the service fasteners between the covers.
    for a,b,v,pitch,r in (
            (2362,2433,2100,14.,1.83),(2362,2419,2114,14.,1.71),
            (2441,2598,2067,14.2,1.68),(2460,2548,2081,14.,1.67),
            (2614,2738,2028,15.,1.86),(2660,2740,2046,14.,1.66),
            (2898,2980,2016,15.,1.88),(2912,2968,2032,14.,1.8),
            (2769,2808,2313,13.,1.85),(313,1280,1794,16.,1.48)):
        for u in np.linspace(a,b,round((b-a)/pitch)+1):
            if v==1794 and u<745:continue
            one(u,v,r)
    p.audit.append(dict(part='painted secondary rivets',heads=locations))
    if not p.rh:
        from fin51 import fit
        fit(p)
    # A01. Retain the inherited heat gradients and the larger fasteners
    # on the true seams. Shorter pitch on the intervening circular rows.
    # The lower double strap has its own staggered run in Press.lid.
    locations=[]
    for u,step,r in ((3612,15.6,1.87),(3650,15.6,1.83),(3749,16.3,1.99),
                     (3810,16.3,1.93),(3922,16.8,2.02),(4000,16.8,1.94)):
        for a,b in [(1681,1909),(1931,2215),(2237,2280),(2346,2452),(2473,2638)]:
            if u<3650 and a>=2473:b=2516
            for v in np.linspace(a,b,round((b-a)/step)+1):
                one(u,v,r)
    p.audit.append(dict(part='jacket intermediate rivets',heads=locations))
