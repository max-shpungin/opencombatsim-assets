# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check named continuous features on native BC5 relief or registered UE captures.

This is a regression test for known traces. Use two fixed views for a visible joint.
Store the expected camera with each image trace. Review and reproject the paths
when changing a UV layout, part position, lighting setup or camera.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

from PIL import Image


def normal_map(path):
    raw = path.read_bytes()
    fmt, _, w, h, depth, layers, faces, levels, codec = struct.unpack_from("<9I", raw, 12)
    if (raw[:12] != b"\xabKTX 20\xbb\r\n\x1a\n" or fmt != 141 or not levels
            or depth or layers or faces != 1 or codec):
        raise ValueError("Expected a 2D unsigned BC5 KTX2 normal map")
    start, size, plain = struct.unpack_from("<3Q", raw, 80)
    if size != plain or size != ((w+3)//4)*((h+3)//4)*16 or start+size > len(raw):
        raise ValueError("Incomplete BC5 mip")
    return Image.frombytes("RGB", (w, h), raw[start:start+size], "bcn", (5, "BC5"))


def traces(row):
    """Yield short perpendicular search strips to accommodate edge antialiasing."""
    pad = row["tolerance_px"]
    if not isinstance(pad, int) or pad < 0:
        raise ValueError("Expected a nonnegative integer tolerance")
    if "circle" in row:
        x, y, radius = row["circle"]
        count = row["sectors"]
        if count < 4 or radius <= pad:
            raise ValueError("Degenerate circle")
        for i in range(count):
            a = math.tau*i/count
            yield [(round(x+r*math.cos(a)), round(y+r*math.sin(a)))
                   for r in range(radius-pad, radius+pad+1)]
    else:
        (x, y), (u, v) = row["line"]
        width = math.hypot(u-x, v-y)
        if not width:
            raise ValueError("Degenerate edge")
        n = math.ceil(width)
        for i in range(n+1):
            yield [(round(x+(u-x)*i/n-(v-y)*j/width), round(y+(v-y)*i/n+(u-x)*j/width))
                   for j in range(-pad, pad+1)]


def measure(image, row):
    metric = {
        "normal_xy": lambda r, g, b: math.hypot(r-127.5, g-127.5),
        "red_minus_green": lambda r, g, b: r-g,
        "green": lambda r, g, b: g,
    }[row["signal"]]
    pixels = image.load()
    present = []
    for strip in traces(row):
        if any(not (0 <= x < image.width and 0 <= y < image.height) for x, y in strip):
            raise ValueError("Trace extends outside image")
        present.append(max(metric(*pixels[p]) for p in strip) >= row["minimum"])
    gap = run = 0
    for found in present * (2 if "circle" in row else 1):
        run = 0 if found else run+1
        gap = max(gap, run)
    gap = min(gap, len(present))
    return dict(name=row["name"], samples=len(present), hits=sum(present), longest_gap=gap,
                result="inspect" if gap > row["allowed_gap"] else "clear")


CAMERA = ("pose", "lighting", "resolution", "eye_cm", "aim_cm", "hfov", "level", "surface")


def inspect(root, spec):
    frames = json.loads((root / "inspection.json").read_bytes())["frames"]
    results = []
    for source in spec["sources"]:
        path = (root / source["path"]).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("Expected task-local evidence")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.suffix.lower() == ".ktx2":
            image = normal_map(path)
        else:
            frame = frames[path.stem]
            if (frame["sha256"] != digest or frame["subject"] != "refined"
                    or {k: frame[k] for k in CAMERA} != source["camera"]):
                raise ValueError(f"Unregistered or changed camera for {path.name}")
            with Image.open(path) as img:
                image = img.convert("RGB")
        if list(image.size) != source["size"]:
            raise ValueError(f"Image size changed for {path.name}")
        for row in source["checks"]:
            results.append(dict(path=source["path"], sha256=digest, **measure(image, row)))
    if not results or len({r["name"] for r in results}) != len(results):
        raise ValueError("Supply distinct named checks")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    results = inspect(args.task, json.loads(args.spec.read_bytes()))
    print(json.dumps(results, indent=2))
    raise SystemExit(int(any(r["result"] == "inspect" for r in results)))
