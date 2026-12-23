# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure v5 on the exported triangulation and match its UE views to v4."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE/"_renders"
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"whole_aircraft"
sys.dont_write_bytecode = True
sys.path.insert(0,str(PRIOR))
from evidence import verify_assembly, audit

PAIRS = ("head_on","shoulder","rear_frame")
EXTRA = ("glance","nose_match","heel","apron","open_profile","open_frame","clean")


def profiles(parts):
    """Aft, height and lateral distances are taken in the parked aircraft frame."""
    def faces(name, materials):
        return np.vstack([v[t] for n,m,v,t in parts if n == name and m in materials])

    hull = faces("Airframe",("Boot","Weathered alloy"))
    cuts = audit.section(hull,4.24).reshape(-1,2,3)
    def deck(x):
        a,b = cuts[:,0],cuts[:,1]
        hit = (a[:,0]<=x)!=(b[:,0]<=x)
        a,b = a[hit],b[hit]
        return float((a[:,1]+(x-a[:,0])*(b[:,1]-a[:,1])/(b[:,0]-a[:,0])).max())

    # Project the near side of the moving metal. Omit the fixed band, the
    # rubber seal and the axial strip where the bow goes over the top.
    hoop = faces("Canopy",("Frame","Steel"))[:,:,[0,2,1]]
    def edge(z,side):
        q = audit.section(hoop,z)
        d = q[(q[:,0]*side>.10)&(q[:,1]>5.80),1]
        return np.array([d.min(),d.max()])

    def side_curve(side):
        return np.array([edge(mm*.001,side) for mm in range(2120,2451,10)])

    line = side_curve(1)
    assert np.allclose(line,side_curve(-1),atol=.0001,rtol=0)
    rake = np.degrees(np.arctan((line[-1]-line[0])/.33))
    offsets = range(0,451,5)
    drop = [round((deck(0)-deck(mm*.001))*1000,3) for mm in offsets]
    assert max(abs(deck(mm*.001)-deck(-mm*.001)) for mm in offsets)<.001
    return dict(station_m=4.24,offset_mm=list(offsets),drop_mm=drop,
                deck_center_m=round(deck(0),6),height_mm=list(range(2120,2451,10)),
                glass_seam_d_mm=(1000*line).round(3).tolist(),from_vertical_deg=rake.round(2).tolist())


def compare_prior(run,folder,prior):
    """Verify the original v4 run, or the archived images on a fresh checkout."""
    old = PRIOR/"_renders"
    if folder:
        before = old/folder/"detail"
        captured = audit.read(before/"run.json")
        assert captured["sha256"]==prior==audit.digest(old/"F5E.glb")
        assert captured["engine"]==run["engine"]
        baseline = profiles(list(audit.primitives(*audit.load(old/"F5E.glb"))))
        for key in PAIRS:
            assert captured["frames"][key]==run["frames"][key]
            shutil.copyfile(before/(key+".png"),HERE/"evidence"/("v4_"+key+".png"))
    else:
        saved = audit.read(HERE/"review.json")
        assert saved["v4_source_sha256"]==prior and saved["engine"]==run["engine"]
        baseline = saved["v4_profiles"]
        for key in PAIRS:
            name = "evidence/v4_"+key+".png"
            assert audit.digest(HERE/name)==saved["sha256"][name]
            assert saved["cameras"][key]==run["frames"][key]
    return baseline


def inspect(folder,previous=None):
    verified,run,parts = verify_assembly(folder,OUT)
    v4 = audit.read(PRIOR/"review.json")
    for key in ("cockpit","sight_paths_m","installation_tests","sweep"):
        assert verified[key]==v4[key]
    assert verified["checks"]["landmarks"]==v4["checks"]["landmarks"]
    assert verified["dimensions"]["bare_limits"]==v4["dimensions"]["bare_limits"]
    prior = v4["inspection_source_sha256"]
    evidence = HERE/"evidence"
    evidence.mkdir(exist_ok=True)
    old = compare_prior(run,previous,prior)
    new = profiles(parts)
    assert old["deck_center_m"]==new["deck_center_m"]
    assert np.all(np.diff(new["drop_mm"])>0)
    sweep = audit.read(OUT/"motion.json")
    portable = OUT/verified["playback"]["file"]
    paths = [OUT/"F5E.glb",portable,portable.with_suffix(".blend"),folder/"run.json",HERE/"SOURCES.md"]
    paths.extend(OUT/(n+".json") for n in ("doors","motion","poses","playback"))
    paths.extend(evidence/("v4_"+n+".png") for n in PAIRS)
    for key in PAIRS+EXTRA:
        dest = evidence/(key+".png")
        shutil.copyfile(folder/dest.name,dest)
        paths.append(dest)
    scripts = sorted(HERE.glob("*.py"))+[PRIOR/n for n in
               ("detail.py","scheme.py","evidence.py","views.py")]
    scripts.extend(HERE.parent/"deflectors"/n for n in
                   ("review_glb.py","check.py","gun_deck.py","playback.py"))
    scripts.extend(HERE.parent/n for n in ("master.py","pigment.py","finish.py"))
    scripts.extend(ROOT/"tools/blender/f5e_exterior"/n for n in ("paint.py","fuselage_empennage.py"))
    result = dict(scope="F-5E 49 canopy and nose owner review v5",previous="7c5f919",**verified,
        v4_source_sha256=prior,v4_profiles=old,v5_profiles=new,matched_v4_views=PAIRS,
        fit={k:sweep[k] for k in ("sill_contact_deg","stay_engagement_m","pin_error_m","station_frames")},
        cameras={n:run["frames"][n] for n in PAIRS+EXTRA},
        sha256={p.relative_to(HERE).as_posix():audit.digest(p) for p in paths},
        source_lf_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(
            p.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in scripts})
    (HERE/"review.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
    for profile in (old,new):
        print(profile["from_vertical_deg"],[profile["drop_mm"][i] for i in (40,60,70)])
    print(verified["dimensions"]["bare_source"],verified["playback"]["sha256"])


if __name__=="__main__":
    inspect(OUT/sys.argv[1]/"detail",*sys.argv[2:])
