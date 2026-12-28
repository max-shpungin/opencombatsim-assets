#!/usr/bin/env python3
"""Enforce Codex positive writable allowlist & read-only firewall, validate outputs, write RECEIPT.json/MD, and commit on proto/<id>.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import re
import struct
import subprocess
import sys
import tomllib
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
BLENDER_TOOLS_DIR = THIS_DIR.parent / "blender"
for _p in (str(THIS_DIR), str(BLENDER_TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ocs_mil_std.controls import VALID_OCS_SOUND_PROFILES
from production import branch_for, check_family_candidates, check_review, matches_task_id
from rigid_skin import rigid_joint_geometry
from scratch_hygiene import prune_completed_task_renders
from start_next_task import main_ref
from sync_visual_refs import IMAGE_EXTS, compute_dhash_and_luma_std, verify_pack_on_disk
import reference_scan
from verify_exterior import verify_exterior_manifest

try:
    from PIL import Image
except ImportError:
    Image = None

CODE_NOTICE_EXTS = (".py", ".js", ".mjs", ".hlsl", ".cpp", ".h", ".hpp", ".html", ".htm")
CODE_NOTICE_TOKENS = (
    "Max Shpungin",
    "LGPL-3.0-only",
)
CPP_MIT_TOKENS = (
    "Max Shpungin",
    "MIT OR Apache-2.0",
)
LOOSE_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tga", ".tif", ".tiff")
MIN_DHASH_LUMA_STD = 8.0
MIN_DHASH_BIT_COUNT = 6
MAX_DHASH_BIT_COUNT = 58


def _is_informative_dhash(dhash_hex: str, luma_std: float) -> bool:
    if luma_std < MIN_DHASH_LUMA_STD or not isinstance(dhash_hex, str) or len(dhash_hex) != 16:
        return False
    try:
        bc = int(dhash_hex, 16).bit_count()
    except ValueError:
        return False
    return MIN_DHASH_BIT_COUNT <= bc <= MAX_DHASH_BIT_COUNT

SHARED_WRITABLE_PREFIXES = (

    "prototypes/ue5_harness/",
    "tools/blender/",
    "assets/prototypes/",
)

READ_ONLY_PREFIXES = (
    "prototypes/browser_harness/",
    "tools/asset_review/",
    "tools/proto/",
    "crates/",
    "modules/",
    "tools/ci/",
    ".agents/",
    "web/",
    "data/",
    "reference_docs/",
    "reference_repos/",
)

READ_ONLY_EXACT = {
    "AGENTS.md",
    "GEMINI.md",
    "ARCHITECTURE.md",
    "Cargo.toml",
    "Cargo.lock",
    "deny.toml",
    "LICENSE",
    "LICENSE-CODE",
    "LICENSE-ASSETS",
    "CONTRIBUTING.md",
    ".gitignore",
    "README.md",
    "queue.toml",
    "prototypes/queue.toml",
    "EXTERIOR_PLAYBOOK.md",
    "docs/ASSET_PROTOTYPE_QUEUE.md",
    "docs/HANDOFF.md",
    "docs/ROADMAP_WAVES.md",
    "docs/OCS_SYSTEMS_SPEC.md",
    "docs/OCS_PARITY_MATRIX.md",
    "docs/MATURITY.md",
    "docs/roadmap.html",
}

MAX_REVIEW_PACKET_BYTES = 20 * 1024 * 1024
DUAL_SEAT_COCKPIT_MAX_HTML_BYTES = 28 * 1024 * 1024


def review_packet_limit(task: dict) -> int:
    """Use the queue declaration independently of the packet's embedded data."""
    seats = task.get("seat_count")
    if task.get("quality_tier") == "hero_cockpit" and type(seats) is int and seats == 2:
        return DUAL_SEAT_COCKPIT_MAX_HTML_BYTES
    return MAX_REVIEW_PACKET_BYTES


def run_git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        text=True,
        capture_output=True,
        check=check,
    )


def git_ref_exists(repo: Path, ref: str) -> bool:
    return run_git(repo, ["rev-parse", "--verify", "--quiet", ref], check=False).returncode == 0


def resolve_transitive_prereq_dirs(queue: dict, task_id: str) -> set[str]:
    by_id = {t["id"].upper(): t for t in queue.get("tasks", [])}
    dirs: set[str] = set()
    visited: set[str] = set()

    def dfs(tid: str) -> None:
        t = by_id.get(tid.upper())
        if not t:
            return
        for dep in t.get("depends_on_proto", []):
            du = dep.upper()
            if du not in visited and du in by_id:
                visited.add(du)
                dirs.add(by_id[du]["dir"].rstrip("/") + "/")
                dfs(du)

    dfs(task_id)
    return dirs


def is_path_permitted(rel_posix: str, writable_prefixes: tuple[str, ...]) -> bool:
    norm = rel_posix.replace("\\", "/").lstrip("./")
    if norm in READ_ONLY_EXACT or any(norm.startswith(p) for p in READ_ONLY_PREFIXES):
        return False
    return any(norm.startswith(p) for p in writable_prefixes)


