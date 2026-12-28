# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Test the ACQ hand controls and O2 drums on the fitted glTF."""
from pathlib import Path
import sys, json
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from travel5 import Export, Flight, Installed
import numpy as np
from switch_checks import regulators

def inspect(file):
    model=Export(file.read_bytes(),read_art=False)
    rig=Flight(model,None)
    for prefix in ('','rear_'):
        rig.palm(prefix)
    buttons=Installed(model)
    for p in ('','rear_'):
        key=p+'gear_downlock_override'
        assert buttons.extras[key]['ocs_travel_mm']==1.8
        assert buttons.extras[key]['ocs_axis']=='y'
        motion=buttons.sweep(key,19,stroke=(0.,0.,-1.8))
        buttons.stationary(key,motion)
        local=model.tri-buttons.center(key)
        r=np.linalg.norm(local[:,:,:2],axis=2)
        base=local[((r<=6.401)&(abs(local[:,:,2]-.14)<.001)).all(1)]
        assert len(base)==32 and np.linalg.norm(base[:,:,:2],axis=2).max()>6.399
        plunge=buttons.move(buttons.xyz(key),motion[-1])-buttons.center(key)
        gap=float(plunge[:,:,2].min()-base[:,:,2].max())
        assert abs(gap-.19)<.001,(key,gap)
        buttons.notes[key]['end_gap_mm']=gap
    print('Downlock',[(k,r['fixed_poses'],r['end_gap_mm']) for k,r in buttons.notes.items()],flush=True)
    control=regulators(model)
    print('Independent strokes',model.hash,flush=True)
    print('Palm',[(k,d.get('positions')) for k,d in rig.notes.items()],flush=True)
    print('Oxygen',[(k,d['poses'],round(d['clearance_mm'],6)) for k,d in control.items()],flush=True)
    from slide_fits import verify
    joints=verify(model)
    print('P11 close bearings',len(joints),'sections',sum(j['samples'] for j in joints.values()),
          'guide readings',sum(j.get('guide_samples',0) for j in joints.values()),flush=True)
    from rotary_fits import verify as check_rotary
    seats=check_rotary(model)
    print('P11 rotary and axial contacts',len(seats),flush=True)
    return dict(sha256=model.hash,acquisition=rig.notes,regulator=control,downlock=buttons.notes,
                close_bearings=joints,rotary_and_axial=seats)

if __name__=='__main__':
    p=Path(sys.argv[sys.argv.index('--')+1])
    info=inspect(p)
    (HERE/'_renders/pass2/drums.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
