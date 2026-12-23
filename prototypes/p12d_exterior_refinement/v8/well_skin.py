# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rolled belly-to-wing transitions. The main aperture itself stays fixed."""
import math
import bpy
from mathutils import Vector
from f5e_exterior import WING
from f5e_exterior import wings_gear_stores as wg
from f5e_exterior.fuselage_empennage import SKIN,ease
from shop import X,Y,Z,kit,join,block

def well_return(s,rows,flip):
    # The v7 flat outer closing panel was open at the two outboard
    # corners. Close them with a swept fillet following the lower foil.
    m=s.model
    m.mats[SKIN]=bpy.data.materials[SKIN]
    p=s.verts[rows[0][0][0]]
    side=1 if p.x>0 else -1
    sg=1 if p.y< -2.0595 else -1
    station=9.745 if sg==1 else 9.055
    last=1.74
    samples=(0,.023,.052,.105,.18,.27,.37,.49,.62,.74,.84,.92,1.)
    def outer(x,d):
        z=WING[0][3]-wg.height(x,d)
        if x>=.811: return z
        # Overlap with the curved belly where it meets the foil.
        y=m.tree.ray_cast(m.frame.point(x,d,0),wg.Z)[0]
        if y is None: return z
        return min(z,y.z)
    def rise(t):
        return t*t*(3-2*t)
    def girth(x):
        return .058+.046*ease(.31,.60,x)+(.128 if sg>0 else .208)*ease(.618,1.017,x)
    def patch(x,z,angle):
        row=[]
        arc=0.
        prev=None
        for t in samples:
            u=x+.217*math.sin(angle)*t
            d=station+sg*math.cos(angle)*girth(x)*t
            h=outer(u,d)+.0032
            alt=z+(h-z)*rise(t)
            q=Vector(m.frame.point(side*u,d,alt))
            if prev is not None: arc+=(q-prev).length
            prev=q
            # Local development is perpendicular to the land. The corner
            # fan takes its own stretch between the last two fastener rows.
            uv=wg.uv(1816+500*(x-.274)+34*math.sin(angle)*t,686+455*arc,4096)
            row.append(s.vertex(q,uv))
        return row
    skirt=[]
    for l,r in zip(rows,rows[1:]):
        a,b=(s.verts[k[0][0]] for k in (l,r))
        n=math.ceil(abs(b.x-a.x)/.045)
        for i in range(n):
            v=a.lerp(b,i/n)
            skirt.append(patch(abs(v.x),v.z,0.))
    z=wg.fair_z(last)
    for i in range(11):
        skirt.append(patch(last,z,math.pi*i/20))
    s.strips(skirt,SKIN,flip)
    if sg<0:
        return
    # Replace the old planar strip only, retaining the ribs, services
    # and both shoulder lock fittings in the wheel well.
    func=s.strips
    def seam(points,mat,*args,**kwargs):
        if mat!='grey' or len(points)!=2 or len(points[0])!=3:
            return func(points,mat,*args,**kwargs)
        s.strips=func
        sides=[]
        for j in range(15):
            d=9.055+.690*j/14
            origin=Vector(m.frame.point(side*last,d,z))
            seq=[]
            for t in samples:
                x=last+.217*t
                h=z+(outer(x,d)+.0032-z)*rise(t)
                q=Vector(m.frame.point(side*x,d,h))
                seq.append(s.vertex(q,wg.uv(1816+500*(d-9.055),686+455*(q-origin).length,4096)))
            sides.append(seq)
        func(sides,SKIN,side<0)
    s.strips=seam

def finish(objects):
    # Opaque folded margins back the shut doors. They stay on the static
    # surrounds and do not project into the well during extension.
    for side,key in ((-1,'L'),(1,'R')):
        s=kit('Backland')
        x_positions=(.275,.46,.55,.61,.76,.94,.955,1.13,1.26,1.42,1.57,1.61,1.74)
        for end in (-1,1):
            rows=[]
            for x in x_positions:
                span=.339 if x<.94 else .344
                rows.append([s.vertex((side*x,-2.0595+end*y,wg.fair_z(x)+z)) for y,z in
                    ((span,.003),(.347,.003),(.347,.008),(span,.008))])
            s.strips(rows,'Hydraulic',side*end>0,True,'Hydraulic')
        for k in (-1,1):
            block(s,(side*1.603,-2.0595+k*.252,wg.fair_z(1.603)+.005),
                  (.003,.163,.005),'Hydraulic',.0006)
        join(objects['MainWell_'+key],s)