def collect_touched_paths(repo: Path, base_ref: str) -> tuple[list[str], list[str]]:
    committed: set[str] = set()
    diff_committed = run_git(
        repo, ["diff", "--name-only", "--no-renames", f"{base_ref}...HEAD"], check=False
    )
    if diff_committed.returncode == 0:
        for ln in diff_committed.stdout.splitlines():
            if ln.strip():
                committed.add(ln.strip())

    working: set[str] = set()
    status = run_git(repo, ["status", "--porcelain", "-uall"])
    for ln in status.stdout.splitlines():
        if not ln.strip():
            continue
        path_part = ln[3:].strip()
        if " -> " in path_part:
            old_p, new_p = path_part.split(" -> ", 1)
            for p in (old_p.strip().strip('"'), new_p.strip().strip('"')):
                if p:
                    working.add(p)
        else:
            p = path_part.strip('"')
            if p:
                working.add(p)
    return sorted(committed), sorted(working)


def _parse_glb_chunks(glb_bytes: bytes) -> tuple[dict, bytes]:
    if len(glb_bytes) < 20:
        raise ValueError("Truncated GLB (< 20 bytes)")
    magic, version, _tot, json_len, chunk_type = struct.unpack("<4sIIII", glb_bytes[:20])
    if magic != b"glTF" or version != 2 or chunk_type != 0x4E4F534A or 20 + json_len > len(glb_bytes):
        raise ValueError("Invalid GLB JSON chunk header")
    doc = json.loads(glb_bytes[20 : 20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_blob = b""
    if bin_off + 8 <= len(glb_bytes):
        bin_len, bin_type = struct.unpack("<II", glb_bytes[bin_off : bin_off + 8])
        if bin_type == 0x004E4942 and bin_off + 8 + bin_len <= len(glb_bytes):
            bin_blob = glb_bytes[bin_off + 8 : bin_off + 8 + bin_len]
    return doc, bin_blob


def _extract_glb_embedded_images(glb_path: Path) -> list[tuple[str, bytes]]:
    doc, bin_blob = _parse_glb_chunks(glb_path.read_bytes())
    bviews = doc.get("bufferViews") or []
    extracted: list[tuple[str, bytes]] = []
    for idx, img in enumerate(doc.get("images") or []):
        label = f"{glb_path.name}#image[{idx}:{img.get('name', 'unnamed')}]"
        bv_idx = img.get("bufferView")
        if isinstance(bv_idx, int) and 0 <= bv_idx < len(bviews):
            bv = bviews[bv_idx]
            off = int(bv.get("byteOffset", 0))
            ln = int(bv.get("byteLength", 0))
            if 0 <= off and off + ln <= len(bin_blob) and ln > 0:
                extracted.append((label, bin_blob[off : off + ln]))
        uri = img.get("uri")
        if isinstance(uri, str) and uri.startswith("data:image/") and ";base64," in uri:
            b64_part = uri.split(";base64,", 1)[1]
            extracted.append((label, base64.b64decode(b64_part)))
    return extracted


def audit_code_license_notices(repo: Path, touched_rel_paths: list[str]) -> list[str]:
    """Enforce LGPL-3.0-only (or MIT OR Apache-2.0 on C++ harness) SPDX header on all touched code/shader/HTML files."""
    errors: list[str] = []
    for rel in sorted(set(touched_rel_paths)):
        norm = rel.replace("\\", "/").lstrip("./")
        if "/_renders/" in f"/{norm}" or not norm.lower().endswith(CODE_NOTICE_EXTS):
            continue
        fp = repo / norm
        if not fp.is_file():
            continue
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        header = "\n".join(txt.splitlines()[:25])
        is_cpp = norm.lower().endswith((".cpp", ".h", ".hpp"))
        has_lgpl = all(tok in header for tok in CODE_NOTICE_TOKENS)
        has_mit = all(tok in header for tok in CPP_MIT_TOKENS)
        if not (has_mit if is_cpp else (has_lgpl or has_mit)):
            expected = "SPDX-License-Identifier: MIT OR Apache-2.0" if is_cpp else "SPDX-License-Identifier: LGPL-3.0-only"
            errors.append(
                f"`{norm}` is missing `{expected}` and `Max Shpungin` notice header"
            )
    return errors


def _trim_uniform_letterbox(tile_im):
    """Trim uniform solid-color header/letterbox bars around a pasted contact-sheet tile before dHash probing."""
    gray = tile_im.convert("L")
    tw, th = gray.size
    if tw < 48 or th < 48:
        return None
    px = gray.tobytes()  # 8-bit L, one byte per pixel
    # Skip 1px border outline drawn around tiles
    inset = 2
    col_active = []
    for x in range(inset, tw - inset):
        vals = [px[y * tw + x] for y in range(inset + 26, th - inset, max(1, (th - 30) // 32))]
        if vals and (max(vals) - min(vals)) > 14:
            col_active.append(x)
    row_active = []
    for y in range(inset + 26, th - inset):
        vals = [px[y * tw + x] for x in range(inset, tw - inset, max(1, (tw - 4) // 32))]
        if vals and (max(vals) - min(vals)) > 14:
            row_active.append(y)
    if not col_active or not row_active:
        return None
    x0, x1 = col_active[0], col_active[-1] + 1
    y0, y1 = row_active[0], row_active[-1] + 1
    if (x1 - x0) >= 48 and (y1 - y0) >= 48:
        return tile_im.crop((x0, y0, x1, y1))
    return None


def _iter_contact_sheet_subregions(im) -> list[tuple[str, object]]:
    """Extract candidate grid tiles from wide multi-panel images to catch composite contact sheets even if re-encoded."""
    w, h = im.size
    regions: list[tuple[str, object]] = []
    if w >= 1024 and h >= 600:
        for cols, rows in ((4, 2), (2, 2)):
            tw, th = w // cols, h // rows
            if tw < 180 or th < 140:
                continue
            for r in range(rows):
                for c in range(cols):
                    x0, y0 = c * tw, r * th
                    tile = im.crop((x0, y0, x0 + tw, y0 + th))
                    regions.append((f"grid_{cols}x{rows}[{r},{c}]", tile))
                    trimmed = _trim_uniform_letterbox(tile)
                    if trimmed is not None:
                        regions.append((f"tile_unboxed_{cols}x{rows}[{r},{c}]", trimmed))
    return regions


def _comparison_sample(vault: Path, entry: dict) -> bytes | None:
    """Use only the locked bytes. If unavailable, retain the original near-hash rejection."""
    rel = entry.get("local_rel_path")
    if not rel or Image is None:
        return None
    path = (vault / rel).resolve()
    if not path.is_relative_to(vault.resolve()) or not path.is_file():
        return None
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != str(entry.get("sha256", "")).lower():
        return None
    with Image.open(io.BytesIO(raw)) as image:
        return reference_scan.sample(image)


def _scan_reference_blob(digest, blob, references):
    exact, photos = references
    if b"OCS_REF_COMPARISON_SHEET" in blob:
        return "embeds a reference comparison contact sheet (OCS_REF_COMPARISON_SHEET)"
    if digest in exact:
        return f"embeds verbatim bytes of visual_refs item `{exact[digest]}` (SHA-256={digest[:16]}...)"
    if Image is None or not photos:
        return ""
    # Pillow cannot decode GPU block-compressed KTX2. Its exact bytes and
    # reference markers have still been checked above.
    if blob.startswith(b"\xabKTX 20\xbb\r\n\x1a\n"):
        return ""
    with Image.open(io.BytesIO(blob)) as image:
        if str(image.info.get("OCS_REF_COMPARISON_SHEET", "")) == "1":
            return "carries OCS_REF_COMPARISON_SHEET=1 metadata"
        for tag, region in [("full", image), *_iter_contact_sheet_subregions(image)]:
            dh, std = compute_dhash_and_luma_std(region)
            if not _is_informative_dhash(dh, std):
                continue
            code, thumb = int(dh, 16), None
            radius = 4 if tag == "full" else 3
            for sid, source_code, source in photos:
                distance = (source_code ^ code).bit_count()
                # Also catch re-encodes just outside the original radius.
                if distance > 8:
                    continue
                if thumb is None:
                    thumb = reference_scan.sample(region)
                if reference_scan.confirm(thumb, source, near_hash=distance <= radius):
                    return (f"({tag}) perceptually matches reference photograph `{sid}` "
                            f"(dHash distance={distance}). Never bake reference imagery into output.")
    return ""


def _reference_blobs(repo, files):
    """Yield embedded and loose images in order without retaining the whole branch."""
    for fp in sorted(files):
        low = fp.name.lower()
        try:
            label = fp.relative_to(repo).as_posix()
        except ValueError:
            label = fp.name
        if low.endswith(".glb"):
            yield from _extract_glb_embedded_images(fp)
        elif low.endswith((".html", ".htm")):
            html = fp.read_text(encoding="utf-8", errors="ignore")
            for idx, m in enumerate(re.finditer(r"data:image/[A-Za-z0-9.+-]+;base64,([A-Za-z0-9+/=]+)", html)):
                yield f"{label}#data_uri[{idx}]", base64.b64decode(m.group(1), validate=True)
        elif low.endswith(LOOSE_IMAGE_EXTS):
            yield label, fp.read_bytes()


def audit_zero_reference_photo_leak(
    repo: Path,
    task_dir: Path,
    task: dict | None = None,
    touched_rel_paths: list[str] | None = None,
) -> list[str]:
    """Ensure zero downloaded reference photo bytes, contact sheets, or perceptual dHashes leak into deliverables."""
    ref_packs = list((task or {}).get("ref_packs") or [])
    lock_path = repo / "reference_docs" / "visual_refs" / "MANIFEST.json"
    violations: list[str] = []

    if ref_packs:
        if Image is None:
            return ["Pillow (`PIL`) is required to enforce the Clean-Room Visual-Reference dHash Firewall when `ref_packs` is declared."]
        if not lock_path.is_file():
            return [f"Missing `{lock_path.as_posix()}` required to audit declared `ref_packs = {ref_packs}` (fail-closed)."]
        for pid in ref_packs:
            ok, verrs, _ = verify_pack_on_disk(repo, pid)
            if not ok:
                violations.extend([f"[{pid}] Pre-staged reference pack verification failed: {e}" for e in verrs])
        if violations:
            return violations

    ref_sha_map: dict[str, str] = {}
    ref_photo_dhashes: list[tuple[str, int, bytes | None]] = []
    seen_dhash_keys = set()

    def _register_dhash(sid: str, dh: str, std: float, sample: bytes | None) -> None:
        key = (sid, dh, sample)
        if _is_informative_dhash(dh, std) and key not in seen_dhash_keys:
            seen_dhash_keys.add(key)
            ref_photo_dhashes.append((sid, int(dh, 16), sample))

    if lock_path.is_file():
        try:
            lock_doc = json.loads(lock_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return [f"Corrupt `{lock_path.as_posix()}` ({exc}); refusing to bypass visual-reference leak audit."]

        for entry in [*(lock_doc.get("sources") or []), *(lock_doc.get("pack_views") or [])]:
            sid = entry.get("source_id") or entry.get("local_rel_path") or "ref"
            sha = entry.get("sha256")
            if isinstance(sha, str) and len(sha) == 64:
                ref_sha_map[sha.lower()] = sid
            if entry.get("source_kind") == "photo":
                dh = entry.get("dhash_hex")
                std = float(entry.get("luma_std", 0.0))
                if isinstance(dh, str):
                    try:
                        sample = _comparison_sample(lock_path.parent, entry)
                    except (OSError, ValueError) as exc:
                        return [f"Cannot decode locked reference {sid} ({exc})"]
                    _register_dhash(sid, dh, std, sample)

    # Unconditionally hash all local .gitignore'd owner_study images on disk (fail closed across all tasks).
    study_roots = [repo / "reference_docs" / "visual_refs" / "owner_study"]
    if task and task.get("owner_study"):
        study_roots.append(repo / task["owner_study"])
        if len(list(study_roots[-1].glob("*.png"))) < 6 or not (study_roots[-1] / "11-00751 Diagram.pdf").is_file():
            return ["Missing required OTTO owner study"]
    for owner_study_root in study_roots:
        if not owner_study_root.is_dir():
            continue
        owner_imgs = sorted(
            fp for fp in owner_study_root.rglob("*")
            if fp.is_file() and fp.suffix.lower() in IMAGE_EXTS
        )
        if owner_imgs:
            if Image is None:
                return [
                    "Pillow (`PIL`) is required to enforce the Clean-Room Visual-Reference dHash Firewall "
                    f"for {len(owner_imgs)} local `owner_study` image(s) under `{owner_study_root.as_posix()}`."
                ]
            for ofp in owner_imgs:
                rel_id = f"owner_study/{ofp.relative_to(owner_study_root).as_posix()}"
                raw_o = ofp.read_bytes()
                ref_sha_map[hashlib.sha256(raw_o).hexdigest()] = rel_id
                try:
                    with Image.open(io.BytesIO(raw_o)) as oim:
                        odh, ostd = compute_dhash_and_luma_std(oim)
                        _register_dhash(rel_id, odh, ostd, reference_scan.sample(oim))
                except Exception as exc:
                    return [f"Failed to decode local `owner_study` image `{rel_id}` for dHash firewall ({exc}); failing closed."]

    scan_files: set[Path] = set()
    if task_dir.is_dir():
        for p in task_dir.rglob("*"):
            if p.is_file() and "_renders" not in p.parts:
                scan_files.add(p.resolve())
    for rel in touched_rel_paths or []:
        p = (repo / rel).resolve()
        if p.is_file() and "_renders" not in p.parts:
            scan_files.add(p)

    if ref_photo_dhashes and Image is None:
        return ["Pillow is required to compare the locked reference photographs."]
    try:
        blobs = _reference_blobs(repo.resolve(), scan_files)
        for label, issue in reference_scan.scan_unique(
            blobs, _scan_reference_blob, (ref_sha_map, ref_photo_dhashes)
        ):
            violations.append(f"{label} {issue}")
    except Exception as exc:
        violations.append(f"Reference scan could not complete. Refusing delivery ({exc}).")
    return violations


def audit_spec_sheet_completeness(repo: Path, task: dict, task_dir: Path, allow_partial: bool) -> list[str]:
    """Verify exported primary .glb sound-profile allowlist and mandatory geometry-backed controls, displays & structural nodes in SPEC_SHEET.toml."""
    ref_packs = task.get("ref_packs") or []
    manifest_p = task_dir / "asset_manifest.toml"
    if not manifest_p.is_file():
        return []
    am = tomllib.loads(manifest_p.read_text(encoding="utf-8"))
    primary_glb = task_dir / am.get("primary_file", "")
    if not primary_glb.is_file() or primary_glb.suffix.lower() != ".glb":
        return []

    doc, bin_blob = _parse_glb_chunks(primary_glb.read_bytes())
    joint_nodes = rigid_joint_geometry(doc, bin_blob)
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    materials = doc.get("materials") or []

    def node_has_geometry(n_idx: int, seen: set[int], *, articulated: bool = False) -> bool:
        if n_idx in seen or not (0 <= n_idx < len(nodes)):
            return False
        seen.add(n_idx)
        if articulated and n_idx in joint_nodes:
            return True
        nd = nodes[n_idx]
        m_idx = nd.get("mesh")
        if type(m_idx) is int and 0 <= m_idx < len(meshes) and (meshes[m_idx].get("primitives") or []):
            return True
        return any(node_has_geometry(c, seen, articulated=articulated)
                   for c in (nd.get("children") or []) if type(c) is int)

    used_material_names: set[str] = set()
    for m in meshes:
        for prim in m.get("primitives") or []:
            mat_idx = prim.get("material")
            if isinstance(mat_idx, int) and 0 <= mat_idx < len(materials):
                mname = materials[mat_idx].get("name")
                if isinstance(mname, str) and mname:
                    used_material_names.add(mname)

    found_controls: dict[str, dict] = {}
    geometry_node_names: set[str] = set()
    rigid_part_names: set[str] = set()
    sound_profile_errors: list[str] = []
    for idx, nd in enumerate(nodes):
        has_geom = node_has_geometry(idx, set())
        nname = nd.get("name")
        if isinstance(nname, str) and nname:
            if has_geom:
                geometry_node_names.add(nname)
            elif joint_nodes and node_has_geometry(idx, set(), articulated=True):
                rigid_part_names.add(nname)
        extras = nd.get("extras") or {}
        if isinstance(extras, dict):
            sprof = extras.get("ocs_sound_profile")
            if sprof is not None and (not isinstance(sprof, str) or sprof not in VALID_OCS_SOUND_PROFILES):
                sound_profile_errors.append(
                    f"Node `{nname or idx}` in {primary_glb.name} has invalid `ocs_sound_profile = {sprof!r}` "
                    f"(expected one of {sorted(VALID_OCS_SOUND_PROFILES)})"
                )
        if isinstance(extras, dict) and isinstance(extras.get("ocs_control_id"), str):
            cid = extras["ocs_control_id"]
            if has_geom:
                found_controls[cid] = {
                    "kind": extras.get("ocs_control_kind"),
                    "seat_id": extras.get("ocs_seat_id"),
                    "sound_profile": extras.get("ocs_sound_profile"),
                }

    errors: list[str] = list(sound_profile_errors)
    if allow_partial or not ref_packs:
        return errors
    spec_scope_raw = task.get("spec_control_ids")
    spec_scope: set[str] | None = (
        {str(x) for x in spec_scope_raw if isinstance(x, str) and x}
        if isinstance(spec_scope_raw, list) and spec_scope_raw
        else None
    )
    matched_scope_ids: set[str] = set()
    for pid in ref_packs:
        spec_p = repo / "tools" / "proto" / "ref_specs" / pid / "SPEC_SHEET.toml"
        if not spec_p.is_file():
            continue
        sp = tomllib.loads(spec_p.read_text(encoding="utf-8"))
        req_displays = sp.get("required_display_materials")
        enforce_displays = spec_scope is None or bool(task.get("enforce_spec_displays", False))
        if enforce_displays and isinstance(req_displays, list) and task.get("asset_class") == "cockpit":
            for dmat in req_displays:
                if dmat not in used_material_names:
                    errors.append(
                        f"[{pid}/SPEC_SHEET.toml] Missing required mesh-bound display material `{dmat}` in {primary_glb.name}"
                    )

        for ctrl in sp.get("controls") or []:
            cid = ctrl.get("id", "")
            if spec_scope is not None:
                if cid not in spec_scope:
                    continue
                matched_scope_ids.add(cid)
            tier = ctrl.get("interactivity_tier")
            if tier == "interactive_bound" and task.get("asset_class") == "cockpit":
                if cid not in found_controls:
                    errors.append(
                        f"[{pid}/SPEC_SHEET.toml] Missing required geometry-backed interactive `ocs_control_id = \"{cid}\"` in {primary_glb.name}"
                    )
                else:
                    fc = found_controls[cid]
                    exp_kind = ctrl.get("ocs_control_kind")
                    if isinstance(exp_kind, str) and fc.get("kind") != exp_kind:
                        errors.append(
                            f"[{pid}/SPEC_SHEET.toml] Control `{cid}` has `ocs_control_kind = \"{fc.get('kind')}\"` in {primary_glb.name}, expected `\"{exp_kind}\"`"
                        )
                    exp_seat = ctrl.get("ocs_seat_id")
                    actual_seat = fc.get("seat_id")
                    if isinstance(exp_seat, int) and (
                        not isinstance(actual_seat, int) or isinstance(actual_seat, bool) or actual_seat != exp_seat
                    ):
                        errors.append(
                            f"[{pid}/SPEC_SHEET.toml] Control `{cid}` has `ocs_seat_id = {actual_seat}` in {primary_glb.name}, expected `{exp_seat}`"
                        )
                    exp_sprof = ctrl.get("ocs_sound_profile")
                    actual_sprof = fc.get("sound_profile")
                    if isinstance(exp_sprof, str) and actual_sprof != exp_sprof:
                        errors.append(
                            f"[{pid}/SPEC_SHEET.toml] Control `{cid}` has `ocs_sound_profile = {actual_sprof!r}` in {primary_glb.name}, expected `{exp_sprof}`"
                        )

            req_nodes: list[str] = []
            rn_single = ctrl.get("required_node_name")
            if isinstance(rn_single, str) and rn_single:
                req_nodes.append(rn_single)
            rn_multi = ctrl.get("required_node_names")
            if isinstance(rn_multi, list):
                req_nodes.extend([str(x) for x in rn_multi if isinstance(x, str) and x])

            for req_node in req_nodes:
                rigid_part = tier == "articulated_structural" and req_node in rigid_part_names
                if req_node not in geometry_node_names and not rigid_part:
                    errors.append(
                        f"[{pid}/SPEC_SHEET.toml] Missing required geometry-backed sub-part node `{req_node}` (`{cid}`) in {primary_glb.name} "
                        "(controls/features in SPEC_SHEET.toml must never be omitted, left as zero-mesh empties, or collapsed into blank caps)"
                    )
    if spec_scope is not None:
        unmatched = sorted(spec_scope - matched_scope_ids)
        if unmatched:
            errors.append(
                f"Task `{task.get('id')}` declares `spec_control_ids` not present in declared `ref_packs`: {unmatched}"
            )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate prototype boundaries/deliverables, write completion receipt, and commit on proto/<id>."
    )
    parser.add_argument("--id", dest="task_id", required=True, help="Prototype task ID (e.g. P-01)")
    parser.add_argument("--summary", required=True, help="Concise plain-English completion summary")
    parser.add_argument("--notes", default="", help="Optional plain-English owner review notes or findings")
    parser.add_argument("--repo", type=Path, default=None, help="Repository/worktree root (defaults to git toplevel)")
    parser.add_argument("--push", action="store_true", help="Push the proto/<id> branch to origin after committing")
    parser.add_argument("--keep-renders", action="store_true", help="Skip automatic `_renders/` scratch pruning after receipt commit")
    parser.add_argument("--dry-run", action="store_true", help="Validate without writing receipt or committing")
    args = parser.parse_args()

    cwd = args.repo.resolve() if args.repo else Path.cwd()
    top = run_git(cwd, ["rev-parse", "--show-toplevel"], check=False)
    if top.returncode != 0:
        print(f"ERROR: Not inside a Git repository ({cwd})", file=sys.stderr)
        return 2
    repo = Path(top.stdout.strip())

    tid_query = args.task_id.strip()
    current_branch = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    if current_branch == "main":
        print("ERROR: Refusing to commit prototype work directly on `main`.", file=sys.stderr)
        return 2
    try:
        base_ref = main_ref(repo)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 2
    base_sha = run_git(repo, ["merge-base", base_ref, "HEAD"]).stdout.strip()
    queue_path = repo / "queue.toml"
    if not queue_path.is_file():
        queue_path = repo / "prototypes" / "queue.toml"
    if not queue_path.is_file():
        print("ERROR: Missing queue.toml (or prototypes/queue.toml)", file=sys.stderr)
        return 2
    queue = tomllib.loads(queue_path.read_text(encoding="utf-8"))
    task = next((t for t in queue.get("tasks", []) if matches_task_id(t, tid_query)), None)
    if task is None:
        print(f"ERROR: Task `{tid_query}` not found in {queue_path.name}", file=sys.stderr)
        return 2

    tid = task["id"]
    expected_branch = branch_for(task)
    if current_branch != expected_branch or task.get("status") == "done":
        print(f"ERROR: Expected an active task on {expected_branch}, current branch {current_branch}", file=sys.stderr)
        return 2
    if not args.summary.strip():
        print("ERROR: A production receipt requires full validation and a summary.", file=sys.stderr)
        return 2
    task_prefix = task["dir"].rstrip("/") + "/"
    active_writable = (task_prefix, *SHARED_WRITABLE_PREFIXES)
    prereq_dirs = tuple(sorted(resolve_transitive_prereq_dirs(queue, tid)))
    branch_writable = (*active_writable, *prereq_dirs)
    # Prerequisite merges can bring shared code. Review-only work must leave it untouched.
    if task.get("stage") in {"audit", "acceptance"}:
        active_writable = (task_prefix,)
    elif task.get("stage") == "baseline":
        active_writable = (task_prefix, "prototypes/ue5_harness/")

    # 1. Enforce positive writable allowlist + Read-Only Firewall (no renames bypass)
    committed, working = collect_touched_paths(repo, base_ref)
    violations = sorted(
        {p for p in committed if not is_path_permitted(p, branch_writable)}
        | {p for p in working if not is_path_permitted(p, active_writable)}
    )
    if violations:
        print(
            f"ERROR: Read-Only Firewall violation! Writable paths for {tid}: {', '.join(active_writable)}",
            file=sys.stderr,
        )
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 3

    # 1b. Enforce LGPL-3.0-only / MIT OR Apache-2.0 SPDX header on touched code/HTML files
    touched_for_checks = sorted(set(committed) | set(working))
    notice_errors = audit_code_license_notices(repo, touched_for_checks)
    if notice_errors:
        print("ERROR: Licensing Firewall violation (missing LGPL-3.0-only / MIT OR Apache-2.0 notice header):", file=sys.stderr)
        for ne in notice_errors:
            print(f"  - {ne}", file=sys.stderr)
        return 3

    task_dir = repo / task["dir"]
    if not task_dir.is_dir():
        print(f"ERROR: Expected task directory does not exist: {task['dir']}", file=sys.stderr)
        return 3

    # 2. Check the reviewed candidate and validate every member through the sibling SDK.
    try:
        review, manifests = check_review(task_dir, task)
        if task.get("stage") == "acceptance":
            check_family_candidates(repo, queue, task)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print(f"ERROR: Incomplete production review for {tid}: {exc}", file=sys.stderr)
        return 4
    validator_output = {}
    for manifest_path in manifests:
        import os as _os
        core_repo = Path(_os.environ.get("OCS_CORE_REPO", str(repo.parent / "ocs-local"))).resolve()
        prebuilt_exe = core_repo / "target" / "release" / ("ocs-runner.exe" if sys.platform == "win32" else "ocs-runner")
        if prebuilt_exe.is_file():
            val_cmd = [str(prebuilt_exe), "check-asset", "--manifest", str(manifest_path), "--json"]
        else:
            val_cmd = [
                "cargo", "run", "--quiet", "--release",
                "--manifest-path", str(core_repo / "Cargo.toml"),
                "-p", "ocs-runner", "--",
                "check-asset", "--manifest", str(manifest_path), "--json",
            ]
        proc = subprocess.run(val_cmd, cwd=str(repo), text=True, capture_output=True)
        if proc.returncode != 0:
            print(
                f"ERROR: `ocs-runner check-asset` failed for {manifest_path}:\n{proc.stderr}\n{proc.stdout}",
                file=sys.stderr,
            )
            return 4
        member = manifest_path.relative_to(task_dir).as_posix()
        try:
            validator_output[member] = json.loads(proc.stdout)
        except json.JSONDecodeError:
            validator_output[member] = {"raw": proc.stdout.strip()}
        spec_errors = audit_spec_sheet_completeness(repo, task, manifest_path.parent, allow_partial=False)
        if spec_errors:
            print(f"ERROR: {member} failed specification checks:\n" + "\n".join(spec_errors), file=sys.stderr)
            return 4
        if task.get("asset_class") == "airframe":
            ext_res = verify_exterior_manifest(manifest_path, repo_root=repo)
            if not ext_res["ok"]:
                print(
                    f"ERROR: {member} failed exterior pre-flight checks:\n" + "\n".join(ext_res["errors"]),
                    file=sys.stderr,
                )
                return 4
            if isinstance(validator_output.get(member), dict):
                validator_output[member]["exterior_preflight"] = ext_res["summary"]
    manifest_validated = bool(manifests)

    # 3. Verify review_packet.html when required
    review_path = task_dir / "review_packet.html"
    review_bytes = None
    if task.get("requires_review_packet"):
        if not review_path.is_file():
            print(f"ERROR: Missing required review packet: {task['dir']}/review_packet.html", file=sys.stderr)
            return 3
        review_bytes = review_path.stat().st_size
        limit = review_packet_limit(task)
        if review_bytes > limit:
            print(
                f"ERROR: {review_path} exceeds {limit // 1024**2} MiB ceiling ({review_bytes / 1024**2:.2f} MiB)",
                file=sys.stderr,
            )
            return 3
        html_text = review_path.read_text(encoding="utf-8", errors="ignore")
        ue_image = base64.b64encode((task_dir / "evidence/ue5.png").read_bytes()).decode("ascii")
        if "data:image/png;base64," + ue_image not in html_text:
            print("ERROR: Rebuild the locked packet with this candidate's UE capture.", file=sys.stderr)
            return 3
        if "<select" in html_text.lower():
            print(f"ERROR: {review_path} must not use native <select> elements", file=sys.stderr)
            return 3

    # 4. Enforce the reference firewall across all deliverables.
    leak_errors = audit_zero_reference_photo_leak(
        repo, task_dir, task=task, touched_rel_paths=touched_for_checks
    )
    if leak_errors:
        print("ERROR: Clean-Room Visual-Reference Firewall violation (reference imagery embedded in output):", file=sys.stderr)
        for le in leak_errors:
            print(f"  - {le}", file=sys.stderr)
        return 3

    completed_utc = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    all_touched = sorted(set(committed) | set(working) | {f"{task['dir']}/RECEIPT.json", f"{task['dir']}/RECEIPT.md"})
    receipt = {
        "schema_version": 2,
        "production_review": review,
        "delivery_stage": task.get("stage", "asset" if manifests else "experiment"),
        "task_id": tid,
        "title": task["title"],
        "asset_class": task.get("asset_class"),
        "branch": current_branch,
        "base_main_sha": base_sha,
        "completed_utc": completed_utc,
        "status": "completed",
        "manifest_validated": manifest_validated,
        "review_packet_path": f"{task['dir']}/review_packet.html" if review_bytes is not None else None,
        "review_packet_bytes": review_bytes,
        "summary": args.summary.strip(),
        "owner_notes": args.notes.strip(),
        "validator_summary": validator_output,
        "touched_files": all_touched,
    }

    receipt_md_lines = [
        f"# Prototype Completion Receipt — {tid}: {task['title']}",
        "",
        "- **Status**: `completed`",
        f"- **Delivery stage**: `{receipt['delivery_stage']}`",
        f"- **Branch**: `{current_branch}` (base `main` @ `{base_sha}`)",
        f"- **Completed (UTC)**: `{completed_utc}`",
        f"- **Asset Class**: `{task.get('asset_class')}`",
        f"- **Validator (`check-asset`)**: `{'PASSED' if manifest_validated else 'N/A / skipped'}`",
        f"- **Review Packet**: `{receipt['review_packet_path']}` ({review_bytes / 1024:.1f} KB)" if review_bytes is not None else "- **Review Packet**: `None`",
        "",
        "## Plain-English Summary",
        receipt["summary"],
        "",
    ]
    if receipt["owner_notes"]:
        receipt_md_lines.extend(["## Owner Notes & Findings", receipt["owner_notes"], ""])
    receipt_md_lines.append("## Files Recorded on Branch")
    for fp in receipt["touched_files"]:
        receipt_md_lines.append(f"- `{fp}`")
    receipt_md_lines.append("")

    if args.dry_run:
        print(json.dumps(receipt, indent=2))
        return 0

    (task_dir / "RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    (task_dir / "RECEIPT.md").write_text("\n".join(receipt_md_lines), encoding="utf-8")

    # Stage & commit cleanly on proto/<id>
    run_git(repo, ["add", "-A"])
    staged = run_git(repo, ["diff", "--cached", "--name-only", "--no-renames"]).stdout.splitlines()
    staged_violations = [p for p in staged if not is_path_permitted(p, active_writable)]
    if staged_violations:
        print("ERROR: Staged Read-Only Firewall violation detected and aborted:", file=sys.stderr)
        for v in staged_violations:
            print(f"  - {v}", file=sys.stderr)
        return 3

    commit_msg = f"proto({tid.lower()}): {task['title']} [receipt]"
    commit_proc = run_git(repo, ["commit", "-m", commit_msg], check=False)
    if commit_proc.returncode != 0:
        print(f"ERROR: git commit failed:\n{commit_proc.stderr}\n{commit_proc.stdout}", file=sys.stderr)
        return 5

    commit_sha = run_git(repo, ["rev-parse", "--short", "HEAD"]).stdout.strip()
    if args.push:
        push_proc = run_git(repo, ["push", "-u", "origin", current_branch], check=False)
        if push_proc.returncode != 0:
            print(f"ERROR: git push failed:\n{push_proc.stderr}", file=sys.stderr)
            return 5

    print(f"COMPLETED {tid} on `{current_branch}` @ {commit_sha}")
    print(f"  Receipt: {task['dir']}/RECEIPT.json & {task['dir']}/RECEIPT.md")
    if review_bytes is not None:
        print(f"  Review:  {task['dir']}/review_packet.html ({review_bytes / 1024:.1f} KB)")
    if not args.keep_renders:
        prune_stats = prune_completed_task_renders(task_dir)
        if prune_stats["deleted_files"] > 0:
            print(
                f"  Scratch: pruned {prune_stats['deleted_files']} transient `_renders/` file(s) "
                f"({prune_stats['reclaimed_gib']} GiB reclaimed; {prune_stats['remaining_gib']} GiB protected)"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
