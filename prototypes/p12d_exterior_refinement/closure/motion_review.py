# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""One loop for inspection. Keep production motion metadata and the parked export intact."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys

from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/"underside")]
from moving_mesh import OUT, SOURCE, TARGET, assemble, digest
from brace import solve

FPS = 30
DURATION = 46
# Conversion of local Blender RFU transforms to glTF X right, Y up, -Z forward.
TO_GL = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))
TO_RF = TO_GL.transposed()
HUB = {"Wheel_Main_L":2,"Wheel_Main_R":2,"Wheel_Nose":3}
EXTRA = set(HUB)|{"Compressor_L","Compressor_R","Hook_arm","Starter_leaf","AoA_Port"}


def driver():
    # The existing assembly sweep runs on import. Redirect its output to
    # a private copy so the original UE inspection files stay frozen.
    tmp = OUT/"motion_build"
    (tmp/"_renders").mkdir(exist_ok=True,parents=True)
    shutil.copyfile(OUT/"F5E.glb",tmp/"_renders"/"F5E.glb")
    spec = importlib.util.spec_from_file_location("review_sweep",
                              HERE.parents[1]/"p12c_f5e_hero_exterior"/"sweep.py")
    run = importlib.util.module_from_spec(spec)
    run.__file__ = str(tmp/"sweep.py")
    spec.loader.exec_module(run)
    baseline = json.loads((HERE/"review.json").read_bytes())
    assert baseline["inspection_source_sha256"]==run.report["sha256"]
    assert baseline["playback"]["sha256"]==digest(SOURCE)
    return run


def ease(t,a,b):
    f = min(1,max(0,(t-a)/(b-a)))
    return f*f*(3-2*f)


def pose(run,t):
    def pulse(a,b,c,d):
        return ease(t,a,b)-ease(t,c,d)
    # Nose oleo. Carry the root around the two main tyre contact patches.
    hike = pulse(10.8,12.2,13.3,14.7)
    pitch = math.radians(3.66432566*hike+.00750155*hike*(1-hike))
    rise = .13162462*hike+.00040416*hike*(1-hike)
    p = {"F5E_1986":Matrix.Translation((0,0,rise))@Matrix.Rotation(pitch,4,"X")}
    p.update(run.hike(hike))
    p.update(run.canopy(pulse(.3,2.1,3.15,4.95)))
    # The original static pose solver points Z along the stay. Its choice
    # of up vector flips at vertical. Carry the parked clocking through
    # that position so neither cylinder rolls when the canopy opens.
    for side in "LR":
        stay,rod = "Stay_"+side,"Piston_"+side
        a = run.rest[rod].translation-run.rest[stay].translation
        b = p[rod].translation-p[stay].translation
        rotation = a.rotation_difference(b).to_matrix().to_4x4()
        for n in (stay,rod):
            p[n] = Matrix.Translation(p[n].translation)@rotation@run.rest[n].to_3x3().to_4x4()
    # Split the two J85 sweeps in time so the differences can be read from aft.
    p.update(run.aux(pulse(5.25,6.65,9.35,10.75)))
    p.update(run.nozzles(1-pulse(6,7.65,8.7,10.35),1-pulse(6.8,8.45,9.5,11.15)))
    # Parked gear doors are open. The leg folds first on retraction.
    # Undo this order on extension. Evaluate the two-link knee continuously.
    fraction = pulse(15,20,34,39)
    p.update(run.gear(fraction))
    for side,letter in ((-1,"L"),(1,"R")):
        leg = "LandingGear_Main_"+letter
        p.update(solve(side,p[leg],run.rest[leg],run.laws["UpperSideBrace_"+letter]))
    for n in run.group("GunGasDeflectors"):
        p[n] = run.rotate(n,run.laws[n]["travel"][1]*pulse(19.85,20.65,21.6,22.4))
    tail = -17*pulse(21.7,22.9,23.45,24.55)+5*pulse(24.55,25.1,25.65,26.25)
    yaw = 30*(pulse(22.4,23.4,23.8,24.8)-pulse(24.8,25.8,26.2,27.2))
    left = pulse(23.4,24.4,24.85,25.85)
    right = pulse(25.85,26.85,27.3,28.3)
    p.update(run.surfaces(tail,yaw,24*pulse(26.7,28.3,30.25,31.85),
                          20*pulse(27.25,28.85,30.8,32.4),
                          25*left-35*right,25*right-35*left))
    p.update(run.brakes(45*pulse(29.75,31.35,32.65,34.25)))
    values = {n:TO_GL@m@TO_RF for n,m in p.items()}
    # Review-only secondary movements. Neither the rates nor the added
    # pivots describe a runtime binding or a real release schedule.
    for name,revs in HUB.items():
        values[name] = Matrix.Rotation(-math.tau*revs*ease(t,10.1,14.9),4,"X")
    for name,lag in (("Compressor_L",0),("Compressor_R",.55)):
        values[name] = Matrix.Rotation(-math.tau*2*ease(t,4.95+lag,12.35+lag),4,"Z")
    values["Starter_leaf"] = Matrix.Rotation(-math.radians(38)*pulse(4.65,5.45,6.5,7.3),
                                              4,Vector((0,.017,1)))
    # First shoe contact with the v7 tyre plane. This is a visual end stop.
    values["Hook_arm"] = Matrix.Rotation(math.radians(34.95441)*pulse(39.45,41.45,43.05,45.05),4,"X")
    # The port vane mesh already has a separate name but its origin is
    # the aircraft datum. Turn it around the stem, leaving its foot fixed.
    hub = Vector((-.4992,1.5397,-3.366))
    angle = math.radians(12*pulse(21.7,22.9,23.45,24.55)-5*pulse(24.55,25.1,25.65,26.25))
    values["AoA_Port"] = Matrix.Translation(hub)@Matrix.Rotation(angle,4,"X")@Matrix.Translation(-hub)
    return values


def bake(run):
    tracks = {}
    for frame in range(FPS*DURATION+1):
        t = frame/FPS
        for name,matrix in pose(run,t).items():
            xyz,q,scale = matrix.decompose()
            assert max(abs(v-1) for v in scale)<1e-5
            for kind,v in (("translation",xyz),("rotation",q)):
                rows = tracks.setdefault((name,kind),[])
                if rows and kind=="rotation" and rows[-1].dot(v)<0:
                    v.negate()
                rows.append(v)
    # Retain each boundary of a hold, including the last frame, and remove
    # channels with no displacement. Reuse identical time arrays on export.
    result = {}
    for key,rows in tracks.items():
        assert len(rows)==FPS*DURATION+1
        changed = [i for i in range(1,len(rows)) if tuple(rows[i])!=tuple(rows[i-1])]
        if not changed:
            continue
        frames = sorted({0,len(rows)-1,*changed,*(i-1 for i in changed)})
        data = []
        for i in frames:
            v = rows[i]
            data.append((v.x,v.y,v.z,v.w) if key[1]=="rotation" else tuple(v))
        result[key] = ([i/FPS for i in frames],data)
    driven = {n for n in run.laws if n not in run.group("Stations")}
    helpers = set(run.sliders)|{"Stay_L","Stay_R","Piston_L","Piston_R","F5E_1986"}
    assert {n for n,k in result}==driven|helpers|EXTRA
    return result


if __name__=="__main__":
    run = driver()
    result = bake(run)
    split = assemble(result)
    print("MOVING",len(result),len(set(n for n,k in result)),split,TARGET,digest(TARGET))
