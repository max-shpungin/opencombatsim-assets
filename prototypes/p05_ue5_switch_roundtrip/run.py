"""Build and repeat the P-05 native click test, validate the trace and publish the packet.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys

sys.dont_write_bytecode = True
from fixture import ROOT, TASK, SCRATCH, extract

sys.path.insert(0, str(ROOT / "tools/proto"))
from ue5_env import resolve_ue5_root

PROJECT = ROOT / "prototypes/ue5_harness/Motion/OCSMotion.uproject"
REPORT = TASK / "switch_roundtrip_trace.json"


def build(engine):
    (PROJECT.parent / "Content").mkdir(exist_ok=True)
    subprocess.run(["cargo", "build", "--locked", "--release", "-p", "ocs-ffi",
                    "--target-dir", SCRATCH / "cargo"], cwd=ROOT, check=True)
    env = os.environ.copy()
    sdk = ROOT / "prototypes/p04_ue5_ffi_lwc_motion/_renders/AutoSDK"
    if not env.get("UE_SDKS_ROOT") and (sdk / "HostWin64/Win64/Windows Kits/NETFXSDK").is_dir():
        env["UE_SDKS_ROOT"] = str(sdk)
    subprocess.run([engine["build_bat"], "OCSMotionEditor", "Win64", "Development",
                    f"-Project={PROJECT}", "-WaitMutex", "-NoHotReloadFromIDE", "-NoUBA"],
                   cwd=ROOT, env=env, check=True)


def measure(engine, label):
    log = SCRATCH / f"{label}.log"
    raw = SCRATCH / "native.csv"
    if raw.exists():
        raw.replace(SCRATCH / "previous.csv")
    print("Running UE click test, log at", log, flush=True)
    with log.open("wb") as output:
        result = subprocess.run([engine["editor_cmd"], PROJECT, "-run=OCSSwitch", "-nullrhi",
                                 "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
                                 "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput", "-NoAnalytics"],
                                cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
    text = log.read_text(encoding="utf-8", errors="replace")
    if (result.returncode or "P05_SWITCH_TRACE_WRITTEN" not in text or "panicked at" in text
            or "Success - 0 error(s)" not in text or not raw.is_file()):
        raise RuntimeError(f"UE commandlet failed ({result.returncode}), see {log}")
    out = SCRATCH / f"{label}.csv"
    raw.replace(out)
    return out


def validate(path, fixture):
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    if len(rows) != 13:
        raise ValueError("Expected one miss and twelve picks")
    spec = fixture["control"]
    entity = rows[0]["entity"]
    if not entity.isdecimal() or int(entity) == 0:
        raise ValueError("Missing explicit entity")
    events = []
    previous = None
    for trial, row in enumerate(rows):
        def check(condition, description):
            if not condition:
                raise ValueError(f"{path.name}, trial {trial}: {description}")

        def state(prefix):
            value, gauge = (int(row[prefix + k]) for k in ("_switch", "_gear"))
            pitch, mask = float(row[prefix + "_pitch"]), int(row[prefix + "_mask"])
            check(value in (0, 1) and gauge in (0, 1), "non-binary authority")
            check(pitch == (value - 1) * spec["ocs_range_deg"], "incorrect lever throw")
            check(mask == (7 if gauge else 0), "lamp mask disagrees with gear gauge")
            return dict(switch=value, gear_down=gauge, pitch_deg=pitch, lit_mask=mask)

        tick = int(row["tick"])
        check(int(row["trial"]) == trial and tick == trial + 2, "step discontinuity")
        check(row["entity"] == entity and int(row["seat"]) == spec["ocs_seat_id"]
              and row["control"] == spec["ocs_control_id"], "binding drift")
        check(re.fullmatch("[a-f0-9]{16}", row["hash"]), "missing step hash")
        before, pending, after = map(state, ["pre", "queued", "post"])
        check(previous is None or previous == before, "uncommanded state change")
        check(pending == before and float(row["raw_pitch"]) == before["pitch_deg"]
              and int(row["raw_mask"]) == before["lit_mask"], "premature change")
        previous = after
        calls = int(row["calls"])
        value = int(row["request"])
        if trial:
            check(calls == 1 and 0 <= int(row["face"]) < fixture["triangles"][row["control"]],
                  "expected one mesh click")
            check(value == 1 - before["switch"] and after["switch"] == value, "missed command")
            check(after["gear_down"] == value != before["gear_down"], "gauge failed to follow")
        else:
            check(calls == 0 and value == -1 and before == after, "off-target click had an effect")
        pick, total = float(row["pick_us"]), float(row["total_us"])
        check(0 < pick <= total and math.isfinite(total), "invalid timing")
        events.append(dict(
            trial=trial, tick_before=tick-1, tick_after=tick, sim_hash=row["hash"],
            callbacks=calls, triangle=int(row["face"]) if trial else None,
            impact_cm=[float(row["impact_" + k]) for k in "xyz"] if trial else None,
            command=dict(entity_id=entity, seat_id=int(row["seat"]), target_tick=tick,
                         input={"ActuateSwitch": dict(control_id=row["control"], value=value)}) if trial else None,
            before=before, after_callback=dict(pitch_deg=float(row["raw_pitch"]), lit_mask=int(row["raw_mask"])),
            queued=pending, applied=after, pick_us=pick, total_us=total))
    return events


def signature(events):
    return [{k: v for k, v in e.items() if not k.endswith("_us")} for e in events]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify against the saved trace without publishing")
    options = parser.parse_args()
    engine = resolve_ue5_root()
    if not engine["found"]:
        raise SystemExit("Set UE5_ROOT to the engine installation")
    version = json.loads((Path(engine["ue5_root"]) / "Engine/Build/Build.version").read_text(encoding="utf-8-sig"))
    fixture = extract()
    build(engine)
    events = validate(measure(engine, "primary"), fixture)
    repeat = validate(measure(engine, "repeat"), fixture)
    if signature(events) != signature(repeat):
        raise ValueError("Native repeat did not reproduce the primary run")
    print("PASS in both processes: one miss, 12/12 hits, 13 matching tick hashes and state transitions")
    if options.check:
        saved = json.loads(REPORT.read_text(encoding="utf-8"))
        if fixture != saved["fixture"] or signature(events) != signature(saved["events"]):
            raise ValueError("Changed geometry or state relative to the saved trace")
        print("Published trace reproduced")
        return

    times = [e["total_us"] for e in events[1:]]
    result = dict(
        schema_version=1, task="P-05", status="PASS",
        engine=".".join(str(version[x + "Version"]) for x in ("Major", "Minor", "Patch")),
        ffi_sha256=hashlib.sha256((SCRATCH / "cargo/release/ocs_ffi.dll").read_bytes()).hexdigest(),
        fixture=fixture, manifest="data/theaters/fulda_corridor_ci/TheaterManifest.toml",
        preset=0, seed=2026801, seat_claim_tick=1,
        method={
            "input": "UE visibility ray against the P-02 lever triangles. DispatchOnClicked sends a left click.",
            "command": "ocs_unified_sim_actuate_switch queues ActuateSwitch for the next tick.",
            "ticks": "Count successful steps from creation. Target tick is inferred from the next-tick ABI contract.",
            "lever": "get_switch drives relative UE pitch in degrees, zero at the authored down stop.",
            "lamps": "get_cockpit_gauges.gear_down drives three point lights together. Mask bits 0/1/2 are nose/left/right.",
            "timing": "Unpaced CPU microseconds from ray start through component readback, including queued poll and one Rust step. No GPU or display time."
        },
        summary=dict(clicks=len(times), misses=1, latency_ticks=1, premature_changes=0,
                     median_us=round(statistics.median(times), 3), max_us=max(times)),
        events=events, repeat=dict(matching_rows=len(repeat), sim_hashes=[r["sim_hash"] for r in repeat],
                                   total_us=[r["total_us"] for r in repeat]))
    from packet import publish
    publish(result)


if __name__ == "__main__":
    main()
