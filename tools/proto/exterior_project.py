#!/usr/bin/env python3
"""B08 shared exterior project state (`exterior_project.json`) validation, digest hashing,
staleness propagation, atomic supervisor writes, and non-destructive sandbox adoption.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 1
INTERFACE_VERSION = "b08.exterior_project.v1"
PROJECT_STATE_FILENAME = "exterior_project.json"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
UTC_TS_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z$")
PREVIEW_PATH_RE = re.compile(r"^_renders/preview/(?!.*\\)(?!.*\.\.).+\.glb$")
PACK_REL_RE = re.compile(r"^(?:owner_study|packs)/[a-z0-9][a-z0-9_-]*$")

EXTERIOR_TIERS = frozenset({"hero_airframe", "fleet_airframe", "fleet_rotorcraft"})
SLICE_TIERS = frozenset({
    "hero_cockpit",
    "hero_airframe",
    "fleet_airframe",
    "fleet_rotorcraft",
    "crew_infantry",
    "ordnance_prop",
})
WORKSPACE_MODES = frozenset({"sandbox", "production_queue"})
WORKFLOW_MODES = frozenset({"directed_production", "staged", "autonomous"})
PROJECT_STATUSES = frozenset({
    "initialized",
    "awaiting_plan_approval",
    "in_progress",
    "awaiting_owner_approval",
    "blocked",
    "completed",
    "aborted",
})
INITIALIZERS = frozenset({"new-exterior", "setup_exterior_sandbox", "exterior-director"})
SOLE_WRITERS = frozenset({"exterior-director", "new-exterior"})
PLAN_APPROVAL_STATUSES = frozenset({"pending", "approved", "stale", "rejected"})
SESSION_PROFILES = frozenset({"routine", "focused", "signature", "batch", "experiment"})
REASONING_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max", "ultra"})
WORKER_ROLES = frozenset({"slice_worker", "independent_reviewer", "integration_reviewer"})
WORKER_STATUSES = frozenset({"running", "interrupted", "completed", "aborted"})
SLICE_KINDS = frozenset({
    "airframe_pass",
    "sub_assembly",
    "shared_kit_candidate",
    "integration",
    "adaptation",
    "finalization",
})
SLICE_STATUSES = frozenset({
    "pending",
    "in_progress",
    "awaiting_independent_review",
    "awaiting_owner_approval",
    "approved",
    "revision_requested",
    "stale",
    "blocked",
    "skipped",
})
PRE_PLAN_ALLOWED_SLICE_STATUSES = frozenset({"pending", "skipped", "blocked", "stale"})
PREVIEW_FRESH_SLICE_STATUSES = frozenset({"approved", "awaiting_owner_approval", "awaiting_independent_review"})
REVIEW_STATUSES = frozenset({"not_started", "in_progress", "passed", "changes_requested", "stale"})
OWNER_APPROVAL_STATUSES = frozenset({"pending", "approved", "revision_requested", "stale"})
REVISION_REQUESTERS = frozenset({"Max", "independent_reviewer", "integration_reviewer"})
PREVIEW_FRESHNESS = frozenset({"not_exported", "fresh", "stale"})
PREVIEW_TEX_FORMATS = frozenset({"png", "webp"})


class ExteriorProjectError(Exception):
    """Base error for B08 exterior project state operations."""


class ProjectValidationError(ExteriorProjectError):
    """Raised when an exterior_project.json payload violates schema or semantic invariants."""


class StateRevisionConflictError(ExteriorProjectError):
    """Raised when an atomic write observes a concurrent or non-monotonic state_revision."""


class WriterAuthorityError(ExteriorProjectError):
    """Raised when a non-authorized writer attempts to mutate an initialized project state."""


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json_sha256(obj: Any) -> str:
    encoded = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return sha256_bytes(encoded)


def _as_dict(val: Any) -> dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _as_list(val: Any) -> list[Any]:
    return val if isinstance(val, list) else []


def compute_export_config_sha256(config: Any) -> str:
    cfg = _as_dict(config)
    payload = {
        "texture_format": cfg.get("texture_format"),
        "max_texture_dim": cfg.get("max_texture_dim"),
        "include_animations": cfg.get("include_animations"),
        "animations": list(_as_list(cfg.get("animations"))),
    }
    return canonical_json_sha256(payload)


def compute_plan_sha256(doc: Any) -> str:
    """Compute a deterministic canonical SHA-256 over the planned slice DAG and execution policies."""
    root = _as_dict(doc)
    baseline = _as_dict(root.get("baseline"))
    study = _as_dict(root.get("study_pack"))
    slice_plans = []
    for raw_sl in _as_list(root.get("slices")):
        sl = _as_dict(raw_sl)
        limits = _as_dict(sl.get("execution_limits"))
        wp = _as_dict(sl.get("worker_policy"))
        rp = _as_dict(sl.get("reviewer_policy"))
        slice_plans.append({
            "slice_id": sl.get("slice_id"),
            "title": sl.get("title"),
            "slice_kind": sl.get("slice_kind"),
            "quality_tier": sl.get("quality_tier"),
            "depends_on": list(_as_list(sl.get("depends_on"))),
            "promotion_target": sl.get("promotion_target"),
            "requires_independent_review": sl.get("requires_independent_review"),
            "requires_integration_review": sl.get("requires_integration_review"),
            "requires_owner_approval": sl.get("requires_owner_approval"),
            "max_passes": limits.get("max_passes"),
            "max_revision_attempts": limits.get("max_revision_attempts"),
            "worker_policy": {
                "isolated_worker": wp.get("isolated_worker"),
                "recommended_profile": wp.get("recommended_profile"),
                "model": wp.get("model"),
                "reasoning_effort": wp.get("reasoning_effort"),
            },
            "reviewer_policy": {
                "isolated_reviewer": rp.get("isolated_reviewer"),
                "recommended_profile": rp.get("recommended_profile"),
                "model": rp.get("model"),
                "reasoning_effort": rp.get("reasoning_effort"),
            },
        })
    plan_payload = {
        "interface_version": INTERFACE_VERSION,
        "project_id": root.get("project_id"),
        "slug": root.get("slug"),
        "variant": root.get("variant"),
        "quality_tier": root.get("quality_tier"),
        "workspace_mode": root.get("workspace_mode"),
        "workflow_mode": root.get("workflow_mode"),
        "finish_mode": root.get("finish_mode"),
        "study_pack_id": study.get("pack_id"),
        "baseline_commit": baseline.get("git_commit"),
        "slices": slice_plans,
    }
    return canonical_json_sha256(plan_payload)


def _is_rel_posix_path(val: Any) -> bool:
    if not isinstance(val, str) or not val:
        return False
    if val.startswith("/") or "\\" in val or "\n" in val or "\r" in val:
        return False
    return ".." not in val.split("/")


def _is_non_bool_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_full_match(pattern: re.Pattern[str], val: Any) -> bool:
    return isinstance(val, str) and bool(pattern.fullmatch(val))


def _check_sha256_map(val: Any, label: str, errors: list[str]) -> None:
    if not isinstance(val, dict):
        errors.append(f"{label} must be an object mapping relative paths to sha256 digests")
        return
    for k, v in val.items():
        if not _is_rel_posix_path(k):
            errors.append(f"{label} contains invalid relative POSIX path `{k}`")
        if not _is_full_match(SHA256_RE, v):
            errors.append(f"{label}[{k!r}] must be a 64-char lowercase hex sha256")


def _check_ts(val: Any, label: str, errors: list[str], allow_null: bool = False) -> None:
    if allow_null and val is None:
        return
    if not _is_full_match(UTC_TS_RE, val):
        errors.append(f"{label} must be a UTC RFC 3339 timestamp ending in `Z`")


def _check_execution_telemetry(val: Any, label: str, errors: list[str]) -> None:
    if val is None:
        return
    if not isinstance(val, dict):
        errors.append(f"{label} must be an object or null")
        return
    req = {
        "requested_model",
        "requested_reasoning_effort",
        "actual_model",
        "actual_reasoning_effort",
        "substituted",
        "substitution_note",
        "recorded_at",
    }
    extra = set(val) - req
    missing = req - set(val)
    if missing:
        errors.append(f"{label} missing keys: {sorted(missing)}")
    if extra:
        errors.append(f"{label} unexpected keys: {sorted(extra)}")
    for fld in ("requested_model", "actual_model", "substitution_note"):
        sv = val.get(fld)
        if sv is not None and not isinstance(sv, str):
            errors.append(f"{label}.{fld} must be string or null")
    for fld in ("requested_reasoning_effort", "actual_reasoning_effort"):
        rv = val.get(fld)
        if rv is not None and rv not in REASONING_EFFORTS:
            errors.append(f"{label}.{fld} invalid effort `{rv}`")
    sub = val.get("substituted")
    if not isinstance(sub, bool):
        errors.append(f"{label}.substituted must be boolean")
    else:
        req_m, act_m = val.get("requested_model"), val.get("actual_model")
        req_e, act_e = val.get("requested_reasoning_effort"), val.get("actual_reasoning_effort")
        differs = (
            (req_m is not None and act_m is not None and req_m != act_m)
            or (req_e is not None and act_e is not None and req_e != act_e)
        )
        if differs and not sub:
            errors.append(f"{label}.substituted must be true when observable actual model/effort differs from requested")
        if sub and (not isinstance(val.get("substitution_note"), str) or not val["substitution_note"].strip()):
            errors.append(f"{label}.substitution_note must be non-empty when substituted is true")
    _check_ts(val.get("recorded_at"), f"{label}.recorded_at", errors)


def _check_review_gate(val: Any, label: str, errors: list[str]) -> None:
    if not isinstance(val, dict):
        errors.append(f"{label} must be an object")
        return
    req = {"status", "reviewer_isolated", "reviewed_sha256", "summary", "reviewed_at"}
    missing = req - set(val)
    extra = set(val) - req
    if missing:
        errors.append(f"{label} missing keys: {sorted(missing)}")
    if extra:
        errors.append(f"{label} unexpected keys: {sorted(extra)}")
    if val.get("status") not in REVIEW_STATUSES:
        errors.append(f"{label}.status invalid `{val.get('status')}`")
    if not isinstance(val.get("reviewer_isolated"), bool):
        errors.append(f"{label}.reviewer_isolated must be boolean")
    if val.get("summary") is not None and not isinstance(val["summary"], str):
        errors.append(f"{label}.summary must be string or null")
    _check_sha256_map(val.get("reviewed_sha256"), f"{label}.reviewed_sha256", errors)
    _check_ts(val.get("reviewed_at"), f"{label}.reviewed_at", errors, allow_null=True)
    if val.get("status") == "passed":
        if val.get("reviewer_isolated") is not True:
            errors.append(f"{label}.reviewer_isolated must be true when status == `passed`")
        if not val.get("reviewed_at"):
            errors.append(f"{label}.reviewed_at is required when status == `passed`")


def _check_worker_lease(
    val: Any,
    label: str,
    known_slice_ids: set[str],
    slices_is_list: bool,
    errors: list[str],
) -> None:
    if not isinstance(val, dict):
        errors.append(f"{label} must be an object")
        return
    req = {
        "worker_id",
        "role",
        "slice_id",
        "status",
        "started_at",
        "expected_state_revision",
        "requested_model",
        "requested_reasoning_effort",
        "actual_model",
        "actual_reasoning_effort",
        "substitution_approved_by",
    }
    allowed = req | {"ended_at", "note"}
    missing = req - set(val)
    extra = set(val) - allowed
    if missing:
        errors.append(f"{label} missing keys: {sorted(missing)}")
    if extra:
        errors.append(f"{label} unexpected keys: {sorted(extra)}")
    if not isinstance(val.get("worker_id"), str) or not val["worker_id"]:
        errors.append(f"{label}.worker_id must be a non-empty string")
    if val.get("role") not in WORKER_ROLES:
        errors.append(f"{label}.role invalid `{val.get('role')}`")
    sid = val.get("slice_id")
    if not _is_full_match(SLUG_RE, sid):
        errors.append(f"{label}.slice_id invalid `{sid}`")
    elif slices_is_list and sid not in known_slice_ids:
        errors.append(f"{label}.slice_id `{sid}` not found in slices")
    if val.get("status") not in WORKER_STATUSES:
        errors.append(f"{label}.status invalid `{val.get('status')}`")
    _check_ts(val.get("started_at"), f"{label}.started_at", errors)
    if "ended_at" in val:
        _check_ts(val.get("ended_at"), f"{label}.ended_at", errors, allow_null=True)
    if not _is_non_bool_int(val.get("expected_state_revision")) or val["expected_state_revision"] < 1:
        errors.append(f"{label}.expected_state_revision must be integer >= 1")
    for fld in ("requested_model", "actual_model", "substitution_approved_by", "note"):
        sv = val.get(fld)
        if sv is not None and not isinstance(sv, str):
            errors.append(f"{label}.{fld} must be string or null")
    for fld in ("requested_reasoning_effort", "actual_reasoning_effort"):
        rv = val.get(fld)
        if rv is not None and rv not in REASONING_EFFORTS:
            errors.append(f"{label}.{fld} invalid effort `{rv}`")


def _detect_dag_cycle(slices: list[Any]) -> list[str]:
    adj: dict[str, list[str]] = {}
    for sl in slices:
        if not isinstance(sl, dict):
            continue
        sid = sl.get("slice_id")
        if isinstance(sid, str):
            raw_deps = sl.get("depends_on")
            adj[sid] = [d for d in raw_deps if isinstance(d, str)] if isinstance(raw_deps, list) else []
    visiting: set[str] = set()
    visited: set[str] = set()
    errors: list[str] = []

    def dfs(node: str) -> None:
        visiting.add(node)
        for dep in adj.get(node, ()):
            if dep in visiting:
                errors.append(f"slices dependency cycle detected involving `{node}` -> `{dep}`")
            elif dep in adj and dep not in visited:
                dfs(dep)
        visiting.remove(node)
        visited.add(node)

    for sid in adj:
        if sid not in visited:
            dfs(sid)
    return errors


def _review_matches_candidates(gate: Any, cand_sha: dict[str, str]) -> bool:
    return (
        isinstance(gate, dict)
        and gate.get("status") == "passed"
        and gate.get("reviewer_isolated") is True
        and bool(gate.get("reviewed_at"))
        and bool(cand_sha)
        and gate.get("reviewed_sha256") == cand_sha
    )


def validate_project_document(doc: Any) -> list[str]:
    """Validate an `exterior_project.json` document against B08 v1 structural and semantic rules."""
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["root document must be a JSON object"]

    req_top = {
        "schema_version",
        "interface_version",
        "project_id",
        "slug",
        "variant",
        "quality_tier",
        "workspace_mode",
        "workflow_mode",
        "project_status",
        "state_revision",
        "writer_authority",
        "queue_task_id",
        "branch",
        "task_dir",
        "finish_mode",
        "study_pack",
        "created_at",
        "updated_at",
        "baseline",
        "plan_approval",
        "recovery",
        "slices",
        "preview_exports",
        "events",
    }
    allowed_top = req_top | {"director_meta"}
    missing = req_top - set(doc)
    extra = set(doc) - allowed_top
    if missing:
        errors.append(f"missing required top-level keys: {sorted(missing)}")
    if extra:
        errors.append(f"unexpected top-level keys (place extensions inside `director_meta`): {sorted(extra)}")

    if not _is_non_bool_int(doc.get("schema_version")) or doc["schema_version"] != SCHEMA_VERSION:
        errors.append(f"schema_version must be integer {SCHEMA_VERSION}")
    if doc.get("interface_version") != INTERFACE_VERSION:
        errors.append(f"interface_version must be `{INTERFACE_VERSION}`")
    for k in ("project_id", "slug"):
        if not _is_full_match(SLUG_RE, doc.get(k)):
            errors.append(f"{k} must match slug pattern")
    for k in ("variant", "branch", "finish_mode"):
        if not isinstance(doc.get(k), str) or not doc[k].strip():
            errors.append(f"{k} must be a non-empty string")
    if doc.get("quality_tier") not in EXTERIOR_TIERS:
        errors.append(f"quality_tier invalid `{doc.get('quality_tier')}`")
    if doc.get("workspace_mode") not in WORKSPACE_MODES:
        errors.append(f"workspace_mode invalid `{doc.get('workspace_mode')}`")
    if doc.get("workflow_mode") not in WORKFLOW_MODES:
        errors.append(f"workflow_mode invalid `{doc.get('workflow_mode')}`")
    if doc.get("project_status") not in PROJECT_STATUSES:
        errors.append(f"project_status invalid `{doc.get('project_status')}`")
    rev_valid = _is_non_bool_int(doc.get("state_revision")) and doc["state_revision"] >= 1
    if not rev_valid:
        errors.append("state_revision must be integer >= 1")
    if doc.get("queue_task_id") is not None and (not isinstance(doc["queue_task_id"], str) or not doc["queue_task_id"].strip()):
        errors.append("queue_task_id must be a non-empty string or null")
    if not _is_rel_posix_path(doc.get("task_dir")):
        errors.append(f"task_dir must be a relative POSIX path, got `{doc.get('task_dir')}`")
    _check_ts(doc.get("created_at"), "created_at", errors)
    _check_ts(doc.get("updated_at"), "updated_at", errors)

    if "director_meta" in doc and not isinstance(doc["director_meta"], dict):
        errors.append("director_meta must be an object")

    # writer_authority
    wa = doc.get("writer_authority")
    if not isinstance(wa, dict):
        errors.append("writer_authority must be an object")
    else:
        req_wa = {"initialized_by", "sole_writer", "last_writer", "last_written_at"}
        if set(wa) != req_wa:
            errors.append(f"writer_authority keys must be exactly {sorted(req_wa)}")
        if wa.get("initialized_by") not in INITIALIZERS:
            errors.append(f"writer_authority.initialized_by invalid `{wa.get('initialized_by')}`")
        if wa.get("sole_writer") not in SOLE_WRITERS:
            errors.append(f"writer_authority.sole_writer invalid `{wa.get('sole_writer')}`")
        if doc.get("workflow_mode") == "directed_production" and wa.get("sole_writer") != "exterior-director":
            errors.append("directed_production must designate `exterior-director` as writer_authority.sole_writer")
        if not isinstance(wa.get("last_writer"), str) or not wa["last_writer"].strip():
            errors.append("writer_authority.last_writer must be a non-empty string")
        elif rev_valid and doc["state_revision"] > 1 and wa.get("last_writer") != wa.get("sole_writer"):
            errors.append("writer_authority.last_writer must equal sole_writer when state_revision > 1")
        _check_ts(wa.get("last_written_at"), "writer_authority.last_written_at", errors)

    # study_pack
    sp = doc.get("study_pack")
    if sp is not None:
        if not isinstance(sp, dict):
            errors.append("study_pack must be an object or null")
        else:
            req_sp = {
                "pack_id",
                "pack_kind",
                "pack_rel",
                "view_count",
                "has_spec_sheet",
                "has_sources_md",
                "has_provenance_json",
                "provenance_sha256",
            }
            if set(sp) != req_sp:
                errors.append(f"study_pack keys must be exactly {sorted(req_sp)}")
            pid = sp.get("pack_id")
            pkind = sp.get("pack_kind")
            prel = sp.get("pack_rel")
            if not _is_full_match(SLUG_RE, pid):
                errors.append("study_pack.pack_id must match slug pattern")
            if pkind not in {"owner_study", "official_pack"}:
                errors.append("study_pack.pack_kind must be `owner_study` or `official_pack`")
            if not _is_full_match(PACK_REL_RE, prel):
                errors.append("study_pack.pack_rel must match `owner_study/<id>` or `packs/<id>` (never hardcode `reference_docs/`)")
            elif isinstance(pid, str) and pkind in {"owner_study", "official_pack"}:
                expected_rel = f"{'owner_study' if pkind == 'owner_study' else 'packs'}/{pid}"
                if prel != expected_rel:
                    errors.append(f"study_pack.pack_rel `{prel}` must match `{expected_rel}`")
            if not _is_non_bool_int(sp.get("view_count")) or sp["view_count"] < 0:
                errors.append("study_pack.view_count must be integer >= 0")
            for bf in ("has_spec_sheet", "has_sources_md", "has_provenance_json"):
                if not isinstance(sp.get(bf), bool):
                    errors.append(f"study_pack.{bf} must be boolean")
            psha = sp.get("provenance_sha256")
            if psha is not None and not _is_full_match(SHA256_RE, psha):
                errors.append("study_pack.provenance_sha256 must be 64-hex sha256 or null")

    # baseline
    bl = doc.get("baseline")
    if bl is not None:
        if not isinstance(bl, dict):
            errors.append("baseline must be an object or null")
        else:
            req_bl = {
                "adopted_from_existing",
                "adopted_at",
                "git_commit",
                "working_tree_clean",
                "manifest",
                "production_review",
                "checkpoint_md",
                "sources_md",
                "recorded_passes",
                "verified_hash_count",
                "hash_mismatches",
                "candidate_sha256",
            }
            if set(bl) != req_bl:
                errors.append(f"baseline keys must be exactly {sorted(req_bl)}")
            if not isinstance(bl.get("adopted_from_existing"), bool):
                errors.append("baseline.adopted_from_existing must be boolean")
            _check_ts(bl.get("adopted_at"), "baseline.adopted_at", errors)
            if not _is_full_match(GIT_SHA_RE, bl.get("git_commit")):
                errors.append("baseline.git_commit must be 7-40 hex git commit SHA")
            if not isinstance(bl.get("working_tree_clean"), bool):
                errors.append("baseline.working_tree_clean must be boolean")
            for pf in ("manifest", "production_review", "checkpoint_md", "sources_md"):
                pv = bl.get(pf)
                if pv is not None and not _is_rel_posix_path(pv):
                    errors.append(f"baseline.{pf} must be relative POSIX path or null")
            for nf in ("recorded_passes", "verified_hash_count"):
                if not _is_non_bool_int(bl.get(nf)) or bl[nf] < 0:
                    errors.append(f"baseline.{nf} must be integer >= 0")
            if not isinstance(bl.get("hash_mismatches"), list) or any(not isinstance(x, str) for x in bl["hash_mismatches"]):
                errors.append("baseline.hash_mismatches must be a list of strings")
            _check_sha256_map(bl.get("candidate_sha256"), "baseline.candidate_sha256", errors)

    # slices
    raw_slices = doc.get("slices")
    slices_is_list = isinstance(raw_slices, list)
    slices: list[Any] = raw_slices if slices_is_list else []
    known_slice_ids: set[str] = set()
    slice_map: dict[str, dict[str, Any]] = {}
    if not slices_is_list:
        errors.append("slices must be a list")
    else:
        for idx, sl in enumerate(slices):
            pfx = f"slices[{idx}]"
            if not isinstance(sl, dict):
                errors.append(f"{pfx} must be an object")
                continue
            sid = sl.get("slice_id")
            if not _is_full_match(SLUG_RE, sid):
                errors.append(f"{pfx}.slice_id invalid `{sid}`")
            elif sid in known_slice_ids:
                errors.append(f"duplicate slice_id `{sid}`")
            else:
                known_slice_ids.add(sid)
                slice_map[sid] = sl

        for idx, sl in enumerate(slices):
            if not isinstance(sl, dict):
                continue
            sid = sl.get("slice_id") if isinstance(sl.get("slice_id"), str) else f"#{idx}"
            pfx = f"slices[{sid}]"
            req_sl = {
                "slice_id",
                "title",
                "slice_kind",
                "quality_tier",
                "depends_on",
                "promotion_target",
                "status",
                "stale_reason",
                "requires_independent_review",
                "requires_integration_review",
                "requires_owner_approval",
                "execution_limits",
                "worker_policy",
                "reviewer_policy",
                "input_digests",
                "artifacts",
                "independent_review",
                "integration_review",
                "owner_approval",
                "revisions",
            }
            allowed_sl = req_sl | {"director_meta"}
            missing_sl = req_sl - set(sl)
            extra_sl = set(sl) - allowed_sl
            if missing_sl:
                errors.append(f"{pfx} missing keys: {sorted(missing_sl)}")
            if extra_sl:
                errors.append(f"{pfx} unexpected keys: {sorted(extra_sl)}")
            if not isinstance(sl.get("title"), str) or not sl["title"].strip():
                errors.append(f"{pfx}.title must be a non-empty string")
            if sl.get("slice_kind") not in SLICE_KINDS:
                errors.append(f"{pfx}.slice_kind invalid `{sl.get('slice_kind')}`")
            if sl.get("quality_tier") not in SLICE_TIERS:
                errors.append(f"{pfx}.quality_tier invalid `{sl.get('quality_tier')}`")
            deps = sl.get("depends_on")
            dep_set: set[str] = set()
            if not isinstance(deps, list) or any(not isinstance(d, str) for d in deps):
                errors.append(f"{pfx}.depends_on must be a list of unique slice_id strings")
            elif len(deps) != len(set(deps)):
                errors.append(f"{pfx}.depends_on must not contain duplicate slice_ids")
            else:
                dep_set = set(deps)
                for d in deps:
                    if d not in known_slice_ids:
                        errors.append(f"{pfx}.depends_on references unknown slice_id `{d}`")
                    elif d == sid:
                        errors.append(f"{pfx}.depends_on cannot reference itself")
            pt = sl.get("promotion_target")
            if pt is not None and (not isinstance(pt, str) or not pt.strip()):
                errors.append(f"{pfx}.promotion_target must be non-empty string or null")
            status = sl.get("status")
            if status not in SLICE_STATUSES:
                errors.append(f"{pfx}.status invalid `{status}`")
            if status == "stale" and (not isinstance(sl.get("stale_reason"), str) or not sl["stale_reason"].strip()):
                errors.append(f"{pfx}.stale_reason is required when status is `stale`")
            elif sl.get("stale_reason") is not None and not isinstance(sl["stale_reason"], str):
                errors.append(f"{pfx}.stale_reason must be string or null")
            for bf in ("requires_independent_review", "requires_integration_review", "requires_owner_approval"):
                if not isinstance(sl.get(bf), bool):
                    errors.append(f"{pfx}.{bf} must be boolean")

            # execution_limits (Refinement #2)
            el = sl.get("execution_limits")
            if not isinstance(el, dict):
                errors.append(f"{pfx}.execution_limits must be an object")
            else:
                req_el = {"max_passes", "completed_passes", "max_revision_attempts", "revision_attempts"}
                if set(el) != req_el:
                    errors.append(f"{pfx}.execution_limits keys must be exactly {sorted(req_el)}")
                for k in req_el:
                    if not _is_non_bool_int(el.get(k)) or el[k] < 0:
                        errors.append(f"{pfx}.execution_limits.{k} must be integer >= 0")
                if _is_non_bool_int(el.get("max_passes")) and el["max_passes"] < 1:
                    errors.append(f"{pfx}.execution_limits.max_passes must be >= 1")
                if (
                    _is_non_bool_int(el.get("completed_passes"))
                    and _is_non_bool_int(el.get("max_passes"))
                    and el["completed_passes"] > el["max_passes"]
                ):
                    errors.append(f"{pfx}.execution_limits.completed_passes exceeds max_passes")
                if (
                    _is_non_bool_int(el.get("revision_attempts"))
                    and _is_non_bool_int(el.get("max_revision_attempts"))
                    and el["revision_attempts"] > el["max_revision_attempts"]
                ):
                    errors.append(f"{pfx}.execution_limits.revision_attempts exceeds max_revision_attempts")

            # worker_policy & reviewer_policy (Refinement #1)
            for pol_key, iso_key in (("worker_policy", "isolated_worker"), ("reviewer_policy", "isolated_reviewer")):
                pol = sl.get(pol_key)
                if not isinstance(pol, dict):
                    errors.append(f"{pfx}.{pol_key} must be an object")
                else:
                    req_pol = {iso_key, "recommended_profile", "model", "reasoning_effort", "last_execution"}
                    if set(pol) != req_pol:
                        errors.append(f"{pfx}.{pol_key} keys must be exactly {sorted(req_pol)}")
                    if not isinstance(pol.get(iso_key), bool):
                        errors.append(f"{pfx}.{pol_key}.{iso_key} must be boolean")
                    if doc.get("workflow_mode") == "directed_production" and pol_key == "worker_policy" and pol.get(iso_key) is not True:
                        errors.append(f"{pfx}.worker_policy.isolated_worker must be true in directed_production")
                    if sl.get("requires_independent_review") and pol_key == "reviewer_policy" and pol.get(iso_key) is not True:
                        errors.append(f"{pfx}.reviewer_policy.isolated_reviewer must be true when requires_independent_review is true")
                    if pol.get("recommended_profile") not in SESSION_PROFILES:
                        errors.append(f"{pfx}.{pol_key}.recommended_profile invalid `{pol.get('recommended_profile')}`")
                    if pol.get("model") is not None and (not isinstance(pol["model"], str) or not pol["model"].strip()):
                        errors.append(f"{pfx}.{pol_key}.model must be non-empty string or null")
                    if pol.get("reasoning_effort") is not None and pol["reasoning_effort"] not in REASONING_EFFORTS:
                        errors.append(f"{pfx}.{pol_key}.reasoning_effort invalid `{pol.get('reasoning_effort')}`")
                    _check_execution_telemetry(pol.get("last_execution"), f"{pfx}.{pol_key}.last_execution", errors)

            # input_digests (Refinement #3)
            ind = sl.get("input_digests")
            if not isinstance(ind, dict):
                errors.append(f"{pfx}.input_digests must be an object")
            else:
                req_ind = {"baseline", "upstream_slices", "external_inputs"}
                if set(ind) != req_ind:
                    errors.append(f"{pfx}.input_digests keys must be exactly {sorted(req_ind)}")
                _check_sha256_map(ind.get("baseline"), f"{pfx}.input_digests.baseline", errors)
                _check_sha256_map(ind.get("external_inputs"), f"{pfx}.input_digests.external_inputs", errors)
                us = ind.get("upstream_slices")
                if not isinstance(us, dict):
                    errors.append(f"{pfx}.input_digests.upstream_slices must be an object")
                else:
                    for up_id, dmap in us.items():
                        if up_id not in dep_set:
                            errors.append(f"{pfx}.input_digests.upstream_slices[{up_id!r}] is not listed in depends_on")
                        _check_sha256_map(dmap, f"{pfx}.input_digests.upstream_slices[{up_id!r}]", errors)

            # artifacts
            art = sl.get("artifacts")
            cand_sha: dict[str, str] = {}
            if not isinstance(art, dict):
                errors.append(f"{pfx}.artifacts must be an object")
            else:
                req_art = {
                    "manifest",
                    "candidate_sha256",
                    "ue_captures",
                    "independent_review_ref",
                    "review_packet",
                    "preview_export_id",
                }
                if set(art) != req_art:
                    errors.append(f"{pfx}.artifacts keys must be exactly {sorted(req_art)}")
                for pf in ("manifest", "independent_review_ref", "review_packet"):
                    pv = art.get(pf)
                    if pv is not None and not _is_rel_posix_path(pv):
                        errors.append(f"{pfx}.artifacts.{pf} must be relative POSIX path or null")
                _check_sha256_map(art.get("candidate_sha256"), f"{pfx}.artifacts.candidate_sha256", errors)
                if isinstance(art.get("candidate_sha256"), dict):
                    cand_sha = art["candidate_sha256"]
                caps = art.get("ue_captures")
                if not isinstance(caps, list) or any(not _is_rel_posix_path(x) for x in caps):
                    errors.append(f"{pfx}.artifacts.ue_captures must be list of relative POSIX paths")
                peid = art.get("preview_export_id")
                if peid is not None and not _is_full_match(SLUG_RE, peid):
                    errors.append(f"{pfx}.artifacts.preview_export_id invalid `{peid}`")

            # reviews & owner approval
            ir = sl.get("independent_review")
            _check_review_gate(ir, f"{pfx}.independent_review", errors)
            igr = sl.get("integration_review")
            if igr is not None:
                _check_review_gate(igr, f"{pfx}.integration_review", errors)
            elif sl.get("requires_integration_review"):
                errors.append(f"{pfx}.integration_review object is required when requires_integration_review is true")

            oa = sl.get("owner_approval")
            if not isinstance(oa, dict):
                errors.append(f"{pfx}.owner_approval must be an object")
            else:
                req_oa = {"status", "owner", "approved_sha256", "message", "decided_at"}
                if set(oa) != req_oa:
                    errors.append(f"{pfx}.owner_approval keys must be exactly {sorted(req_oa)}")
                if oa.get("status") not in OWNER_APPROVAL_STATUSES:
                    errors.append(f"{pfx}.owner_approval.status invalid `{oa.get('status')}`")
                if not isinstance(oa.get("owner"), str) or not oa["owner"].strip():
                    errors.append(f"{pfx}.owner_approval.owner must be non-empty string")
                if oa.get("message") is not None and not isinstance(oa["message"], str):
                    errors.append(f"{pfx}.owner_approval.message must be string or null")
                _check_sha256_map(oa.get("approved_sha256"), f"{pfx}.owner_approval.approved_sha256", errors)
                _check_ts(oa.get("decided_at"), f"{pfx}.owner_approval.decided_at", errors, allow_null=True)

                # Strict gate ordering and digest-binding invariants
                if status == "awaiting_owner_approval":
                    if sl.get("requires_independent_review") and not _review_matches_candidates(ir, cand_sha):
                        errors.append(
                            f"{pfx} cannot enter awaiting_owner_approval without passed isolated independent_review matching non-empty artifacts.candidate_sha256"
                        )
                    if sl.get("requires_integration_review") and not _review_matches_candidates(igr, cand_sha):
                        errors.append(
                            f"{pfx} cannot enter awaiting_owner_approval without passed isolated integration_review matching non-empty artifacts.candidate_sha256"
                        )
                if status == "approved":
                    if sl.get("requires_independent_review") and not _review_matches_candidates(ir, cand_sha):
                        errors.append(f"{pfx} approved without passed isolated independent_review matching artifacts.candidate_sha256")
                    if sl.get("requires_integration_review") and not _review_matches_candidates(igr, cand_sha):
                        errors.append(f"{pfx} approved without passed isolated integration_review matching artifacts.candidate_sha256")
                    if sl.get("requires_owner_approval"):
                        if oa.get("status") != "approved" or not cand_sha or oa.get("approved_sha256") != cand_sha:
                            errors.append(f"{pfx} approved without digest-bound owner_approval matching artifacts.candidate_sha256")
                        if not oa.get("decided_at"):
                            errors.append(f"{pfx}.owner_approval.decided_at is required when approved")

            # revisions
            revs = sl.get("revisions")
            if not isinstance(revs, list):
                errors.append(f"{pfx}.revisions must be a list")
            else:
                for r_idx, rv in enumerate(revs):
                    rpfx = f"{pfx}.revisions[{r_idx}]"
                    if not isinstance(rv, dict):
                        errors.append(f"{rpfx} must be an object")
                        continue
                    req_rv = {
                        "revision_index",
                        "requested_by",
                        "requested_at",
                        "feedback",
                        "prior_candidate_sha256",
                        "prior_completed_passes",
                    }
                    if set(rv) != req_rv:
                        errors.append(f"{rpfx} keys must be exactly {sorted(req_rv)}")
                    if not _is_non_bool_int(rv.get("revision_index")) or rv["revision_index"] < 1:
                        errors.append(f"{rpfx}.revision_index must be >= 1")
                    if rv.get("requested_by") not in REVISION_REQUESTERS:
                        errors.append(f"{rpfx}.requested_by invalid `{rv.get('requested_by')}`")
                    _check_ts(rv.get("requested_at"), f"{rpfx}.requested_at", errors)
                    if not isinstance(rv.get("feedback"), str) or not rv["feedback"].strip():
                        errors.append(f"{rpfx}.feedback must be non-empty string")
                    _check_sha256_map(rv.get("prior_candidate_sha256"), f"{rpfx}.prior_candidate_sha256", errors)
                    if not _is_non_bool_int(rv.get("prior_completed_passes")) or rv["prior_completed_passes"] < 0:
                        errors.append(f"{rpfx}.prior_completed_passes must be integer >= 0")

            if "director_meta" in sl and not isinstance(sl["director_meta"], dict):
                errors.append(f"{pfx}.director_meta must be an object")

        errors.extend(_detect_dag_cycle(slices))

    # recovery (Refinement #5)
    rec = doc.get("recovery")
    active_worker_running = False
    if not isinstance(rec, dict):
        errors.append("recovery must be an object")
    else:
        req_rec = {"active_slice_id", "last_good_commit", "active_worker", "interrupted_runs", "resume_hint"}
        if set(rec) != req_rec:
            errors.append(f"recovery keys must be exactly {sorted(req_rec)}")
        asid = rec.get("active_slice_id")
        if asid is not None:
            if not _is_full_match(SLUG_RE, asid):
                errors.append(f"recovery.active_slice_id invalid `{asid}`")
            elif slices_is_list and asid not in known_slice_ids:
                errors.append(f"recovery.active_slice_id `{asid}` not found in slices")
        lgc = rec.get("last_good_commit")
        if lgc is not None and not _is_full_match(GIT_SHA_RE, lgc):
            errors.append("recovery.last_good_commit must be 7-40 hex git commit SHA or null")
        aw = rec.get("active_worker")
        if aw is not None:
            _check_worker_lease(aw, "recovery.active_worker", known_slice_ids, slices_is_list, errors)
            if isinstance(aw, dict) and aw.get("status") == "running":
                active_worker_running = True
        iruns = rec.get("interrupted_runs")
        if not isinstance(iruns, list):
            errors.append("recovery.interrupted_runs must be a list")
        else:
            for r_idx, run in enumerate(iruns):
                _check_worker_lease(run, f"recovery.interrupted_runs[{r_idx}]", known_slice_ids, slices_is_list, errors)
        if not isinstance(rec.get("resume_hint"), str) or not rec["resume_hint"].strip():
            errors.append("recovery.resume_hint must be a non-empty string")

    # plan_approval (Refinement #6)
    pa = doc.get("plan_approval")
    if not isinstance(pa, dict):
        errors.append("plan_approval must be an object")
    else:
        req_pa = {"required", "status", "owner", "current_plan_sha256", "approved_plan_sha256", "message", "decided_at"}
        if set(pa) != req_pa:
            errors.append(f"plan_approval keys must be exactly {sorted(req_pa)}")
        if not isinstance(pa.get("required"), bool):
            errors.append("plan_approval.required must be boolean")
        if pa.get("status") not in PLAN_APPROVAL_STATUSES:
            errors.append(f"plan_approval.status invalid `{pa.get('status')}`")
        if not isinstance(pa.get("owner"), str) or not pa["owner"].strip():
            errors.append("plan_approval.owner must be non-empty string")
        if pa.get("message") is not None and not isinstance(pa["message"], str):
            errors.append("plan_approval.message must be string or null")
        for hf in ("current_plan_sha256", "approved_plan_sha256"):
            hv = pa.get(hf)
            if hv is not None and not _is_full_match(SHA256_RE, hv):
                errors.append(f"plan_approval.{hf} must be 64-hex sha256 or null")
        _check_ts(pa.get("decided_at"), "plan_approval.decided_at", errors, allow_null=True)
        expected_plan_hash = compute_plan_sha256(doc)
        if pa.get("current_plan_sha256") is not None and pa["current_plan_sha256"] != expected_plan_hash:
            errors.append(
                f"plan_approval.current_plan_sha256 ({pa['current_plan_sha256']}) does not match canonical plan hash ({expected_plan_hash})"
            )
        if pa.get("status") == "approved":
            if pa.get("approved_plan_sha256") != expected_plan_hash:
                errors.append("plan_approval.approved_plan_sha256 must match canonical plan hash when status == `approved`")
            if not pa.get("decided_at"):
                errors.append("plan_approval.decided_at is required when status == `approved`")
        if pa.get("required") is True and pa.get("status") != "approved":
            if doc.get("project_status") in {"in_progress", "awaiting_owner_approval", "completed"}:
                errors.append("project cannot execute or complete while required plan_approval is not `approved`")
            if active_worker_running:
                errors.append("recovery.active_worker cannot be `running` while required plan_approval is not `approved`")
            if pa.get("status") in {"pending", "rejected"}:
                for sid, sl in slice_map.items():
                    if sl.get("status") not in PRE_PLAN_ALLOWED_SLICE_STATUSES:
                        errors.append(
                            f"slices[{sid}].status `{sl.get('status')}` is invalid before required plan_approval is approved"
                        )

    if doc.get("project_status") == "completed":
        if not slice_map:
            errors.append("project_status `completed` requires at least one slice")
        for sid, sl in slice_map.items():
            if sl.get("status") not in {"approved", "skipped"}:
                errors.append(f"project_status `completed` invalid while slices[{sid}].status is `{sl.get('status')}`")
        if isinstance(rec, dict) and rec.get("active_worker") is not None:
            errors.append("project_status `completed` requires recovery.active_worker to be null")

    # preview_exports (Refinement #4)
    pexports = doc.get("preview_exports")
    known_export_ids: set[str] = set()
    if not isinstance(pexports, list):
        errors.append("preview_exports must be a list")
    else:
        for p_idx, pe in enumerate(pexports):
            ppfx = f"preview_exports[{p_idx}]"
            if not isinstance(pe, dict):
                errors.append(f"{ppfx} must be an object")
                continue
            req_pe = {
                "export_id",
                "slice_id",
                "path",
                "non_shipping",
                "freshness_status",
                "stale_reasons",
                "preview_sha256",
                "bytes",
                "copyright_verified",
                "source_lod0_sha256",
                "source_texture_sha256",
                "component_input_sha256",
                "animation_def_sha256",
                "export_config",
                "exported_at",
            }
            if set(pe) != req_pe:
                errors.append(f"{ppfx} keys must be exactly {sorted(req_pe)}")
            eid = pe.get("export_id")
            if not _is_full_match(SLUG_RE, eid) or eid in known_export_ids:
                errors.append(f"{ppfx}.export_id invalid or duplicate `{eid}`")
            else:
                known_export_ids.add(eid)
            psid = pe.get("slice_id")
            if not isinstance(psid, str) or psid not in known_slice_ids:
                errors.append(f"{ppfx}.slice_id `{psid}` not found in slices")
            if not _is_full_match(PREVIEW_PATH_RE, pe.get("path")):
                errors.append(f"{ppfx}.path must match `_renders/preview/<name>.glb`")
            if pe.get("non_shipping") is not True:
                errors.append(f"{ppfx}.non_shipping must be true")
            if pe.get("freshness_status") not in PREVIEW_FRESHNESS:
                errors.append(f"{ppfx}.freshness_status invalid `{pe.get('freshness_status')}`")
            if not isinstance(pe.get("stale_reasons"), list) or any(not isinstance(x, str) for x in pe["stale_reasons"]):
                errors.append(f"{ppfx}.stale_reasons must be list of strings")
            if pe.get("freshness_status") == "stale" and not pe.get("stale_reasons"):
                errors.append(f"{ppfx}.stale_reasons must be non-empty when freshness_status == `stale`")
            for hf in ("preview_sha256", "source_lod0_sha256"):
                hv = pe.get(hf)
                if hv is not None and not _is_full_match(SHA256_RE, hv):
                    errors.append(f"{ppfx}.{hf} must be 64-hex sha256 or null")
            if not _is_non_bool_int(pe.get("bytes")) or pe["bytes"] < 0:
                errors.append(f"{ppfx}.bytes must be integer >= 0")
            if not isinstance(pe.get("copyright_verified"), bool):
                errors.append(f"{ppfx}.copyright_verified must be boolean")
            _check_sha256_map(pe.get("source_texture_sha256"), f"{ppfx}.source_texture_sha256", errors)
            _check_sha256_map(pe.get("component_input_sha256"), f"{ppfx}.component_input_sha256", errors)
            _check_sha256_map(pe.get("animation_def_sha256"), f"{ppfx}.animation_def_sha256", errors)
            _check_ts(pe.get("exported_at"), f"{ppfx}.exported_at", errors, allow_null=True)
            ec = pe.get("export_config")
            if not isinstance(ec, dict):
                errors.append(f"{ppfx}.export_config must be an object")
            else:
                req_ec = {"texture_format", "max_texture_dim", "include_animations", "animations", "config_sha256"}
                if set(ec) != req_ec:
                    errors.append(f"{ppfx}.export_config keys must be exactly {sorted(req_ec)}")
                if ec.get("texture_format") not in PREVIEW_TEX_FORMATS:
                    errors.append(f"{ppfx}.export_config.texture_format invalid `{ec.get('texture_format')}`")
                if not _is_non_bool_int(ec.get("max_texture_dim")) or not (256 <= ec["max_texture_dim"] <= 2048):
                    errors.append(f"{ppfx}.export_config.max_texture_dim must be integer in [256, 2048]")
                if not isinstance(ec.get("include_animations"), bool):
                    errors.append(f"{ppfx}.export_config.include_animations must be boolean")
                anims = ec.get("animations")
                if not isinstance(anims, list) or any(not isinstance(a, str) or not a.strip() for a in anims):
                    errors.append(f"{ppfx}.export_config.animations must be list of non-empty strings")
                elif ec.get("config_sha256") != compute_export_config_sha256(ec):
                    errors.append(f"{ppfx}.export_config.config_sha256 does not match canonical export_config hash")
            if pe.get("freshness_status") == "fresh":
                if (
                    not pe.get("preview_sha256")
                    or not pe.get("source_lod0_sha256")
                    or pe.get("copyright_verified") is not True
                    or not _is_non_bool_int(pe.get("bytes"))
                    or pe["bytes"] <= 0
                    or not pe.get("exported_at")
                ):
                    errors.append(
                        f"{ppfx} marked `fresh` requires preview_sha256, source_lod0_sha256, copyright_verified=true, bytes>0, and exported_at"
                    )

        for sid, sl in slice_map.items():
            art_d = _as_dict(sl.get("artifacts"))
            peid = art_d.get("preview_export_id")
            if peid is not None and (not isinstance(peid, str) or peid not in known_export_ids):
                errors.append(f"slices[{sid}].artifacts.preview_export_id `{peid}` not found in preview_exports")

    # events
    events = doc.get("events")
    if not isinstance(events, list) or not events:
        errors.append("events must be a non-empty list")
    else:
        for e_idx, ev in enumerate(events):
            epfx = f"events[{e_idx}]"
            if not isinstance(ev, dict):
                errors.append(f"{epfx} must be an object")
                continue
            req_ev = {"at", "state_revision", "actor", "event", "slice_id", "note"}
            if set(ev) != req_ev:
                errors.append(f"{epfx} keys must be exactly {sorted(req_ev)}")
            _check_ts(ev.get("at"), f"{epfx}.at", errors)
            if not _is_non_bool_int(ev.get("state_revision")) or ev["state_revision"] < 1:
                errors.append(f"{epfx}.state_revision must be integer >= 1")
            for kf in ("actor", "event", "note"):
                if not isinstance(ev.get(kf), str) or not ev[kf].strip():
                    errors.append(f"{epfx}.{kf} must be non-empty string")
            esid = ev.get("slice_id")
            if esid is not None and (not isinstance(esid, str) or esid not in known_slice_ids):
                errors.append(f"{epfx}.slice_id `{esid}` not found in slices")

    return errors


def propagate_staleness(
    doc: dict[str, Any],
    *,
    current_baseline_sha256: dict[str, str] | None = None,
    current_external_sha256: dict[str, str] | None = None,
    current_preview_inputs: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Return `(updated_doc, invalidated_items)` after dependency-aware staleness propagation (Refinements #3, #4, #6).

    Walks slices in topological order:
    - Independent slices whose dependencies and consumed digests are unchanged stay intact.
    - Any slice whose upstream dependency is non-approved/stale or whose consumed upstream/baseline/external
      input digests differ (including deleted inputs) transitions to `status = "stale"` and marks prior
      `independent_review`, `integration_review`, and `owner_approval` as `"stale"`.
    - When required `plan_approval` becomes `"stale"` while `project_status` is executing/completed,
      transitions `project_status` back to `"awaiting_plan_approval"` so the document remains schema-valid.
    - Preview exports stay fresh during `approved`, `awaiting_owner_approval`, and `awaiting_independent_review`
      when all bound GLB/texture/component/animation/config/file digests match, and transition to `"stale"`
      immediately when any bound input or slice state diverges.
    """
    out = copy.deepcopy(doc)
    invalidated: list[str] = []
    slices = out.get("slices") or []
    by_id: dict[str, dict[str, Any]] = {s["slice_id"]: s for s in slices}

    # Topological order (Kahn's algorithm)
    in_deg = {s["slice_id"]: len(s.get("depends_on") or []) for s in slices}
    children: dict[str, list[str]] = {s["slice_id"]: [] for s in slices}
    for s in slices:
        for dep in s.get("depends_on") or []:
            children[dep].append(s["slice_id"])
    queue = [s["slice_id"] for s in slices if in_deg[s["slice_id"]] == 0]
    topo: list[str] = []
    while queue:
        nid = queue.pop(0)
        topo.append(nid)
        for ch in children[nid]:
            in_deg[ch] -= 1
            if in_deg[ch] == 0:
                queue.append(ch)
    if len(topo) != len(slices):
        raise ProjectValidationError("Cannot propagate staleness on cyclic slice graph")

    has_baseline_map = current_baseline_sha256 is not None or out.get("baseline") is not None
    baseline_hashes = (
        current_baseline_sha256
        if current_baseline_sha256 is not None
        else ((out.get("baseline") or {}).get("candidate_sha256") or {})
    )

    for sid in topo:
        sl = by_id[sid]
        if sl["status"] in {"pending", "skipped"}:
            continue

        reasons: list[str] = []
        ind = sl.get("input_digests") or {}
        consumed_up = ind.get("upstream_slices") or {}
        for dep_id in sl.get("depends_on") or []:
            dep = by_id[dep_id]
            recorded = consumed_up.get(dep_id) or {}
            if dep["status"] == "skipped":
                if recorded:
                    reasons.append(f"upstream slice `{dep_id}` was `skipped` after its artifacts were consumed")
                continue
            if dep["status"] != "approved":
                reasons.append(f"upstream slice `{dep_id}` is `{dep['status']}`")
                continue
            dep_cands = (dep.get("artifacts") or {}).get("candidate_sha256") or {}
            for path_k, old_sha in recorded.items():
                cur_sha = dep_cands.get(path_k)
                if cur_sha != old_sha:
                    reasons.append(f"upstream `{dep_id}` artifact `{path_k}` digest changed")
            if not recorded and dep_cands:
                reasons.append(f"upstream `{dep_id}` has artifacts not yet recorded in input_digests")

        if has_baseline_map:
            for b_path, old_sha in (ind.get("baseline") or {}).items():
                if baseline_hashes.get(b_path) != old_sha:
                    reasons.append(f"baseline input `{b_path}` digest changed or removed")

        if current_external_sha256 is not None:
            for e_path, old_sha in (ind.get("external_inputs") or {}).items():
                if current_external_sha256.get(e_path) != old_sha:
                    reasons.append(f"external input `{e_path}` digest changed or removed")

        if reasons:
            reason_str = "; ".join(reasons)
            changed = sl["status"] != "stale" or sl.get("stale_reason") != reason_str
            sl["status"] = "stale"
            sl["stale_reason"] = reason_str
            if sl["independent_review"]["status"] == "passed":
                sl["independent_review"]["status"] = "stale"
            if isinstance(sl.get("integration_review"), dict) and sl["integration_review"]["status"] == "passed":
                sl["integration_review"]["status"] = "stale"
            if sl["owner_approval"]["status"] == "approved":
                sl["owner_approval"]["status"] = "stale"
            if changed:
                invalidated.append(f"slice:{sid}")

    # Plan approval freshness check (Refinement #6)
    cur_plan = compute_plan_sha256(out)
    out["plan_approval"]["current_plan_sha256"] = cur_plan
    if out["plan_approval"]["status"] == "approved" and out["plan_approval"]["approved_plan_sha256"] != cur_plan:
        out["plan_approval"]["status"] = "stale"
        if out["plan_approval"]["required"] and out["project_status"] in {"in_progress", "awaiting_owner_approval", "completed"}:
            out["project_status"] = "awaiting_plan_approval"
            out["recovery"]["resume_hint"] = "Plan changed after approval; obtain updated Max plan_approval before resuming execution."
        invalidated.append("plan_approval")

    # Preview export freshness check (Refinement #4), aggregated in topological order
    effective_known_digests: dict[str, str] = dict(baseline_hashes)
    for sid in topo:
        for k, v in ((by_id[sid].get("artifacts") or {}).get("candidate_sha256") or {}).items():
            effective_known_digests[k] = v

    for pe in out.get("preview_exports") or []:
        if pe["freshness_status"] == "not_exported":
            continue
        p_reasons: list[str] = []
        owner_sl = by_id.get(pe["slice_id"])
        if owner_sl is None or owner_sl["status"] not in PREVIEW_FRESH_SLICE_STATUSES:
            st = owner_sl["status"] if owner_sl else "missing"
            p_reasons.append(f"owning slice `{pe['slice_id']}` is `{st}`")

        # Cross-check LOD0 GLB against owner slice (or baseline) LOD0 artifact if present
        if owner_sl is not None and pe.get("source_lod0_sha256"):
            owner_cands = (owner_sl.get("artifacts") or {}).get("candidate_sha256") or {}
            if pe["source_lod0_sha256"] not in owner_cands.values():
                lod0_matches = [v for k, v in owner_cands.items() if k.lower().endswith("lod0.glb")]
                if not lod0_matches:
                    lod0_matches = [v for k, v in baseline_hashes.items() if k.lower().endswith("lod0.glb")]
                if len(lod0_matches) == 1 and lod0_matches[0] != pe["source_lod0_sha256"]:
                    p_reasons.append("source LOD0 GLB digest differs from current slice/baseline LOD0 artifact")

        for map_field, label in (
            ("source_texture_sha256", "external texture"),
            ("component_input_sha256", "component input"),
            ("animation_def_sha256", "animation definition"),
        ):
            for k, old_sha in (pe.get(map_field) or {}).items():
                if k in effective_known_digests and effective_known_digests[k] != old_sha:
                    p_reasons.append(f"{label} `{k}` digest differs from current slice/baseline artifact")

        cur_in = (current_preview_inputs or {}).get(pe["export_id"])
        if cur_in is not None:
            if "source_lod0_sha256" in cur_in and cur_in["source_lod0_sha256"] != pe["source_lod0_sha256"]:
                p_reasons.append("source LOD0 GLB digest changed")
            for map_field, label in (
                ("source_texture_sha256", "external texture"),
                ("component_input_sha256", "component input"),
                ("animation_def_sha256", "animation definition"),
            ):
                if map_field in cur_in and cur_in[map_field] != pe[map_field]:
                    p_reasons.append(f"{label} digest set changed")
            if "export_config" in cur_in:
                new_cfg_sha = compute_export_config_sha256(cur_in["export_config"])
                if new_cfg_sha != pe["export_config"]["config_sha256"]:
                    p_reasons.append("export configuration changed")
            if "preview_sha256" in cur_in and cur_in["preview_sha256"] != pe["preview_sha256"]:
                p_reasons.append("preview GLB bytes on disk differ from recorded preview_sha256")
        if p_reasons:
            dedup_reasons = list(dict.fromkeys(p_reasons))
            was_fresh = pe["freshness_status"] != "stale" or pe["stale_reasons"] != dedup_reasons
            pe["freshness_status"] = "stale"
            pe["stale_reasons"] = dedup_reasons
            if was_fresh:
                invalidated.append(f"preview:{pe['export_id']}")

    return out, invalidated


