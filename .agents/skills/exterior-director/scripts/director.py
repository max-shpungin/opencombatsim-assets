# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""One supervisor transition at a time. Without --apply REV every operation is read-only."""

import argparse
import copy
import json
import os
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parent


def _git_common_parent(path: Path) -> Path | None:
    cand = path if path.is_dir() else path.parent
    if not cand.exists():
        return None
    proc = subprocess.run(
        ["git", "--no-optional-locks", "rev-parse", "--git-common-dir"],
        cwd=cand,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    common = (cand / proc.stdout.strip()).resolve()
    return common.parent if common.name == ".git" else None


def _peek_cli_path(flag: str) -> Path | None:
    for idx, arg in enumerate(sys.argv[1:]):
        if arg == flag and idx + 2 < len(sys.argv):
            return Path(sys.argv[idx + 2])
        if arg.startswith(flag + "="):
            return Path(arg.split("=", 1)[1])
    return None


def resolve_repo(explicit_repo: Path | None = None, task: Path | None = None) -> Path:
    candidates: list[Path] = []
    if explicit_repo is not None:
        candidates.append(explicit_repo)
    env_repo = os.environ.get("OCS_ASSETS_REPO")
    if env_repo:
        candidates.append(Path(env_repo))
    if len(SCRIPTS.parents) >= 4:
        candidates.append(SCRIPTS.parents[3])
    cwd = Path.cwd()
    candidates.append(cwd)
    for base in (task, cwd):
        if base is not None:
            common_parent = _git_common_parent(base)
            if common_parent is not None:
                candidates.append(common_parent)
    candidates.append(Path.home() / "Projects" / "ocs-assets")

    for cand in candidates:
        if cand and (cand / "tools" / "proto" / "exterior_project.py").is_file():
            return cand.resolve()
    raise FileNotFoundError(
        "Could not locate `ocs-assets` checkout containing `tools/proto/exterior_project.py`; pass `--repo <path>` or set `OCS_ASSETS_REPO`."
    )


REPO = resolve_repo(_peek_cli_path("--repo"), _peek_cli_path("--task"))
for _p in (str(REPO / "tools" / "proto"), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import exterior_project as ep  # noqa: E402
from evidence import exterior_summary, freeze, hashes, refresh, require  # noqa: E402
from plans import WRITER, check, initialize, propose, queue_row, workspace  # noqa: E402

WORK = "slice_worker"
VISUAL = "independent_reviewer"
FIT = "integration_reviewer"
GATES = {VISUAL: "independent_review", FIT: "integration_review"}
COMMANDS = ("status", "propose", "approve-plan", "start", "submit", "review", "approve", "revise",
            "recover", "sync", "policy", "propose-rebuild", "handoff")


def message(data):
    value = data["message"]
    require(isinstance(value, str) and value.strip(), "Record the actual decision or feedback")
    return value


def policy(sl, role):
    require(role in ep.WORKER_ROLES, f"Unknown role: {role!r}")
    return sl["worker_policy" if role == WORK else "reviewer_policy"]


def candidate_id(sl):
    return ep.canonical_json_sha256(sl["artifacts"]["candidate_sha256"])


def queue_passes_exhausted(task, doc):
    if doc["workspace_mode"] != "production_queue":
        return False
    row = queue_row(workspace(task)[0], doc["queue_task_id"])
    return sum(s["execution_limits"]["completed_passes"] for s in doc["slices"]) >= row["max_passes"]


def owned_preview(doc, sl):
    peid = sl["artifacts"].get("preview_export_id")
    if not peid:
        return None
    return next((p for p in doc["preview_exports"] if p["export_id"] == peid), None)


def next_step(task, doc):
    if ep.detect_interrupted_worker(doc):
        return "check-lease", doc["recovery"]["active_worker"]["slice_id"]
    if doc["project_status"] == "aborted":
        return "aborted", None
    if not doc["slices"]:
        return "propose", None
    if doc["plan_approval"]["status"] != "approved":
        return "approve-plan", None
    by_id = {s["slice_id"]: s for s in doc["slices"]}
    for sid, sl in by_id.items():
        state = sl["status"]
        if state in {"approved", "skipped"}:
            continue
        if not all(by_id[d]["status"] in {"approved", "skipped"} for d in sl["depends_on"]):
            continue
        if state == "awaiting_owner_approval":
            return "approve", sid
        if state == "awaiting_independent_review":
            if sl["independent_review"]["status"] == "passed" and sl["requires_integration_review"]:
                return FIT, sid
            return VISUAL, sid
        limits = sl["execution_limits"]
        if state == "blocked" or limits["completed_passes"] >= limits["max_passes"] or queue_passes_exhausted(task, doc):
            return "blocked", sid
        return WORK, sid
    if all(s["status"] in {"approved", "skipped"} for s in by_id.values()):
        return "completed", None
    return "blocked", None


def summarize(task, doc):
    action, sid = next_step(task, doc)
    base = doc["baseline"] or {}
    result = dict(project_id=doc["project_id"], variant=doc["variant"], branch=doc["branch"],
                  revision=doc["state_revision"], status=doc["project_status"], next=action, slice_id=sid,
                  plan_sha256=ep.compute_plan_sha256(doc), study_pack=doc["study_pack"],
                  baseline_commit=base.get("git_commit"), baseline_clean=base.get("working_tree_clean"),
                  queue_task_id=doc["queue_task_id"], verified_hashes=base.get("verified_hash_count", 0),
                  active_worker=doc["recovery"]["active_worker"], slices=[])
    for s in doc["slices"]:
        item = {k: s[k] for k in ("slice_id", "title", "depends_on", "quality_tier", "status", "stale_reason",
                                  "promotion_target", "execution_limits", "requires_integration_review")}
        for key in ("worker_policy", "reviewer_policy"):
            item[key] = {k: s[key][k] for k in ("model", "reasoning_effort", "recommended_profile")}
        if s["artifacts"]["candidate_sha256"]:
            item["candidate_id"] = candidate_id(s)
        result["slices"].append(item)
    result["preview_exports"] = [{k: p[k] for k in ("path", "freshness_status", "stale_reasons")}
                                 for p in doc["preview_exports"]]
    return result


def schedule(task, doc):
    action, sid = next_step(task, doc)
    status = {"approve-plan": "awaiting_plan_approval", "approve": "awaiting_owner_approval",
              "completed": "completed", "blocked": "blocked", "propose": "initialized", "aborted": "aborted"}
    doc["project_status"] = status.get(action, "in_progress")
    doc["recovery"].update(active_slice_id=sid, resume_hint=f"Next action {action} for {sid or doc['project_id']}.")


def start(task, doc, sl, data, action):
    require(action in ep.WORKER_ROLES and data["role"] == action, f"Expected {action}")
    pol = policy(sl, action)
    require(pol["model"] and pol["reasoning_effort"], "Explicit model and effort required")
    if action == WORK:
        inputs = sl["input_digests"]
        recorded = (doc["baseline"] or {}).get("candidate_sha256", {})
        defaults = inputs["baseline"] or (recorded if sl is doc["slices"][0] else {})
        base = hashes(task, data.get("baseline", list(defaults)))
        require(all(recorded.get(k) == v for k, v in base.items()), "Baseline has changed")
        external = hashes(task, data.get("external", list(inputs["external_inputs"])))
        rebuild = sl.get("director_meta", {}).get("rebuild")
        if rebuild:
            expected = {**inputs["external_inputs"], **sl["revisions"][-1]["prior_candidate_sha256"]}
            require(all(external.get(k) == v for k, v in expected.items()), "Keep every prior rebuild input")
        inputs.update(baseline=base, external_inputs=external,
                      upstream_slices={s["slice_id"]: s["artifacts"]["candidate_sha256"].copy()
                                       for s in doc["slices"]
                                       if s["slice_id"] in sl["depends_on"] and s["status"] == "approved"})
        sl.update(status="in_progress", stale_reason=None)
        for key in GATES.values():
            if sl[key]:
                sl[key].update(status="not_started", reviewed_sha256={}, summary=None, reviewed_at=None)
        sl["owner_approval"].update(status="pending", approved_sha256={}, message=None, decided_at=None)
    else:
        sl[GATES[action]]["status"] = "in_progress"
    rev = doc["state_revision"] + 1
    doc["recovery"]["active_worker"] = dict(
        worker_id=f"b08_{doc['slug'].replace('-', '_')}_{rev}_{action}", role=action,
        slice_id=sl["slice_id"], status="running", started_at=ep.utc_now_iso(), expected_state_revision=rev,
        requested_model=pol["model"], requested_reasoning_effort=pol["reasoning_effort"],
        actual_model=None, actual_reasoning_effort=None, substitution_approved_by=None)


def charge(sl, passes, minimum):
    caps = sl["execution_limits"]
    require(type(passes) is int and passes >= minimum, "Invalid additional pass count")
    caps["completed_passes"] += passes
    require(caps["completed_passes"] <= caps["max_passes"], "Pass cap exceeded")


def close_lease(doc, sl, data, lease):
    actual = {k: data.get(k) for k in ("actual_model", "actual_reasoning_effort")}
    require(all(v is None or v == lease[k.replace("actual_", "requested_")] for k, v in actual.items()),
            "Unapproved substitution. Recover with observed settings, then update policy and reapprove plan")
    run = dict(requested_model=lease["requested_model"], requested_reasoning_effort=lease["requested_reasoning_effort"],
               **actual, substituted=False, substitution_note=None, recorded_at=ep.utc_now_iso())
    policy(sl, lease["role"])["last_execution"] = run
    sl.setdefault("director_meta", {}).setdefault("runs", []).append(
        dict(worker_id=lease["worker_id"], role=lease["role"], **run))
    doc["recovery"]["active_worker"] = None


def revise(task, doc, sl, actor, text):
    caps = sl["execution_limits"]
    now = ep.utc_now_iso()
    index = len(sl["revisions"]) + 1
    sl["revisions"].append(dict(revision_index=index, requested_by=actor, requested_at=now,
                                feedback=text, prior_candidate_sha256=sl["artifacts"]["candidate_sha256"].copy(),
                                prior_completed_passes=caps["completed_passes"]))
    if (caps["revision_attempts"] >= caps["max_revision_attempts"]
            or caps["completed_passes"] >= caps["max_passes"]
            or queue_passes_exhausted(task, doc)):
        sl["status"] = "blocked"
    else:
        caps["revision_attempts"] += 1
        sl["status"] = "revision_requested"
    if actor == "Max":
        sl["owner_approval"].update(status="revision_requested", approved_sha256={}, message=text, decided_at=now)
    else:
        sl["owner_approval"].update(status="pending", approved_sha256={}, message=None, decided_at=None)


def _restore_worker_slice_status(task, doc, sl):
    caps = sl["execution_limits"]
    if caps["completed_passes"] >= caps["max_passes"] or queue_passes_exhausted(task, doc):
        sl["status"] = "blocked"
    elif sl.get("stale_reason"):
        sl["status"] = "stale"
    elif sl["revisions"]:
        sl["status"] = "revision_requested"
    else:
        sl["status"] = "pending"


def _queue_max_passes(task, doc):
    if doc["workspace_mode"] != "production_queue":
        return None
    return queue_row(workspace(task)[0], doc["queue_task_id"])["max_passes"]


def propose_rebuild(task, doc, sl, data):
    """One bounded sandbox amendment after owner rejection. No queue exceptions."""
    caps = sl["execution_limits"]
    owner = sl["owner_approval"]
    meta = sl.setdefault("director_meta", {})
    prior = sl["artifacts"]["candidate_sha256"]
    require(doc["workspace_mode"] == "sandbox" and sl["slice_kind"] == "airframe_pass"
            and sl["status"] == "blocked" and owner["status"] == "revision_requested"
            and sl["revisions"] and sl["revisions"][-1]["requested_by"] == "Max"
            and caps["completed_passes"] == caps["max_passes"]
            and caps["revision_attempts"] < caps["max_revision_attempts"] and "rebuild" not in meta,
            "Only a rejected sandbox exterior with a remaining revision can be replanned once")
    require(data["prior_plan_sha256"] == ep.compute_plan_sha256(doc) and prior
            and data["candidate_id"] == candidate_id(sl) and hashes(task, prior) == prior,
            "Rebuild requested for a different plan or candidate")
    scopes = data["stages"]
    require(isinstance(scopes, list) and 1 <= len(scopes) <= 3 and
            all(isinstance(s, str) and s.strip() and " / " not in s for s in scopes),
            "Specify one to three internal rebuild stages")
    effort = data["reasoning_effort"]
    require(effort in ep.REASONING_EFFORTS, "Choose an available worker effort")
    meta["rebuild"] = dict(prior_plan=copy.deepcopy(doc["plan_approval"]), prior_title=sl["title"],
                           prior_limits=caps.copy(), prior_policy=copy.deepcopy(sl["worker_policy"]),
                           prior_owner=owner.copy(), prior_candidate=data["candidate_id"],
                           stages=scopes, handoffs=[], request=message(data))
    caps["max_passes"] += len(scopes)
    caps["revision_attempts"] += 1
    sl["worker_policy"]["reasoning_effort"] = effort
    sl.update(title="Rebuild: " + " / ".join(scopes), status="revision_requested")
    doc["plan_approval"].update(status="stale", current_plan_sha256=ep.compute_plan_sha256(doc),
                                approved_plan_sha256=None, decided_at=None, message=None)


def component_handoff(task, doc, sl, data, lease):
    """Freeze internal work only. This cannot request review or grant approval."""
    rebuild = sl.get("director_meta", {}).get("rebuild")
    caps = sl["execution_limits"]
    require(doc["workspace_mode"] == "sandbox" and rebuild and
            sl["status"] == "in_progress" and lease["role"] == WORK and
            caps["completed_passes"]+1 < caps["max_passes"] and data["passes"] == 1,
            "Reserve the final pass for integrated submission")
    files = data["files"]
    require(isinstance(files, list) and any(f.endswith(".glb") for f in files)
            and any(f.endswith(".py") for f in files) and any(f.endswith("/CHECKPOINT.md") for f in files),
            "Handoff needs model, source and checkpoint")
    inputs = sl["input_digests"]
    protected = set(inputs["baseline"]) | set(inputs["external_inputs"]) | set(sl["artifacts"]["candidate_sha256"])
    require(not protected.intersection(files), "Use a fresh component output directory")
    frozen = hashes(task, files)
    charge(sl, 1, 1)
    inputs["external_inputs"].update(frozen)
    rebuild["handoffs"].append(dict(worker_id=lease["worker_id"], completed_passes=caps["completed_passes"],
                                    files=frozen, note=message(data)))
    sl["status"] = "revision_requested"


def transition(task, doc, cmd, data):
    action, sid = next_step(task, doc)
    lease = ep.detect_interrupted_worker(doc)
    now = ep.utc_now_iso()
    requested = data.get("slice_id")
    sl = next((s for s in doc["slices"] if s["slice_id"] == requested), None)
    require(doc["project_status"] != "aborted", "Project aborted")
    if lease:
        require(cmd in ("submit", "review", "recover", "handoff") and requested == sid and lease["worker_id"] == data["worker_id"]
                and lease["expected_state_revision"] == doc["state_revision"], "Wrong or active worker lease")
        role = lease["role"]
        if cmd == "recover":
            if role == WORK:
                charge(sl, data["passes"], 0)
                _restore_worker_slice_status(task, doc, sl)
            else:
                sl[GATES[role]]["status"] = "not_started"
            for key in ("actual_model", "actual_reasoning_effort"):
                lease[key] = data.get(key)
            doc["recovery"]["active_worker"] = lease
            return ep.recover_interrupted_worker(doc, note=message(data))
        if cmd == "handoff":
            component_handoff(task, doc, sl, data, lease)
        elif cmd == "submit":
            if sl.get("director_meta", {}).get("rebuild"):
                require(sl["execution_limits"]["completed_passes"]+1 == sl["execution_limits"]["max_passes"]
                        and data["passes"] == 1, "Complete the internal rebuild before submitting")
            require(role == WORK and sl["status"] == "in_progress", "Only the current worker can submit")
            charge(sl, data["passes"], 1)
            freeze(task, doc, sl, data)
            sl["status"] = "awaiting_independent_review"
        else:
            require(role in GATES and data["candidate_id"] == candidate_id(sl), "Wrong reviewer or candidate")
            verdict = data["verdict"]
            require(verdict in ("passed", "changes_requested"), "Expected passed or changes_requested")
            text = message(data)
            if role == VISUAL and verdict == "passed" and sl["slice_kind"] in ("airframe_pass", "finalization"):
                text = exterior_summary(task, doc, sl, data.get("coverage"), text)
            if data.get("review_ref"):
                hashes(task, [data["review_ref"]])
                sl["artifacts"]["independent_review_ref"] = data["review_ref"]
            sl[GATES[role]].update(status=verdict, summary=text, reviewed_at=now,
                                   reviewed_sha256=sl["artifacts"]["candidate_sha256"].copy())
            if verdict == "changes_requested":
                revise(task, doc, sl, role, text)
            elif role == FIT or not sl["requires_integration_review"]:
                sl["status"] = "awaiting_owner_approval"
        close_lease(doc, sl, data, lease)
    elif cmd == "propose":
        propose(doc, data, queue_max_passes=_queue_max_passes(task, doc))
    elif cmd == "propose-rebuild":
        require(action == "blocked" and sl and requested == sid, "Select the blocked exterior")
        propose_rebuild(task, doc, sl, data)
    elif cmd == "policy":
        require(sl and sl["status"] != "approved", "Select an unfinished slice")
        pol = policy(sl, data["role"])
        require(data["model"] and data["reasoning_effort"], "Missing policy")
        pol.update(model=data["model"], reasoning_effort=data["reasoning_effort"])
        doc["plan_approval"].update(status="stale", approved_plan_sha256=None, decided_at=None, message=None,
                                    current_plan_sha256=ep.compute_plan_sha256(doc))
    elif cmd == "approve-plan":
        require(action == cmd and data["plan_sha256"] == ep.compute_plan_sha256(doc), "Wrong plan or stage")
        doc["plan_approval"].update(status="approved", approved_plan_sha256=data["plan_sha256"],
                                    decided_at=now, message=message(data))
    elif cmd == "start":
        require(sl and requested == sid, f"Expected {sid}")
        start(task, doc, sl, data, action)
    elif cmd in ("approve", "revise"):
        require(sl and (action == "approve" and sid == requested or cmd == "revise" and sl["status"] == "approved")
                and data["candidate_id"] == candidate_id(sl), "Wrong candidate or pending review")
        if cmd == "approve":
            pe = owned_preview(doc, sl)
            if pe is not None:
                require(pe["freshness_status"] == "fresh", "Cannot approve slice while owned preview is stale")
            sl["owner_approval"].update(status="approved", message=message(data), decided_at=now,
                                         approved_sha256=sl["artifacts"]["candidate_sha256"].copy())
            sl["status"] = "approved"
        else:
            revise(task, doc, sl, "Max", message(data))
    elif cmd != "sync":
        raise ValueError("No active lease")
    doc["state_revision"] += 1
    doc["updated_at"] = now
    doc["writer_authority"].update(last_writer=WRITER, last_written_at=now)
    doc["events"].append(dict(at=now, state_revision=doc["state_revision"], actor=WRITER, event=cmd,
                              slice_id=requested, note=(lease or {}).get("worker_id") or data.get("message") or cmd))
    return doc


def run(task, cmd="status", data=None, apply=None):
    task = Path(task).resolve(strict=True)
    path = task / ep.PROJECT_STATE_FILENAME
    require(not path.is_symlink() and path.resolve().parent == task, "State must be local")
    data = data or {}
    create = not path.exists()
    require(not create or cmd == "propose", "No directed state. Use propose for adoption or queue handoff")
    doc = initialize(task, data) if create else json.loads(path.read_text(encoding="utf-8"))
    rev = 0 if create else doc["state_revision"]
    require(apply is None or (cmd != "status" and apply == rev), f"Read-only status or stale revision (disk {rev})")
    check(task, doc)
    live = refresh(task, copy.deepcopy(doc))
    dirty = live != doc
    if cmd == "status":
        if not ep.detect_interrupted_worker(live):
            schedule(task, live)
    elif create:
        propose(live, data, queue_max_passes=_queue_max_passes(task, live))
        live["events"][0]["note"] += " Proposed directed plan."
        schedule(task, live)
    else:
        require(not dirty or cmd in ("sync", "recover"), "Changed bytes. Recover any active lease, then sync")
        live = transition(task, live, cmd, data)
        live = refresh(task, live)
        if cmd in ("submit", "approve"):
            sl_after = next((s for s in live["slices"] if s["slice_id"] == data.get("slice_id")), None)
            pe_after = owned_preview(live, sl_after) if sl_after else None
            if pe_after is not None:
                require(pe_after["freshness_status"] == "fresh", "Owned preview became stale after refresh")
        schedule(task, live)
    check(task, live)
    if apply is not None:
        ep.atomic_write_project(path, live, expected_revision=rev, writer=WRITER, allow_create=create)
    return dict(written=apply is not None, disk_revision=rev, refresh_pending=dirty and apply is None,
                **summarize(task, live))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--task", type=Path, required=True, help="Absolute or relative task directory")
    parser.add_argument("--repo", type=Path, default=None, help="Optional path to ocs-assets repository")
    parser.add_argument("--data", type=Path, help="JSON action inputs. Use - for standard input")
    parser.add_argument("--apply", type=int, help="Persist only against this on-disk revision (0 for creation)")
    args = parser.parse_args()
    try:
        data = None
        if args.data:
            raw = sys.stdin.buffer.read() if str(args.data) == "-" else args.data.read_bytes()
            data = json.loads(raw.decode("utf-8-sig"))
            require(isinstance(data, dict), "Expected a JSON object")
        result = run(args.task, args.command, data, args.apply)
        if args.command == "status":
            from aircraft_context import context
            result["aircraft_workflow"] = context(REPO, args.task, result["queue_task_id"])
        print(json.dumps(result, indent=2))
    except (ep.ExteriorProjectError, ValueError, KeyError, OSError, TypeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
