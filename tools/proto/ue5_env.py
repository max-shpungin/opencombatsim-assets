#!/usr/bin/env python3
"""Portable Unreal Engine 5.x root discovery & bundled-.NET CLI entrypoint resolver (UE 5.9+ .NET 10 safe).

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

VERSION_RE = re.compile(r"UE_(\d+)\.(\d+)(?:\.(\d+))?$", re.I)


def _version_sort_key(path: Path) -> tuple[int, int, int, str]:
    m = VERSION_RE.search(path.name)
    if not m:
        return (0, 0, 0, path.name)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0), path.name)


def _inspect_candidate_root(root: Path, source: str) -> dict | None:
    editor_cmd = root / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
    build_bat = root / "Engine" / "Build" / "BatchFiles" / "Build.bat"
    run_uat_bat = root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
    if editor_cmd.is_file() and build_bat.is_file() and run_uat_bat.is_file():
        return {
            "found": True,
            "source": source,
            "ue5_root": str(root),
            "editor_cmd": str(editor_cmd),
            "build_bat": str(build_bat),
            "run_uat_bat": str(run_uat_bat),
            "cli_policy": (
                "Invoke ONLY UnrealEditor-Cmd.exe, Build.bat, or RunUAT.bat; NEVER call UnrealBuildTool.exe directly "
                "(UE 5.9+ requires its bundled .NET 10 runtime configured by Build.bat / RunUAT.bat)."
            ),
        }
    return None


def resolve_ue5_root() -> dict:
    """Resolve UE5 root from $UE5_ROOT first, then standard Epic Games directories (never Windows Registry)."""
    env_root = os.environ.get("UE5_ROOT", "").strip().strip('"')
    if env_root:
        hit = _inspect_candidate_root(Path(env_root), "env:UE5_ROOT")
        if hit is not None:
            return hit

    search_parents = []
    for env_var in ("USERPROFILE", "ProgramFiles", "ProgramW6432"):
        val = os.environ.get(env_var, "").strip()
        if val:
            epic_dir = Path(val) / "Epic Games"
            if epic_dir.is_dir() and epic_dir not in search_parents:
                search_parents.append(epic_dir)

    candidates: list[Path] = []
    for epic_dir in search_parents:
        for child in epic_dir.iterdir():
            if child.is_dir() and child.name.upper().startswith("UE_5."):
                candidates.append(child)

    for cand in sorted(candidates, key=_version_sort_key, reverse=True):
        hit = _inspect_candidate_root(cand, "epic_install_scan")
        if hit is not None:
            return hit

    return {
        "found": False,
        "source": None,
        "ue5_root": None,
        "editor_cmd": None,
        "build_bat": None,
        "run_uat_bat": None,
        "cli_policy": "Set UE5_ROOT (e.g. C:\\Users\\<user>\\Epic Games\\UE_5.9) and invoke Build.bat / RunUAT.bat / UnrealEditor-Cmd.exe.",
    }


if __name__ == "__main__":
    print(json.dumps(resolve_ue5_root(), indent=2))
