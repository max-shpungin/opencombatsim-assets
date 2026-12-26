# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assembly-specific face allowances. Component order comes from the locked GLB.

Do not re-run these selections on a different master. Numbers are triangles,
per side where the part is paired. No engine state or joint is decimated away.
"""
import re
import numpy as np

from geometry import (AIRCRAFT, Part, TIRES, components, face_cross, unit, unique)
from simplify import collapse
from sections import feather, spar, rear_shell, transfer
from mechanisms import pistons, SUPPORTS, hub, tip_rail, join as merge
from outline import apertures, border_pins
import distance

# Core assemblies, in descending viewing size. Supporting rings, ribs and
# bearings are selected separately below, before setting each quadric target.
PLAN = {
    "Airframe": (6780, 2690, 843),
    "Canopy": (1540, 550, 136),
    "Glazing": (772, 240, 64),
    "PressureBay": (528, 174, 48),
    "EjectionSeat_Front": (380, 76, 24),
    "Glareshield_Front": (166, 40, 10),
    "OpticalSight_CombinerGlass": (36, 8, 2),
    "AftDeck": (266, 62, 12),
    "SillSeal": (70, 32, 6),
    "Diverter": (232, 94, 22),
    "Duct": (1240, 420, 122),
    "WingBox": (942, 405, 135),
    "LeadingEdgeFlap": (354, 136, 32),
    "TrailingEdgeFlap": (334, 130, 30),
    "Aileron": (322, 128, 30),
    "VerticalFin": (674, 234, 54),
    "Rudder": (216, 68, 18),
    "Stabilator": (298, 99, 24),
    "GunGasDeflector": (290, 106, 16),
    "J85": (560, 153, 40),
    "Compressor": (120, 16, 4),
    "PetalJack": (10, 5, 2),
    "PetalRod": (10, 5, 2),
    "Wheel_Main": (450, 126, 22),
    "Wheel_Nose": (358, 100, 22),
    "MainWell": (540, 223, 62),
    "NoseWell": (318, 100, 30),
    "NoseDoor_Forward": (143, 53, 14),
    "NoseDoor_Aft": (130, 46, 12),
    "MainDoor_Inboard": (132, 51, 12),
    "MainDoor_Strut": (146, 54, 18),
    "TrunnionDoor": (94, 42, 10),
    "Light_Bay": (144, 45, 10),
    "Light_Landing": (380, 96, 16),
    "Light_Wing": (124, 34, 10),
    "Light_Form": (76, 22, 6),
    "Light_White": (45, 16, 4),
    "Stroke_Main": (330, 110, 22),
    "Stroke_Nose": (250, 76, 20),
    "LandingGear_Main": (276, 103, 22),
    "LandingGear_Nose": (182, 56, 14),
    "NoseSlider": (96, 28, 8),
    "NoseStage": (46, 16, 6),
    "NoseRam": (46, 16, 6),
    "ScissorTop_Main": (50, 16, 4),
    "ScissorFoot_Main": (54, 16, 4),
    "ScissorTop_Nose": (48, 16, 4),
    "ScissorFoot_Nose": (52, 16, 4),
    "Flex_Main": (14, 6, 2),
    "Flex_Nose": (14, 6, 2),
    "LowerSideBrace": (92, 22, 6),
    "UpperSideBrace": (62, 18, 6),
    "SpeedBrake": (400, 96, 20),
    "BrakeRod": (58, 18, 6),
    "BrakeJack": (65, 19, 6),
    "BrakeWell": (142, 56, 10),
    "Aux": (58, 25, 6),
    "Station_CL": (148, 55, 14),
    "Station_Outbd": (148, 55, 14),
    "Station_Inbd": (148, 55, 14),
    "Station_Tip": (250, 89, 24),
    "Chute_Bay": (265, 74, 14),
    "Chute_Lid": (232, 76, 14),
    "Chute_Pilot": (64, 12, 4),
    "Chute_Link": (18, 8, 2),
    "Hook_arm": (154, 44, 10),
    "Fittings_Hook": (131, 38, 6),
    "Fittings_StarterDoor": (153, 37, 8),
    "Starter_leaf": (89, 30, 8),
    "Purge_Intake": (70, 22, 6),
    "Purge_Exhaust": (70, 22, 6),
    "PurgeBox_Intake": (48, 15, 4),
    "PurgeBox_Exhaust": (48, 15, 4),
    "AoA_Port": (60, 15, 4),
    "Blade_Aerial": (57, 16, 4),
    "Mirror": (99, 23, 6),
    "StationView_ConsolesRelief": (125, 22, 4),
    "StationView_E3Casting": (104, 22, 4),
    "StationView_E3Relief": (64, 12, 4),
    "FixedCuff": (6, 2, 1),
}

# These components share an identifier with hundreds of screws and pipes.
# Keep the forebody, intake and tail receivers in opposed pairs.
FITTINGS = {
    (0, 1): (76, 23, 4),                 # troughs
    (2, 3, 4, 5): (28, 9, 2),           # underside covers
    (6,): (292, 110, 24),                # transverse bow
    (7, 8, 22, 23, 24): (70, 24, 5),    # rails / heel
    (13, 14): (48, 14, 0),
    (19,): (98, 28, 8),                 # shortened pitot
    (20, 21): (64, 24, 6),              # lamp shoes
    (29,): (23, 0, 0),
    (42, 43): (102, 42, 10),            # nose fairings
    (50, 51, 52, 53): (0, 0, 0),        # rotor / duct already retain their own termination
    (84, 85): (82, 34, 8),              # tail fairings
    (86, 87): (54, 18, 6),               # port / starboard lenses
}
FEATURES = {i: costs for ids, costs in FITTINGS.items() for i in ids}


def family(name):
    return re.sub(r"_[LR]($|_)", r"\1", re.sub(r"_\d+$", "", name))


def carcass(pc, base, lod):
    """Resample actual loaded and free rings, dropping subpixel tread grooves."""
    rings, step = [([0, 1, 2, 3, 4, 19, 20, 21, 22, 23], 2),
                   ([0, 2, 4, 19, 21, 23], 3), ([0, 4, 19, 23], 6)][lod-1]
    x = pc.tri.reshape(-1, 14)
    free = x[:, :3] - base + x[:, 8:11]
    order = np.rint(np.arctan2(free[:, 2], free[:, 1])*24/np.pi).astype(int) % 48
    _, row = np.unique(free[:, 0].round(5), return_inverse=True)
    assert row.max() == 23
    idx = row*48 + order
    shape = np.zeros((24*48, 14))
    shape[idx] = x
    # Use the averaged normal of the two tread flanks on a common ring.
    for begin, end in [(3, 6), (11, 14)]:
        v = x[:, begin:end] if begin == 3 else x[:, 3:6] + x[:, begin:end]
        buf = np.zeros((len(shape), 3))
        np.add.at(buf, idx, v)
        shape[:, begin:end] = unit(buf) - (0 if begin == 3 else shape[:, 3:6])
    a, b = np.meshgrid(np.arange(len(rings)-1), np.arange(0, 48, step))
    i, j = a.ravel(), b.ravel()
    tri = np.stack([np.column_stack([i, i, i+1]), np.column_stack([i+1, i+1, i])])
    angle = np.stack([np.column_stack([j, j+step, j]), np.column_stack([j+step, j, j+step])])
    tri = np.asarray(rings)[tri.reshape(-1, 3)]
    angle = angle.reshape(-1, 3)
    out = shape[tri*48 + angle % 48].copy()
    if lod == 3:
        # Continue the far sidewalls down to the hub lip. At the two nearer
        # levels the ring between rim and sidewall spins with the wheel.
        keep = (tri == 0) | (tri == 23)
        inner = out[keep]
        radius = .1125 if pc.name.endswith("Nose") else .159
        inner[:, 1:3] = base[1:] + unit(inner[:, 1:3]-base[1:])*radius
        inner[:, 8:11] = 0
        out[keep] = inner
        shoulders = out[~keep]
        sign = np.sign(shoulders[:, 0]-base[0])
        for j in [3, 11]:
            rel = shoulders[:, 1:3] - base[1:] + (0. if j == 3 else shoulders[:, 9:11])
            normals = unit(np.column_stack([sign*.50, unit(rel)]))
            shoulders[:, j:j+3] = normals - (0. if j == 3 else shoulders[:, 3:6])
        out[~keep] = shoulders
    # wrap cylinder chart on the three existing constant rubber pads
    finish = np.where((tri.min(1) >= 4) & (tri.max(1) <= 19), 74,
                      np.where((tri.min(1) >= 3) & (tri.max(1) <= 20), 73, 72))
    out[:, :, 6] = (140 + 192*(finish % 10)[:, None] + (angle/48-.5)*66)/4096
    out[:, :, 7] = (3748 + (tri/23-.5)*66)/4096
    if np.mean(face_cross(out) * out[:, :, 3:6].mean(1)) < 0:
        out = out[:, ::-1].copy()
    return Part(pc.name, pc.driver, out, finish.astype(np.int32), np.full(len(out), 3, np.int32))


def shared(parts):
    """Lock common arcs at the windscreen, lip return, pressure bay and sill."""
    from collections import Counter
    names = ["Airframe", "Fittings", "PressureBay", "Glazing", "Duct_L", "Duct_R"]
    count = Counter()
    for name in names:
        count.update(set(map(tuple, np.rint(parts[name].xyz.reshape(-1, 3)*1e5).astype(int))))
    return {k for k, v in count.items() if v > 1}


def lock(pc, lod, common):
    x, y, z = pc.xyz.transpose(2, 0, 1)
    key = family(pc.name)
    pins = np.zeros_like(x, bool)
    if lod <= 2 and key in ("Airframe", "Duct", "Fittings", "Glazing", "PressureBay"):
        q = np.rint(pc.xyz.reshape(-1, 3)*1e5).astype(int)
        pins |= np.array([tuple(v) in common for v in q]).reshape(pins.shape)
    if key == "Airframe":
        # Keep a dense strip under the thin marking offsets. Favor the
        # outer hull over the largely hidden cockpit walls.
        pins |= (abs(x) > .445) & (z > -2.88) & (z < -1.88) & (y > 1.48) & (y < 1.94) & (lod < 3)
    if key == "Canopy" and lod == 1:
        pins |= (z < -2.213) | (y > 2.489) | ((z > -1.28) & (abs(x) > .43))
    if key == "Fittings" and z.min() < -7.1:
        pins.flat[np.argmin(z)] = True
    if key == "Canopy" and lod == 3 and 21 in pc.finish:
        # Do not pull the rear edge of the transparency into the spine.
        pins |= (z > -.979) & (y > 2.43)
    if key == "VerticalFin":
        pins.flat[np.argmax(y)] = True
    if key == "Station_Tip":
        pins.flat[np.argmax(abs(x))] = True
        # Protect both adapter shoulders and the tongue that slots into
        # the wing. A silhouette-only collapse can thin it to a shim.
        if abs(x).max() < 4.:
            pins |= np.isclose(z, 2.3145) | np.isclose(z, 2.6115)
    if key == "J85_Feather" and z.max() > 7.34:
        pins.flat[np.argmax(z)] = True
    return pins


def allocation(pc, idx, lod, sels, areas):
    key = family(pc.name)
    k = lod-1
    if key == "Fittings":
        return FEATURES.get(idx, (8 if areas[idx] > .005 else 0, 0, 0))[k]
    if key in SUPPORTS:
        ids = SUPPORTS[key]
        if lod == 3 and idx not in ids[:1]:
            return 0
        return (len(sels[idx]), min(len(sels[idx]), 8), 4)[k] if idx in ids else 0
    if key == "EjectionSeat_Front":
        # Headbox, back, pan and bolsters are distinct in the clear canopy.
        return {6: (102, 46, 14), 31: (22, 22, 10), 0: (45, 18, 0),
                40: (22, 10, 0), 41: (22, 10, 0)}.get(idx, (0, 0, 0))[k]
    if key == "AftDeck":
        return {0: (102, 54, 12), 3: (24, 12, 4), 60: (12, 0, 0)}.get(idx, (0, 0, 0))[k]
    if key in ("Station_CL", "Station_Outbd", "Station_Inbd"):
        if idx == 4:
            return (110, 42, 16)[k]
        return (12, 0, 0)[k] if idx in (0, 1, 2, 3, 9, 10, 11, 12) else 0
    if key == "VerticalFin" and idx in (19, 20):
        return (44, 18, 4)[k]
    if key == "Station_Tip" and idx == 0:
        return (68, 46, 0)[k]
    if key == "Station_Tip" and idx == 1:
        return (184, 82, 36)[k]
    if key == "J85_Feather":
        return (len(pc), 16, 6)[k] if areas[idx] > .01 else 0
    if key == "Canopy":
        return {179: (622, 225, 65), 14: (976, 334, 77)}.get(idx, (8 if areas[idx] > .004 else 0, 0, 0))[k]
    if key == "Glazing":
        return [(98, 16, 0), (738, 222, 62)][idx][k]
    if key == "J85":
        if idx == 0:
            return (436, 110, 36)[k]
        if areas[idx] > .7:
            return (118, 44, 20)[k]
        if idx in (1, 2, 3, 4):
            return (60, 16, 0)[k]
        return 0
    if key == "Compressor":
        return ((74, 16, 4) if idx == 0 else (4, 0, 0))[k]
    if key == "Light_Wing":
        return ((42, 16, 5) if idx in (0, 3) else (24, 6, 0))[k]
    if key == "Light_Form":
        return ((26, 10, 4) if idx in (2, 3) else (14, 4, 0))[k]
    if key == "Light_Landing":
        if 55 in pc.finish[sels[idx]]:
            return (54, 24, 4)[k]
        return (126, 48, 8)[k] if idx == 0 else 0
    if key == "SpeedBrake" and idx in (0, 1):
        return (42, 0, 0)[k]
    # Each part retains a mechanical envelope. Keep smaller highlights
    # on prominent equipment at L1. Do not spend faces on internal screws.
    budget = PLAN.get(key, (min(58, len(pc)), 16, 4))[k]
    best = areas.argmax()
    score = (areas + 1e-10)**.84 * np.minimum(1, np.array(list(map(len, sels)))/36)**.28
    score[best] = max(score[best], .43 * score.sum())
    share = budget * score[idx] / score.sum()
    if idx == best:
        return max(4, int(max(share, budget * (.78 if lod > 1 else .48))))
    if share >= (5, 5, 6)[k] and areas[idx] >= (.0007, .002, .01)[k]:
        return int(share)
    return 0


def reduce_part(pc, air, lod, common):
    name = pc.name
    key = family(name)
    if name in TIRES:
        return carcass(pc, air.rest[name][:3, 3], lod)
    if key == "FixedCuff":
        # Two triangles across, including the narrow ends around the leg.
        if lod == 1:
            return pc
        return pc.select(unit(face_cross(pc.tri))[:, 1] < -.8)
    if key == "NoseDoor_Forward" and lod == 3:
        return distance.nose_leaf(pc)
    if key == "Chute_Bay" and lod == 3:
        return distance.chute_housing(pc, False)
    if key == "Chute_Lid" and lod == 3:
        return distance.chute_housing(pc, True)
    if key == "Light_Bay" and lod >= 2:
        return distance.landing_well(pc)
    if key == "WingBox" and lod == 3:
        return distance.wing(pc)
    if key == "MainDoor_Strut" and lod == 3:
        return distance.strut_door(pc)
    if key in ("Wheel_Main", "Wheel_Nose"):
        return hub(pc, air, lod)
    if key == "Station_Tip" and lod == 3:
        return tip_rail(pc)
    if name == "Markings":
        if lod < 3:
            return pc
        return merge(pc, [transfer(pc.select(sel)) for sel in components(pc)])
    if key == "J85" and lod >= 2:
        return rear_shell(pc, air, lod)
    if key == "J85_Feather" and lod > 1:
        return feather(pc, air, lod)
    custom = pistons(pc, key, air, lod)
    if custom is not None:
        return custom
    custom = apertures(pc, key, air, lod, lock(pc, lod, common))
    if custom is not None:
        return custom
    if key in ("Flex_Main", "Flex_Nose"):
        if lod == 3:
            band = spar(pc, 3, 49)
            return band.select([0])
        if lod == 2:
            return spar(pc, 3, 49)
    sels = components(pc)
    area = np.linalg.norm(face_cross(pc.tri), axis=1)*.5
    areas = np.array([area[i].sum() for i in sels])
    kept = []
    for idx, sel in enumerate(sels):
        n = allocation(pc, idx, lod, sels, areas)
        if key == "J85_Feather" and lod == 1 and n:
            n = 36 if int(name[-2:]) % 2 == 0 else 28
        if key == "FixedCuff" and lod >= 2:
            n = 1
        if key not in SUPPORTS and key not in ("Canopy", "Duct", "Airframe", "Glazing", "WingBox", "Fittings",
                       "SillSeal", "J85_Feather", "FixedCuff", "MainWell"):
            n = min(n, max(4, round(n * [.86, .87, .9][lod-1])))
        if not n:
            continue
        sub = pc.select(sel)
        if key == "Fittings" and idx == 19 and lod == 2:
            # Preserve the lip and bore of the short IHQ probe at the second
            # change. Collapsing its end to an edge erased the side glint.
            kept.append(collapse(sub, 98, lock(sub, lod, common), strict=0, seam=.18, quality=.000011))
            continue
        if key == "Canopy" and lod == 3 and idx == 14:
            kept.append(distance.arc(sub))
            continue
        strict = int(lod < 3 and key in ("Airframe", "Canopy", "Glazing", "WingBox", "Duct",
                       "LeadingEdgeFlap", "TrailingEdgeFlap", "Stabilator", "Aileron", "VerticalFin", "Rudder"))
        if key in ("Canopy", "Stabilator") and lod == 3:
            strict = 1
        tiny = lod == 3 and (key.startswith(("StationView", "Mirror", "FixedCuff", "Light_", "Blade_Aerial")) or
                             "Bearing" in key or "Scissor" in key)
        if tiny or lod == 2 and key.startswith("StationView"):
            n = min(n, 2 if lod == 3 else 6)
        if (n < 4 or tiny or (lod == 2 and key.startswith("StationView"))) and len(sub) > n:
            # For minute blade-like features preserve opposing facets, not
            # opaque two-sided polygons. Keep the full section at closer LODs.
            normals = unit(face_cross(sub.tri))
            first = area[sel].argmax()
            order = (-area[sel]*(1 - normals @ normals[first])).argsort()
            sub = sub.select([first] + [i for i in order if i != first][:n-1])
        elif n < len(sub):
            pins = lock(sub, lod, common)
            if lod == 3 and key in ("WingBox", "Duct"):
                pins |= border_pins(sub, .012)
            sub = collapse(sub, n, pins, strict=strict,
                           seam=(.18, .074, .02)[lod-1], quality=(.000011, .00002, .00008)[lod-1])
        if (lod >= 2 or key in ("Fittings", "SpeedBrake", "Light_Landing")) and len(sub) > max(7, n * 1.6) and key not in (
                "MainWell", "Airframe", "Duct", "VerticalFin", "WingBox", "Canopy", "Glazing"):
            # A perforated or multi-bevel fitting can reach the topological
            # minimum before a smooth skin. Retain the visible planes.
            if key in ("J85", "Wheel_Main", "Wheel_Nose") and idx == 0:
                pass
            else:
                scale = np.linalg.norm(face_cross(sub.tri), axis=1)
                sub = sub.select(np.sort(np.argsort(-scale, kind="stable")[:n]))
        kept.append(sub)
    return merge(pc, kept)
