#!/usr/bin/env python3
"""Clean-room operational-primary exterior reference searcher, ingester, and SHA-256/dHash pack builder.

Populates `.gitignore`d `reference_docs/visual_refs/owner_study/<slug>_exterior/` with:
  - `views/`           : Resolution-checked, license-verified, specimen-audited study images (NEVER bake)
  - `SPEC_SHEET.toml`  : Fact-extracted (17 U.S.C. § 102(b)) clean-room dimensional & feature sheet
  - `SOURCES.md`       : Split Primary (Operational/Engineering) & Secondary (Intact-Museum) register
  - `PROVENANCE.json`  : Machine-verifiable SHA-256, 64-bit perceptual dHash, license & specimen lockfile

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
    "OpenCombatSimCleanRoomRefGatherer/2.0 "
    "(https://github.com/max-shpungin/opencombatsim-assets; clean-room aerospace research)"
)

ALLOWED_LICENSE_TIERS = frozenset({
    "US_FEDERAL_PD_17USC105",
    "OPEN_LICENSE_STUDY",
    "FACT_EXTRACTION_17USC102B",
    "OWNER_LOCAL_STUDY",
})
ALLOWED_VARIANT_ROLES = frozenset({"primary_exact_variant", "secondary_family_context"})
ALLOWED_SPECIMEN_CONDITIONS = frozenset({
    "operational_active",
    "technical_drawing",
    "museum_intact",
})
FORBIDDEN_SPECIMEN_CONDITIONS = frozenset({"monument_or_stripped"})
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

# Word-boundary regexes catching pole/pillar gate guardians, city-park memorials, and stripped hulks
# without false-triggering on operational phrases like "parked on the ramp".
MONUMENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (label, re.compile(pat, re.IGNORECASE))
    for label, pat in (
        ("monument", r"\bmonument(?:s)?\b"),
        ("memorial", r"\bmemorial(?:s)?\b"),
        ("gate_guardian", r"\bgate\s+guardian\b"),
        ("pedestal", r"\bpedestal(?:s)?\b"),
        ("pillar", r"\bpillar(?:s)?\b"),
        ("plinth", r"\bplinth(?:s)?\b"),
        ("pole_mounted", r"\bpole[-\s]?mounted\b|\bon\s+a\s+(?:pole|pillar|pedestal|pylon|post)\b"),
        ("victory_park", r"\bvictory\s+park\b|\bpark\s+pobedy\b"),
        ("named_park_display", r"\b(?:gudimov|memorial|city|military\s+glory)\s+park\b|(?:\bpark\b.*(?:su-|mig-|f-|tu-|il-|mi-|ah-|uh-))"),
        ("ru_monument", r"памятник|постамент|пьедестал|стела|парк\s+победы|парке\s+победы"),
        ("stripped_hulk", r"\bstripped\b|\bdemilitarized\b|\bpainted[-\s]over\s+canopy\b|\bstand[-\s]in\b|\bdummy\s+housing\b"),
    )
)

MUSEUM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (label, re.compile(pat, re.IGNORECASE))
    for label, pat in (
        ("museum", r"\bmuseum\b|\bmuzeum\b|\bmuseo\b|\bmus[eé]e\b|музе[йяею]"),
        ("preserved", r"\bpreserved\b|\bretired\s+from\s+service\b"),
        ("static_exhibit", r"\bopen[-\s]air\s+exhibit\b|\bexhibit\b|\bair\s+museum\b|\baviation\s+museum\b"),
        ("known_museums", r"\b(?:monino|kbely|gatow|zhulyany|sinsheim|evergreen|newark\s+air|nmusaf|udvar[-\s]hazy|pima|saratov|pruzhany|ko[sš]ice|patriot\s+museum|mai\s+museum|central\s+armed\s+forces\s+museum)\b"),
    )
)

MIN_SHORT_SIDE_PX = 500
MIN_LONG_SIDE_PX = 750
MAX_MUSEUM_INTACT_RATIO = 0.35
MIN_MUSEUM_LIMITS_CHARS = 40
READY_SCORE_THRESHOLD = 8.8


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


def classify_condition_hint(text: str) -> tuple[str, list[str]]:
    """Inspect title/URL/description/categories for monument/stripped or museum indicators."""
    decoded = urllib.parse.unquote(text or "").replace("_", " ")
    mon_hits = [label for label, rx in MONUMENT_PATTERNS if rx.search(decoded)]
    if mon_hits:
        return "monument_warning", mon_hits
    mus_hits = [label for label, rx in MUSEUM_PATTERNS if rx.search(decoded)]
    if mus_hits:
        return "museum_candidate", mus_hits
    return "operational_candidate", []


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
        tier = (
            "US_FEDERAL_PD_17USC105"
            if any(k in combined for k in ("usgov", "usaf", "usn", "usmc", "nasa", "u.s. air force", "u.s. navy", "dod"))
            else "OPEN_LICENSE_STUDY"
        )
        return True, tier
    for pat in COMMONS_OPEN_LICENSE_PATTERNS:
        if re.search(pat, combined):
            return True, "OPEN_LICENSE_STUDY"
    return False, "UNVERIFIED_LICENSE"


def _commons_api_get(params: dict[str, str]) -> dict:
    url = f"https://commons.wikimedia.org/w/api.php?{urllib.parse.urlencode(params)}"
    last_err: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if "error" in data:
                code = str((data.get("error") or {}).get("code") or "api_error")
                if attempt < 3:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise RuntimeError(f"Wikimedia Commons API error `{code}`: {data.get('error')}")
            return data
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429 and attempt < 3:
                wait = int(exc.headers.get("Retry-After") or (8 * (attempt + 1)))
                time.sleep(wait)
                continue
            raise
    raise RuntimeError(f"Wikimedia Commons API failed after retries: {last_err}")


def search_wikimedia_commons(
    query: str,
    limit: int = 25,
    include_monuments: bool = False,
) -> dict:
    """Query Wikimedia Commons API, filtering monuments by default and ranking operational shots first."""
    data = _commons_api_get({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": query,
        "gsrlimit": str(min(max(limit, 1), 50)),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
    })

    pages = (data.get("query") or {}).get("pages") or {}

    # Batch-fetch visible Commons categories separately so `imageinfo` is never truncated by API continuation.
    page_ids = [str(pid) for pid in pages.keys() if str(pid).isdigit()]
    cat_map: dict[str, list[str]] = {}
    if page_ids:
        time.sleep(0.5)
        cat_data = _commons_api_get({
            "action": "query",
            "format": "json",
            "pageids": "|".join(page_ids[:50]),
            "prop": "categories",
            "clshow": "!hidden",
            "cllimit": "500",
        })
        for pid, cpage in ((cat_data.get("query") or {}).get("pages") or {}).items():
            cat_map[str(pid)] = [
                str(c.get("title") or "").replace("Category:", "")
                for c in (cpage.get("categories") or [])
            ]

    out: list[dict] = []
    monuments_filtered = 0
    for pid, page in pages.items():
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
        cats = cat_map.get(str(pid), [])
        ok, tier = is_open_commons_license(lic_short, lic_url, usage)
        if not ok:
            continue
        hint, signals = classify_condition_hint(f"{page.get('title', '')} {desc} {' '.join(cats)}")
        if hint == "monument_warning" and not include_monuments:
            monuments_filtered += 1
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
            "condition_hint": hint,
            "condition_signals": signals,
        })

    rank = {"operational_candidate": 0, "museum_candidate": 1, "monument_warning": 2}
    out.sort(key=lambda x: (rank.get(x["condition_hint"], 9), -(x["width"] * x["height"])))
    return {
        "query": query,
        "count": len(out),
        "monuments_filtered": monuments_filtered,
        "results": out,
    }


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


def _validate_specimen_condition(idx: int, angle: str, vw: dict) -> str:
    cond = str(vw.get("specimen_condition") or "").strip()
    if cond in FORBIDDEN_SPECIMEN_CONDITIONS:
        raise ValueError(
            f"View #{idx} (`{angle}`) declared forbidden specimen_condition `{cond}`. "
            "Outdoor pillar/pole/pedestal gate guardians, city-park memorials, and stripped displays are banned."
        )
    if cond not in ALLOWED_SPECIMEN_CONDITIONS:
        raise ValueError(
            f"View #{idx} (`{angle}`) requires a valid `specimen_condition` "
            f"(allowed: {sorted(ALLOWED_SPECIMEN_CONDITIONS)}; got `{cond}`)."
        )

    hay = " ".join([
        str(vw.get("source_url") or ""),
        str(vw.get("description_url") or ""),
        str(vw.get("caption") or ""),
    ])
    hint, signals = classify_condition_hint(hay)
    if hint == "monument_warning":
        raise ValueError(
            f"Specimen anti-monument firewall blocked view #{idx} (`{angle}`) matching monument/stripped "
            f"signals {signals}. Replace with an operational flight-line or verified intact-museum view."
        )
    if cond == "operational_active" and hint == "museum_candidate":
        raise ValueError(
            f"View #{idx} (`{angle}`) is tagged `operational_active` but matches museum/static signals "
            f"{signals}. Tag as `museum_intact` (secondary) or replace with an active flight-line photo."
        )
    if cond == "museum_intact":
        limits_txt = str(vw.get("limits") or "").strip()
        if len(limits_txt) < MIN_MUSEUM_LIMITS_CHARS:
            raise ValueError(
                f"View #{idx} (`{angle}`) is `museum_intact` and requires >= {MIN_MUSEUM_LIMITS_CHARS} chars "
                "in `limits` documenting verified intact geometry and museum caveats (FOD plugs/repaints/oleos)."
            )
    return cond


def _format_sources_table(rows: list[dict]) -> list[str]:
    lines = [
        "| ID | File | Angle | Condition | Role | License Tier | License & Attribution | Features & Limits |",
        "| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for pv in rows:
        lic_txt = f"{pv['license_label']} ({pv['author']})"
        if pv["description_url"] or pv["source_url"].startswith("http"):
            link = pv["description_url"] or pv["source_url"]
            lic_txt = f"[{lic_txt}]({link})"
        lines.append(
            f"| {pv['view_id']} | `{pv['rel_path']}` ({pv['width_px']}×{pv['height_px']}) | `{pv['angle']}` | "
            f"`{pv['specimen_condition']}` | `{pv['variant_role']}` | `{pv['license_tier']}` | {lic_txt} | "
            f"{pv['caption']} *(Limits: {pv['limits']})* |"
        )
    return lines


def build_pack(spec_path: Path, explicit_repo: Path | None) -> dict:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = sanitize_slug(spec["slug"])
    pack_name = f"{slug}_exterior" if not slug.endswith("_exterior") else slug
    repo_root, visual_root = resolve_visual_refs_root(explicit_repo)
    pack_dir = visual_root / "owner_study" / pack_name
    views_dir = pack_dir / "views"
    staging_dir = pack_dir / "_views_staging"
    docs_dir = pack_dir / "documents"
    pack_dir.mkdir(parents=True, exist_ok=True)
    assert_gitignored(repo_root, pack_dir)

    target_airframe = str(spec["target_airframe"]).strip()
    target_variant = str(spec["target_variant"]).strip()
    era = str(spec.get("era", "1986")).strip()
    reference_standard = str(spec.get("reference_standard") or "hero_reference").strip()
    legacy_tier = str(spec.get("quality_tier") or "").strip()

    views_spec = list(spec.get("views") or [])
    if not views_spec:
        raise ValueError("Intake spec must include at least one verified entry under `views`.")

    # Validate metadata & anti-monument firewall BEFORE downloading any bytes
    validated_conditions: list[str] = []
    for idx, vw in enumerate(views_spec, 1):
        tier = str(vw.get("license_tier") or "").strip()
        if tier not in ALLOWED_LICENSE_TIERS:
            raise ValueError(f"View #{idx} has invalid license_tier `{tier}` (allowed: {sorted(ALLOWED_LICENSE_TIERS)})")
        role = str(vw.get("variant_role") or "primary_exact_variant").strip()
        if role not in ALLOWED_VARIANT_ROLES:
            raise ValueError(f"View #{idx} has invalid variant_role `{role}`")
        angle = sanitize_slug(str(vw.get("angle") or f"view_{idx:02d}"))
        license_label = str(vw.get("license_label") or "").strip()
        caption = str(vw.get("caption") or "").strip()
        if not license_label or not caption:
            raise ValueError(f"View #{idx} (`{angle}`) requires non-empty `license_label` and `caption`.")
        source_url = str(vw.get("source_url") or "").strip()
        local_path_raw = str(vw.get("local_path") or "").strip()
        if bool(source_url) == bool(local_path_raw):
            raise ValueError(f"View #{idx} (`{angle}`) must set exactly one of `source_url` or `local_path`.")
        if source_url:
            check_url_clean_room(source_url)
        validated_conditions.append(_validate_specimen_condition(idx, angle, vw))

    # Stage downloads into a clean temporary directory so failed builds never corrupt views/
    # and clean rebuilds never leave stale orphan files behind.
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    provenance_views: list[dict] = []
    seen_hashes: set[str] = set()
    try:
        for idx, (vw, cond) in enumerate(zip(views_spec, validated_conditions), 1):
            tier = str(vw.get("license_tier") or "").strip()
            role = str(vw.get("variant_role") or "primary_exact_variant").strip()
            angle = sanitize_slug(str(vw.get("angle") or f"view_{idx:02d}"))
            license_label = str(vw.get("license_label") or "").strip()
            author = str(vw.get("author") or "").strip()
            caption = str(vw.get("caption") or "").strip()
            source_url = str(vw.get("source_url") or "").strip()
            local_path_raw = str(vw.get("local_path") or "").strip()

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
                out_path = staging_dir / out_name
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
                raise ValueError(f"Duplicate identical image bytes detected on view #{idx} (`{out_name}`).")
            seen_hashes.add(digest)

            provenance_views.append({
                "view_id": f"{idx:02d}",
                "rel_path": f"views/{out_name}",
                "angle": angle,
                "specimen_condition": cond,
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

        # Promote clean staged views atomically (zero orphan leftovers on rebuild)
        if views_dir.exists():
            shutil.rmtree(views_dir)
        staging_dir.rename(views_dir)
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise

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
        "schema_version = 2",
        f"pack_id = {_toml_val(pack_name)}",
        f"target_airframe = {_toml_val(target_airframe)}",
        f"target_variant = {_toml_val(target_variant)}",
        f"era = {_toml_val(era)}",
        f"reference_standard = {_toml_val(reference_standard)}",
        'specimen_policy = "operational_primary_zero_monuments"',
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

    # Write SOURCES.md provenance register split into Primary Operational/Engineering vs Secondary Intact-Museum
    primary_rows = [pv for pv in provenance_views if pv["specimen_condition"] in ("operational_active", "technical_drawing")]
    museum_rows = [pv for pv in provenance_views if pv["specimen_condition"] == "museum_intact"]

    md = [
        f"# {target_airframe} ({target_variant}) — Clean-Room Exterior Study Register",
        "",
        f"- **Pack directory (`.gitignore`d)**: `reference_docs/visual_refs/owner_study/{pack_name}/`",
        f"- **Era / Reference standard**: `{era}` · `{reference_standard}` *(downstream modeling tier — hero vs. fleet — is chosen in Codex)*",
        f"- **Specimen policy**: Operational-primary (`{len(primary_rows)}/{len(provenance_views)}` operational/engineering, `{len(museum_rows)}/{len(provenance_views)}` secondary intact-museum, `0` pole/park monuments or stripped displays).",
        "- **Clean-room rule**: All files below are strictly for visual/dimensional study. Never bake reference photo pixels, manual artwork, or external geometry into `.glb`, `.ktx2`, or `review_packet.html` (`finish_task.py` enforces SHA-256 + dHash checks across `owner_study/`).",
        "",
        "## Primary Operational & Engineering Views",
        "",
        *(_format_sources_table(primary_rows) if primary_rows else ["*(None — pack requires operational_active views)*"]),
    ]
    if museum_rows:
        md.extend([
            "",
            "## Secondary Intact-Museum Supplemental Views",
            "",
            "> **Secondary Usage Rule:** Intact wheeled museum close-ups strictly supplement ramp-inaccessible geometry (wheel wells, cannon troughs, internal ducts, bare pylons). Always cross-check glazing, optical sensors, antennas, nozzles, oleo compression, and surface finish against the **Primary Operational** views above — never copy museum repaints, FOD blanks, or display stands.",
            "",
            *_format_sources_table(museum_rows),
        ])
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
        "schema_version": 2,
        "pack_id": pack_name,
        "slug": slug,
        "target_airframe": target_airframe,
        "target_variant": target_variant,
        "era": era,
        "reference_standard": reference_standard,
        "specimen_policy": "operational_primary_zero_monuments",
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
        "operational_and_drawing_views": len(primary_rows),
        "museum_intact_views": len(museum_rows),
        "document_count": len(provenance_docs),
        "files": ["PROVENANCE.json", "SPEC_SHEET.toml", "SOURCES.md"],
    }


def verify_pack(pack_dir: Path, explicit_repo: Path | None) -> dict:
    pack_dir = pack_dir.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    if explicit_repo is not None:
        assert_gitignored(explicit_repo, pack_dir)
    for req_f in ("PROVENANCE.json", "SPEC_SHEET.toml", "SOURCES.md"):
        if not (pack_dir / req_f).is_file():
            errors.append(f"Missing required file `{req_f}` in {pack_dir}")
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings}

    prov = json.loads((pack_dir / "PROVENANCE.json").read_text(encoding="utf-8"))
    schema_v = int(prov.get("schema_version") or 1)
    views = prov.get("views") or []
    if not views:
        errors.append("PROVENANCE.json declares zero views")
    primary_cnt = 0
    for vw in views:
        if vw.get("license_tier") not in ALLOWED_LICENSE_TIERS:
            errors.append(f"Invalid license_tier on {vw.get('rel_path')}")
        if vw.get("variant_role") == "primary_exact_variant":
            primary_cnt += 1
        cond = str(vw.get("specimen_condition") or "").strip()
        if cond in FORBIDDEN_SPECIMEN_CONDITIONS:
            errors.append(f"Forbidden specimen_condition `{cond}` on {vw.get('rel_path')}")
        elif cond:
            if cond not in ALLOWED_SPECIMEN_CONDITIONS:
                errors.append(f"Invalid specimen_condition `{cond}` on {vw.get('rel_path')}")
            hay = f"{vw.get('source_url', '')} {vw.get('description_url', '')} {vw.get('caption', '')}"
            hint, signals = classify_condition_hint(hay)
            if hint == "monument_warning":
                errors.append(f"Monument/stripped signal {signals} detected on {vw.get('rel_path')}")
        elif schema_v >= 2:
            errors.append(f"Missing required specimen_condition on schema v2 view {vw.get('rel_path')}")
        else:
            warnings.append(f"Legacy schema v1 view missing specimen_condition: {vw.get('rel_path')}")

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
        "schema_version": schema_v,
        "view_count": len(views),
        "primary_variant_views": primary_cnt,
        "errors": errors,
        "warnings": warnings,
    }


ANGLE_BUCKETS: dict[str, tuple[str, ...]] = {
    "ortho_3view": ("ortho", "3view", "3_view", "drawing", "blueprint", "general arrangement"),
    "profile_port": ("profile_port", "port_profile", "port broadside", "port side", "port profile", "inflight_afterburner", "port_panels", "operational_port"),
    "profile_starboard": ("profile_starboard", "starboard_profile", "starboard broadside", "starboard side", "starboard profile", "starboard_taxi", "inflight_swept"),
    "front_nose_intake": ("front", "nose", "intake", "radome", "pitot", "chin"),
    "canopy_spine": ("canopy", "spine", "windscreen", "cockpit", "greenhouse"),
    "top_planform": ("top_planform", "dorsal planform", "top view", "dorsal top", "dorsal_top", "dorsal top-oblique"),
    "belly_weapons": ("belly", "underside", "ventral", "cannon", "gun", "gsh", "pylon", "ordnance", "stores"),
    "gear_wells": ("gear", "wheel", "strut", "undercarriage", "skid"),
    "tail_nozzle": ("tail", "nozzle", "exhaust", "afterburner", "fin", "stabilator", "tail_rotor", "rear_elev", "rear3q"),
}

CORE_OPERATIONAL_GROUPS: dict[str, tuple[str, ...]] = {
    "profile_port": ("profile_port",),
    "profile_starboard": ("profile_starboard",),
    "front_nose_intake": ("front_nose_intake",),
    "tail_nozzle": ("tail_nozzle",),
    "planform_top_or_belly": ("top_planform", "belly_weapons"),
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


def _infer_view_condition(v: dict) -> tuple[str, bool]:
    """Return (specimen_condition, is_legacy_inferred)."""
    explicit = str(v.get("specimen_condition") or "").strip()
    if explicit in ALLOWED_SPECIMEN_CONDITIONS or explicit in FORBIDDEN_SPECIMEN_CONDITIONS:
        return explicit, False
    ang = str(v.get("angle") or "").lower()
    cap = str(v.get("caption") or "").lower()
    if any(tok in ang for tok in ("ortho", "3view", "3_view", "drawing")):
        return "technical_drawing", True
    hay = f"{v.get('source_url', '')} {v.get('description_url', '')} {v.get('caption', '')}"
    hint, _ = classify_condition_hint(hay)
    if hint == "monument_warning":
        return "monument_or_stripped", True
    if hint == "museum_candidate":
        return "museum_intact", True
    if v.get("license_tier") == "US_FEDERAL_PD_17USC105" or any(
        tok in ang for tok in ("operational", "inflight", "in_flight", "landing", "afterburner", "taxi", "touchdown")
    ) or any(
        tok in cap for tok in ("in-flight", "in flight", "on runway", "taxiing", "on final approach", "touchdown", "landing rollout")
    ):
        return "operational_active", True
    return "museum_intact", True


def evaluate_pack(pack_dir: Path, explicit_repo: Path | None) -> dict:
    """Compute a deterministic operational-primary quality scorecard (/10.0) directly from disk artifacts."""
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

    # Classify specimen conditions and map views into angle buckets
    covered_buckets: dict[str, list[str]] = {k: [] for k in ANGLE_BUCKETS}
    operational_buckets: dict[str, list[str]] = {k: [] for k in ANGLE_BUCKETS}
    cond_counts = {
        "operational_active": 0,
        "technical_drawing": 0,
        "museum_intact": 0,
        "monument_or_stripped": 0,
    }
    legacy_untagged_count = 0
    undocumented_museum: list[str] = []
    monument_view_ids: list[str] = []
    view_conditions: dict[str, str] = {}

    for v in views:
        vid = str(v.get("view_id") or "")
        cond, inferred = _infer_view_condition(v)
        view_conditions[vid] = cond
        if inferred:
            legacy_untagged_count += 1
        cond_counts[cond] = cond_counts.get(cond, 0) + 1
        if cond == "monument_or_stripped":
            monument_view_ids.append(vid)
        if cond == "museum_intact" and len(str(v.get("limits") or "").strip()) < MIN_MUSEUM_LIMITS_CHARS:
            undocumented_museum.append(vid)

        hay = f"{v.get('angle', '')} {v.get('caption', '')}".lower()
        for bname, keys in ANGLE_BUCKETS.items():
            if any(tok in hay for tok in keys):
                covered_buckets[bname].append(vid)
                if cond == "operational_active":
                    operational_buckets[bname].append(vid)

    # 1. Angle coverage (9 buckets, weight 25%)
    missing_buckets = [k for k, vids in covered_buckets.items() if not vids]
    angle_score = round((len(ANGLE_BUCKETS) - len(missing_buckets)) / float(len(ANGLE_BUCKETS)) * 10.0, 2)

    # 2. Specimen authenticity (operational-primary + zero monuments, weight 25%)
    total_n = len(views)
    op_n = cond_counts["operational_active"]
    draw_n = cond_counts["technical_drawing"]
    mus_n = cond_counts["museum_intact"]
    mon_n = cond_counts["monument_or_stripped"]
    op_eng_ratio = ((op_n + draw_n) / float(total_n)) if total_n else 0.0
    museum_ratio = (mus_n / float(total_n)) if total_n else 0.0

    museum_only_core_buckets: list[str] = []
    for grp_name, bucket_names in CORE_OPERATIONAL_GROUPS.items():
        if not any(operational_buckets[b] for b in bucket_names):
            museum_only_core_buckets.append(grp_name)

    if total_n == 0 or mon_n > 0:
        specimen_score = 0.0
    else:
        share_pts = min(op_eng_ratio / 0.70, 1.0) * 6.0
        core_op_pts = ((len(CORE_OPERATIONAL_GROUPS) - len(museum_only_core_buckets)) / float(len(CORE_OPERATIONAL_GROUPS))) * 4.0
        specimen_score = round(max(0.0, share_pts + core_op_pts - 1.5 * len(undocumented_museum)), 2)

    # 3. Variant purity (weight 15%)
    primary_n = sum(1 for v in views if v.get("variant_role") == "primary_exact_variant")
    secondary_views = [v for v in views if v.get("variant_role") != "primary_exact_variant"]
    undocumented_secondary = [
        v.get("view_id") for v in secondary_views
        if len(str(v.get("limits") or "").strip()) < MIN_MUSEUM_LIMITS_CHARS
    ]
    primary_ratio = (primary_n / float(total_n)) if total_n else 0.0
    purity_score = 0.0 if total_n == 0 else round(max(0.0, primary_ratio * 10.0 - 1.5 * len(undocumented_secondary)), 2)

    # 4. Resolution & sharpness (weight 15% — calibrated not to reward 6000px monuments over archival operational scans)
    long_sides: list[int] = []
    short_sides: list[int] = []
    edge_scores: list[tuple[str, str, str, int, int, float]] = []
    hi_res_ok_cnt = 0
    color_views = 0

    for v in views:
        vid = str(v.get("view_id") or "")
        cond = view_conditions[vid]
        fp = pack_dir / str(v.get("rel_path") or "")
        if not fp.is_file():
            continue
        with Image.open(fp) as im:
            w, h = im.size
            long_px = max(w, h)
            short_px = min(w, h)
            long_sides.append(long_px)
            short_sides.append(short_px)
            req_hi = 1400 if cond == "operational_active" else 2000
            if long_px >= req_hi:
                hi_res_ok_cnt += 1

            g = im.convert("L")
            g.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            edges = g.filter(ImageFilter.FIND_EDGES)
            epx = list(edges.get_flattened_data()) if hasattr(edges, "get_flattened_data") else list(edges.getdata())
            mean_edge = round(sum(epx) / float(len(epx)), 2)
            edge_scores.append((vid, str(v.get("angle")), cond, w, h, mean_edge))

            rgb = im.convert("RGB")
            rgb.thumbnail((256, 256), Image.Resampling.BILINEAR)
            rpx = list(rgb.get_flattened_data()) if hasattr(rgb, "get_flattened_data") else list(rgb.getdata())
            sat = sum((max(r, gr, b) - min(r, gr, b)) / 255.0 for r, gr, b in rpx) / float(len(rpx))
            if sat >= 0.03:
                color_views += 1

    if long_sides:
        sorted_long = sorted(long_sides)
        median_long = sorted_long[len(sorted_long) // 2]
        med_pts = min(max((median_long - 1000.0) / 1000.0, 0.0), 1.0) * 4.0
        hi_res_ratio = hi_res_ok_cnt / float(len(long_sides))
        short_ok_ratio = sum(1 for x in short_sides if x >= 750) / float(len(short_sides))
        sharp_ratio = sum(1 for e in edge_scores if e[5] >= 6.0) / float(len(edge_scores))
        res_sharp_score = round(med_pts + hi_res_ratio * 3.0 + short_ok_ratio * 1.5 + sharp_ratio * 1.5, 2)
    else:
        median_long = 0
        hi_res_ratio = 0.0
        res_sharp_score = 0.0

    # 5. View depth, color & operational diversity (weight 10%)
    depth_pts = min(total_n / 16.0, 1.0) * 5.0
    color_ratio = (color_views / float(total_n)) if total_n else 0.0
    color_pts = min(color_ratio / 0.75, 1.0) * 2.5
    op_div_pts = min(op_n / 10.0, 1.0) * 2.5
    diversity_score = round(depth_pts + color_pts + op_div_pts, 2)

    # 6. Spec-sheet completeness (weight 10%)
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
        (angle_score * 0.25)
        + (specimen_score * 0.25)
        + (purity_score * 0.15)
        + (res_sharp_score * 0.15)
        + (diversity_score * 0.10)
        + (spec_score * 0.10),
        2,
    )
    if not integrity_ok:
        weighted_overall = 0.0

    low_res_views = [
        {"view_id": e[0], "angle": e[1], "specimen_condition": e[2], "width_px": e[3], "height_px": e[4], "edge_energy": e[5]}
        for e in sorted(edge_scores, key=lambda x: max(x[3], x[4]))
        if max(e[3], e[4]) < (1400 if e[2] == "operational_active" else 2000) or e[5] < 6.0
    ]

    ready_met = (
        integrity_ok
        and weighted_overall >= READY_SCORE_THRESHOLD
        and len(missing_buckets) == 0
        and mon_n == 0
        and museum_ratio <= MAX_MUSEUM_INTACT_RATIO
        and len(museum_only_core_buckets) <= 1
        and legacy_untagged_count == 0
    )

    return {
        "pack_dir": str(pack_dir),
        "integrity_gate": {
            "passed": integrity_ok,
            "verify_errors": ver.get("errors") or [],
            "verify_warnings": ver.get("warnings") or [],
            "orphan_view_files": orphan_files,
        },
        "overall_quantitative_score": weighted_overall,
        "ready_threshold_met": ready_met,
        "policy_thresholds": {
            "min_score": READY_SCORE_THRESHOLD,
            "max_monument_or_stripped": 0,
            "max_museum_intact_ratio": MAX_MUSEUM_INTACT_RATIO,
            "max_museum_only_core_buckets": 1,
        },
        "subscores_out_of_10": {
            "angle_coverage_w25": angle_score,
            "specimen_authenticity_w25": specimen_score,
            "variant_purity_w15": purity_score,
            "resolution_sharpness_w15": res_sharp_score,
            "depth_color_diversity_w10": diversity_score,
            "spec_sheet_completeness_w10": spec_score,
        },
        "metrics": {
            "view_count": total_n,
            "operational_active_count": op_n,
            "technical_drawing_count": draw_n,
            "museum_intact_count": mus_n,
            "monument_or_stripped_count": mon_n,
            "operational_plus_drawing_ratio": round(op_eng_ratio, 3),
            "museum_intact_ratio": round(museum_ratio, 3),
            "primary_exact_variant_count": primary_n,
            "secondary_family_context_count": len(secondary_views),
            "color_view_count": color_views,
            "median_long_side_px": median_long,
            "tier_hi_res_ratio": round(hi_res_ratio, 3),
            "spec_dimension_keys": len(dims),
            "spec_signature_features": len(feats),
            "spec_source_citations": source_cited,
        },
        "gaps": {
            "missing_angle_buckets": missing_buckets,
            "museum_only_core_buckets": museum_only_core_buckets,
            "monument_or_stripped_view_ids": monument_view_ids,
            "undocumented_museum_views": undocumented_museum,
            "legacy_untagged_specimen_views": legacy_untagged_count,
            "missing_spec_groups": missing_spec,
            "undocumented_secondary_views": undocumented_secondary,
            "lower_res_or_soft_views": low_res_views,
        },
        "visual_audit_required": [
            "6-Point Anti-Stripping Check: Confirm ZERO pillar/pole/pedestal mounts, ZERO painted-over/opaque canopies, ZERO welded exhaust/intake/gun plates, and intact pitot/antenna/pylon suites across all views",
            "Confirm air intakes / rotor heads / engine exhausts / sensor apertures are uncovered in operational or verified intact-museum views (not FOD-plugged in every front/rear shot)",
            "Confirm signature movable/variant states are visible on live aircraft where possible (wing sweep detents, folding fins, open airbrakes, open/closed canopy, flaps/slats/drag chutes)",
            "Confirm extremities (pitot booms, wingtips, tail tips) are uncropped and free of watermarks or heavy occlusions",
            "Confirm variant-defining geometry visually on pixels (never trust archive filenames alone) and ensure authentic active-service color patina is present",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean-room operational-primary exterior reference pack searcher & builder.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_search = sub.add_parser("search-commons", help="Search Wikimedia Commons for verified open-license high-res images")
    p_search.add_argument("--query", required=True, help="Search query (e.g. 'MiG-21bis')")
    p_search.add_argument("--limit", type=int, default=25, help="Maximum candidates to inspect")
    p_search.add_argument("--include-monuments", action="store_true", help="Include flagged monument/park candidates for audit only")

    p_build = sub.add_parser("build", help="Download/ingest verified sources into owner_study/<slug>_exterior/")
    p_build.add_argument("--spec", type=Path, required=True, help="Path to intake JSON spec")
    p_build.add_argument("--repo", type=Path, default=None, help="Optional ocs-assets or ocs-local repo root")

    p_ver = sub.add_parser("verify", help="Verify SHA-256, dHash, license tiers, and specimen rules on a study pack")
    p_ver.add_argument("--pack-dir", type=Path, required=True, help="Path to study pack directory")
    p_ver.add_argument("--repo", type=Path, default=None, help="Optional repo root for gitignore check")

    p_eval = sub.add_parser("evaluate", help="Compute deterministic operational-primary quality scorecard (/10.0) on a built study pack")
    p_eval.add_argument("--pack-dir", type=Path, required=True, help="Path to study pack directory")
    p_eval.add_argument("--repo", type=Path, default=None, help="Optional repo root for gitignore check")

    args = parser.parse_args()
    if args.cmd == "search-commons":
        res = search_wikimedia_commons(args.query, limit=args.limit, include_monuments=args.include_monuments)
        print(json.dumps(res, indent=2))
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
