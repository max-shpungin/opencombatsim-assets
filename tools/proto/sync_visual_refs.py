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
    for doc_name, staged_p in (("SPEC_SHEET.toml", spec_p), ("CONTROL_INVENTORY.md", inv_p)):
        tracked_p = tracked_spec_dir / doc_name
        if tracked_p.is_file() and staged_p.is_file():
            if sha256_file(staged_p) != sha256_file(tracked_p):
                errors.append(
                    f"Stale pre-staged `{staged_p}` differs from tracked `{tracked_p}` "
                    f"(re-run `python tools/proto/sync_visual_refs.py --pack {pack_id}`)"
                )

    checked_parent_sources: set[str] = set()
    view_paths = []
    for vw in pack.get("views") or []:
        out_rel = vw["out_rel"]
        vp = pack_dir / out_rel
        rel_key = f"packs/{pack_id}/{out_rel}"
        if not vp.is_file() or vp.stat().st_size < 128:
            errors.append(f"Missing or empty pre-staged view `{vp}`")
        else:
            view_paths.append(vp.as_posix())
            lock_entry = lock_views.get(rel_key)
            if lock_entry is None:
                errors.append(f"View `{rel_key}` missing from `{lock_path}`")
            else:
                disk_sha = sha256_file(vp)
                if disk_sha != str(lock_entry.get("sha256", "")).lower():
                    errors.append(f"SHA-256 mismatch on pre-staged view `{rel_key}` vs MANIFEST.json")

        parent_sid = vw.get("from_source_id", "")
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
                    src_disk_sha = sha256_file(src_disk_p)
                    expected_src_sha = str(cat_src.get("sha256") or lock_src.get("sha256") or "").lower()
                    if expected_src_sha and src_disk_sha != expected_src_sha:
                        errors.append(f"SHA-256 mismatch on primary source `{parent_sid}` (`{src_disk_p}`)")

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
    mil_files = sync_mil_std_hardware(repo_root, visual_root)

    needed_source_ids = set()
    for p in selected_packs:
        for vw in p.get("views") or []:
            needed_source_ids.add(vw["from_source_id"])

    verified_sources: dict[str, dict] = {}
    airframe_buckets: dict[str, list[dict]] = {}

    for sid in sorted(needed_source_ids):
        src = sources_by_id[sid]
        dest = visual_root / src["dest_rel"]
        pdf_ext = src.get("local_pdf_extract")
        urls = src.get("urls")
        used_url = ""

        if isinstance(pdf_ext, dict):
            used_url = f"local_pdf://{pdf_ext['category']}/{pdf_ext['pdf_filename']}#page={pdf_ext['page']}&dpi={pdf_ext.get('dpi', 300)}"
            if not dest.is_file() or dest.stat().st_size < 128:
                print(f"[sync_visual_refs] Rendering 300 DPI plate {sid} -> {src['dest_rel']}")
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
        af_dir = src["dest_rel"].split("/")[1] if src["dest_rel"].startswith("airframes/") else "shared"
        airframe_buckets.setdefault(af_dir, []).append(rec)

    for af_slug, items in sorted(airframe_buckets.items()):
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
                cdhash, cstd = compute_dhash_and_luma_std(region)

            csha = sha256_file(out_view_path)
            crec = {
                "source_id": f"{pid}__{Path(vw['out_rel']).stem}",
                "parent_source_id": fsrc,
                "source_kind": parent_rec["source_kind"],
                "local_rel_path": f"packs/{pid}/{vw['out_rel']}",
                "authority": parent_rec["authority"],
                "source_url": parent_rec["source_url"],
                "license_tier": parent_rec["license_tier"],
                "license_status": parent_rec["license_status"],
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

    active_crop_rel_paths = {
        f"packs/{p['pack_id']}/{vw['out_rel']}"
        for p in all_packs
        for vw in (p.get("views") or [])
    }
    existing_lock_path = visual_root / "MANIFEST.json"
    merged_sources = {}
    merged_crops = {}
    if existing_lock_path.is_file():
        try:
            prev = json.loads(existing_lock_path.read_text(encoding="utf-8"))
            for s in prev.get("sources") or []:
                if s.get("source_id") in sources_by_id:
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
