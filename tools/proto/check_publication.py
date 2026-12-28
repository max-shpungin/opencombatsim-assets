"""Read-only preflight for an explicitly approved, squashed Track B publication.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tomllib

from production import branch_for, require

LIMIT = 50 * 1024**2


def check(repo, task_id, revision):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=repo)

    base = git("rev-parse", "refs/heads/main").decode().strip()
    tip = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    parents = git("show", "-s", "--format=%P", tip).decode().strip()
    require(parents == base, "Expected one commit with current main as its only parent")
    tasks = tomllib.loads(git("show", base + ":queue.toml").decode())["tasks"]
    task = next((t for t in tasks if t["id"] == task_id), None)
    require(task and branch_for(task).startswith("proto/"), "Expected a queued proto task")
    prefix = task["dir"].rstrip("/") + "/"
    files = {}
    for entry in git("ls-tree", "-rlz", tip, "--", prefix).split(b"\0")[:-1]:
        meta, path = entry.decode().split("\t", 1)
        mode, kind, oid, size = meta.split()
        require(kind == "blob" and mode in {"100644", "100755"}, f"Unexpected file type {path}")
        require(int(size) < LIMIT, f"File reaches 50 MiB: {path}")
        files[path.removeprefix(prefix)] = (oid, int(size))

    def read(name):
        return git("cat-file", "blob", files[name][0])

    changed = git("diff", "--name-only", "--no-renames", "-z", base, tip).decode().split("\0")[:-1]
    require(all(p.startswith(prefix) and p[len(prefix):] in files for p in changed),
            "Publish one task only, without deletions")
    receipt = json.loads(read("RECEIPT.json"))
    review = json.loads(read("production_review.json"))
    require(receipt["task_id"] == review["task_id"] == task_id
            and receipt["branch"] == branch_for(task) and receipt["base_main_sha"] == base
            and receipt["status"] == "completed" and review["decision"] == "accepted"
            and receipt["production_review"] == review, "Incomplete or mismatched receipt")
    require(sorted(receipt["touched_files"]) == sorted(changed), "Stale receipt inventory")
    require("RECEIPT.md" in files and "RECEIPT.json" in files, "Missing receipts")
    hashes = review["sha256"]
    if task.get("requires_asset_manifest"):
        manifest = tomllib.loads(read("asset_manifest.toml").decode())
        require(receipt["manifest_validated"] is True and manifest["primary_file"] in hashes,
                "Missing validated primary asset")
    if task.get("requires_review_packet"):
        require(files["review_packet.html"][1] == receipt["review_packet_bytes"], "Stale packet size")
    if "owner_approval" in task:
        gate, approval = task["owner_approval"], review["owner_approval"]
        require(approval["decision"] == "approved" and approval["owner"] == gate["owner"]
                and approval["master_sha256"] == hashes[gate["master"]], "Missing master approval")
    if "pass_review_owner" in task:
        passes = review["pass_approvals"]
        require(len(passes) == task["max_passes"] and all(
            p["decision"] == "approved" and p["owner"] == task["pass_review_owner"]
            and p["pass"] == i and p["ue_captures"]
            and all(hashes[k] == v for k, v in p["ue_captures"].items())
            for i, p in enumerate(passes, 1))
            and passes[-1]["candidate_sha256"] == hashes[manifest["primary_file"]],
            "Missing pass approval")
    for name in files:
        require("_renders" not in name.split("/") and Path(name).name != "CHECKPOINT.md",
                f"Local work only: {name}")
        if name.startswith("evidence/") or name.lower().endswith((".glb", ".ktx2", ".wav")):
            require(name in hashes, f"Unreviewed evidence or asset: {name}")
    for name, digest in hashes.items():
        require(hashlib.sha256(read(name)).hexdigest() == digest, f"Stale digest: {name}")
    sizes = [files[p[len(prefix):]][1] for p in changed]
    return dict(branch=branch_for(task), commit=tip, main=base, files=len(sizes),
                bytes=sum(sizes), largest_bytes=max(sizes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True)
    parser.add_argument("--commit", default="HEAD")
    args = parser.parse_args()
    try:
        print(json.dumps(check(Path.cwd(), args.id, args.commit), indent=2))
    except (KeyError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(f"Publication blocked: {exc}")
