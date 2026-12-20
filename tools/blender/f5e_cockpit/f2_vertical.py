"""Clipped lightplates on the two F-2 vertical carriers. T.O. Figs 1-19/20.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

All offsets in panel-local mm. These are fitted outlines, based on the
relative positions of the switches, air socket and release. No manufacturing
dimensions for the contour, joining radii or slope were available.
"""
import numpy as np


# Lower level of each 45-degree shoulder, counter-clockwise. Separate
# polygons on a carrier give separate acrylic sheets and a metal reveal.
BORDERS = {
    'Left vertical': [
        [(-158.7,-46.9),(-54.5,-46.9),(-49.2,-52.2),(93.02,-52.2),
         (93.02,-12.81),(102.2,-4.7),(102.2,49.2),(99.2,52.2),
         (-109.32,52.2),(-112.46,48.1),(-112.46,33.6),(-116.3,29.78),
         (-137.1,29.78),(-141.84,26.6),(-161.64,-43.5)],
        [(94.93,-52.2),(159.8,-52.2),(162.2,-49.8),(162.2,49.8),
         (159.8,52.2),(104.27,52.2),(104.27,-5.76),(94.93,-13.99)]],
    'Right vertical': [
        [(-153.9,-52.2),(55.7,-52.2),(62.4,-39.63),(88.3,-32.12),
         (101.58,-23.47),(115.32,-5.3),(134.58,2.7),(151.39,3.56),
         (143.45,36.45),(140.21,39.15),(106.46,39.15),(103.85,41.76),
         (103.85,49.76),(101.41,52.2),(-152.18,52.2),(-155.18,49.2),
         (-155.18,36.15),(-162.2,31.21),(-162.2,-35.4),(-156.32,-39.4),
         (-156.32,-49.78)]],
    'Engine start': [
        [(-66.6,-53.7),(53.34,-53.7),(55.95,-51.09),(55.95,-5.1),
         (59.18,4.2),(68.65,16.5),(68.65,50.9),(65.85,53.7),
         (-54.77,53.7),(-58.02,50.43),(-69.2,13.9),(-69.2,-51.1)]],
    'Override': [
        [(-83.7,-51.2),(108.64,-51.2),(111.2,-48.64),(111.2,48.64),
         (108.64,51.2),(-83.7,51.2),(-86.26,48.64),(-86.26,-48.64)]],
    'Rear engine start': [
        [(-66.18,-50.7),(5.4,-50.7),(5.4,-8.68),(49.32,-8.68),
         (49.32,-2.48),(68.7,18.15),(68.7,48.32),(66.32,50.7),
         (-5.51,50.7),(-8.19,48.02),(-8.19,21.12),(-11.41,17.9),
         (-59.31,17.9),(-62.48,14.18),(-68.7,-19.41),(-68.7,-48.18)]],
    'Generators and oxygen': [
        [(-66.61,-48.7),(-14.7,-48.7),(-12.1,-46.1),(-12.1,.86),
         (-15.46,4.3),(-29.8,4.3),(-33.75,6.3),(-41.56,25.4),
         (-48.2,42.7),(-51.34,45.75),(-65.8,45.75),(-69.2,42.35),
         (-69.2,-46.11)],
        [(-11.21,-46.22),(-8.38,-48.7),(66.72,-48.7),(69.2,-46.22),
         (69.2,9.1),(66.12,12.18),(-8.03,12.18),(-11.21,9.0)]],
    'Rear oxygen': [
        [(-20.48,-43.17),(-17.45,-46.2),(62.85,-46.2),(65.88,-43.17),
         (65.88,14.62),(62.8,17.7),(-17.4,17.7),(-20.48,14.62)]],
    'Rear fuel lamps': [
        [(-63.25,-19.97),(63.25,-19.97),(65.9,-17.32),(65.9,17.32),
         (63.25,19.97),(-63.25,19.97),(-65.9,17.32),(-65.9,-17.32)]],
}


# Keep fasteners on their own land inside the shoulder and away from
# the motion of the handles. The inboard nut of the landing light
# sits on the break between the switch and the two starter buttons.
STUDS = {
    'Left vertical': [(-152.,-39.),(93.34,41.83),(154.3,44.37),(154.3,-44.8)],
    'Right vertical': [(-154.6,26.3),(-155.,-7.63),(94.9,43.8),(97.11,-15.04)],
    'Engine start': [(-55.51,22.42),(60.13,45.26),(-15.,25.),(47.81,-45.61)],
    'Override': [(-78.,44.),(-78.,-44.),(103.5,44.),(103.5,-44.)],
    'Rear engine start': [(-.78,42.91),(60.8,42.66),(-60.58,-43.36),(24.5,-.84)],
    'Generators and oxygen': [(-60.82,-40.62),(-58.9,2.24),(61.44,-40.71),(61.44,4.1)],
    'Rear oxygen': [(57.78,-37.8),(57.78,9.3)],
    'Rear fuel lamps': [(-50.,-11.97),(50.,-11.97)],
}


def inset(poly, offset):
    """Intersect adjacent offset lines to leave the same bevel on each edge."""
    p=np.asarray(poly,float)
    edges=p-np.roll(p,1,axis=0)
    n=edges[:,::-1]*[-1.,1.]/np.linalg.norm(edges,axis=1)[:,None]
    nxt=np.roll(n,-1,axis=0)
    return p+(n+nxt)*(offset/(1+(n*nxt).sum(axis=1)))[:,None]


def within(x,y,outline):
    inside=np.zeros_like(x,dtype=bool)
    for (a,b),(u,v) in zip(outline,np.roll(outline,-1,axis=0)):
        if b!=v:
            inside ^= ((b>y)!=(v>y)) & (x<a+(y-b)*(u-a)/(v-b))
    return inside
