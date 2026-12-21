"""Shared clean-room MIL-STD / MS / AS cockpit hardware, typography, and PBR baking library for headless Blender.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import tomllib
from pathlib import Path

ASSET_COPYRIGHT = (
    "Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets). "
    "Licensed under Creative Commons Attribution-NonCommercial 4.0 International "
    "(CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/, provided AS-IS "
    "without warranties per Section 5); commercial use requires a separate written "
    "commercial license from Max Shpungin."
)

SPECS_DIR = Path(__file__).resolve().parent / "specs"


def load_mil_std_specs() -> dict[str, dict]:
    """Load all declarative MIL-STD / MS hardware dimension & finish TOMLs."""
    loaded: dict[str, dict] = {}
    for toml_path in sorted(SPECS_DIR.glob("*.toml")):
        loaded[toml_path.stem] = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    return loaded