def detect_interrupted_worker(doc: dict[str, Any]) -> dict[str, Any] | None:
    """Return the active worker lease if a previous run left an open `running` lease."""
    aw = (doc.get("recovery") or {}).get("active_worker")
    if isinstance(aw, dict) and aw.get("status") == "running":
        return copy.deepcopy(aw)
    return None


def recover_interrupted_worker(
    doc: dict[str, Any],
    *,
    actor: str = "exterior-director",
    note: str = "Recovered interrupted worker lease without resetting cumulative pass counters.",
) -> dict[str, Any]:
    """Close an open interrupted worker lease while preserving cumulative pass/revision accounting."""
    out = copy.deepcopy(doc)
    aw = out["recovery"].get("active_worker")
    if not isinstance(aw, dict) or aw.get("status") != "running":
        return out
    now = utc_now_iso()
    closed = copy.deepcopy(aw)
    closed["status"] = "interrupted"
    closed["ended_at"] = now
    closed["note"] = note
    out["recovery"]["interrupted_runs"].append(closed)
    out["recovery"]["active_worker"] = None
    out["recovery"]["resume_hint"] = f"Resume slice `{closed['slice_id']}` with a fresh isolated worker (prior passes preserved)."
    out["state_revision"] += 1
    out["updated_at"] = now
    out["writer_authority"]["last_writer"] = actor
    out["writer_authority"]["last_written_at"] = now
    out["events"].append({
        "at": now,
        "state_revision": out["state_revision"],
        "actor": actor,
        "event": "worker_interruption_recovered",
        "slice_id": closed["slice_id"],
        "note": note,
    })
    return out


