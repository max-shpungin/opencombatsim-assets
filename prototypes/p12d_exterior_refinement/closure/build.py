# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Isolated v7 owner build. Preserve all of the v6 controls and output files."""
from pathlib import Path
from types import SimpleNamespace
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),*(str(HERE.parent/k) for k in
                ("deflectors","whole_aircraft","canopy","underside"))]
import master
import detail
import gun_deck
import joins
import hardware
import trim
import contours
from doors import auxiliary
from forging import hook_end

joint = SimpleNamespace(CAMBER=joins.CAMBER,sweep=joins.sweep,skirt=joins.skirt,
                        formed_heel=True,formed_brakes=True,closure=SimpleNamespace(
                        auxiliary=auxiliary,chute=contours.chute,hook_end=hook_end))


def exterior(objects,sweep):
    detail.refine(objects,sweep,own_chute_uv=True)
    trim.refine(objects)
    contours.develop(objects["Airframe"])
    contours.seal(objects)


if __name__=="__main__":
    assert "--baseline" not in sys.argv
    kit = SimpleNamespace(**vars(hardware),well_return=contours.well_return)
    master.assemble(HERE/"_renders",gun_deck,exterior,joint,kit)
