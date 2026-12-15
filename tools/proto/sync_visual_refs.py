#!/usr/bin/env python3
"""Synchronize, crop, and SHA-256/dHash-verify OpenCombatSim's .gitignore'd 3D visual-reference vault.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

USER_AGENT = "OpenCombatSimVisualRefSync/1.0 (https://github.com/max-shpungin/opencombatsim; clean-room aerospace research)"
ALLOWED_REFERENCE_ROLES = ("primary_exact_variant", "secondary_family_context")
MIN_VIEW_SHORT_SIDE_PX = 500
MIN_VIEW_LONG_SIDE_PX = 750
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff")


def _safe_slug(name: str) -> str:
    out = []
    for ch in name.lower():
        if ch.isalnum():
            out.append(ch)
        else:
            out.append("_")
    slug = "".join(out).strip("_")
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug or "img"


def _is_hex16(val) -> bool:
    return isinstance(val, str) and len(val) == 16 and all(c in "0123456789abcdefABCDEF" for c in val)


def discover_owner_study_specs(visual_root: Path, pack_id: str) -> tuple[list[dict], list[str]]:
    """Discover optional .gitignore'd local owner_study/<pack_id>/ images and optional NOTES.toml metadata."""
    owner_dir = visual_root / "owner_study" / pack_id
    if not owner_dir.is_dir():
        return [], []

    owner_root_resolved = owner_dir.resolve()
    spec_errors: list[str] = []
    notes_entries: list[dict] = []
    notes_p = owner_dir / "NOTES.toml"
    if notes_p.is_file():
        try:
            notes_doc = tomllib.loads(notes_p.read_text(encoding="utf-8"))
            notes_entries = list(notes_doc.get("views") or [])
        except Exception as exc:
            spec_errors.append(f"Invalid TOML in `{notes_p}`: {exc}")

    specs: list[dict] = []
    covered_files: set[Path] = set()
    used_out_rels: set[str] = set()
    psid_by_file: dict[Path, str] = {}
    used_psids: set[str] = set()

    def _source_id_for_file(sp: Path) -> str:
        rp = sp.resolve()
        if rp in psid_by_file:
            return psid_by_file[rp]
        base_id = f"owner_study__{pack_id}__{_safe_slug(sp.name)}"
        cand = base_id
        idx = 2
        while cand in used_psids:
            cand = f"{base_id}_{idx}"
            idx += 1
        used_psids.add(cand)
        psid_by_file[rp] = cand
        return cand

    def _make_out_rel(src_path: Path, explicit_out: str | None) -> str:
        if explicit_out:
            base = Path(explicit_out).name
            if not base.startswith("owner_"):
                base = f"owner_{base}"
            ext = Path(base).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg"):
                base = f"{Path(base).stem}.png"
            cand = f"views/{base}"
        else:
            ext = ".jpg" if src_path.suffix.lower() in (".jpg", ".jpeg") else ".png"
            cand = f"views/owner_{_safe_slug(src_path.stem)}{ext}"
        if cand in used_out_rels:
            stem = Path(cand).stem
            ext = Path(cand).suffix
            idx = 2
            while f"views/{stem}_{idx}{ext}" in used_out_rels:
                idx += 1
            cand = f"views/{stem}_{idx}{ext}"
        used_out_rels.add(cand)
        return cand

    for entry in notes_entries:
        fname = str(entry.get("filename", "")).strip()
        if not fname:
            continue
        sp = (owner_dir / fname).resolve()
        try:
            sp.relative_to(owner_root_resolved)
        except ValueError:
            spec_errors.append(f"`{notes_p}` filename `{fname}` escapes `{owner_dir}`")
            continue
        if not sp.is_file() or sp.suffix.lower() not in IMAGE_EXTS:
            spec_errors.append(f"`{notes_p}` references missing or non-image file `{fname}`")
            continue
        role = str(entry.get("reference_role", "primary_exact_variant"))
        if role not in ALLOWED_REFERENCE_ROLES:
            spec_errors.append(f"`{notes_p}` view for `{fname}` has invalid reference_role `{role}`")
        covered_files.add(sp)
        out_rel = _make_out_rel(sp, entry.get("out_name"))
        specs.append(
            {
                "src_path": sp,
                "parent_source_id": _source_id_for_file(sp),
                "out_rel": out_rel,
                "crop_norm": entry.get("crop_norm"),
                "max_dim": int(entry.get("max_dim", 2600)),
                "view_angle": str(entry.get("view_angle", "close_macro")),
                "reference_role": role,
                "comparison_sheet": bool(entry.get("comparison_sheet", False)),
                "comparison_target": str(entry.get("comparison_target", "")),
                "caption": str(entry.get("caption", f"Owner local study reference ({sp.name}) — study only, never bake")),
                "allow_low_res_archival": bool(entry.get("allow_low_res_archival", False)),
            }
        )

    for sp in sorted(owner_dir.iterdir()):
        if not sp.is_file() or sp.suffix.lower() not in IMAGE_EXTS:
            continue
        rp = sp.resolve()
        if rp in covered_files:
            continue
        out_rel = _make_out_rel(rp, None)
        specs.append(
            {
                "src_path": rp,
                "parent_source_id": _source_id_for_file(rp),
                "out_rel": out_rel,
                "crop_norm": None,
                "max_dim": 2600,
                "view_angle": "close_macro",
                "reference_role": "primary_exact_variant",
                "comparison_sheet": False,
                "comparison_target": "",
                "caption": f"Owner local study reference ({rp.name}) — study only, never bake",
                "allow_low_res_archival": False,
            }
        )
    return specs, spec_errors


def prune_orphan_airframe_files(visual_root: Path, catalog: dict) -> int:
    """Remove unreferenced image files under reference_docs/visual_refs/airframes/ not declared in catalog."""
    af_root = visual_root / "airframes"
    if not af_root.is_dir():
        return 0
    allowed = {str(s["dest_rel"]).replace("\\", "/") for s in (catalog.get("sources") or []) if "dest_rel" in s}
    pruned = 0
    for fp in sorted(af_root.rglob("*")):
        if not fp.is_file() or fp.suffix.lower() not in IMAGE_EXTS:
            continue
        rel = fp.relative_to(visual_root).as_posix()
        if rel not in allowed:
            print(f"[sync_visual_refs] Pruning unreferenced airframes cache file `{rel}`")
            fp.unlink()
            pruned += 1
    return pruned


