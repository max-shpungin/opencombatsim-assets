# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12d source entry point. Keep the assembly and its output paths independent."""
from pathlib import Path
from functools import partial
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "p12c_f5e_hero_exterior")]
import generate
import installation
import rigging
import finish


def controls(objects, detail=None, joins=None):
    rigging.controls(objects)
    finish.refine(objects,joins)
    if joins:
        detail(objects,sweep=joins.sweep)
    elif detail:
        detail(objects)


def assemble(out=None, gun_deck=None, detail=None, joins=None, hardware=None):
    out = out or HERE / "_renders"
    if "--repeat" in sys.argv:
        out /= "reproduce"
    out.mkdir(exist_ok=True, parents=True)
    generate.OUT = out
    if "--baseline" not in sys.argv:
        if "--reuse-maps" not in sys.argv:
            args = ["--deflectors"] if gun_deck else []
            if detail:
                args.append("--whole")
            if hardware:
                args.append("--underside")
            if getattr(joins,"closure",None):
                args.append("--closure")
            subprocess.run(["python", "-B", str(HERE / "pigment.py"), str(out / "maps"), *args], check=True)
            sys.argv.append("--reuse-maps")
        # Keep P-12c's complete interface and export sequence.
        generate.installation = SimpleNamespace(bay=installation.bay, motion=installation.motion,
            bleed=finish.bleed, auxiliary=installation.auxiliary, lip_power=1.74,
            muzzle_inset=(.016,.027), gun_deck=gun_deck, rudder_top=3.035 if detail else 3.49,
            shoulder_camber=joins.CAMBER if joins else 0.,formed_edges=bool(hardware))
        if getattr(joins,"closure",None):
            generate.installation.auxiliary = joins.closure.auxiliary
            generate.installation.chute = joins.closure.chute
        generate.rigging = SimpleNamespace(controls=partial(controls,detail=detail,joins=joins))
        generate.build_wings_gear_stores = partial(generate.build_wings_gear_stores,
                                                   formed_petals=True,hardware=hardware)
    generate.assemble()


if __name__ == "__main__":
    assemble()
