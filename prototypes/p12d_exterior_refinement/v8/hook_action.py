# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Ground-limited hook demonstration. Angles use actual reimported shoe support."""
from math import radians,degrees,exp,cos
import numpy as np
from mathutils import Matrix,Vector
from events import ARRIVAL,HIKED,pulse,ramp


def contact_limit(a,p,epsilon=.00010):
    # Lowest support for the forged lip, with both lateral edges retained
    # so a small touchdown roll transfers the load to the low side.
    if not hasattr(a,'shoe'):
        a.shoe=np.unique(np.array([tuple(v) for v in a.geom['Hook_arm'][0]
                                   if v.y< -1.45]),axis=0).T
    x,y,z=a.shoe
    u,v,w,h=a.world('Hook_arm',{k:m for k,m in p.items() if k!='Hook_arm'})[2]
    c=h+u*x-epsilon
    ca,sa=v*y+w*z,w*y-v*z
    return float(np.min(np.arcsin(np.minimum(1,c/np.hypot(ca,sa)))-np.arctan2(-ca,-sa)))


def law(t,*,lever_down=None,safety_pin=False):
    # Evaluate the selector and removable pin before driving the bolt.
    # Return and reseat are independent inspection reset motions.
    cycle=ARRIVAL if t<HIKED.press else HIKED
    if not cycle.admitted(lever_down,safety_pin):return 0.,0.,0.
    release=pulse(t,cycle.press,cycle.withdrawn,cycle.engage,cycle.locked)
    dt=max(0,t-cycle.drop)
    # Critically damped response of a preloaded spring. A soft landing
    # region represents snubber engagement near the end of the stroke.
    free=radians(38)*(1-(1+7.45*dt)*exp(-7.45*dt))
    return release,free,1-ramp(t,cycle.reset,cycle.seated)


def hook(a,t,p,*,lever_down=None,safety_pin=False):
    release,free,rest=law(t,lever_down=lever_down,safety_pin=safety_pin)
    angle=0.
    if free>0 and rest>0:
        assert (39.76<=t<46.56 or 108.66<=t<116.08) and release>.99999
        limit=contact_limit(a,p)
        # Ease the last fraction of travel into positive runway contact.
        width=radians(1.25)
        error=free-limit
        angle=min(free,limit)-max(0,width-abs(error))**2/(4*width)
        angle*=rest
    return {'Hook_arm':a.rest['Hook_arm']@Matrix.Rotation(angle,4,'X'),
            'Hook_latch':a.rest['Hook_latch']@Matrix.Translation((.102*release,0,0))}
