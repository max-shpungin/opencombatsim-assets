# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Apply existing optical, lamp and perimeter tests to the frozen editor installation."""
import sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(root))
import os
from hashlib import sha256
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
p=root/'f5f_2seat.glb' if controls else root/'_renders/pass2'/('clean.glb' if clean else 'heelwidth.glb' if repeat else 'fillet.glb')
archive=root/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix' if repeat else 'evidence/p4')
out=archive/'fit'
out.mkdir(exist_ok=True)
index=json.loads((archive/'views'/sha256(p.read_bytes()).hexdigest()[:12]/'index.json').read_bytes())
assert index['model']==sha256(p.read_bytes()).hexdigest()
if 'bpy' in sys.modules:
    import rays
    rays.OUT=out
    rays.check(p)
else:
    import check_pass2 as c
    c.OUT=out
    raw=p.read_bytes()
    size=int.from_bytes(raw[12:16],'little')
    doc=json.loads(raw[20:20+size])
    m=c.Export(raw,False)
    c.atlas(m,doc,raw[28+size:])
    (out/'run.json').write_text(json.dumps(dict(front_envelope_rfu_mm=index['capture']['front_envelope_rfu_mm'])))
    r=c.sweeps(m,doc)
    (out/'instruments.json').write_text(json.dumps(dict(sha256=m.hash,results=r),indent=2))
