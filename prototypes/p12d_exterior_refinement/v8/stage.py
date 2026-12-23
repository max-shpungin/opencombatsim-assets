# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Stage the airframe motion revisions separately from any active editor capture."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import reader


if __name__=='__main__':
    reader.OUT=reader.OUT/'formation'
    assert reader.digest(reader.OUT/'F5E.glb')=='c96d1d1a2c12d78f5ba6ad0efa419e534b019a4a6d5f4659f0c493b4663ca1ea'
    import motion
    motion.build()
    import taxi
    taxi.build()
    for path in (reader.PARK,reader.MOVE,taxi.TURN):
        print(path,reader.digest(reader.OUT/path))
