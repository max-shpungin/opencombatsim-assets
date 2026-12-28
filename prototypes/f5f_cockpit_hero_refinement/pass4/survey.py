# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Staged audit only. Keep the installed model's inspection ledger and reports intact."""
from pathlib import Path
from hashlib import sha256
import json,sys
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
root=here.parent
sys.path.insert(0,str(root))
import surface_audit
import os
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
model=root/'f5f_2seat.glb' if controls else root/'_renders/pass2'/('clean.glb' if clean else 'heelwidth.glb' if repeat else 'fillet.glb')
digest=sha256(model.read_bytes()).hexdigest()
d=root/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix' if repeat else 'evidence/p4')
imgs={}
frames={}
paths={}
sources=[d/'views'/digest[:12],d/'rails' if repeat else root/'evidence/fitting/fillet'/digest[:12],*sorted(d.glob('supplement*'))]
if repeat:sources.extend([d/'edge-inspection',d/'contact'])
for folder in sources:
    if not (folder/'index.json').is_file():raise RuntimeError(str(folder))
    index=json.loads((folder/'index.json').read_bytes())
    assert index['model']==digest
    for k,v in index['capture']['frames'].items():
        if k.startswith('p4_') and k.split('_')[1] in ('dm','dg','lc1','lc2','lost','manual','off'):continue
        name=k.replace('p4_','study_',1)
        assert name not in frames
        raw=folder/(k+'.png')
        imgs[name]=sha256(raw.read_bytes()).hexdigest()
        assert imgs[name]==index['images'][k]
        frames[name]=v
        paths[name]=raw.relative_to(root).as_posix()
record=d/'staged_review.json'
record.write_text(json.dumps(dict(candidate_sha256=digest,run=dict(frames=frames),
                                  frames=imgs,native_paths=paths),indent=2)+'\n')
surface_audit.OUT=d
surface_audit.self_test()
surface_audit.scan(model,record)
