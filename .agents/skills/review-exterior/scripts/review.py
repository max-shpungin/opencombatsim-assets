# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only coordinator report for an exterior. Never supply this to a blind reviewer."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[4]
QUALITY = ROOT / "tools" / "asset_quality"
sys.path.insert(0, str(QUALITY))
import check_annulus
import check_heads
import check_normals
import check_routes
import check_stations
import defect_log


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def within(folder, name):
    path = (folder / name).resolve(strict=True)
    if not path.is_relative_to(folder):
        raise ValueError(f"Path outside selected directory {name}")
    return path


def survey(task, stage=".", register=None):
    root = task.resolve(strict=True)
    folder = within(root, stage)
    manifest = tomllib.loads(within(folder, "asset_manifest.toml").read_text(encoding="utf-8-sig"))
    if manifest["asset_class"] != "airframe":
        raise ValueError("Expected an airframe manifest")
    name = manifest["primary_file"]
    model = within(folder, name)
    fingerprint = digest(model)
    register_info = None
    if register:
        path = within(folder, register)
        index = json.loads(path.read_bytes())
        hashes = index["sha256"]
        shots = index["ue_captures"]
        if (hashes.get(name) != fingerprint or index.get("model", name) != name
                or not shots or len(set(shots)) != len(shots) or set(shots) - hashes.keys()):
            raise ValueError("Primary model or capture list disagrees with the evidence register")
        for rel, expected in hashes.items():
            if digest(within(folder, rel)) != expected:
                raise ValueError(f"Frozen file changed {rel}")
        register_info = dict(sha256=digest(path), files=len(hashes), captures=len(shots))
    log_file = root / "defects.jsonl"
    rows = defect_log.read_log(within(root, "defects.jsonl")) if log_file.exists() else []
    probe = check_normals.inspect(model)
    if probe["glb_sha256"] != fingerprint:
        raise ValueError("Primary model changed during survey")
    # Enrol rigid interfaces using data only. Never run scripts from the task.
    routes = dict(registered=False, flags=None, checks=[])
    route_file = "exterior_quality/route_checks.json"
    if (root / route_file).exists() or (root / route_file).is_symlink():
        routes = dict(registered=True, **check_routes.inspect_registered(model, within(root, route_file)))
        if routes["glb_sha256"] != fingerprint:
            raise ValueError("Primary model changed during route inspection")
    stations = dict(registered=False, flags=None, checks=[])
    station_file = "exterior_quality/station_checks.json"
    if (root / station_file).exists() or (root / station_file).is_symlink():
        stations = dict(registered=True, **check_stations.inspect_registered(model, within(root, station_file)))
        if stations["glb_sha256"] != fingerprint:
            raise ValueError("Primary model changed during station inspection")
    ring_file = "exterior_quality/optic_checks.json"
    configured = (root / ring_file).exists() or (root / ring_file).is_symlink()
    optics = dict(configured=configured, registered=False, flags=None, checks=[])
    if configured and register:
        report = check_annulus.inspect_registered(folder, within(root, ring_file), index, fingerprint)
        optics = dict(configured=True, registered=True, **report)
    heads = check_heads.inspect(model, include_edges=True)
    if heads["glb_sha256"] != fingerprint:
        raise ValueError("Primary model changed during fastener sweep")
    sleeves = heads.pop("sleeves")
    edges = heads.pop("edges")
    tools = [Path(__file__).resolve(), QUALITY / "check_heads.py", QUALITY / "check_sleeves.py",
             QUALITY / "check_edges.py",
             QUALITY / "check_routes.py", QUALITY / "check_stations.py", QUALITY / "check_annulus.py",
             ROOT / "tools/proto/scan_exterior_contacts.py", ROOT / "tools/proto/rigid_skin.py",
             ROOT / "tools/proto/verify_exterior.py", QUALITY / "check_normals.py", QUALITY / "interface_checks.py",
             QUALITY / "defect_log.py", QUALITY / "defect.schema.json", QUALITY / "WORKFLOW.md"]
    tools += [ROOT / ".agents" / "skills" / skill / "SKILL.md"
              for skill in ["aircraft-modeling", "aircraft-texturing", "review-exterior"]]
    return dict(scope="Coordinator diagnostics only. No visual verdict or permission to deliver.",
                asset=manifest["asset_id"], tier=manifest["quality_tier"], model=name,
                model_sha256=fingerprint, register=register_info, normals=probe["counts"],
                routes=routes, stations=stations, optics=optics, heads=heads, sleeves=sleeves, edges=edges,
                suspect_triangles=len(probe["flags"]), examples=probe["flags"][:5],
                task_log_sha256=digest(log_file) if rows else None,
                maintenance=defect_log.summarize(rows), after_blind=defect_log.brief(rows),
                tool_sha256={f.relative_to(ROOT).as_posix(): digest(f) for f in tools})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path, help="Task root containing the log, if present")
    parser.add_argument("--stage", default=".", help="Task-relative folder containing the manifest")
    parser.add_argument("--register", help="Stage-relative file and UE capture index to verify")
    args = parser.parse_args()
    try:
        result = survey(args.task, args.stage, args.register)
    except (KeyError, OSError, ValueError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    flagged = result["suspect_triangles"] or any(result[k]["flags"] for k in ("routes", "stations", "optics", "heads", "sleeves", "edges"))
    raise SystemExit(int(bool(flagged)))
