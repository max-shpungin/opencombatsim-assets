# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Cross-check and freeze actual editor and installed-file digests for review.

By default write only to scratch. With --retain copy the small selected set
to evidence. Existing evidence must match byte for byte.
"""
import argparse
import json
import shutil

from geometry import TASK, WORK, product, digest, dump, verified_source, check_files
from assess import RUNS
from inspection import read_run

KEEP = {
    "native": ("loaded1",),
    "decoded": ("ue5", "lineup", "walk_lip", "walk_gear", "match1_slot_0", "match1_slot_1",
                "gate2_out_23", "gate2_out_24", "gate3_in_23", "gate3_in_24"),
}
SWEEPS = "aux controls cabin rotors exhaust chute brake gear taxi service mount".split()


def clearances(sha):
    result = {}
    for key in SWEEPS:
        path = WORK/"checks"/sha[:12]/(key+".json")
        row = json.loads(path.read_bytes())
        assert row["sha256"] == sha and not row["quick"] and not row["contacts"]
        result[key] = dict(states=row["states"], pairs=row["pairs"], contacts=len(row["contacts"]),
                           sha256=digest(path))
    return result


def freeze(retain):
    approved, _ = verified_source()
    check_files(TASK, approved)
    item = {n:h for n,h in approved.items()}
    item.update({"approved-lod0/"+n:h for n,h in approved.items()})
    for f in [TASK/"asset_manifest.toml", TASK/"approved-lod0/APPROVAL.json",
              *(product(i,TASK) for i in range(1,4))]:
        item[f.relative_to(TASK).as_posix()] = digest(f)
    hashes = [item[product(i).name] for i in range(4)]
    result = dict(sha256=item, captures={}, runs={}, sweeps=[clearances(x) for x in hashes])
    for name in ("linkages.json", "installed-validate.json", "installed-sdk.json", "maps.json"):
        result[name] = digest(WORK/name)
    for case, groups in RUNS.items():
        folder, report = read_run(case,groups,installed=True)
        inputs = json.loads((WORK/(case+"-results.json")).read_bytes())
        assert digest(folder/"run.json") == inputs["run_sha256"]
        assert digest(WORK/(case+"-frames.json")) == inputs["frames_sha256"]
        assert inputs["manifest_sha256"] == item["asset_manifest.toml"]
        assert [r["model_sha256"] for r in inputs["levels"]] == hashes
        result["runs"][case] = dict(folder=inputs["folder"], run=inputs["run_sha256"],
                                    frames=inputs["frames_sha256"], results=digest(WORK/(case+"-results.json")))
        for name in KEEP[case]:
            src = folder/(name+".png")
            rel = "evidence/" + ("native_" if case=="native" else "") + src.name
            if retain:
                dst = TASK/rel
                dst.parent.mkdir(exist_ok=True)
                if not dst.exists():
                    with src.open("rb") as source, dst.open("xb") as target:
                        shutil.copyfileobj(source,target)
                assert digest(dst) == report["frames"][name]["sha256"]
            item[rel] = digest(src)
            result["captures"][rel] = dict(case=case, **report["frames"][name])
    path = WORK/"frozen.json"
    dump(path,result)
    print("Frozen candidate",digest(path))
    for k in ("pairs","states","contacts"):
        print(k, sum(row[k] for s in result["sweeps"] for row in s.values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--retain", action="store_true")
    freeze(p.parse_args().retain)
