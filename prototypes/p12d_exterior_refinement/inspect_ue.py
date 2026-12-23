# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Repeat the P-12c import, pose checks and orbit. Add registered detail pairs."""
from pathlib import Path
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from installation_tests import local

test = local("inspect_ue")
test.__file__ = __file__  # Launch this entry point in the offscreen editor.
if "--before" in sys.argv:
    os.environ["OCS_P12D_BEFORE"] = "1"
if os.environ.get("OCS_P12D_BEFORE") == "1":
    test.OUT /= "before"
    test.MODEL = test.OUT/"F5E.glb"
    test.RAW = test.MODEL.read_bytes()
    test.SHA = test.hashlib.sha256(test.RAW).hexdigest()
    test.DOC = test.json.loads(test.RAW[20:20+test.struct.unpack_from("<I",test.RAW,12)[0]])


def extra_views(rig):
    capture = rig.snap

    def shot(name, aim, direction, hfov, light, state):
        import math
        rig.light(light)
        x, y, z = direction
        eye = [1000*(a+5*v/math.hypot(*direction)) for a, v in zip(aim, direction)]
        pitch = math.degrees(math.atan2(-z, math.hypot(x, y)))
        yaw = math.degrees(math.atan2(-x, -y))
        rig.view(name, None, eye, pitch, hfov, yaw=yaw)
        rig.data["frames"][name].update(aim_rfu_m=aim, range_m=5., state=state)
        yield from capture(name)

    def snap(key):
        yield from capture(key)
        f = rig.data["frames"][key]
        original, state = f["light"], f["state"]
        if key in ("bay", "open", "lip", "keel", "brakes", "aperture"):
            rig.light(2.2)
            k = key + "_sun"
            rig.view(k, None, f["offset_rfu_mm"], f["pitch"], f["hfov"], yaw=f["yaw"])
            rig.data["frames"][k].update(aim_rfu_m=f["aim_rfu_m"], range_m=5., state=state)
            yield from capture(k)
        if key == "lip":
            for label, sign in (("port", -1), ("starboard", 1)):
                yield from shot(label, (.59*sign, 1.56, 1.55), (sign, .72, -.15), 27., 2.2, state)
            yield from shot("mark", (.46, 2.53, 1.47), (1, .08, -.06), 12., 1., state)
            yield from shot("ramp", (0, 4.8, 1.56), (.12, 1, .28), 19., 1., state)
            yield from shot("grazing", (0, 5.01, 1.54), (-.024, 1, -.035), 13., 2.2, state)
            yield from shot("profile", (0, 2.18, 1.96), (1, .01, .028), 39., 2.2, state)
            yield from shot("bearing", (-.15, 3.6, .94), (-.55, -.85, -.147), 18., 2.2, state)
            yield from shot("jetpipe", (0, -7.15, 1.68), (-.31, -1, .084), 19., 2.2, state)
        if key == "brakes":
            yield from shot("web", (-.45, -1.19, .84), (-.22, .77, -.61), 11., 1., state)
            yield from shot("pin", (.45, -1.2, .88), (.81, -.26, -.74), 22., 2.2, state)
            yield from shot("split", (2.55, -2.68, 1.32), (.42, -1, -.19), 18., 2.2, state)
        if key == "main":
            yield from shot("land", (-1.19, -2.03, 1.01), (.65, -.67, -.36), 30., 2.2, state)
        if key in ("aperture","transit","racks"):
            yield from shot("petals_"+state, (0, -7.15, 1.68), (-.31, -1, .084), 19., 2.2, state)
        if key == "keel":
            yield from shot("hook", (0, -5.09, 1.17), (-.67, -.64, -.45), 33., 2.2, state)
        rig.light(original)

    rig.snap = snap
    yield from test.inspect(rig)


if "OCS_INSPECT" in os.environ:
    import inspection_editor as rig
    rig.iterator = extra_views(rig)
else:
    test.launch()
