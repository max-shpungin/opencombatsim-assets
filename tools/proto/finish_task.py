#!/usr/bin/env python3
"""Enforce Codex positive writable allowlist & read-only firewall, validate outputs, write RECEIPT.json/MD, and commit on proto/<id>.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import tomllib
from pathlib import Path

SHARED_WRITABLE_PREFIXES = (
    "prototypes/browser_harness/",
    "prototypes/ue5_harness/",
    "tools/blender/",
    "tools/proto/",
    "tools/asset_review/",
    "assets/prototypes/",
)

READ_ONLY_PREFIXES = (
    "crates/",
    "modules/",
    "tools/ci/",
    ".agents/",
    "web/",
    "data/",
    "reference_docs/",
    "reference_repos/",
)

READ_ONLY_EXACT = {
    "AGENTS.md",
    "GEMINI.md",
    "ARCHITECTURE.md",
    "Cargo.toml",
    "Cargo.lock",
    "deny.toml",
    "LICENSE",
    "LICENSE-ASSETS",
    "CONTRIBUTING.md",
    ".gitignore",
    "README.md",
    "prototypes/queue.toml",
    "docs/ASSET_PROTOTYPE_QUEUE.md",
    "docs/HANDOFF.md",
    "docs/ROADMAP_WAVES.md",
    "docs/OCS_SYSTEMS_SPEC.md",
    "docs/OCS_PARITY_MATRIX.md",
    "docs/MATURITY.md",
    "docs/roadmap.html",
}

MAX_REVIEW_PACKET_BYTES = 20 * 1024 * 1024


def run_git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        text=True,
        capture_output=True,
        check=check,
    )


def git_ref_exists(repo: Path, ref: str) -> bool:
    return run_git(repo, ["rev-parse", "--verify", "--quiet", ref], check=False).returncode == 0


def resolve_transitive_prereq_dirs(queue: dict, task_id: str) -> set[str]:
    by_id = {t["id"].upper(): t for t in queue.get("tasks", [])}
    dirs: set[str] = set()
    visited: set[str] = set()

    def dfs(tid: str) -> None:
        t = by_id.get(tid.upper())
        if not t:
            return
        for dep in t.get("depends_on_proto", []):
            du = dep.upper()
            if du not in visited and du in by_id:
                visited.add(du)
                dirs.add(by_id[du]["dir"].rstrip("/") + "/")
                dfs(du)

    dfs(task_id)
    return dirs


def is_path_permitted(rel_posix: str, writable_prefixes: tuple[str, ...]) -> bool:
    norm = rel_posix.replace("\\", "/").lstrip("./")
    if norm in READ_ONLY_EXACT or any(norm.startswith(p) for p in READ_ONLY_PREFIXES):
        return False
    return any(norm.startswith(p) for p in writable_prefixes)


def collect_touched_paths(repo: Path, base_ref: str) -> tuple[list[str], list[str]]:
    committed: set[str] = set()
    diff_committed = run_git(
        repo, ["diff", "--name-only", "--no-renames", f"{base_ref}...HEAD"], check=False
    )
    if diff_committed.returncode == 0:
        for ln in diff_committed.stdout.splitlines():
            if ln.strip():
                committed.add(ln.strip())

    working: set[str] = set()
    status = run_git(repo, ["status", "--porcelain", "-uall"])
    for ln in status.stdout.splitlines():
        if not ln.strip():
            continue
        path_part = ln[3:].strip()
        if " -> " in path_part:
            old_p, new_p = path_part.split(" -> ", 1)
            for p in (old_p.strip().strip('"'), new_p.strip().strip('"')):
                if p:
                    working.add(p)
        else:
            p = path_part.strip('"')
            if p:
                working.add(p)
    return sorted(committed), sorted(working)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate prototype boundaries/deliverables, write completion receipt, and commit on proto/<id>."
    )
    parser.add_argument("--id", dest="task_id", required=True, help="Prototype task ID (e.g. P-01)")
    parser.add_argument("--summary", required=True, help="Concise plain-English completion summary")
    parser.add_argument("--notes", default="", help="Optional plain-English owner review notes or findings")
    parser.add_argument("--repo", type=Path, default=None, help="Repository/worktree root (defaults to git toplevel)")
    parser.add_argument("--skip-validator", action="store_true", help="Skip running `ocs-runner check-asset`")
    parser.add_argument("--push", action="store_true", help="Push the proto/<id> branch to origin after committing")
    parser.add_argument("--dry-run", action="store_true", help="Validate without writing receipt or committing")
    args = parser.parse_args()

    cwd = args.repo.resolve() if args.repo else Path.cwd()
    top = run_git(cwd, ["rev-parse", "--show-toplevel"], check=False)
    if top.returncode != 0:
        print(f"ERROR: Not inside a Git repository ({cwd})", file=sys.stderr)
        return 2
    repo = Path(top.stdout.strip())

    tid = args.task_id.strip().upper()
    expected_branch = f"proto/{tid.lower()}"
    current_branch = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    if current_branch == "main":
        print("ERROR: Refusing to commit prototype work directly on `main`.", file=sys.stderr)
        return 2
    if current_branch != expected_branch:
        print(
            f"ERROR: Current branch is `{current_branch}`, expected `{expected_branch}` for task {tid}.",
            file=sys.stderr,
        )
        return 2

    base_ref = "origin/main" if git_ref_exists(repo, "refs/remotes/origin/main") else "main"
    if not git_ref_exists(repo, base_ref):
        base_ref = "HEAD"
    base_sha = run_git(repo, ["rev-parse", "--short", base_ref]).stdout.strip()

    queue_path = repo / "prototypes" / "queue.toml"
    if not queue_path.is_file():
        print("ERROR: Missing prototypes/queue.toml", file=sys.stderr)
        return 2
    queue = tomllib.loads(queue_path.read_text(encoding="utf-8"))
    task = next((t for t in queue.get("tasks", []) if t["id"].upper() == tid), None)
    if task is None:
        print(f"ERROR: Task `{tid}` not found in prototypes/queue.toml", file=sys.stderr)
        return 2

    task_prefix = task["dir"].rstrip("/") + "/"
    active_writable = (task_prefix, *SHARED_WRITABLE_PREFIXES)
    prereq_dirs = tuple(sorted(resolve_transitive_prereq_dirs(queue, tid)))
    branch_writable = (*active_writable, *prereq_dirs)

    # 1. Enforce positive writable allowlist + Read-Only Firewall (no renames bypass)
    committed, working = collect_touched_paths(repo, base_ref)
    violations = sorted(
        {p for p in committed if not is_path_permitted(p, branch_writable)}
        | {p for p in working if not is_path_permitted(p, active_writable)}
    )
    if violations:
        print(
            "ERROR: Read-Only Firewall violation! Codex prototype branches may ONLY write inside "
            f"`{task_prefix}` and shared prototype/tooling paths ({', '.join(SHARED_WRITABLE_PREFIXES)}):",
            file=sys.stderr,
        )
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 3

    task_dir = repo / task["dir"]
    if not task_dir.is_dir():
        print(f"ERROR: Expected task directory does not exist: {task['dir']}", file=sys.stderr)
        return 3

    # 2. Validate asset_manifest.toml when required or present
    manifest_path = task_dir / "asset_manifest.toml"
    manifest_validated = False
    validator_output = None
    if task.get("requires_asset_manifest") and not manifest_path.is_file():
        print(f"ERROR: Missing required asset manifest: {task['dir']}/asset_manifest.toml", file=sys.stderr)
        return 3
    if manifest_path.is_file() and not args.skip_validator:
        proc = subprocess.run(
            [
                "cargo",
                "run",
                "--quiet",
                "--release",
                "-p",
                "ocs-runner",
                "--",
                "check-asset",
                "--manifest",
                str(manifest_path),
                "--json",
            ],
            cwd=str(repo),
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            print(
                f"ERROR: `ocs-runner check-asset` failed for {manifest_path}:\n{proc.stderr}\n{proc.stdout}",
                file=sys.stderr,
            )
            return 4
        manifest_validated = True
        try:
            validator_output = json.loads(proc.stdout)
        except json.JSONDecodeError:
            validator_output = {"raw": proc.stdout.strip()}

    # 3. Verify review_packet.html when required
    review_path = task_dir / "review_packet.html"
    review_bytes = None
    if task.get("requires_review_packet"):
        if not review_path.is_file():
            print(f"ERROR: Missing required review packet: {task['dir']}/review_packet.html", file=sys.stderr)
            return 3
        review_bytes = review_path.stat().st_size
        if review_bytes > MAX_REVIEW_PACKET_BYTES:
            print(
                f"ERROR: {review_path} exceeds 20 MB ceiling ({review_bytes / (1024 * 1024):.2f} MB)",
                file=sys.stderr,
            )
            return 3
        html_text = review_path.read_text(encoding="utf-8", errors="ignore")
        if "<select" in html_text.lower():
            print(f"ERROR: {review_path} must not use native <select> elements", file=sys.stderr)
            return 3

    completed_utc = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    all_touched = sorted(set(committed) | set(working) | {f"{task['dir']}/RECEIPT.json", f"{task['dir']}/RECEIPT.md"})
    receipt = {
        "schema_version": 1,
        "task_id": tid,
        "title": task["title"],
        "asset_class": task.get("asset_class"),
        "branch": current_branch,
        "base_main_sha": base_sha,
        "completed_utc": completed_utc,
        "status": "completed",
        "manifest_validated": manifest_validated,
        "review_packet_path": f"{task['dir']}/review_packet.html" if review_bytes is not None else None,
        "review_packet_bytes": review_bytes,
        "summary": args.summary.strip(),
        "owner_notes": args.notes.strip(),
        "validator_summary": validator_output,
        "touched_files": all_touched,
    }

    receipt_md_lines = [
        f"# Prototype Completion Receipt — {tid}: {task['title']}",
        "",
        "- **Status**: `completed`",
        f"- **Branch**: `{current_branch}` (base `main` @ `{base_sha}`)",
        f"- **Completed (UTC)**: `{completed_utc}`",
        f"- **Asset Class**: `{task.get('asset_class')}`",
        f"- **Validator (`check-asset`)**: `{'PASSED' if manifest_validated else 'N/A / skipped'}`",
        f"- **Review Packet**: `{receipt['review_packet_path']}` ({review_bytes / 1024:.1f} KB)" if review_bytes is not None else "- **Review Packet**: `None`",
        "",
        "## Plain-English Summary",
        receipt["summary"],
        "",
    ]
    if receipt["owner_notes"]:
        receipt_md_lines.extend(["## Owner Notes & Findings", receipt["owner_notes"], ""])
    receipt_md_lines.append("## Files Recorded on Branch")
    for fp in receipt["touched_files"]:
        receipt_md_lines.append(f"- `{fp}`")
    receipt_md_lines.append("")

    if args.dry_run:
        print(json.dumps(receipt, indent=2))
        return 0

    (task_dir / "RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    (task_dir / "RECEIPT.md").write_text("\n".join(receipt_md_lines), encoding="utf-8")

    # Stage & commit cleanly on proto/<id>
    run_git(repo, ["add", "-A"])
    staged = run_git(repo, ["diff", "--cached", "--name-only", "--no-renames"]).stdout.splitlines()
    staged_violations = [p for p in staged if not is_path_permitted(p, active_writable)]
    if staged_violations:
        run_git(repo, ["reset"], check=False)
        print("ERROR: Staged Read-Only Firewall violation detected and aborted:", file=sys.stderr)
        for v in staged_violations:
            print(f"  - {v}", file=sys.stderr)
        return 3

    commit_msg = f"proto({tid.lower()}): {task['title']} [receipt]"
    commit_proc = run_git(repo, ["commit", "-m", commit_msg], check=False)
    if commit_proc.returncode != 0:
        print(f"ERROR: git commit failed:\n{commit_proc.stderr}\n{commit_proc.stdout}", file=sys.stderr)
        return 5

    commit_sha = run_git(repo, ["rev-parse", "--short", "HEAD"]).stdout.strip()
    if args.push:
        push_proc = run_git(repo, ["push", "-u", "origin", current_branch], check=False)
        if push_proc.returncode != 0:
            print(f"ERROR: git push failed:\n{push_proc.stderr}", file=sys.stderr)
            return 5

    print(f"COMPLETED {tid} on `{current_branch}` @ {commit_sha}")
    print(f"  Receipt: {task['dir']}/RECEIPT.json & {task['dir']}/RECEIPT.md")
    if review_bytes is not None:
        print(f"  Review:  {task['dir']}/review_packet.html ({review_bytes / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
