#!/usr/bin/env python3
"""Scratch disk quota inspection and automatic post-receipt `_renders/` cleanup for Track B tasks.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

DEFAULT_SCRATCH_BUDGET_GIB = 3.0

PROTECTED_RENDER_TOP_DIRS = frozenset({"preserve", "owner_refs", "deps"})
PROTECTED_SCRIPT_EXTS = frozenset({
    ".py", ".cpp", ".c", ".h", ".hpp", ".toml", ".md", ".ps1", ".sh", ".hlsl", ".glsl",
})


def dir_size_bytes(root: Path) -> tuple[int, int]:
    """Return (file_count, total_bytes) under `root`, ignoring transient stat races."""
    total = 0
    count = 0
    if not root.is_dir():
        return 0, 0
    for r, _dirs, files in os.walk(root):
        rp = Path(r)
        for f in files:
            try:
                total += (rp / f).stat().st_size
                count += 1
            except OSError:
                pass
    return count, total


def scan_repo_renders(repo: Path, warn_gib: float = DEFAULT_SCRATCH_BUDGET_GIB) -> dict:
    """Scan `prototypes/*/_renders` folders and report total footprint and over-budget directories."""
    protos = repo / "prototypes"
    entries: list[dict] = []
    total_bytes = 0
    if protos.is_dir():
        for child in sorted(protos.iterdir()):
            renders = child / "_renders"
            if renders.is_dir():
                fcount, nbytes = dir_size_bytes(renders)
                total_bytes += nbytes
                raw_gib = nbytes / float(1024**3)
                gib = round(raw_gib, 3)
                if nbytes > 0:
                    entries.append({
                        "dir": renders.relative_to(repo).as_posix(),
                        "files": fcount,
                        "bytes": nbytes,
                        "gib": gib,
                        "over_budget": raw_gib > warn_gib,
                    })
    over = [e for e in entries if e["over_budget"]]
    return {
        "budget_gib_per_task": warn_gib,
        "total_gib": round(total_bytes / float(1024**3), 3),
        "active_renders": entries,
        "over_budget": over,
    }


def is_protected_render_file(renders_root: Path, file_path: Path) -> bool:
    """Protect `preserve/`, `owner_refs/`, `deps/`, and lightweight code/doc files inside `_renders/`."""
    rel = file_path.relative_to(renders_root)
    if rel.parts and rel.parts[0] in PROTECTED_RENDER_TOP_DIRS:
        return True
    if "owner_refs" in rel.parts or "preserve" in rel.parts:
        return True
    if file_path.suffix.lower() in PROTECTED_SCRIPT_EXTS:
        return True
    return False


def prune_completed_task_renders(task_dir: Path) -> dict:
    """Delete transient scratch media under `<task_dir>/_renders/` after a slice completes its receipt."""
    renders = task_dir / "_renders"
    if not renders.is_dir():
        return {"deleted_files": 0, "reclaimed_bytes": 0, "remaining_bytes": 0}

    deleted_files = 0
    reclaimed_bytes = 0
    for r, _dirs, files in os.walk(renders, topdown=False):
        rp = Path(r)
        for fname in files:
            fp = rp / fname
            if is_protected_render_file(renders, fp):
                continue
            try:
                sz = fp.stat().st_size
                os.chmod(fp, stat.S_IWRITE)
                fp.unlink()
                deleted_files += 1
                reclaimed_bytes += sz
            except OSError:
                pass
        if rp != renders:
            try:
                if not any(rp.iterdir()):
                    os.chmod(rp, stat.S_IWRITE)
                    rp.rmdir()
            except OSError:
                pass

    _, rem_bytes = dir_size_bytes(renders)
    if rem_bytes == 0:
        try:
            if not any(renders.iterdir()):
                renders.rmdir()
        except OSError:
            pass
    return {
        "deleted_files": deleted_files,
        "reclaimed_bytes": reclaimed_bytes,
        "reclaimed_gib": round(reclaimed_bytes / float(1024**3), 3),
        "remaining_bytes": rem_bytes,
        "remaining_gib": round(rem_bytes / float(1024**3), 3),
    }
