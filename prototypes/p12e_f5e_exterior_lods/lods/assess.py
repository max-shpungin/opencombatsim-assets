# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify the installed UE runs, bindings, screen selector and measured image pairs."""
import argparse
import json
from collections import defaultdict

import numpy as np
from PIL import Image

from geometry import File, TASK, WORK, dump, product, digest
from inspection import read_run, FRAMES, CENTER, size_at, select
from projection import projected, compare, size
from validate import DATUMS
from states import CHECK, WEIGHTS
from gauges import LOCK

GROUPS = "travel lineup orbit ranges compare articulation matched crossings"
RUNS = {"native":"shading "+GROUPS, "decoded":GROUPS+" packet"}


def verify_import(case, folder, report, i, level, inventory):
    run = report["aircraft"][str(i)]
    assert run["source"] == level["sha256"] and run["level"] == i
    assert (run["source"] == run["sha256"]) == (case == "native")
    motion = report["motion"][str(i)]
    assert motion["states"] == 107 and motion["reads"] == 107*len(CHECK)
    assert set(motion["signed_degrees"]) == set(CHECK)
    assert motion["tire_reads"] == 107*3 and motion["mounted"] == 44
    rows = json.loads((folder/f"lod{i}/travel.json").read_bytes())
    assert len(rows) == motion["states"] and rows[-1]["input"]["label"] == "reset"
    assert max(abs(rows[0]["actual_deg"][n]-rows[-1]["actual_deg"][n]) for n in CHECK) < .0002
    assert set(run["carcasses"]) == set(WEIGHTS)
    assert all(v["gltf"] == "Airborne" and v["target"] for v in run["carcasses"].values())
    a = run["assembly"]
    assert set(DATUMS) <= set(a["markers"]) and not a["errors"]
    stock = run["stock"]
    assert stock["sections"] == stock["slots"] == level["primitives"]
    assert not stock["missing"] and stock["nodes"] == level["nodes"]
    assert len(stock["textures"]) == (0 if case=="native" else 8 if i==3 else 20)
    imp = json.loads((folder/f"lod{i}/interchange.json").read_bytes())
    objects = imp["objects"]
    raw = File(product(i, TASK))
    readouts = {}
    for n in DATUMS:
        gltf = raw.rest[n][:3,3]
        # Stock Interchange before placing the aircraft in the X-forward exercise.
        diff = np.linalg.norm(np.array(objects[n]["xyz"])-gltf[[0,2,1]]*100.)
        assert diff < .001
        readouts[n] = objects[n]["xyz"]
    if case == "native":
        statics = [row for row in objects.values() if "triangles" in row]
        assert statics and all(not row["flat_tangents"] for row in statics)
    for node in raw.doc["nodes"]:
        if "mesh" not in node:
            continue
        gltf = raw.doc["meshes"][node["mesh"]]["primitives"]
        ue = objects[node["name"]]
        assert ue["slots"] == [raw.doc["materials"][p["material"]]["name"] for p in gltf]
        if "triangles" in ue:
            assert ue["triangles"] == sum(raw.doc["accessors"][p["indices"]]["count"]//3 for p in gltf)
    for m in level["materials_referenced"]:
        material = raw.doc["materials"][m]
        table = imp["materials"][material["name"]]
        pbr = material["pbrMetallicRoughness"]
        for rec, key, slot in [(pbr, "baseColorTexture", "BaseColorTexture"),
                               (pbr, "metallicRoughnessTexture", "MetallicRoughnessTexture"),
                               (material, "normalTexture", "NormalTexture"),
                               (material, "occlusionTexture", "OcclusionTexture")]:
            if key not in rec or case == "native":
                assert slot not in table
                continue
            want = raw.doc["images"][raw.doc["textures"][rec[key]["index"]]["source"]]
            tex = table[slot]
            assert want["name"] == tex["name"]
            assert [inventory[want["uri"]]["side"]]*2 == tex["size"]
            assert tex["srgb"] == (slot == "BaseColorTexture")
            assert tex["flip_y"] == ("TC_NORMALMAP" in tex["compression"]) == (slot=="NormalTexture")
    err = a["maxima"]
    return dict(level=i, model_sha256=run["source"], imported_sha256=run["sha256"],
                digest_travel=digest(folder/f"lod{i}/travel.json"), digest_import=digest(folder/f"lod{i}/interchange.json"),
                **stock, meshes=a["meshes"], joints=a["joints"], readbacks=a["tests"],
                transforms_cm=readouts, max_location_mm=max(v[0] for k,v in err.items() if k.endswith("_cm"))*10,
                max_quaternion=max(v[0] for k,v in err.items() if k.endswith("_quaternion")),
                max_scale=max(v[0] for k,v in err.items() if k.endswith("_scale")), motion=motion)


def mounted(report):
    g = report["external_fit_gauges"]
    assert g["source_sha256"] == LOCK
    real = fake = 0
    peak = 0.
    for k,row in g["reads"].items():
        assert len(row) == 7
        if k in report["frames"]:
            f = report["frames"][k]
            visible = bool(f.get("with_fixture"))
            assert all(x["visible"] == visible for x in row.values())
        for name, data in row.items():
            assert data["triangles"] > 0 and data["rotation"] < .00001 and data["scale"] < .00001
            peak = max(data["translation_mm"], peak)
            real += data["visible"]
            fake += not data["visible"]
    assert peak < .01 and real and fake
    return dict(readbacks=real+fake, visible=real, hidden=fake, worst_mm=peak, sha256=LOCK)


def sweeps(folder, frames, cfg):
    # A fixed center crop contains both loaded and clean subjects. RGB
    # variation includes the camera and the moving rig, so pair it with the
    # fixed-pose measurements. Use medians of neighbors around the change.
    groups = defaultdict(list)
    for name, v in frames.items():
        if v["group"] == "crossings":
            groups[v["pair"],v["sweep"]].append((v["sample"],name))
    assert len(groups)==6
    result = []
    for (k,sense),samples in sorted(groups.items()):
        assert sorted(j for j,n in samples) == list(range(FRAMES))
        names = [n for j,n in sorted(samples)]
        rr = [frames[n] for n in names]
        center = FRAMES//2
        expected = [k-1]*center + [k]*center
        assert [r["lod"] for r in rr] == (expected if sense=="out" else expected[::-1])
        assert all("force" not in r and r["lod"] == r["selector"] for r in rr)
        assert len(set(r["sha256"] for r in rr))==FRAMES
        approach = np.diff([r["range_m"] for r in rr])
        assert (approach * (1 if sense=="out" else -1) > 0.).all()
        def pixels(n):
            with Image.open(folder/(n+".png")) as im:
                return np.asarray(im.convert("RGB"))[260:820,510:1410].astype(np.int16)
        motion = []
        first = pixels(names[center-6])
        for n in names[center-5:center+6]:
            now = pixels(n)
            motion.append(float(np.abs(now-first).mean()))
            first = now
        neighbors = motion[:5]+motion[6:]
        result.append(dict(pair=k, direction=sense, threshold=cfg[k],
                           names=names[center-1:center+1], frame_count=len(rr),
                           first_m=rr[0]["range_m"], last_m=rr[-1]["range_m"],
                           switch_m=[r["range_m"] for r in rr[center-1:center+1]],
                           screen=[r["screen"] for r in rr[center-1:center+1]],
                           switch_lods=[r["lod"] for r in rr[center-1:center+1]],
                           switch_delta_rgb=motion[5], neighbor_median=float(np.median(neighbors)),
                           ratio=motion[5]/float(np.median(neighbors))))
    return result


def check(case):
    folder, report = read_run(case, RUNS[case], installed=True)
    config = json.loads((WORK/"installed-validate.json").read_bytes())
    inv = {"maps/"+r["name"]: r for r in json.loads((WORK/"maps.json").read_bytes())["products"]}
    settings = report["limits"]
    assert config["limits"] == settings
    levels = [verify_import(case,folder,report,i,level,inv) for i,level in enumerate(config["levels"])]
    frames = report["frames"]
    assert len(frames) == (431 if case=="native" else 432)
    for name, v in frames.items():
        assert v["source"] == config["levels"][v["lod"]]["sha256"]
        assert v["size"] == ([768,432] if name=="ue5" else [1920,1080])
        d = np.linalg.norm(np.array(v["eye_rfu_mm"])*.001 - CENTER)
        assert abs(size_at(d, v["hfov"]) - v["screen"]) < 1.e-8
        if "force" not in v:
            assert v["lod"] == select(v["screen"], settings)
        if v["group"]=="orbit":
            assert v["range_m"]==5 and v["lod"]==0
            continue
        if v["group"]=="lineup":
            v["span_px"] = [size(projected(v,i,offset)) for i,offset in enumerate(v["offsets"])]
        if v["group"] in ("ranges","crossings","matched","compare") and v["aim_rfu_m"]==list(CENTER):
            v["span_px"] = size(projected(v))
        if v["group"]=="ranges":
            assert v["lod"]=={50:1,300:2,2000:3}[v["range_m"]]
    print(case, folder, "checking matched frames", flush=True)
    pairs = []
    for n,v in frames.items():
        if v["group"]=="matched" and v["lod"]==v["pair"]-1:
            k = v["pair"]
            assert abs(v["screen"]-settings[k])<1.e-8
            pairs.append(compare(folder, [n,n[:-1]+str(k)],frames))
    assert len(pairs)==21
    crossings = sweeps(folder, frames, settings)
    for k in (1,2,3):
        group = [r for r in pairs if r["pair"]==k]
        print(k, "min overlap", min(x["iou_pct"] for x in group), "peak RGB MAE",
              max(x["mean_abs_rgb_8bit"] for x in group),
              "sweep delta ratios", [round(x["ratio"],3) for x in crossings if x["pair"]==k])
    dump(WORK/(case+"-frames.json"), frames)
    output = dict(case=case, engine=report["engine"], manifest_sha256=config["config_sha256"],
                  folder=folder.relative_to(TASK).as_posix(), run_sha256=digest(folder/"run.json"),
                  frame_count=len(frames), frames_sha256=digest(WORK/(case+"-frames.json")),
                  inputs_sha256=digest(folder/"inputs.json"), groups=report["groups"],
                  levels=levels, gauges=mounted(report), matched=pairs, crossings=crossings,
                  samples={n:v for n,v in frames.items() if v["group"] in ("ranges","lineup")})
    dump(WORK/(case+"-results.json"), output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cases", nargs="*", default=["native","decoded"])
    for case in p.parse_args().cases:
        check(case)
