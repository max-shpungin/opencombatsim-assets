"""Clean-room quad control-cage subdivision, multi-station lofting, and monotonic multi-LOD helpers for headless Blender.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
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
