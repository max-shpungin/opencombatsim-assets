# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check both source assemblies and export original P-12d editor evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tomllib

import numpy as np

sys.dont_write_bytecode = True
from installation_tests import BASE, HERE, OUT, local

report = local("report")
read, digest = report.read, report.digest
PAIRS = ("open_sun", "lip", "mark", "web", "hook", "jetpipe")
ALSO = ("ue5", "bay_sun", "grazing", "starboard", "bearing", "land", "pin", "split",
        "petals_mid", "petals_stowed", "petals_deploy")


def inventory(doc):
    parent = {doc["nodes"][i]["name"]: n["name"] for n in doc["nodes"] for i in n.get("children",[])}
    return {n["name"]: dict(parent=parent.get(n["name"]), fields={
        k:v for k,v in n.items() if k not in ("mesh","children")}) for n in doc["nodes"]}


def labels(doc,buf):
    """Test the UV determinant of each actual small transfer after export."""
    def values(index):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        assert "byteStride" not in view
        t = {5126:"<f4",5121:"u1",5123:"<u2",5125:"<u4"}[a["componentType"]]
        n = {"SCALAR":1,"VEC2":2}[a["type"]]
        return np.frombuffer(buf,t,count=a["count"]*n,
            offset=view.get("byteOffset",0)+a.get("byteOffset",0))
    counts = {}
    for node in doc["nodes"]:
        if "mesh" not in node or node["name"]=="Markings":
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if doc["materials"][prim["material"]]["name"] != "Transfers":
                continue
            uv = values(prim["attributes"]["TEXCOORD_0"]).reshape(-1,2).astype(float)
            a,b,c = uv[values(prim["indices"]).reshape(-1,3)].transpose(1,0,2)
            cross = np.linalg.det(np.stack([b-a,c-a],axis=1))
            # glTF stores the top row at v=0.
            assert np.all(cross<0), (node["name"],cross.max())
            counts[node["name"]] = len(cross)
    assert set(counts)=={"Airframe","WingBox_L","WingBox_R","TrailingEdgeFlap_L","TrailingEdgeFlap_R"}
    return counts


def bores(parts):
    clear = {}
    for side,sign in [("L",-1),("R",1)]:
        tri = np.vstack([v[t] for name,_,v,t in parts if name=="SpeedBrake_"+side])
        clear[side] = [sum(not report.crossings(tri,1,sign*(.289+(i+.5)*.327/4+offset),
                             8.236+(j+.5)*.692/8) for i in range(4) for j in range(8))
                       for offset in (0,.019,.03)]
        assert clear[side]==[32,32,0],clear
    return clear


