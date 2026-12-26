# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 editor entry. No selection by filename order or scripted lens colors."""
import json
import math
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PROTOS = HERE.parents[1]
sys.path[:0] = [str(PROTOS / "ue5_harness"), str(PROTOS / "p12d_exterior_refinement/v10")]
from paths10 import load, dump
from reader import unpack, digest
import inspection_editor as rig
sys.path.insert(0, str(HERE))
from rigging import Assembly, Sequence, load_scene, fixtures, error


def read_input(entry):
    model = Path(entry["model"])
    path = Path(entry["path"])
    assert digest(model) == entry["source"] and digest(path) == entry["sha256"]
    src, blob = unpack(model)
    doc, test = unpack(path)
    assert blob == test[:len(blob)]
    for field in ("nodes", "meshes", "skins", "materials", "textures", "accessors", "scenes", "asset"):
        assert src[field] == doc[field]
    assert doc["bufferViews"][:len(src["bufferViews"])] == src["bufferViews"]
    assert not any(n["name"].startswith("Gauge_") for n in doc["nodes"])
    return doc


def experiment():
    cfg = load(rig.out/"inputs.json")
    rig.data.update(cfg)
    rig.data["aircraft"] = {}
    level_map = {}
    animate = any(s not in ("probe", "shading") for s in cfg["groups"])
    for index, entry in enumerate(cfg["inputs"]):
        i = entry["level"]
        folder = rig.out/f"lod{i}"
        folder.mkdir()
        doc = read_input(entry)
        parts = load_scene(rig, Path(entry["path"]), doc, folder, not index)
        summary = rig.data["aircraft"][str(i)] = dict(entry, stock=rig.data.pop("stock"))
        if animate:
            assembly = Assembly(rig, doc, parts, folder)
            summary["assembly"] = rig.data.pop("assembly")
            summary["carcasses"] = rig.data.pop("carcasses")
            level_map[i] = assembly
            assembly.toggle(False)
        dump(folder/"import.json", summary)
        yield
    if animate:
        from exterior_cameras import inspect
        yield from inspect(rig, cfg, level_map)
    dump(rig.out/"run.json", rig.data)


rig.iterator = experiment()
