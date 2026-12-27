# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check registered UE frame files and optional per-candidate cockpit poses. Python 3.11+, Pillow."""
import argparse
from collections import defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import tomllib

from PIL import Image


def local(root, name):
    path = (root / name).resolve(strict=True)
    if Path(name).is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Expected a task-local file: {name}")
    return path


def frozen(root, name, hashes):
    data = local(root, name).read_bytes()
    if sha256(data).hexdigest() != hashes.get(name):
        raise ValueError(f"Unregistered or stale file: {name}")
    return data


def poses(index, model, hashes):
    data = json.loads(index.read_bytes())
    if data["candidate_sha256"] != model:
        raise ValueError("Pose index belongs to another export")
    frames = dict(data["run"]["frames"])
    digests = dict(data["frames"])
    if not frames or frames.keys() != digests.keys():
        raise ValueError("Incomplete primary frame index")
    extra = data.get("oblique", {})
    for key, digest in extra.get("models", {}).items():
        if digest == model:
            more = extra["runs"][key]["frames"]
            if set(frames).intersection(more):
                raise ValueError("Duplicate pose key")
            frames.update(more)
            digests.update({k: extra["frames"][k] for k in more})
    mapped = {}
    for key, info in frames.items():
        name = f"evidence/{index.stem.removesuffix('_review')}/{key}.png"
        if hashes.get(name) != digests[key]:
            raise ValueError(f"Pose and review digest mismatch: {name}")
        mapped[name] = info
    return mapped


def check(root, review, index=None):
    record = json.loads(local(root, review).read_bytes())
    manifest = tomllib.loads(local(root, "asset_manifest.toml").read_text(encoding="utf-8-sig"))
    hashes = record["sha256"]
    primary = manifest["primary_file"]
    frozen(root, primary, hashes)
    for key in hashes:
        if key != primary and key.lower().endswith((".glb", ".ktx2")):
            frozen(root, key, hashes)
    shots = record["ue_captures"]
    if not isinstance(shots, list) or not shots or len(set(shots)) != len(shots):
        raise ValueError("Expected unique registered UE capture paths")
    if index:
        targets = poses(local(root, index), hashes[primary], hashes)
        if not targets.keys() <= set(shots):
            raise ValueError("Current poses missing from the UE evidence record")
    else:
        targets = dict.fromkeys(shots)
    cameras = defaultdict(set)
    positions = defaultdict(set)
    pixels = defaultdict(list)
    for name, pose in targets.items():
        with Image.open(io.BytesIO(frozen(root, name, hashes))) as image:
            if image.format != "PNG":
                raise ValueError(f"Expected a native PNG: {name}")
            rgb = image.convert("RGB")
            if all(lo == hi for lo, hi in rgb.getextrema()):
                raise ValueError(f"Blank capture: {name}")
            pixels[(rgb.size, sha256(rgb.tobytes()).digest())].append(name)
            if index:
                if tuple(pose["size"]) != rgb.size:
                    raise ValueError(f"Wrong resolution for {name}")
                seat = str(pose["seat"])
                eye = tuple(pose["eye_rfu_mm"])
                positions[seat].add(eye)
                cameras[seat].add((eye, pose["pitch"], pose["yaw"], pose["hfov"]))
    missing = []
    if index and manifest.get("seat_count"):
        missing = sorted({str(i) for i in range(manifest["seat_count"])} - cameras.keys())
    return {"candidate": primary, "sha256": hashes[primary], "record_decision": record.get("decision"),
            "registered_frames": len(shots), "checked_frames": len(targets),
            "scope": "indexed candidate frames only" if index else "registry only, capture provenance unverified",
            "unique_cameras_by_seat": {s: len(c) for s, c in cameras.items()},
            "distinct_eye_positions": {s: len(c) for s, c in positions.items()},
            "missing_indexed_seats": missing if index else None,
            "identical_views_to_investigate": [names for names in pixels.values() if len(names) > 1],
            "limits": "File and pose evidence only. Verify import, visibility, motion and art independently."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--review", default="production_review.json", help="Task-relative review file")
    parser.add_argument("--index", help="Task-relative cockpit *_review.json pose file")
    args = parser.parse_args()
    try:
        result = check(args.task.resolve(strict=True), args.review, args.index)
        print(json.dumps(result, indent=2))
        if result["missing_indexed_seats"]:
            raise SystemExit(1)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise SystemExit(f"Unverified UE evidence: {exc}") from exc