@contextmanager
def _exclusive_state_lock(path: Path, timeout_sec: float = 5.0) -> Iterator[None]:
    """Acquire an exclusive sibling lockfile via atomic O_CREAT|O_EXCL to prevent TOCTOU races."""
    lock_path = path.parent / f".{path.name}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_sec
    fd: int | None = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"pid={os.getpid()} ts={utc_now_iso()}\n".encode("utf-8"))
            os.close(fd)
            fd = None
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise StateRevisionConflictError(
                    f"Timed out acquiring exclusive lock `{lock_path.name}` (concurrent writer active or stale lock)"
                )
            time.sleep(0.02)
        except Exception:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            raise
    try:
        yield
    finally:
        try:
            lock_path.unlink()
        except OSError:
            pass


def atomic_write_project(
    path: Path,
    doc: dict[str, Any],
    *,
    expected_revision: int | None = None,
    writer: str | None = None,
    allow_create: bool = True,
) -> None:
    """Validate and atomically persist `exterior_project.json`, enforcing sole-writer, immutability, and monotonic revision rules."""
    errs = validate_project_document(doc)
    if errs:
        raise ProjectValidationError("Refusing to write invalid exterior_project.json:\n - " + "\n - ".join(errs))

    with _exclusive_state_lock(path):
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            disk_rev = existing.get("state_revision")
            existing_wa = _as_dict(existing.get("writer_authority"))
            new_wa = _as_dict(doc.get("writer_authority"))
            sole_writer = existing_wa.get("sole_writer")
            if not isinstance(writer, str) or not writer.strip():
                raise WriterAuthorityError(
                    f"Updating existing {path.name} requires explicit `writer` matching sole_writer `{sole_writer}`"
                )
            if sole_writer is not None and writer != sole_writer:
                raise WriterAuthorityError(
                    f"Writer `{writer}` is not authorized to mutate initialized state owned by `{sole_writer}`"
                )
            if new_wa.get("sole_writer") != sole_writer or new_wa.get("initialized_by") != existing_wa.get("initialized_by"):
                raise WriterAuthorityError(
                    "writer_authority.initialized_by and writer_authority.sole_writer are immutable after initialization"
                )
            if new_wa.get("last_writer") != writer:
                raise WriterAuthorityError(
                    f"doc.writer_authority.last_writer (`{new_wa.get('last_writer')}`) must match authorized writer `{writer}`"
                )
            if expected_revision is not None and disk_rev != expected_revision:
                raise StateRevisionConflictError(
                    f"State revision conflict on {path.name}: expected {expected_revision}, found {disk_rev}"
                )
            if not _is_non_bool_int(disk_rev) or doc["state_revision"] != disk_rev + 1:
                raise StateRevisionConflictError(
                    f"Non-monotonic state_revision on {path.name}: disk={disk_rev}, new={doc['state_revision']} "
                    f"(expected {disk_rev + 1 if _is_non_bool_int(disk_rev) else 'int'})"
                )
        else:
            if not allow_create:
                raise FileNotFoundError(f"Project state file does not exist: {path}")
            if expected_revision is not None and expected_revision != 0:
                raise StateRevisionConflictError(
                    f"Expected existing revision {expected_revision}, but {path.name} does not exist"
                )
            if doc["state_revision"] != 1:
                raise StateRevisionConflictError(f"Initial state_revision must be 1, got {doc['state_revision']}")

        payload = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
        tmp_path = path.parent / f".{path.name}.{os.getpid()}.{secrets.token_hex(6)}.tmp"
        try:
            with tmp_path.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass


