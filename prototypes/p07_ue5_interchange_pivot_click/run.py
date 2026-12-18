"""Build the Motion target and exercise one P-02 scene in a fresh UE editor.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
PROJ = ROOT / "prototypes/ue5_harness/Motion/OCSMotion.uproject"
OUT = TASK / "_renders"
TRACE = TASK / "interchange_pivot_click_trace.json"
DLL = OUT / "cargo/release/ocs_ffi.dll"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/proto"))
from ue5_env import resolve_ue5_root


def build(engine):
    (PROJ.parent / "Content").mkdir(exist_ok=True)
    subprocess.run(["cargo", "build", "--locked", "--release", "-p", "ocs-ffi",
                    "--target-dir", OUT / "cargo"], cwd=ROOT, check=True)
    sdk = ROOT / "prototypes/p04_ue5_ffi_lwc_motion/_renders/AutoSDK"
    env = os.environ.copy()
    if not env.get("UE_SDKS_ROOT") and (sdk / "HostWin64/Win64/Windows Kits/NETFXSDK").is_dir():
        env["UE_SDKS_ROOT"] = str(sdk)
    subprocess.run([engine["build_bat"], "OCSMotionEditor", "Win64", "Development",
                    f"-Project={PROJ}", "-WaitMutex", "-NoHotReloadFromIDE", "-NoUBA"],
                   cwd=ROOT, check=True, env=env)


def measure(engine):
    log = OUT / "editor.log"
    start = time.time_ns()
    print("Importing P-02 and testing clicks. Log at", log, flush=True)
    with log.open("wb") as stream:
        result = subprocess.run([
            engine["editor_cmd"], PROJ, f"-ExecutePythonScript={TASK / 'scene.py'}",
            "-RenderOffscreen", "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
            "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput", "-NoTextureStreaming", "-NoAnalytics",
        ], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    output = log.read_text(encoding="utf-8", errors="replace")
    raw = OUT / "measured.json"
    if (result.returncode or "P07_MEASURED" not in output or "panicked at" in output
            or "Error: " in output or raw.stat().st_mtime_ns < start):
        raise RuntimeError(f"Editor test failed ({result.returncode}). See {log}")
    data = json.loads(raw.read_text(encoding="utf-8"))
    data["ffi_sha256"] = hashlib.sha256(DLL.read_bytes()).hexdigest()
    for frame in data["frames"].values():
        path = OUT / frame["file"]
        if path.stat().st_mtime_ns < start:
            raise ValueError(f"Stale render {path}")
        frame["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-build", action="store_true", help="Reuse an existing P-07 build")
    parser.add_argument("--check", action="store_true", help="Compare a new run to the published evidence")
    args = parser.parse_args()
    engine = resolve_ue5_root()
    if not engine["found"]:
        raise SystemExit("Set UE5_ROOT to the installed editor")
    OUT.mkdir(exist_ok=True)
    if not args.no_build:
        build(engine)
    data = measure(engine)
    if args.check:
        from verify import verify
        verify(data, OUT)
        saved = json.loads(TRACE.read_text(encoding="utf-8"))
        for key in ("events", "scene", "entity", "initial", "summary", "setup_hash", "platform"):
            if data[key] != saved[key]:
                raise ValueError(f"Repeat run differed in {key}")
        print("All scene bindings, hit results, readbacks, local transforms and step hashes reproduced.")
    else:
        (OUT / "verified_inputs.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
        from packet import publish
        publish(data)


if __name__ == "__main__":
    main()
