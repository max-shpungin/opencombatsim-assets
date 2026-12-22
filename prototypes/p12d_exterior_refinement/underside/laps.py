# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Draft the dorsal closure on the corrected station and girth UVs."""
from math import sin, pi


def spine(paint,cut,ridge,oil):
    # Retire the generic double fastener run on the swept fairing.
    # Its existing neighbours, service panels and grain remain in place.
    for mask,value in ((paint,128),(cut,0),(ridge,0),(oil,0)):
        mask.rectangle((3300,12,3486,390),value)
    def station(v):
        return 3333+117*sin(pi*.5*max(0,min(1,(316-v)/294)))
    path = [(station(v),v) for v in range(20,394,2)]
    cut.line(path,212,1.25)
    ridge.line([(x+1,y) for x,y in path],98,.75)
    # The arch uses ~430 pixels per metre around the section, 560
    # along it. Only one hardware family occupies each station.
    for i,y in enumerate(range(35,310,21)):
        if abs(y-184)<10:
            continue
        x = station(y)+9
        rx = 3.25 if i%3==0 else 1.75
        ry = rx*.78
        ring = x-rx,y-ry,x+rx,y+ry
        cut.ellipse(ring,55,outline=239,width=1)
        ridge.arc(ring,25,152,184,.7)
        if i%3==0:
            cut.line((x-2.3,y+.6,x+2.3,y-.6),220,1.)
    # Terminate the short horizontal lap on the swept joint.
    y = 184
    cut.line((station(y),y,3486,y),225,1)
    ridge.line((station(y),y+1,3486,y+1),100,.5)
    for x in (3445,3471):
        cut.ellipse((x-1.7,y+6,x+1.7,y+8.6),44,outline=212,width=.85)
