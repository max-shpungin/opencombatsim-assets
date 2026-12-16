"""Reproduce P-03 end to end with the installed editor and isolated Edge.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "p03_ue5_interchange_parity"
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/proto"))
from ue5_env import resolve_ue5_root


def main():
    engine = resolve_ue5_root()
    if not engine["found"]:
        raise SystemExit("Set UE5_ROOT to an installed Unreal Engine 5.9 directory.")
    scratch = TASK / "_renders"
    scratch.mkdir(exist_ok=True)
    (HERE / "Content").mkdir(exist_ok=True)
    start = time.time_ns()
    command = [
        engine["editor_cmd"], HERE / "OCSParity.uproject", f"-ExecutePythonScript={HERE / 'parity.py'}",
        "-RenderOffscreen", "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
        "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput", "-NoTextureStreaming", "-NoAnalytics",
    ]
    print("Running Interchange. See", scratch / "ue.log", flush=True)
    with (scratch / "ue.log").open("wb") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, cwd=ROOT)
    subprocess.run(["node", TASK / "browser.mjs"], check=True, cwd=ROOT)
    expected = ["editor.json"] + [f"{engine}_{view}.png" for engine in ("ue", "web")
                                  for view in ("gear", "groove", "hero")]
    for filename in expected:
        if (scratch / filename).stat().st_mtime_ns < start:
            raise RuntimeError(f"Stale result {filename}")
    subprocess.run([sys.executable, TASK / "build_review.py"], check=True, cwd=ROOT)
    subprocess.run(["node", TASK / "browser.mjs", "--test"], check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
