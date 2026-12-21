"""Clean-room quad control-cage subdivision, multi-station lofting, and monotonic multi-LOD helpers for headless Blender.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

from .subd_cage import (
    build_subd_control_cage,
    export_lod_tier_glb,
    generate_monotonic_lod_chain,
    loft_station_profiles,
)

__all__ = [
    "build_subd_control_cage",
    "export_lod_tier_glb",
    "generate_monotonic_lod_chain",
    "loft_station_profiles",
]