def _norm_crop_box(crop_norm) -> tuple[float, float, float, float]:
    if isinstance(crop_norm, list) and len(crop_norm) == 4:
        u0, v0, u1, v1 = [float(x) for x in crop_norm]
        return (
            max(0.0, min(1.0, u0)),
            max(0.0, min(1.0, v0)),
            max(0.0, min(1.0, u1)),
            max(0.0, min(1.0, v1)),
        )
    return (0.0, 0.0, 1.0, 1.0)


def _crop_iou_and_area_ratio(box_a: tuple[float, float, float, float], box_b: tuple[float, float, float, float]) -> tuple[float, float]:
    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    ix0, iy0 = max(box_a[0], box_b[0]), max(box_a[1], box_b[1])
    ix1, iy1 = min(box_a[2], box_b[2]), min(box_a[3], box_b[3])
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    union = area_a + area_b - inter
    iou = (inter / union) if union > 1e-9 else 0.0
    hi = max(area_a, area_b)
    lo = min(area_a, area_b)
    area_ratio = (lo / hi) if hi > 1e-9 else 1.0
    return iou, area_ratio


def effective_view_role(vw: dict, src: dict | None) -> str:
    role = vw.get("reference_role") or (src or {}).get("reference_role") or "primary_exact_variant"
    return str(role)


def audit_pack_catalog_quality(pack: dict, sources_by_id: dict[str, dict], spec_doc: dict | None = None) -> list[str]:
    """Check variant purity, non-redundant same-source crops, and primary evidence coverage."""
    errs: list[str] = []
    pid = pack.get("pack_id", "<unknown>")
    views = pack.get("views") or []
    by_source: dict[str, list[tuple[str, tuple[float, float, float, float]]]] = {}
    role_by_out_rel: dict[str, str] = {}
    primary_count = 0

    for vw in views:
        out_rel = str(vw.get("out_rel", ""))
        fsrc = str(vw.get("from_source_id", ""))
        src = sources_by_id.get(fsrc)
        role = effective_view_role(vw, src)
        if role not in ALLOWED_REFERENCE_ROLES:
            errs.append(f"Pack `{pid}` view `{out_rel}` has invalid reference_role `{role}`")
        role_by_out_rel[out_rel] = role
        if role == "primary_exact_variant":
            primary_count += 1
        by_source.setdefault(fsrc, []).append((out_rel, _norm_crop_box(vw.get("crop_norm"))))

    if primary_count == 0:
        errs.append(f"Pack `{pid}` has zero `primary_exact_variant` views")

    for fsrc, entries in by_source.items():
        if len(entries) < 2:
            continue
        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                rel_a, box_a = entries[i]
                rel_b, box_b = entries[j]
                iou, area_ratio = _crop_iou_and_area_ratio(box_a, box_b)
                if iou > 0.45 and area_ratio >= 0.40:
                    errs.append(
                        f"Pack `{pid}` views `{rel_a}` and `{rel_b}` are redundant overlapping crops of `{fsrc}` "
                        f"(IoU={iou:.2f}, area_ratio={area_ratio:.2f})"
                    )

    if isinstance(spec_doc, dict):
        for ctrl in spec_doc.get("controls") or []:
            cid = ctrl.get("id", "<unknown>")
            ev_views = ctrl.get("evidence_views") or []
            if ev_views and not any(role_by_out_rel.get(ev) == "primary_exact_variant" for ev in ev_views):
                errs.append(
                    f"Pack `{pid}` SPEC_SHEET control `{cid}` cites only `secondary_family_context` views ({ev_views}); "
                    "every control must cite at least one `primary_exact_variant` view"
                )
    return errs


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _flat_gray_pixels(gray_img: Image.Image) -> list[int]:
    fn = getattr(gray_img, "get_flattened_data", None)
    return list(fn()) if callable(fn) else list(gray_img.getdata())


def compute_dhash_and_luma_std(img: Image.Image) -> tuple[str, float]:
    """Compute a 64-bit horizontal difference hash (16-hex) and grayscale standard deviation."""
    gray = img.convert("L")
    sample = gray.resize((64, 64), Image.Resampling.BILINEAR)
    px64 = _flat_gray_pixels(sample)
    mean = sum(px64) / float(len(px64))
    variance = sum((v - mean) ** 2 for v in px64) / float(len(px64))
    std_dev = variance ** 0.5

    small = gray.resize((9, 8), Image.Resampling.BILINEAR)
    px = _flat_gray_pixels(small)
    bits = 0
    for row in range(8):
        base = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[base + col] > px[base + col + 1] else 0)
    return f"{bits:016x}", round(std_dev, 3)


def dhash_hamming(hex_a: str, hex_b: str) -> int:
    return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()


def find_repo_root(explicit: Path | None = None) -> Path:
    start = explicit.resolve() if explicit else Path(__file__).resolve().parent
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


