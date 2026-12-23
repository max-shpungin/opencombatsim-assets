# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12-audit only. Run from the repo root. No asset export or editor save."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HARNESS = HERE.parent / "ue5_harness"
sys.path[:0] = [str(HARNESS), str(ROOT / "tools/proto")]
from inspect_f5 import inputs, fixtures

BASELINE = json.loads((HERE.parent / "pue1_ue5_inspection/baseline.json").read_bytes())["inputs"]
SOURCES = {k: BASELINE[k] for k in fixtures()}


def launch():
    from ue5_env import resolve_ue5_root
    out = HERE / "_renders" / ("ext" + uuid.uuid4().hex[:9]) / "detail"
    out.mkdir(parents=True)
    print(out, flush=True)
    command = [resolve_ue5_root()["editor_cmd"], str(HARNESS / "OCSParity.uproject"),
               "-ExecutePythonScript=" + str(Path(__file__).resolve()), "-RenderOffscreen",
               "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
               "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput", "-NoTextureStreaming", "-NoAnalytics"]
    with (out / "editor.log").open("wb") as log:
        subprocess.run(command, env=dict(os.environ, OCS_INSPECT=str(out)),
                       stdout=log, stderr=subprocess.STDOUT, timeout=1200, check=True)
    assert inputs() == SOURCES
    assert b"Failed to compile Material" not in (out / "editor.log").read_bytes()
    data = json.loads((out / "run.json").read_bytes())
    for name in data["frames"]:
        print(name, hashlib.sha256((out / (name + ".png")).read_bytes()).hexdigest())


def check_import(rig):
    ue = rig.ue
    by_name = {a.get_actor_label(): a.get_component_by_class(ue.SceneComponent)
               for a in rig.actors.get_all_level_actors()}
    nodes = {}
    for key in ("p12a", "p12b"):
        raw = fixtures()[key].read_bytes()
        doc = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])
        names = [n["name"] for n in doc["nodes"]]
        parents = {names[i]: n["name"] for n in doc["nodes"] for i in n.get("children", [])}
        checks = dict(nodes=len(names), missing=[], motion=0, differences=[], max_drift_cm=0., landmarks_cm={})
        for n in doc["nodes"]:
            name = n["name"]
            nodes[name] = n
            c = by_name.get(name)
            if not c:
                checks["missing"].append(name)
                continue
            if name in parents and c.get_attach_parent() != by_name.get(parents[name]):
                checks["differences"].append([name, "parent"])
            x, y, z = n.get("translation", (0, 0, 0))
            error = math.dist(rig.scene.position(c.relative_location), [100*x, 100*z, 100*y])
            checks["max_drift_cm"] = max(checks["max_drift_cm"], error)
            if error > .001 or rig.scene.position(c.relative_scale3d) != [1, 1, 1]:
                checks["differences"].append([name, "scale or translation"])
            if name.startswith(("Station_", "PilotSocket", "Tailplane", "LandingGear_", "Rudder")):
                checks["landmarks_cm"][name] = rig.scene.position(c.get_world_location())
            value = n.get("extras", {}).get("ocs_motion")
            if value:
                user = c.get_asset_user_data_of_class(ue.InterchangeUserData)
                tags = {str(k): str(v) for k, v in user.get_editor_property("metadata").items()} if user else {}
                if tags.get("ocs_motion") == value:
                    checks["motion"] += 1
                else:
                    checks["differences"].append([name, "ocs_motion"])
        rig.data["imports"][key]["checks"] = checks
    return by_name, nodes


def pose(ue, actors, nodes, commands):
    # Apply source-local rotations to imported components only. Swapping Y and Z
    # changes handedness, so the imaginary part of the quaternion changes sign.
    for name, n in nodes.items():
        spec = json.loads(n.get("extras", {}).get("ocs_motion", "{}"))
        group = spec.get("group")
        if group not in commands:
            continue
        u = commands[group]
        angle = math.radians(abs(u) * spec["travel"][int(u >= 0)])
        c = actors[name]
        a, b, d, w = n.get("rotation", (0, 0, 0, 1))
        if "jack" in spec:
            ox, oy, oz = spec["jack"]["origin"]
            px, py, pz = spec["jack"]["pin"]
            y = oy + py*math.cos(angle) - pz*math.sin(angle)
            z = oz + py*math.sin(angle) + pz*math.cos(angle)
            half = math.atan2(-y, z)/2
            x, yq, zq, real = math.sin(half), 0, 0, math.cos(half)
            if spec.get("extend"):
                span = math.hypot(ox+px, y, z) / math.hypot(ox+px, oy+py, oz+pz)
                c.set_relative_scale3d(ue.Vector(1, span, 1))
        else:
            i, j, k = [v*math.sin(angle/2) for v in spec["axis"]]
            t = math.cos(angle/2)
            x, yq, zq, real = (w*i+a*t+b*k-d*j, w*j+b*t+d*i-a*k,
                               w*k+d*t+a*j-b*i, w*t-a*i-b*j-d*k)
        c.set_relative_rotation(ue.Quat(-x, -zq, -yq, real).rotator(), False, True)


