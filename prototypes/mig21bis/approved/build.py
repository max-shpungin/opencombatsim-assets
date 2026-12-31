# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rebuild approved native meshes under _renders and compare against the snapshot."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "_renders" / "rebuild"


def verify(path, digest):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != digest:
        raise ValueError(f"SHA-256 mismatch for {path}: {actual}")


def rebuild(crew_only=False, preview=False):
    review = json.loads((ROOT / "review.json").read_bytes())
    for name, digest in review["sha256"].items():
        verify(ROOT / name, digest)

    # The approved textures are shared with the source meshes.
    for name in review["sha256"]:
        if crew_only and not name.startswith("crew/"):
            continue
        if name.endswith((".ktx2", ".toml")):
            path = OUTPUT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
    scripts = ["levels.py"]
    if not crew_only:
        scripts.extend(["build.py", "schedule.py", "reduce.py"])
    for script in scripts:
        subprocess.run([sys.executable, "-B", ROOT / "source" / script], check=True)

    count = 0
    for name in review["rebuild_files"]:
        if crew_only and not name.startswith("crew/"):
            continue
        verify(OUTPUT / name, review["sha256"][name])
        count += 1
    print(f"Verified {count} files under {OUTPUT}", flush=True)
    if preview:
        subprocess.run([sys.executable, "-B", ROOT / "source" / "preview.py"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true",
                        help="Also assemble the occupied animated inspection GLB locally.")
    rebuild(preview=parser.parse_args().preview)
