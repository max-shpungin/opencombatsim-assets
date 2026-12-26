# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspection geometry in aircraft right / forward / up metres.

Use the same bounds for all levels. A gear pose, separate clearance volumes or
a different joint decomposition must never feed back into the selector.
"""
import math

CENTER = (0., -.1144, 2.032)
RADIUS = math.hypot(4.064, 7.2263, 2.032)
HFOV = 60.
FRAMES = 48
RATE = 24


def point(aim, direction, distance, lens, time, rig, light, air):
    """P-12d camera transformation, isolated from its local inspection gallery."""
    x, y, z = direction
    length = math.hypot(x, y, z)
    return dict(eye_rfu_mm=[1000*(p+distance*v/length) for p, v in zip(aim, direction)],
                aim_rfu_m=aim, range_m=distance, hfov=lens, t=time, rig=rig, light=light, air=air,
                pitch=math.degrees(math.atan2(-z, math.hypot(x, y))),
                yaw=math.degrees(math.atan2(-x, -y)))


def size_at(distance, hfov=HFOV):
    # UE 5.9 SceneManagement.cpp, ComputeBoundsScreenSize on the common
    # LOD0 parked sphere. The 16:9 render target uses a horizontal lens.
    return RADIUS * (16/9) / (max(.01, distance)*math.tan(math.radians(hfov*.5)))


def select(size, limits):
    return max([0] + [i for i in range(1, 4) if size < limits[i]])


def lineup():
    # Equal optical depth to all four centers, no perspective scaling between
    # rows. Facing +forward (screen left), top row is on the starboard side.
    offsets = [(x, y, 0.) for x in (4.68,-4.68) for y in (7.83,-7.83)]
    v = point(CENTER, (-.000001, 0., 1.), 33., 56., 0., "sky", 1.76, False)
    yield "lineup", dict(v, force=0, offsets=offsets)
    # Controls deployed on all four, looking aft from above the nose.
    v = point(CENTER, (0., 1., .61), 42., 53., 28.85, "sky", 1.76, True)
    yield "formation", dict(v, force=0, offsets=[(x, 0., 0.) for x in (-14.1,-4.7,4.7,14.1)])


def orbit():
    # Five metres from each feature target. Fixed lens for the walkaround.
    for name, aim, ray, t, air, mounted in [
        ("radome", (0., 5.2, 1.55), (-1., .77, .34), 0., False, False),
        ("canopy", (0., 2.42, 2.), (-1., -.42, .28), 2.6, False, False),
        ("lip", (-.66, 1.20, 1.53), (-.37, 1., .05), 0., False, False),
        ("waist", (-.79, -2.6, 1.53), (-1., .27, .58), 6.65, False, False),
        ("port", (-3.6, -2.2, 1.35), (-.32, .9, .39), 0., False, True),
        ("aft", (0., -6.17, 1.65), (-.37, -1., .13), 8.45, False, False),
        ("fin", (0., -5.15, 2.56), (1., -.65, .29), 25.8, True, False),
        ("starboard", (3.6, -2.23, 1.36), (.35, -.9, -.32), 0., True, True),
        ("gear", (1.2, -2.02, .94), (.57, 1., -.43), 0., True, True),
        ("wells", (0., -2.12, 1.1), (0., .26, -1.), 17.8, True, False),
        ("join", (0., -.9, 1.05), (.16, .65, -1.), 22.8, True, False),
        ("nosewheel", (0., 3.15, .86), (.74, 1., -.11), 0., False, False),
        ("windscreen", (0., 2.8, 2.15), (.65, 1., .18), 0., False, False)]:
        v = point(aim, ray, 5., 56., t, "sky", 1.76, air)
        yield "walk_"+name, dict(v, with_fixture=mounted)


def ranges():
    for dist in (50, 300, 2000):
        for tag, ray, t, mounted in [("side",(-1., .05, .185),22.,False),
                                     ("approach",(.74, 1., -.48),0.,True)]:
            v = point(CENTER, ray, dist, HFOV, t, "sky", 1.76, True)
            yield f"sample_{tag}_{dist}", dict(v, with_fixture=mounted)


def articulation(levels, cfg):
    # Intentional magnification, independent of distance selection.
    for i in levels:
        for name, aim, ray, r, lens, t, extra in [
            ("mains", (0., -1.92, 1.), (.19, 1., -.7), 8., 52., 18., dict(with_fixture=True)),
            ("doors", (0., -1.9, 1.), (-.21, -.4, -1.), 7., 46., 36., {}),
            ("nose", (0., 3.2, 1.14), (-.9, .33, -.5), 5.5, 45., 37.4, dict(with_fixture=True)),
            ("stow", (0., -.1, 1.3), (.31, .51, -1.), 15., 57., 21., dict(with_fixture=True)),
            ("aux", (-.68, -3.49, 1.65), (-1., .44, .1), 4.4, 36., 6.65, {}),
            ("gun", (0., 4.91, 1.55), (-.5, 1., .67), 4.5, 35., 21.33, {}),
            ("splitL", (0., -4., 1.72), (.21, -1., .25), 11.7, 54., 22.8, dict(asymmetric=1)),
            ("splitR", (0., -4., 1.72), (.21, -1., .25), 11.7, 54., 22.8, dict(asymmetric=-1)),
            ("flaps", (0., -2., 1.5), (-.31, -1., -.47), 12.4, 55., 28.85, dict(with_fixture=True)),
            ("bankL", (0., -6.96, 1.66), (.06, -1., .06), 4.6, 34., 0., dict(single="L")),
            ("bankR", (0., -6.96, 1.66), (.06, -1., .06), 4.6, 34., 0., dict(single="R")),
            ("brake30", (0., -1.34, .9), (-.6, -.39, -1.), 5., 49., cfg["limited"], dict(with_fixture=True)),
            ("brake45", (0., -1.34, .9), (-.6, -.39, -1.), 5., 49., 32., {})]:
            v = point(aim, ray, r, lens, t, "sky", 1.76, True)
            yield name+str(i), dict(v, force=i, **extra)


def matched(cfg):
    # Same camera, lighting, clip sample and stock material settings on each
    # side. Include a side-on stress view for markings and an underside view.
    for k, limit in enumerate(cfg["limits"][1:], 1):
        for name, ray, t, extra in [
            ("side",(-1., .05, .185),22.,{}),
            ("rake",(-1., .83, .32),0.,{}),
            ("fit",(.74, 1., -.48),18.,dict(with_fixture=True)),
            ("brake",(-.36, -.26, -.96),32.,{}),
            ("split",(.61, -1., .24),22.8,dict(asymmetric=1)),
            ("slot",(-.24, 1., -.06),6.65,{}),
            ("plan",(-.1, -.035, 1.),28.85,{})]:
            v = point(CENTER, ray, size_at(1.)/limit, HFOV, t, "sky", 1.76, True)
            for i in (k-1,k):
                yield f"match{k}_{name}_{i}", dict(v, force=i, pair=k, view=name, **extra)


def crossings(cfg):
    # Continuous radial motion with a shallow orbit. Cross once halfway
    # through each take. There is no 'force' option on these frames.
    for k, limit in enumerate(cfg["limits"][1:], 1):
        for name, sense in [("out", 1), ("in", -1)]:
            for j in range(FRAMES):
                u = (j+.5)/FRAMES
                s = -math.cos(math.pi*u)
                dist = (size_at(1.)/limit)*(1.+.205*sense*s)
                if sense == 1:
                    # Stow the gear, with all seven gauges mounted.
                    ray = (-1., .48-.29*s, -.26-.095*s)
                    t = 16.52+3.*u
                    extra = dict(with_fixture=True)
                else:
                    # Reverse stabilators and ailerons on the clean airframe.
                    ray = (.93, -.68+.29*s, .32-.14*s)
                    t = 22.8
                    extra = dict(asymmetric=math.sin(math.pi*(u*1.3+.16)))
                v = point(CENTER, ray, dist, HFOV, t, "sky", 1.76, True)
                yield f"gate{k}_{name}_{j:02}", dict(v, pair=k, sweep=name, sample=j, **extra)
