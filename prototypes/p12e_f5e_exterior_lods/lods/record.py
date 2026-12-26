# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Bind the finished UE measurements to the four runtime files and the packet.

Writes only to scratch. The reviewed measurement file is copied into evidence
once. A later replay must keep that record and its UE image hashes intact.
"""
import json
from collections import defaultdict

import numpy as np

from geometry import TASK, WORK, File, dump, product, digest, check_files
from inspection import read_run, RATE
from assess import RUNS
from testdata import DATA_SHA256
from inserts import TAKES
from projection import compare


def read(name):
    return json.loads((WORK/name).read_text(encoding="utf-8-sig"))


def errors(folder, expected):
    log = (folder/"editor.log").read_bytes().decode(errors="replace").splitlines()
    rows = [x for x in log if ": Error:" in x]
    assert all(".ktx2" in x and "is not supported" in x for x in rows) and len(rows)==expected, rows[:1]
    machine, = [r for r in log if "LogInit: OS: " in r]
    assert any("Chosen D3D12 Adapter Id" in r for r in log)
    return dict(hardware=" ".join(machine.split("OS: ")[1].split()), unsupported_ktx2=len(rows),
                log_sha256=digest(folder/"editor.log"))


def captures(case, frozen):
    name = case+"-results.json"
    assert digest(WORK/name) == frozen["runs"][case]["results"]
    d = read(name)
    folder, run = read_run(case, RUNS[case], installed=True)
    assert digest(folder/"run.json") == d["run_sha256"]
    d.update(errors(folder,80 if case=="native" else 0))
    frames = read(case+"-frames.json")
    assert digest(WORK/(case+"-frames.json")) == d["frames_sha256"]
    for k,r in frames.items():
        assert r["sha256"] == run["frames"][k]["sha256"]
    d["ue_frame_hashes"] = {n:v["sha256"] for n,v in frames.items()}
    d["orbit"] = {n:v for n,v in frames.items() if v["group"]=="orbit"}
    for i,l in enumerate(d["levels"]):
        source = json.loads((folder/f"lod{i}/interchange.json").read_bytes())["objects"]
        controls = {n:obj["metadata"]["ocs_part"] for n,obj in source.items() if "ocs_part" in obj.get("metadata",{})}
        assert len(controls)==(9 if i==0 else 0)
        l["component_tags"] = controls
    return d


def closeup():
    folder,run = read_run("decoded", "retest mechanical", True)
    assert run["motion_sha"] == DATA_SHA256
    d = dict(folder=folder.relative_to(TASK).as_posix(), run_sha256=digest(folder/"run.json"),
             **errors(folder,0), frame_count=len(run["frames"]))
    shells = json.loads((folder/"shells.json").read_bytes())
    for i in range(4):
        src = File(product(i,TASK))
        mesh = src.doc["meshes"][src.nodes["Shell_fixed"]["mesh"]]
        points = np.concatenate([src.arr(p["attributes"]["POSITION"]) for p in mesh["primitives"]])[:,[0,2,1]]
        diff = np.asarray(shells[str(i)]["bounds_cm"])-np.asarray([points.min(0),points.max(0)])*100
        assert abs(diff).max() < .001 and not run["aircraft"][str(i)]["assembly"]["errors"]
        shells[str(i)]["max_abs_error_mm"] = float(abs(diff).max()*10)
    d["static_shell_only"] = shells
    rr = run["frames"]
    d["ue_frame_hashes"] = {n:v["sha256"] for n,v in rr.items()}
    d["retest"] = {n:v for n,v in rr.items() if v["group"]=="retest"}
    d["paired_retest"] = [compare(folder,[n,n[:-1]+str(v["pair"])],rr) for n,v in d["retest"].items()
                           if "pair" in v and v["lod"]==v["pair"]-1]
    d["inspection_takes"] = {}
    for name,lod,num,*_ in TAKES:
        rows = [rr[f"motion_{name}_{j:03}"] for j in range(num)]
        assert all(v["lod"]==lod for v in rows)
        d["inspection_takes"][name] = dict(lod=lod, frames=num, gauges=rows[0]["with_fixture"],
                                            clip_start=rows[0]["t"], clip_end=rows[-1]["t"])
        if name in ("full","limited"):
            peak = max(v["degrees"]["SpeedBrake_L"] for v in rows)
            assert abs(peak - (30 if name=="limited" else 45)) < .001
            d["inspection_takes"][name]["brake_max_deg"] = peak
    return d


def main():
    frozen = read("frozen.json")
    check_files(TASK,frozen["sha256"])
    result = dict(task_id="P-12e", freeze=digest(WORK/"frozen.json"),
                  reviewed_files=frozen["sha256"], retained_captures=frozen["captures"],
                  fixture_channels=DATA_SHA256, sweeps=frozen["sweeps"], linkages=read("linkages.json"))
    for name in ("linkages.json","installed-validate.json","installed-sdk.json","maps.json"):
        assert digest(WORK/name) == frozen[name]
    manifest = read("installed-validate.json")
    sdk = read("installed-sdk.json")
    assert sdk["copyright_ok"] and manifest["limits"]==sdk["lod_screen_sizes"]
    result["sdk"] = dict(warnings=sdk["warnings"], external_bcn_estimate=sdk["estimated_bcn_vram_bytes"],
                         controls=len(sdk["gltf"]["controls"]), lod_reports=sdk["lod_reports"])
    result["maps"] = read("maps.json")
    result["levels"] = manifest
    replay = read("replay.json")
    result["reductions"] = replay["reductions"]
    for i,l in enumerate(manifest["levels"]):
        sha = digest(product(i,TASK))
        assert sha == result["linkages"][i]["sha256"] == l["sha256"]
        if i:
            assert sha == replay["reductions"][i-1]["sha256"]
        cost = sdk["lod_reports"][i-1] if i else sdk["gltf"]
        assert cost["total_triangles"] == l["triangles"] and cost["primitive_count"] == l["primitives"]
    result["editor"] = {case:captures(case,frozen) for case in RUNS}
    for key in ("native","decoded"):
        assert result["editor"][key]["engine"].startswith("5.9.")
    result["editor"]["mechanisms"] = closeup()
    result["method"] = dict(horizontal_fov_deg=60, render_target=[1920,1080], screen_percentage=100,
                            selection="UE parked sphere screen size evaluated by the inspection harness",
                            projection="Front-face footprint, airframe only. 4/8/16 samples per pixel axis at gates 1/2/3.",
                            motion="48 samples each way per gate, centered 900 by 560 crop for temporal delta",
                            ratio="Absolute RGB step at change divided by median of five steps each side",
                            replay_fps=RATE, streamed=False, packaged=False, headset=False, live_frame_rate=False)
    packet = TASK/"review_packet.html"
    result["packet"] = dict(sha256=digest(packet), bytes=packet.stat().st_size,
                            spare_bytes=20971520-packet.stat().st_size)
    assert result["packet"]["spare_bytes"] >= 0
    path = WORK/"inspection.json"
    dump(path,result)
    print(digest(path),sum(x["frame_count"] for x in result["editor"].values()),"editor frames")


if __name__ == "__main__":
    main()
