# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local F-5E crown and rear bow refinements in metres."""
from math import exp, pi, sin
from f5e_exterior import F5E
from f5e_exterior.fuselage_empennage import ease

CAMBER = .017


def skirt(d, angle):
    """Move the front lip along the glass, keeping the rear roll seated."""
    u = sin(angle)
    # Tight lower corner and near-upright glass edge. Preserve both bevels
    # by varying only the width of the centre sheet.
    lip = .055-.235*u-.020*sin(pi*u)-.034*(1-ease(.055,.20,u))
    return d+lip*min(1.,max(0.,(6.248-d)/.128))


def sweep(objects):
    """Give the closing faces a common rake above the fixed rail."""
    # The inherited rear sections sweep as sin²(angle). Redistribute this
    # run over the height of the bow. Use the very same displacement on
    # the skin, acrylic, seal and inner return at their shared boundary.
    for name in ("Canopy","PressureBay","Airframe"):
        obj = objects[name]
        for vertex in obj.data.vertices:
            p = vertex.co + obj.location
            d = F5E.y(0)-p.y
            if not (5.60 < d < 7.20 and p.z > 2.073):
                continue
            h = p.z-2.073
            # Ease the slope itself into the heel. A blend of positions
            # here would put an S bend in the seam above the rail.
            delta = .756*(h-.032*(1-exp(-h/.032))) - .255*(h/.45)**2
            # Leave a running clearance where the edge of the moving
            # acrylic otherwise shares vertices with the fixed seal.
            if name == "Canopy":
                delta -= .0006*ease(5.96,6.04,d)*ease(2.073,2.122,p.z)
            vertex.co.y -= delta*ease(5.60,5.91,d)*(1-ease(6.40,7.20,d))
        obj.data.update()
