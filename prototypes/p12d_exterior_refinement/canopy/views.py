# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Run the shared P-12d editor checks on the v5 export, including the canopy closeups."""
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode = True
source = Path(__file__).resolve().parents[1]/"whole_aircraft"/"views.py"
spec = importlib.util.spec_from_file_location("whole_views",source)
views = importlib.util.module_from_spec(spec)
views.__file__ = __file__
views.canopy_review = True
spec.loader.exec_module(views)
