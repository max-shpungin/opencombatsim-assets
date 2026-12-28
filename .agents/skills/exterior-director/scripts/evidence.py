# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Bind the director's decisions to files, including the one scratch preview."""

import base64
from pathlib import PurePosixPath
import json
import struct
import tomllib

import exterior_project as ep

# Exact Gate 1D string from AGENTS.md. Older Blender kits carry a conflicting notice.
ASSET_COPYRIGHT = (
    "Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors "
    "(https://github.com/max-shpungin/opencombatsim-assets). Licensed under Creative Commons "
    "Attribution-ShareAlike 4.0 International (CC BY-SA 4.0, https://creativecommons.org/licenses/"
    "by-sa/4.0/, provided AS-IS without warranties per Section 5)."
)

REFINEMENT_ID = "exterior-refinement"
PREVIEW_INPUTS = {"textures": "source_texture_sha256", "components": "component_input_sha256",
                  "animation_defs": "animation_def_sha256"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def local(root, name):
    require(isinstance(name, str) and name and ":" not in name and "\\" not in name
            and not name.startswith("/") and all(x not in {"", ".", ".."} for x in name.split("/")),
            f"Expected relative POSIX path: {name!r}")
    path = (root / name).resolve()
    require(path.is_relative_to(root) and path != root and path.name != ep.PROJECT_STATE_FILENAME,
            f"Outside evidence scope: {name}")
    return path


def hashes(root, names, *, missing_ok=False):
    require(isinstance(names, (list, dict)), "Supply a list of file names")
    result = {}
    for name in names:
        path = local(root, name)
        if missing_ok and (not path.is_file() or not path.stat().st_size):
            continue
        require(path.is_file() and path.stat().st_size, f"Missing or empty file: {name}")
        result[name] = ep.sha256_file(path)
    return result


def inspect_preview(path, config):
    """Check the self-contained inspection copy, separate from the runtime validation."""
    from PIL import Image
    from io import BytesIO

    data = path.read_bytes()
    require(len(data) >= 28, "Truncated preview")
    magic, version, size, n, kind = struct.unpack_from("<4sIII4s", data)
    require((magic, version, size, kind) == (b"glTF", 2, len(data), b"JSON"), "Invalid preview GLB")
    require(n <= len(data) - 28, "Truncated preview JSON")
    gltf = json.loads(data[20:20+n])
    require(gltf["asset"].get("copyright") == ASSET_COPYRIGHT, "Missing Gate 1D copyright")
    nbin, tag = struct.unpack_from("<I4s", data, 20+n)
    binary = memoryview(data)[28+n:]
    require(tag == b"BIN\0" and len(binary) == nbin and len(gltf["buffers"]) == 1
            and "uri" not in gltf["buffers"][0] and gltf.get("meshes") and gltf.get("textures")
            and gltf.get("images"), "Expected a self-contained textured preview")
    for image in gltf["images"]:
        require("uri" not in image and "bufferView" in image, "External preview image")
        view = gltf["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        require(view["buffer"] == 0 and 0 <= start < start + view["byteLength"] <= nbin,
                "Invalid preview texture range")
        with Image.open(BytesIO(binary[start:start + view["byteLength"]])) as im:
            require(im.format.lower() == config["texture_format"]
                    and max(im.size) <= min(2048, config["max_texture_dim"]), "Preview texture format/size")
            im.verify()
    clips = {a.get("name") for a in gltf.get("animations", []) if a.get("channels") and a.get("samplers")}
    require(clips == set(config["animations"]), "Preview clips differ from plan")


def freeze_preview(task, preview, info, candidates, manifest, sl):
    path = local(task, preview["path"])
    require(path.is_file() and path.name.endswith("_preview.glb"), "Missing preview")
    require(manifest and path.name not in local(task, manifest).read_text(encoding="utf-8"),
            "Preview must stay out of asset_manifest.toml")
    config = preview["export_config"]
    inspect_preview(path, config)
    lod = info["lod0"]
    require(lod in candidates and lod.lower().endswith(".glb"), "Include the source LOD0 in files")
    require(info.get("textures") and (not config["include_animations"] or info.get("animation_defs")),
            "Bind the source textures and any animation definitions")
    for key, field in PREVIEW_INPUTS.items():
        preview[field] = hashes(task, info.get(key, []))
    sl.setdefault("director_meta", {})["preview_lod0"] = lod
    preview.update(freshness_status="fresh", stale_reasons=[], copyright_verified=True,
                   bytes=path.stat().st_size, exported_at=ep.utc_now_iso(),
                   source_lod0_sha256=candidates[lod], preview_sha256=ep.sha256_file(path))
    candidates[preview["path"]] = preview["preview_sha256"]


def _is_renders_path(rel_path):
    return "_renders" in PurePosixPath(rel_path).parts


def check_refinement_views(task, shots, candidates):
    """Check two before/after pairs. The reviewer verifies camera and lighting matches."""
    from PIL import Image

    pairs = shots[:4]
    require(len({candidates[path] for path in pairs}) == 4,
            "Exterior refinement needs two distinct before/after UE capture pairs")
    sizes = []
    for name in pairs:
        with Image.open(local(task, name)) as image:
            require(image.format == "PNG", "Use PNG files for the exterior comparisons")
            sizes.append(image.size)
            image.verify()
    require(sizes[0] == sizes[1] and sizes[2] == sizes[3],
            "Match the resolution within each before/after UE pair")


def exterior_summary(task, doc, sl, coverage, text):
    from exterior_review import check_coverage
    from exterior_preflight import primary

    art = sl["artifacts"]
    shots = art["ue_captures"]
    refinement = sl["slice_id"] == REFINEMENT_ID
    report = check_coverage(
        task, sl["quality_tier"], coverage, shots, art["candidate_sha256"],
        clay=sl["slice_id"] == "pass1-clay-silhouette",
        mig21=doc["slug"] in ("mig21", "mig21bis"),
        before=shots[:4:2] if refinement else (),
        model=primary(task, art["candidate_sha256"], art["manifest"]),
    )
    return text + "\n" + report


def freeze(task, doc, sl, data):
    art = sl["artifacts"]
    files = data["files"]
    shots = data.get("ue_captures", [])
    packet, manifest = data.get("review_packet"), data.get("manifest")
    require(isinstance(files, list) and files and isinstance(shots, list), "Supply candidate files and UE captures")
    require(any(p.lower().endswith(".glb") for p in files), "Missing candidate GLB")
    if sl["slice_kind"] == "finalization":
        require(manifest and packet and shots, "Final handoff needs a manifest, UE captures and locked packet")
    if manifest:
        mdoc = tomllib.loads(local(task, manifest).read_text(encoding="utf-8"))
        mdir = PurePosixPath(manifest).parent
        primary = str(mdir / mdoc["primary_file"])
        require(primary in files, "Missing manifest primary file")
        for lod_entry in mdoc.get("lods", []):
            lod_rel = str(mdir / lod_entry["file"])
            require(lod_rel in files, f"Missing manifest LOD file in candidate files: {lod_rel}")
    if packet:
        path = local(task, packet)
        require(path.stat().st_size <= 20 * 1024**2, "Review packet exceeds 20 MiB")
        html = path.read_text(encoding="utf-8")
        require("<select" not in html.lower(), "Review packet must not use native <select> elements")
        guide = html.partition('class="viewport-help">')[2].partition("</div>")[0]
        require(all(k in guide for k in ("WASD", "Q/E", "C/V", "Z/X", "Shift/Alt"))
                and "stepFreeFly(dt);" in html, "Rebuild with the locked F-5F camera controls")
        if shots:
            embedded = any(
                "data:image/png;base64," + base64.b64encode(local(task, shot).read_bytes()).decode("ascii") in html
                for shot in shots
            )
            require(embedded, "Rebuild the locked packet with one of this candidate's submitted UE captures")
    names = files + shots + [x for x in (packet, manifest) if x]
    require(not any(x.startswith("_renders/preview/") for x in names), "Declare scratch preview separately")
    if sl["slice_kind"] == "finalization":
        require(not any(_is_renders_path(x) for x in names),
                "Finalization shipping files, UE captures, manifest and review packet must not reside under _renders/")
    candidates = hashes(task, names)
    if sl["slice_id"] == REFINEMENT_ID:
        check_refinement_views(task, shots, candidates)
    if art["preview_export_id"]:
        preview = next(p for p in doc["preview_exports"] if p["export_id"] == art["preview_export_id"])
        freeze_preview(task, preview, data["preview"], candidates, manifest, sl)
    else:
        require("preview" not in data, "Unplanned preview")
    for other in doc["slices"]:
        if other is not sl and other["status"] == "approved":
            for name, digest in other["artifacts"]["candidate_sha256"].items():
                require(name not in candidates or candidates[name] == digest, "Upstream files must stay frozen")
    # Stop a surfaced exterior before it can consume an independent inspection.
    # The shared validation reads the same frozen evidence again on acceptance.
    if sl["slice_kind"] in ("airframe_pass", "finalization") and sl["slice_id"] != "pass1-clay-silhouette":
        from exterior_preflight import check_preflight, primary as primary_model

        check_preflight(task, primary_model(task, candidates, manifest), sl["quality_tier"], shots, candidates,
                        mig21=doc["slug"] in ("mig21", "mig21bis"),
                        before=shots[:4:2] if sl["slice_id"] == REFINEMENT_ID else (), rerun=True)
    art.update(candidate_sha256=candidates, ue_captures=shots, manifest=manifest,
               review_packet=packet, independent_review_ref=None)


def invalidate(sl, reason):
    sl.update(status="stale", stale_reason=reason)
    for key in ("independent_review", "integration_review", "owner_approval"):
        if sl[key] and sl[key]["status"] in ("passed", "approved", "in_progress"):
            sl[key]["status"] = "stale"


def refresh(task, doc):
    """Read actual bytes. A recorded digest alone cannot establish currency."""
    baseline, external, previews = {}, {}, {}
    for sl in doc["slices"]:
        inputs = sl["input_digests"]
        baseline.update(hashes(task, inputs["baseline"], missing_ok=True))
        external.update(hashes(task, inputs["external_inputs"], missing_ok=True))
        if sl["status"] in ep.PREVIEW_FRESH_SLICE_STATUSES:
            expected = sl["artifacts"]["candidate_sha256"]
            if hashes(task, expected, missing_ok=True) != expected:
                invalidate(sl, "Candidate bytes changed or disappeared")
    for p in doc["preview_exports"]:
        if p["freshness_status"] != "fresh":
            continue
        sl = next(s for s in doc["slices"] if s["slice_id"] == p["slice_id"])
        lod = sl.get("director_meta", {}).get("preview_lod0")
        live = {field: hashes(task, p[field], missing_ok=True) for field in PREVIEW_INPUTS.values()}
        live["preview_sha256"] = hashes(task, [p["path"]], missing_ok=True).get(p["path"])
        if lod:
            live["source_lod0_sha256"] = hashes(task, [lod], missing_ok=True).get(lod)
        previews[p["export_id"]] = live
        if any(p[field] != value for field, value in live.items()):
            invalidate(sl, "Preview or its sources changed")
    doc, _ = ep.propagate_staleness(doc, current_baseline_sha256=baseline,
                                    current_external_sha256=external, current_preview_inputs=previews)
    return doc
