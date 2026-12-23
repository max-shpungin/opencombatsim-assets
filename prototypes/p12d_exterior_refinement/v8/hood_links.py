# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Visible compression links from the aft shelf to the lifting hood."""
from mathutils import Vector,Matrix
from math import sqrt

def mounts(sign):
    return Vector((sign*.229,1.144,2.041)),Vector((sign*.229,1.286,2.346))


def legs(sign,delta):
    a,b=mounts(sign)
    b=delta@b
    t=b-a
    length=t.length
    t.normalize()
    f=(.302**2-.310**2+length**2)/(2*length)
    knee=a+t*f+Vector((0,t.z,-t.y))*sqrt(.302**2-f*f)
    def pose(p,q):
        z=(q-p).normalized()
        x=Vector((1,0,0))
        return Matrix.Translation(p)@Matrix((x,z.cross(x),z)).transposed().to_4x4()
    return pose(a,knee),pose(b,knee)
