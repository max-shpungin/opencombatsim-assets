#!/usr/bin/env python3
"""Render a 4-angle matched Blender sheet of a .glb and composite it beside primary visual_refs views inside .gitignore'd _renders/.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Usage:
    python tools/blender/render_ref_comparison.py --glb prototypes/p02_f5e_gear_flap_panel/f5e_gear_flap_panel.glb --pack f5e_e3_gear_flap_quadrant --out prototypes/p02_f5e_gear_flap_panel/_renders/ref_vs_model_sheet.png
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, PngImagePlugin

REF_COMPARISON_MARKER_KEY = "OCS_REF_COMPARISON_SHEET"
PACK_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")

BLENDER_HELPER_CODE = r"""
import json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
glb_path, out_dir, shots_json = Path(argv[0]), Path(argv[1]), Path(argv[2])
shots_cfg = json.loads(shots_json.read_text(encoding="utf-8"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(glb_path))

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("No mesh objects in GLB")


def bounds_of(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            mins.x, mins.y, mins.z = min(mins.x, wc.x), min(mins.y, wc.y), min(mins.z, wc.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, wc.x), max(maxs.y, wc.y), max(maxs.z, wc.z)
    center = (mins + maxs) * 0.5
    span = max(0.04, (maxs - mins).length)
    return mins, maxs, center, span


def match_objs(keywords):
    if not keywords:
        return meshes
    kws = [k.lower() for k in keywords]
    hits = []
    for o in meshes:
        hay = o.name.lower()
        cid = str(o.get("ocs_control_id", "")).lower()
        if cid:
            hay += " " + cid
        p = o.parent
        while p is not None:
            hay += " " + p.name.lower()
            pcid = str(p.get("ocs_control_id", "")).lower()
            if pcid:
                hay += " " + pcid
            p = p.parent
        if any(k in hay for k in kws):
            hits.append(o)
    return hits if hits else meshes


_, _, full_center, full_span = bounds_of(meshes)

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
    bg.inputs[1].default_value = 1.15

for lname, energy, rot in (("Key", 3.2, (0.65, 0.2, -0.5)), ("Fill", 1.5, (1.1, -0.3, 0.8)), ("Rim", 2.0, (-0.7, 0.0, 2.5))):
    ld = bpy.data.lights.new(lname, type="SUN")
    ld.energy = energy
    lo = bpy.data.objects.new(lname, ld)
    bpy.context.collection.objects.link(lo)
    lo.rotation_euler = rot

cam_data = bpy.data.cameras.new("InspectCam")
cam_data.lens = 50.0
cam_obj = bpy.data.objects.new("InspectCam", cam_data)
bpy.context.collection.objects.link(cam_obj)
scene.camera = cam_obj

PRESET_DIRS = {
    "ortho_front": Vector((0.0, -1.45, 0.12)),
    "front_macro": Vector((0.0, -1.35, 0.04)),
    "inboard_side": Vector((1.40, -0.25, 0.18)),
    "inboard_macro": Vector((1.22, -0.52, 0.28)),
    "oblique_3q": Vector((1.05, -1.05, 0.62)),
    "quadrant_3q": Vector((0.88, -1.12, 0.68)),
    "outboard_top": Vector((-1.05, -0.85, 0.80)),
    "top_plan": Vector((0.0, -0.18, 1.55)),
}

for idx, shot in enumerate(shots_cfg[:4], 1):
    slug = shot.get("slug", f"shot_{idx}")
    kws = shot.get("match_keywords") or []
    preset = shot.get("camera_preset", "oblique_3q")
    target_objs = match_objs(kws)
    _, _, c, s = bounds_of(target_objs) if target_objs else (None, None, full_center, full_span)
    dir_v = PRESET_DIRS.get(preset, PRESET_DIRS["oblique_3q"])
    cam_data.clip_start = max(0.002, s * 0.05)
    cam_data.clip_end = max(100.0, s * 20.0)
    cam_obj.location = c + dir_v * s
    direction = c - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_dir / f"{idx:02d}_{slug}.png")
    bpy.ops.render.render(write_still=True)
"""

TARGET_SHOT_PROFILES: dict[str, dict] = {
    "gear_panel_front": {
        "slug": "gear_panel_front",
        "match_keywords": ["gear", "downlock", "silence", "lg_"],
        "camera_preset": "front_macro",
    },
    "flap_indicator_front": {
        "slug": "flap_indicator_front",
        "match_keywords": ["flap_position", "flap_indicator", "flap_drum", "flaps_window"],
        "camera_preset": "front_macro",
    },
    "throttle_quadrant_3q": {
        "slug": "throttle_quadrant_3q",
        "match_keywords": ["throttle", "quadrant", "flap_lever", "finger"],
        "camera_preset": "quadrant_3q",
    },
    "throttle_right_grip_inboard": {
        "slug": "throttle_right_grip_inboard",
        "match_keywords": ["throttleright", "throttlelever_r", "speed_brake", "flap_thumb", "microphone", "chaff", "sight_cage"],
        "camera_preset": "inboard_macro",
    },
    "throttle_plan_top": {
        "slug": "throttle_plan_top",
        "match_keywords": ["throttle", "quadrant", "flap_lever"],
        "camera_preset": "top_plan",
    },
}

DEFAULT_SHOTS = [
    {"slug": "ortho_front", "match_keywords": [], "camera_preset": "ortho_front"},
    {"slug": "inboard_side", "match_keywords": [], "camera_preset": "inboard_side"},
    {"slug": "oblique_3q", "match_keywords": [], "camera_preset": "oblique_3q"},
    {"slug": "outboard_top", "match_keywords": [], "camera_preset": "outboard_top"},
]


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


def select_comparison_refs(pack_dir: Path) -> tuple[list[tuple[Path, str]], list[dict]]:
    """Select up to 4 primary matched reference views and matching model camera shots."""
    views_dir = pack_dir / "views"
    manifest_p = pack_dir / "MANIFEST.toml"
    chosen_items: list[dict] = []

    if manifest_p.is_file():
        try:
            man = tomllib.loads(manifest_p.read_text(encoding="utf-8"))
            items = list(man.get("items") or [])
            explicit = [it for it in items if it.get("comparison_sheet") is True]
            primary = [it for it in items if it.get("reference_role", "primary_exact_variant") == "primary_exact_variant"]
            if explicit:
                # Preserve target order from catalog while upgrading any target to a real-aircraft OWNER_LOCAL_STUDY macro when present.
                target_order: list[str] = []
                best_by_target: dict[str, dict] = {}
                untargeted: list[dict] = []
                for it in explicit:
                    ct = str(it.get("comparison_target", "")).strip()
                    if not ct:
                        untargeted.append(it)
                        continue
                    if ct not in best_by_target:
                        target_order.append(ct)
                        best_by_target[ct] = it
                    elif (
                        it.get("authority") == "OWNER_LOCAL_STUDY"
                        and it.get("reference_role", "primary_exact_variant") == "primary_exact_variant"
                        and best_by_target[ct].get("authority") != "OWNER_LOCAL_STUDY"
                    ):
                        best_by_target[ct] = it
                chosen_items = [best_by_target[t] for t in target_order] + untargeted
                chosen_items = chosen_items[:4]
                if len(chosen_items) < 4:
                    seen_rel = {it.get("local_rel_path") for it in chosen_items}
                    seen_targets = {
                        str(it.get("comparison_target", "")).strip()
                        for it in chosen_items
                        if str(it.get("comparison_target", "")).strip()
                    }
                    for it in primary:
                        rel = it.get("local_rel_path")
                        ct = str(it.get("comparison_target", "")).strip()
                        if rel in seen_rel or (ct and ct in seen_targets):
                            continue
                        chosen_items.append(it)
                        seen_rel.add(rel)
                        if ct:
                            seen_targets.add(ct)
                        if len(chosen_items) >= 4:
                            break
            elif primary:
                photo_p = [it for it in primary if "photo_" in Path(it.get("local_rel_path", "")).name]
                manual_p = [it for it in primary if "photo_" not in Path(it.get("local_rel_path", "")).name]
                seen_rel: set[str] = set()
                chosen_items = []
                for it in [*photo_p[:2], *manual_p[:2], *primary]:
                    rel = str(it.get("local_rel_path", ""))
                    if rel and rel not in seen_rel:
                        chosen_items.append(it)
                        seen_rel.add(rel)
                    if len(chosen_items) >= 4:
                        break
        except Exception:
            chosen_items = []

    refs: list[tuple[Path, str]] = []
    shots: list[dict] = []
    if chosen_items:
        for idx, it in enumerate(chosen_items[:4]):
            rel = str(it.get("local_rel_path", ""))
            vname = Path(rel).name
            vp = views_dir / vname
            if not vp.is_file():
                continue
            role_tag = " [SEC]" if it.get("reference_role") == "secondary_family_context" else ""
            refs.append((vp, f"REF{role_tag}: {vname}"))
            ctarget = str(it.get("comparison_target", "")).strip()
            if ctarget in TARGET_SHOT_PROFILES:
                shots.append(dict(TARGET_SHOT_PROFILES[ctarget]))
            else:
                shots.append(dict(DEFAULT_SHOTS[idx % len(DEFAULT_SHOTS)]))

    if not refs:
        ref_imgs = sorted([p for p in views_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")])
        photo_refs = [p for p in ref_imgs if "photo_" in p.name]
        manual_refs = [p for p in ref_imgs if "photo_" not in p.name]
        seen_p: set[Path] = set()
        picked: list[Path] = []
        for p in [*photo_refs[:2], *manual_refs[:2], *ref_imgs]:
            if p not in seen_p:
                picked.append(p)
                seen_p.add(p)
            if len(picked) >= 4:
                break
        refs = [(p, f"REF: {p.name}") for p in picked]
        shots = list(DEFAULT_SHOTS[: len(refs)])

    while len(shots) < 4:
        shots.append(dict(DEFAULT_SHOTS[len(shots) % len(DEFAULT_SHOTS)]))
    return refs, shots[:4]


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

    pack_dir = repo_root / "reference_docs" / "visual_refs" / "packs" / args.pack
    views_dir = pack_dir / "views"
    if not views_dir.is_dir():
        print(
            f"ERROR: Missing pre-staged reference pack views `{views_dir}` (run `python tools/proto/sync_visual_refs.py --pack {args.pack}`).",
            file=sys.stderr,
        )
        return 2

    chosen_refs, shots_cfg = select_comparison_refs(pack_dir)

    blender_bin = shutil.which("blender")
    if not blender_bin:
        print("ERROR: `blender` binary not found on PATH.", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as tmpd:
        tmp_path = Path(tmpd)
        helper_py = tmp_path / "render_glb.py"
        shots_json = tmp_path / "shots.json"
        helper_py.write_text(BLENDER_HELPER_CODE, encoding="utf-8")
        shots_json.write_text(json.dumps(shots_cfg, indent=2), encoding="utf-8")
        proc = subprocess.run(
            [
                blender_bin,
                "-b",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "-P",
                str(helper_py),
                "--",
                str(args.glb.resolve()),
                str(tmp_path),
                str(shots_json),
            ],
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
            rp, rlabel = chosen_refs[idx]
            sheet.paste(fit_tile(rp, rlabel, tile_w, tile_h), (idx * tile_w, 0))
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
