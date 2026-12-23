# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Owner's scheme for 01549. Coordinates match skin() and fore_uv()."""
import numpy as np


def band(t,w):
    return np.exp(-(t/w)**2)


def ramp(t,a,b):
    t = np.clip((t-a)/(b-a),0,1)
    return t*t*(3-2*t)


def alconbury(grain,mottling,groove,*,jacket=None):
    patches = []
    # The nose UV is mirrored at y=22. Flare to meet the swept screen
    # footprint, with a narrow painted border outside the pressure seal.
    rect = np.s_[6:408,694:2540]
    y,x = np.mgrid[rect]
    d = .55+(x-18)/560
    shoulder = np.interp(d,[1.77,2.25,2.80,3.8,4.19,4.46,4.72,4.98],
                          [116,119,126,175,212,271,336,375])
    rim = shoulder-y
    mask = ramp(rim,-1.2,1.2)*ramp(d,1.76,1.8)*ramp(d,5.045,5.005)
    joint = groove[rect]
    pigment = (46+grain[rect]+.75*mottling[rect]+7*band(rim,4)
               +3*ramp(d,2.1,4.26)-20*joint)
    patches.append((rect,mask,(pigment-3,pigment,pigment+1),
                    (245-92*joint,174+grain[rect]*2+30*joint,15+8*joint),.055*band(rim,1.8)))

    # Fixed panels under the fin. Keep the painted spine above the hot
    # section and wrap the boundary around the curved lower sill.
    rect = np.s_[1350:2674,3460:4020]
    y,x = np.mgrid[rect]
    d = 7.2+(x-18)/560
    q = (2652-y)/1280
    start = 13.545+.09*ramp(q,.21,.03)+.024*ramp(q,.72,.86)
    u = d-start
    top = .769
    mask = ramp(u,-.002,.002)*ramp(q,top+.0015,top-.0015)
    # Axial laps, staggered fastener rows and the narrow doubled sheet at
    # the aft edge. Keep the drawn grain continuous across the UV centre.
    lap = np.minimum.reduce([abs(u),abs(d-13.76),abs(d-14.085),abs(d-14.257)])
    joint = band(lap,.0022)
    roll = band(lap-.006,.003)
    seam = np.minimum.reduce([abs(q-h) for h in (.145,.335,.585,.762)])
    line = band(seam,.0012)
    fast = np.hypot((lap-.014)*560,((y+7)%24)-12)
    rivet = band(fast-1.95,.74)
    halo = band(fast,3)
    g = grain[rect]
    stain = mottling[rect]
    sweep = .48*np.sin(y*.15+stain*.027)+.52*np.sin(y*.39+.21*np.sin(x*.02))
    heat = ramp(d,13.62,14.32)
    oxide = band(d-14.115,.060)-.62*band(d-13.987,.105)+.54*band(d-13.80,.04)
    tint = 8*oxide+4*sweep+4*heat
    brushed = (105-31*heat+8*band(d-13.70,.043)+5*sweep+2*g+1.75*stain
               -33*joint+17*roll-35*line-38*rivet+23*halo+10*band(d-14.267,.012))
    patches.append((rect,mask,(brushed+tint-4,brushed,brushed+6-tint),
                    (238-95*joint-72*line-38*rivet,
                     119+33*heat+5*g+10*sweep-23*roll-19*halo,210-28*heat+18*roll),
                    -.52*joint-.36*line+.14*roll-.62*rivet+.19*halo+.025*sweep))

    if jacket:
        patches[-1] = jacket(rect,mask,d,q,g,stain,heat,oxide,lap)
    # Remove the generic inspection cover straddling two fin fittings.
    # The joint and shorter trailing band follow the fixed fin above the
    # moving panel. Both sides keep the same hinge axis.
    rect = np.s_[2996:3190,1207:1435]
    y,x = np.mgrid[rect]
    mix = np.minimum(ramp(x,1207,1221),ramp(x,1435,1420))
    mask = mix*ramp(y,2996,3013)*ramp(y,3190,3175)
    patch = 183+grain[rect]+1.8*mottling[rect]
    patches.append((rect,mask,(patch-6,patch+5,patch+14),
                    (247,143+grain[rect],70),.38*groove[rect]))

    rect = np.s_[3210:3500,1432:1792]
    y,x = np.mgrid[rect]
    v = 4055-570*(3.035-2)-y
    edge = np.minimum(abs(v-3),abs(v-62))
    seam = band(edge,1.85)
    holes = band(np.hypot((x%28)-14,edge-6)-1.4,.82)
    mask = ramp(x,1456,1460)*ramp(v,-1,2)*ramp(v,67,63)
    panel = 188+grain[rect]+2*mottling[rect]-88*seam-58*holes
    patches.append((rect,mask,(panel-6,panel+2,panel+12),
                    (241-83*seam,129+23*seam,66),.38*groove[rect]-.48*seam-.26*holes))
    # The entire fixed fin, including the return above the rudder, uses
    # fin_uv. Carry the narrow panel joint all the way across its chord.
    rect = np.s_[2832:3064,945:1772]
    y,x = np.mgrid[rect]
    dy = y-(4055-570*(3.755-2))
    joint = band(dy,1.3)
    screws = band(np.hypot((x%37)-18,dy+6)-1.3,.85)
    tint = 224+grain[rect]+mottling[rect]-95*joint-41*screws
    mask = ramp(dy,3,1)
    patches.append((rect,mask,(tint-4,tint,tint+2),
                    (245-73*joint,136+35*joint,37+15*screws),-.45*joint-.3*screws))
    return patches
