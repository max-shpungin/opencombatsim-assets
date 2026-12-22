# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Launch independent, content-only UE sessions. Run from the repository root."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TASK = ROOT / "prototypes/pue1_ue5_inspection"
sys.path.insert(0, str(ROOT / "tools/proto"))
from ue5_env import resolve_ue5_root


def fixtures():
    return {k: next((ROOT / "prototypes").glob(k+"_*/*.glb")) for k in ("p11", "p12a", "p12b")}


def inputs():
    return {k: dict(path=p.relative_to(ROOT).as_posix(), bytes=p.stat().st_size,
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for k, p in fixtures().items()}


def launch(run, mode):
    out = run / mode
    out.mkdir()
    if mode == "maps":
        from inspection_maps import generate
        generate(out)
    command = [resolve_ue5_root()["editor_cmd"], str(HERE / "OCSParity.uproject"),
               "-ExecutePythonScript=" + str(HERE / "inspection_editor.py"),
               "-RenderOffscreen", "-unattended", "-nop4", "-nosplash", "-nosound",
               "-NoLiveCoding", "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput",
               "-NoTextureStreaming", "-NoAnalytics"]
    print(out, flush=True)
    before = inputs()
    (out / "inputs.json").write_text(json.dumps(before))
    with (out / "editor.log").open("wb") as log:
        subprocess.run(command, env=dict(os.environ, OCS_INSPECT=str(out)),
                       stdout=log, stderr=subprocess.STDOUT, timeout=1200, check=True)
    assert before == inputs()
    if not (out / "run.json").is_file() or b"Failed to compile Material" in (out / "editor.log").read_bytes():
        raise RuntimeError(f"Run incomplete. Inspect {out / 'editor.log'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modes", nargs="*", default=["repeat", "measure", "maps", "check", "clearance"])
    args = parser.parse_args()
    run = TASK / "_renders" / ("UE1" + uuid.uuid4().hex[:9])
    run.mkdir(parents=True)
    for mode in args.modes:
        if mode not in ("repeat", "measure", "maps", "setup", "check", "clearance"):
            parser.error(mode)
        launch(run, mode)
