#!/usr/bin/env python3
"""Render a 4-angle Blender sheet of a .glb and composite it beside pre-staged visual_refs views inside .gitignore'd _renders/.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Usage:
    python tools/blender/render_ref_comparison.py --glb prototypes/p02_f5e_gear_flap_panel/f5e_gear_flap_panel.glb --pack f5e_e3_gear_flap_quadrant --out prototypes/p02_f5e_gear_flap_panel/_renders/ref_vs_model_sheet.png
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, PngImagePlugin

REF_COMPARISON_MARKER_KEY = "OCS_REF_COMPARISON_SHEET"
PACK_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")

BLENDER_HELPER_CODE = r"""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
glb_path, out_dir = Path(argv[0]), Path(argv[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(glb_path))

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("No mesh objects in GLB")

mins = Vector((1e9, 1e9, 1e9))
maxs = Vector((-1e9, -1e9, -1e9))
for obj in meshes:
    for corner in obj.bound_box:
        wc = obj.matrix_world @ Vector(corner)
        mins.x, mins.y, mins.z = min(mins.x, wc.x), min(mins.y, wc.y), min(mins.z, wc.z)
        maxs.x, maxs.y, maxs.z = max(maxs.x, wc.x), max(maxs.y, wc.y), max(maxs.z, wc.z)

center = (mins + maxs) * 0.5
span = max(0.05, (maxs - mins).length)

scene = bpy.context.scene
avail_engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in avail_engines else ("BLENDER_EEVEE" if "BLENDER_EEVEE" in avail_engines else "CYCLES")
scene.render.resolution_x = 900
scene.render.resolution_y = 675
scene.render.image_settings.file_format = "PNG"

world = bpy.data.worlds.new("RefSheetWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.055, 0.065, 0.08, 1.0)
    bg.inputs[1].default_value = 1.1

for lname, energy, rot in (("Key", 3.2, (0.65, 0.2, -0.5)), ("Fill", 1.5, (1.1, -0.3, 0.8)), ("Rim", 2.0, (-0.7, 0.0, 2.5))):
    ld = bpy.data.lights.new(lname, type="SUN")
    ld.energy = energy
    lo = bpy.data.objects.new(lname, ld)
    bpy.context.collection.objects.link(lo)
    lo.rotation_euler = rot

cam_data = bpy.data.cameras.new("InspectCam")
cam_data.lens = 48.0
cam_obj = bpy.data.objects.new("InspectCam", cam_data)
bpy.context.collection.objects.link(cam_obj)
scene.camera = cam_obj

angles = [
    ("01_ortho_front", Vector((0.0, -span * 1.45, span * 0.12))),
    ("02_inboard_side", Vector((span * 1.40, -span * 0.25, span * 0.18))),
    ("03_oblique_3q", Vector((span * 1.05, -span * 1.05, span * 0.62))),
    ("04_outboard_top", Vector((-span * 1.05, -span * 0.85, span * 0.80))),
]

for slug, offset in angles:
    cam_obj.location = center + offset
    direction = center - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_dir / f"{slug}.png")
    bpy.ops.render.render(write_still=True)
"""


def find_repo_root(start: Path) -> Path:
    proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=str(start),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return Path(proc.stdout.strip()).resolve()
    return Path(__file__).resolve().parents[2]


def fit_tile(img_path: Path, label: str, tile_w: int = 640, tile_h: int = 480) -> Image.Image:
    canvas = Image.new("RGB", (tile_w, tile_h), (13, 20, 28))
    with Image.open(img_path) as im:
        fitted = ImageOps.contain(im.convert("RGB"), (tile_w - 16, tile_h - 38), Image.Resampling.LANCZOS)
    ox = (tile_w - fitted.width) // 2
    oy = 30 + (tile_h - 38 - fitted.height) // 2
    canvas.paste(fitted, (ox, oy))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([(0, 0), (tile_w - 1, 26)], fill=(20, 31, 43))
    draw.text((10, 7), label[:78], fill=(52, 211, 153))
    draw.rectangle([(0, 0), (tile_w - 1, tile_h - 1)], outline=(36, 53, 71))
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Composite a side-by-side Reference Views vs. Blender GLB contact sheet into .gitignore'd _renders/."
    )
    parser.add_argument("--glb", type=Path, required=True, help="Exported .glb model to inspect")
    parser.add_argument("--pack", required=True, help="Pre-staged visual reference pack_id")
    parser.add_argument("--out", type=Path, required=True, help="Output PNG path (MUST reside inside a _renders/ folder)")
    args = parser.parse_args()

    if not PACK_SLUG_RE.match(args.pack):
        print(f"ERROR: Invalid visual reference pack slug `{args.pack}`.", file=sys.stderr)
        return 2

    repo_root = find_repo_root(Path(__file__).resolve().parent)
    out_resolved = args.out.resolve()
    if "_renders" not in out_resolved.parts:
        print(
            f"ERROR: Refusing to write reference comparison sheet outside `.gitignore`d `_renders/`: {out_resolved}",
            file=sys.stderr,
        )
        return 2
    try:
        rel_to_repo = out_resolved.relative_to(repo_root)
        if not rel_to_repo.parts or rel_to_repo.parts[0] != "prototypes":
            print(
                f"ERROR: In-repo reference comparison sheets MUST reside under `prototypes/<id>/_renders/`: {out_resolved}",
                file=sys.stderr,
            )
            return 2
    except ValueError:
        pass

    views_dir = repo_root / "reference_docs" / "visual_refs" / "packs" / args.pack / "views"
    if not views_dir.is_dir():
        print(
            f"ERROR: Missing pre-staged reference pack views `{views_dir}` (run `python tools/proto/sync_visual_refs.py --pack {args.pack}`).",
            file=sys.stderr,
        )
        return 2

    ref_imgs = sorted([p for p in views_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")])
    photo_refs = [p for p in ref_imgs if "photo_" in p.name]
    manual_refs = [p for p in ref_imgs if "photo_" not in p.name]
    chosen_refs = (photo_refs[:3] + manual_refs[:2])[:4]
    if not chosen_refs:
        chosen_refs = ref_imgs[:4]

    blender_bin = shutil.which("blender")
    if not blender_bin:
        print("ERROR: `blender` binary not found on PATH.", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as tmpd:
        tmp_path = Path(tmpd)
        helper_py = tmp_path / "render_glb.py"
        helper_py.write_text(BLENDER_HELPER_CODE, encoding="utf-8")
        proc = subprocess.run(
            [blender_bin, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(helper_py), "--", str(args.glb.resolve()), str(tmp_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            print(f"ERROR: Headless Blender comparison render failed:\n{proc.stderr}\n{proc.stdout}", file=sys.stderr)
            return 3
        model_imgs = sorted(tmp_path.glob("0*.png"))

        cols = 4
        tile_w, tile_h = 640, 480
        sheet = Image.new("RGB", (cols * tile_w, 2 * tile_h), (7, 11, 16))
        for idx in range(min(cols, len(chosen_refs))):
            rp = chosen_refs[idx]
            sheet.paste(fit_tile(rp, f"REF [{args.pack}]: {rp.name}", tile_w, tile_h), (idx * tile_w, 0))
        for idx in range(min(cols, len(model_imgs))):
            mp = model_imgs[idx]
            sheet.paste(fit_tile(mp, f"BLENDER GLB: {mp.stem}", tile_w, tile_h), (idx * tile_w, tile_h))

        out_resolved.parent.mkdir(parents=True, exist_ok=True)
        pnginfo = PngImagePlugin.PngInfo()
        pnginfo.add_text(REF_COMPARISON_MARKER_KEY, "1")
        pnginfo.add_text("OCS_REF_PACK_ID", args.pack)
        sheet.save(out_resolved, format="PNG", pnginfo=pnginfo, optimize=True)

    print(f"Wrote gitignored visual-reference vs. model contact sheet -> {out_resolved}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
