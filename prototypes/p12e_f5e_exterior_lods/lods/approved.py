# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify Max's P-12e LOD0. Optionally seed a separate, resumable runtime folder."""

import argparse
import hashlib
import json
import shutil
import struct
from pathlib import Path


TASK = Path(__file__).resolve().parents[1]
APPROVED = TASK / "approved-lod0"
STAGE = TASK / "_renders/pass3/runtime"
RECORD_SHA256 = "91a31f6414039247dbd2e5e0cbebd3c1851e8a6aecb954206c16036b875accd4"
MODEL = "f5e_exterior_lod0.glb"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_files(folder, hashes):
    for name, expected in hashes.items():
        path = folder / name
        actual = digest(path)
        if actual != expected:
            raise ValueError(f"{path} is {actual}, expected {expected}")


def verified_source():
    record = APPROVED / "APPROVAL.json"
    if digest(record) != RECORD_SHA256:
        raise ValueError(f"Changed approval record at {record}")
    hashes = json.loads(record.read_bytes())["sha256"]
    check_files(APPROVED, hashes)
    with (APPROVED / MODEL).open("rb") as stream:
        size = struct.unpack_from("<I", stream.read(20), 12)[0]
        doc = json.loads(stream.read(size))
    images = [image["uri"] for image in doc["images"]]
    if len(images) != 20 or sorted([MODEL, *images]) != sorted(hashes):
        raise ValueError("The GLB's external images differ from the approval record")
    return hashes, doc


def stage(hashes):
    # Never overlay a partial or existing production run, even on a retry.
    if not STAGE.exists():
        STAGE.mkdir(parents=True)
        (STAGE / "maps").mkdir()
        for name in hashes:
            with (APPROVED / name).open("rb") as source, (STAGE / name).open("xb") as target:
                shutil.copyfileobj(source, target)
    check_files(STAGE, hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stage", action="store_true",
                      help="Seed _renders/pass3/runtime once. Existing files are only verified.")
    mode.add_argument("--check", type=Path, metavar="DIRECTORY",
                      help="Also compare the runtime LOD0 and its maps in DIRECTORY.")
    args = parser.parse_args()
    hashes, doc = verified_source()
    if args.stage:
        stage(hashes)
    elif args.check is not None:
        check_files(args.check, hashes)
    primitives = [p for m in doc["meshes"] for p in m["primitives"]]
    triangles = sum(doc["accessors"][p["indices"]]["count"] // 3 for p in primitives)
    print(f"Approved LOD0 {hashes[MODEL]} and 20 KTX2 maps verified.")
    print(f"{triangles:,} triangles, {len(primitives)} primitives, {len(doc['materials'])} materials.")
    if args.stage or args.check is not None:
        print(f"Identical LOD0 and maps in {STAGE if args.stage else args.check}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"LOD0 verification failed: {error}")
