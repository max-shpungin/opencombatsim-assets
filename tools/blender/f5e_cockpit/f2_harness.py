"""Installed Northrop restraint paths and HBU hardware in seat millimetres.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Fig. 1-71 identifies the manual latch, belt link, shoulder link eyes and
gold anchor. The latch sweep, squeeze stroke, pin sizes and resting drape
are dimensional estimates. Show the latch mechanism, leaving the restraint
on the seat. There is no separation, crew equipment or ejection sequence.
"""
from math import pi, sin
from mathutils import Vector

from .ejection_seat import (Batch,X,Y,Z,tape,wrap,roller,koch_release,link_tang,
                            rounded,inset,hip,uv)
from .f2_seat_controls import through


def manual_latch(b,c):
    """Black and silver lift flap and sprung traction plate.
    A bored cross member links the two folded sides under the plate.
    """
    p=c-11.1*Y+9.8*Z
    b.tag='manual latch pin'
    b.peg(p-X*24.8,X,2.44,49.6,'steel',10)
    for s in (-1,1):
        b.peg(p+24.*s*X,s*X,3.91,1.66,'steel',10)
        b.stud(p+25.66*s*X,s*X,3.22,'screw')
    lever=Batch(b.rig,'hbu_release',p,b,('axis_lever',58,'axis_mechanical','0.0,1.0'))
    lever.home=lever.rest=0.
    lever.catch=b.rig.suffix.lower()+'_hbu_squeeze'
    section=[(-4.34,-1.88),(-3.1,-3.45),(-1.13,-4.37),(5.54,-4.37),
             (9.4,-2.53),(8.,-.86),(6.38,.19),(6.17,3.7),(.58,4.52),
             (-2.14,3.95),(-4.15,2.2)]
    rows=[[p+x*X+y*Y+z*Z for y,z in inset(section,d)]
          for x,d in [(-18.59,.55),(-17.94,0.),(17.94,0.),(18.59,.55)]]
    through(lever,p,2.83,12,rows,['black','black','black'],'steel')
    lever.tag='manual latch cradle'
    # The pressed floor meets the pivot behind the raised return.
    lever.pad(p+Y*19.4-Z*1.25,X,Y,36.,28.,3.,2.52,'black',.6)
    for s in (-1,1):
        guard=[(4,-3.2),(30.,-3.2),(34.4,.14),(35.8,3.5),(34.,5.12),
               (30.4,5.14),(27.,3.2),(4.,3.2)]
        lever.panel(p+X*(17.26*s+1.19),Y,Z,guard,2.38,'steel',.47)
    lever.panel(p+18.21*X,Y,Z,[(30,-2.64),(33.,-2.64),(35.8,.91),
                (36.14,4.15),(35.,5.22),(32.,4.97),(30.,2.46)],36.42,'steel',.65)
    # Lands on all four edges guide the spring shoe down through the
    # slot. Recessed diamond grip of the silver-rimmed black release.
    shoe=Batch(b.rig,'hbu_squeeze',p+18.72*Y,lever,
               ('momentary',None,'pushbutton_momentary',None))
    shoe.travel=-1.42
    shoe.axis='z'
    shoe.spring=0.
    rows=[[shoe.pivot+x*X+y*Y+z*Z for x,y in rounded(31.53-2*r,21.46-2*r,3.08-r,2)]
          for r,z in ((0,.66),(0,4.83),(.54,5.36),(1.68,5.36),(2.38,4.82))]
    shoe.loft(rows,'black',sides=['black','steel','steel','black'],top='knurl')
    shoe.info[-1]=shoe.tag,False,[uv('knurl',.5+x/76,.5+y/17)
                                 for x,y in rounded(26.77,16.70,.7,2)]


