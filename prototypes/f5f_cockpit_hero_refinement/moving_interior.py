# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Omit only concealed planar lands on the moving controls, after panel fitting."""
import json

import numpy as np

import backs
from relief_backs import covered
from wheel_backs import separate

CAPS={
    'engine_start_l_btn':12,'engine_start_r_btn':12,'engine_start_l_btn_001':12,
    'intercom_volume_knob':26,'nav_mode_knob':6,'tacan_mode_knob':4,
    'tacan_test_lamp':10,'tacan_volume_knob':6,'uhf_freq_mode_knob':6,'uhf_function_knob':6,
}

SUPPORT=('Pilot_Panels','Instructor_Panels','Pilot_Fittings')


def apply(a,sheet,repack):
    from check_pass3 import Export
    from handoff import covers,flex

    assert not a.pending
    model=Export(a.encode(),read_art=False)
    meta={node['name']:node.get('extras',{}) for node in a.doc['nodes']}
    prior=json.loads(backs.PRIOR.read_bytes())['run']['frames']
    eyes=np.array([frame['eye_rfu_mm'] for frame in prior.values()])[:,[0,2,1]]*[1,1,-1]
    poses=[s+[e[0],e[2],-e[1]] for i,s in enumerate(backs.STATIONS)
           for module in (covers,flex) for e,_,_ in module.poses(i).values()]
    eyes=np.unique(np.vstack([eyes,backs.interior(),backs.extra_origins(a),poses]),axis=0)
    fixed=np.vstack([tri for tri,_ in backs.shell(a,SUPPORT).values()])
    area=np.linalg.norm(np.cross(fixed[:,1]-fixed[:,0],fixed[:,2]-fixed[:,0]),axis=1)
    order=np.argsort(-area,kind='stable')
    support=fixed[order[area[order]>60]]

    masks={}
    for name,size in CAPS.items():
        lamp=name=='tacan_test_lamp'
        k=name,'F2_Annunciators' if lamp else 'F2_Finishes'
        part=a.parts[k]
        material=a.doc['materials'][part['material']]
        assert not material.get('doubleSided') and material.get('alphaMode','OPAQUE')=='OPAQUE'
        ex=meta[name]
        kind='indicator_lamp' if lamp else 'momentary' if name.startswith('engine_start') else 'rotary'
        assert ex['ocs_control_kind']==kind and ex['ocs_axis']=='z'
        travel=abs(ex.get('ocs_travel_mm',0.))
        if name=='intercom_volume_knob':
            # This dial rides on the sliding intercom switch. Project the
            # entire disk of both rear-facing planes at every slider depth.
            assert ex['ocs_coaxial']=='intercom_sw'
            travel=abs(meta['intercom_sw']['ocs_pull_mm'])
            assert travel==3.5 and np.allclose(model.transforms[name],model.transforms['intercom_sw'])
        else:
            assert not ex.get('ocs_coaxial') and not ex.get('ocs_pull_mm')
        v,n,t,f=a.unpack(k)
        mask=backs.normals(v[f])[:,1]<-.99999
        assert mask.sum()==size and np.ptp(v[f[mask],1],axis=1).max()<1.e-6
        assert not mask[part['extras']['source_runs'][0][1]:].any()
        q=v[f[mask]].reshape(-1,3)
        assert covered(eyes,support,model.transforms[name],1,q,travel,kind=='rotary'),name
        masks[k]=mask

    # Detach the unmodified controls sharing the same source streams.
    separate(a,masks,[k for k in a.parts if isinstance(k,tuple) and k not in masks])
    for k,mask in masks.items():
        v,n,t,f=a.unpack(k)
        kept=v[f[~mask]].reshape(-1,3)
        assert np.array_equal(kept.min(0),v.min(0)) and np.array_equal(kept.max(0),v.max(0))
        repack(a,k,v,n,t,f,~mask)
    print('Screened control backs',len(eyes),'origins',sum(CAPS.values()),'triangles',flush=True)
