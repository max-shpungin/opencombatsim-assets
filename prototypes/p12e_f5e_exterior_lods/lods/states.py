# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pose-only replay. Source motion is the approved inspection file.

All pose overrides are ordinary signed joint commands from the Track A
interface. Grouped actuators are sampled with their rods, never scaled.
"""
import json
import math

DOORS = ["NoseDoor_Forward", "NoseDoor_Aft", "TrunnionDoor_L", "TrunnionDoor_R",
         "MainDoor_Inboard_L", "MainDoor_Inboard_R"]
GEAR = ["LandingGear_Nose", "LandingGear_Main_L", "LandingGear_Main_R"]
FLIGHT = [name+"_"+s for name in ("Stabilator", "Aileron", "LeadingEdgeFlap",
          "TrailingEdgeFlap", "GunGasDeflector", "SpeedBrake") for s in "LR"] + ["Rudder"]
AUX = [f"Aux_{s}_{i}" for s in "LR" for i in range(8)]
BELLS = [f"J85_Feather_{s}_{i:02}" for s in "LR" for i in range(32)]
CHECK = ["Canopy"] + DOORS + GEAR + FLIGHT + AUX + BELLS
WEIGHTS = ["Carcass_Main_L", "Carcass_Main_R", "Carcass_Nose"]


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def angle(axis, quaternion):
    q = quaternion
    if q[3] < 0:
        q = [-v for v in q]
    return math.degrees(2*math.atan2(dot(q[:3], axis)/math.hypot(*axis), q[3]))


def prescription(doc):
    return {n["name"]: json.loads(n["extras"]["ocs_motion"]) for n in doc["nodes"]
            if n.get("extras", {}).get("ocs_motion")}


def command(law, v):
    assert min(law["travel"]) <= v <= max(law["travel"])
    half = math.radians(v)*.5
    d = math.sin(half)/math.hypot(*law["axis"])
    return tuple(x*d for x in law["axis"])+(math.cos(half),)


def brake_time(clip, laws):
    # Solve for the 30-degree stop in the recorded actuator trajectory.
    low, high = 29.65, 31.4
    for _ in range(32):
        mid = (low+high)*.5
        n = "SpeedBrake_L"
        v = angle(laws[n]["axis"], clip.pose(mid)[n, "rotation"])
        if v < 30:
            low = mid
        else:
            high = mid
    assert abs(v-30) < 1.e-5
    return mid


def state(clip, laws, row):
    t = row["t"]
    values = clip.pose(t, row.get("clip", 0))
    if row.get("steady", True):
        # Render every level around the same parked bounds. Remove only
        # the inspection clip's aircraft-wide demonstration pitch/translation.
        for attr in ("rotation", "translation"):
            values.pop(("F5E_1986", attr), None)
    if "asymmetric" in row:
        v = row["asymmetric"]
        for sign, side in ((1, "L"), (-1, "R")):
            a = (1+v*sign)*.5
            for n, rotation in [("Aileron_"+side, -18.5 + 32.5*a),
                                ("Stabilator_"+side, 5 - 22*a)]:
                values[n, "rotation"] = command(laws[n], rotation)
    if "flap_fraction" in row:
        # Isolate the four skin joints with all other poses fixed at cruise.
        for n in FLIGHT:
            if "EdgeFlap_" in n:
                a, b = laws[n]["travel"]
                values[n, "rotation"] = command(laws[n], a + row["flap_fraction"]*(b-a))
    if "single" in row:
        side = row["single"]
        vals = clip.pose(7.65 if side == "L" else 8.45)
        for (n, field), x in vals.items():
            if n.startswith(tuple(f"{base}_{side}_" for base in ("PetalJack", "PetalRod", "J85_Feather"))):
                values[n, field] = x
    if "tire" in row:
        for n in WEIGHTS:
            values[n, "weights"] = [row["tire"]]
    return values


def travel(clip, laws):
    """Key and intermediate poses. Both stow and extension, then rest."""
    checks = [0., .12, .5, 1., 1.6, 2.1, 2.6, 3.5, 4.15, 5.,
              5.9, 6.25, 6.65, 7., 7.65, 8., 8.45, 8.9, 9.6, 10., 10.5, 11., 11.9,
              12.5, 14.9, 15., 15.38, 15.67, 16.06, 16.5, 16.9, 17., 17.5, 18.,
              18.5, 18.6, 18.8, 18.97, 19., 19.34, 19.8, 20.17, 20.59, 20.95,
              21., 21.33, 21.6, 22., 22.8, 22.9, 23.4, 24.4, 25.1, 25.8, 26.85,
              27.4, 28.3, 28.85, 29.65, 30.25, 31., 31.35, 32., 33., 33.65, 34.,
              34.35, 35., 35.8, 36., 36.2, 36.5, 37., 38., 39., 40., 40.59,
              41., 41.69, 42., 46.7, 47.3, 48.8, 49.62, 51., 53.7, 82., 90.9, 97., 118.]
    for t in checks:
        yield dict(label=f"cycle_{t:g}", t=t, with_fixture=(15 <= t <= 22 or 34 <= t <= 42))
    for sign in [-1, -.5, 0, .5, 1]:
        yield dict(label=f"split_{sign:g}", t=22.8, asymmetric=sign, with_fixture=True)
    for side in "LR":
        yield dict(label="isolated_"+side, t=0., single=side)
    for w in [0, .25, .5, .75, 1, .5, 0]:
        yield dict(label=f"rubber_{w:g}", t=0., tire=w)
    yield dict(label="limited", t=brake_time(clip, laws), with_fixture=True)
    yield dict(label="clean", t=32.)
    yield dict(label="reset", t=0., clip=2)
