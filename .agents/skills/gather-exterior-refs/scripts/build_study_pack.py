#!/usr/bin/env python3
"""Clean-room exterior reference searcher, ingester, and SHA-256/dHash pack builder.

Populates `.gitignore`d `reference_docs/visual_refs/owner_study/<slug>_exterior/` with:
  - `views/`           : Resolution-checked, license-verified study images (NEVER bake into deliverables)
  - `SPEC_SHEET.toml`  : Fact-extracted (17 U.S.C. § 102(b)) clean-room dimensional & feature sheet
  - `SOURCES.md`       : Human-readable provenance & variant-purity register for Astra
  - `PROVENANCE.json`  : Machine-verifiable SHA-256, 64-bit perceptual dHash, and license lockfile

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import io
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

USER_AGENT = (
    "OpenCombatSimCleanRoomRefGatherer/1.0 "
    "(https://github.com/max-shpungin/opencombatsim-assets; clean-room aerospace research)"
)

ALLOWED_LICENSE_TIERS = frozenset({
    "US_FEDERAL_PD_17USC105",
    "OPEN_LICENSE_STUDY",
    "FACT_EXTRACTION_17USC102B",
    "OWNER_LOCAL_STUDY",
})
ALLOWED_VARIANT_ROLES = frozenset({"primary_exact_variant", "secondary_family_context"})
ALLOWED_IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"})
ALLOWED_DOC_EXTS = frozenset({".pdf", ".txt", ".md"})
FORBIDDEN_ASSET_EXTS = frozenset({
    ".glb", ".gltf", ".fbx", ".obj", ".blend", ".dae", ".stl", ".3ds", ".max", ".dds", ".ktx2", ".edm", ".lod",
})

# Hard clean-room domain firewall: block copyrighted stock agencies, scraped commercial photo portals,
# 3D model marketplaces, and game-mod repositories.
FORBIDDEN_DOMAIN_SUBSTRINGS = (
    "gettyimages.",
    "alamy.",
    "shutterstock.",
    "istockphoto.",
    "dreamstime.",
    "123rf.",
    "depositphotos.",
    "airliners.net",
    "jetphotos.com",
    "planespotters.net",
    "sketchfab.com",
    "turbosquid.com",
    "cgtrader.com",
    "hum3d.com",
    "free3d.com",
    "artstation.com",
    "nexusmods.com",
    "digitalcombatsimulator.com",
    "falcon-bms.com",
    "warthunder.com",
    "il2sturmovik.com",
)

COMMONS_OPEN_LICENSE_PATTERNS = (
    r"\bpublic\s*domain\b",
    r"\bpd[-\s]",
    r"\bcc0\b",
    r"\bcc[-\s]by\b",
    r"\bcc[-\s]by[-\s]sa\b",
    r"\busaf\b",
    r"\busn\b",
    r"\busmc\b",
    r"\bnasa\b",
)

MIN_SHORT_SIDE_PX = 500
MIN_LONG_SIDE_PX = 750


def sanitize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")
    while "__" in slug:
        slug = slug.replace("__", "_")
    if not slug:
        raise ValueError(f"Invalid slug: {raw!r}")
    return slug


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_dhash_and_luma_std(im: Image.Image) -> tuple[str, float]:
    """Match tools/proto/sync_visual_refs.py 64-bit dHash & luma std convention."""
    gray = im.convert("L")
    small = gray.resize((9, 8), Image.Resampling.BILINEAR)
    px = list(small.get_flattened_data()) if hasattr(small, "get_flattened_data") else list(small.getdata())
    bits = 0
    for row in range(8):
        base = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[base + col] > px[base + col + 1] else 0)
    mean = sum(px) / float(len(px))
    var = sum((v - mean) ** 2 for v in px) / float(len(px))
    return f"{bits:016x}", round(var**0.5, 3)


def check_url_clean_room(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme `{parsed.scheme}` in {url}")
    host = (parsed.hostname or "").lower()
    for bad in FORBIDDEN_DOMAIN_SUBSTRINGS:
        if bad in host:
            raise ValueError(
                f"Clean-room firewall blocked forbidden host `{host}` ({url}); "
                "use only verified public-domain/federal or CC/CC0 archives."
            )
    suffix = Path(urllib.parse.unquote(parsed.path)).suffix.lower()
    if suffix in FORBIDDEN_ASSET_EXTS:
        raise ValueError(f"Clean-room firewall blocked 3D/game asset extension `{suffix}` ({url})")


def resolve_visual_refs_root(explicit_repo: Path | None) -> tuple[Path, Path]:
    """Return (repo_root, reference_docs/visual_refs) resolving shared junction cleanly."""
    candidates = []
    if explicit_repo is not None:
        candidates.append(explicit_repo)
    candidates.extend([
        Path.cwd(),
        Path.home() / "Projects" / "ocs-assets",
        Path.home() / "Projects" / "ocs-local",
    ])
    for cand in candidates:
        if not cand.exists():
            continue
        rdocs = cand / "reference_docs"
        if rdocs.exists():
            return cand.resolve(), (rdocs / "visual_refs").resolve()
    raise FileNotFoundError("Could not locate `reference_docs/visual_refs`; pass --repo <ocs-assets or ocs-local>.")


def assert_gitignored(repo_root: Path, target_path: Path) -> None:
    """Ensure the output directory is strictly gitignored so references can never be committed."""
    try:
        rel = target_path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        # Target resides via junction outside repo_root (e.g. ocs-local/reference_docs); check ocs-local gitignore
        top = subprocess.run(
            ["git", "-C", str(target_path.parent), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
        )
        if top.returncode != 0:
            return
        repo_root = Path(top.stdout.strip())
        rel = target_path.resolve().relative_to(repo_root.resolve())

    chk = subprocess.run(
        ["git", "-C", str(repo_root), "check-ignore", "-q", str(rel)],
        capture_output=True,
        text=True,
    )
    if chk.returncode != 0:
        raise RuntimeError(
            f"Clean-room Git firewall violation: `{target_path}` is NOT gitignored in `{repo_root}`!"
        )


def strip_html(raw: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(raw or ""))).strip()


def is_open_commons_license(license_short: str, license_url: str, usage_terms: str) -> tuple[bool, str]:
    combined = f"{license_short} {license_url} {usage_terms}".lower()
    if any(tok in combined for tok in ("noncommercial", "nc-", "-nc", "all rights reserved", "fair use", "copyrighted")):
        return False, "REJECTED_RESTRICTIVE"
    if "public domain" in combined or "pd-usgov" in combined or "pd-usaf" in combined or "pd-usn" in combined or "pd-nasa" in combined:
        tier = "US_FEDERAL_PD_17USC105" if any(k in combined for k in ("usgov", "usaf", "usn", "usmc", "nasa", "u.s. air force", "u.s. navy", "dod")) else "OPEN_LICENSE_STUDY"
        return True, tier
    for pat in COMMONS_OPEN_LICENSE_PATTERNS:
        if re.search(pat, combined):
            return True, "OPEN_LICENSE_STUDY"
    return False, "UNVERIFIED_LICENSE"


def search_wikimedia_commons(query: str, limit: int = 20) -> list[dict]:
    """Query Wikimedia Commons API and return strictly open-license/PD high-res image candidates."""
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": query,
        "gsrlimit": str(min(max(limit, 1), 50)),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
    })
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    pages = (data.get("query") or {}).get("pages") or {}
    out: list[dict] = []
    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        mime = str(ii.get("mime") or "")
        if not mime.startswith("image/") or mime == "image/svg+xml":
            continue
        w = int(ii.get("width") or 0)
        h = int(ii.get("height") or 0)
        if min(w, h) < MIN_SHORT_SIDE_PX or max(w, h) < MIN_LONG_SIDE_PX:
            continue
        ext = ii.get("extmetadata") or {}
        lic_short = strip_html((ext.get("LicenseShortName") or {}).get("value", ""))
        lic_url = strip_html((ext.get("LicenseUrl") or {}).get("value", ""))
        usage = strip_html((ext.get("UsageTerms") or {}).get("value", ""))
        artist = strip_html((ext.get("Artist") or {}).get("value", ""))
        desc = strip_html((ext.get("ImageDescription") or {}).get("value", ""))
        ok, tier = is_open_commons_license(lic_short, lic_url, usage)
        if not ok:
            continue
        out.append({
            "title": page.get("title"),
            "url": ii.get("url"),
            "description_url": ii.get("descriptionurl"),
            "width": w,
            "height": h,
            "mime": mime,
            "license_tier": tier,
            "license_short": lic_short,
            "license_url": lic_url,
            "author": artist[:160],
            "description": desc[:260],
        })
    out.sort(key=lambda x: -(x["width"] * x["height"]))
    return out


def fetch_url_bytes(url: str) -> bytes:
    check_url_clean_room(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=40) as resp:
        data = resp.read()
    if len(data) < 256:
        raise ValueError(f"Downloaded payload too small ({len(data)} B) from {url}")
    return data


def _toml_val(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_val(x) for x in v) + "]"
    raise TypeError(f"Unsupported TOML value: {v!r}")


def build_pack(spec_path: Path, explicit_repo: Path | None) -> dict:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = sanitize_slug(spec["slug"])
    pack_name = f"{slug}_exterior" if not slug.endswith("_exterior") else slug
    repo_root, visual_root = resolve_visual_refs_root(explicit_repo)
    pack_dir = visual_root / "owner_study" / pack_name
    views_dir = pack_dir / "views"
    docs_dir = pack_dir / "documents"
    pack_dir.mkdir(parents=True, exist_ok=True)
    assert_gitignored(repo_root, pack_dir)
    views_dir.mkdir(parents=True, exist_ok=True)

    target_airframe = str(spec["target_airframe"]).strip()
    target_variant = str(spec["target_variant"]).strip()
    era = str(spec.get("era", "1986")).strip()
    quality_tier = str(spec.get("quality_tier", "fleet_airframe")).strip()

    views_spec = list(spec.get("views") or [])
    if not views_spec:
        raise ValueError("Intake spec must include at least one verified entry under `views`.")

    provenance_views: list[dict] = []
    seen_hashes: set[str] = set()

    for idx, vw in enumerate(views_spec, 1):
        tier = str(vw.get("license_tier") or "").strip()
        if tier not in ALLOWED_LICENSE_TIERS:
            raise ValueError(f"View #{idx} has invalid license_tier `{tier}` (allowed: {sorted(ALLOWED_LICENSE_TIERS)})")
        role = str(vw.get("variant_role") or "primary_exact_variant").strip()
        if role not in ALLOWED_VARIANT_ROLES:
            raise ValueError(f"View #{idx} has invalid variant_role `{role}`")
        angle = sanitize_slug(str(vw.get("angle") or f"view_{idx:02d}"))
        license_label = str(vw.get("license_label") or "").strip()
        author = str(vw.get("author") or "").strip()
        caption = str(vw.get("caption") or "").strip()
        if not license_label or not caption:
            raise ValueError(f"View #{idx} (`{angle}`) requires non-empty `license_label` and `caption`.")

        source_url = str(vw.get("source_url") or "").strip()
        local_path_raw = str(vw.get("local_path") or "").strip()
        if bool(source_url) == bool(local_path_raw):
            raise ValueError(f"View #{idx} (`{angle}`) must set exactly one of `source_url` or `local_path`.")

        if source_url:
            raw_bytes = fetch_url_bytes(source_url)
            in_ext = Path(urllib.parse.urlparse(source_url).path).suffix.lower()
            origin_ref = source_url
        else:
            lp = Path(local_path_raw).expanduser().resolve()
            if not lp.is_file():
                raise FileNotFoundError(f"View #{idx} local_path not found: {lp}")
            in_ext = lp.suffix.lower()
            if in_ext in FORBIDDEN_ASSET_EXTS:
                raise ValueError(f"Forbidden 3D/game file `{lp}` in study pack.")
            if in_ext not in ALLOWED_IMAGE_EXTS:
                raise ValueError(f"Unsupported image extension `{in_ext}` on {lp}")
            raw_bytes = lp.read_bytes()
            origin_ref = f"local://{lp.name}"

        with Image.open(io.BytesIO(raw_bytes)) as im:
            im.load()
            w, h = im.size
            allow_low_res = bool(vw.get("allow_low_res_archival", False))
            if not allow_low_res and (min(w, h) < MIN_SHORT_SIDE_PX or max(w, h) < MIN_LONG_SIDE_PX):
                raise ValueError(
                    f"View #{idx} (`{angle}`) is {w}x{h}, below clean-room quality floor "
                    f"({MIN_SHORT_SIDE_PX}px short / {MIN_LONG_SIDE_PX}px long)."
                )
            ext = ".jpg" if in_ext in (".jpg", ".jpeg") else ".png"
            out_name = f"{idx:02d}_{angle}{ext}"
            out_path = views_dir / out_name
            if in_ext in (".jpg", ".jpeg", ".png"):
                out_path.write_bytes(raw_bytes)
                final_bytes = raw_bytes
            else:
                buf = io.BytesIO()
                im.convert("RGB").save(buf, format="PNG")
                final_bytes = buf.getvalue()
                out_path.write_bytes(final_bytes)
            with Image.open(io.BytesIO(final_bytes)) as final_im:
                dhash_hex, luma_std = compute_dhash_and_luma_std(final_im)
                fw, fh = final_im.size

        digest = sha256_bytes(final_bytes)
        if digest in seen_hashes:
            out_path.unlink(missing_ok=True)
            raise ValueError(f"Duplicate identical image bytes detected on view #{idx} (`{out_name}`).")
        seen_hashes.add(digest)

        provenance_views.append({
            "view_id": f"{idx:02d}",
            "rel_path": f"views/{out_name}",
            "angle": angle,
            "variant_role": role,
            "license_tier": tier,
            "license_label": license_label,
            "author": author or "Unspecified agency/contributor",
            "source_url": origin_ref,
            "description_url": str(vw.get("description_url") or ""),
            "caption": caption,
            "limits": str(vw.get("limits") or "Study reference only; never bake pixels into assets."),
            "width_px": fw,
            "height_px": fh,
            "bytes": len(final_bytes),
            "sha256": digest,
            "dhash_hex": dhash_hex,
            "luma_std": luma_std,
            "study_only": True,
        })

    # Optional documents (PDFs / text notes)
    provenance_docs: list[dict] = []
    for d_idx, doc in enumerate(spec.get("documents") or [], 1):
        tier = str(doc.get("license_tier") or "").strip()
        if tier not in ALLOWED_LICENSE_TIERS:
            raise ValueError(f"Document #{d_idx} invalid license_tier `{tier}`")
        src_url = str(doc.get("source_url") or "").strip()
        lp_raw = str(doc.get("local_path") or "").strip()
        title = str(doc.get("title") or f"document_{d_idx:02d}").strip()
        if src_url:
            data = fetch_url_bytes(src_url)
            ext = Path(urllib.parse.urlparse(src_url).path).suffix.lower() or ".pdf"
            origin_ref = src_url
        elif lp_raw:
            lp = Path(lp_raw).expanduser().resolve()
            ext = lp.suffix.lower()
            data = lp.read_bytes()
            origin_ref = f"local://{lp.name}"
        else:
            continue
        if ext not in ALLOWED_DOC_EXTS:
            raise ValueError(f"Unsupported document extension `{ext}` on `{title}`")
        docs_dir.mkdir(parents=True, exist_ok=True)
        out_doc = docs_dir / f"{d_idx:02d}_{sanitize_slug(title)}{ext}"
        out_doc.write_bytes(data)
        provenance_docs.append({
            "title": title,
            "rel_path": f"documents/{out_doc.name}",
            "license_tier": tier,
            "license_label": str(doc.get("license_label") or ""),
            "source_url": origin_ref,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "study_only": True,
        })

    # Write clean-room SPEC_SHEET.toml (17 U.S.C. § 102(b) facts & measurements only)
    dims = spec.get("dimensions") or {}
    spec_lines = [
        f"# Clean-room fact-extracted (17 U.S.C. § 102(b)) exterior specification for {target_airframe}",
        "# Generated by gather-exterior-refs — physical measurements & structural facts only (zero copied prose).",
        "schema_version = 1",
        f"pack_id = {_toml_val(pack_name)}",
        f"target_airframe = {_toml_val(target_airframe)}",
        f"target_variant = {_toml_val(target_variant)}",
        f"era = {_toml_val(era)}",
        f"quality_tier = {_toml_val(quality_tier)}",
        'authoring_frame = "blender_metric_z_up_y_fwd"',
        "",
        "[dimensions]",
    ]
    for k, v in dims.items():
        spec_lines.append(f"{sanitize_slug(k)} = {_toml_val(v)}")
    if spec.get("signature_features"):
        spec_lines.extend(["", "[signature_features]"])
        for i, feat in enumerate(spec["signature_features"], 1):
            spec_lines.append(f"feature_{i:02d} = {_toml_val(str(feat))}")
    (pack_dir / "SPEC_SHEET.toml").write_text("\n".join(spec_lines) + "\n", encoding="utf-8")

    # Write SOURCES.md provenance register
    md = [
        f"# {target_airframe} ({target_variant}) — Clean-Room Exterior Study Register",
        "",
        f"- **Pack directory (`.gitignore`d)**: `reference_docs/visual_refs/owner_study/{pack_name}/`",
        f"- **Era / Target tier**: `{era}` · `{quality_tier}`",
        "- **Clean-room rule**: All files below are strictly for visual/dimensional study. Never bake reference photo pixels, manual artwork, or external geometry into `.glb`, `.ktx2`, or `review_packet.html` (`finish_task.py` enforces SHA-256 + dHash checks across `owner_study/`).",
        "",
        "## Visual Views",
        "",
        "| ID | File | Angle | Role | License Tier | License & Attribution | Features & Limits |",
        "| :---: | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for pv in provenance_views:
        lic_txt = f"{pv['license_label']} ({pv['author']})"
        if pv["description_url"] or pv["source_url"].startswith("http"):
            link = pv["description_url"] or pv["source_url"]
            lic_txt = f"[{lic_txt}]({link})"
        md.append(
            f"| {pv['view_id']} | `{pv['rel_path']}` ({pv['width_px']}×{pv['height_px']}) | `{pv['angle']}` | "
            f"`{pv['variant_role']}` | `{pv['license_tier']}` | {lic_txt} | {pv['caption']} *(Limits: {pv['limits']})* |"
        )
    if provenance_docs:
        md.extend(["", "## Reference Documents (Fact Extraction — `17 U.S.C. § 102(b)`)", ""])
        for pd in provenance_docs:
            md.append(f"- `{pd['rel_path']}` — **{pd['title']}** (`{pd['license_tier']}`, {pd['license_label']}, {pd['source_url']})")
    if spec.get("uncertainties"):
        md.extend(["", "## Recorded Uncertainties & Coverage Gaps", ""])
        for u in spec["uncertainties"]:
            md.append(f"- {u}")
    (pack_dir / "SOURCES.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # Write PROVENANCE.json machine-verifiable lockfile
    prov = {
        "schema_version": 1,
        "pack_id": pack_name,
        "slug": slug,
        "target_airframe": target_airframe,
        "target_variant": target_variant,
        "era": era,
        "quality_tier": quality_tier,
        "built_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "study_only_clean_room": True,
        "views": provenance_views,
        "documents": provenance_docs,
    }
    (pack_dir / "PROVENANCE.json").write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    return {
        "status": "built",
        "pack_dir": str(pack_dir),
        "view_count": len(provenance_views),
        "document_count": len(provenance_docs),
        "files": ["PROVENANCE.json", "SPEC_SHEET.toml", "SOURCES.md"],
    }


def verify_pack(pack_dir: Path, explicit_repo: Path | None) -> dict:
    pack_dir = pack_dir.resolve()
    errors: list[str] = []
    if explicit_repo is not None:
        assert_gitignored(explicit_repo, pack_dir)
    for req_f in ("PROVENANCE.json", "SPEC_SHEET.toml", "SOURCES.md"):
        if not (pack_dir / req_f).is_file():
            errors.append(f"Missing required file `{req_f}` in {pack_dir}")
    if errors:
        return {"ok": False, "errors": errors}

    prov = json.loads((pack_dir / "PROVENANCE.json").read_text(encoding="utf-8"))
    views = prov.get("views") or []
    if not views:
        errors.append("PROVENANCE.json declares zero views")
    primary_cnt = 0
    for vw in views:
        if vw.get("license_tier") not in ALLOWED_LICENSE_TIERS:
            errors.append(f"Invalid license_tier on {vw.get('rel_path')}")
        if vw.get("variant_role") == "primary_exact_variant":
            primary_cnt += 1
        src_u = str(vw.get("source_url") or "")
        if src_u.startswith(("http://", "https://")):
            try:
                check_url_clean_room(src_u)
            except ValueError as exc:
                errors.append(str(exc))
        fp = pack_dir / str(vw.get("rel_path") or "")
        if not fp.is_file():
            errors.append(f"Missing image file `{fp}`")
            continue
        got_sha = sha256_bytes(fp.read_bytes())
        if got_sha != vw.get("sha256"):
            errors.append(f"SHA-256 mismatch on `{vw.get('rel_path')}`")
        with Image.open(fp) as im:
            dh, _ = compute_dhash_and_luma_std(im)
            if dh != vw.get("dhash_hex"):
                errors.append(f"dHash mismatch on `{vw.get('rel_path')}`")
    if primary_cnt == 0:
        errors.append("Pack must contain at least one `primary_exact_variant` view")
    return {
        "ok": len(errors) == 0,
        "pack_dir": str(pack_dir),
        "view_count": len(views),
        "primary_variant_views": primary_cnt,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean-room exterior reference pack searcher & builder.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_search = sub.add_parser("search-commons", help="Search Wikimedia Commons for verified open-license high-res images")
    p_search.add_argument("--query", required=True, help="Search query (e.g. 'MiG-21bis')")
    p_search.add_argument("--limit", type=int, default=20, help="Maximum candidates to inspect")

    p_build = sub.add_parser("build", help="Download/ingest verified sources into owner_study/<slug>_exterior/")
    p_build.add_argument("--spec", type=Path, required=True, help="Path to intake JSON spec")
    p_build.add_argument("--repo", type=Path, default=None, help="Optional ocs-assets or ocs-local repo root")

    p_ver = sub.add_parser("verify", help="Verify SHA-256, dHash, license tiers, and clean-room rules on a study pack")
    p_ver.add_argument("--pack-dir", type=Path, required=True, help="Path to study pack directory")
    p_ver.add_argument("--repo", type=Path, default=None, help="Optional repo root for gitignore check")

    args = parser.parse_args()
    if args.cmd == "search-commons":
        hits = search_wikimedia_commons(args.query, limit=args.limit)
        print(json.dumps({"query": args.query, "count": len(hits), "results": hits}, indent=2))
        return 0
    if args.cmd == "build":
        res = build_pack(args.spec, args.repo)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "verify":
        res = verify_pack(args.pack_dir, args.repo)
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1
    return 2


if __name__ == "__main__":
    if sys.platform == "win32" and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
