#!/usr/bin/env python3
"""Claim the next actionable prototype task from queue.toml on a clean proto/<id> branch.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import aircraft_workflow
from sync_visual_refs import verify_pack_on_disk
from production import PROFILES, accepted_task_ids, branch_for, matches_task_id, queue_errors
from scratch_hygiene import scan_repo_renders
from ue5_env import resolve_ue5_root


def run_git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        text=True, encoding="utf-8", errors="replace",
        capture_output=True,
        check=check,
    )


def git_ref_exists(repo: Path, ref: str) -> bool:
    proc = run_git(repo, ["rev-parse", "--verify", "--quiet", ref], check=False)
    return proc.returncode == 0


def main_ref(repo: Path) -> str:
    """Keep unpublished local governance. Never silently drop a divergent main."""
    if not git_ref_exists(repo, "origin/main"):
        return "main"
    if not git_ref_exists(repo, "main"):
        return "origin/main"
    for newer, older in (("main", "origin/main"), ("origin/main", "main")):
        if run_git(repo, ["merge-base", "--is-ancestor", older, newer], False).returncode == 0:
            return newer
    raise RuntimeError("Local and remote main have diverged. Reconcile governance before claiming.")


def completed_receipt(repo: Path, ref: str, task: dict) -> bool:
    raw = run_git(repo, ["show", f"{ref}:{task['dir']}/RECEIPT.json"], False)
    if raw.returncode:
        return False
    try:
        data = json.loads(raw.stdout)
    except json.JSONDecodeError:
        return False
    return (isinstance(data, dict) and data.get("status") == "completed"
            and str(data.get("task_id")).casefold() in accepted_task_ids(task)
            and ("stage" not in task or data.get("delivery_stage") == task["stage"])
            and isinstance(data.get("production_review"), dict)
            and data["production_review"].get("decision") == "accepted")


def load_queue_toml(repo: Path, base_ref: str, prefer_local: bool = False) -> dict:
    for rel in ("queue.toml", "prototypes/queue.toml"):
        local_q = repo / rel
        if prefer_local and local_q.is_file():
            return tomllib.loads(local_q.read_text(encoding="utf-8"))
        show = run_git(repo, ["show", f"{base_ref}:{rel}"], check=False)
        if show.returncode == 0 and show.stdout.strip():
            return tomllib.loads(show.stdout)
        if local_q.is_file():
            return tomllib.loads(local_q.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"Missing queue.toml (or prototypes/queue.toml) on {base_ref} and locally")


def check_wave_gate(repo: Path, base_ref: str, task: dict) -> tuple[bool, str | None]:
    gate_wave = task.get("gate_wave")
    gate_file = task.get("gate_file")
    gate_regex = task.get("gate_regex")
    if not gate_wave or not gate_file or not gate_regex:
        return True, None
    show = run_git(repo, ["show", f"{base_ref}:{gate_file}"], check=False)
    if show.returncode != 0:
        return False, f"waiting on {gate_wave} ({gate_file} not found on {base_ref})"
    if re.search(gate_regex, show.stdout):
        return True, None
    return False, f"waiting on {gate_wave} (pattern `{gate_regex}` not yet in {gate_file} on {base_ref})"


def evaluate_queue(repo: Path, base_ref: str, queue: dict) -> tuple[list[dict], dict[str, bool]]:
    tasks = queue.get("tasks", [])
    completed: dict[str, bool] = {}
    statuses: list[dict] = []

    refs = set(run_git(repo, ["for-each-ref", "--format=%(refname)", "refs/heads/proto",
                              "refs/remotes/origin/proto"]).stdout.splitlines())
    integrated = set(run_git(repo, ["ls-tree", "-r", "--name-only", base_ref, "prototypes"]).stdout.splitlines())
    for task in tasks:
        tid = task["id"]
        branch = branch_for(task)
        existing = [r for r in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}") if r in refs]
        # The 15 historical branches were imported into main at the repository split.
        is_done = task.get("status") == "done"
        rec_ref = None
        if not is_done and f"{task['dir']}/RECEIPT.json" in integrated:
            is_done = completed_receipt(repo, base_ref, task)
        if not is_done:
            rec_ref = next((r for r in existing if completed_receipt(repo, r, task)), None)
            is_done = rec_ref is not None
        completed[tid] = is_done
        statuses.append({
            "task": task,
            "id": tid,
            "branch": branch,
            "existing": existing,
            "completed": is_done,
            "receipt_ref": rec_ref,
            "state": "completed" if is_done else "pending",
            "reason": f"completed receipt on {rec_ref}" if rec_ref else ("marked done in queue.toml" if is_done else None),
        })

    for entry in statuses:
        if entry["completed"]:
            continue
        task = entry["task"]
        missing_deps = [d for d in task.get("depends_on_proto", []) if not completed.get(d, False)]
        gate_ok, gate_msg = check_wave_gate(repo, base_ref, task)
        if missing_deps or not gate_ok:
            reasons = []
            if missing_deps:
                reasons.append(f"waiting on prototype prerequisite(s): {', '.join(missing_deps)}")
            if not gate_ok and gate_msg:
                reasons.append(gate_msg)
            entry["state"] = "gated_wave" if (not gate_ok and not missing_deps) else "blocked_proto_dep"
            entry["reason"] = "; ".join(reasons)
            continue
        entry["state"] = "resume" if entry["existing"] else "ready"
        entry["reason"] = "preserve unfinished branch" if entry["existing"] else "ready to claim"

    return statuses, completed


def resolve_transitive_prereqs(statuses: list[dict], task_id: str) -> list[dict]:
    by_id = {e["id"]: e for e in statuses}
    ordered: list[dict] = []
    visited: set[str] = set()

    def dfs(tid: str) -> None:
        entry = by_id.get(tid)
        if not entry:
            return
        for dep in entry["task"].get("depends_on_proto", []):
            if dep not in visited:
                visited.add(dep)
                dfs(dep)
                if dep in by_id:
                    ordered.append(by_id[dep])

    dfs(task_id)
    return ordered


def merge_prereq_branches(repo: Path, prereqs: list[dict]) -> list[str]:
    merged: list[str] = []
    for dep in prereqs:
        ref = dep.get("receipt_ref")
        if not ref:
            continue
        is_anc = run_git(repo, ["merge-base", "--is-ancestor", ref, "HEAD"], check=False)
        if is_anc.returncode == 0:
            continue
        merge_proc = run_git(repo, ["merge", "--no-ff", "--no-edit", ref], check=False)
        if merge_proc.returncode != 0:
            run_git(repo, ["merge", "--abort"], check=False)
            raise RuntimeError(
                f"Failed to merge prerequisite `{dep['id']}` ({ref}) cleanly into current branch:\n"
                f"{merge_proc.stderr}\n{merge_proc.stdout}"
            )
        merged.append(f"{dep['id']} ({ref})")
    return merged


def handoffs(repo: Path, base: str, statuses: list[dict], task_id: str | None = None) -> list[dict]:
    """Collect task-local notes from each owner branch, including unmerged work."""
    notes = []
    if task_id is None:
        ledger = run_git(repo, ["show", f"{base}:DECISIONS.md"], False)
        if ledger.returncode == 0:
            notes.append({"source": f"{base}:DECISIONS.md", "text": ledger.stdout})
        replies = repo.parent / "ocs-local" / "docs" / "TRACK_B_REPLIES.md"
        if replies.is_file():
            notes.append({"source": str(replies), "text": replies.read_text(encoding="utf-8")})
    else:
        query = task_id.strip().replace("\\", "/").rstrip("/").casefold()
        statuses = [entry for entry in statuses
                    if matches_task_id(entry["task"], query)
                    or query in (entry["task"]["dir"].casefold(), Path(entry["task"]["dir"]).name.casefold())]
    files = set(run_git(repo, ["ls-tree", "-r", "--name-only", base, "prototypes"]).stdout.splitlines())
    for entry in statuses:
        name = entry["task"]["dir"] + "/TRACK_A.md"
        seen = set()
        copies = [(name, repo / name)]
        # A pending question may exist only in the task owner's linked worktree.
        if task_id is not None:
            for ref in entry["existing"]:
                if ref.startswith("refs/heads/"):
                    root = run_git(repo, ["for-each-ref", "--format=%(worktreepath)", ref]).stdout.strip()
                    if root and Path(root) != repo:
                        path = Path(root) / name
                        copies.append((str(path), path))
        for source, local in copies:
            if local.is_file():
                body = local.read_text(encoding="utf-8").strip()
                if body not in seen:
                    seen.add(body)
                    notes.append({"source": source, "text": body})
        for ref in entry["existing"] + ([base] if name in files else []):
            result = run_git(repo, ["show", f"{ref}:{name}"], False)
            body = result.stdout.strip()
            if result.returncode == 0 and body not in seen:
                seen.add(body)
                notes.append({"source": f"{ref}:{name}", "text": body})
    return notes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch origin/main, skip completed/gated tasks, and check out the next proto/<id> branch."
    )
    parser.add_argument("--repo", type=Path, default=None, help="Repository/worktree root (defaults to git toplevel)")
    parser.add_argument("--id", dest="task_id", default=None, help="Claim a specific task ID (e.g. P-01)")
    parser.add_argument("--no-fetch", action="store_true", help="Skip `git fetch origin` (offline/local test mode)")
    parser.add_argument("--dry-run", action="store_true", help="Inspect queue and print next task without switching branches")
    parser.add_argument("--allow-dirty", action="store_true", help="Compatibility flag for previews only")
    parser.add_argument("--skip-ref-check", action="store_true", help="Preview only, even if local study packs are absent")
    parser.add_argument("--local-queue", action="store_true", help="Preview working-tree queue.toml instead of base_ref (for local infra testing)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON only")
    parser.add_argument("--advice", action="store_true", help="Read-only local session recommendation")
    parser.add_argument("--handoffs", action="store_true", help="Read local Track A/B decisions and questions")
    parser.add_argument("--handoffs-task", metavar="SLUG-OR-LEGACY-ID",
                        help="With --handoffs, show only this task's TRACK_A.md notes")
    args = parser.parse_args()
    if args.handoffs_task is not None and not args.handoffs:
        parser.error("--handoffs-task requires --handoffs")
    if args.advice or args.handoffs:
        args.dry_run = args.no_fetch = True
    if not args.dry_run and (args.local_queue or args.skip_ref_check or args.allow_dirty):
        parser.error("Local queue, dirty and skipped-reference overrides are preview-only.")

    cwd = args.repo.resolve() if args.repo else Path.cwd()
    top = run_git(cwd, ["rev-parse", "--show-toplevel"], check=False)
    if top.returncode != 0:
        print(f"ERROR: Not inside a Git repository ({cwd})", file=sys.stderr)
        return 2
    repo = Path(top.stdout.strip())

    if not args.dry_run and not args.allow_dirty:
        dirty = run_git(repo, ["status", "--porcelain"]).stdout.strip()
        if dirty:
            print(
                "ERROR: Working tree is not clean. Commit/finish or stash local changes before starting the next task.\n"
                f"{dirty}",
                file=sys.stderr,
            )
            return 2

    if not args.no_fetch:
        fetch_main = run_git(repo, ["fetch", "origin", "main"], check=False)
        if fetch_main.returncode != 0:
            print(f"WARNING: `git fetch origin main` failed ({fetch_main.stderr.strip()}); using local refs.", file=sys.stderr)
        run_git(repo, ["fetch", "origin", "+refs/heads/proto/*:refs/remotes/origin/proto/*"], check=False)

    try:
        base_ref = main_ref(repo)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 2
    base_sha = run_git(repo, ["rev-parse", "--short", base_ref]).stdout.strip()

    queue = load_queue_toml(repo, base_ref, prefer_local=args.local_queue)
    errors = queue_errors(queue)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2
    statuses, _ = evaluate_queue(repo, base_ref, queue)
    if args.handoffs:
        notes = handoffs(repo, base_ref, statuses, args.handoffs_task)
        if args.json:
            print(json.dumps(notes, indent=2))
        else:
            for note in notes:
                print(note["source"], note["text"], sep="\n")
        return 0

    selected = None
    if args.task_id:
        want = args.task_id.strip()
        for entry in statuses:
            if matches_task_id(entry["task"], want):
                if entry["state"] not in ("ready", "resume"):
                    print(
                        f"ERROR: Requested task {entry['id']} is not ready (state={entry['state']}: {entry['reason']})",
                        file=sys.stderr,
                    )
                    return 3
                selected = entry
                break
        if selected is None:
            print(f"ERROR: Unknown task ID `{args.task_id}` in queue.toml", file=sys.stderr)
            return 3
    else:
        current = run_git(repo, ["branch", "--show-current"]).stdout.strip()
        selected = next((e for e in statuses if e["branch"] == current and e["state"] == "resume"), None)
        if not selected:
            selected = next((e for e in statuses if e["state"] in ("ready", "resume")), None)

    if selected is None:
        payload = {
            "status": "QUEUE_IDLE",
            "base_ref": base_ref,
            "base_sha": base_sha,
            "tasks": [
                {"id": e["id"], "state": e["state"], "reason": e["reason"]}
                for e in statuses
            ],
        }
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"QUEUE_IDLE (base {base_ref} @ {base_sha}): No actionable tasks remaining.")
            for e in statuses:
                print(f"  - {e['id']}: {e['state']} ({e['reason']})")
        return 0

    task = selected["task"]
    branch = selected["branch"]
    mode, effort, reason = PROFILES[task["profile"]]
    resume = selected["state"] == "resume"
    advice = f"{'Resume' if resume else 'Next'} {task['id']} - {task['title']} | {mode}, {effort}. {reason}"
    if args.advice and not args.json:
        print(advice)
        return 0
    if not args.dry_run:
        if resume:
            print(f"Resume {branch} in place. No branch was reset.", file=sys.stderr)
            return 3
        if run_git(repo, ["branch", "--show-current"]).stdout.strip() != "main":
            print("Start new tasks on clean main. Preserve or resume existing work first.", file=sys.stderr)
            return 3
    task_dir = repo / task["dir"]
    prereqs = resolve_transitive_prereqs(statuses, task["id"])
    merged_prereqs: list[str] = []

    ref_pack_ids = task.get("ref_packs", []) or []
    resolved_ref_packs: list[dict] = []
    missing_ref_errors: list[str] = []
    for pid in ref_pack_ids:
        ok, errs, pinfo = verify_pack_on_disk(repo, pid)
        if not ok:
            missing_ref_errors.extend([f"[{pid}] {e}" for e in errs])
        else:
            resolved_ref_packs.append(pinfo)

    if task.get("owner_study"):
        study = repo / task["owner_study"]
        if len(list(study.glob("*.png"))) < 6 or not (study / "11-00751 Diagram.pdf").is_file():
            print(f"Missing owner study for {task['id']} under {study}", file=sys.stderr)
            return 6
    if missing_ref_errors and not args.skip_ref_check:
        sync_flags = " ".join(f"--pack {pid}" for pid in ref_pack_ids)
        print(
            f"ERROR: Pre-staged 3D visual-reference pack(s) missing or incomplete for {task['id']}:\n  "
            + "\n  ".join(missing_ref_errors)
            + f"\nRun first: python tools/proto/sync_visual_refs.py {sync_flags}",
            file=sys.stderr,
        )
        return 6

    ue5_info = resolve_ue5_root() if task.get("requires_ue5") else None

    if not args.dry_run:
        if ue5_info and not ue5_info["found"]:
            print("UE 5.9 missing. Check UE5_ROOT before claiming.", file=sys.stderr)
            return 6
        run_git(repo, ["checkout", "--no-track", "-b", branch, base_ref])
        try:
            merged_prereqs = merge_prereq_branches(repo, prereqs)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 4
        task_dir.mkdir(parents=True, exist_ok=True)
    else:
        merged_prereqs = [f"{d['id']} ({d['receipt_ref']})" for d in prereqs if d.get("receipt_ref")]

    validation_cmd = (
        f"..\\ocs-local\\target\\release\\ocs-runner.exe check-asset --manifest {task['dir']}/asset_manifest.toml"
        if task.get("requires_asset_manifest")
        else None
    )
    ref_compare_cmd = (
        f"python tools/blender/render_ref_comparison.py --glb {task['dir']}/<primary>.glb "
        f"--pack {ref_pack_ids[0]} --out {task['dir']}/_renders/ref_vs_model_sheet.png"
        if ref_pack_ids and task.get("requires_asset_manifest")
        else None
    )
    exterior_check_cmd = (
        f"python tools/proto/verify_exterior.py --manifest {task['dir']}/asset_manifest.toml"
        if task.get("requires_asset_manifest") and task.get("asset_class") == "airframe"
        else None
    )
    review_cmd = None
    if task.get("requires_review_packet"):
        review_cmd = (
            f"python tools/asset_review/build_review_packet.py --manifest {task['dir']}/asset_manifest.toml "
            f"--require-ue5 --ue5-shot {task['dir']}/evidence/ue5.png --out {task['dir']}/review_packet.html"
        )
    finish_cmd = f"python tools/proto/finish_task.py --id {task['id']} --summary \"<plain-English summary>\""
    scratch_report = scan_repo_renders(repo)

    skills = aircraft_workflow.skills_for(task)
    brief = {
        "status": "RESUME" if resume else ("DRY_RUN" if args.dry_run else "CLAIMED"),
        "project_skills": skills,
        "aircraft_history": aircraft_workflow.context(repo) if skills else None,
        "advice": advice,
        "contract": task,
        "guides": ["ART_DIRECTION.md", "ASSET_CONTRACTS.md", "SESSION_GUIDE.md", "DECISIONS.md"]
                  + (["F5_PLAN.md"] if task.get("stage") else [])
                  + (["EXTERIOR_PLAYBOOK.md"] if task.get("asset_class") == "airframe" else []),
        "id": task["id"],
        "legacy_id": task.get("legacy_id"),
        "title": task["title"],
        "branch": branch,
        "base_ref": base_ref,
        "base_sha": base_sha,
        "merged_prereqs": merged_prereqs,
        "dir": task["dir"],
        "asset_class": task.get("asset_class"),
        "summary": task.get("summary"),
        "spec_control_ids": task.get("spec_control_ids"),
        "ref_packs": resolved_ref_packs,
        "ue5_scope": task.get("ue5_scope"),
        "ue5_environment": ue5_info,
        "deliverables": task.get("deliverables", []),
        "acceptance_criteria": task.get("acceptance_criteria", []),
        "ref_compare_cmd": ref_compare_cmd,
        "exterior_check_cmd": exterior_check_cmd,
        "validation_cmd": validation_cmd,
        "review_cmd": review_cmd,
        "finish_cmd": finish_cmd,
        "scratch_renders": scratch_report,
        "queue_overview": [
            {
                "id": e["id"],
                "legacy_id": e["task"].get("legacy_id"),
                "state": e["state"],
                "reason": e["reason"],
            }
            for e in statuses
        ],
    }

    if args.json:
        print(json.dumps(brief, indent=2))
    else:
        mode = "RESUME IN PLACE" if resume else ("DRY-RUN PREVIEW" if args.dry_run else "CLAIMED & CHECKED OUT")
        print(f"=== OpenCombatSim Prototype Assignment ({mode}) ===")
        print(f"Task:       {brief['id']} — {brief['title']}")
        print(f"Branch:     {brief['branch']} (from {base_ref} @ {base_sha})")
        print(f"Directory:  {brief['dir']}")
        if skills:
            print("Relevant steps in SESSION_GUIDE.md — " + ", ".join(skills))
            history = brief["aircraft_history"]
            for name, path in history.get("logs", {}).items():
                print(f"Coordinator history for {name} — {path}")
            for problem in history["errors"]:
                print(f"Unverified review history — {problem}")
        print(advice)
        print(f"Contract:   {task['quality_tier']}, up to {task['max_passes']} passes")
        print(f"Signature:  {task['signature']}")
        if task.get("stage"):
            print(f"Read F5_PLAN.md for the {task['stage']} handoff and limits.")
        for key in ("inventory", "reference_plan", "owner_study", "decisions", "report", "measurements",
                    "seat_count", "required_display_materials"):
            if key in task:
                print(f"{key}: {task[key]}")
        print(f"Class:      {brief['asset_class']}")
        print(f"Goal:       {brief['summary']}")
        if brief.get("spec_control_ids"):
            print(f"Spec Scope: {', '.join(brief['spec_control_ids'])}")
        if resolved_ref_packs:
            print("Visual & Dimensional Reference Packs (READ & INSPECT BEFORE MODELING):")
            for rp in resolved_ref_packs:
                print(f"  - [{rp['pack_id']}] SPEC_SHEET:        {rp['spec_sheet']}")
                print(f"  - [{rp['pack_id']}] CONTROL_INVENTORY: {rp['control_inventory']}")
                print(f"  - [{rp['pack_id']}] VIEWS ({rp['view_count']} imgs):   {rp['views_dir']}")
        if ue5_info is not None:
            print(f"UE5 Scope:  {task.get('ue5_scope', 'unspecified')}")
            if ue5_info["found"]:
                print(f"UE5 Root:   {ue5_info['ue5_root']} (via {ue5_info['source']})")
                print(f"  - Editor: {ue5_info['editor_cmd']}")
                print(f"  - Build:  {ue5_info['build_bat']}")
                print(f"  - RunUAT: {ue5_info['run_uat_bat']}")
            else:
                print(f"UE5 Root:   NOT FOUND ({ue5_info['cli_policy']})")
        print("Deliverables:")
        for d in brief["deliverables"]:
            print(f"  - {d}")
        print("Acceptance Criteria:")
        for c in brief["acceptance_criteria"]:
            print(f"  - {c}")
        if ref_compare_cmd:
            print(f"Self-Check: {ref_compare_cmd}")
        if exterior_check_cmd:
            print(f"Ext-Check:  {exterior_check_cmd}")
        if validation_cmd:
            print(f"Validate:   {validation_cmd}")
        if review_cmd:
            print(f"Portability: {review_cmd}")
        print(f"Finish:     {finish_cmd}")
        if scratch_report["over_budget"]:
            over_s = ", ".join(f"{e['dir']} ({e['gib']} GiB)" for e in scratch_report["over_budget"])
            print(f"WARNING:    Scratch `_renders/` exceeds {scratch_report['budget_gib_per_task']} GiB budget: {over_s}")
        print("Queue Status:")
        for e in statuses:
            marker = ">>" if e["id"] == task["id"] else "  "
            print(f" {marker} {e['id']}: {e['state']} ({e['reason']})")

    return 0


if __name__ == "__main__":
    # Redirected Windows output can default to cp1252 even in a UTF-8 PowerShell session.
    # Track A notes contain mathematical symbols and must survive a pipe intact.
    if sys.platform == "win32" and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
