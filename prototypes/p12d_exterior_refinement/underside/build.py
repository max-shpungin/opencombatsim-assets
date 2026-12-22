# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build the v6 inspection aircraft without overwriting the v5 exports."""
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parent/"deflectors"),
                str(HERE.parent/"whole_aircraft"),str(HERE.parent/"canopy")]
import master
import gun_deck
import detail
import joins
import hardware
import trim

joint = SimpleNamespace(CAMBER=joins.CAMBER,sweep=joins.sweep,skirt=joins.skirt,
                        formed_heel=True,formed_brakes=True)


def exterior(objects,sweep):
    detail.refine(objects,sweep)
    trim.refine(objects)


if __name__ == "__main__":
    assert "--baseline" not in sys.argv
    master.assemble(HERE/"_renders",gun_deck,exterior,joint,hardware)
