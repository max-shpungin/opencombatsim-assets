#!/usr/bin/env python3
"""Claim the next actionable prototype task from prototypes/queue.toml on a clean proto/<id> branch.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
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

from sync_visual_refs import verify_pack_on_disk
from ue5_env import resolve_ue5_root


def run_git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        text=True,
        capture_output=True,
        check=check,
    )


def git_ref_exists(repo: Path, ref: str) -> bool:
    proc = run_git(repo, ["rev-parse", "--verify", "--quiet", ref], check=False)
    return proc.returncode == 0


def branch_has_receipt(repo: Path, branch_name: str, task_dir: str) -> tuple[bool, str | None]:
    receipt_rel = f"{task_dir.rstrip('/')}/RECEIPT.json"
    for ref in (f"refs/heads/{branch_name}", f"refs/remotes/origin/{branch_name}"):
        if not git_ref_exists(repo, ref):
            continue
        check_obj = run_git(repo, ["cat-file", "-e", f"{ref}:{receipt_rel}"], check=False)
        if check_obj.returncode == 0:
            raw = run_git(repo, ["show", f"{ref}:{receipt_rel}"], check=False)
            if raw.returncode == 0:
                try:
                    data = json.loads(raw.stdout)
                    if data.get("status") == "completed":
                        return True, ref
                except json.JSONDecodeError:
                    pass
    return False, None


def load_queue_toml(repo: Path, base_ref: str, prefer_local: bool = False) -> dict:
    local_q = repo / "prototypes" / "queue.toml"
    if prefer_local and local_q.is_file():
        return tomllib.loads(local_q.read_text(encoding="utf-8"))
    show = run_git(repo, ["show", f"{base_ref}:prototypes/queue.toml"], check=False)
    if show.returncode == 0 and show.stdout.strip():
        return tomllib.loads(show.stdout)
    if not local_q.is_file():
        raise FileNotFoundError(f"Missing prototypes/queue.toml on {base_ref} and locally")
    return tomllib.loads(local_q.read_text(encoding="utf-8"))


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

    for task in tasks:
        tid = task["id"]
        branch = f"proto/{tid.lower()}"
        has_rec, rec_ref = branch_has_receipt(repo, branch, task["dir"])
        is_done = task.get("status") == "done" or has_rec
        completed[tid] = is_done
        statuses.append({
            "task": task,
            "id": tid,
            "branch": branch,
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
        entry["state"] = "ready"
        entry["reason"] = "ready to claim"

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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch origin/main, skip completed/gated tasks, and check out the next proto/<id> branch."
    )
    parser.add_argument("--repo", type=Path, default=None, help="Repository/worktree root (defaults to git toplevel)")
    parser.add_argument("--id", dest="task_id", default=None, help="Claim a specific task ID (e.g. P-01)")
    parser.add_argument("--no-fetch", action="store_true", help="Skip `git fetch origin` (offline/local test mode)")
    parser.add_argument("--dry-run", action="store_true", help="Inspect queue and print next task without switching branches")
    parser.add_argument("--allow-dirty", action="store_true", help="Allow running with uncommitted local changes")
    parser.add_argument("--skip-ref-check", action="store_true", help="Allow claiming even if visual_refs packs are not staged yet")
    parser.add_argument("--local-queue", action="store_true", help="Read working-tree prototypes/queue.toml instead of base_ref (for local infra testing)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON only")
    args = parser.parse_args()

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

    base_ref = "origin/main" if git_ref_exists(repo, "refs/remotes/origin/main") else "main"
    if not git_ref_exists(repo, base_ref):
        base_ref = "HEAD"
    base_sha = run_git(repo, ["rev-parse", "--short", base_ref]).stdout.strip()

    queue = load_queue_toml(repo, base_ref, prefer_local=args.local_queue)
    statuses, _ = evaluate_queue(repo, base_ref, queue)

    selected = None
    if args.task_id:
        want = args.task_id.strip().upper()
        for entry in statuses:
            if entry["id"].upper() == want:
                if entry["state"] != "ready":
                    print(
                        f"ERROR: Requested task {want} is not ready (state={entry['state']}: {entry['reason']})",
                        file=sys.stderr,
                    )
                    return 3
                selected = entry
                break
        if selected is None:
            print(f"ERROR: Unknown task ID `{args.task_id}` in prototypes/queue.toml", file=sys.stderr)
            return 3
    else:
        for entry in statuses:
            if entry["state"] == "ready":
                selected = entry
                break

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
        run_git(repo, ["checkout", "-B", branch, base_ref])
        try:
            merged_prereqs = merge_prereq_branches(repo, prereqs)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 4
        task_dir.mkdir(parents=True, exist_ok=True)
    else:
        merged_prereqs = [f"{d['id']} ({d['receipt_ref']})" for d in prereqs if d.get("receipt_ref")]

    validation_cmd = (
        f"cargo run --release -p ocs-runner -- check-asset --manifest {task['dir']}/asset_manifest.toml"
        if task.get("requires_asset_manifest")
        else None
    )
    ref_compare_cmd = (
        f"python tools/blender/render_ref_comparison.py --glb {task['dir']}/<primary>.glb "
        f"--pack {ref_pack_ids[0]} --out {task['dir']}/_renders/ref_vs_model_sheet.png"
        if ref_pack_ids and task.get("requires_asset_manifest")
        else None
    )
    review_cmd = (
        f"python tools/asset_review/build_review_packet.py --manifest {task['dir']}/asset_manifest.toml "
        f"--out {task['dir']}/review_packet.html"
        if task.get("requires_asset_manifest")
        else f"python tools/asset_review/build_review_packet.py --glb assets/cockpits/generic_2seat_blockout.glb "
        f"--title \"{task['id']} {task['title']}\" --out {task['dir']}/review_packet.html"
    )
    finish_cmd = f"python tools/proto/finish_task.py --id {task['id']} --summary \"<plain-English summary>\""

    brief = {
        "status": "DRY_RUN" if args.dry_run else "CLAIMED",
        "id": task["id"],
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
        "validation_cmd": validation_cmd,
        "review_cmd": review_cmd,
        "finish_cmd": finish_cmd,
        "queue_overview": [
            {"id": e["id"], "state": e["state"], "reason": e["reason"]}
            for e in statuses
        ],
    }

    if args.json:
        print(json.dumps(brief, indent=2))
    else:
        mode = "DRY-RUN PREVIEW" if args.dry_run else "CLAIMED & CHECKED OUT"
        print(f"=== OpenCombatSim Prototype Assignment ({mode}) ===")
        print(f"Task:       {brief['id']} — {brief['title']}")
        print(f"Branch:     {brief['branch']} (from {base_ref} @ {base_sha})")
        print(f"Directory:  {brief['dir']}")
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
        if validation_cmd:
            print(f"Validate:   {validation_cmd}")
        print(f"Review UI:  {review_cmd}")
        print(f"Finish:     {finish_cmd}")
        print("Queue Status:")
        for e in statuses:
            marker = ">>" if e["id"] == task["id"] else "  "
            print(f" {marker} {e['id']}: {e['state']} ({e['reason']})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
