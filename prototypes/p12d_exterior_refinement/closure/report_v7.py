# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Check the complete exported aircraft and retain original UE comparison stills."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE/"_renders"
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"underside"
WHOLE = HERE.parent/"whole_aircraft"
sys.dont_write_bytecode = True
sys.path.insert(0,str(WHOLE))
from evidence import verify_assembly, audit

sys.path.insert(0,str(PRIOR))
from report_v6 import sections, retain

PAIRS = ("seal_left","bay_aft","jaw","cap","pipes_skin","vanes","liner","intake_axis")
EXTRA = ("ue5","racks","joint","seal_right","lift","rim","gear","swing","lands","bay_front",
         "installation","shoe","throat","direct","cases","cap_side","shoulder","inlets","vents","intake")


def portable_stats(path):
    doc,_ = audit.load(path)
    socket = doc["nodes"][47]
    assert socket["name"]=="PilotSocket_0" and "translation" in socket and "mesh" not in socket
    targets = [doc["nodes"][c["target"]["node"]]["name"] for c in doc["animations"][0]["channels"]]
    assert sorted(targets)==["GunGasDeflector_L","GunGasDeflector_R"]
    access = doc["accessors"]
    prims = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    rows = {}
    for key,width in (("TANGENT",16),("TEXCOORD_0",8)):
        ids = set()
        for p in prims:
            material = doc["materials"][p["material"]]
            used = "normalTexture" in material if key=="TANGENT" else "Texture" in json.dumps(material)
            if key in p["attributes"] and not used:
                ids.add(p["attributes"][key])
        rows[key] = dict(accessors=len(ids),logical_bytes=sum(width*access[i]["count"] for i in ids))
    aux = sum(len(m["primitives"]) for m in doc["meshes"] if m["name"].startswith("Aux"))
    return dict(primitives=len(prims),materials=len(doc["materials"]),meshes=len(doc["meshes"]),
                auxiliary_assembly_primitives=aux,
                vertices=sum(access[p["attributes"]["POSITION"]]["count"] for p in prims),
                triangles=sum(access[p["indices"]]["count"]//3 for p in prims),
                animations=len(doc["animations"]),skins=len(doc.get("skins",[])),
                targets=targets,node_47=socket,unused_by_gltf_material=rows)


def inlet_samples(base):
    # Median at the splitter end, duct join and two deeper stations, in
    # the baked 8-bit maps. These are material samples, independent of light.
    result = {}
    for name in ("Alloy","ORM"):
        with Image.open(base/"maps"/(name+".jpg")) as image:
            red = np.asarray(image)[:,:,0]
            result[name] = [float(np.median(red[y:y+420,x:x+3]))
                            for x,y in ((4027,2870),(3776,3530),(3856,3530),(3940,3530))]
    return result


def check_seal(parts,camera):
    """Mirror the v6 joint camera. Test the first front face at the old opening."""
    eye = np.array(camera["eye_rfu_mm"])*.001
    forward = np.array(camera["aim_rfu_m"])-eye
    forward /= np.linalg.norm(forward)
    right = np.array([forward[1],-forward[0],0])
    right /= np.linalg.norm(right)
    up = np.cross(right,forward)
    focal = 960/np.tan(np.deg2rad(camera["hfov"]/2))
    # Geometry is in starboard, up and station from the probe tip.
    region,seal = [],[]
    for node,mat,v,t in parts:
        a = v[t]
        lo,hi = a.min(axis=1),a.max(axis=1)
        a = a[(lo[:,1]<2.22)&(hi[:,1]>1.85)&(lo[:,2]<6.45)&(hi[:,2]>5.5)]
        if len(a):
            region.append(a)
            seal.extend([node=="Fittings" and mat=="Seal"]*len(a))
    a,b,c = np.vstack(region).transpose(1,0,2)
    e,f = b-a,c-a
    normal = np.cross(e,f)
    result = []
    for sign in (1,-1):
        transform = np.array([[sign,0,0],[0,0,1],[0,-1,0]])
        origin = transform@eye+[0,0,7.3405]
        q = origin-a
        offset = -(normal*q).sum(axis=1)
        for x,y in ((815,667),(824,636),(813,691)):
            ray = transform@(forward+((x+.5-960)*right+(540-y-.5)*up)/focal)
            dot = normal@ray
            dist = offset/np.where(abs(dot)>1e-14,dot,1)
            cross = np.cross(q,ray)
            u,v = (f*cross).sum(axis=1),-(e*cross).sum(axis=1)
            hits = np.where((dot<-1e-14)&(dist>0)&(u>=0)&(v>=0)&(u+v<=-dot))[0]
            nearest = hits[dist[hits].argmin()]
            assert seal[nearest],(sign,x,y)
            result.append((1000*(origin+dist[nearest]*ray)).round(2).tolist())
    return result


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
    assert report["checks"]["motion"]==prior["checks"]["motion"]
    assert report["checks"]["nodes"]==prior["checks"]["nodes"]
    portable = OUT/report["playback"]["file"]
    paths = [OUT/"F5E.glb",portable,portable.with_suffix(".blend"),folder/"run.json",HERE/"SOURCES.md"]
    paths.extend(OUT/(n+".json") for n in ("doors","motion","poses","playback","braces"))
    evidence = HERE/"evidence"
    evidence.mkdir(exist_ok=True)
    before_sha = prior["inspection_source_sha256"]
    previous_file = PRIOR/"_renders"/prior["playback"]["file"]
    if previous_file.exists() and audit.digest(previous_file)==prior["playback"]["sha256"]:
        v6_data = portable_stats(previous_file)
    else:
        archive = audit.read(HERE/"review.json")
        assert archive["v6_portable_sha256"]==prior["playback"]["sha256"]
        v6_data = archive["v6_portable_data"]
    samples = inlet_samples(OUT)
    for ends in samples.values():
        assert abs(ends[0]-ends[1])<6 and ends[1]>ends[2]>ends[3],ends
    stats = portable_stats(portable)
    for key,value in report["dimensions"]["bare_source"].items():
        assert stats[key]==value,key
    assert stats["node_47"]==v6_data["node_47"]
    if previous:
        baseline = OUT/previous/"detail"
        old = audit.read(baseline/"run.json")
        assert old["sha256"]==before_sha and old["engine"]==run["engine"]
        assert old["frames"]==run["frames"] and old["poses"]==run["poses"]
    else:
        saved = audit.read(HERE/"review.json")
        assert saved["v6_source_sha256"]==before_sha and saved["engine"]==run["engine"]
        assert saved["cameras"]==run["frames"]
    for key in PAIRS:
        before = evidence/("v6_"+key+".png")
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
    scripts = sorted(HERE.glob("*.py"))+[HERE.parent/"canopy"/"joins.py"]
    scripts.extend(sorted(PRIOR.glob("*.py")))
    scripts.extend(WHOLE/n for n in ("detail.py","scheme.py","evidence.py","views.py"))
    scripts.extend(HERE.parent/"deflectors"/n for n in
                   ("review_glb.py","check.py","gun_deck.py","playback.py"))
    scripts.extend(HERE.parent/n for n in ("master.py","pigment.py","finish.py"))
    scripts.extend(ROOT/"tools/blender/f5e_exterior"/n for n in
                   ("paint.py","fuselage_empennage.py","wing_paint.py","wings_gear_stores.py"))
    result = dict(scope="F-5E 49 exterior owner review v7",previous="cfbd430",**report,
        portable_data=stats,inlet_red_channel_medians=samples,v6_portable_data=v6_data,
        v6_portable_sha256=prior["playback"]["sha256"],
        seal_xyz_station_mm=check_seal(parts,run["frames"]["joint"]),
        v6_source_sha256=before_sha,matched_v6_views=PAIRS,sections=sections(parts),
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
