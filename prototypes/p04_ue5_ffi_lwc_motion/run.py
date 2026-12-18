"""Run the native P-04 editor test and seal its review packet.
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
SCRATCH = TASK / "_renders"
PROJECT = ROOT / "prototypes/ue5_harness/Motion/OCSMotion.uproject"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/proto"))
from ue5_env import resolve_ue5_root


def build_environment():
    # Optional local SDK from the Microsoft.Net.4.6.2.SDK Visual Studio component.
    # Use only the headers and x64 libraries, never install or execute the package.
    env = os.environ.copy()
    cab = SCRATCH / "sdk_tools462.cab"
    if not cab.exists():
        return env
    if hashlib.sha256(cab.read_bytes()).hexdigest() != "efa71d8fa8e5711d8fc6a7a1bfa761bb9cd97760dea0eb4b779bbadef8b49a6c":
        raise ValueError("Unexpected NetFx SDK archive")
    sdk = SCRATCH / "AutoSDK"
    for group, folder, expected in [("headers", "Include/um", "mscoree.h"),
                                    ("libs_amd64", "Lib/um/x64", "mscoree.lib")]:
        out = sdk / "HostWin64/Win64/Windows Kits/NETFXSDK/4.6.2" / folder
        if (out / expected).is_file():
            continue
        out.mkdir(parents=True, exist_ok=True)
        prefix = f"SDK_netfx_{group}_"
        subprocess.run(["expand.exe", cab, f"-F:{prefix}*", out], stdout=subprocess.DEVNULL, check=True)
        for item in out.glob(f"{prefix}*_F"):
            dest = out / item.name[len(prefix):-2]
            if not dest.exists():
                item.rename(dest)
        if not (out / expected).is_file():
            raise ValueError(f"SDK extraction failed for {expected}")
    env["UE_SDKS_ROOT"] = str(sdk)
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true", help="Explicitly regenerate the 360-tick baseline")
    mode.add_argument("--check", action="store_true", help="Repeat verification without replacing published measurements")
    opts = parser.parse_args()
    engine = resolve_ue5_root()
    if not engine["found"]:
        raise SystemExit("Set UE5_ROOT to an installed UE 5.9 directory")
    SCRATCH.mkdir(exist_ok=True)
    (PROJECT.parent / "Content").mkdir(exist_ok=True)
    subprocess.run(["cargo", "build", "--release", "--locked", "-p", "ocs-ffi",
                    "--target-dir", SCRATCH / "cargo"], cwd=ROOT, check=True)
    subprocess.run([engine["build_bat"], "OCSMotionEditor", "Win64", "Development",
                    f"-Project={PROJECT}", "-WaitMutex", "-NoHotReloadFromIDE", "-NoUBA"],
                   cwd=ROOT, env=build_environment(), check=True)
    if opts.check:
        previous = json.loads((TASK / "lwc_motion_verification.json").read_text(encoding="utf-8"))
        repeat, _ = measure(engine, "check")
        compare(previous, repeat)
        print("Repeat run passed. Published CPU timings preserved.")
        return

    from build_review import build
    report, traces = measure(engine, "primary", opts.record)
    repeat, _ = measure(engine, "repeat")
    compare(report, repeat)
    build(report, traces)


def compare(report, repeat):
    for key in ("fixture", "ffi", "recorded_vs_live"):
        if report[key] != repeat[key]:
            raise ValueError(f"Changed motion results for {key}")
    report["repeat"] = {"status": repeat["status"], "runs": repeat["runs"],
                        "recorded_vs_live": repeat["recorded_vs_live"]}


def measure(engine, name, record=False):
    command = [engine["editor_cmd"], PROJECT, "-run=OCSMotion", "-nullrhi", "-unattended",
               "-nop4", "-nosplash", "-nosound", "-NoLiveCoding", "-NoCrashDialog",
               "-stdout", "-FullStdOutLogOutput", "-NoAnalytics"]
    if record:
        command.append("-RecordTape")
    log = SCRATCH / f"{name}.log"
    print("Running the UE commandlet. Log at", log, flush=True)
    started = time.time_ns()
    with log.open("wb") as handle:
        result = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT)
    output = log.read_text(encoding="utf-8", errors="replace")
    if result.returncode or "P04_MOTION_OK" not in output or "panicked at" in output:
        raise RuntimeError(f"Editor validation failed ({result.returncode}), see {log}")
    for mode in ("recorded", "live"):
        for hz in (90, 120):
            if (SCRATCH / f"{mode}_{hz}.csv").stat().st_mtime_ns < started:
                raise ValueError("Stale frame trace")
    version = Path(engine["ue5_root"]) / "Engine/Build/Build.version"
    from verify import verify
    return verify(json.loads(version.read_text(encoding="utf-8-sig")))


if __name__ == "__main__":
    main()
