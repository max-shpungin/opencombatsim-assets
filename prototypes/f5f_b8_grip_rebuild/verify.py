# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Exercise the installed glTF geometry with the P-11 bearing/clearance jigs."""
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
BATCH = HERE.parent / 'p11b_f5f_cockpit_vr_coalesce'
OLD = HERE.parent / 'p11_f5f_rear_station_assembled_2seat'
sys.path[:0] = [str(OLD), str(BATCH)]
from instrument_audit import Export
from hotas_checks import Flight
from verify_eyes import measure


def check(path, full):
    raw = path.read_bytes()
    m = Export(raw, False)
    source = Export((HERE.parent/'f5f_cockpit_polish'/path.name).read_bytes(), False)
    # The jig uses original P-11 names for the two duck seals.
    for p in m.parts:
        if p.node in ('Pilot_Panels','Instructor_Panels') and p.material=='B8_Albedo_PBR':
            p.material='MS25451 | Phenolic and cotton duck'
    master = Export((HERE/'b8_grip.glb').read_bytes(), False)
    pivots = {node['name'][3:]: (np.array(node['translation'])+[0,.113,.030]).tolist()
              for node in master.nodes if 'translation' in node}
    for old,n in zip(source.nodes,m.nodes,strict=True):
        key = n['name'].rsplit('_',1)[0]
        if key in pivots:
            old['translation']=pivots[key]
        assert n==old,n['name']
    rig = Flight(m,None)
    for prefix in ('front_','rear_'):
        rig.stick(prefix)
    print('Both sticks seated and clear',flush=True)
    import generate as batch
    from verify_eyes import scene
    if not full:
        quality = scene(raw)[-1]
        assert quality['min_normal_length']>.999 and not quality['opposed_normals']
        return
    scratch = HERE/'_renders'
    scratch.mkdir(exist_ok=True)
    measure(path,output=scratch/'eyes.json')
    eyes = json.loads((scratch/'eyes.json').read_bytes())
    result = dict(sha256=m.hash,source=source.hash,controls=rig.notes,
                  clearance=batch.sweep(raw),seals=batch.seals(raw))
    assert result['seals']==json.loads((BATCH/'fit.json').read_bytes())['seals']
    for key in ('quality','sight','crown_mm','pad_mm','sweep','upper_dials'):
        result[key]=eyes[key]
    (HERE/'fit.json').write_text(json.dumps(result,indent=2)+'\n')



if __name__=='__main__':
    check(HERE/'f5f_2seat.glb','--full' in sys.argv)
