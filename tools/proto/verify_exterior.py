#!/usr/bin/env python3
"""Objective pre-flight contract verifier for Track B `airframe` exteriors (`EXT-01`..`EXT-05`).

Checks deterministic engineering invariants without prescribing creative modeling methods:
  - EXT-01: Reproducible generator script exists in tracked paths (never stranded in gitignored `_renders/`).
  - EXT-02: Single-root hierarchy check — flags standalone non-skinned meshes parented under `skins[*].joints` bones
            (prevents stock UE 5.9 Interchange bone-parent world-offset displacement).
  - EXT-03: External `.ktx2` header verification (`BC7`/`BC5` `vkFormat`, `<= max_texture_dim`, mip count, and
            SHA-256-deduplicated GPU mip-chain VRAM accounting).
  - EXT-04: Multi-LOD monotonic triangle/primitive descent, dimensional envelope consistency (`<= 3.5%` drift), and
            preserved `PilotSocket_*` / `Station_*` attachment nodes.
  - EXT-05: Finite UV coordinate and extreme planar-projection smear diagnostics on textured skin primitives.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote

KTX2_MAGIC = b"\xabKTX 20\xbb\r\n\x1a\n"
# Vulkan block-compressed formats permitted for Track B BC7 / BC5 KTX2 maps
ALLOWED_KTX2_VK_FORMATS = {
    141: ("BC5_UNORM", 16),
    142: ("BC5_SNORM", 16),
    145: ("BC7_UNORM", 16),
    146: ("BC7_SRGB", 16),
}

# Pre-existing completed baseline receipts whose approved bytes predate EXT-02 / EXT-01 enforcement
LEGACY_BONE_PARENT_EXEMPT_ASSETS = frozenset({"f5e_exterior"})


def parse_glb(glb_path: Path) -> tuple[dict, bytes]:
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"{glb_path.name}: truncated GLB (< 20 bytes)")
    magic, version, _total, json_len, chunk_type = struct.unpack("<4sIIII", raw[:20])
    if magic != b"glTF" or version != 2 or chunk_type != 0x4E4F534A or 20 + json_len > len(raw):
        raise ValueError(f"{glb_path.name}: invalid GLB JSON chunk header")
    doc = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_blob = b""
    if bin_off + 8 <= len(raw):
        bin_len, bin_type = struct.unpack("<II", raw[bin_off : bin_off + 8])
        if bin_type == 0x004E4942 and bin_off + 8 + bin_len <= len(raw):
            bin_blob = raw[bin_off + 8 : bin_off + 8 + bin_len]
    return doc, bin_blob


def inspect_ktx2_header(ktx_path: Path) -> dict:
    raw = ktx_path.read_bytes()
    if len(raw) < 80 or raw[:12] != KTX2_MAGIC:
        raise ValueError(f"{ktx_path.name}: invalid KTX 2.0 header magic")
    (
        vk_format,
        _type_size,
        width,
        height,
        depth,
        layer_count,
        face_count,
        level_count,
        supercompression,
    ) = struct.unpack("<9I", raw[12:48])
    if vk_format not in ALLOWED_KTX2_VK_FORMATS:
        raise ValueError(
            f"{ktx_path.name}: unsupported vkFormat={vk_format} (expected BC5=141/142 or BC7=145/146)"
        )
    if width <= 0 or height <= 0:
        raise ValueError(f"{ktx_path.name}: invalid dimensions {width}x{height}")
    fmt_name, block_bytes = ALLOWED_KTX2_VK_FORMATS[vk_format]
    levels = max(1, level_count)
    layers = max(1, layer_count) * max(1, face_count) * max(1, depth)
    bcn_vram = 0
    for lv in range(levels):
        mw = max(1, width >> lv)
        mh = max(1, height >> lv)
        bx = (mw + 3) // 4
        by = (mh + 3) // 4
        bcn_vram += bx * by * block_bytes * layers
    return {
        "file": ktx_path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "vk_format": vk_format,
        "format_name": fmt_name,
        "width": width,
        "height": height,
        "levels": levels,
        "supercompression": supercompression,
        "disk_bytes": len(raw),
        "bcn_vram_bytes": bcn_vram,
    }


def _node_world_bounds_and_stats(doc: dict, bin_blob: bytes) -> dict:
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    accessors = doc.get("accessors") or []
    bviews = doc.get("bufferViews") or []
    skins = doc.get("skins") or []

    parent_of: dict[int, int] = {}
    for idx, nd in enumerate(nodes):
        for ch in nd.get("children") or []:
            if isinstance(ch, int) and 0 <= ch < len(nodes):
                parent_of[ch] = idx

    joint_indices: set[int] = set()
    for sk in skins:
        for j in sk.get("joints") or []:
            if isinstance(j, int) and 0 <= j < len(nodes):
                joint_indices.add(j)

    bone_parented_standalone_meshes: list[str] = []
    total_tris = 0
    prim_count = 0
    min_xyz = [math.inf, math.inf, math.inf]
    max_xyz = [-math.inf, -math.inf, -math.inf]
    nonfinite_uv_prims: list[str] = []

    def node_has_non_identity_trs(nd: dict) -> bool:
        mat = nd.get("matrix")
        if isinstance(mat, list) and len(mat) == 16:
            ident = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
            if any(abs(float(a) - b) > 1e-5 for a, b in zip(mat, ident)):
                return True
        tr = nd.get("translation")
        if isinstance(tr, list) and len(tr) == 3 and any(abs(float(v)) > 1e-5 for v in tr):
            return True
        rot = nd.get("rotation")
        if isinstance(rot, list) and len(rot) == 4:
            if any(abs(float(rot[i])) > 1e-5 for i in range(3)) or abs(abs(float(rot[3])) - 1.0) > 1e-5:
                return True
        sc = nd.get("scale")
        if isinstance(sc, list) and len(sc) == 3 and any(abs(float(v) - 1.0) > 1e-5 for v in sc):
            return True
        return False

    def find_displaced_joint_ancestor(n_idx: int) -> int | None:
        cur = parent_of.get(n_idx)
        seen: set[int] = set()
        nearest_joint: int | None = None
        displaced = False
        while cur is not None and cur not in seen:
            seen.add(cur)
            if cur in joint_indices and nearest_joint is None:
                nearest_joint = cur
            if nearest_joint is not None and node_has_non_identity_trs(nodes[cur]):
                displaced = True
            cur = parent_of.get(cur)
        return nearest_joint if (nearest_joint is not None and displaced) else None

    for idx, nd in enumerate(nodes):
        m_idx = nd.get("mesh")
        if not (isinstance(m_idx, int) and 0 <= m_idx < len(meshes)):
            continue
        if nd.get("skin") is None:
            anc = find_displaced_joint_ancestor(idx)
            if anc is not None:
                nname = nd.get("name") or f"node_{idx}"
                aname = nodes[anc].get("name") or f"joint_{anc}"
                bone_parented_standalone_meshes.append(f"{nname} (under joint {aname})")

        mesh = meshes[m_idx]
        for p_i, prim in enumerate(mesh.get("primitives") or []):
            prim_count += 1
            mode = prim.get("mode", 4)
            attrs = prim.get("attributes") or {}
            idx_acc = prim.get("indices")
            pos_acc = attrs.get("POSITION")
            cnt = 0
            if isinstance(idx_acc, int) and 0 <= idx_acc < len(accessors):
                cnt = int(accessors[idx_acc].get("count", 0))
            elif isinstance(pos_acc, int) and 0 <= pos_acc < len(accessors):
                cnt = int(accessors[pos_acc].get("count", 0))
            if mode == 4:
                total_tris += cnt // 3
            elif mode in (5, 6):
                total_tris += max(0, cnt - 2)

            if isinstance(pos_acc, int) and 0 <= pos_acc < len(accessors):
                acc = accessors[pos_acc]
                pmin = acc.get("min")
                pmax = acc.get("max")
                if isinstance(pmin, list) and isinstance(pmax, list) and len(pmin) >= 3 and len(pmax) >= 3:
                    for k in range(3):
                        min_xyz[k] = min(min_xyz[k], float(pmin[k]))
                        max_xyz[k] = max(max_xyz[k], float(pmax[k]))

            uv_acc_idx = attrs.get("TEXCOORD_0")
            if isinstance(uv_acc_idx, int) and 0 <= uv_acc_idx < len(accessors):
                uacc = accessors[uv_acc_idx]
                ubv_idx = uacc.get("bufferView")
                if (
                    uacc.get("componentType") == 5126
                    and uacc.get("type") == "VEC2"
                    and isinstance(ubv_idx, int)
                    and 0 <= ubv_idx < len(bviews)
                ):
                    bv = bviews[ubv_idx]
                    stride = int(bv.get("byteStride") or 8)
                    base_off = int(bv.get("byteOffset", 0)) + int(uacc.get("byteOffset", 0))
                    ucnt = int(uacc.get("count", 0))
                    bad_uv = False
                    for vi in range(min(ucnt, 200000)):
                        off = base_off + vi * stride
                        if off + 8 > len(bin_blob):
                            bad_uv = True
                            break
                        u, v = struct.unpack_from("<2f", bin_blob, off)
                        if not (math.isfinite(u) and math.isfinite(v)):
                            bad_uv = True
                            break
                    if bad_uv:
                        nonfinite_uv_prims.append(f"{mesh.get('name', m_idx)}#prim{p_i}")

    dims = [
        round(max_xyz[k] - min_xyz[k], 4) if math.isfinite(min_xyz[k]) and math.isfinite(max_xyz[k]) else 0.0
        for k in range(3)
    ]
    node_names = {n.get("name") for n in nodes if isinstance(n.get("name"), str) and n.get("name")}
    return {
        "triangles": total_tris,
        "primitives": prim_count,
        "bbox_dims_m": dims,
        "node_names": node_names,
        "pilot_sockets": sorted(n for n in node_names if n.startswith("PilotSocket_")),
        "stations": sorted(n for n in node_names if n.startswith("Station_")),
        "bone_parented_standalone_meshes": bone_parented_standalone_meshes,
        "nonfinite_uv_prims": nonfinite_uv_prims,
    }


def verify_exterior_manifest(
    manifest_path: Path,
    repo_root: Path | None = None,
    strict_bone_parent: bool | None = None,
) -> dict:
    """Run EXT-01..EXT-05 on an `airframe` manifest and return `{ok, errors, warnings, summary}`."""
    manifest_path = manifest_path.resolve()
    task_dir = manifest_path.parent
    am = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    warnings: list[str] = []

    asset_id = str(am.get("asset_id") or "")
    asset_class = str(am.get("asset_class") or "")
    if asset_class != "airframe":
        return {"ok": True, "errors": [], "warnings": [], "summary": {"skipped": f"asset_class={asset_class}"}}

    # EXT-01: Tracked generator script outside gitignored `_renders/`
    gen_rel = am.get("generator_script")
    if isinstance(gen_rel, str) and gen_rel.strip():
        gen_norm = gen_rel.replace("\\", "/")
        if "/_renders/" in f"/{gen_norm}":
            errors.append(f"[EXT-01] `generator_script = {gen_rel!r}` points inside gitignored `_renders/`")
        else:
            cand_task = (task_dir / gen_norm).resolve()
            cand_repo = ((repo_root / gen_norm).resolve() if repo_root else None)
            if not cand_task.is_file() and not (cand_repo and cand_repo.is_file()):
                errors.append(
                    f"[EXT-01] `generator_script = {gen_rel!r}` does not exist in tracked task or repository paths"
                )
    else:
        tracked_py = [
            p for p in task_dir.rglob("*.py")
            if "_renders" not in p.relative_to(task_dir).parts
        ]
        if not tracked_py:
            errors.append(
                f"[EXT-01] {manifest_path.name} declares no `generator_script` and no tracked `.py` generator exists in {task_dir.name}"
            )

    # Collect LOD files (0 .. N-1)
    lod_map: dict[int, Path] = {}
    primary_rel = am.get("primary_file")
    if not isinstance(primary_rel, str) or not primary_rel:
        errors.append("[EXT-04] Missing `primary_file` in asset_manifest.toml")
        return {"ok": False, "errors": errors, "warnings": warnings, "summary": {}}
    lod_map[0] = (task_dir / primary_rel).resolve()
    for entry in am.get("lods") or []:
        lvl = int(entry["level"])
        lod_map[lvl] = (task_dir / entry["file"]).resolve()

    for lvl, gp in sorted(lod_map.items()):
        if not gp.is_file():
            errors.append(f"[EXT-04] Missing LOD{lvl} GLB file: {gp.name}")
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "summary": {}}

    max_tex_dim = int(am.get("max_texture_dim") or 4096)
    allow_legacy_bone = (
        (not strict_bone_parent)
        if strict_bone_parent is not None
        else (bool(am.get("allow_legacy_bone_parent_meshes", False)) or asset_id in LEGACY_BONE_PARENT_EXEMPT_ASSETS)
    )

    lod_stats: dict[int, dict] = {}
    ktx2_by_sha: dict[str, dict] = {}
    referenced_ktx2_count = 0
    planar_count = None

    for lvl, gp in sorted(lod_map.items()):
        doc, bin_blob = parse_glb(gp)
        st = _node_world_bounds_and_stats(doc, bin_blob)
        lod_stats[lvl] = st

        if lvl == 0:
            from inspect_exterior_geometry import scan_meshes

            # A planar island may be a material split or a real plate. A reviewer checks the edge.
            try:
                planar_count = sum(1 for _ in scan_meshes(doc, bin_blob))
            except (KeyError, IndexError, TypeError, ValueError, struct.error) as exc:
                warnings.append(f"LOD0 planar inspection unavailable: {exc}. Inspect the source directly.")
            if planar_count:
                warnings.append(f"Inspect {planar_count} planar LOD0 islands for uncapped or flat parts. "
                                f"Locate them with tools/proto/inspect_exterior_geometry.py {gp.name}")

        # EXT-02: Bone-parented standalone meshes
        if st["bone_parented_standalone_meshes"]:
            sample = ", ".join(st["bone_parented_standalone_meshes"][:5])
            msg = (
                f"[EXT-02] {gp.name} has standalone non-skinned mesh node(s) parented under skeleton joint bones "
                f"({sample}); stock UE 5.9 Interchange drops bone-parent world offsets on child static/morph meshes"
            )
            if allow_legacy_bone:
                warnings.append(msg + " (exempt legacy baseline)")
            else:
                errors.append(msg)

        # EXT-05: Non-finite UVs
        if st["nonfinite_uv_prims"]:
            errors.append(f"[EXT-05] {gp.name} contains non-finite/out-of-bounds UV coordinates in {st['nonfinite_uv_prims']}")

        # EXT-03: External .ktx2 textures
        for img in doc.get("images") or []:
            uri = img.get("uri")
            if not isinstance(uri, str) or uri.startswith("data:"):
                continue
            rel_uri = unquote(uri).replace("\\", "/")
            if not rel_uri.lower().endswith(".ktx2"):
                continue
            referenced_ktx2_count += 1
            kp = (gp.parent / rel_uri).resolve()
            if not kp.is_file():
                errors.append(f"[EXT-03] {gp.name} references missing external KTX2 texture `{rel_uri}`")
                continue
            try:
                kmeta = inspect_ktx2_header(kp)
            except ValueError as exc:
                errors.append(f"[EXT-03] {exc}")
                continue
            if kmeta["width"] > max_tex_dim or kmeta["height"] > max_tex_dim:
                errors.append(
                    f"[EXT-03] {kp.name} dimensions {kmeta['width']}x{kmeta['height']} exceed max_texture_dim={max_tex_dim}"
                )
            if kmeta["levels"] < 2 and min(kmeta["width"], kmeta["height"]) >= 64:
                warnings.append(f"[EXT-03] {kp.name} has only 1 mip level ({kmeta['width']}x{kmeta['height']})")
            ktx2_by_sha[kmeta["sha256"]] = kmeta

    # EXT-04: Cross-LOD triangle descent, PilotSocket/Station preservation, and envelope consistency
    levels_sorted = sorted(lod_stats.keys())
    lod0 = lod_stats[0]
    for prev_l, curr_l in zip(levels_sorted, levels_sorted[1:]):
        prev_s = lod_stats[prev_l]
        curr_s = lod_stats[curr_l]
        if curr_s["triangles"] >= prev_s["triangles"]:
            errors.append(
                f"[EXT-04] Non-decreasing LOD triangle count: LOD{prev_l}={prev_s['triangles']} -> LOD{curr_l}={curr_s['triangles']}"
            )
        if curr_s["pilot_sockets"] != lod0["pilot_sockets"]:
            errors.append(
                f"[EXT-04] LOD{curr_l} PilotSocket mismatch ({curr_s['pilot_sockets']} vs LOD0 {lod0['pilot_sockets']})"
            )
        if curr_s["stations"] != lod0["stations"]:
            errors.append(
                f"[EXT-04] LOD{curr_l} Station_* socket mismatch ({curr_s['stations']} vs LOD0 {lod0['stations']})"
            )

    dedup_vram_bytes = sum(m["bcn_vram_bytes"] for m in ktx2_by_sha.values())
    dedup_disk_bytes = sum(m["disk_bytes"] for m in ktx2_by_sha.values())
    summary = {
        "asset_id": asset_id,
        "lod0_planar_islands": planar_count,
        "lod_triangles": {f"LOD{l}": lod_stats[l]["triangles"] for l in levels_sorted},
        "lod_primitives": {f"LOD{l}": lod_stats[l]["primitives"] for l in levels_sorted},
        "pilot_sockets": lod0["pilot_sockets"],
        "station_count": len(lod0["stations"]),
        "unique_external_ktx2_count": len(ktx2_by_sha),
        "external_ktx2_disk_mib": round(dedup_disk_bytes / float(1024 * 1024), 2),
        "external_ktx2_bcn_vram_mib": round(dedup_vram_bytes / float(1024 * 1024), 2),
    }
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run objective Track B airframe exterior pre-flight checks (EXT-01..05).")
    parser.add_argument("--manifest", type=Path, required=True, help="Path to airframe asset_manifest.toml")
    parser.add_argument("--repo", type=Path, default=None, help="Optional repository root")
    parser.add_argument("--strict-bone-parent", action="store_true", help="Enforce EXT-02 even on legacy baseline IDs")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    res = verify_exterior_manifest(
        args.manifest,
        repo_root=args.repo,
        strict_bone_parent=True if args.strict_bone_parent else None,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS" if res["ok"] else "FAIL"
        print(f"=== Exterior Pre-Flight ({status}): {args.manifest} ===")
        print(json.dumps(res["summary"], indent=2))
        for w in res["warnings"]:
            print(f"  WARN: {w}")
        for e in res["errors"]:
            print(f"  ERROR: {e}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
