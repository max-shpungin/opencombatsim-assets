# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Metallic exhaust jackets, sampled in station and developed girth."""
import numpy as np

JACKET = np.s_[1350:2674,3460:4020]


def enamel(surface,groove,edge,stain):
    """Reserved, previously unoccupied part of the mirrored alloy atlas."""
    from whole_aircraft.scheme import band
    blank = np.s_[659:1269,1801:2576]
    for field in (surface,groove,edge,stain):
        field[blank] = 0
    # A closed row of flush heads at the wheel-well lip. Follow the
    # developed distance away from the lip even across the sloped ramp.
    bay = np.s_[668:840,1803:2570]
    y,x = np.mgrid[bay]
    x,y = x-1816,y-686
    dist = np.minimum(abs(x-250),abs(x-564))
    r = np.hypot((x-12)%25-12,y-10)
    groove[bay] = .55*band(r-1.48,.8)+.59*band(dist,.9)+.63*band(y-4,.98)
    edge[bay] = .23*band(r-2.32,.66)+.22*band(dist-1.3,1)+.16*band(y-6,1.2)
    stain[bay] = .24*band(y,8)+.065*band((x-13)%25-12,1.65)*band(y-14,12)
    surface[bay] = -7+2*(x>250)+3*(x>564)
    # Leave the curved intake blades clear of seams on the fixed hull.
    surface[859:1256,1806:2027] = -4
    cover = np.s_[864:1170,2048:2562]
    y,x = np.mgrid[cover]
    x = x-2060
    r = np.hypot(x-275,(y-880+7)%14-7)
    groove[cover] = .42*band(r-1.48,.76)+.6*band(x-282,.88)
    edge[cover] = .22*band(r-2.1,.74)+.16*band(x-283.2,.86)
    surface[cover] = -2+3*(x>282)

def inlet_finish(ch,name,i,tile,depth,shade,groove,edge,lip):
    # One axial response drives both islands. The perforated splitter
    # reaches the body of the duct at .43, and runs from x3780 to 4030.
    # Preserve illumination and the lining material across the joint.
    from whole_aircraft.scheme import ramp
    splitter = np.s_[2800:3420,3780:4040]
    across = np.clip((np.arange(3780,4040)-3780)/250,0,1)
    for rect,u in ((tile,depth),(splitter,.09+.34*across)):
        k = ramp(u,.07,.99)
        if name=="Alloy":
            reflectance = [.92,.93,.94][i]*(1-.72*k)
            roll = 20*lip if rect==tile else 0
            ch[rect] = ([178,189,198][i]+shade[rect]+roll)*reflectance
        else:
            ch[rect] = [249-145*k-44*groove[rect],106+53*k-16*edge[rect],
                        74-14*k+18*edge[rect]][i]


def jacket(rect,mask,d,q,g,stain,heat,oxide,lap):
    from whole_aircraft.scheme import band
    # q now advances by distance around each section. Compensate for the
    # taper for small circular details. Distances in metres.
    arc = np.interp(d,[13.54,13.8,14.,14.3],[1.50,1.38,1.30,1.27])
    v = q/.77
    seam = np.minimum.reduce([abs(v-a) for a in (.18,.43,.742,.99)])*arc
    line = band(seam,.0015)
    joint = band(lap,.00185)
    roll = band(lap-.0045,.0022)
    # Short aligned witness marks and two staggered rows of flush fasteners.
    phase = ((v*32+.12+.44*((d>13.76)^(d>14.085)^(d>14.257)))%1-.5)*arc/32
    rad = np.hypot(lap-.0115,phase)
    rivet = band(rad-.0032,.0011)*(seam>.005)
    halo = band(rad,.0045)*(seam>.005)
    # Break the regular longitudinal sine bands. Short grain changes
    # locally by panel, with heat staining strongest around the aft collar.
    rng = np.random.default_rng(154916)
    y,x = np.indices(d.shape)
    brush = sum(np.interp(y+np.sin(x*.014)*.14,np.arange(d.shape[0]),
                          rng.normal(size=d.shape[0]))*band(x-i,54)
                for i in range(0,d.shape[1]+50,59))
    field = .42*brush+.34*g+.47*stain
    panels = 3.4*(d>13.76)-5.2*(d>14.085)+2.4*(v>.43)-2.9*(v>.742)
    tint = 7*oxide+4*heat+field*.6
    grey = (109-30*heat+panels+3*field+5*band(d-14.267,.009)
            -42*joint+8*roll-30*line-40*rivet+18*halo)
    surface = (240-77*joint-64*line-36*rivet,
               129+25*heat+4.2*field-15*roll-17*halo,211-26*heat+12*roll)
    return rect,mask,(grey+tint-4,grey,grey+6-tint),surface,(
            -.45*joint-.34*line+.1*roll-.57*rivet+.14*halo+.008*brush)
