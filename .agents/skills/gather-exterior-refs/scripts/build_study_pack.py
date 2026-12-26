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
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageFilter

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
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                data = resp.read()
            if len(data) < 256:
                raise ValueError(f"Downloaded payload too small ({len(data)} B) from {url}")
            time.sleep(0.4)
            return data
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 3:
                wait = int(exc.headers.get("Retry-After") or (8 * (attempt + 1)))
                time.sleep(wait)
                continue
            raise
    raise RuntimeError(f"Failed to download {url} after retries")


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
    reference_standard = str(spec.get("reference_standard") or "hero_reference").strip()
    # Downstream modeling tier (hero vs fleet) is decided in Codex/queue.toml, not here.
    legacy_tier = str(spec.get("quality_tier") or "").strip()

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
        f"reference_standard = {_toml_val(reference_standard)}",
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
        f"- **Era / Reference standard**: `{era}` · `{reference_standard}` *(downstream modeling tier — hero vs. fleet — is chosen in Codex)*",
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
        "reference_standard": reference_standard,
        **({"quality_tier": legacy_tier} if legacy_tier else {}),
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


ANGLE_BUCKETS: dict[str, tuple[str, ...]] = {
    "ortho_3view": ("ortho", "3view", "3_view", "drawing", "blueprint", "general arrangement"),
    "profile_port": ("profile_port", "port_profile", "port broadside", "port side", "inflight_afterburner", "port_panels"),
    "profile_starboard": ("profile_starboard", "starboard_profile", "starboard broadside", "starboard side", "inflight_swept"),
    "front_nose_intake": ("front", "nose", "intake", "radome", "pitot", "chin"),
    "canopy_spine": ("canopy", "spine", "windscreen", "cockpit", "greenhouse"),
    "top_planform": ("top_planform", "dorsal planform", "top view", "dorsal top"),
    "belly_weapons": ("belly", "underside", "ventral", "cannon", "gun", "gsh", "pylon", "ordnance", "stores"),
    "gear_wells": ("gear", "wheel", "strut", "undercarriage", "skid"),
    "tail_nozzle": ("tail", "nozzle", "exhaust", "afterburner", "fin", "stabilator", "tail_rotor", "rear_elev", "rear3q"),
}

SPEC_CORE_GROUPS: dict[str, tuple[str, ...]] = {
    "length": ("length",),
    "span_or_rotor": ("wingspan", "span", "rotor_diameter"),
    "height": ("height",),
    "area": ("wing_area", "disc_area"),
    "sweep_or_airfoil": ("sweep", "airfoil", "anhedral", "blade"),
    "wheelbase": ("wheelbase",),
    "track": ("track",),
    "tires": ("tire", "wheel"),
    "engine": ("engine_type", "engine_count"),
    "armament_stations": ("hardpoint", "cannon", "gun", "armament"),
}


