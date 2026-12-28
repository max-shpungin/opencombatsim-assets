# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Project identity, read-only adoption and proposals for B08."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

import exterior_project as ep
from production import branch_for
from evidence import REFINEMENT_ID, require, local

WRITER = "exterior-director"
MODEL = "gpt-6.3-astra"
EFFORT = {"routine": "medium", "focused": "high", "signature": "xhigh", "experiment": "xhigh", "batch": "high"}
ALLOWED_POLICY_ROLES = frozenset({"worker_policy", "reviewer_policy"})
ALLOWED_POLICY_FIELDS = frozenset({"model", "reasoning_effort", "recommended_profile"})
TOOLS = Path(ep.__file__).resolve().parent


def _resolve_launcher() -> Path:
    candidates = [
        TOOLS.parents[1] / ".agents/skills/new-exterior/scripts/setup_exterior_sandbox.py",
        Path(__file__).resolve().parents[2] / "new-exterior/scripts/setup_exterior_sandbox.py",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[0]


LAUNCHER = _resolve_launcher()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root, text=True).strip()


def queue_row(root, task_id):
    rows = tomllib.loads((root / "queue.toml").read_text(encoding="utf-8"))["tasks"]
    row = next((r for r in rows if r["id"] == task_id), None)
    require(
        row
        and row.get("asset_class") == "airframe"
        and row.get("status") != "done"
        and row.get("requires_asset_manifest") is not False
        and isinstance(row.get("max_passes"), int)
        and not isinstance(row.get("max_passes"), bool)
        and row["max_passes"] >= 1,
        "Expected an active airframe queue ID with asset manifest and max_passes >= 1",
    )
    return row


def workspace(task):
    root = Path(git(task, "rev-parse", "--show-toplevel")).resolve()
    rel = task.relative_to(root).as_posix()
    branch = git(root, "branch", "--show-current")
    require(branch.startswith(("sandbox/", "proto/")) and rel.startswith("prototypes/"),
            "Select an existing sandbox or claimed proto task")
    require(not (task / "RECEIPT.json").exists(), "Task already receipted")
    return root, branch, rel


def check(task, doc):
    errors = ep.validate_project_document(doc)
    require(not errors, "\n".join(errors))
    root, branch, rel = workspace(task)
    require(doc["workflow_mode"] == "directed_production" and doc["plan_approval"]["required"]
            and doc["branch"] == branch and doc["task_dir"] == rel, "Wrong mode, branch or task directory")
    if doc["workspace_mode"] == "production_queue":
        row = queue_row(root, doc["queue_task_id"])
        require(branch.startswith("proto/") and branch == branch_for(row) and rel == row["dir"]
                and row["quality_tier"] == doc["quality_tier"],
                "Queue claim mismatch")
        require(sum(s["execution_limits"]["completed_passes"] for s in doc["slices"]) <= row["max_passes"],
                "Queue pass cap exceeded")
    else:
        require(branch.startswith("sandbox/") and rel == "prototypes/sandbox_" + doc["slug"].replace("-", "_") + "_exterior",
                "Mismatch between sandbox and slug")
    for sl in doc["slices"]:
        require(sl["requires_owner_approval"] and sl["requires_independent_review"]
                and sl["owner_approval"]["owner"] == "Max", "Both approval gates are required")
        if sl["slice_kind"] == "shared_kit_candidate":
            require(branch.startswith("sandbox/") and sl["promotion_target"], "Shared kits require a sandbox and promotion target")
        else:
            require(sl["quality_tier"] == doc["quality_tier"], "Keep the airframe tier for installed subassemblies")
        if sl["slice_kind"] == "integration" or (doc["quality_tier"] == "hero_airframe" and sl["slice_kind"] == "finalization"):
            require(sl["requires_integration_review"], "Separate integration review required")


