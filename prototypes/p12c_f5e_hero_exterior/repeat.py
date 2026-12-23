# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Optional Blender rebuild in isolation, leaving the reviewed GLB in place."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generate

generate.OUT = HERE / "_renders/reproduce"
generate.OUT.mkdir(exist_ok=True)
generate.assemble()
