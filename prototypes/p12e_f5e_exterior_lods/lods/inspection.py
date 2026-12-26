# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only helpers shared by the numerical tests and frame measurements."""
import json
import sys
from functools import lru_cache

from geometry import (CLIP, ROOT, STAGE, TASK, WORK, File, digest, np, product,
                      transform, unique)
from gauges import check_inputs
from states import prescription, state

sys.path[:0] = [str(ROOT / "prototypes/p12d_exterior_refinement" / k) for k in ("v10", "v8")]
import paths10
from rigging import Sequence
# P-12d resolves its own v8..v10 helpers on import. Restore P-12e priority.
sys.path.insert(0, str(TASK / "lods"))
from itinerary import CENTER, RADIUS, RATE, FRAMES, size_at, select


@lru_cache
def sequence():
    check_inputs()
    return Sequence(CLIP)


def inputs(path):
    air = File(path)
    return air, prescription(air.doc), air.parts(local=True)


def world_vertices(air, laws, parts, frame):
    pose = state(sequence(), laws, frame)
    matrices = air.world(pose)
    for n, part in parts.items():
        p = part.xyz
        if part.tri.shape[2] > 8:
            p = p + pose[n, "weights"][0]*part.tri[:, :, 8:11]
        yield n, transform(p, matrices[part.driver])


def rfu(x):
    return x[..., [0, 2, 1]] * [1., -1., 1.]


def read_run(case, groups, installed=False):
    entry = json.loads((WORK / (case + "_" + "_".join(groups.split())+".json")).read_bytes())
    folder = TASK / entry["run"]
    assert digest(folder / "run.json") == entry["sha256"]
    report = json.loads((folder / "run.json").read_bytes())
    assert report["case"] == case and report["engine"].startswith("5.9.")
    for item in report["inputs"]:
        path = product(item["level"], TASK if installed else STAGE)
        assert item["model"] == str(path) and item["source"] == digest(path)
    for name, row in report["frames"].items():
        assert digest(folder/(name+".png")) == row["sha256"]
    return folder, report
