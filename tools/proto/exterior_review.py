# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Validate exterior inspection evidence. Visual judgment belongs to the independent reviewer."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

TIERS = {"fleet_airframe", "hero_airframe", "fleet_rotorcraft"}
COMMON = ("skin_roots", "glazing", "intakes", "exhaust", "sensors", "fairings",
          "openings", "belly", "gear_doors", "tail", "gear_bay", "pylons", "mission_fit",
          "gear_lines", "nose_gear", "main_gear", "wheel_hubs")
FIXED = ("wing_hinges", "wing_tips", "stabilizers", "tail_hinges")
ROTARY = ("rotor_hub", "rotor_blades", "anti_torque")
OPTIONAL = {"gear_bay", "pylons", "mission_fit", "anti_torque", "stabilizers", "tail", "tail_hinges",
            "gear_lines", "nose_gear", "main_gear", "wheel_hubs"}
MIG21 = ("sill_spine", "intake_deflector", "side_probe", "ventral_fin", "aft_body",
         "fin_tip", "pitot", "shock_cone", "gun_housing", "muzzle", "speed_brakes")
UNDERSIDE = {"belly", "gear_doors", "gear_bay", "pylons", "ventral_fin", "wing_hinges"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def areas(tier, *, clay=False, mig21=False):
    require(tier in TIERS, "Expected an aircraft or rotorcraft exterior")
    return (COMMON + (ROTARY if tier == "fleet_rotorcraft" else FIXED)
            + (() if clay else ("markings",)) + (MIG21 if mig21 else ()))


def frozen(root, name, hashes):
    require(isinstance(name, str) and name and "\\" not in name and ":" not in name
            and not name.startswith("/") and all(p not in ("", ".", "..") for p in name.split("/")),
            f"Invalid evidence path: {name}")
    path = (root / name).resolve()
    require(path.is_relative_to(root.resolve()) and path.is_file(), f"Missing local evidence: {name}")
    require(hashlib.sha256(path.read_bytes()).hexdigest() == hashes.get(name), f"Stale evidence: {name}")
    return path


def check_coverage(root, tier, coverage, shots, hashes, *, clay=False, mig21=False, before=(), model=None):
    """Use verified captures on this candidate only. Preserve the observations in B08 summaries."""
    from PIL import Image

    required = areas(tier, clay=clay, mig21=mig21)
    require(isinstance(coverage, dict), "Exterior approval needs independent coverage by assembly")
    missing = set(required) - coverage.keys()
    require(not missing, "Missing exterior coverage: " + ", ".join(sorted(missing)))
    require(isinstance(shots, list) and all(isinstance(p, str) for p in shots)
            and isinstance(hashes, dict), "Missing frozen exterior views or hashes")
    pixels = {}

    def image_key(name):
        if name not in pixels:
            path = frozen(root, name, hashes)
            with Image.open(path) as image:
                require(image.format == "PNG", f"Expected a PNG: {name}")
                rgb = image.convert("RGB")
                require(rgb.getcolors(1) is None, f"Blank exterior view: {name}")
                pixels[name] = (rgb.size, hashlib.sha256(rgb.tobytes()).digest())
        return pixels[name]

    old = {image_key(p) for p in shots if p in before or any(
        token in PurePosixPath(p).stem.lower() for token in ("before", "original", "baseline"))}
    notes, underside, views = set(), set(), set()
    lines = []
    for area, row in coverage.items():
        require(isinstance(row, dict), f"{area}: missing inspection")
        status = row.get("status")
        absent = status == "not_fitted"
        if absent:
            require(area in OPTIONAL and not (mig21 and area != "mission_fit"),
                    f"{area}: cannot omit this assembly")
        else:
            require(status == "accepted" or (clay and status == "planned"
                    and area not in ("skin_roots", "glazing", "wing_tips", "rotor_blades")),
                    f"{area}: unresolved construction or visibility needs changes_requested")
        fields = ["reference", "observation"] + (["fix"] if status == "planned" else [])
        for field in fields:
            require(isinstance(row.get(field), str) and row[field].strip(), f"{area}: missing {field}")
        note = row["observation"].strip()
        key = " ".join(note.casefold().split())
        require(key not in notes, f"{area}: repeated observation, assess this assembly separately")
        notes.add(key)
        evidence = row["reference"]
        if not absent:
            a, b = row.get("capture"), row.get("crosscheck")
            require(a in shots and b in shots, f"{area}: cite two frozen current views")
            first, second = image_key(a), image_key(b)
            require(first not in old and second not in old, f"{area}: previous version used as current")
            require(first != second, f"{area}: need two distinct current views")
            views.update((first, second))
            if area in UNDERSIDE:
                underside.add(first)
            evidence = f"{a}, {b} / {evidence}"
        if status == "planned":
            note += " → before surfacing: " + row["fix"].strip()
        lines.append(f"{area} [{status}] ({evidence}) — {note}")
    require(len(underside) >= 2, "Show the underside in at least two distinct primary views")
    require(len(views) >= 6, "Cover both sides, front, rear, upper and lower surfaces with distinct views")
    if not clay:
        from exterior_preflight import check_preflight, primary
        if model is None:
            model = primary(root, hashes)
        check_preflight(root, model, tier, shots, hashes, mig21=mig21, before=before, coverage=coverage)
    return "\n".join(lines)


def check_records(root, tier, review, models, *, clay=False, mig21=False):
    """Require a separate inspection for each declared variant, keyed by task-relative LOD0."""
    table = review.get("exterior_coverage")
    require(isinstance(table, dict) and table and set(table) == set(models),
            "Expected exterior_coverage for each LOD0 file")
    records = set()
    for name in table:
        record = json.dumps(table[name], sort_keys=True)
        require(record not in records, f"{name}: duplicated another variant's inspection")
        records.add(record)
    for name in table:
        require(name.lower().endswith(".glb"), f"Expected LOD0 GLB: {name}")
        frozen(root, name, review["sha256"])
        check_coverage(root, tier, table[name], review["ue_captures"], review["sha256"],
                       clay=clay, mig21=mig21, model=name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--tier", choices=sorted(TIERS), required=True)
    parser.add_argument("--review", default="production_review.json")
    parser.add_argument("--lod0", action="append", required=True, help="Task-relative GLB. Repeat per variant.")
    parser.add_argument("--clay", action="store_true", help="Initial shape checkpoint only")
    parser.add_argument("--mig21", action="store_true", help="Include MiG-21bis-specific assemblies")
    args = parser.parse_args()
    try:
        review = json.loads((args.task / args.review).read_bytes())
        check_records(args.task, args.tier, review, args.lod0, clay=args.clay, mig21=args.mig21)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print("Exterior evidence verified. Visual acceptance remains an independent decision.")


if __name__ == "__main__":
    main()
