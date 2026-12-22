# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Owner revision of the P-12d master. Original exports stay in their own folder."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent)]
import master
import gun_deck


if __name__ == "__main__":
    assert "--baseline" not in sys.argv
    master.assemble(HERE / "_renders", gun_deck)
