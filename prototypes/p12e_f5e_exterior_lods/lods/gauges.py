# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reproduce only the seven separate clearance gauges from P-12c's test assembly."""
from geometry import File, TASK, GAUGES, CLIP, REVIEW, digest, append, write_glb, master
import json
import numpy as np

LOCK = "7db7d101dd283d22a8891f812f932cc4688bac4ad731d81b682453857b1e5903"


def extract(out, *, replay=False):
    source = TASK.parent / "p12c_f5e_hero_exterior"
    path = source / "_renders/F5E.glb"
    assembly = json.loads((source / "exterior_assembly.json").read_bytes())
    if replay or not path.exists():
        from testdata import load
        data = load()
        assert data["volume_sha256"] == LOCK
        fixtures = None
        asset = dict(copyright=data["copyright"], generator="", version="2.0")
    else:
        assert digest(path) == assembly["inputs"]["working_export_sha256"]
        fixtures = File(path)
        asset = fixtures.doc["asset"]
    air = master()
    doc = dict(asset=dict(asset, generator="P-12e temporary P-12c station clearance gauges only"),
               scene=0, scenes=[dict(nodes=[0])], nodes=[dict(name="FitVolumes", children=list(range(1,8)))],
               meshes=[], accessors=[], bufferViews=[],
               materials=[dict(name="Gauge_amber", pbrMetallicRoughness=dict(
                   baseColorFactor=[.83, .315, .041, 1.], metallicFactor=.15, roughnessFactor=.48))])
    b = bytearray()
    for i in range(1,8):
        name, parent = f"Gauge_{i}", f"Station_{i}"
        if fixtures:
            assert fixtures.parent[name] == parent
            assert np.allclose(fixtures.rest[name], air.rest[parent], atol=1.e-7, rtol=0.)
            node = fixtures.nodes[name]
            assert not set(node).intersection(["rotation", "translation", "scale", "matrix"])
        doc["nodes"].append(dict(name=name, mesh=i-1))
        primitives = []
        if fixtures:
            prim, = fixtures.doc["meshes"][node["mesh"]]["primitives"]
            values = {k:fixtures.arr(v) for k,v in dict(prim["attributes"],indices=prim["indices"]).items()}
        else:
            values = data["gauges"][name]
        att = {k:append(doc, b, v, bounds=k=="POSITION") for k,v in values.items() if k!="indices"}
        ix = append(doc, b, values["indices"], 5123)
        primitives.append(dict(attributes=att, indices=ix, material=0))
        doc["meshes"].append(dict(name=name, primitives=primitives))
    b += b"\0" * (-len(b) % 4)
    write_glb(out, doc, b)
    assert digest(out) == LOCK


def check_inputs():
    if CLIP.suffix == ".gz":
        from testdata import load
        assert load()["inspection_sha256"] == REVIEW["sha256"]
    else:
        assert digest(CLIP) == REVIEW["sha256"]
    if not GAUGES.exists():
        extract(GAUGES)
    assert digest(GAUGES) == LOCK


if __name__ == "__main__":
    check_inputs()
    print("Pose channels", digest(CLIP))
    print("Station clearance gauges", digest(GAUGES))