def _run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def inspect_existing_sandbox_baseline(worktree_dir: Path, task_dir: Path) -> dict[str, Any]:
    """Non-destructively inspect an existing sandbox task directory and verify recorded SHA-256 digests."""
    now = utc_now_iso()
    rev_proc = _run_git(worktree_dir, ["rev-parse", "--short=7", "HEAD"])
    git_commit = rev_proc.stdout.strip() if rev_proc.returncode == 0 else "0000000"
    st_proc = _run_git(worktree_dir, ["status", "--porcelain"])
    working_tree_clean = (st_proc.returncode == 0 and not st_proc.stdout.strip())

    manifest_rel = "asset_manifest.toml" if (task_dir / "asset_manifest.toml").is_file() else None
    pr_path = task_dir / "production_review.json"
    pr_rel = "production_review.json" if pr_path.is_file() else None
    ckpt_rel = "CHECKPOINT.md" if (task_dir / "CHECKPOINT.md").is_file() else None
    src_rel = "SOURCES.md" if (task_dir / "SOURCES.md").is_file() else None

    recorded_passes = 0
    verified_hash_count = 0
    hash_mismatches: list[str] = []
    candidate_sha256: dict[str, str] = {}

    if pr_path.is_file():
        pr_doc = json.loads(pr_path.read_text(encoding="utf-8"))
        if _is_non_bool_int(pr_doc.get("passes")) and pr_doc["passes"] >= 0:
            recorded_passes = pr_doc["passes"]
        sha_tbl = pr_doc.get("sha256")
        if isinstance(sha_tbl, dict):
            for rel_k, expected_hex in sorted(sha_tbl.items()):
                norm_k = str(rel_k).replace("\\", "/")
                fp = task_dir / norm_k
                if not fp.is_file():
                    hash_mismatches.append(f"missing:{norm_k}")
                    continue
                actual_hex = sha256_file(fp)
                candidate_sha256[norm_k] = actual_hex
                if actual_hex == str(expected_hex).lower():
                    verified_hash_count += 1
                else:
                    hash_mismatches.append(f"mismatch:{norm_k}")
    else:
        for pat in ("*.glb", "*.ktx2"):
            for fp in sorted(task_dir.glob(pat)):
                if fp.is_file():
                    rel_k = fp.relative_to(task_dir).as_posix()
                    candidate_sha256[rel_k] = sha256_file(fp)
                    verified_hash_count += 1

    return {
        "adopted_from_existing": True,
        "adopted_at": now,
        "git_commit": git_commit,
        "working_tree_clean": working_tree_clean,
        "manifest": manifest_rel,
        "production_review": pr_rel,
        "checkpoint_md": ckpt_rel,
        "sources_md": src_rel,
        "recorded_passes": recorded_passes,
        "verified_hash_count": verified_hash_count,
        "hash_mismatches": hash_mismatches,
        "candidate_sha256": candidate_sha256,
    }


