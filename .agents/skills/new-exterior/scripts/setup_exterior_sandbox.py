#!/usr/bin/env python3
"""Create, reuse, or non-destructively adopt an isolated Track B sandbox git worktree
for an off-queue exterior run, with B08 `exterior_project.json` initialization support.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

INTERIOR_EXCLUDE_TOKENS = frozenset({"cockpit", "quadrant", "grip", "seat", "console", "panel"})
VALID_PACK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _import_exterior_project(assets_repo: Path, worktree_dir: Path | None = None):
    candidates = [
        Path(__file__).resolve().parents[4] / "tools" / "proto",
        assets_repo / "tools" / "proto",
    ]
    if worktree_dir is not None:
        candidates.append(worktree_dir / "tools" / "proto")
    for cand in candidates:
        if (cand / "exterior_project.py").is_file():
            s = str(cand.resolve())
            if s not in sys.path:
                sys.path.insert(0, s)
            import exterior_project as ep
            return ep
    raise ImportError("Could not locate `tools/proto/exterior_project.py` in repository.")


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
                cd = run_cmd(["git", "rev-parse", "--git-common-dir"], cwd=root, check=False)
                if cd.returncode == 0:
                    common = (root / cd.stdout.strip()).resolve()
                    if common.name == ".git" and (common.parent / "queue.toml").is_file():
                        return common.parent
                return root
    raise FileNotFoundError("Could not locate `ocs-assets` repository root; pass --repo <path>.")


def _compact_matches_haystack(slug_compact: str, haystack_text: str) -> bool:
    """Match contiguous normalized slug (e.g. `f4` matches `f4e`/`f-4e` but NEVER `f14`, `su7` never matches `su27`)."""
    if not slug_compact:
        return False
    # Check against compact text and also compact whitespace-separated phrases (ignoring hyphens/underscores)
    compact_words = [_normalized_compact(w) for w in re.split(r"[\s/,()]+", haystack_text) if w.strip()]
    hay_compact = _normalized_compact(haystack_text)
    if any(w.startswith(slug_compact) or slug_compact in w for w in compact_words):
        return True
    return slug_compact in hay_compact


def lookup_catalog_context(assets_repo: Path, slug: str) -> dict[str, Any]:
    slug_compact = _normalized_compact(slug)
    result: dict[str, Any] = {"queue_matches": [], "catalog_matches": []}

    qpath = assets_repo / "queue.toml"
    if qpath.is_file():
        q = tomllib.loads(qpath.read_text(encoding="utf-8"))
        for t in q.get("tasks", []):
            hay = " ".join([str(t.get("id", "")), str(t.get("title", "")), str(t.get("inventory", ""))])
            if t.get("asset_class") == "airframe" and _compact_matches_haystack(slug_compact, hay):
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
            ])
            if _compact_matches_haystack(slug_compact, hay):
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


def _normalized_compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _is_exterior_pack_name(name: str) -> bool:
    parts = [p for p in re.split(r"[^a-z0-9]+", name.lower()) if p]
    if "exterior" in parts:
        return True
    if any(tok in INTERIOR_EXCLUDE_TOKENS for tok in parts):
        return False
    return True


def _study_pack_match_score(
    pack_name: str,
    pack_kind: str,
    slug: str,
    view_count: int,
    has_prov: bool,
    has_spec: bool = False,
) -> int | None:
    """Score a candidate visual reference directory for exterior modeling (higher = stronger match, None = reject)."""
    if not _is_exterior_pack_name(pack_name):
        return None
    slug_compact = _normalized_compact(slug)
    parts = [p for p in re.split(r"[^a-z0-9]+", pack_name.lower()) if p]
    stem_parts = [p for p in parts if p not in {"exterior", "lods", "stores", "study"}]
    stem_compact = "".join(stem_parts)
    cname = _normalized_compact(pack_name)

    if not slug_compact:
        return None

    # Match strictly on contiguous normalized slug (never split `f-4` into disconnected `f` + `4` that match `f14`):
    # exact stem match, contiguous prefix/substring match (e.g. `mig21` -> `mig21bis_exterior`),
    # or pack stem prefix inside a more specific slug (e.g. `mig21bis` -> `mig21_exterior`).
    if stem_compact == slug_compact:
        match_tier = 400
    elif stem_compact.startswith(slug_compact):
        match_tier = 300
    elif slug_compact in cname:
        match_tier = 250
    elif stem_compact and len(stem_compact) >= 3 and slug_compact.startswith(stem_compact):
        match_tier = 200
    else:
        return None

    score = match_tier
    if view_count > 0:
        score += 100 + min(view_count, 40)
    else:
        score -= 100
    if "exterior" in parts:
        score += 50
    if pack_kind == "owner_study":
        score += 20
    if has_spec:
        score += 15
    if has_prov:
        score += 10
    return score


def discover_study_packs(assets_repo: Path, slug: str, *, extra_roots: list[Path] | None = None) -> list[dict[str, Any]]:
    """Discover pre-staged clean-room exterior study packs without constructing guessed paths from slugs."""
    search_roots: list[Path] = []
    for root in [assets_repo / "reference_docs" / "visual_refs", *(extra_roots or [])]:
        if root.is_dir() and root.resolve() not in {p.resolve() for p in search_roots}:
            search_roots.append(root)

    scored: list[tuple[int, dict[str, Any]]] = []
    seen_rel: set[str] = set()
    for vroot in search_roots:
        for kind, sub in (("owner_study", vroot / "owner_study"), ("official_pack", vroot / "packs")):
            if not sub.is_dir():
                continue
            for child in sorted(sub.iterdir()):
                if not child.is_dir():
                    continue
                if not VALID_PACK_ID_RE.fullmatch(child.name):
                    continue
                pack_rel = f"{sub.name}/{child.name}"
                if pack_rel in seen_rel:
                    continue
                views_dir = child / "views"
                view_cnt = (
                    sum(1 for f in views_dir.iterdir() if f.is_file())
                    if views_dir.is_dir()
                    else sum(1 for f in child.iterdir() if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg"})
                )
                prov_path = child / "PROVENANCE.json"
                has_prov = prov_path.is_file()
                has_spec = (child / "SPEC_SHEET.toml").is_file()
                score = _study_pack_match_score(child.name, kind, slug, view_cnt, has_prov, has_spec=has_spec)
                if score is None:
                    continue
                seen_rel.add(pack_rel)
                scored.append((
                    score,
                    {
                        "pack_id": child.name,
                        "pack_kind": kind,
                        "kind": kind,
                        "pack_rel": pack_rel,
                        "pack_dir": str(child),
                        "rel_from_repo": f"reference_docs/visual_refs/{pack_rel}",
                        "has_spec_sheet": (child / "SPEC_SHEET.toml").is_file(),
                        "has_sources_md": (child / "SOURCES.md").is_file(),
                        "has_provenance_json": has_prov,
                        "provenance_sha256": _sha256_file(prov_path) if has_prov else None,
                        "spec_sheet": str(child / "SPEC_SHEET.toml") if (child / "SPEC_SHEET.toml").is_file() else None,
                        "sources_md": str(child / "SOURCES.md") if (child / "SOURCES.md").is_file() else None,
                        "provenance_json": str(prov_path) if has_prov else None,
                        "view_count": view_cnt,
                        "match_score": score,
                    },
                ))
    scored.sort(key=lambda item: (-item[0], item[1]["pack_id"]))
    return [entry for _, entry in scored]


def to_schema_study_pack_ref(pack: dict[str, Any] | None) -> dict[str, Any] | None:
    if not pack:
        return None
    return {
        "pack_id": pack["pack_id"],
        "pack_kind": pack["pack_kind"],
        "pack_rel": pack["pack_rel"],
        "view_count": pack["view_count"],
        "has_spec_sheet": bool(pack["has_spec_sheet"]),
        "has_sources_md": bool(pack["has_sources_md"]),
        "has_provenance_json": bool(pack["has_provenance_json"]),
        "provenance_sha256": pack.get("provenance_sha256"),
    }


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


def _infer_variant_and_queue_id(
    explicit_variant: str | None,
    slug: str,
    task_dir: Path,
    context: dict[str, Any],
) -> tuple[str, str | None]:
    queue_task_id = context["queue_matches"][0]["id"] if context.get("queue_matches") else None
    if explicit_variant and explicit_variant.strip():
        return explicit_variant.strip(), queue_task_id
    manifest_path = task_dir / "asset_manifest.toml"
    if manifest_path.is_file():
        try:
            m = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
            dn = str(m.get("display_name") or "").strip()
            if dn:
                return dn, queue_task_id
        except Exception:
            pass
    if context.get("catalog_matches"):
        c0 = context["catalog_matches"][0]
        intro = c0.get("intro_year")
        dn = c0.get("display_name") or c0.get("platform_id") or slug
        return (f"{intro} {dn}" if intro else str(dn)), queue_task_id
    return slug, queue_task_id


def _detect_existing_branch(worktree_dir: Path, fallback_branch: str) -> str:
    if not worktree_dir.is_dir():
        return fallback_branch
    proc = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=worktree_dir, check=False)
    if proc.returncode == 0 and proc.stdout.strip() and proc.stdout.strip() != "HEAD":
        return proc.stdout.strip()
    return fallback_branch


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Initialize, reuse, or non-destructively adopt an isolated Track B exterior sandbox worktree."
    )
    parser.add_argument("--slug", required=True, help="Short aircraft slug (e.g. mig21, f4e, f16c)")
    parser.add_argument(
        "--tier",
        default="fleet_airframe",
        choices=["hero_airframe", "fleet_airframe", "fleet_rotorcraft"],
        help="Target quality_tier budget",
    )
    parser.add_argument(
        "--mode",
        default="staged",
        choices=["staged", "directed_production", "autonomous"],
        help="Workflow execution mode (default: staged)",
    )
    parser.add_argument("--variant", default=None, help="Explicit aircraft variant/era label")
    parser.add_argument(
        "--finish-mode",
        default="neutral_tactical_replaceable_markings",
        help="Finish scope recorded in exterior_project.json",
    )
    parser.add_argument("--repo", type=Path, default=None, help="Path to primary ocs-assets repository")
    parser.add_argument(
        "--existing-worktree",
        type=Path,
        default=None,
        help="Explicit path to an existing sandbox worktree for non-destructive inspection/adoption",
    )
    parser.add_argument(
        "--init-project",
        action="store_true",
        help="Initialize B08 exterior_project.json if absent (never overwrites existing project state)",
    )
    parser.add_argument(
        "--adopt-existing",
        action="store_true",
        help="Non-destructively inspect an existing sandbox checkpoint and initialize B08 exterior_project.json",
    )
    parser.add_argument("--dry-run", action="store_true", help="Inspect catalog/study matches and planned state without writing files")
    args = parser.parse_args()

    slug = sanitize_slug(args.slug)
    slug_under = slug.replace("-", "_")
    assets_repo = resolve_assets_repo(args.repo)
    worktree_dir = args.existing_worktree.resolve() if args.existing_worktree else (assets_repo.parent / f"ocs-assets-sandbox-{slug}")
    branch_name = _detect_existing_branch(worktree_dir, f"sandbox/{slug}-exterior")
    task_rel = f"prototypes/sandbox_{slug_under}_exterior"
    task_dir = worktree_dir / task_rel
    owner_refs_rel = f"{task_rel}/_renders/owner_refs"
    core_repo = assets_repo.parent / "ocs-local"
    context = lookup_catalog_context(assets_repo, slug)

    extra_ref_roots = [core_repo / "reference_docs" / "visual_refs"]
    if worktree_dir.is_dir():
        extra_ref_roots.insert(0, worktree_dir / "reference_docs" / "visual_refs")
    study_packs = discover_study_packs(assets_repo, slug, extra_roots=extra_ref_roots)
    selected_study_pack = to_schema_study_pack_ref(study_packs[0] if study_packs else None)

    status = "dry_run"
    junction_status = "skipped"
    if not args.dry_run:
        if args.adopt_existing:
            if not worktree_dir.is_dir() or not task_dir.is_dir():
                raise FileNotFoundError(
                    f"Cannot adopt existing sandbox: expected worktree `{worktree_dir}` and task dir `{task_dir}`."
                )
            status = "adopted_existing_worktree"
        elif worktree_dir.is_dir():
            status = "reused_existing_worktree"
        else:
            br_exists = run_cmd(["git", "rev-parse", "--verify", "--quiet", branch_name], cwd=assets_repo, check=False).returncode == 0
            if br_exists:
                run_cmd(["git", "worktree", "add", str(worktree_dir), branch_name], cwd=assets_repo, check=True)
            else:
                run_cmd(["git", "worktree", "add", str(worktree_dir), "-b", branch_name, "main"], cwd=assets_repo, check=True)
            status = "created_worktree"
        junction_status = ensure_junction(worktree_dir / "reference_docs", core_repo / "reference_docs")
        if not args.adopt_existing:
            (worktree_dir / owner_refs_rel).mkdir(parents=True, exist_ok=True)

    project_state_path = task_dir / "exterior_project.json"
    project_state_status = "not_requested"
    project_state_summary: dict[str, Any] | None = None
    project_state_preview: dict[str, Any] | None = None

    if args.init_project or args.adopt_existing:
        ep = _import_exterior_project(assets_repo, worktree_dir if worktree_dir.is_dir() else None)
        if project_state_path.is_file():
            existing_doc = json.loads(project_state_path.read_text(encoding="utf-8"))
            project_state_status = "already_exists_preserved"
            project_state_summary = {
                "interface_version": existing_doc.get("interface_version"),
                "state_revision": existing_doc.get("state_revision"),
                "project_status": existing_doc.get("project_status"),
                "sole_writer": (existing_doc.get("writer_authority") or {}).get("sole_writer"),
                "plan_sha256": (existing_doc.get("plan_approval") or {}).get("current_plan_sha256"),
            }
        else:
            baseline = None
            if args.adopt_existing:
                if not worktree_dir.is_dir() or not task_dir.is_dir():
                    raise FileNotFoundError(
                        f"Cannot inspect existing sandbox for adoption: `{task_dir}` does not exist."
                    )
                baseline = ep.inspect_existing_sandbox_baseline(worktree_dir, task_dir)
                if baseline["hash_mismatches"]:
                    raise RuntimeError(
                        f"Refusing non-destructive adoption due to baseline hash mismatches: {baseline['hash_mismatches']}"
                    )

            variant_label, queue_task_id = _infer_variant_and_queue_id(args.variant, slug, task_dir, context)
            head_sha = None
            if worktree_dir.is_dir():
                hp = run_cmd(["git", "rev-parse", "--short=7", "HEAD"], cwd=worktree_dir, check=False)
                if hp.returncode == 0 and hp.stdout.strip():
                    head_sha = hp.stdout.strip()
            doc = ep.make_initial_project_document(
                project_id=f"{slug}-exterior-sandbox",
                slug=slug,
                variant=variant_label,
                quality_tier=args.tier,
                workspace_mode="sandbox",
                workflow_mode=args.mode,
                queue_task_id=queue_task_id,
                branch=branch_name,
                task_dir=task_rel,
                finish_mode=args.finish_mode,
                study_pack=selected_study_pack,
                baseline=baseline,
                initialized_by="setup_exterior_sandbox",
                last_good_commit=head_sha,
            )
            errs = ep.validate_project_document(doc)
            if errs:
                raise RuntimeError("Generated invalid exterior_project.json: " + "; ".join(errs))

            project_state_summary = {
                "interface_version": doc["interface_version"],
                "state_revision": doc["state_revision"],
                "project_status": doc["project_status"],
                "sole_writer": doc["writer_authority"]["sole_writer"],
                "plan_sha256": doc["plan_approval"]["current_plan_sha256"],
                "baseline_verified_hashes": baseline["verified_hash_count"] if baseline else 0,
                "baseline_hash_mismatches": baseline["hash_mismatches"] if baseline else [],
            }
            if args.dry_run:
                project_state_status = "would_adopt" if args.adopt_existing else "would_create"
                project_state_preview = doc
            else:
                ep.atomic_write_project(project_state_path, doc, expected_revision=0, allow_create=True)
                project_state_status = "adopted" if args.adopt_existing else "created"

    ue5_info = None
    ue5_script = assets_repo / "tools" / "proto" / "ue5_env.py"
    if ue5_script.is_file():
        uproc = run_cmd([sys.executable, str(ue5_script)], cwd=assets_repo, check=False)
        if uproc.returncode == 0:
            try:
                ue5_info = json.loads(uproc.stdout)
            except json.JSONDecodeError:
                ue5_info = None

    payload: dict[str, Any] = {
        "status": status,
        "slug": slug,
        "quality_tier": args.tier,
        "workflow_mode": args.mode,
        "assets_repo": str(assets_repo),
        "worktree_dir": str(worktree_dir),
        "branch": branch_name,
        "task_dir": str(task_dir),
        "task_rel": task_rel,
        "owner_refs_dir": str(worktree_dir / owner_refs_rel),
        "reference_docs_junction": junction_status,
        "project_state_path": str(project_state_path),
        "project_state_status": project_state_status,
        "project_state_summary": project_state_summary,
        "guides": ["ART_DIRECTION.md", "ASSET_CONTRACTS.md", "EXTERIOR_PLAYBOOK.md"],
        "validation_cmds": [
            f"..\\ocs-local\\target\\release\\ocs-runner.exe check-asset --manifest {task_rel}/asset_manifest.toml",
            f"python tools/proto/verify_exterior.py --manifest {task_rel}/asset_manifest.toml",
            f"python tools/asset_review/build_review_packet.py --manifest {task_rel}/asset_manifest.toml --require-ue5 --ue5-shot {task_rel}/evidence/ue5.png --out {task_rel}/review_packet.html",
        ],
        "cleanup_cmd": f"git -C \"{assets_repo}\" worktree remove --force \"{worktree_dir}\"",
        "ue5": ue5_info,
        "selected_study_pack": selected_study_pack,
        "study_packs": study_packs,
        "catalog_context": context,
    }
    if project_state_preview is not None:
        payload["project_state_preview"] = project_state_preview
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
