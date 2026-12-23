# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Ventral pair for the single-seater. Stations from pitot tip, in metres."""
import math
from mathutils import Vector
from f5e_exterior.fuselage_empennage import antenna as dorsal
from shop import Z, kit, paint, bolt, turn

# Side stations from 08, CR-158936 03 and T.O. 1F-5E-1 fig 1-59 (E).
# The projections do not resolve transverse offset. Both footprints fit
# completely on the keel forward of the bay. One of each, no duplication.
MOUNTS={'TACAN':(2.202,0.,.143,.059), 'UHF/IFF':(2.752,0.,.162,.070)}


def antenna(m,d,up,l,w,h,centre=0.):
    if up>0:
        return dorsal(m,d,up,l,w,h,centre)
    forward=d<3
    system='TACAN' if forward else 'UHF/IFF'
    at,x0,width,foot=MOUNTS[system]
    blade=kit('Blade_Aerial',m.root)
    paint('Dielectric',(.265,.294,.303),.52,.014)

    def base(x,station):
        hit=m.skin_tree.ray_cast(m.frame.point(x0+x,station,.5),Z)[0]
        assert hit and .91<hit.z<1.17,(x,station,hit)
        return hit

    # Each profile is laid out independently in side elevation. Sweep the
    # leading corner into the clipped tip of the deep rear aerial.
    if forward:
        loft=[(-.006,-.069,.069,.014),(.012,-.069,.069,.014),
              (.018,-.064,.066,.013),(.074,-.061,.061,.0115),
              (.087,-.056,.056,.010),(.092,-.048,.048,.008),(.094,-.042,.042,.005)]
    else:
        loft=[(-.007,-.078,.078,.018),(.014,-.078,.078,.018),
              (.023,-.075,.074,.016),(.151,-.072,.065,.012),
              (.165,-.069,.064,.012),(.179,-.061,.063,.011),
              (.205,-.036,.062,.010),(.212,-.024,.060,.009),
              (.216,-.014,.053,.007),(.217,-.008,.047,.005)]
    z0=base(0,at).z
    def section(y1,y2,r,drop,shape=.56):
        def f(t):
            return math.copysign(abs(t)**shape,t)
        for j in range(24):
            a=j*math.tau/24
            x=r*f(math.sin(a))*(1+.09*math.cos(a))
            q=at+(y1+y2-(y2-y1)*f(math.cos(a)))*.5
            p=base(x,q)
            p.z+=(z0-p.z)*min(1.,max(0.,drop/.059))-drop
            yield blade.vertex(p)
    rows=[list(section(lo,hi,r,z)) for z,lo,hi,r in loft]
    blade.strips(rows,['Titanium']+['Dielectric']*(len(rows)-2),loop=True,caps='Dielectric')
    # Shallow stepped doubler, insulating bead and seated collar conform to
    # actual gun-deck triangles. Leave the top of the socket annular.
    h=width*.5+.031
    flange=[]
    for u,z in ((1,-.004),(1,.002),(.96,.003),(.94,.007),
                (.90,.008),(.78,.008),(.755,.011),(.70,.012),(.70,.003)):
        flange.append(list(section(-u*h,u*h,foot*u*.5,z,.64)))
    blade.strips(flange,['Seal','Seal','Gunmetal','Steel','Frame','Gunmetal','Ivory','Seal'],loop=True)
    for sign in (-1,1):
        for axial in (-.055,.055):
            p=base(sign*(foot*.386),at+axial)-Z*.007
            bolt(blade,p,-Z,.0035)
        bolt(blade,base(0,at+sign*(h-.016))-Z*.007,-Z,.0041)
    ob=blade.emit()
    ob['root_count']=24
    ob['root_up']=-1
    ob['aerial']=system
    ob['station_m']=at
    ob['offset_m']=x0
