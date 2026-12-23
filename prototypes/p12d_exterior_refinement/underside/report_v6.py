# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Check the complete exported aircraft and retain original UE comparison stills."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE/"_renders"
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"canopy"
WHOLE = HERE.parent/"whole_aircraft"
sys.dont_write_bytecode = True
sys.path.insert(0,str(WHOLE))
from evidence import verify_assembly, audit

PAIRS = ("joint","seam","bearing","brake_open","main_detail","shoes")
EXTRA = ("stance","gear","elbow","bend","hub","nose_detail","jack","rack","paddle",
         "aileron","edges","tail_edge","stabilator","panels","racks","neutral_edge")


def sections(parts):
    def extent(keys,x):
        faces = np.vstack([v[t] for n,m,v,t in parts if n in keys and m!="Transfers"])
        cut = audit.section(faces[:,:,[2,1,0]],x)
        def mm(q):
            return round(1000*float(np.ptp(q[:,1])),2)
        return mm(cut),mm(cut[cut[:,0]>=cut[:,0].max()-.000003])
    wing,tail = [],[]
    for x in (1.5,2.,2.5,3.,3.5,3.85):
        flap = "TrailingEdgeFlap" if x<2.55 else "Aileron"
        names = ["WingBox_R","LeadingEdgeFlap_R",flap+"_R"]
        depth,land = extent(names[2:],x)
        wing.append(dict(span_m=x,section=extent(names,x)[0],leading=extent(names[1:2],x)[0],
                         trailing_name=flap,trailing=depth,edge=land))
        assert abs(land-3.2)<.02
    for x in (.75,.8,1.,1.5,2.,2.14):
        depth,land = extent(["Stabilator_R"],x)
        tail.append(dict(span_m=x,section=depth,edge=land))
    return dict(wing_mm=wing,stabilator_mm=tail)


def retain(source,dest):
    expected = audit.digest(source)
    if not dest.exists() or audit.digest(dest)!=expected:
        shutil.copyfile(source,dest)
    assert audit.digest(dest)==expected


def inspect(folder,previous=None):
    report,run,parts = verify_assembly(folder,OUT)
    prior = audit.read(PRIOR/"review.json")
    for key in ("cockpit","sight_paths_m","installation_tests","sweep"):
        assert report[key]==prior[key],key
    assert report["checks"]["landmarks"]==prior["checks"]["landmarks"]
    assert report["dimensions"]["bare_limits"]==prior["dimensions"]["bare_limits"]
    arms = audit.read(OUT/"braces.json")
    assert arms["sha256"]==run["sha256"]
    assert arms["gear_samples"]==201 and arms["brake_samples"]==181
    assert set(run["braces"])==set(run["poses"])-{"hiked"}
    assert all(len(errors)==4 and max(errors.values())<.002 for errors in run["braces"].values())
    assert report["checks"]["motion"]==prior["checks"]["motion"]+4
    assert report["checks"]["nodes"]==prior["checks"]["nodes"]+6
    portable = OUT/report["playback"]["file"]
    paths = [OUT/"F5E.glb",portable,portable.with_suffix(".blend"),folder/"run.json",HERE/"SOURCES.md"]
    paths.extend(OUT/(n+".json") for n in ("doors","motion","poses","playback","braces"))
    evidence = HERE/"evidence"
    evidence.mkdir(exist_ok=True)
    before_sha = prior["inspection_source_sha256"]
    if previous:
        baseline = OUT/previous/"detail"
        old = audit.read(baseline/"run.json")
        assert old["sha256"]==before_sha and old["engine"]==run["engine"]
    else:
        saved = audit.read(HERE/"review.json")
        assert saved["v5_source_sha256"]==before_sha and saved["engine"]==run["engine"]
    for key in PAIRS:
        before = evidence/("v5_"+key+".png")
        if previous:
            assert old["frames"][key]==run["frames"][key]
            retain(baseline/(key+".png"),before)
        else:
            assert saved["cameras"][key]==run["frames"][key]
            assert audit.digest(before)==saved["sha256"][before.relative_to(HERE).as_posix()]
        paths.append(before)
    for key in PAIRS+EXTRA:
        dest = evidence/(key+".png")
        retain(folder/dest.name,dest)
        paths.append(dest)
    scripts = sorted(HERE.glob("*.py"))+[PRIOR/"joins.py"]
    scripts.extend(WHOLE/n for n in ("detail.py","scheme.py","evidence.py","views.py"))
    scripts.extend(HERE.parent/"deflectors"/n for n in
                   ("review_glb.py","check.py","gun_deck.py","playback.py"))
    scripts.extend(HERE.parent/n for n in ("master.py","pigment.py","finish.py"))
    scripts.extend(ROOT/"tools/blender/f5e_exterior"/n for n in
                   ("paint.py","fuselage_empennage.py","wing_paint.py","wings_gear_stores.py"))
    result = dict(scope="F-5E 49 exterior owner review v6",previous="2937d7b",**report,
        v5_source_sha256=before_sha,matched_v5_views=PAIRS,sections=sections(parts),
        linkage={k:arms[k] for k in ("gear_samples","brake_samples","groups")},
        brace_error_cm=run["braces"],cameras={n:run["frames"][n] for n in PAIRS+EXTRA},
        sha256={p.relative_to(HERE).as_posix():audit.digest(p) for p in paths},
        source_lf_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(
            p.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in scripts})
    (HERE/"review.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
    print(report["dimensions"]["bare_source"],report["playback"]["sha256"])
    print(report["repeat"])


if __name__=="__main__":
    inspect(OUT/sys.argv[1]/"detail",*sys.argv[2:])
