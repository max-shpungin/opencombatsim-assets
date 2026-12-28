# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recheck the F-2 original sweep and retention bounds on the current export."""
import sys, json
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root.parent/'p11_f5f_rear_station_assembled_2seat')]
from instrument_audit import Export
import air_audit
m=Export((root/'f5f_2seat.glb').read_bytes(),read_art=False)
dest=root/'evidence/p4controls'
assert m.hash==json.loads((dest/'change.json').read_bytes())['candidate_sha256']
results=air_audit.verify_air(m)
(dest/'vent_clearance.json').write_bytes((json.dumps(dict(candidate=m.hash,checks=results),indent=2)+'\n').encode())
print(m.hash,'air fittings',len(results))