def make_initial_project_document(
    *,
    project_id: str,
    slug: str,
    variant: str,
    quality_tier: str,
    workspace_mode: str,
    workflow_mode: str,
    queue_task_id: str | None,
    branch: str,
    task_dir: str,
    finish_mode: str,
    study_pack: dict[str, Any] | None,
    baseline: dict[str, Any] | None = None,
    slices: list[dict[str, Any]] | None = None,
    preview_exports: list[dict[str, Any]] | None = None,
    initialized_by: str = "setup_exterior_sandbox",
    last_good_commit: str | None = None,
) -> dict[str, Any]:
    """Construct a valid `state_revision = 1` `exterior_project.json` document."""
    now = utc_now_iso()
    sole_writer = "exterior-director" if workflow_mode == "directed_production" else "new-exterior"
    slice_list = list(slices or [])
    project_status = "awaiting_plan_approval" if (workflow_mode == "directed_production" and slice_list) else "initialized"
    resume_hint = (
        "Present proposed slice plan to Max for digest-bound plan approval before launching the first isolated worker."
        if project_status == "awaiting_plan_approval"
        else "Run $exterior-director to author the slice plan and request Max's approval before execution."
        if workflow_mode == "directed_production"
        else "Proceed with Stage 1 (Pass 1 neutral clay & orthographic 3-views) and stop for Max's approval."
    )
    if last_good_commit is None and isinstance(baseline, dict):
        last_good_commit = baseline.get("git_commit")

    doc: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "interface_version": INTERFACE_VERSION,
        "project_id": project_id,
        "slug": slug,
        "variant": variant,
        "quality_tier": quality_tier,
        "workspace_mode": workspace_mode,
        "workflow_mode": workflow_mode,
        "project_status": project_status,
        "state_revision": 1,
        "writer_authority": {
            "initialized_by": initialized_by,
            "sole_writer": sole_writer,
            "last_writer": initialized_by,
            "last_written_at": now,
        },
        "queue_task_id": queue_task_id,
        "branch": branch,
        "task_dir": task_dir,
        "finish_mode": finish_mode,
        "study_pack": study_pack,
        "created_at": now,
        "updated_at": now,
        "baseline": baseline,
        "plan_approval": {
            "required": workflow_mode == "directed_production",
            "status": "pending",
            "owner": "Max",
            "current_plan_sha256": None,
            "approved_plan_sha256": None,
            "message": None,
            "decided_at": None,
        },
        "recovery": {
            "active_slice_id": slice_list[0]["slice_id"] if slice_list else None,
            "last_good_commit": last_good_commit,
            "active_worker": None,
            "interrupted_runs": [],
            "resume_hint": resume_hint,
        },
        "slices": slice_list,
        "preview_exports": list(preview_exports or []),
        "events": [
            {
                "at": now,
                "state_revision": 1,
                "actor": initialized_by,
                "event": "project_adopted" if baseline else "project_initialized",
                "slice_id": None,
                "note": (
                    f"Non-destructively adopted existing baseline commit {baseline.get('git_commit')} "
                    f"({baseline.get('verified_hash_count', 0)} verified hashes)."
                    if baseline
                    else f"Initialized fresh {workflow_mode} exterior workspace on branch `{branch}`."
                ),
            }
        ],
    }
    doc["plan_approval"]["current_plan_sha256"] = compute_plan_sha256(doc)
    return doc


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and inspect B08 exterior_project.json state files.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Validate one or more exterior_project.json files.")
    p_val.add_argument("files", nargs="+", type=Path)

    p_hash = sub.add_parser("plan-hash", help="Print canonical plan SHA-256 for an exterior_project.json file.")
    p_hash.add_argument("file", type=Path)

    p_stale = sub.add_parser("check-staleness", help="Run read-only dependency & preview staleness check.")
    p_stale.add_argument("file", type=Path)

    args = parser.parse_args()
    if args.cmd == "validate":
        failed = False
        for fp in args.files:
            doc = json.loads(fp.read_text(encoding="utf-8"))
            errs = validate_project_document(doc)
            if errs:
                failed = True
                print(f"INVALID {fp} ({len(errs)} error(s)):", file=sys.stderr)
                for e in errs:
                    print(f" - {e}", file=sys.stderr)
            else:
                print(f"VALID {fp} ({doc['interface_version']}, rev={doc['state_revision']}, status={doc['project_status']})")
        return 1 if failed else 0

    if args.cmd == "plan-hash":
        doc = json.loads(args.file.read_text(encoding="utf-8"))
        print(compute_plan_sha256(doc))
        return 0

    if args.cmd == "check-staleness":
        doc = json.loads(args.file.read_text(encoding="utf-8"))
        _, invalidated = propagate_staleness(doc)
        print(json.dumps({"file": str(args.file), "invalidated": invalidated}, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