def initialize(task, data):
    root, branch, rel = workspace(task)
    if branch.startswith("proto/"):
        row = queue_row(root, data["queue_task_id"])
        require(branch == branch_for(row) and rel == row["dir"], "Run the queue launcher first")
        return ep.make_initial_project_document(
            project_id=data["slug"] + "-exterior-production", slug=data["slug"], variant=data["variant"],
            quality_tier=row["quality_tier"], workspace_mode="production_queue", workflow_mode="directed_production",
            queue_task_id=row["id"], branch=branch, task_dir=rel, finish_mode=data["finish_mode"],
            study_pack=data.get("study_pack"), initialized_by=WRITER, last_good_commit=git(root, "rev-parse", "HEAD"))
    # Use only the launcher's dry-run proposal, even on live adoption. No junction or setup side effects.
    slug = data["slug"]
    require(rel == "prototypes/sandbox_" + slug.replace("-", "_") + "_exterior", "Wrong adoption task")
    manifest = tomllib.loads(local(task, "asset_manifest.toml").read_text(encoding="utf-8"))
    primary = manifest["primary_file"]
    local(task, primary)
    review = local(task, "production_review.json")
    if review.exists():
        for name in json.loads(review.read_text(encoding="utf-8"))["sha256"]:
            local(task, name)
    launcher = _resolve_launcher()
    args = [sys.executable, "-B", str(launcher), "--repo", str(TOOLS.parents[1]), "--slug", slug,
            "--tier", manifest["quality_tier"], "--existing-worktree", str(root),
            "--mode", "directed_production", "--adopt-existing", "--dry-run"]
    for key in ("variant", "finish_mode"):
        if key in data:
            args.extend(["--" + key.replace("_", "-"), data[key]])
    result = json.loads(subprocess.check_output(args, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0",
                                                               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")))
    require(result["project_state_status"] == "would_adopt", "Existing state must be resumed")
    doc = result["project_state_preview"]
    require(primary in doc["baseline"]["candidate_sha256"] and not doc["baseline"]["hash_mismatches"],
            "Cannot verify adopted LOD0")
    return doc


def fixture(name):
    path = TOOLS / "schemas/fixtures" / ("exterior_project_" + name + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def propose(doc, data, *, queue_max_passes=None):
    require(all(s["status"] == "pending" and not s["revisions"] and not s["execution_limits"]["completed_passes"]
                for s in doc["slices"]), "Cannot replace an executed plan")
    adopted = data.get("preset") == "mig21"
    require(data.get("preset") in ("mig21", "airframe"), "Choose mig21 or airframe preset")
    if adopted:
        require(doc["baseline"] and doc["workspace_mode"] == "sandbox" and doc["quality_tier"] == "fleet_airframe"
                and doc["slug"] in ("mig21", "mig21bis"), "Use the MiG-21bis plan only on the adopted fleet sandbox")
    # Only import pristine slice layouts and preview settings. All project metadata comes from the handoff.
    template = fixture("adopted_mig21" if adopted else "new")
    slices = template["slices"]
    preview = template["preview_exports"][0]
    require(preview["freshness_status"] == "not_exported" and all(
        s["status"] == "pending" and not s["execution_limits"]["completed_passes"]
        and not s["artifacts"]["candidate_sha256"] and not s["revisions"] for s in slices
    ), "The B08 fixture is no longer a pristine template")
    if adopted:
        # The shared B08 fixture still describes the original four-slice adoption.
        # Extend only new proposals. Keep recorded plans and their approvals intact.
        cockpit, pilot, integration, final = slices
        exterior = copy.deepcopy(cockpit)
        exterior.update(
            slice_id=REFINEMENT_ID, slice_kind="airframe_pass",
            title="Refine fuselage contours, fairings, scoops, panel joints and painted metal with matched UE before/after views",
        )
        cockpit.update(
            title="Remove stand-in pilot and rebuild visible cockpit bay, KM-1M seat and canopy periscope",
            depends_on=[REFINEMENT_ID],
        )
        # Installation consumes the approved shell directly as well as the bay and independent pilot.
        integration["depends_on"] = [REFINEMENT_ID, cockpit["slice_id"], pilot["slice_id"]]
        slices = [exterior, cockpit, pilot, integration, final]
    else:
        require(not doc["baseline"] or data.get("scope"), "Describe the new scope for an existing airframe")
        if doc["workspace_mode"] == "production_queue" and queue_max_passes == 2:
            # Collapse 3-pass layout into 2 bounded slices so max_passes=2 queue tasks never deadlock.
            first, last = slices[0], slices[-1]
            first["slice_id"] = "pass1-silhouette-and-surfacing"
            first["title"] = data.get("scope", "Lock variant, clay silhouette, kinematics and surfaced LOD0 in UE 5.9")
            last["slice_id"] = "pass2-lods-and-final-qa"
            last["depends_on"] = [first["slice_id"]]
            slices = [first, last]
            preview["slice_id"] = last["slice_id"]
        else:
            slices[0]["title"] = data.get("scope", "Lock variant, clay silhouette, orthographic views and kinematics")
        for sl in slices:
            sl["quality_tier"] = doc["quality_tier"]
        if doc["workspace_mode"] == "production_queue" and queue_max_passes is not None:
            per_slice_cap = 1 if queue_max_passes == 2 else queue_max_passes
            for sl in slices:
                sl["execution_limits"]["max_passes"] = min(sl["execution_limits"]["max_passes"], per_slice_cap)
        if doc["quality_tier"] == "hero_airframe":
            slices[-1]["requires_integration_review"] = True
            slices[-1]["integration_review"] = copy.deepcopy(slices[-1]["independent_review"])
    old = {s["slice_id"]: s for s in doc["slices"]}
    options = data.get("policies", {})
    require(isinstance(options, dict), "policies must be an object keyed by slice_id")
    require(set(options) <= {s["slice_id"] for s in slices}, "Unknown policy slice")
    for sid, slice_opts in options.items():
        require(isinstance(slice_opts, dict), f"policies[{sid!r}] must be an object")
        bad_roles = set(slice_opts) - ALLOWED_POLICY_ROLES
        require(not bad_roles, f"Unknown policy role keys for {sid}: {sorted(bad_roles)}")
        for rkey, overrides in slice_opts.items():
            require(isinstance(overrides, dict), f"policies[{sid!r}][{rkey!r}] must be an object")
            bad_fields = set(overrides) - ALLOWED_POLICY_FIELDS
            require(not bad_fields, f"Unknown policy fields for {sid}.{rkey}: {sorted(bad_fields)}")
    for sl in slices:
        sid = sl["slice_id"]
        if "director_meta" in old.get(sid, {}):
            sl["director_meta"] = old[sid]["director_meta"]
        for key in ("worker_policy", "reviewer_policy"):
            policy = sl[key]
            overrides = options.get(sid, {}).get(key, {})
            profile = overrides.get("recommended_profile", policy["recommended_profile"])
            require(profile in EFFORT, f"Unknown session profile: {profile!r}")
            policy.update(model=overrides.get("model", MODEL), recommended_profile=profile,
                          reasoning_effort=overrides.get("reasoning_effort", EFFORT[profile]))
    cfg = preview["export_config"]
    clips = data.get("clips", cfg["animations"] if adopted else [])
    require(isinstance(clips, list) and all(isinstance(c, str) and c.strip() for c in clips)
            and len(clips) == len(set(clips)), "Expected unique clip names")
    cfg.update(animations=clips, include_animations=bool(clips))
    cfg["config_sha256"] = ep.compute_export_config_sha256(cfg)
    preview.update(export_id=doc["slug"] + "-final-preview", path=f"_renders/preview/{doc['slug']}_preview.glb")
    slices[-1]["artifacts"]["preview_export_id"] = preview["export_id"]
    slices[-1]["title"] = "LOD1-3, final QA, locked packet and textured preview" + (
        " with " + ", ".join(clips) if clips else "")
    doc.update(slices=slices, preview_exports=[preview], project_status="awaiting_plan_approval")
    doc["plan_approval"].update(status="pending", current_plan_sha256=ep.compute_plan_sha256(doc),
                               approved_plan_sha256=None, message=None, decided_at=None)
