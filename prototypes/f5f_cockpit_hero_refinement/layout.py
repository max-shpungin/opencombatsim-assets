# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Shared cockpit layout. No camera or viewport inputs are allowed here.

Use the approved Pass 2 installation as a physical regression datum. Reference
accuracy still requires a separate review of both actual installations.
"""
import json
import sys
from pathlib import Path

import numpy as np
import generate


def decode(raw):
    model=generate.Assembly.__new__(generate.Assembly)
    length=int.from_bytes(raw[12:16],'little')
    model.doc=json.loads(raw[20:20+length])
    model.blob=raw[28+length:]
    model.sheets={}
    model.parts={}
    model.pending={}
    for node in model.doc['nodes']:
        if 'mesh' in node:
            for p in model.doc['meshes'][node['mesh']]['primitives']:
                key=node['name'],model.doc['materials'][p['material']]['name']
                assert key not in model.parts,key
                model.parts[key]=p
    return model


def intercom(v,material):
    x,y,z=v.T
    base=(x>-144)&(x<-74)&(z<-659)&(z>-681)
    if material=='F2_hardware_Paint_PBR':
        return base&(x>-122)&(x<-112)&(y>-507)&(y<-496)
    return base&(y>-501)&(y<-494)


def verify(reference,raw,sheet):
    build=decode(raw)
    assert reference.doc['nodes']==build.doc['nodes'],'Eyes, controls, pivots or bindings changed'
    assert reference.doc['materials']==build.doc['materials']
    assert reference.doc['asset']['copyright']==build.doc['asset']['copyright']
    checked=0
    errors=[]
    for key in build.parts:
        node,material=key
        # Entire engraved plates and quadrant legends, including UV registration.
        # Preserve the optional pilot hood, both displays and the approved grips.
        if (material in ('Instructor_Color_PBR','Console_Color_PBR','Quadrant_Color_PBR') or
            node in ('E3_RubberHood','RadarScope_APQ159','Rear_RadarScope_APQ159',
                     'stick_roll_Front','stick_roll_Rear')):
            before=reference.unpack(key)
            after=build.unpack(key)
            if key==('Pilot_Panels','Console_Color_PBR') and len(after[0])==len(before[0])+4:
                # The chamfer now carries the missing edge of COLD. Its four
                # positions and UVs must be exact copies of the seam corners.
                ids=[63,74,75,93]
                assert all(np.allclose(before[j][ids],after[j][-4:],atol=.001) for j in (0,2))
                assert np.array_equal(after[3][-2:]-len(before[0]),[[0,3,1],[0,2,3]])
                after=[arr[:-2] if j==3 else arr[:-4] for j,arr in enumerate(after)]
            if not all(np.array_equal(before[j],after[j]) for j in (0,2,3)):
                errors.append(str(key))
            checked+=1
    for mat in ('F2_Finishes','F2_hardware_Paint_PBR'):
        def anchors(a):
            v=a.unpack(('Pilot_Panels',mat))[0]
            return sorted(map(tuple,v[intercom(v,mat)]))
        old=anchors(reference)
        if not old or old!=anchors(build):
            errors.append('pilot intercom '+mat)
    # Compare the full ink mask across each atlas, including leaders and the
    # blank space around them. A shift changes both erased and newly lit pixels.
    for layer in (5,8,17):
        def ink(a):
            red=np.asarray(sheet(a,layer).convert('RGB'))[:,:,0]
            mask=red>=115
            if layer==17:
                # The bare casting can reach 141. Keep the lower
                # threshold on the MIC inscription and its leader.
                mask=red>=155
                mask[450:512,1446:1598]=red[450:512,1446:1598]>=115
            return mask
        old,new=ink(reference),ink(build)
        assert old.any()
        if not np.array_equal(old,new):
            y,x=np.where(old!=new)
            errors.append(f'ink {layer}, {len(y)} changed, x={x.min()}..{x.max()} y={y.min()}..{y.max()}')
    if errors:
        raise ValueError('Shared placement check failed. '+' / '.join(errors))
    print('Physical placement verified',checked,'meshes and 3 complete stencil masks')


if __name__=='__main__':
    import finish
    verify(finish.approved(),Path(sys.argv[1]).read_bytes(),finish.sheet)