def compare(before,after,freeze):
    prior = read(before/"run.json")
    latest = read(after/"run.json")
    assert prior["engine"]==latest["engine"] and prior["frames"]==latest["frames"]
    assert not prior["checks"]["missing"] and not prior["checks"]["differences"]
    old = OUT/"before"
    assert prior["sha256"]==digest(old/"F5E.glb")==read(old/"poses.json")["sha256"]
    assert read(old/"poses.json")["samples"]==read(OUT/"poses.json")["samples"]
    d0,b0 = report.load(old/"F5E.glb")
    d1,b1 = report.load(OUT/"F5E.glb")
    n0,n1 = inventory(d0), inventory(d1)
    assert all(n1[k]==v for k,v in n0.items())
    assert set(n1)-set(n0)=={"Fittings_Hook","Fittings_StarterDoor"}
    assert not any(m.get("doubleSided") and m.get("alphaMode")!="BLEND" for m in d1["materials"])
    spec = tomllib.loads((report.PACK/"SPEC_SHEET.toml").read_text(encoding="utf8"))
    norm = {}
    previous = list(report.primitives(d0,b0,norm))
    original,_ = report.measure_aircraft(previous,spec["loft_profiles"][0])
    current = list(report.primitives(d1,b1))
    verified = report.collect(after,True)
    regression = verified["measurements"]
    details = read(OUT/"detail_checks.json")
    assert details["sha256"]==latest["sha256"]
    regression.update(detail_checks=details,unchanged_named_nodes=len(n0),
                      node_comparison="Parent, local transform and extras. Both samples files match in all ten states.",
                      new_fixed_nodes=sorted(set(n1)-set(n0)))
    dims = regression["dimensions"]
    assert original["measured_m"]==dims["measured_m"]
    assert abs(dims["sections"]["6.1"]["delta_mm"][0]) < 3
    assert all(v["max_corner_to_face_deg"] < 5 for v in regression["joints"]["brake_normals"].values())
    refs = read(BASE/"production_review.json")["sha256"]
    inputs = verified["inputs"]
    inputs.update(base="P-12c eeaf8cb on proto/p-12d with P-UE1, P-11a and P-12-audit",
                  baseline_sha256=prior["sha256"], baseline_review_sha256=refs["_renders/F5E.glb"],
                  baseline_editor_png_sha256={k+".png":digest(before/(k+".png")) for k in prior["frames"]})
    for path in [*BASE.glob("*.py"), report.AUDIT/"measure.py"]:
        inputs["source_lf_sha256"][path.relative_to(report.ROOT).as_posix()] = hashlib.sha256(
            path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
    settings = verified["settings"]
    settings.update(replay="README.md, master.py, installation_tests.py and inspect_ue.py for both exports",
        lighting="P-UE1 three directionals, neutral 1.0, underside 1.65 and operational sun 2.2. Ground lowered for belly shots.",
        paired_cameras=len(prior["frames"]), paired_at_5_m=sum(v["range_m"]==5 for v in prior["frames"].values()))
    findings = dict(
        nose="Retained the forebody and troughs. Moved both muzzle centres out 4 mm and up 7 mm. See radial inset and grazing.",
        hood="Strengthened moving heel and rails, stays and sight brackets. Preserved closed pane sections and lift path. See open_sun.",
        inlet="Local sweep only. Ten pressed bleed fields per mouth use the punched metal tile. Shoulder and duct end retained.",
        aft="Added locked hook and starter access using the triangulated keel. Preserved swept root clearance and the documented 77.38 mm lower keel.",
        wells="Rolled lands, revised door shoulder shading and three visible journal mounts. Original bearing and door axes retained.",
        brakes="Re-formed both skins on the original cell corners, preserving 9 mm webs. Unlettered UV field removes the door latch.",
        exhaust="Closed each plate around the reverse skin. 0.8 mm inner seal and 1.2 mm outer return. Differential travel retained.",
        unchanged="Fin, rudder, auxiliary schedule, 4 mm flap split, main stance, racks, pilot installation and J85 cores retained. See review.")
    surfaces = dict(before=original["bare_source"], after=dims["bare_source"],
        before_sections={k:original["sections"][k] for k in ("6.1","6.4","12.2")},
        brake_normals_before=norm, brake_normals_after=regression["joints"]["brake_normals"],
        clear_bores_at_0_19_30_mm_before=bores(previous), clear_bores_at_0_19_30_mm_after=bores(current),
        service_triangles_correct_uv_orientation=labels(d1,b1),
        atlas="Two 4096 mirrored skins and 2048 equipment, numbers and transfer art. Embedded editor JPEG and PNG maps.",
        optical=[next(m["pbrMetallicRoughness"] for m in doc["materials"] if m["name"]=="Optical") for doc in (d0,d1)],
        aperture_before_m=read(old/"motion.json")["aperture_radius_m"],
        compared_pairs=list(PAIRS),reference="P-12c installation before, P-12d source after. All paired camera, state and light fields equal.")
    record = dict(inputs=inputs,settings=settings,
        measurements=dict(findings=findings,surfaces=surfaces,regression=regression),
        limitations="Source and UE 5.9 editor only. No shipping budget, occupant, production stores, live controls, package or headset claim.",
        recommendation="Carry the reviewed source to P-12e. Preserve the seal returns, seven frames and 14 part keys while reducing geometry and draws.")
    dest = HERE if freeze else after
    if freeze:
        evidence = HERE/"evidence"
        evidence.mkdir(exist_ok=True)
        for key in (*PAIRS,*ALSO):
            assert key not in PAIRS or prior["frames"][key]["range_m"]==5
            shutil.copyfile(after/(key+".png"),evidence/(key+".png"))
            if key in PAIRS:
                shutil.copyfile(before/(key+".png"),evidence/("before_"+key+".png"))
    (dest/"exterior_refinement.json").write_bytes((json.dumps(record,indent=2)+"\n").encode())
    print(digest(OUT/"F5E.glb"), settings["paired_cameras"], surfaces)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("before",type=Path)
    parser.add_argument("after",type=Path)
    parser.add_argument("--freeze",action="store_true")
    args = parser.parse_args()
    compare(args.before,args.after,args.freeze)