def lap_release(b,c):
    b.tag='lap catch'
    # Tapered bed and the wide gold link beneath the shoulder eyes.
    b.panel(c-3.5*Z,X,Y,[(-28,-13),(27,-13),(30,-10),(26,14),(20,21),
            (-24,21),(-30,13),(-30,-10)],4.85,'gull',1.17)
    b.panel(c+1.07*Z,X,Y,[(5,-13),(23,-13),(29,-18),(36,-18),(36,18),
            (29,18),(23,13),(5,13)],5.39,'steel',.95)
    b.pad(c+2.36*Z,X,Y,47.68,34.,5.61,5.71,'black',1.23)
    b.tag='anchor'
    b.panel(c-8.57*Z,X,Y,[(-21.59,-33.),(-18.9,-35.),(18.9,-35.),(21.59,-33.),
            (21.59,-8.),(-21.59,-8.)],2.62,'bronze',.83)
    b.pad(c-6.21*Z,X,Y,38.4,21.,3.,3.31,'steel')
    for s in (-1,1):
        # Eye seated on the exposed shank. Retaining heads clear the
        # tang and remain visibly distinct from the aperture below.
        b.tag='link stud'
        b.lathe(c+s*15*X-29*Y,Z,[(3.05,-10.95),(3.05,-3.21),(6.18,-3.21),
                (6.18,-1.04),(5.12,.17)],'bronze',12,top='stud')
        b.tag='lap catch'
        b.panel(c+(s*22.+2.79)*X,Y,Z,[(-13.79,-4),(17,-4),(17,4),(12,7),
                (-5,7),(-9,14),(-12,14),(-16,12)],5.58,'steel',.89)
        # The outer rollers share the two clevises with the narrower
        # secondary tension bars. Keep both yarn edges inside the cheeks.
        for k in (-1,1):
            b.panel(c+s*39*X+k*21.78*Y+4.33*Z,X,Y,
                    [(-13,-3), (11,-3),(14,-1),(14,1),(11,3),(-13,3)],10,'steel',.74)
        roller(b,c+s*48*X,Y,47.6)
        b.peg(c+s*37*X-Y*22,Y,2.55,44,'bronze',8)
    manual_latch(b,c)


def drape(nodes):
    """Cubic strap runs with prescribed tangents at the eye and bar.
    Concentrate samples near the turn onto the cushion, rather than
    spacing them uniformly across an almost straight riser."""
    sections=[(Vector(p),Vector(d),steps) for p,d,steps in nodes]
    out=[]
    for (a,u,n),(b,v,m) in zip(sections,sections[1:]):
        d=(b-a).length
        for i in range(n):
            t=i/n
            basis=(1-t)*u-t*v
            out.append(a.lerp(b,t*t*(3-2*t))+d*t*(1-t)*basis)
    return out+[sections[-1][0]]


def restraints(b):
    """Webbing under gravity, level at the belt eyes and free on one
    diagonal between them. Keep the individual hardware pair centres on
    their load paths. The seat-to-seat differences are soft construction.
    """
    side=1 if b.rig.seat else -1
    c=Vector((-3.11,105.,-737.64))
    lap_release(b,c)
    for s in (-1,1):
        v=(-Z+(.214-.048*s)*Y).normalized()
        n=X.cross(v)
        center=Vector((s*(88.32+s*3.7),-121.65+s*6.7,-452.8+s*13.8))
        upper,lower=koch_release(b,center,v)
        tang=link_tang(b,s,c-Vector((0,104.,-726.81)))
        b.tag='shoulder webbing'
        entry=wrap(b,upper,v,-n)
        lean=side*3.9
        curve=drape([((58*s,-135,-171),1.19*Y,5),
                     ((60*s,-120,-188),(.11*s,0.,-1.13),4),
                     ((70*s+2,-137+2*s,-242),(.16*s,-.33,-1.),5),
                     ((82*s-lean,-150+2*s,-317),(.064*s,.035,-1.),5),
                     (entry[0],v,0)])
        tape(b,curve,X,35,end=entry,twist=8*s+2*side)
        exit_loop=wrap(b,lower,-v,-n)
        hook=wrap(b,tang,Y,-Z,9*s*X)
        curve=drape([(exit_loop[0],v,7),
                     ((95*s+lean,-43+2.5*s,-598+s*6),(-.16*s,.67,-.91),7),
                     ((64*s-4,-9+4*s,-704+s*7),(-.48*s,.21,-.97),4),
                     ((44*s-3,3.,-741.3+2*s),(-.56*s,.40,-.76),4),
                     (hook[0],(-.68*s,1.,0),0)])
        tape(b,curve,X,34,start=exit_loop,end=hook,twist=17*s-5*side)
        anchor=hip(b,s)
        b.tag='lap webbing'
        start=wrap(b,c+48*s*X,-s*X,-Z)
        incline=(s*X+.262*Z).normalized()
        end=wrap(b,anchor,incline,Y.cross(incline)*s)
        span=[]
        distance=(end[0]-start[0]).length
        for i in range(12):
            t=i/11
            ease=t*t*(3-2*t)
            tangent=(s*X*(1-t)-incline*t)*distance*t*(1-t)
            bow=(1.5+5.25*s-1.8*side)*Y+(.18-.17*s)*Z
            span.append(start[0].lerp(end[0],ease)+tangent-bow*sin(pi*t)**2)
        tape(b,span,Y,36,start=start,end=end,twist=6.9*s+1.8*side)
