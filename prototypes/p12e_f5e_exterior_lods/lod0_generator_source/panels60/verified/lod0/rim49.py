# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Round over the edge between two shallow sloping faces. No change
to section extrema here. The matching seat is set once in ihq.py.
"""
from data49 import *
def ease(q):
    q=np.clip(q,0.,1.)
    return q*q*(3.-2.*q)
def strength(t,w):
    return .994*ease((w-.0154)/.017)*(1.-ease((t-.14)/.27))
def edge_turn(t,w,c,h):
    # If s is the distance from the edge, the prior section starts as
    # h^2 = 2 R s. Reduce R locally. The s^2 term carries the two straighter
    # slopes just inside the radius. Match the old height and tangent at
    # the inboard boundary of the narrow band.
    s=w*(1.-abs(c))
    d=min(.073,.63*w)
    return h*np.sqrt(1.-strength(t,w)*np.maximum(1.-s/d,0.)**1.57)
def phase(t,w,a):
    return a-.415*strength(t,w)*np.cos(a)**4*np.sin(2*a)




