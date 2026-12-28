# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Collapse bit-identical static or machined rows within a single stream."""
import numpy as np
from layout import intercom


def apply(a,sheet,repack):
    owners={}
    for k,pr in a.parts.items():
        if not isinstance(k,tuple):
            continue
        streams=tuple(pr['attributes'].values())+(pr['indices'],)
        for j in streams:
            owners.setdefault(j,set()).add(streams)
    done=set()
    for key,part in a.parts.items():
        if not isinstance(key,tuple):
            continue
        node,mat=key
        if mat not in ('F2_Finishes','F2_hardware_Paint_PBR','E3_shell_Paint_PBR',
                       'Northrop_Albedo_PBR'):
            continue
        if node in ('E3_RubberHood','RadarScope_APQ159','Rear_RadarScope_APQ159',
                    'stick_roll_Front','stick_roll_Rear'):
            continue
        if part['indices'] in done or 'TEXCOORD_0' not in part['attributes']:
            continue
        if any(len(owners[j])>1 for j in (*part['attributes'].values(),part['indices'])):
            continue
        done.add(part['indices'])
        v,n,t,f=a.unpack(key)
        rows=np.column_stack((v,n,t)).astype('<f4').view('V32').ravel()
        _,i,rev=np.unique(rows,return_index=True,return_inverse=True)
        first=i[rev.reshape(-1)]
        if node=='Pilot_Panels' and mat in ('F2_Finishes','F2_hardware_Paint_PBR'):
            hold=intercom(v,mat)
            first[hold]=np.flatnonzero(hold)
        if np.array_equal(first,np.arange(len(v))):
            continue
        idx,back=np.unique(first[f],return_inverse=True)
        faces=back.reshape(-1,3)
        assert rows[idx][faces].tobytes()==rows[f].tobytes()
        a.put(key,v[idx],n[idx],t[idx],faces)
