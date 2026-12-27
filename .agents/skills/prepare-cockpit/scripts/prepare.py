# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inventory a queued cockpit from its own worktree without claiming it. Python 3.11+."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import tomllib


def read(path):
    return tomllib.loads(path.read_text(encoding="utf-8-sig"))


def prepare(repo, slug):
    sys.path.insert(0, str(repo / "tools/proto"))
    from sync_visual_refs import verify_pack_on_disk

    matches = [t for t in read(repo / "queue.toml")["tasks"]
               if slug in (t["id"], t.get("legacy_id"))]
    if len(matches) != 1 or matches[0].get("asset_class") != "cockpit":
        raise ValueError("Expected one queued cockpit ID in the task worktree")
    task = matches[0]
    folder = (repo / task["dir"]).resolve()
    if not folder.is_relative_to(repo):
        raise ValueError("Task path leaves worktree")
    issues = []
    result = {k: task[k] for k in ("id", "dir", "stage", "seat_count", "inventory", "signature",
              "depends_on_proto", "decisions", "pass_review_owner", "max_passes", "reference_plan",
              "required_display_materials", "deliverables") if k in task}
    result["present"] = [file for file in ("SOURCES.md", "CHECKPOINT.md", "VISUAL_QA.md",
                          "production_review.json", "defects.jsonl") if (folder / file).is_file()]
    packs = {}
    for key in task.get("ref_packs", []):
        ok, errors, _ = verify_pack_on_disk(repo, key)
        target = repo / "reference_docs/visual_refs/packs" / key
        packs[key] = {"lock_verified": ok, "views": sum(
            f.is_file() for f in (target / "views").rglob("*")),
            "inventory": (target / "CONTROL_INVENTORY.md").is_file(),
            "spec": (target / "SPEC_SHEET.toml").is_file()}
        if not ok:
            issues.extend(errors or [f"Pack verification failed for {key}"])
    result["packs"] = packs
    if not packs and "SOURCES.md" not in result["present"]:
        issues.append("Establish the source record before modeling")
    if "production_review.json" in result["present"]:
        review = json.loads((folder / "production_review.json").read_bytes())
        if review.get("task_id") != task["id"]:
            issues.append("Review record does not identify this task")
        result["review_record"] = {"decision": review.get("decision"), "passes": review.get("passes"),
            "recorded_approvals": [p.get("pass") for p in review.get("pass_approvals", [])
                                   if p.get("decision") == "approved"]}
    if "defects.jsonl" in result["present"]:
        sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools/asset_quality"))
        import defect_log
        events = defect_log.read_log(folder / "defects.jsonl")
        if events[0]["task"] != task["id"]:
            issues.append("Wrong defect history for task")
        result["review_actions"] = {e["case_id"]: e["action"] for e in defect_log.brief(events)}
    path = folder / "asset_manifest.toml"
    if path.is_file():
        m = read(path)
        for key in ("asset_class", "seat_count", "quality_tier"):
            if key in task and task[key] != m.get(key):
                issues.append(f"Conflicting {key} between queue and manifest")
        result["manifest"] = {k: v for k, v in m.items() if k.startswith("max_") or k in
                              ("asset_id", "primary_file", "min_interactive_controls", "seat_count")}
        for key in ("required_node_names", "required_control_ids", "required_display_materials"):
            result["manifest"][key + "_count"] = len(m.get(key, []))
            if set(task.get(key, [])) - set(m.get(key, [])):
                issues.append(f"Queue entries missing from {key}")
        model = (folder / m["primary_file"]).resolve()
        if model.is_relative_to(folder) and model.is_file():
            result["existing_sha256"] = sha256(model.read_bytes()).hexdigest()
        else:
            issues.append("Existing manifest has no task-local candidate")
    result["issues"] = issues
    result["scope"] = "Planning only. Confirm sources, controls, approvals and actual geometry separately."
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path)
    parser.add_argument("slug")
    args = parser.parse_args()
    try:
        report = prepare(args.worktree.resolve(strict=True), args.slug)
        print(json.dumps(report, indent=2))
        if report["issues"]:
            raise SystemExit(1)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        raise SystemExit(f"Unverified plan: {exc}") from exc
