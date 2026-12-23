# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Removable original fit gauges. All dimensions are source test envelopes."""
from math import pi, sin, cos
import bpy
from mathutils import Vector
from f5e_exterior.wings_gear_stores import Part
from f5e_exterior.fuselage_empennage import turn, empty


def devices(objects,order):
    for index,name in enumerate(order,1):
        rack = objects[name]
        tip = 'Tip' in name
        cl = name=='Station_CL'
        sign = -1 if name.endswith('L') else 1
        # The rail is an outside dovetail. Mount the gauge by its inboard
        # tang, never by the body centre on the outer wall of the extrusion.
        r = .064 if tip else .225 if cl else .145
        length = 2.88 if tip else 4.1 if cl else 2.32
        offset = (sign*(.008+r),.26,0) if tip else (0,0,-.04-r)
        frame = empty('Station_'+str(index),rack,offset)
        frame['attachment'] = name
        frame['fixture_radius_m'] = r
        frame['fixture_length_m'] = length
        model = type('Gauge',(),dict(root=frame,mats={m.name:m for m in rack.data.materials}))
        gauge = Part(model,'Gauge_'+str(index))
        def p(x,y,z):
            return Vector((sign*x,y,z))
        turn(gauge,Vector(),(0,1,0),[(length*u,r*f) for u,f in
                  ((-.5,.61),(-.475,.71),(-.27,1),(.26,1),(.39,.81),(.46,.51),(.495,.2),(.5,0))],
             20,['steel','grey','white','grey','white','grey','steel'],'dark')
        if tip:
            for y in (-.48,.31):
                gauge.slab([p(x,y+t,-.006) for x,t in
                            ((-.091,-.036),(-.062,-.036),(-.062,.036),(-.091,.036))],
                           (0,0,.012),'steel')
            for angle in (pi/4,3*pi/4,5*pi/4,7*pi/4):
                for y,h in ((-1.31,.306),(1.05,.131)):
                    gauge.slab([p(q*cos(angle),y+dy,q*sin(angle)) for q,dy in
                                ((.035,0),(h,.026),(h,.106),(.035,.27))],
                               p(-.006*sin(angle),0,.006*cos(angle)),'grey')
        else:
            # Register the eyes with the pivots of both captive hooks.
            run = 2.69 if cl else (9.944-(7.3405-rack.location.y))/.55
            for side in (-1,1):
                y = side*(.143*run-.0185)
                for x in (-.014,.014):
                    gauge.slab([p(x,y+t,z+r) for t,z in ((-.021,-.016),(-.021,.039),(.021,.039),(.021,-.016))],
                               (sign*.003,0,0),'steel')
                gauge.rod(p(-.017,y,r+.0345),p(.017,y,r+.0345),.003,'rim',8)
        gauge.emit()
