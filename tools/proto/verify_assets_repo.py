#!/usr/bin/env python3
"""Verify opencombatsim-assets clean-room firewall, queue.toml schema, Gate 1D CC BY-SA 4.0 GLB notices & visual-ref catalog.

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

GATE_1D_TOKENS = (
    "Max Shpungin & OpenCombatSim Contributors",
    "CC BY-SA 4.0",
    "https://creativecommons.org/licenses/by-sa/4.0/",
    "Section 5",
)

VALID_TIERS = {
    "hero_cockpit",
    "hero_airframe",
    "fleet_airframe",
    "fleet_rotorcraft",
    "fleet_ground",
    "sam_iads",
    "structure_military",
    "structure_civilian_kit",
    "ordnance_prop",
    "crew_infantry",
    "foliage_prop",
    "silhouette_proxy",
    "ue5_scenery_slice",
    "ue5_vr_shootout",
    "ue5_runtime_gltf",
}

FORBIDDEN_TRACKED_RE = re.compile(
    r"^(reference_docs/|reference_repos/|.*\.(?:uasset|umap|blend1)$|.*/_renders/)"
)


def main() -> int:
    repo = Path(__file__).resolve().parent.parent.parent
    errors: list[str] = []

    # 1. Tracked-file firewall
    tracked = subprocess.check_output(["git", "ls-files"], cwd=repo).decode("utf-8", "replace").splitlines()
    for p in tracked:
        if FORBIDDEN_TRACKED_RE.search(p.replace("\\", "/")):
            errors.append(f"[Firewall] Forbidden tracked file: {p}")

    # 2. Root licenses
    lic = repo / "LICENSE"
    if not lic.is_file() or "CC BY-SA 4.0" not in lic.read_text(encoding="utf-8", errors="ignore"):
        errors.append("[License] LICENSE missing CC BY-SA 4.0")
    lic_code = repo / "LICENSE-CODE"
    if not lic_code.is_file() or "LGPL-3.0-only" not in lic_code.read_text(encoding="utf-8", errors="ignore"):
        errors.append("[License] LICENSE-CODE missing LGPL-3.0-only")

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

    # 4. Validate visual_refs_catalog.toml & ref_specs
    vis_cat_p = repo / "tools/proto/visual_refs_catalog.toml"
    seen_packs: set[str] = set()
    pack_controls: dict[str, set[str]] = {}
    if not vis_cat_p.is_file():
        errors.append("[Catalog] Missing tools/proto/visual_refs_catalog.toml")
    else:
        cat = tomllib.loads(vis_cat_p.read_text(encoding="utf-8"))
        if cat.get("schema_version") != 1:
            errors.append("[Catalog] visual_refs_catalog.toml expected schema_version = 1")
        for pack in cat.get("packs") or []:
            pid = pack.get("pack_id", "")
            seen_packs.add(pid)
            spec_p = repo / "tools/proto/ref_specs" / pid / "SPEC_SHEET.toml"
            inv_p = repo / "tools/proto/ref_specs" / pid / "CONTROL_INVENTORY.md"
            if not spec_p.is_file() or not inv_p.is_file():
                errors.append(f"[Catalog] Pack `{pid}` missing SPEC_SHEET.toml or CONTROL_INVENTORY.md")
            else:
                sp = tomllib.loads(spec_p.read_text(encoding="utf-8"))
                pack_controls[pid] = {c.get("id", "") for c in sp.get("controls") or []}

    # 5. Validate root queue.toml
    queue_p = repo / "queue.toml"
    task_count = 0
    if not queue_p.is_file():
        errors.append("[Queue] Missing root queue.toml")
    else:
        raw_q = queue_p.read_text(encoding="utf-8")
        if re.search(r"(?:reference_docs/|reference_repos/|_text_index/|_rendered_pages/)", raw_q, re.I):
            errors.append("[Queue] queue.toml leaks local reference_docs/ path")
        qdoc = tomllib.loads(raw_q)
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

    if errors:
        print(f"OPENCOMBATSIM-ASSETS CHECK FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for e in errors[:50]:
            print(f" - {e}", file=sys.stderr)
        return 1

    print(
        f"OPENCOMBATSIM-ASSETS CHECK PASSED: {glb_count} GLB(s) CC BY-SA 4.0 OK, "
        f"{len(seen_packs)} visual-ref pack(s), {task_count} queue task(s), 0 firewall leaks."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
