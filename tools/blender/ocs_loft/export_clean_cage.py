#!/usr/bin/env python3
"""Export a clean low-vertex quad control cage from Blender into a diffable PolyForm-licensed TOML table.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Usage:
    blender -b <work_cage>.blend --python-exit-code 1 -P tools/blender/ocs_loft/export_clean_cage.py -- --object GripCage --out grip_cage.toml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Dump a Blender control-cage mesh to clean diffable TOML.")
    parser.add_argument("--object", required=True, help="Blender mesh object name")
    parser.add_argument("--out", type=Path, required=True, help="Output .toml cage file")
    return parser.parse_args(argv)


def main() -> int:
    import bmesh
    import bpy

    args = parse_args()
    obj = bpy.data.objects.get(args.object)
    if obj is None or obj.type != "MESH":
        print(f"ERROR: Mesh object `{args.object}` not found in Blender scene.", file=sys.stderr)
        return 2

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    crease_layer = bm.edges.layers.float.get("crease_edge")
    lines = [
        f"# Clean-room control-cage geometry for `{args.object}` (units: meters, rounded to 0.01 mm).",
        "schema_version = 1",
        f'cage_name = "{args.object}"',
        "verts_m = [",
    ]
    for v in bm.verts:
        lines.append(f"  [{v.co.x:.5f}, {v.co.y:.5f}, {v.co.z:.5f}],")
    lines.append("]")
    lines.append("faces = [")
    for f in bm.faces:
        idxs = ", ".join(str(v.index) for v in f.verts)
        lines.append(f"  [{idxs}],")
    lines.append("]")
    lines.append("edge_creases = [")
    if crease_layer is not None:
        for e in bm.edges:
            w = float(e[crease_layer])
            if w > 1e-4:
                lines.append(f"  [{e.verts[0].index}, {e.verts[1].index}, {w:.3f}],")
    lines.append("]")
    bm.free()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Exported clean control cage `{args.object}` -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
