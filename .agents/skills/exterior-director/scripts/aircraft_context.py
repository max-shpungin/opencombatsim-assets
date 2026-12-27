# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Resolve current aircraft skills for the supervisor without changing B08 state."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

AUTHOR = ("aircraft-modeling", "aircraft-texturing", "inspect-unreal")
REVIEW = ("review-exterior",)


def main_checkout(repo):
    raw = subprocess.run(["git", "--no-optional-locks", "worktree", "list", "--porcelain", "-z"],
                         cwd=repo, capture_output=True, check=True).stdout.decode("utf-8")
    for record in raw.split("\0\0"):
        fields = record.split("\0")
        if fields[0].startswith("worktree ") and "branch refs/heads/main" in fields:
            return Path(fields[0][9:]).resolve(strict=True)
    raise ValueError("No checked-out main worktree found for aircraft skills")


def read_report(root, script, *args):
    cmd = [sys.executable, "-B", str(root / script), *map(str, args)]
    proc = subprocess.run(cmd, cwd=root, capture_output=True)
    if proc.returncode:
        raise ValueError(f"{script} failed. " + (proc.stderr or proc.stdout).decode("utf-8", "replace")[:600])
    return json.loads(proc.stdout)


def context(repo, task, task_id):
    info = dict(scope="Coordinator only. Keep history separate until blind findings.",
                task=str(task.resolve()), skills={}, errors=[])
    try:
        root = main_checkout(repo)
        info["repo"] = str(root)
        info["director"] = str(root / ".agents/skills/exterior-director/scripts/director.py")
        for name in (*AUTHOR, *REVIEW):
            path = root / ".agents" / "skills" / name / "SKILL.md"
            if not path.is_file():
                info["errors"].append(f"Missing {path}")
                continue
            info["skills"][name] = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        flow = read_report(root, "tools/proto/aircraft_workflow.py")
        info["logs"] = flow["logs"]
        info["errors"].extend(flow["errors"])
        local = task / "defects.jsonl"
        selected = flow["logs"].get(task_id)
        if local.is_file() and (not selected or not local.samefile(selected)):
            info["errors"].append("Reconcile the local task log with the selected worktree history before appending")
        if selected:
            report = read_report(root, "tools/asset_quality/defect_log.py", "maintenance", selected)
            info["maintenance"] = dict(log=selected, cases=report["cases"], active=report["active"],
                                       recurring_families=sorted(report["recurring_families"]),
                                       signals=len(report["signals"]))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        info["errors"].append(str(error))
    return info
