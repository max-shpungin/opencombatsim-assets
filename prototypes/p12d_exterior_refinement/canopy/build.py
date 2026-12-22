# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build the v5 single-seat owner review. Earlier versions retain their own outputs."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parent/"deflectors"),
                str(HERE.parent/"whole_aircraft")]
import master
import gun_deck
import detail
import joins


if __name__ == "__main__":
    assert "--baseline" not in sys.argv
    master.assemble(HERE/"_renders",gun_deck,detail.refine,joins)
