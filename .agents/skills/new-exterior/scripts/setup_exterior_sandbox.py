#!/usr/bin/env python3
"""Create or reuse an isolated Track B sandbox git worktree for an off-queue exterior run.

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


def run_cmd(args: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def sanitize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", raw.strip().lower()).strip("-")
    if not slug:
        raise ValueError(f"Invalid aircraft slug: {raw!r}")
    return slug


def resolve_assets_repo(explicit: Path | None) -> Path:
    candidates = []
    if explicit is not None:
        candidates.append(explicit)
    candidates.extend([
        Path.cwd(),
        Path(__file__).resolve().parents[4],
        Path.home() / "Projects" / "ocs-assets",
    ])
    for cand in candidates:
        if not cand.exists():
            continue
        top = run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=cand, check=False)
        if top.returncode == 0:
            root = Path(top.stdout.strip())
            if (root / "queue.toml").is_file() and (root / "EXTERIOR_PLAYBOOK.md").is_file():
                # If run inside an existing worktree, resolve the primary common repo root
                cd = run_cmd(["git", "rev-parse", "--git-common-dir"], cwd=root, check=False)
                if cd.returncode == 0:
                    common = (root / cd.stdout.strip()).resolve()
                    if common.name == ".git" and (common.parent / "queue.toml").is_file():
                        return common.parent
                return root
    raise FileNotFoundError("Could not locate `ocs-assets` repository root; pass --repo <path>.")


def lookup_catalog_context(assets_repo: Path, slug: str) -> dict:
    tokens = [t for t in re.split(r"[-_]+", slug) if t]
    result: dict = {"queue_matches": [], "catalog_matches": []}

    qpath = assets_repo / "queue.toml"
    if qpath.is_file():
        q = tomllib.loads(qpath.read_text(encoding="utf-8"))
        for t in q.get("tasks", []):
            hay = " ".join([str(t.get("id", "")), str(t.get("title", "")), str(t.get("inventory", ""))]).lower()
            if t.get("asset_class") == "airframe" and all(tok in hay for tok in tokens):
                result["queue_matches"].append({
                    "id": t["id"],
                    "title": t.get("title"),
                    "quality_tier": t.get("quality_tier"),
                    "inventory": t.get("inventory"),
                    "signature": t.get("signature"),
                    "summary": t.get("summary"),
                    "ref_packs": t.get("ref_packs", []),
                })

    ac_path = assets_repo.parent / "ocs-local" / "data" / "catalogs" / "aircraft.toml"
    if ac_path.is_file():
        ac = tomllib.loads(ac_path.read_text(encoding="utf-8"))
        for entry in ac.get("platforms", ac.get("aircraft", [])):
            hay = " ".join([
                str(entry.get("platform_id", "")),
                str(entry.get("display_name", "")),
                str(entry.get("family", "")),
            ]).lower().replace("-", "")
            if all(tok.replace("-", "") in hay for tok in tokens):
                result["catalog_matches"].append({
                    "platform_id": entry.get("platform_id"),
                    "display_name": entry.get("display_name"),
                    "seat_count": entry.get("seat_count"),
                    "engine_count": entry.get("engine_count"),
                    "intro_year": entry.get("intro_year"),
                    "hardpoint_stations": (entry.get("airframe") or {}).get("hardpoint_stations"),
                    "has_internal_gun": (entry.get("airframe") or {}).get("has_internal_gun"),
                    "default_liveries": entry.get("default_liveries", []),
                })
    return result


def discover_study_packs(assets_repo: Path, slug: str) -> list[dict]:
    """Find any pre-staged clean-room study packs under reference_docs/visual_refs/ matching `slug`."""
    tokens = [t for t in re.split(r"[-_]+", slug) if t]
    vroot = assets_repo / "reference_docs" / "visual_refs"
    found: list[dict] = []
    if not vroot.is_dir():
        return found

    for kind, sub in (("owner_study", vroot / "owner_study"), ("official_pack", vroot / "packs")):
        if not sub.is_dir():
            continue
        for child in sorted(sub.iterdir()):
            if not child.is_dir():
                continue
            cname = child.name.lower().replace("-", "").replace("_", "")
            if not all(tok.replace("-", "").replace("_", "") in cname for tok in tokens):
                continue
            views_dir = child / "views"
            view_cnt = (
                sum(1 for f in views_dir.iterdir() if f.is_file())
                if views_dir.is_dir()
                else sum(1 for f in child.iterdir() if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg"})
            )
            found.append({
                "kind": kind,
                "pack_dir": str(child),
                "rel_from_repo": f"reference_docs/visual_refs/{sub.name}/{child.name}",
                "spec_sheet": str(child / "SPEC_SHEET.toml") if (child / "SPEC_SHEET.toml").is_file() else None,
                "sources_md": str(child / "SOURCES.md") if (child / "SOURCES.md").is_file() else None,
                "provenance_json": str(child / "PROVENANCE.json") if (child / "PROVENANCE.json").is_file() else None,
                "view_count": view_cnt,
            })
    return found


def ensure_junction(link_path: Path, target_path: Path) -> str:
    if link_path.exists():
        return "exists"
    if not target_path.is_dir():
        return "target_missing"
    if sys.platform == "win32":
        proc = run_cmd(["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)], check=False)
        return "created" if proc.returncode == 0 else f"failed:{proc.stderr.strip()}"
    link_path.symlink_to(target_path, target_is_directory=True)
    return "created"


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize or reuse an isolated Track B exterior sandbox worktree.")
    parser.add_argument("--slug", required=True, help="Short aircraft slug (e.g. mig21, f4e, f16c)")
    parser.add_argument(
        "--tier",
        default="fleet_airframe",
        choices=["hero_airframe", "fleet_airframe", "fleet_rotorcraft"],
        help="Target quality_tier budget",
    )
    parser.add_argument("--repo", type=Path, default=None, help="Path to primary ocs-assets repository")
    parser.add_argument("--dry-run", action="store_true", help="Inspect catalog matches and planned paths without creating files")
    args = parser.parse_args()

    slug = sanitize_slug(args.slug)
    slug_under = slug.replace("-", "_")
    assets_repo = resolve_assets_repo(args.repo)
    worktree_dir = assets_repo.parent / f"ocs-assets-sandbox-{slug}"
    branch_name = f"sandbox/{slug}-exterior"
    task_rel = f"prototypes/sandbox_{slug_under}_exterior"
    owner_refs_rel = f"{task_rel}/_renders/owner_refs"
    core_repo = assets_repo.parent / "ocs-local"
    context = lookup_catalog_context(assets_repo, slug)
    study_packs = discover_study_packs(assets_repo, slug)

    status = "dry_run"
    junction_status = "skipped"
    if not args.dry_run:
        if worktree_dir.is_dir():
            status = "reused_existing_worktree"
        else:
            br_exists = run_cmd(["git", "rev-parse", "--verify", "--quiet", branch_name], cwd=assets_repo, check=False).returncode == 0
            if br_exists:
                run_cmd(["git", "worktree", "add", str(worktree_dir), branch_name], cwd=assets_repo, check=True)
            else:
                run_cmd(["git", "worktree", "add", str(worktree_dir), "-b", branch_name, "main"], cwd=assets_repo, check=True)
            status = "created_worktree"
        junction_status = ensure_junction(worktree_dir / "reference_docs", core_repo / "reference_docs")
        (worktree_dir / owner_refs_rel).mkdir(parents=True, exist_ok=True)

    ue5_info = None
    ue5_script = assets_repo / "tools" / "proto" / "ue5_env.py"
    if ue5_script.is_file():
        uproc = run_cmd([sys.executable, str(ue5_script)], cwd=assets_repo, check=False)
        if uproc.returncode == 0:
            try:
                ue5_info = json.loads(uproc.stdout)
            except json.JSONDecodeError:
                ue5_info = None

    payload = {
        "status": status,
        "slug": slug,
        "quality_tier": args.tier,
        "assets_repo": str(assets_repo),
        "worktree_dir": str(worktree_dir),
        "branch": branch_name,
        "task_dir": str(worktree_dir / task_rel),
        "task_rel": task_rel,
        "owner_refs_dir": str(worktree_dir / owner_refs_rel),
        "reference_docs_junction": junction_status,
        "guides": ["ART_DIRECTION.md", "ASSET_CONTRACTS.md", "EXTERIOR_PLAYBOOK.md"],
        "validation_cmds": [
            f"..\\ocs-local\\target\\release\\ocs-runner.exe check-asset --manifest {task_rel}/asset_manifest.toml",
            f"python tools/proto/verify_exterior.py --manifest {task_rel}/asset_manifest.toml",
            f"python tools/asset_review/build_review_packet.py --manifest {task_rel}/asset_manifest.toml --require-ue5 --ue5-shot {task_rel}/evidence/ue5.png --out {task_rel}/review_packet.html",
        ],
        "cleanup_cmd": f"git -C \"{assets_repo}\" worktree remove --force \"{worktree_dir}\"",
        "ue5": ue5_info,
        "study_packs": study_packs,
        "catalog_context": context,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
