# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local pivot and actuator preparation after the two kit generators."""
import bpy
import bmesh
from mathutils import Vector
from f5e_exterior.fuselage_empennage import turn
from f5e_exterior.wings_gear_stores import Part, NOSE_Z


def nose(obj):
    # The hike slide is above the load scissors. Split on the actual .41
    # ring, keeping the upper trunnion, headlamp and torque braces fixed.
    z = -(NOSE_Z-.45)*.41
    lower = obj.copy()
    lower.data = obj.data.copy()
    lower.name = 'NoseSlider'
    bpy.context.collection.objects.link(lower)
    lower.parent = obj
    lower.location = (0,0,0)
    lower['hike_fraction'] = 1.
    for k in list(lower.keys()):
        if k!='hike_fraction':
            del lower[k]
    for part in (lower,obj):
        bm = bmesh.new()
        bm.from_mesh(part.data)
        # The brake line crosses this cut at .405, just above the collar.
        drop = [f for f in bm.faces if (f.calc_center_median().z>z)==(part==lower)]
        bmesh.ops.delete(bm,geom=drop,context='FACES')
        bm.to_mesh(part.data)
        bm.free()
    model = type('Oleo',(),dict(root=obj,mats={m.name:m for m in obj.data.materials}))
    axis = (0,0,-1)
    for label,scale,rad,top,end in [('Stage',.5,.032,.111,.316),('Ram',1.,.026,.114,.321)]:
        s = Part(model,'Nose'+label)
        turn(s,Vector(),axis,[(top,rad),(end-.009,rad),(end-.007,rad+.002),
                             (end,rad+.002),(end,rad-.004)],16,['piston','steel','rim','steel'])
        # Telescoping service pipe at the brake-line joint.
        s.rod((.03,.049,-top),(.03,.049,-end),.0055 if scale<1 else .0035,'steel')
        s.emit()['hike_fraction'] = scale


def controls(objects):
    nose(objects['LandingGear_Nose'])
    for side in 'LR':
        # The rod slides in the cylinder. Extend its buried end to leave
        # overlap throughout the clean 45 degree arc without scaling it.
        for v in objects['BrakeRod_'+side].data.vertices:
            if v.co.y>-.10:
                v.co.y = -.030
        wall = objects['SpeedBrake_'+side].data
        wall.set_sharp_from_angle(angle=.31)
