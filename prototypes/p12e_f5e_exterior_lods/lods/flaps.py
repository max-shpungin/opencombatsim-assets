# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12e-02. Prove indexed joint geometry independently of extras.rigidRanges.

Reads the installed GLBs and recorded native UE run. Does not grant acceptance
or replace the repository's specification check.
"""
import json
import math

import numpy as np

from geometry import File, TASK, WORK, digest, dump, product
from PIL import Image
from inspection import read_run

FLAPS = {prefix + "_" + side: stop for prefix, stop in
         (("LeadingEdgeFlap", -24.), ("TrailingEdgeFlap", 20.)) for side in "LR"}


def indexed(air, key):
    node = air.nodes[key]
    assert "mesh" not in node and not node.get("children")
    index = air.names.index(key)
    batch = air.nodes["Batch_joint"]
    assert batch["skin"] == 0
    skin = air.doc["skins"][batch["skin"]]
    slot = skin["joints"].index(index)
    bind = air.arr(skin["inverseBindMatrices"])[slot].reshape(4, 4).T
    assert np.allclose(air.rest[key] @ bind, np.eye(4), atol=1.e-6)
    mesh = air.doc["meshes"][batch["mesh"]]
    prims = []
    pieces = []
    for i, prim in enumerate(mesh["primitives"]):
        assert prim.get("mode", 4) == 4
        at = prim["attributes"]
        assert "JOINTS_1" not in at and "WEIGHTS_1" not in at
        ix = air.arr(prim["indices"]).reshape(-1, 3)
        weights = air.arr(at["WEIGHTS_0"])
        assert (weights >= 0).all() and (weights.sum(axis=1) == 1).all()
        influence = np.where(air.arr(at["JOINTS_0"]) == slot, weights, 0.).sum(axis=1)
        hit = (influence[ix] > 0.).any(axis=1)
        if not hit.any():
            continue
        refs = ix[hit]
        assert (influence[refs] == 1.).all(), "Mixed weights on a rigid flap"
        xyz = air.arr(at["POSITION"])[refs].astype(float)
        areas = np.linalg.norm(np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]), axis=1)*.5
        assert (areas > 0.).all() and np.isfinite(areas).all()
        pieces.append(xyz)
        prims.append(dict(primitive=i, triangles=len(refs), referenced_rows=len(np.unique(refs)),
                          indexed_area_m2=float(areas.sum())))
    xyz = np.concatenate(pieces).reshape(-1, 3)
    hinge = np.asarray(node["extras"]["ocs_hinge"], float)
    local = xyz @ bind[:3, :3].T + bind[:3, 3]
    radial = np.linalg.norm(np.cross(local, hinge/np.linalg.norm(hinge)), axis=1)
    mm = 2000.*radial*math.sin(math.radians(abs(FLAPS[key]))/2.)
    assert mm.max() > 100.
    return dict(node=index, mesh=batch["mesh"], skin=batch["skin"], joint_slot=slot,
                triangles=len(xyz)//3, primitives=prims, max_travel_mm=round(float(mm.max()), 5))


def main():
    folder, run = read_run("native", "flaps", installed=True)
    frames = run["frames"]
    assert len(frames) == 48 and len(run["aircraft"]) == 4
    inspection = TASK/"evidence/inspection.json"
    earlier = json.loads(inspection.read_bytes())
    def pixels(name):
        with Image.open(folder/(name+".png")) as src:
            assert src.size == (1920, 1080)
            return np.asarray(src, dtype=np.int16)[:, :, :3]

    proof = dict(issue="P-12e-02", inspection_sha256=digest(inspection), engine=run["engine"],
                 native_run_sha256=digest(folder/"run.json"), levels=[], frames={})
    for i in range(4):
        air = File(product(i, TASK))
        source = digest(air.path)
        old = earlier["levels"]["levels"][i]
        imported = run["aircraft"][str(i)]
        assert old["sha256"] == source == imported["source"] == imported["sha256"]
        assert not imported["assembly"]["errors"] and not imported["stock"]["textures"]
        rows = {k: indexed(air, k) for k in FLAPS}
        for key, row in rows.items():
            assert abs(row["max_travel_mm"]-old["travel"][key]["travel_mm"]) < .0001
            for case in ("native", "decoded"):
                ref = earlier["editor"][case]["levels"][i]
                assert ref["model_sha256"] == source
                span = ref["motion"]["signed_degrees"][key]
                assert np.allclose(span, sorted([0., FLAPS[key]]), atol=.0002, rtol=0)
                row[case+"_range_deg"] = span
        print("LOD", i, [(key, r["triangles"], r["max_travel_mm"]) for key,r in rows.items()])
        proof["levels"].append(dict(lod=i, glb=source, joints=rows))
        for view in ("le_L", "le_R", "te_L", "te_R"):
            fixed = None
            for tag, scale in [("rest", 0.), ("down", 1.), ("reset", 0.)]:
                name = f"{view}_{i}_{tag}"
                f = frames[name]
                assert f["lod"] == i and f["source"] == source and f["flap_fraction"] == scale
                camera = {k: f[k] for k in ("eye_rfu_mm", "pitch", "yaw", "hfov", "light", "key_direction", "t")}
                other = {k: v for k,v in f["degrees"].items() if k not in FLAPS}
                fixed = fixed or (camera, other, f["morph"])
                assert (camera, other, f["morph"]) == fixed
                angles = {k: f["degrees"][k] for k in FLAPS}
                assert all(abs(angles[k]-scale*FLAPS[k]) < .0002 for k in FLAPS)
                if tag == "rest":
                    rest = pixels(name)
                delta = int((np.abs(pixels(name)-rest).max(axis=2) > 15).sum())
                proof["frames"][name] = dict(sha256=f["sha256"], camera=camera, measured_degrees=angles,
                                              pixels_any_rgb_delta_gt_15=delta)
                if tag == "down":
                    moving = delta
                if tag == "reset":
                    assert moving > 20*delta and moving > 10000
    dump(WORK/"flaps.json", proof)


if __name__ == "__main__":
    main()