def download_url_bytes(urls: list[str], timeout_sec: int = 60) -> tuple[bytes, str]:
    last_err = "no URLs supplied"
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    for url in urls:
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                    payload = resp.read()
                if len(payload) >= 128:
                    time.sleep(1.1)
                    return payload, url
            except urllib.error.HTTPError as hexc:
                retry_hdr = hexc.headers.get("Retry-After") if hexc.headers else None
                wait_s = float(retry_hdr) if (retry_hdr and retry_hdr.isdigit()) else (3.0 * (attempt + 1))
                last_err = f"{url} (HTTP {hexc.code} attempt {attempt + 1})"
                if hexc.code in (429, 502, 503, 504):
                    time.sleep(min(wait_s, 20.0))
                    continue
            except Exception as exc:
                last_err = f"{url} (urllib attempt {attempt + 1}): {exc}"
            if curl_bin:
                with tempfile.NamedTemporaryFile(delete=False) as tf:
                    tmp_path = Path(tf.name)
                try:
                    cproc = subprocess.run(
                        [
                            curl_bin,
                            "-fsSL",
                            "--retry",
                            "3",
                            "--retry-delay",
                            "3",
                            "--connect-timeout",
                            "15",
                            "--max-time",
                            str(timeout_sec),
                            "-A",
                            USER_AGENT,
                            url,
                            "-o",
                            str(tmp_path),
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if cproc.returncode == 0 and tmp_path.is_file() and tmp_path.stat().st_size >= 128:
                        data = tmp_path.read_bytes()
                        time.sleep(1.1)
                        return data, url
                    last_err = f"{url} (curl): {cproc.stderr.strip()}"
                finally:
                    tmp_path.unlink(missing_ok=True)
            time.sleep(2.5 * (attempt + 1))
    raise RuntimeError(f"Failed to download from all configured mirrors: {last_err}")


def extract_local_pdf_page(ref_docs_root: Path, pdf_spec: dict, dest_png: Path) -> None:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise RuntimeError("`pdftoppm` (Poppler) is required on PATH to render 300 DPI reference plates.")
    src_pdf = ref_docs_root / pdf_spec["category"] / pdf_spec["pdf_filename"]
    if not src_pdf.is_file():
        raise FileNotFoundError(
            f"Missing local primary PDF `{src_pdf}` (run `./tools/ci/bootstrap_env.sh` first)."
        )
    page = int(pdf_spec["page"])
    dpi = int(pdf_spec.get("dpi", 300))
    dest_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpd:
        prefix = Path(tmpd) / "plate"
        proc = subprocess.run(
            [pdftoppm, "-png", "-r", str(dpi), "-f", str(page), "-l", str(page), str(src_pdf), str(prefix)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"pdftoppm failed on {src_pdf} p.{page}: {proc.stderr.strip()}")
        rendered = sorted(Path(tmpd).glob("plate-*.png"))
        if not rendered:
            raise RuntimeError(f"pdftoppm produced no PNG output for {src_pdf} p.{page}")
        shutil.move(str(rendered[0]), str(dest_png))


def toml_quote(val: str) -> str:
    escaped = val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def write_manifest_toml(path: Path, header: dict[str, str | int], items: list[dict]) -> None:
    lines = ["# Auto-generated by tools/proto/sync_visual_refs.py — DO NOT COMMIT (.gitignore'd)."]
    for k, v in header.items():
        if isinstance(v, int):
            lines.append(f"{k} = {v}")
        else:
            lines.append(f"{k} = {toml_quote(str(v))}")
    lines.append("")
    for it in items:
        lines.append("[[items]]")
        for k in (
            "source_id",
            "local_rel_path",
            "authority",
            "source_url",
            "license_tier",
            "license_status",
            "reference_role",
            "airframe_family",
            "exact_variant",
            "view_angle",
            "variant_caveats",
            "sha256",
            "dhash_hex",
        ):
            if k in it and it[k] is not None:
                lines.append(f"{k} = {toml_quote(str(it[k]))}")
        lines.append("allow_texture_baking = false")
        if it.get("comparison_sheet") is True:
            lines.append("comparison_sheet = true")
        if it.get("comparison_target"):
            lines.append(f"comparison_target = {toml_quote(str(it['comparison_target']))}")
        if "dimensions_px" in it:
            w, h = it["dimensions_px"]
            lines.append(f"dimensions_px = [{w}, {h}]")
        if "usable_zones" in it:
            zlist = ", ".join(toml_quote(z) for z in it["usable_zones"])
            lines.append(f"usable_zones = [{zlist}]")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def sync_mil_std_hardware(repo_root: Path, visual_root: Path) -> list[str]:
    src_dir = repo_root / "tools" / "blender" / "ocs_mil_std" / "specs"
    dst_dir = visual_root / "mil_std_hardware"
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for toml_p in sorted(src_dir.glob("*.toml")):
        target = dst_dir / toml_p.name
        shutil.copyfile(toml_p, target)
        copied.append(f"mil_std_hardware/{toml_p.name}")
    manifest_lines = [
        "# Auto-generated MIL-STD / MS / AS cockpit hardware dimensional reference manifest.",
        "schema_version = 1",
        'authority = "DLA_ASSIST"',
        'license_tier = "TIER_1_USGOV_PD"',
        'license_status = "17 U.S.C. § 105 Public Domain (Uncopyrightable U.S. DoD / MS Engineering Standards)"',
        "files = [" + ", ".join(toml_quote(c) for c in copied) + "]",
        "",
    ]
    (dst_dir / "MANIFEST.toml").write_text("\n".join(manifest_lines), encoding="utf-8")
    return copied


def verify_pack_on_disk(repo_root: Path, pack_id: str) -> tuple[bool, list[str], dict]:
    """Verify a pre-staged pack inside reference_docs/visual_refs/packs/<pack_id>/ including SHA-256 lock parity and tracked spec sync."""
    errors: list[str] = []
    visual_root = repo_root / "reference_docs" / "visual_refs"
    cat_path = repo_root / "tools" / "proto" / "visual_refs_catalog.toml"
    if not cat_path.is_file():
        return False, [f"Missing catalog {cat_path}"], {}
    catalog = tomllib.loads(cat_path.read_text(encoding="utf-8"))
    sources_by_id = {s["source_id"]: s for s in catalog.get("sources") or []}
    pack = next((p for p in catalog.get("packs") or [] if p.get("pack_id") == pack_id), None)
    if pack is None:
        return False, [f"Unknown visual reference pack `{pack_id}` in {cat_path}"], {}

    lock_path = visual_root / "MANIFEST.json"
    lock_sources: dict[str, dict] = {}
    lock_views: dict[str, dict] = {}
    if not lock_path.is_file():
        errors.append(f"Missing master lockfile `{lock_path}` (run `python tools/proto/sync_visual_refs.py --pack {pack_id}`)")
    else:
        try:
            lock_doc = json.loads(lock_path.read_text(encoding="utf-8"))
            lock_sources = {s["source_id"]: s for s in (lock_doc.get("sources") or []) if "source_id" in s}
            lock_views = {c["local_rel_path"]: c for c in (lock_doc.get("pack_views") or []) if "local_rel_path" in c}
        except Exception as exc:
            errors.append(f"Corrupt master lockfile `{lock_path}`: {exc}")

    pack_dir = visual_root / "packs" / pack_id
    spec_p = pack_dir / "SPEC_SHEET.toml"
    inv_p = pack_dir / "CONTROL_INVENTORY.md"
    man_p = pack_dir / "MANIFEST.toml"
    for req_p in (spec_p, inv_p, man_p):
        if not req_p.is_file():
            errors.append(f"Missing pre-staged file `{req_p}`")

    tracked_spec_dir = repo_root / "tools" / "proto" / "ref_specs" / pack_id
    spec_doc = None
    for doc_name, staged_p in (("SPEC_SHEET.toml", spec_p), ("CONTROL_INVENTORY.md", inv_p)):
        tracked_p = tracked_spec_dir / doc_name
        if tracked_p.is_file() and staged_p.is_file():
            if sha256_file(staged_p) != sha256_file(tracked_p):
                errors.append(
                    f"Stale pre-staged `{staged_p}` differs from tracked `{tracked_p}` "
                    f"(re-run `python tools/proto/sync_visual_refs.py --pack {pack_id}`)"
                )
    if spec_p.is_file():
        try:
            spec_doc = tomllib.loads(spec_p.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid TOML in `{spec_p}`: {exc}")

    errors.extend(audit_pack_catalog_quality(pack, sources_by_id, spec_doc))

    man_items_by_rel: dict[str, dict] = {}
    if man_p.is_file():
        try:
            man_doc = tomllib.loads(man_p.read_text(encoding="utf-8"))
            if man_doc.get("pack_id") != pack_id:
                errors.append(f"Stale pack_id in `{man_p}` (`{man_doc.get('pack_id')}` != `{pack_id}`)")
            for it in man_doc.get("items") or []:
                rel = it.get("local_rel_path")
                if isinstance(rel, str):
                    man_items_by_rel[rel] = it
        except Exception as exc:
            errors.append(f"Invalid TOML in `{man_p}`: {exc}")

    checked_parent_sources: set[str] = set()
    view_paths = []
    declared_view_files: set[Path] = set()
    declared_rel_keys: set[str] = set()
    for vw in pack.get("views") or []:
        out_rel = vw["out_rel"]
        vp = pack_dir / out_rel
        declared_view_files.add(vp.resolve())
        rel_key = f"packs/{pack_id}/{out_rel}"
        declared_rel_keys.add(rel_key)
        parent_sid = vw.get("from_source_id", "")
        expected_role = effective_view_role(vw, sources_by_id.get(parent_sid))
        expected_cs = bool(vw.get("comparison_sheet", False))
        expected_ct = str(vw.get("comparison_target", ""))
        if not vp.is_file() or vp.stat().st_size < 128:
            errors.append(f"Missing or empty pre-staged view `{vp}`")
        else:
            view_paths.append(vp.as_posix())
            with Image.open(vp) as im_chk:
                cw, ch = im_chk.size
            if not bool(vw.get("allow_low_res_archival", False)):
                if min(cw, ch) < MIN_VIEW_SHORT_SIDE_PX or max(cw, ch) < MIN_VIEW_LONG_SIDE_PX:
                    errors.append(
                        f"View `{rel_key}` resolution {cw}x{ch} is below minimum quality floor "
                        f"({MIN_VIEW_SHORT_SIDE_PX}px short / {MIN_VIEW_LONG_SIDE_PX}px long; "
                        "use tighter high-DPI source or explicitly set `allow_low_res_archival = true`)"
                    )
            disk_sha = sha256_file(vp)
            lock_entry = lock_views.get(rel_key)
            if lock_entry is None:
                errors.append(f"View `{rel_key}` missing from `{lock_path}`")
            else:
                if disk_sha != str(lock_entry.get("sha256", "")).lower():
                    errors.append(f"SHA-256 mismatch on pre-staged view `{rel_key}` vs MANIFEST.json")
                if lock_entry.get("parent_source_id") != parent_sid:
                    errors.append(f"Stale parent_source_id on `{rel_key}` in MANIFEST.json (re-run sync_visual_refs.py)")
                if lock_entry.get("reference_role", "primary_exact_variant") != expected_role:
                    errors.append(f"Stale reference_role on `{rel_key}` in MANIFEST.json (re-run sync_visual_refs.py)")
                if bool(lock_entry.get("comparison_sheet", False)) != expected_cs:
                    errors.append(f"Stale comparison_sheet flag on `{rel_key}` in MANIFEST.json (re-run sync_visual_refs.py)")
                if str(lock_entry.get("comparison_target", "")) != expected_ct:
                    errors.append(f"Stale comparison_target on `{rel_key}` in MANIFEST.json (re-run sync_visual_refs.py)")
            man_entry = man_items_by_rel.get(rel_key)
            if man_p.is_file():
                if man_entry is None:
                    errors.append(f"View `{rel_key}` missing from `{man_p}` (re-run sync_visual_refs.py)")
                else:
                    if disk_sha != str(man_entry.get("sha256", "")).lower():
                        errors.append(f"SHA-256 mismatch on `{rel_key}` vs `{man_p}`")
                    if man_entry.get("reference_role", "primary_exact_variant") != expected_role:
                        errors.append(f"Stale reference_role on `{rel_key}` in `{man_p}`")
                    if bool(man_entry.get("comparison_sheet", False)) != expected_cs:
                        errors.append(f"Stale comparison_sheet flag on `{rel_key}` in `{man_p}`")
                    if str(man_entry.get("comparison_target", "")) != expected_ct:
                        errors.append(f"Stale comparison_target on `{rel_key}` in `{man_p}`")

        if parent_sid and parent_sid not in checked_parent_sources:
            checked_parent_sources.add(parent_sid)
            cat_src = sources_by_id.get(parent_sid)
            if cat_src is None:
                errors.append(f"View `{out_rel}` references unknown catalog source `{parent_sid}`")
            else:
                src_disk_p = visual_root / cat_src["dest_rel"]
                lock_src = lock_sources.get(parent_sid)
                if not src_disk_p.is_file():
                    errors.append(f"Missing pre-staged primary source `{src_disk_p}` (`{parent_sid}`)")
                elif lock_src is None:
                    errors.append(f"Primary source `{parent_sid}` missing from `{lock_path}`")
                else:
                    pdf_ext = cat_src.get("local_pdf_extract")
                    if isinstance(pdf_ext, dict):
                        exp_pdf_url = (
                            f"local_pdf://{pdf_ext['category']}/{pdf_ext['pdf_filename']}"
                            f"#page={int(pdf_ext['page'])}&dpi={int(pdf_ext.get('dpi', 300))}"
                        )
                        if str(lock_src.get("source_url", "")) != exp_pdf_url:
                            errors.append(
                                f"Stale PDF render metadata on `{parent_sid}` in MANIFEST.json "
                                f"(`{lock_src.get('source_url')}` != `{exp_pdf_url}`; re-run sync_visual_refs.py)"
                            )
                    src_disk_sha = sha256_file(src_disk_p)
                    expected_src_sha = str(cat_src.get("sha256") or lock_src.get("sha256") or "").lower()
                    if expected_src_sha and src_disk_sha != expected_src_sha:
                        errors.append(f"SHA-256 mismatch on primary source `{parent_sid}` (`{src_disk_p}`)")

    owner_specs, owner_spec_errs = discover_owner_study_specs(visual_root, pack_id)
    errors.extend(owner_spec_errs)
    checked_owner_sources: set[str] = set()
    for ospec in owner_specs:
        out_rel = ospec["out_rel"]
        vp = pack_dir / out_rel
        declared_view_files.add(vp.resolve())
        rel_key = f"packs/{pack_id}/{out_rel}"
        declared_rel_keys.add(rel_key)
        psid = ospec["parent_source_id"]
        src_p = ospec["src_path"]
        exp_role = ospec["reference_role"]
        exp_cs = bool(ospec["comparison_sheet"])
        exp_ct = str(ospec["comparison_target"])
        if not vp.is_file() or vp.stat().st_size < 128:
            errors.append(f"Missing synced owner_study view `{vp}` (re-run `python tools/proto/sync_visual_refs.py --pack {pack_id}`)")
        else:
            view_paths.append(vp.as_posix())
            disk_sha = sha256_file(vp)
            lock_entry = lock_views.get(rel_key)
            if lock_entry is None:
                errors.append(f"Owner study view `{rel_key}` missing from `{lock_path}` (re-run sync_visual_refs.py)")
            else:
                if disk_sha != str(lock_entry.get("sha256", "")).lower():
                    errors.append(f"SHA-256 mismatch on owner_study view `{rel_key}` vs MANIFEST.json")
                if lock_entry.get("source_kind") != "photo":
                    errors.append(f"Owner study view `{rel_key}` must record `source_kind = photo` in MANIFEST.json for dHash firewall")
                if lock_entry.get("parent_source_id") != psid:
                    errors.append(f"Stale parent_source_id on owner_study view `{rel_key}` in MANIFEST.json")
                if lock_entry.get("reference_role", "primary_exact_variant") != exp_role:
                    errors.append(f"Stale reference_role on owner_study view `{rel_key}` in MANIFEST.json")
                if not _is_hex16(lock_entry.get("dhash_hex")):
                    errors.append(f"Missing/invalid 16-hex dhash_hex on owner_study view `{rel_key}` in MANIFEST.json")
                if not isinstance(lock_entry.get("luma_std"), (int, float)) or isinstance(lock_entry.get("luma_std"), bool):
                    errors.append(f"Missing/invalid numeric luma_std on owner_study view `{rel_key}` in MANIFEST.json")
                if bool(lock_entry.get("comparison_sheet", False)) != exp_cs:
                    errors.append(f"Stale comparison_sheet flag on owner_study view `{rel_key}` in MANIFEST.json")
                if str(lock_entry.get("comparison_target", "")) != exp_ct:
                    errors.append(f"Stale comparison_target on owner_study view `{rel_key}` in MANIFEST.json")
            man_entry = man_items_by_rel.get(rel_key)
            if man_p.is_file():
                if man_entry is None:
                    errors.append(f"Owner study view `{rel_key}` missing from `{man_p}` (re-run sync_visual_refs.py)")
                else:
                    if disk_sha != str(man_entry.get("sha256", "")).lower():
                        errors.append(f"SHA-256 mismatch on owner_study view `{rel_key}` vs `{man_p}`")
                    if man_entry.get("authority") != "OWNER_LOCAL_STUDY":
                        errors.append(f"Owner study view `{rel_key}` missing `authority = OWNER_LOCAL_STUDY` in `{man_p}`")
                    if man_entry.get("reference_role", "primary_exact_variant") != exp_role:
                        errors.append(f"Stale reference_role on owner_study view `{rel_key}` in `{man_p}`")
                    if bool(man_entry.get("comparison_sheet", False)) != exp_cs:
                        errors.append(f"Stale comparison_sheet flag on owner_study view `{rel_key}` in `{man_p}`")
                    if str(man_entry.get("comparison_target", "")) != exp_ct:
                        errors.append(f"Stale comparison_target on owner_study view `{rel_key}` in `{man_p}`")
        if psid not in checked_owner_sources:
            checked_owner_sources.add(psid)
            lock_src = lock_sources.get(psid)
            if lock_src is None:
                errors.append(f"Owner study source `{psid}` missing from `{lock_path}` (re-run sync_visual_refs.py)")
            else:
                if sha256_file(src_p) != str(lock_src.get("sha256", "")).lower():
                    errors.append(f"SHA-256 mismatch on owner_study source `{src_p}` vs MANIFEST.json (re-run sync_visual_refs.py)")
                if lock_src.get("source_kind") != "photo":
                    errors.append(f"Owner study source `{psid}` must record `source_kind = photo` in MANIFEST.json")
                if not _is_hex16(lock_src.get("dhash_hex")):
                    errors.append(f"Owner study source `{psid}` missing valid 16-hex dhash_hex in MANIFEST.json")
                if not isinstance(lock_src.get("luma_std"), (int, float)) or isinstance(lock_src.get("luma_std"), bool):
                    errors.append(f"Owner study source `{psid}` missing numeric luma_std in MANIFEST.json")

    if man_p.is_file() and set(man_items_by_rel.keys()) != declared_rel_keys:
        extra_man = sorted(set(man_items_by_rel.keys()) - declared_rel_keys)
        if extra_man:
            errors.append(f"Stale undeclared items in `{man_p}`: {extra_man} (re-run sync_visual_refs.py)")

    views_dir = pack_dir / "views"
    if views_dir.is_dir():
        for existing_f in sorted(views_dir.iterdir()):
            if existing_f.is_file() and existing_f.resolve() not in declared_view_files:
                errors.append(f"Stale undeclared file `{existing_f}` in `{views_dir}` (re-run sync_visual_refs.py)")

    info = {
        "pack_id": pack_id,
        "pack_dir": pack_dir.as_posix(),
        "spec_sheet": spec_p.as_posix(),
        "control_inventory": inv_p.as_posix(),
        "manifest": man_p.as_posix(),
        "view_count": len(view_paths),
        "views_dir": (pack_dir / "views").as_posix(),
    }
    return len(errors) == 0, errors, info


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch, render, ROI-crop, and SHA-256-verify OpenCombatSim 3D visual-reference packs."
    )
    parser.add_argument("--repo", type=Path, default=None, help="Repository/worktree root")
    parser.add_argument("--all", action="store_true", help="Sync all packs in visual_refs_catalog.toml")
    parser.add_argument("--wave", default=None, help="Sync packs matching wave tag (e.g. 1a, 1b, 1c, 1)")
    parser.add_argument("--pack", action="append", default=[], help="Sync specific pack_id(s)")
    parser.add_argument("--offline-pdfs-only", action="store_true", help="Only render local PDF plates; skip HTTP downloads")
    parser.add_argument("--verify-only", action="store_true", help="Verify pre-staged files & SHA-256 hashes without fetching")
    parser.add_argument(
        "--print-remote-hashes",
        action="store_true",
        help="Maintainer bootstrap mode: download remote URLs and print computed SHA-256s",
    )
    args = parser.parse_args()

    repo_root = find_repo_root(args.repo)
    ref_docs_root = repo_root / "reference_docs"
    visual_root = ref_docs_root / "visual_refs"
    cat_path = repo_root / "tools" / "proto" / "visual_refs_catalog.toml"
    if not cat_path.is_file():
        print(f"ERROR: Missing {cat_path}", file=sys.stderr)
        return 2

    catalog = tomllib.loads(cat_path.read_text(encoding="utf-8"))
    sources_by_id = {s["source_id"]: s for s in catalog.get("sources") or []}
    all_packs = catalog.get("packs") or []

    if args.print_remote_hashes:
        out_hashes = {}
        for sid, src in sources_by_id.items():
            urls = src.get("urls")
            if not urls:
                continue
            dest = visual_root / src["dest_rel"]
            if dest.is_file() and dest.stat().st_size >= 128:
                data = dest.read_bytes()
            else:
                data, _ = download_url_bytes(urls)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            with Image.open(dest) as im:
                w, h = im.size
            out_hashes[sid] = {"sha256": sha256_bytes(data), "size": [w, h], "bytes": len(data)}
            print(f"{sid}: sha256={out_hashes[sid]['sha256']} ({w}x{h}, {len(data)} B)")
        return 0

    selected_packs = []
    if args.pack:
        want = set(args.pack)
        for p in all_packs:
            if p["pack_id"] in want:
                selected_packs.append(p)
        missing = want - {p["pack_id"] for p in selected_packs}
        if missing:
            print(f"ERROR: Unknown pack_id(s): {sorted(missing)}", file=sys.stderr)
            return 2
    elif args.wave:
        w_norm = args.wave.strip().lower()
        for p in all_packs:
            pw = str(p.get("wave", "1a")).lower()
            if pw == w_norm or pw.startswith(w_norm):
                selected_packs.append(p)
    else:
        selected_packs = list(all_packs)

    if args.verify_only:
        all_ok = True
        for p in selected_packs:
            ok, errs, info = verify_pack_on_disk(repo_root, p["pack_id"])
            if not ok:
                all_ok = False
                for e in errs:
                    print(f"FAIL [{p['pack_id']}]: {e}", file=sys.stderr)
            else:
                print(f"OK   [{p['pack_id']}]: {info['view_count']} verified views at {info['pack_dir']}")
        return 0 if all_ok else 1

    visual_root.mkdir(parents=True, exist_ok=True)
    prune_orphan_airframe_files(visual_root, catalog)
    mil_files = sync_mil_std_hardware(repo_root, visual_root)

    needed_source_ids = set()
    for p in selected_packs:
        for vw in p.get("views") or []:
            needed_source_ids.add(vw["from_source_id"])

    verified_sources: dict[str, dict] = {}
    airframe_buckets: dict[str, list[dict]] = {}

    existing_lock_path = visual_root / "MANIFEST.json"
    prev_lock_sources: dict[str, dict] = {}
    if existing_lock_path.is_file():
        try:
            prev_doc = json.loads(existing_lock_path.read_text(encoding="utf-8"))
            prev_lock_sources = {s["source_id"]: s for s in (prev_doc.get("sources") or []) if "source_id" in s}
        except Exception:
            prev_lock_sources = {}

    for sid in sorted(needed_source_ids):
        src = sources_by_id[sid]
        dest = visual_root / src["dest_rel"]
        pdf_ext = src.get("local_pdf_extract")
        urls = src.get("urls")
        used_url = ""

        if isinstance(pdf_ext, dict):
            dpi_val = int(pdf_ext.get("dpi", 300))
            used_url = f"local_pdf://{pdf_ext['category']}/{pdf_ext['pdf_filename']}#page={pdf_ext['page']}&dpi={dpi_val}"
            prev_url = (prev_lock_sources.get(sid) or {}).get("source_url", "")
            if not dest.is_file() or dest.stat().st_size < 128 or prev_url != used_url:
                print(f"[sync_visual_refs] Rendering {dpi_val} DPI plate {sid} -> {src['dest_rel']}")
                extract_local_pdf_page(ref_docs_root, pdf_ext, dest)
            digest = sha256_file(dest)
            source_kind = "manual_plate"
        else:
            if args.offline_pdfs_only:
                print(f"[sync_visual_refs] Skipping remote source `{sid}` (--offline-pdfs-only)")
                continue
            expected_sha = src["sha256"].lower()
            used_url = urls[0]
            need_fetch = True
            if dest.is_file():
                cur_sha = sha256_file(dest)
                if cur_sha == expected_sha:
                    need_fetch = False
                    digest = cur_sha
            if need_fetch:
                print(f"[sync_visual_refs] Downloading {sid} -> {src['dest_rel']}")
                raw_bytes, used_url = download_url_bytes(urls)
                digest = sha256_bytes(raw_bytes)
                if digest != expected_sha:
                    raise RuntimeError(
                        f"SHA-256 mismatch for `{sid}` ({used_url}): expected {expected_sha}, got {digest}"
                    )
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw_bytes)
            source_kind = "photo"

        with Image.open(dest) as img:
            width_px, height_px = img.size
            dhash_hex, luma_std = compute_dhash_and_luma_std(img)

        rec = {
            "source_id": sid,
            "source_kind": source_kind,
            "local_rel_path": src["dest_rel"],
            "authority": src["authority"],
            "source_url": used_url,
            "license_tier": src["license_tier"],
            "license_status": src.get("license_status", src["license_tier"]),
            "reference_role": src.get("reference_role", "primary_exact_variant"),
            "allow_texture_baking": False,
            "airframe_family": src["airframe_family"],
            "exact_variant": src["exact_variant"],
            "view_angle": src["view_angle"],
            "usable_zones": src["usable_zones"],
            "variant_caveats": src.get("variant_caveats", ""),
            "sha256": digest,
            "dhash_hex": dhash_hex,
            "luma_std": luma_std,
            "dimensions_px": [width_px, height_px],
            "bytes": dest.stat().st_size,
        }
        verified_sources[sid] = rec

    crop_records: list[dict] = []
    synced_pack_summaries = []

    for pack in selected_packs:
        pid = pack["pack_id"]
        pack_dir = visual_root / "packs" / pid
        views_dir = pack_dir / "views"
        views_dir.mkdir(parents=True, exist_ok=True)

        tracked_spec_dir = repo_root / "tools" / "proto" / "ref_specs" / pid
        shutil.copyfile(tracked_spec_dir / "SPEC_SHEET.toml", pack_dir / "SPEC_SHEET.toml")
        shutil.copyfile(tracked_spec_dir / "CONTROL_INVENTORY.md", pack_dir / "CONTROL_INVENTORY.md")

        spec_doc = tomllib.loads((pack_dir / "SPEC_SHEET.toml").read_text(encoding="utf-8"))
        q_errs = audit_pack_catalog_quality(pack, sources_by_id, spec_doc)
        if q_errs:
            for qe in q_errs:
                print(f"ERROR [quality]: {qe}", file=sys.stderr)
            return 1

        owner_specs, owner_spec_errs = discover_owner_study_specs(visual_root, pid)
        if owner_spec_errs:
            for oe in owner_spec_errs:
                print(f"ERROR [owner_study]: {oe}", file=sys.stderr)
            return 1
        declared_out_paths = {
            (pack_dir / vw["out_rel"]).resolve() for vw in (pack.get("views") or [])
        } | {(pack_dir / ospec["out_rel"]).resolve() for ospec in owner_specs}
        for stale_f in sorted(views_dir.iterdir()):
            if stale_f.is_file() and stale_f.resolve() not in declared_out_paths:
                print(f"[sync_visual_refs] Pruning stale view {stale_f.name} from packs/{pid}/views/")
                stale_f.unlink()

        pack_manifest_items = []
        for vw in pack.get("views") or []:
            fsrc = vw["from_source_id"]
            if fsrc not in verified_sources:
                continue
            parent_rec = verified_sources[fsrc]
            src_img_path = visual_root / parent_rec["local_rel_path"]
            out_view_path = pack_dir / vw["out_rel"]
            out_view_path.parent.mkdir(parents=True, exist_ok=True)

            crop_norm = vw.get("crop_norm")
            max_dim = int(vw.get("max_dim", 2200))
            with Image.open(src_img_path) as im:
                im_rgb = im.convert("RGB")
                w0, h0 = im_rgb.size
                if isinstance(crop_norm, list) and len(crop_norm) == 4:
                    u0, v0, u1, v1 = [float(x) for x in crop_norm]
                    box = (
                        max(0, min(w0 - 1, int(round(u0 * w0)))),
                        max(0, min(h0 - 1, int(round(v0 * h0)))),
                        max(1, min(w0, int(round(u1 * w0)))),
                        max(1, min(h0, int(round(v1 * h0)))),
                    )
                    region = im_rgb.crop(box)
                else:
                    region = im_rgb

                rw, rh = region.size
                if max(rw, rh) > max_dim:
                    scale = max_dim / float(max(rw, rh))
                    region = region.resize(
                        (max(1, int(round(rw * scale))), max(1, int(round(rh * scale)))),
                        Image.Resampling.LANCZOS,
                    )

                if out_view_path.suffix.lower() in (".jpg", ".jpeg"):
                    region.save(out_view_path, format="JPEG", quality=92, optimize=True)
                else:
                    region.save(out_view_path, format="PNG", optimize=True)

                cw, ch = region.size
                if not bool(vw.get("allow_low_res_archival", False)):
                    if min(cw, ch) < MIN_VIEW_SHORT_SIDE_PX or max(cw, ch) < MIN_VIEW_LONG_SIDE_PX:
                        raise RuntimeError(
                            f"Pack `{pid}` view `{vw['out_rel']}` output {cw}x{ch} is below quality floor "
                            f"({MIN_VIEW_SHORT_SIDE_PX}px short / {MIN_VIEW_LONG_SIDE_PX}px long)"
                        )
                cdhash, cstd = compute_dhash_and_luma_std(region)

            csha = sha256_file(out_view_path)
            v_role = effective_view_role(vw, sources_by_id.get(fsrc))
            crec = {
                "source_id": f"{pid}__{Path(vw['out_rel']).stem}",
                "parent_source_id": fsrc,
                "source_kind": parent_rec["source_kind"],
                "local_rel_path": f"packs/{pid}/{vw['out_rel']}",
                "authority": parent_rec["authority"],
                "source_url": parent_rec["source_url"],
                "license_tier": parent_rec["license_tier"],
                "license_status": parent_rec["license_status"],
                "reference_role": v_role,
                "comparison_sheet": bool(vw.get("comparison_sheet", False)),
                "comparison_target": vw.get("comparison_target", ""),
                "allow_texture_baking": False,
                "airframe_family": parent_rec["airframe_family"],
                "exact_variant": parent_rec["exact_variant"],
                "view_angle": vw.get("view_angle", parent_rec["view_angle"]),
                "usable_zones": parent_rec["usable_zones"],
                "variant_caveats": vw.get("caption", parent_rec["variant_caveats"]),
                "sha256": csha,
                "dhash_hex": cdhash,
                "luma_std": cstd,
                "dimensions_px": [cw, ch],
                "bytes": out_view_path.stat().st_size,
            }
            crop_records.append(crec)
            pack_manifest_items.append(crec)

        for ospec in owner_specs:
            src_img_path = ospec["src_path"]
            psid = ospec["parent_source_id"]
            if psid not in verified_sources:
                src_sha = sha256_file(src_img_path)
                with Image.open(src_img_path) as sim:
                    sw, sh = sim.size
                    sdhash, sstd = compute_dhash_and_luma_std(sim)
                verified_sources[psid] = {
                    "source_id": psid,
                    "source_kind": "photo",
                    "local_rel_path": f"owner_study/{pid}/{src_img_path.name}",
                    "authority": "OWNER_LOCAL_STUDY",
                    "source_url": f"owner_study://{pid}/{src_img_path.name}",
                    "license_tier": "OWNER_STUDY_ONLY",
                    "license_status": "Owner-staged local visual/dimensional study reference (.gitignore'd, never committed or baked)",
                    "reference_role": ospec["reference_role"],
                    "allow_texture_baking": False,
                    "airframe_family": pid.split("_")[0].upper(),
                    "exact_variant": pack.get("title", pid),
                    "view_angle": ospec["view_angle"],
                    "usable_zones": ["owner_study"],
                    "variant_caveats": ospec["caption"],
                    "sha256": src_sha,
                    "dhash_hex": sdhash,
                    "luma_std": sstd,
                    "dimensions_px": [sw, sh],
                    "bytes": src_img_path.stat().st_size,
                }

            out_view_path = pack_dir / ospec["out_rel"]
            out_view_path.parent.mkdir(parents=True, exist_ok=True)
            crop_norm = ospec["crop_norm"]
            max_dim = int(ospec["max_dim"])
            with Image.open(src_img_path) as im:
                im_rgb = im.convert("RGB")
                w0, h0 = im_rgb.size
                if isinstance(crop_norm, list) and len(crop_norm) == 4:
                    u0, v0, u1, v1 = [float(x) for x in crop_norm]
                    box = (
                        max(0, min(w0 - 1, int(round(u0 * w0)))),
                        max(0, min(h0 - 1, int(round(v0 * h0)))),
                        max(1, min(w0, int(round(u1 * w0)))),
                        max(1, min(h0, int(round(v1 * h0)))),
                    )
                    region = im_rgb.crop(box)
                else:
                    region = im_rgb
                rw, rh = region.size
                if max(rw, rh) > max_dim:
                    scale = max_dim / float(max(rw, rh))
                    region = region.resize(
                        (max(1, int(round(rw * scale))), max(1, int(round(rh * scale)))),
                        Image.Resampling.LANCZOS,
                    )
                if out_view_path.suffix.lower() in (".jpg", ".jpeg"):
                    region.save(out_view_path, format="JPEG", quality=93, optimize=True)
                else:
                    region.save(out_view_path, format="PNG", optimize=True)
                cw, ch = region.size
                cdhash, cstd = compute_dhash_and_luma_std(region)

            csha = sha256_file(out_view_path)
            crec = {
                "source_id": f"{pid}__{Path(ospec['out_rel']).stem}",
                "parent_source_id": psid,
                "source_kind": "photo",
                "local_rel_path": f"packs/{pid}/{ospec['out_rel']}",
                "authority": "OWNER_LOCAL_STUDY",
                "source_url": f"owner_study://{pid}/{src_img_path.name}",
                "license_tier": "OWNER_STUDY_ONLY",
                "license_status": "Owner-staged local visual/dimensional study reference (.gitignore'd, never committed or baked)",
                "reference_role": ospec["reference_role"],
                "comparison_sheet": bool(ospec["comparison_sheet"]),
                "comparison_target": ospec["comparison_target"],
                "allow_texture_baking": False,
                "airframe_family": pid.split("_")[0].upper(),
                "exact_variant": pack.get("title", pid),
                "view_angle": ospec["view_angle"],
                "usable_zones": ["owner_study"],
                "variant_caveats": ospec["caption"],
                "sha256": csha,
                "dhash_hex": cdhash,
                "luma_std": cstd,
                "dimensions_px": [cw, ch],
                "bytes": out_view_path.stat().st_size,
            }
            crop_records.append(crec)
            pack_manifest_items.append(crec)

        write_manifest_toml(
            pack_dir / "MANIFEST.toml",
            {
                "schema_version": 1,
                "pack_id": pid,
                "title": pack.get("title", pid),
                "generated_by": "tools/proto/sync_visual_refs.py",
            },
            pack_manifest_items,
        )
        synced_pack_summaries.append({"pack_id": pid, "views": len(pack_manifest_items)})

    active_source_ids = set(sources_by_id.keys())
    active_crop_rel_paths = {
        f"packs/{p['pack_id']}/{vw['out_rel']}"
        for p in all_packs
        for vw in (p.get("views") or [])
    }
    for p in all_packs:
        p_owner_specs, _ = discover_owner_study_specs(visual_root, p["pack_id"])
        for ospec in p_owner_specs:
            active_source_ids.add(ospec["parent_source_id"])
            active_crop_rel_paths.add(f"packs/{p['pack_id']}/{ospec['out_rel']}")
    existing_lock_path = visual_root / "MANIFEST.json"
    merged_sources = {}
    merged_crops = {}
    if existing_lock_path.is_file():
        try:
            prev = json.loads(existing_lock_path.read_text(encoding="utf-8"))
            for s in prev.get("sources") or []:
                if s.get("source_id") in active_source_ids:
                    merged_sources[s["source_id"]] = s
            for c in prev.get("pack_views") or []:
                if c.get("local_rel_path") in active_crop_rel_paths:
                    merged_crops[c["local_rel_path"]] = c
        except Exception:
            pass
    for sid, rec in verified_sources.items():
        merged_sources[sid] = rec
    for crec in crop_records:
        merged_crops[crec["local_rel_path"]] = crec

    # Rebuild airframes/<af_slug>/MANIFEST.toml from merged active sources so single-pack sync never clobbers sibling entries.
    merged_af_buckets: dict[str, list[dict]] = {}
    af_root = visual_root / "airframes"
    if af_root.is_dir():
        for af_sub in sorted(af_root.iterdir()):
            if af_sub.is_dir():
                merged_af_buckets.setdefault(af_sub.name, [])
    for sid in sorted(merged_sources):
        srec = merged_sources[sid]
        lrel = str(srec.get("local_rel_path", ""))
        if lrel.startswith("airframes/") and (visual_root / lrel).is_file():
            af_slug = lrel.split("/")[1]
            merged_af_buckets.setdefault(af_slug, []).append(srec)
    for af_slug, items in sorted(merged_af_buckets.items()):
        if af_slug == "shared":
            continue
        write_manifest_toml(
            visual_root / "airframes" / af_slug / "MANIFEST.toml",
            {
                "schema_version": 1,
                "airframe_dir": af_slug,
                "generated_by": "tools/proto/sync_visual_refs.py",
            },
            items,
        )

    master_lock = {
        "schema_version": 1,
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "generator": "tools/proto/sync_visual_refs.py",
        "allow_texture_baking": False,
        "mil_std_hardware_files": mil_files,
        "sources": [merged_sources[k] for k in sorted(merged_sources)],
        "pack_views": [merged_crops[k] for k in sorted(merged_crops)],
    }
    existing_lock_path.write_text(json.dumps(master_lock, indent=2) + "\n", encoding="utf-8")

    print(
        f"[sync_visual_refs] Synchronized {len(verified_sources)} primary visual sources and "
        f"{len(crop_records)} angle-labeled pack views across {len(synced_pack_summaries)} pack(s)."
    )
    for ps in synced_pack_summaries:
        print(f"  - packs/{ps['pack_id']}/ ({ps['views']} views + SPEC_SHEET.toml + CONTROL_INVENTORY.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
