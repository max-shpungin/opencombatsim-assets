#!/usr/bin/env python3
"""Verify opencombatsim-assets clean-room firewall, SPDX headers, Gate 1D CC BY-SA 4.0 GLBs & full Gate 1J visual-ref catalog.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlparse

from production import queue_errors

GATE_1D_TOKENS = (
    "Max Shpungin & OpenCombatSim Contributors",
    "CC BY-SA 4.0",
    "https://creativecommons.org/licenses/by-sa/4.0/",
    "Section 5",
)

ALLOWED_VISUAL_REF_TIERS = {"TIER_1_USGOV_PD", "TIER_2_DEDICATED_OPEN", "TIER_3_OPEN_STUDY_ONLY"}
ALLOWED_VISUAL_REF_AUTHORITIES = {
    "USAF", "USN", "USMC", "USAF_DVIDS", "USN_DVIDS", "USMC_DVIDS", "DOD_DVIDS",
    "NASA", "NMUSAF", "NARA", "DLA_ASSIST", "FAA", "WIKIMEDIA_COMMONS",
}
ALLOWED_VISUAL_REF_HOSTS = {
    "www.dvidshub.net", "dvidshub.net", "d1ldvf68ux039x.cloudfront.net",
    "d34w7g4gy10iej.cloudfront.net", "media.defense.gov", "www.nationalmuseum.af.mil",
    "www.af.mil", "www.navy.mil", "www.marines.mil", "images-api.nasa.gov",
    "images-assets.nasa.gov", "www.nasa.gov", "ntrs.nasa.gov", "upload.wikimedia.org",
    "commons.wikimedia.org", "archive.org", "web.archive.org", "catalog.archives.gov",
    "everyspec.com", "quicksearch.dla.mil",
}
ALLOWED_VIEW_ANGLES = {
    "ortho_front", "ortho_rear", "ortho_left_inboard", "ortho_left_outboard",
    "ortho_right_inboard", "ortho_right_outboard", "ortho_top", "ortho_bottom",
    "oblique_3q_front_left", "oblique_3q_front_right", "oblique_3q_rear_left",
    "oblique_3q_rear_right", "oblique_pilot_eye", "close_macro", "technical_plate",
    "equirect_360_crop",
}
ALLOWED_MODELING_STRATEGIES = {"pure_parametric_mil_std", "hybrid_parametric_loft", "multi_lod_station_loft"}
ALLOWED_INTERACTIVITY_TIERS = {"interactive_bound", "articulated_structural", "static_detail_mandatory"}
ALLOWED_OCS_CONTROL_KINDS = {"momentary", "toggle_2pos", "toggle_3pos", "rotary", "axis_lever", "guard", "indicator_lamp"}
ALLOWED_DISPLAY_MATERIALS = {"OCS_HUD", "OCS_MFD_LEFT", "OCS_MFD_RIGHT", "OCS_MFD_CENTER", "OCS_DED", "OCS_RWR",
                             "OCS_EICAS", "OCS_RADAR_SCOPE", "OCS_RADAR_REPEATER"}
ALLOWED_REFERENCE_ROLES = {"primary_exact_variant", "secondary_family_context"}

VALID_TIERS = {
    "hero_cockpit", "hero_airframe", "fleet_airframe", "fleet_rotorcraft", "fleet_ground",
    "sam_iads", "structure_military", "structure_civilian_kit", "ordnance_prop",
    "crew_infantry", "foliage_prop", "silhouette_proxy", "ue5_scenery_slice",
    "ue5_vr_shootout", "ue5_runtime_gltf", "ue5_inspection",
}

FORBIDDEN_TRACKED_RE = re.compile(r"^(reference_docs/|reference_repos/|.*\.(?:uasset|umap|blend1)$|.*/_renders/)")
SLUG_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REF_LEAK_RE = re.compile(r"(?:reference_docs/|reference_repos/|_text_index/|_rendered_pages/)", re.I)


def _norm_crop_box(crop_norm):
    if isinstance(crop_norm, list) and len(crop_norm) == 4:
        u0, v0, u1, v1 = [float(x) for x in crop_norm]
        return (max(0.0, min(1.0, u0)), max(0.0, min(1.0, v0)), max(0.0, min(1.0, u1)), max(0.0, min(1.0, v1)))
    return (0.0, 0.0, 1.0, 1.0)


def _crop_iou_and_area_ratio(a, b):
    aa = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    ab = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    inter = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = aa + ab - inter
    iou = (inter / union) if union > 1e-9 else 0.0
    hi, lo = max(aa, ab), min(aa, ab)
    return iou, ((lo / hi) if hi > 1e-9 else 1.0)


def main() -> int:
    repo = Path(__file__).resolve().parent.parent.parent
    blender_dir = str((repo / "tools" / "blender").resolve())
    if blender_dir not in sys.path:
        sys.path.insert(0, blender_dir)
    from ocs_mil_std.controls import VALID_OCS_SOUND_PROFILES as ALLOWED_OCS_SOUND_PROFILES

    errors: list[str] = []

    # 1. Tracked-file firewall
    tracked = subprocess.check_output(["git", "ls-files"], cwd=repo).decode("utf-8", "replace").splitlines()
    for p in tracked:
        if FORBIDDEN_TRACKED_RE.search(p.replace("\\", "/")):
            errors.append(f"[Firewall] Forbidden tracked file: {p}")

    # 2. Root licenses & SPDX checks on shared scripts
    lic = repo / "LICENSE"
    if not lic.is_file() or "CC BY-SA 4.0" not in lic.read_text(encoding="utf-8", errors="ignore"):
        errors.append("[License] LICENSE missing CC BY-SA 4.0")
    lic_code = repo / "LICENSE-CODE"
    if not lic_code.is_file():
        errors.append("[License] Missing LICENSE-CODE")
    else:
        lc_txt = lic_code.read_text(encoding="utf-8", errors="ignore")
        for tok in ("LGPL-3.0-only", "GNU GENERAL PUBLIC LICENSE", "MIT OR Apache-2.0"):
            if tok not in lc_txt:
                errors.append(f"[License] LICENSE-CODE missing `{tok}`")

    for tool_root in (repo / "tools/proto", repo / "tools/asset_review", repo / ".agents/skills"):
        if tool_root.is_dir():
            for sp in sorted(tool_root.rglob("*.py")):
                hdr = "\n".join(sp.read_text(encoding="utf-8", errors="ignore").splitlines()[:15])
                if "SPDX-License-Identifier: LGPL-3.0-only" not in hdr or "Max Shpungin & OpenCombatSim Contributors" not in hdr:
                    errors.append(f"[License] {sp.relative_to(repo)} missing SPDX LGPL-3.0-only contributor header")

    # 3. Every tracked .glb passes Gate 1D CC BY-SA 4.0
    glb_count = 0
    for glb_p in sorted(repo.rglob("*.glb")):
        if ".git" in glb_p.parts or "reference_docs" in glb_p.parts or "_renders" in glb_p.parts:
            continue
        glb_count += 1
        raw = glb_p.read_bytes()
        if len(raw) < 20:
            errors.append(f"[Gate 1D] Truncated GLB: {glb_p.relative_to(repo)}")
            continue
        magic, ver, _tot, clen, ctype = struct.unpack("<4sIIII", raw[:20])
        if magic != b"glTF" or ver != 2 or ctype != 0x4E4F534A or 20 + clen > len(raw):
            errors.append(f"[Gate 1D] Invalid GLB JSON chunk: {glb_p.relative_to(repo)}")
            continue
        doc = json.loads(raw[20 : 20 + clen].decode("utf-8"))
        cp = str((doc.get("asset") or {}).get("copyright") or "")
        for tok in GATE_1D_TOKENS:
            if tok not in cp:
                errors.append(f"[Gate 1D] {glb_p.relative_to(repo)} copyright missing `{tok}`")

    # 4. Full Gate 1J Visual-Reference Catalog & Spec-Sheet Schema
    vis_cat_p = repo / "tools/proto/visual_refs_catalog.toml"
    seen_sources: set[str] = set()
    sources_by_id: dict[str, dict] = {}
    referenced_sources: set[str] = set()
    seen_packs: set[str] = set()
    pack_controls: dict[str, set[str]] = {}
    if not vis_cat_p.is_file():
        errors.append("[Gate 1J] Missing tools/proto/visual_refs_catalog.toml")
    else:
        cat = tomllib.loads(vis_cat_p.read_text(encoding="utf-8"))
        if cat.get("schema_version") != 1:
            errors.append("[Gate 1J] visual_refs_catalog.toml expected schema_version = 1")
        for src in cat.get("sources") or []:
            sid = src.get("source_id", "")
            if not isinstance(sid, str) or not SLUG_ID_RE.match(sid) or sid in seen_sources:
                errors.append(f"[Gate 1J] invalid or duplicate source_id `{sid}`")
                continue
            seen_sources.add(sid)
            sources_by_id[sid] = src
            if src.get("reference_role", "primary_exact_variant") not in ALLOWED_REFERENCE_ROLES:
                errors.append(f"[Gate 1J] source `{sid}` invalid reference_role")
            if src.get("license_tier", "") not in ALLOWED_VISUAL_REF_TIERS:
                errors.append(f"[Gate 1J] source `{sid}` invalid license_tier")
            if src.get("authority", "") not in ALLOWED_VISUAL_REF_AUTHORITIES:
                errors.append(f"[Gate 1J] source `{sid}` invalid authority")
            if src.get("allow_texture_baking") is not False:
                errors.append(f"[Gate 1J] source `{sid}` must set allow_texture_baking = false")
            dest_rel = src.get("dest_rel", "")
            if not isinstance(dest_rel, str) or not dest_rel.startswith(("airframes/", "mil_std_hardware/")) or ".." in dest_rel.split("/"):
                errors.append(f"[Gate 1J] source `{sid}` invalid dest_rel `{dest_rel}`")
            if src.get("view_angle") not in ALLOWED_VIEW_ANGLES:
                errors.append(f"[Gate 1J] source `{sid}` invalid view_angle")
            if not isinstance(src.get("exact_variant"), str) or not src["exact_variant"].strip():
                errors.append(f"[Gate 1J] source `{sid}` missing exact_variant")
            if not isinstance(src.get("usable_zones"), list) or not src["usable_zones"]:
                errors.append(f"[Gate 1J] source `{sid}` missing usable_zones")
            pdf_ext = src.get("local_pdf_extract")
            urls = src.get("urls")
            if isinstance(pdf_ext, dict):
                if pdf_ext.get("category") not in ("papers", "real_manuals") or not str(pdf_ext.get("pdf_filename", "")).endswith(".pdf"):
                    errors.append(f"[Gate 1J] source `{sid}` invalid local_pdf_extract category/pdf_filename")
                if not isinstance(pdf_ext.get("page"), int) or pdf_ext["page"] < 1 or not isinstance(pdf_ext.get("dpi"), int) or not (150 <= pdf_ext["dpi"] <= 600):
                    errors.append(f"[Gate 1J] source `{sid}` invalid local_pdf_extract page/dpi")
            elif isinstance(urls, list) and urls:
                if not SHA256_RE.match(str(src.get("sha256", ""))):
                    errors.append(f"[Gate 1J] remote source `{sid}` missing 64-hex sha256")
                for u in urls:
                    pu = urlparse(u if isinstance(u, str) else "")
                    if pu.scheme != "https" or pu.netloc.lower() not in ALLOWED_VISUAL_REF_HOSTS:
                        errors.append(f"[Gate 1J] remote source `{sid}` URL `{u}` outside allowlist")
            else:
                errors.append(f"[Gate 1J] source `{sid}` must define local_pdf_extract or urls")

        for pack in cat.get("packs") or []:
            pid = pack.get("pack_id", "")
            if not isinstance(pid, str) or not SLUG_ID_RE.match(pid) or pid in seen_packs:
                errors.append(f"[Gate 1J] invalid or duplicate pack_id `{pid}`")
                continue
            seen_packs.add(pid)
            views = pack.get("views") or []
            if not isinstance(views, list) or not views:
                errors.append(f"[Gate 1J] pack `{pid}` must declare non-empty views")
            declared_views: set[str] = set()
            view_roles: dict[str, str] = {}
            views_by_src: dict[str, list] = {}
            primary_count = 0
            for vw in views:
                vrel, fsrc = vw.get("out_rel", ""), vw.get("from_source_id", "")
                if not isinstance(vrel, str) or not vrel.startswith("views/") or ".." in vrel:
                    errors.append(f"[Gate 1J] pack `{pid}` invalid view out_rel `{vrel}`")
                else:
                    declared_views.add(vrel)
                if fsrc not in seen_sources:
                    errors.append(f"[Gate 1J] pack `{pid}` view `{vrel}` unknown source_id `{fsrc}`")
                else:
                    referenced_sources.add(fsrc)
                v_role = vw.get("reference_role") or sources_by_id.get(fsrc, {}).get("reference_role", "primary_exact_variant")
                if v_role not in ALLOWED_REFERENCE_ROLES:
                    errors.append(f"[Gate 1J] pack `{pid}` view `{vrel}` invalid reference_role")
                view_roles[vrel] = v_role
                if v_role == "primary_exact_variant":
                    primary_count += 1
                views_by_src.setdefault(fsrc, []).append((vrel, _norm_crop_box(vw.get("crop_norm"))))
            if primary_count == 0:
                errors.append(f"[Gate 1J] pack `{pid}` missing primary_exact_variant view")
            for fsrc, entries in views_by_src.items():
                for i in range(len(entries)):
                    for j in range(i + 1, len(entries)):
                        iou, ar = _crop_iou_and_area_ratio(entries[i][1], entries[j][1])
                        if iou > 0.45 and ar >= 0.40:
                            errors.append(f"[Gate 1J] pack `{pid}` redundant crops `{entries[i][0]}` & `{entries[j][0]}` (IoU={iou:.2f})")

            spec_p = repo / "tools/proto/ref_specs" / pid / "SPEC_SHEET.toml"
            inv_p = repo / "tools/proto/ref_specs" / pid / "CONTROL_INVENTORY.md"
            if not spec_p.is_file():
                errors.append(f"[Gate 1J] pack `{pid}` missing SPEC_SHEET.toml")
            else:
                raw_sp = spec_p.read_text(encoding="utf-8")
                if REF_LEAK_RE.search(raw_sp):
                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} leaks reference_docs/ path")
                sp = tomllib.loads(raw_sp)
                if sp.get("schema_version") != 1 or sp.get("pack_id") != pid:
                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} mismatched schema_version or pack_id")
                if sp.get("modeling_strategy") not in ALLOWED_MODELING_STRATEGIES:
                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} invalid modeling_strategy")
                if not isinstance(sp.get("assemblies"), list) or not sp["assemblies"]:
                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} missing assemblies")
                req_disp = sp.get("required_display_materials")
                if req_disp is not None and (not isinstance(req_disp, list) or any(not isinstance(d, str) or (d not in ALLOWED_DISPLAY_MATERIALS and not d.startswith("OCS_MFD_")) for d in req_disp)):
                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} invalid required_display_materials")
                ctrls = sp.get("controls")
                seen_cids: set[str] = set()
                if not isinstance(ctrls, list) or not ctrls:
                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} missing controls")
                else:
                    for c in ctrls:
                        cid = c.get("id", "")
                        if not isinstance(cid, str) or not SLUG_ID_RE.match(cid) or cid in seen_cids:
                            errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} invalid or duplicate control `{cid}`")
                        seen_cids.add(cid)
                        sprof_c = c.get("ocs_sound_profile")
                        if sprof_c is not None and (not isinstance(sprof_c, str) or sprof_c not in ALLOWED_OCS_SOUND_PROFILES):
                            errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` invalid ocs_sound_profile")
                        tier_c = c.get("interactivity_tier")
                        if tier_c not in ALLOWED_INTERACTIVITY_TIERS:
                            errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` invalid interactivity_tier")
                        elif tier_c == "interactive_bound":
                            if c.get("ocs_control_kind") not in ALLOWED_OCS_CONTROL_KINDS:
                                errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` invalid ocs_control_kind")
                            seat_v = c.get("ocs_seat_id")
                            if not isinstance(seat_v, int) or isinstance(seat_v, bool) or seat_v < 0:
                                errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` invalid ocs_seat_id")
                        else:
                            rn1, rns = c.get("required_node_name"), c.get("required_node_names")
                            ok_rn = (isinstance(rn1, str) and bool(rn1.strip())) or (isinstance(rns, list) and len(rns) > 0 and all(isinstance(x, str) and bool(x.strip()) for x in rns))
                            if not ok_rn:
                                errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} {tier_c} control `{cid}` missing required_node_name(s)")
                        ev = c.get("evidence_views")
                        if not isinstance(ev, list) or not ev:
                            errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` missing evidence_views")
                        else:
                            has_prim = False
                            for ev_p in ev:
                                if ev_p not in declared_views:
                                    errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` cites undeclared view `{ev_p}`")
                                elif view_roles.get(ev_p) == "primary_exact_variant":
                                    has_prim = True
                            if not has_prim:
                                errors.append(f"[Gate 1J] {spec_p.relative_to(repo)} control `{cid}` lacks primary_exact_variant evidence view")
                pack_controls[pid] = seen_cids
            if not inv_p.is_file():
                errors.append(f"[Gate 1J] pack `{pid}` missing CONTROL_INVENTORY.md")
            elif REF_LEAK_RE.search(inv_p.read_text(encoding="utf-8")):
                errors.append(f"[Gate 1J] {inv_p.relative_to(repo)} leaks reference_docs/ path")

        for orphan in sorted(seen_sources - referenced_sources):
            errors.append(f"[Gate 1J] orphan source `{orphan}` not referenced by any pack view")

    # 5. Validate root queue.toml
    queue_p = repo / "queue.toml"
    task_count = 0
    if not queue_p.is_file():
        errors.append("[Queue] Missing root queue.toml")
    else:
        raw_q = queue_p.read_text(encoding="utf-8")
        if REF_LEAK_RE.search(raw_q):
            errors.append("[Queue] queue.toml leaks local reference_docs/ path")
        qdoc = tomllib.loads(raw_q)
        errors.extend(queue_errors(qdoc))
        tasks = qdoc.get("tasks") or []
        task_count = len(tasks)
        seen_ids: set[str] = set()
        for t in tasks:
            tid = str(t.get("id", "")).strip()
            if not tid or tid in seen_ids:
                errors.append(f"[Queue] Invalid or duplicate task id `{tid}`")
            seen_ids.add(tid)
            qt = t.get("quality_tier")
            if qt is not None and qt not in VALID_TIERS:
                errors.append(f"[Queue] Task `{tid}` invalid quality_tier `{qt}`")
            for rp in t.get("ref_packs") or []:
                if rp not in seen_packs:
                    errors.append(f"[Queue] Task `{tid}` references unknown ref_pack `{rp}`")
            if t.get("spec_control_ids"):
                union_c: set[str] = set()
                for rp in t.get("ref_packs") or []:
                    union_c.update(pack_controls.get(rp, set()))
                missing = sorted(set(t["spec_control_ids"]) - union_c)
                if missing:
                    errors.append(f"[Queue] Task `{tid}` spec_control_ids absent from ref_packs: {missing}")

    # 6. Dual-frustum harness & Python pipeline smoke checks
    node_test = repo / "prototypes/browser_harness/test_dual_frustum.mjs"
    if node_test.is_file():
        res = subprocess.run(["node", str(node_test)], cwd=repo, capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"[Harness] test_dual_frustum.mjs failed: {(res.stderr or res.stdout).strip()}")

    import py_compile
    for py_root in (repo / "tools/blender", repo / "tools/proto", repo / "tools/asset_review", repo / ".agents/skills"):
        if py_root.is_dir():
            for py_f in sorted(py_root.rglob("*.py")):
                try:
                    py_compile.compile(str(py_f), doraise=True)
                except py_compile.PyCompileError as exc:
                    errors.append(f"[Pipeline] py_compile failed on {py_f.relative_to(repo)}: {exc}")

    rp_script = repo / "tools/asset_review/build_review_packet.py"
    if rp_script.is_file():
        res = subprocess.run([sys.executable, str(rp_script), "--help"], cwd=repo, capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"[Pipeline] build_review_packet.py --help failed: {(res.stderr or res.stdout).strip()}")

    ue_env = repo / "tools/proto/ue5_env.py"
    if ue_env.is_file():
        res = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'tools/proto'); import ue5_env"], cwd=repo, capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"[Pipeline] ue5_env.py import smoke failed: {(res.stderr or res.stdout).strip()}")

    # 7. B08 exterior_project schema & fixtures validation
    b08_schema = repo / "tools/proto/schemas/exterior_project.schema.json"
    b08_fixtures = repo / "tools/proto/schemas/fixtures"
    if b08_schema.is_file():
        try:
            raw_schema = b08_schema.read_text(encoding="utf-8")
            if REF_LEAK_RE.search(raw_schema):
                errors.append("[B08] exterior_project.schema.json leaks local reference_docs/ path")
            sdoc = json.loads(raw_schema)
            if sdoc.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
                errors.append("[B08] exterior_project.schema.json unexpected $schema URI")
        except Exception as exc:
            errors.append(f"[B08] exterior_project.schema.json parse failed: {exc}")
        if b08_fixtures.is_dir():
            from exterior_project import validate_project_document
            for fix_p in sorted(b08_fixtures.glob("*.json")):
                try:
                    raw_fix = fix_p.read_text(encoding="utf-8")
                    if REF_LEAK_RE.search(raw_fix):
                        errors.append(f"[B08] fixture {fix_p.relative_to(repo)} leaks local reference_docs/ path")
                    fdoc = json.loads(raw_fix)
                    ferrs = validate_project_document(fdoc)
                    for fe in ferrs:
                        errors.append(f"[B08] fixture {fix_p.relative_to(repo)}: {fe}")
                except Exception as exc:
                    errors.append(f"[B08] fixture {fix_p.relative_to(repo)} failed: {exc}")

    if errors:
        print(f"OPENCOMBATSIM-ASSETS CHECK FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for e in errors[:50]:
            print(f" - {e}", file=sys.stderr)
        return 1

    print(
        f"OPENCOMBATSIM-ASSETS CHECK PASSED: {glb_count} GLB(s) CC BY-SA 4.0 OK, "
        f"{len(seen_sources)} ref source(s) across {len(seen_packs)} pack(s), "
        f"{task_count} queue task(s), dual-frustum & Python pipeline smoke OK, SPDX headers OK, 0 firewall leaks."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
