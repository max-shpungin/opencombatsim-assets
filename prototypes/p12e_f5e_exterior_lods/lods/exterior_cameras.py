# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""OCSParity cameras. One imported aircraft active at a time except in the line-up."""
import math
from pathlib import Path

from paths10 import dump
from reader import digest
from rigging import Sequence, fixtures
from states import state, prescription, brake_time
from readback import measure

from itinerary import (CENTER, point, size_at, select, lineup, orbit, ranges, articulation, matched, crossings)


def shots(group, levels, cfg):
    if group == "flaps":
        # Diagnostic for P-12e-02. Hold the camera and every other channel.
        for i in levels:
            for side, sign in [("L", -1), ("R", 1)]:
                for edge, aim, ray, distance in [
                    ("le", (sign*2.48, -1.45, 1.27), (sign*.9, 1., .29), 4.8),
                    ("te", (sign*1.88, -2.95, 1.20), (sign*.83, -1., .24), 4.4)]:
                    for tag, u in [("rest", 0.), ("down", 1.), ("reset", 0.)]:
                        v = point(aim, ray, distance, 42., 22., "sky", 1.76, True)
                        yield f"{edge}_{side}_{i}_{tag}", dict(v, force=i, flap_fraction=u)
        return
    if group == "retest":
        from inserts import retest
        yield from retest(cfg)
        return
    if group == "mechanical":
        from inserts import mechanical
        yield from mechanical(cfg)
        return
    schedules = dict(lineup=lineup, orbit=orbit, ranges=ranges, articulation=lambda:articulation(levels, cfg),
                     matched=lambda:matched(cfg), crossings=lambda:crossings(cfg))
    if group in schedules:
        yield from schedules[group]()
        return
    if group == "study":
        # Oversampled diagnostics, not transition sizes.
        for i in levels:
            for tag, ray, t in [("approach", (-1., .91, .29), 0.),
                                ("side", (-1., .001, .03), 0.),
                                ("plan", (-.001, .001, 1.), 25.),
                                ("belly", (-.001, .001, -1.), 25.),
                                ("aft", (.48, -1., -.35), 18.65),
                                ("bottom", (-.66, .76, -.52), 0.)]:
                v = point(CENTER, ray, 17, 54, t, "sky", 1.76, True)
                yield tag+str(i), dict(v, force=i, with_fixture=tag=="bottom")
    elif group == "compare":
        for i in levels:
            for name, eye, ray, r, fov, t, air, sky, with_fixture in [
                    ("quarter", (0., .44, 1.69), (-1., .83, .32), 16.5, 54., 0., False, "sky", False),
                    ("clean", CENTER, (-1., .26, .235), 17., 56., 22., True, "sky", False),
                    ("loaded", (0., .26, 1.82), (.66, .88, -.52), 18., 54., 0., True, "sky", True),
                    ("open", (0., 1.96, 2.), (-1., .3, .42), 6., 46., 2.6, False, "hangar", False),
                    ("flight", CENTER, (-.36, -.26, -.96), 19.5, 54., 25., True, "sky", False),
                    ("slot", (0., 1.10, 1.3), (-.48, 1., .13), 7., 39., 9., True, "sky", False),
                    ("hot", (0., -5.3, 1.65), (.67, -1., .19), 7., 42., 8.9, True, "sky", False)]:
                v = point(eye, ray, r, fov, t, sky, 1.76, air)
                yield name+str(i), dict(v, force=i, with_fixture=with_fixture)
    elif group == "packet":
        v = point((0., .44, 1.69), (-1., .83, .32), 16.5, 54., 0., "sky", 1.76, False)
        yield "ue5", dict(v, force=0, size=(768, 432))
    else:
        raise ValueError(group)


def inspect(rig, cfg, levels):
    ue = rig.ue
    from ue_illumination import place
    def sun(position, spec, tint):
        source = place(rig.scene, ue.DirectionalLight, ue.DirectionalLightComponent,
                       rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm(position),ue.Vector()))
        source.set_light_color(ue.LinearColor(*tint, 1.))
        source.set_cast_shadows(False)
        source.set_specular_scale(spec)
        return source
    bounce = sun((780,385,435), .09, (.91,.95,1.))
    fills = [sun(position, .04, (1.,1.,1.)) for position in
             ((-850,450,305),(850,-450,-305),(-250,250,850),(250,-250,-850))]
    assert digest(Path(cfg["motion"])) == cfg["motion_sha"]
    assert digest(Path(cfg["gauges"])) == cfg["gauge_sha"]
    clip = Sequence(Path(cfg["motion"]))
    equip = fixtures(rig, Path(cfg["gauges"]))
    active = None
    laws = prescription(next(iter(levels.values())).doc)
    cfg["limited"] = brake_time(clip, laws)
    for group in cfg["groups"]:
        if group in ("probe", "shading"):
            continue
        if group == "mechanical":
            from inserts import measure_shells
            measure_shells(rig, levels)
        if group == "travel":
            if active:
                active.toggle(False)
                active = None
            yield from measure(rig, clip, levels, laws, equip)
            continue
        for key, v in shots(group, levels, cfg):
            t = v["t"]
            pose = state(clip, laws, v)
            eye_range = math.dist([v*.001 for v in v["eye_rfu_mm"]], CENTER)
            projected = size_at(eye_range, v["hfov"])
            picked = select(projected, cfg["limits"])
            lod = v.get("force", picked)
            air = levels[lod]
            if active is not air:
                if active:
                    active.toggle(False)
                air.toggle(True)
                active = air
            if "offsets" in v:
                for k, offset in enumerate(v["offsets"]):
                    levels[k].place(offset)
                    levels[k].set(pose)
                    levels[k].toggle(True)
            else:
                air.set(pose)
            equip(key, v, air)
            rig.plane.set_actor_location(ue.Vector(0,0,-6000 if v["air"] else 0),False,True)
            bounce.set_intensity(v["light"]*(.79 if v["rig"] == "sky" else 0.))
            for fill in fills:
                fill.set_intensity(.265*v["light"] if v["rig"] == "hangar" else 0.)
            direction = v.get("direction", (-460,320,840))
            main = rig.lights[0][0]
            reach = 8400 if v["range_m"] < 64 else 100 * (v["range_m"]+25.)
            main.set_dynamic_shadow_distance_movable_light(reach)
            main.set_shadow_bias(.33)
            main.set_world_rotation(ue.MathLibrary.find_look_at_rotation(rig.scene.cm(direction),ue.Vector()),False,True)
            rig.light(v["light"])
            rig.view(key,None,v["eye_rfu_mm"],v["pitch"],v["hfov"],yaw=v["yaw"],size=v.get("size",(1920,1080)))
            frame = rig.data["frames"][key]
            frame.update(v, shadow_range_m=reach/100, key_direction=direction, lod=lod, screen=projected,
                         selector=picked, group=group, source=rig.data["aircraft"][str(lod)]["source"])
            yield from rig.snap(key)
            if "offsets" in v:
                for a in levels.values():
                    a.readback(t)
                    a.toggle(False)
                    a.place((0.,0.,0.))
                active = None
            else:
                air.readback(t)
            assert not any(a.log["errors"] for a in levels.values())
            if group in ("mechanical", "flaps"):
                from readback import read_one
                sample = read_one(air, laws, pose, dict(v, label=key))
                frame["degrees"] = sample["actual_deg"]
                frame["morph"] = sample["morph"]
            frame["center_m"] = eye_range
            frame["sha256"] = digest(rig.out/(key+".png"))
        dump(rig.out/"progress.json",rig.data)
