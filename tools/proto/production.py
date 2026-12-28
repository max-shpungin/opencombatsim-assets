"""Track B work selection and evidence checks. Humans and reviewers judge the art.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path

PROFILES = {
    "routine": ("Dedicated Astra", "Medium", "Repeat a proven process with an immediate test."),
    "focused": ("Dedicated Astra", "High", "Resolve one bounded design or integration problem."),
    "signature": ("Dedicated Astra", "Extra High", "Resolve defining shapes or high-impact interfaces."),
    "batch": ("Persistent", "High", "Apply an approved kit to a fixed list. Check the master first."),
    "experiment": ("Dedicated Astra", "Extra High", "Establish a reliable test and interpret the results."),
}
LODS = {
    "hero_cockpit": 1, "hero_airframe": 4, "fleet_airframe": 4, "fleet_rotorcraft": 4,
    "fleet_ground": 4, "sam_iads": 4, "structure_military": 4, "structure_civilian_kit": 4,
    "ordnance_prop": 3, "crew_infantry": 4, "foliage_prop": 3, "silhouette_proxy": 2,
}
FIDELITY = ("dimensions", "silhouette", "construction", "completeness", "motion", "materials",
            "texture", "authenticity", "transitions", "presentation")


def branch_for(task: dict) -> str:
    return task.get("branch", "proto/" + task["id"].lower())


def accepted_task_ids(task: dict) -> set[str]:
    """Return casefolded primary slug + optional historical `legacy_id` so prior receipts remain valid."""
    ids = {str(task["id"]).casefold()}
    legacy = task.get("legacy_id")
    if isinstance(legacy, str) and legacy.strip():
        ids.add(legacy.strip().casefold())
    return ids


def matches_task_id(task: dict, query: str) -> bool:
    return query.strip().casefold() in accepted_task_ids(task)


def queue_errors(queue: dict) -> list[str]:
    """Require dependencies to precede their consumers. This also rules out cycles."""
    errors = []
    seen, seen_legacy, branches, dirs = set(), set(), set(), set()
    for task in queue["tasks"]:
        tid = task["id"]
        if tid in seen or tid.casefold() in seen_legacy:
            errors.append(f"{tid}: duplicate task id")
        legacy = task.get("legacy_id")
        if legacy is not None:
            if not isinstance(legacy, str) or not legacy.strip() or legacy.casefold() in seen_legacy or legacy in seen:
                errors.append(f"{tid}: invalid or duplicate legacy_id {legacy!r}")
            else:
                seen_legacy.add(legacy.casefold())
        seen_legacy.add(tid.casefold())
        branch = branch_for(task)
        if branch in branches or not re.fullmatch(r"proto/[a-z0-9-]+", branch):
            errors.append(f"{tid}: duplicate or unsafe branch {branch}")
        if task["dir"] in dirs or not re.fullmatch(r"prototypes/[a-z0-9_]+", task["dir"]):
            errors.append(f"{tid}: duplicate or unsafe task directory")
        for dep in task.get("depends_on_proto", []):
            if dep not in seen:
                errors.append(f"{tid}: missing or out-of-order dependency {dep}")
        seen.add(tid)
        branches.add(branch)
        dirs.add(task["dir"])
        if task.get("status") == "done" and task["phase"] == 0:
            continue
        if task.get("status") == "done":
            errors.append(f"{tid}: production completion requires a receipt")
        if task.get("profile") not in PROFILES:
            errors.append(f"{tid}: unknown session profile")
        for key in ("summary", "signature", "deliverables", "acceptance_criteria", "requires_ue5", "ue5_scope"):
            if not task.get(key):
                errors.append(f"{tid}: missing {key}")
        tier = task["quality_tier"]
        is_asset = tier in LODS
        stage = task.get("stage")
        if stage is not None:
            allowed = {"technical", "candidate"} if is_asset else {"baseline", "audit", "source", "acceptance"}
            if stage not in allowed:
                errors.append(f"{tid}: invalid delivery stage for {tier}")
            if not is_asset and not task.get("measurements"):
                errors.append(f"{tid}: missing required measurements")
        if not is_asset and not task.get("report"):
            errors.append(f"{tid}: missing experiment report path")
        if task.get("requires_asset_manifest") is not is_asset or task.get("requires_review_packet") is not is_asset:
            errors.append(f"{tid}: mismatched asset or experiment requirements")
        limit = 4 if tier == "hero_cockpit" else 3
        if not 1 <= task.get("max_passes", 0) <= limit:
            errors.append(f"{tid}: invalid pass limit")
        if "pass_review_owner" in task:
            owner = task["pass_review_owner"]
            if not is_asset or not isinstance(owner, str) or not owner.strip():
                errors.append(f"{tid}: pass approvals require an asset and a named owner")
        if is_asset:
            members = task.get("inventory", [])
            if not members or len(set(members)) != len(members):
                errors.append(f"{tid}: missing or duplicate inventory")
            if not task.get("ref_packs") and not task.get("reference_plan"):
                errors.append(f"{tid}: missing reference plan")
    return errors


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text_field(record, key):
    value = record.get(key)
    require(isinstance(value, str) and value.strip(), f"Missing text for {key}")
    return value


def local_file(root: Path, rel: str) -> Path:
    require(isinstance(rel, str) and rel and "\\" not in rel, f"Invalid path {rel}")
    path = (root / rel).resolve()
    require(path.is_relative_to(root.resolve()) and path.is_file() and path.stat().st_size
            and "_renders" not in path.parts, f"Missing or unsafe evidence file {rel}")
    return path


def reviewed_file(root, rel, hashes):
    path = local_file(root, rel)
    require(hashes.get(rel) == hashlib.sha256(path.read_bytes()).hexdigest(),
            f"Missing or stale review digest for {rel}")
    return path


def check_manifest(root, rel, task, hashes):
    path = local_file(root, rel)
    require(path.name == "asset_manifest.toml", f"Wrong manifest filename {rel}")
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    tier = task["quality_tier"]
    require(doc.get("quality_tier") == tier and doc.get("asset_class") == task["asset_class"],
            f"{rel}: expected {tier} and {task['asset_class']}")
    if "seat_count" in task:
        require(doc.get("seat_count") == task["seat_count"], f"{rel}: incorrect seat count")
        displays = doc.get("required_display_materials", [])
        require(isinstance(displays, list) and sorted(displays) == sorted(task["required_display_materials"]),
                f"{rel}: incorrect display materials for {task['id']}")
    count = LODS[tier]
    files = {0: doc["primary_file"]}
    levels = set()
    for lod in doc.get("lods", []):
        level = lod["level"]
        require(level not in levels and (level != 0 or lod["file"] == files[0]), f"Invalid LOD {level}")
        levels.add(level)
        files[level] = lod["file"]
    require(set(files) == set(range(count)), f"{rel}: expected LOD0 through LOD{count-1}")
    if count > 1:
        require(len(doc.get("lod_screen_sizes", [])) == count, f"{rel}: missing screen sizes")
    for filename in files.values():
        glb = local_file(path.parent, filename)
        require(glb.suffix.lower() == ".glb", f"Expected GLB for {filename}")
        reviewed_file(root, glb.relative_to(root.resolve()).as_posix(), hashes)
    return path


def check_pass_approvals(root: Path, task: dict, review: dict) -> None:
    """Check recorded decisions against the retained UE views and final primary asset."""
    owner = task["pass_review_owner"]
    approvals = review.get("pass_approvals")
    count = task["max_passes"]
    require(review["passes"] == count and isinstance(approvals, list) and len(approvals) == count,
            f"Expected {count} pass approvals from {owner}")
    for number, approval in enumerate(approvals, 1):
        require(isinstance(approval, dict) and type(approval.get("pass")) is int
                and approval["pass"] == number and approval.get("owner") == owner
                and approval.get("decision") == "approved", f"Missing approval from {owner} for pass {number}")
        text_field(approval, "message")
        require(re.fullmatch(r"[0-9a-f]{64}", text_field(approval, "candidate_sha256")),
                f"Invalid candidate digest for pass {number}")
        views = approval.get("ue_captures")
        require(isinstance(views, dict) and views and all(
            rel in review["ue_captures"] and review["sha256"][rel] == digest for rel, digest in views.items()
        ), f"Missing or stale approved UE views for pass {number}")
    manifest = tomllib.loads((root / "asset_manifest.toml").read_text(encoding="utf-8"))
    primary = local_file(root, manifest["primary_file"]).relative_to(root.resolve()).as_posix()
    require(approvals[-1]["candidate_sha256"] == review["sha256"][primary],
            f"Final pass approval does not cover this version of {primary}")


def check_review(root: Path, task: dict, *, archived_review=None) -> tuple[dict, list[Path]]:
    """Reject incomplete sign-offs and stale candidates before issuing a success receipt."""
    from PIL import Image

    review = json.loads(local_file(root, "production_review.json").read_text(encoding="utf-8"))
    require(isinstance(review, dict) and str(review.get("task_id", "")).casefold() in accepted_task_ids(task),
            "Review task mismatch")
    require(review.get("decision") == "accepted", "Candidate has not been accepted")
    passes = review.get("passes")
    require(type(passes) is int and 1 <= passes <= task["max_passes"], "Invalid review pass count")
    for key in ("independent_review", "limitations", "ue_method"):
        text_field(review, key)
    stage = task.get("stage")
    if task["quality_tier"].startswith("hero_") or stage == "acceptance":
        text_field(review, "integration_review")
    findings = review["findings"]
    require(isinstance(findings, list), "List findings explicitly")
    for finding in findings:
        text_field(finding, "observation")
        if finding.get("status") == "deferred":
            require(finding.get("required") is False, "Cannot defer a required finding")
            for key in ("impact", "owner", "next_action"):
                text_field(finding, key)
        else:
            require(finding.get("status") == "accepted", "Open finding remains")
            text_field(finding, "evidence")
    hashes = review["sha256"]
    require(isinstance(hashes, dict), "Expected evidence hashes")
    if "owner_approval" in task:
        # The owner decides in conversation before installation. Bind that
        # recorded decision to the isolated master, even on family recheck.
        gate = task["owner_approval"]
        approval = review.get("owner_approval")
        require(isinstance(approval, dict) and approval.get("owner") == gate["owner"]
                and approval.get("decision") == "approved",
                f"Missing explicit owner approval from {gate['owner']} before integration")
        text_field(approval, "message")
        master = gate["master"]
        reviewed_file(root, master, hashes)
        require(approval.get("master_sha256") == hashes[master],
                f"Owner approval does not cover this version of {master}")
    shots = review["ue_captures"]
    require(isinstance(shots, list) and "evidence/ue5.png" in shots, "Missing primary UE capture")
    for rel in shots:
        with Image.open(reviewed_file(root, rel, hashes)) as png:
            require(png.format == "PNG" and png.convert("L").getcolors(1) is None,
                    f"Expected a nonblank Unreal PNG for {rel}")
    for texture in root.rglob("*.ktx2"):
        if "_renders" not in texture.parts:
            reviewed_file(root, texture.relative_to(root).as_posix(), hashes)
    if not task["requires_asset_manifest"]:
        text_field(review, "result")
        report = json.loads(local_file(root, task["report"]).read_text(encoding="utf-8"))
        for key in ("inputs", "settings", "measurements"):
            require(isinstance(report, dict) and isinstance(report.get(key), dict) and report[key],
                    f"Missing experiment {key}")
        for topic in task.get("measurements", []):
            value = report["measurements"].get(topic)
            require(isinstance(value, dict) and value, f"Missing measurement record for {topic}")
            if stage == "acceptance":
                require(value.get("verdict") == "pass", f"{topic} has not passed family acceptance")
        if stage in {"baseline", "acceptance"}:
            local_file(root, "TRACK_A.md")
        if stage == "source":
            for path in root.rglob("*"):
                if "_renders" not in path.parts and path.is_file():
                    require(path.suffix.lower() != ".glb" and path.name not in {"asset_manifest.toml", "review_packet.html"},
                            f"Keep intermediate exports in _renders until candidate delivery: {path.name}")
        return review, []
    local_file(root, "SOURCES.md")
    for key in FIDELITY:
        text_field(review["checks"], key)
    members = review["members"]
    require(isinstance(members, dict) and set(members) == set(task["inventory"]), "Inventory mismatch")
    manifests = []
    for name, member in members.items():
        text_field(member, "observation")
        paths = member["manifests"]
        require(isinstance(paths, list) and paths, f"No manifest for {name}")
        for rel in paths:
            manifests.append(check_manifest(root, rel, task, hashes))
    require(len(manifests) == len(set(manifests)), "Each variant needs its own manifest")
    require((root / "asset_manifest.toml").resolve() in manifests, "Missing primary manifest")
    require(set(manifests) == {p.resolve() for p in root.rglob("asset_manifest.toml") if "_renders" not in p.parts},
            "Unreviewed variant manifest")
    if task["asset_class"] == "airframe":
        from exterior_review import TIERS, check_records

        # An exact historical receipt may predate the construction review. New work never does.
        historical = archived_review == review and "exterior_coverage" not in review
        if task["quality_tier"] in TIERS and not historical:
            models = []
            for manifest in manifests:
                primary = tomllib.loads(manifest.read_text(encoding="utf-8"))["primary_file"]
                models.append((manifest.parent / primary).resolve().relative_to(root.resolve()).as_posix())
            check_records(root, task["quality_tier"], review, models, mig21=task["id"] == "mig21-fishbed-exterior")
    if "pass_review_owner" in task:
        check_pass_approvals(root, task, review)
    return review, manifests


def check_family_candidates(repo: Path, queue: dict, task: dict) -> None:
    """Recheck each merged asset against the review in its own completed receipt."""
    tasks = {item["id"]: item for item in queue["tasks"]}
    # Retain the original master approval check when a refined assembly
    # supersedes its input in the four-member family map.
    candidates = list(task["depends_on_proto"])
    masters = {dep for tid in candidates for dep in tasks[tid].get("depends_on_proto", [])
               if "owner_approval" in tasks[dep]}
    for tid in candidates + sorted(masters.difference(candidates)):
        candidate = tasks[tid]
        root = repo / candidate["dir"]
        receipt = json.loads(local_file(root, "RECEIPT.json").read_text(encoding="utf-8"))
        require(candidate.get("stage") == receipt.get("delivery_stage") == "candidate"
                and str(receipt.get("task_id", "")).casefold() in accepted_task_ids(candidate)
                and receipt.get("status") == "completed"
                and receipt.get("manifest_validated") is True, f"{tid}: expected a validated candidate")
        review, manifests = check_review(root, candidate, archived_review=receipt.get("production_review"))
        require(manifests and review == receipt.get("production_review"), f"{tid}: candidate review changed")
