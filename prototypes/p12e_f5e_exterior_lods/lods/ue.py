# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fresh UE 5.9 D3D12 Interchange probe or visual run, never reuse an asset path."""
import argparse
import json
import os
import subprocess
import sys
import tomllib
import uuid
from pathlib import Path

from geometry import (TASK, ROOT, WORK, STAGE, CLIP, REVIEW, GAUGES, dump, digest,
                      master, product, check_files)
from maps import CONTROL

sys.path.insert(0, str(ROOT / "tools/proto"))
from ue5_env import resolve_ue5_root


def run(args):
    levels = list(map(int, args.levels))
    tag = args.case
    out = WORK/("ue"+uuid.uuid4().hex[:10])/"detail"
    out.mkdir(parents=True)
    print(out, flush=True)
    directory = TASK if args.installed else STAGE
    air = master()
    check_files(directory, json.loads((TASK/"approved-lod0/APPROVAL.json").read_bytes())["sha256"])
    from gauges import check_inputs
    check_inputs()
    md = tomllib.loads((directory/"asset_manifest.toml").read_text(encoding="utf8"))
    inputs = []
    for i in levels:
        model = product(i, directory)
        path = model if tag == "native" else product(i, CONTROL)
        inputs.append(dict(level=i, model=str(model), source=digest(model), path=str(path), sha256=digest(path)))
    if args.portable:
        from testdata import DATA as channels, load
        assert load()["inspection_sha256"] == REVIEW["sha256"]
    else:
        channels = CLIP
    cfg = dict(case=tag, groups=args.groups, inputs=inputs, limits=md["lod_screen_sizes"],
               motion=str(channels), motion_sha=digest(channels), gauges=str(GAUGES), gauge_sha=digest(GAUGES))
    dump(out/"inputs.json", cfg)
    cmd = [resolve_ue5_root()["editor_cmd"], str(ROOT/"prototypes/ue5_harness/OCSParity.uproject"),
           "-ExecutePythonScript="+str(Path(__file__).resolve().with_name("editor.py")),
           "-RenderOffscreen", "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
           "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput", "-NoTextureStreaming", "-NoAnalytics",
           "-nowrite", "-d3d12",
           "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorLoadingSavingSettings]:AutoSaveTimeMinutes=120"]
    dump(out/"command.json", dict(cmd=cmd, OCS_INSPECT=str(out)))
    with (out/"editor.log").open("wb") as log:
        p = subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, OCS_INSPECT=str(out)),
                           stdout=log, stderr=subprocess.STDOUT, timeout=10800,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    raw = (out/"editor.log").read_bytes()
    if p.returncode or not (out/"run.json").exists() or b"Failed to compile Material" in raw:
        pos = raw.rfind(b"Traceback")
        print((raw[pos:pos+2500] if pos >= 0 else raw[-2000:]).decode(errors="replace"))
        raise RuntimeError(f"Editor capture failed, exit {p.returncode}")
    report = json.loads((out/"run.json").read_bytes())
    for entry in inputs:
        assert digest(Path(entry["model"])) == entry["source"] and digest(Path(entry["path"])) == entry["sha256"]
    for k, s in report["aircraft"].items():
        print(k, len(s["stock"]["textures"]), s["stock"]["slots"], s["stock"]["missing"][:10],
              s.get("assembly", {}).get("errors", {}))
    print(report["engine"], len(report["frames"]), "frames", flush=True)
    dump(WORK/(tag+"_"+"_".join(args.groups)+".json"),
         dict(run=out.relative_to(TASK).as_posix(), inputs=inputs, sha256=digest(out/"run.json")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["native", "decoded"])
    parser.add_argument("groups", nargs="+")
    parser.add_argument("--levels", default="0123")
    parser.add_argument("--installed", action="store_true")
    parser.add_argument("--portable", action="store_true", help="Replay numeric channels even if the inspection file exists")
    run(parser.parse_args())