def inspect(rig):
    ue = rig.ue
    rig.initialize()
    actors, nodes = check_import(rig)
    rig.data["inputs"] = SOURCES
    rig.light(1.)
    state = {}
    hidden = []

    def shot(name, aim, direction, fov, distance=5.):
        # Right, forward, up in metres. Distance to a named feature, not to origin.
        eye = [p + distance*v/math.hypot(*direction) for p, v in zip(aim, direction)]
        x, y, z = direction
        pitch = math.degrees(math.atan2(-z, math.hypot(x, y)))
        yaw = math.degrees(math.atan2(-x, -y)) if x or y else 90.
        rig.view(name, None, [1000*v for v in eye], pitch, fov, yaw=yaw,
                 hide=[actors[k] for k in hidden])
        if name == "tandem":
            rig.lens.clear_hidden_components()
            for key in hidden:
                rig.lens.hide_component(actors[key])
        rig.data["frames"][name].update(aim_rfu_m=aim, range_m=distance, pose=dict(state),
                                       hidden=list(hidden), px_per_m_at_aim=round(960/distance/math.tan(math.radians(fov/2)), 2))
        yield from rig.snap(name)

    yield from shot("plan", (0, 0, 1.5), (0, 0, 1), 12., 76.)
    yield from shot("front", (0, 0, 1.85), (0, 1, 0), 10., 52.)
    yield from shot("ue5", (-.48, 1.7, 1.67), (-1, .68, .29), 60.)
    yield from shot("nose", (0, 4.98, 1.42), (1, .04, .15), 57.)
    yield from shot("guns", (0, 5.04, 1.5), (.25, 1, .32), 22.)
    yield from shot("inlet", (-.67, 1.11, 1.49), (-.08, 1, .035), 14.)
    yield from shot("lip", (-.62, 1.07, 1.51), (-.68, 1, .18), 21.)
    yield from shot("nosegear", (0, 3.52, .76), (1, .4, -.11), 36.)
    yield from shot("tail", (0, -5.65, 2.4), (-1, -.43, .4), 73.)
    yield from shot("exhaust", (0, -7.22, 1.66), (.075, -1, .02), 18.)
    hidden.append("NozzleBlanks")
    yield from shot("uncapped", (0, -7.22, 1.66), (.075, -1, .02), 18.)
    hidden.append("Airframe")
    yield from shot("cores", (0, -7.22, 1.66), (.075, -1, .02), 18.)
    hidden.clear()
    rig.plane.set_actor_location(ue.Vector(0, 0, -6000), False, True)
    yield from shot("wing", (2.25, -2.12, 1.33), (.48, -.87, .65), 52.)
    rig.light(1.65)
    yield from shot("stations", (0, -1.72, 1), (0, .08, -1), 87.)
    yield from shot("main", (-1.33, -1.94, .86), (-.25, .52, -.75), 38.)
    state.update(Slats=1, Flaps=1, Roll=1, Brakes=1)
    pose(ue, actors, nodes, state)
    yield from shot("brakes", (0, -1.42, .9), (.11, .73, -1), 29.)
    hidden.append("Airframe")
    yield from shot("wells", (0, -1.62, .98), (-.29, .52, -1), 51.)
    hidden.clear()
    rig.light(1.)
    yield from shot("deflected", (2.25, -2.12, 1.33), (.48, -.87, .65), 52.)
    state.update(Slats=0, Flaps=0, Roll=0, Brakes=0, Gear=1, NoseDoors=1)
    pose(ue, actors, nodes, state)
    rig.light(1.65)
    yield from shot("racks", (0, -1.72, 1), (0, .54, -1), 87.)
    rig.light(1.)
    # Overlay the protected P-11 cockpit against the *unchanged* E rear tooling.
    # In the E frame the F probe is 1.067 m further forward. No F skin exists.
    state = {k: 0 for k in state}
    pose(ue, actors, nodes, state)
    rig.cockpit["Scene"].set_relative_location(ue.Vector(275.75, 0, 217.8), False, True)
    for c in rig.models.values():
        c.set_visibility(True)
    hidden.extend(["Glazing", "RecessLiner"])
    rig.data["tandem_eyes_cm"] = {k: rig.scene.position(rig.cockpit[k].get_world_location())
                                  for k in ("Shell_Front", "Shell_Rear")}
    yield from shot("tandem", (0, 2.16, 2.14), (-1, -.14, .4), 50.)
    (rig.out / "run.json").write_text(json.dumps(rig.data, indent=2))


if __name__ == "__main__":
    assert inputs() == SOURCES
    if "OCS_INSPECT" in os.environ:
        # Use the P-UE1 tick, capture rig and import pipeline for this shot list.
        import inspection_editor as rig
        rig.iterator = inspect(rig)
    else:
        launch()
