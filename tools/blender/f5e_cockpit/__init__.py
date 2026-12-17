"""Shared clean-room modular Blender package and canonical datum constants for Northrop F-5E / F-5F cockpits.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Each Batch 2 modular cockpit task (`P-08`, `P-09`, `P-10a`, `P-10b`, `P-11`) authors its own dedicated submodule
here (`front_main_panel.py`, `front_consoles_pedestal.py`, `tub_canopy_pedals.py`, `stick_and_seat.py`, `rear_station_f5f.py`)
WITHOUT modifying this `__init__.py` so parallel prototype branches merge cleanly into `P-11`.

Authoring Frame: Blender metric (`1 BU = 1.0 m`), `+X` Right, `+Y` Forward, `+Z` Up.
Datum Origin `(0.0, 0.0, 0.0)`: Front Pilot Design Eye (`ocs_seat_id = 0`).
"""

from __future__ import annotations

# Canonical Seat Design-Eye Datums (meters, relative to Front Pilot Design Eye)
DESIGN_EYE_FRONT_M: tuple[float, float, float] = (0.0, 0.0, 0.0)
DESIGN_EYE_REAR_M: tuple[float, float, float] = (0.0, -1.430, 0.130)
REAR_STATION_OFFSET_M: tuple[float, float, float] = (0.0, -1.430, 0.130)

# Canonical Front Cockpit Sub-Assembly Origins (1:1 MS33638 centered front-cockpit datums; P-09 places refactored P-02 units here)
GEAR_SUBPANEL_ORIGIN_M: tuple[float, float, float] = (-0.345, 0.685, -0.323)
FLAP_WINDOW_ORIGIN_M: tuple[float, float, float] = (-0.299, 0.695, -0.157)
THROTTLE_QUADRANT_ORIGIN_M: tuple[float, float, float] = (-0.355, 0.390, -0.435)

# Reserved Main-Panel Cutout Half-Extents (X, Z in meters) owned by P-09 (P-08 leaves these bays open for P-11)
GEAR_SUBPANEL_CUTOUT_HALF_XZ_M: tuple[float, float] = (0.046, 0.071)
FLAP_WINDOW_CUTOUT_HALF_XZ_M: tuple[float, float] = (0.026, 0.023)

# Canonical Front Cockpit Reference Planes & Bay Datums (meters)
MAIN_PANEL_Y_M: float = 0.700
GLARESHIELD_LIP_Z_M: float = -0.105
MAIN_PANEL_BOTTOM_Z_M: float = -0.398
CONSOLE_LEFT_X_M: float = -0.355
CONSOLE_RIGHT_X_M: float = 0.355
CONSOLE_TOP_Z_M: float = -0.515
CONSOLE_RAIL_WIDTH_M: float = 0.14605  # Exact MS25212 Type I 5.750 in rail width
PEDESTAL_ORIGIN_M: tuple[float, float, float] = (0.0, 0.560, -0.495)
FRONT_STICK_PIVOT_M: tuple[float, float, float] = (0.0, 0.295, -0.720)
RUDDER_PEDAL_PLANE_Y_M: float = 0.840
SEAT_SRP_FRONT_M: tuple[float, float, float] = (0.0, -0.040, -0.760)

# Per-Module Asset Ceilings (preserving ocs-sdk AssetClass::Cockpit ceiling and <= 20 MB Base64 review_packet.html cap)
MODULE_BUDGETS: dict[str, dict[str, int]] = {
    "P-08": {"max_triangles": 45_000, "max_textures": 6, "max_file_bytes": 4 * 1024 * 1024},
    "P-09": {"max_triangles": 65_000, "max_textures": 6, "max_file_bytes": 5 * 1024 * 1024},
    "P-10a": {"max_triangles": 30_000, "max_textures": 3, "max_file_bytes": 2_621_440},
    "P-10b": {"max_triangles": 30_000, "max_textures": 3, "max_file_bytes": 2_621_440},
    "P-11": {"max_triangles": 250_000, "max_textures": 24, "max_file_bytes": 14 * 1024 * 1024},
}
