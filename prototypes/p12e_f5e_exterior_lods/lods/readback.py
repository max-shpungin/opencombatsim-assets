# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read signed angles from the imported rig and verify reset and stops."""
import math

from states import (CHECK, DOORS, GEAR, WEIGHTS, BELLS, AUX, angle, state, travel)
from rigging import error
from paths10 import dump


def read_one(air, laws, pose, row):
    label = row["label"]
    air.readback(label)
    assert not air.log["errors"], air.log["errors"]
    actual = {}
    for key in CHECK:
        axis = laws[key]["axis"]
        value = pose[key, "rotation"]
        target = angle(axis, value)
        t = air.measured(key)
        r = t.rotation
        seen = angle(axis, [-r.x, -r.z, -r.y, r.w])
        assert abs(seen-target) < .00015, (key, label, seen, target)
        actual[key] = round(seen, 6)
    weights = {}
    for n in WEIGHTS:
        weights[n] = air.parts[n].get_morph_target(air.tyres[n]["target"])
        assert abs(weights[n]-pose[n,"weights"][0]) < .00001
    parent = air.measured("TailplanePivot")
    diff = error(parent, air.tree["TailplanePivot"])
    assert diff[0] < .001 and diff[1] < .00001 and diff[2] < .00001
    assert max(abs(getattr(parent.rotation, c)) for c in "xyz") < .00001
    return dict(input=row, actual_deg=actual, morph=weights, pivot_error=diff)


def within(a, b):
    assert abs(a-b) < .0002, (a, b)


def validate(rows, laws):
    extrema = {n: [f(r["actual_deg"][n] for r in rows) for f in (min,max)] for n in CHECK}
    for n, (lo, hi) in extrema.items():
        a, b = sorted(laws[n]["travel"])
        within(a, lo)
        within(b, hi)
        within(rows[0]["actual_deg"][n], rows[-1]["actual_deg"][n])
    named = {r["input"]["label"]:r["actual_deg"] for r in rows}
    for t in [0, 16.5, 18, 21, 34, 36, 38, 41, 118]:
        r = named[f"cycle_{t:g}"]
        for door in DOORS:
            expect = 0 if t in (21,34) else laws[door]["rest_degrees" if t in (0,41,118) else "open_degrees"]
            within(r[door], expect)
        if t in (0, 21, 34, 41, 118):
            for gear, stop in zip(GEAR, (94, -107, 107)):
                within(r[gear], stop if t in (21, 34) else 0.)
    for s, other in [("L", "R"), ("R", "L")]:
        single = named["isolated_"+s]
        for i in range(32):
            within(single[f"J85_Feather_{s}_{i:02}"], -7.5)
            within(single[f"J85_Feather_{other}_{i:02}"], 0.)
        for tag, expected in [("limited", 30.), ("clean", 45.)]:
            within(named[tag]["SpeedBrake_"+s], expected)
        for sign, turn in [("1", "L"), ("-1", "R")]:
            r = named["split_"+sign]
            within(r["Stabilator_"+s], -17 if s == turn else 5)
            within(r["Aileron_"+s], 14 if s == turn else -18.5)
    for k in WEIGHTS:
        within(rows[0]["morph"][k], rows[-1]["morph"][k])
        within(max(x["morph"][k] for x in rows), 1.)
    return extrema


def measure(rig, clip, levels, laws, equip):
    results = rig.data["motion"] = {}
    for lod, air in levels.items():
        air.place((0., 0., 0.))
        air.toggle(True)
        readings = []
        for i, row in enumerate(travel(clip, laws)):
            pose = state(clip, laws, row)
            air.set(pose)
            key = f"motion{lod}_{i}"
            equip(key, row, air)
            yield
            readings.append(read_one(air, laws, pose, row))
        ext = validate(readings, laws)
        dump(rig.out/f"lod{lod}"/"travel.json", readings)
        results[lod] = dict(states=len(readings), signed_degrees=ext,
                            sampled_nodes=len(CHECK), reads=len(readings)*len(CHECK),
                            parts_or_sockets=air.log["tests"],
                            mounted=sum(bool(r["input"].get("with_fixture")) for r in readings),
                            tire_reads=3*len(readings))
        rig.ue.log(f"Verified {len(readings)} motion states on LOD{lod}")
        air.toggle(False)
