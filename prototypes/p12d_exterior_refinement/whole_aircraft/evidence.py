# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check one UE run against the tested source, portable export and v3 cameras."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import tomllib

HERE = Path(__file__).resolve().parent
OUT = HERE / "_renders"
ROOT = HERE.parents[2]
PRIOR = HERE.parent / "deflectors"
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT / "prototypes/p12c_f5e_hero_exterior"))
import report as audit

PAIRS = ("alcone","pipes","glance","tub")
EXTRA = ("ue5","rear","windshield","fin_detail","nose_raised","tail_match",
         "fixed_parked","fixed_deploy","open_ramp")


def verify_assembly(folder,out):
    audit.OUT = out
    ue = audit.read(folder/"run.json")
    doors, sweep, poses, playback = [audit.read(out/(n+".json"))
                                     for n in ("doors","motion","poses","playback")]
    model = out/"F5E.glb"
    portable = out/playback["file"]
    assert all(v["sha256"]==audit.digest(model) for v in (ue,doors,sweep,poses))
    assert playback["sha256"]==audit.digest(portable)
    assert portable.stat().st_size==playback["bytes"]
    assert not sweep["contacts"] and doors["samples_per_leaf"]==201
    assert all(v["connected_islands"]==5 and v["pivot_drift_m"]<1e-6
               for v in doors["checks"].values())
    assert list(ue["deflectors"])==["closed","half","raised","reset"]
    assert all(len(v)==2 and max(v.values())<.002 for v in ue["deflectors"].values())
    assert len(ue["poses"])==10 and all(v["checked"]==130 and v["max_cm"]<.002
                                        for v in ue["poses"].values())
    checks = ue["checks"]
    assert not checks["differences"] and not checks["missing"]
    doc, buf = audit.load(model)
    nodes = {node["name"]:node for node in doc["nodes"]}
    assert checks["nodes"]==len(nodes)==len(doc["nodes"])==playback["nodes"]+7
    assert playback["images"]==14 and checks["keys"]==16
    assert checks["motion"]==sum(bool(audit.motion(n)) for n in nodes.values())
    spec = tomllib.loads((audit.PACK/"SPEC_SHEET.toml").read_text(encoding="utf8"))
    interfaces = audit.interfaces(nodes,checks,spec)
    parts = list(audit.primitives(doc,buf,{}))
    dims, joints = audit.measure_aircraft(parts,spec["loft_profiles"][0])
    top = max(float(v[:,1].max()) for name,_,v,_ in parts if name=="Rudder")
    assert abs(top-3.032)<.0001
    assert audit.motion(nodes["Rudder"])["travel"]==[-30,30]
    dims["rudder_moving_top_m"] = round(top,5)
    repeat = audit.compare_build(doc,buf)
    result = dict(inspection_source_sha256=ue["sha256"],engine=ue["engine"],
        checks=checks,poses=ue["poses"],deflector_error_cm=ue["deflectors"],
        sweep=doors["checks"],samples_per_leaf=doors["samples_per_leaf"],
        installation_tests=sweep["tests"],playback=playback,dimensions=dims,
        sight_paths_m=joints["level_sight_d_m_by_x"],cockpit=interfaces["relative_to_eye_rfu_mm"],
        repeat=repeat)
    return result,ue,parts


def inspect(folder):
    verified,ue,_ = verify_assembly(folder,OUT)
    model = OUT/"F5E.glb"
    portable = OUT/verified["playback"]["file"]
    prior = audit.read(PRIOR/"review.json")["inspection_source_sha256"]
    evidence = HERE/"evidence"
    evidence.mkdir(exist_ok=True)
    paths = [model,portable,portable.with_suffix(".blend"),folder/"run.json",HERE/"SOURCES.md"]
    paths.extend(OUT/(n+".json") for n in ("doors","motion","poses","playback"))
    for name in PAIRS+EXTRA:
        dest = evidence/(name+".png")
        shutil.copyfile(folder/dest.name,dest)
        paths.append(dest)
    # The v3 PNGs and identical camera settings are retained on this branch.
    # Only the original capture machine needs the full local v3 runs.
    for name in PAIRS:
        before = evidence/("v3_"+name+".png")
        old = PRIOR/"_renders"/("ue6706f2ac8" if name in ("pipes","tub") else "ueeba96f772")/"detail"
        if (old/"run.json").exists():
            run = audit.read(old/"run.json")
            assert run["sha256"]==prior and run["engine"]==ue["engine"]
            assert run["frames"][name]==ue["frames"][name]
            shutil.copyfile(old/(name+".png"),before)
        else:
            saved = audit.read(HERE/"review.json")
            assert prior==saved["v3_source_sha256"]
            assert ue["engine"]==saved["engine"] and saved["cameras"][name]==ue["frames"][name]
            assert audit.digest(before)==saved["sha256"][before.relative_to(HERE).as_posix()]
        paths.append(before)
    scripts = sorted(HERE.glob("*.py"))+[PRIOR/n for n in
              ("review_glb.py","check.py","gun_deck.py","playback.py")]
    scripts.extend([HERE.parent/n for n in ("master.py","pigment.py","finish.py")])
    scripts.extend(ROOT/"tools/blender/f5e_exterior"/n for n in ("paint.py","fuselage_empennage.py"))
    result = dict(scope="F-5E 49 v4 owner review before LOD production",previous="9e2abc9",
        **verified,v3_source_sha256=prior,matched_v3_views=PAIRS,
        cameras={n:ue["frames"][n] for n in PAIRS+EXTRA},
        sha256={p.relative_to(HERE).as_posix():audit.digest(p) for p in paths},
        source_lf_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(
            p.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in scripts})
    (HERE/"review.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
    print(verified["dimensions"]["bare_source"], verified["repeat"], verified["playback"]["sha256"])


if __name__=="__main__":
    inspect(OUT/sys.argv[1]/"detail")
