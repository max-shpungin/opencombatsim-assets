"""Compile the visual sampler against the same locked libraries as check-asset.
SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""
import json
import os
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
scratch = here / "_renders"
root = here.parents[1]
os.environ.setdefault("CARGO_TARGET_DIR", str(scratch / "target"))
artifacts = subprocess.check_output(
    ["cargo", "build", "--locked", "--release", "-p", "ocs-runner", "--message-format=json"],
    cwd=root, text=True)
libraries = {}
search = set()
for row in artifacts.splitlines():
    record = json.loads(row)
    for path in record.get("filenames", []):
        search.add(Path(path).parent)
        if path.endswith(".rlib"):
            libraries[record["target"]["name"]] = Path(path)
args = ["--edition=2021", "-O", "-Clto=thin", str(here / "sample_patch.rs"), "-o", str(scratch / "sample.exe")]
for dep in ("ocs_world", "ocs_math", "serde_json"):
    args.extend(["--extern", f"{dep}={libraries[dep]}"])
for directory in sorted(search):
    args.append(f"-Ldependency={directory}")
(scratch / "args.txt").write_text("\n".join(args), encoding="utf8")
subprocess.run(["rustc", "@args.txt"], cwd=scratch, check=True)
subprocess.run([scratch / "sample.exe", scratch / "patch.json"], cwd=root, check=True)