def evaluate_pack(pack_dir: Path, explicit_repo: Path | None) -> dict:
    """Compute a deterministic quantitative quality scorecard (/10.0) directly from disk artifacts."""
    pack_dir = pack_dir.resolve()
    ver = verify_pack(pack_dir, explicit_repo)

    views_dir = pack_dir / "views"
    prov = json.loads((pack_dir / "PROVENANCE.json").read_text(encoding="utf-8")) if (pack_dir / "PROVENANCE.json").is_file() else {}
    spec = tomllib.loads((pack_dir / "SPEC_SHEET.toml").read_text(encoding="utf-8")) if (pack_dir / "SPEC_SHEET.toml").is_file() else {}
    views = prov.get("views") or []

    disk_files = sorted(p.name for p in views_dir.iterdir() if p.is_file()) if views_dir.is_dir() else []
    prov_files = sorted(Path(str(v.get("rel_path") or "")).name for v in views)
    orphan_files = sorted(set(disk_files) ^ set(prov_files))
    integrity_ok = bool(ver.get("ok")) and len(orphan_files) == 0

    # 1. Angle coverage (9 buckets, weight 3.0)
    covered_buckets: dict[str, list[str]] = {k: [] for k in ANGLE_BUCKETS}
    for v in views:
        hay = f"{v.get('angle', '')} {v.get('caption', '')}".lower()
        vid = str(v.get("view_id") or "")
        for bname, keys in ANGLE_BUCKETS.items():
            if any(tok in hay for tok in keys):
                covered_buckets[bname].append(vid)
    missing_buckets = [k for k, vids in covered_buckets.items() if not vids]
    angle_score = round((len(ANGLE_BUCKETS) - len(missing_buckets)) / float(len(ANGLE_BUCKETS)) * 10.0, 2)

    # 2. Variant purity (weight 2.0)
    total_n = len(views)
    primary_n = sum(1 for v in views if v.get("variant_role") == "primary_exact_variant")
    secondary_views = [v for v in views if v.get("variant_role") != "primary_exact_variant"]
    undocumented_secondary = [
        v.get("view_id") for v in secondary_views
        if len(str(v.get("limits") or "").strip()) < 40
    ]
    primary_ratio = (primary_n / float(total_n)) if total_n else 0.0
    if total_n == 0:
        purity_score = 0.0
    else:
        base_purity = primary_ratio * 10.0
        purity_score = round(max(0.0, base_purity - 1.5 * len(undocumented_secondary)), 2)

    # 3. Resolution & sharpness (weight 2.0)
    long_sides: list[int] = []
    short_sides: list[int] = []
    edge_scores: list[tuple[str, str, int, int, float]] = []
    color_views = 0
    operational_views = 0

    for v in views:
        fp = pack_dir / str(v.get("rel_path") or "")
        if not fp.is_file():
            continue
        with Image.open(fp) as im:
            w, h = im.size
            long_sides.append(max(w, h))
            short_sides.append(min(w, h))
            g = im.convert("L")
            g.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            edges = g.filter(ImageFilter.FIND_EDGES)
            epx = list(edges.get_flattened_data()) if hasattr(edges, "get_flattened_data") else list(edges.getdata())
            mean_edge = round(sum(epx) / float(len(epx)), 2)
            edge_scores.append((str(v.get("view_id")), str(v.get("angle")), w, h, mean_edge))

            rgb = im.convert("RGB")
            rgb.thumbnail((256, 256), Image.Resampling.BILINEAR)
            rpx = list(rgb.get_flattened_data()) if hasattr(rgb, "get_flattened_data") else list(rgb.getdata())
            sat = sum((max(r, gr, b) - min(r, gr, b)) / 255.0 for r, gr, b in rpx) / float(len(rpx))
            if sat >= 0.03:
                color_views += 1

        ang = str(v.get("angle") or "").lower()
        cap = str(v.get("caption") or "").lower()
        if v.get("license_tier") == "US_FEDERAL_PD_17USC105" or any(
            tok in ang for tok in ("operational", "inflight", "in_flight", "landing", "afterburner")
        ) or any(
            tok in cap for tok in ("in-flight", "in flight", "on runway", "flown-in", "on final approach", "moments after shutdown", "in full afterburner")
        ):
            operational_views += 1

    if long_sides:
        sorted_long = sorted(long_sides)
        median_long = sorted_long[len(sorted_long) // 2]
        med_pts = min(max((median_long - 1000.0) / 2000.0, 0.0), 1.0) * 4.0
        hi_res_ratio = sum(1 for x in long_sides if x >= 2000) / float(len(long_sides))
        short_ok_ratio = sum(1 for x in short_sides if x >= 750) / float(len(short_sides))
        sharp_ratio = sum(1 for e in edge_scores if e[4] >= 6.0) / float(len(edge_scores))
        res_sharp_score = round(med_pts + hi_res_ratio * 3.0 + short_ok_ratio * 1.5 + sharp_ratio * 1.5, 2)
    else:
        median_long = 0
        hi_res_ratio = 0.0
        res_sharp_score = 0.0

    # 4. View depth, color & operational diversity (weight 1.5)
    depth_pts = min(total_n / 16.0, 1.0) * 5.0
    color_ratio = (color_views / float(total_n)) if total_n else 0.0
    color_pts = min(color_ratio / 0.75, 1.0) * 2.5
    op_pts = 2.5 if operational_views >= 2 else (1.5 if operational_views == 1 else 0.0)
    diversity_score = round(depth_pts + color_pts + op_pts, 2)

    # 5. Spec-sheet completeness (weight 1.5)
    dims = spec.get("dimensions") or {}
    feats = spec.get("signature_features") or {}
    dim_keys_lower = [k.lower() for k in dims.keys()]
    covered_spec = [g for g, toks in SPEC_CORE_GROUPS.items() if any(any(t in dk for t in toks) for dk in dim_keys_lower)]
    missing_spec = [g for g in SPEC_CORE_GROUPS if g not in covered_spec]
    source_cited = sum(1 for dk in dim_keys_lower if dk.endswith("_source"))
    spec_group_pts = (len(covered_spec) / float(len(SPEC_CORE_GROUPS))) * 6.5
    feat_pts = min(len(feats) / 6.0, 1.0) * 2.0
    cite_pts = min(source_cited / 4.0, 1.0) * 1.5
    spec_score = round(spec_group_pts + feat_pts + cite_pts, 2)

    weighted_overall = round(
        (angle_score * 0.30)
        + (purity_score * 0.20)
        + (res_sharp_score * 0.20)
        + (diversity_score * 0.15)
        + (spec_score * 0.15),
        2,
    )
    if not integrity_ok:
        weighted_overall = 0.0

    low_res_views = [
        {"view_id": e[0], "angle": e[1], "width_px": e[2], "height_px": e[3], "edge_energy": e[4]}
        for e in sorted(edge_scores, key=lambda x: max(x[2], x[3]))
        if max(e[2], e[3]) < 2000 or e[4] < 6.0
    ]

    return {
        "pack_dir": str(pack_dir),
        "integrity_gate": {
            "passed": integrity_ok,
            "verify_errors": ver.get("errors") or [],
            "orphan_view_files": orphan_files,
        },
        "overall_quantitative_score": weighted_overall,
        "ready_threshold_met": integrity_ok and weighted_overall >= 8.5 and len(missing_buckets) == 0,
        "subscores_out_of_10": {
            "angle_coverage_w30": angle_score,
            "variant_purity_w20": purity_score,
            "resolution_sharpness_w20": res_sharp_score,
            "depth_color_operational_w15": diversity_score,
            "spec_sheet_completeness_w15": spec_score,
        },
        "metrics": {
            "view_count": total_n,
            "primary_exact_variant_count": primary_n,
            "secondary_family_context_count": len(secondary_views),
            "color_view_count": color_views,
            "operational_view_count": operational_views,
            "median_long_side_px": median_long,
            "hi_res_ge_2000px_ratio": round(hi_res_ratio, 3),
            "spec_dimension_keys": len(dims),
            "spec_signature_features": len(feats),
            "spec_source_citations": source_cited,
        },
        "gaps": {
            "missing_angle_buckets": missing_buckets,
            "missing_spec_groups": missing_spec,
            "undocumented_secondary_views": undocumented_secondary,
            "lower_res_or_soft_views": low_res_views,
        },
        "visual_audit_required": [
            "Confirm air intakes / rotor heads / engine bays are uncovered in at least one close-up (not FOD-plugged in every front view)",
            "Confirm signature movable/variant states are visible (e.g. wing sweep detents, folding fins, open/closed canopy, flaps/airbrakes)",
            "Confirm extremities (pitot booms, wingtips, tail tips) are uncropped and free of watermarks or occluding clutter",
            "Confirm variant-defining geometry visually on pixels (never trust archive filenames alone)",
        ],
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

    p_eval = sub.add_parser("evaluate", help="Compute deterministic quantitative quality scorecard (/10.0) on a built study pack")
    p_eval.add_argument("--pack-dir", type=Path, required=True, help="Path to study pack directory")
    p_eval.add_argument("--repo", type=Path, default=None, help="Optional repo root for gitignore check")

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
    if args.cmd == "evaluate":
        res = evaluate_pack(args.pack_dir, args.repo)
        print(json.dumps(res, indent=2))
        return 0 if res["integrity_gate"]["passed"] else 1
    return 2


if __name__ == "__main__":
    if sys.platform == "win32" and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
