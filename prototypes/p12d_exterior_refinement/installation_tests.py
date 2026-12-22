# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Run the P-12c checks verbatim with task-relative I/O in P-12d."""
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "p12c_f5e_hero_exterior"
OUT = HERE / "_renders"


def local(name):
    # The original scripts locate working data relative to __file__ at import.
    # Only redirect that anchor. The loader reads the original, tracked file.
    spec = importlib.util.spec_from_file_location("p12c_" + name, BASE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(HERE / (name + ".py"))
    spec.loader.exec_module(module)
    return module


def detail_checks(run):
    """Check the additional fittings against the imported working triangles."""
    sys.path.insert(0, str(HERE.parents[1]/"tools/blender"))
    from f5e_exterior.fuselage_empennage import nose_section
    from mathutils.bvhtree import BVHTree

    result = {"sha256": run.report["sha256"]}
    # Compare each outer muzzle vertex to the uncut elliptical gun deck,
    # where d < 2.58 and the later collar blend has not yet begun.
    for side,sign in (("L",-1),("R",1)):
        offsets = []
        for x,y,z in run.geom["Fittings"][0]:
            d = 7.3405-y
            if not (2.403<d<2.544 and sign*x>.1 and z>1.28):
                continue
            width,bottom,top = nose_section(d)
            h = (top-bottom)/2
            radial = ((x/width)**2 + ((z-bottom-h)/h)**2)**.5
            offsets.append((1/radial-1)*(x*x+(z-bottom-h)**2)**.5)
        assert offsets and min(offsets)>0
        result["muzzle_"+side] = dict(samples=len(offsets), minimum_radial_inset_mm=1000*min(offsets))
    result["aft_seats"] = {}
    for name in ("Fittings_Hook","Fittings_StarterDoor"):
        hits = run.base[name].overlap(run.base["Airframe"])
        assert hits
        result["aft_seats"][name] = len(hits)
    assert not run.base["Fittings_Hook"].overlap(run.base["Fittings_StarterDoor"])
    # Isolate the three two-ear clevises from the nose gear's own axle.
    points,tris = run.geom["NoseBearing"]
    low = [t for t in tris if max(points[i].z for i in t)<1.09]
    bearing = BVHTree.FromPolygons(points,low,all_triangles=True)
    count = 0
    for i in range(101):
        pose = run.gear(i/100)
        for k in ["LandingGear_Nose",*run.sliders]:
            assert not bearing.overlap(run.tree(k,pose)),(i,k)
            count += 1
    result["nose_journal_to_leg_checks"] = count
    # Fit at the two sides of the flap split using the bearing cylinder
    # centres, independent of the angular sample order.
    for side,sign in (("L",-1),("R",1)):
        for name in ("TrailingEdgeFlap_","Aileron_"):
            node = name+side
            distances = []
            for i in range(61):
                angle = i/3 if name.startswith("Trailing") else i-35
                pose = {node:run.rotate(node,angle)}
                hit = run.tree(node,pose).ray_cast((sign*2.55,-2.6795,1.33),
                          (sign*(1 if name.startswith("Aileron") else -1),0,0),.02)
                assert hit[0] is not None,(node,i)
                distances.append(1000*hit[3])
            result[node+"_end_at_pin_mm"] = [min(distances),max(distances)]
    print("Additional checks",result)
    (OUT/"detail_checks.json").write_text(json.dumps(result,indent=2))


if __name__ == "__main__":
    run = local("sweep")
    if "Fittings_Hook" in run.geom:
        detail_checks(run)
