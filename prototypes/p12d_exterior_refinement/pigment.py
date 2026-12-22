# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build the unlettered mirrored skins and hand-independent transfer atlas."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools/blender'))
from f5e_exterior import paint, wing_paint

if __name__ == '__main__':
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, parents=True)
    paint.transfers(folder, lettering=True)
    finish = None
    metal = None
    if "--whole" in sys.argv:
        from whole_aircraft.scheme import alconbury
        finish = alconbury
        if "--closure" in sys.argv:
            from functools import partial
            from closure import metal
            finish = partial(alconbury,jacket=metal.jacket)
    spine = None
    if "--underside" in sys.argv:
        from underside.laps import spine
    paint.weather(folder, lettering=True, gun_doors="--deflectors" in sys.argv, livery=finish,
                  spine=spine,detailing=metal)
    for wing in (True, False):
        wing_paint.bake(folder, wing, lettering=True,formed_rack="--underside" in sys.argv)
