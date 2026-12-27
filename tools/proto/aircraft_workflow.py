# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only aircraft skill routing and maintenance signals for the coordinator."""
import json
from pathlib import Path
import subprocess
import sys

QUALITY = Path(__file__).resolve().parents[1] / "asset_quality"


def skills_for(task):
    kind = task.get("asset_class")
    slug = task["id"]
    if task.get("stage") in ("audit", "acceptance", "baseline"):
        routes = {"f5-cockpit-audit": ["review-cockpit"],
                  "f5-exterior-audit": ["review-exterior"],
                  "f5-family-fit": ["review-cockpit", "review-exterior"]}
        return ["inspect-unreal", *routes.get(slug, [])]
    authoring = ["aircraft-modeling", "aircraft-texturing", "inspect-unreal"]
    if kind == "cockpit":
        return ["prepare-cockpit", *authoring, "review-cockpit"]
    if kind == "airframe" or (task.get("stage") == "source" and "exterior" in slug):
        return [*authoring, "review-exterior"]
    return []


def worktrees(repo):
    out = subprocess.run(["git", "worktree", "list", "--porcelain", "-z"],
                         cwd=repo, capture_output=True, check=True)
    for field in out.stdout.decode("utf-8").split("\0"):
        if field.startswith("worktree "):
            yield Path(field.removeprefix("worktree "))


def history(roots):
    """Collapse identical or strictly older copies. Never guess between divergent logs."""
    sys.path.insert(0, str(QUALITY))
    import defect_log
    logs = {}
    conflicts = set()
    errors = []
    for root in roots:
        directory = root / "prototypes"
        for path in sorted(directory.glob("*/defects.jsonl")):
            try:
                if not path.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Log leaves the worktree")
                rows = defect_log.read_log(path)
                task = rows[0]["task"]
                if task in logs:
                    old_path, old = logs[task]
                    common = min(len(rows), len(old))
                    if old[:common] != rows[:common]:
                        conflicts.add(task)
                        errors.append(f"Conflicting histories for {task}: {old_path} and {path}")
                        continue
                    if len(rows) <= len(old):
                        continue
                logs[task] = path, rows
            except (OSError, ValueError, KeyError, TypeError) as exc:
                errors.append(f"{path}: {exc}")
    for task in conflicts:
        logs.pop(task)
    summary = defect_log.summarize([entry for _, rows in logs.values() for entry in rows])
    return {"logs": {k: str(p) for k, (p, _) in logs.items()},
            "cases": summary["cases"], "states": summary["states"],
            "recurring_families": sorted(summary["recurring_families"]),
            "maintenance_cases": sorted({(s["task"], s["case_id"]) for s in summary["signals"]}),
            "errors": errors}


def context(repo):
    try:
        return history(worktrees(repo))
    except (OSError, ImportError, ValueError, subprocess.CalledProcessError) as exc:
        return {"errors": [f"Aircraft history unavailable: {exc}"]}


if __name__ == "__main__":
    report = context(Path(__file__).resolve().parents[2])
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if report["errors"] else 0)
