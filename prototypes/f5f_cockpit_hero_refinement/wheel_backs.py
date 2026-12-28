# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Allocate the underside of tuning wheels using only fixed opaque support.

Each copy is tested in place. The solid test covers the swept disk,
including any shared axis. Never count an adjacent control, pointer,
rotating skirt or post as the required panel. Restore the whole plate
if any profile, bearing or line of sight is uncertain.
"""
import json
import numpy as np

import backs
from relief_backs import family, tandem, covered


GROUPS=(
    (26,1,tandem('tacan_channel_units','tacan_channel_tens','uhf_channel_knob',
                 'uhf_tuning_2_knob','uhf_tuning_4_knob')),
    (22,1,tandem('uhf_tuning_1_knob','uhf_tuning_3_knob','uhf_tuning_5_knob')),
    (22,2,tandem('gear_downlock_override')),
    (14,2,tandem('gear_flap_warning_silence')),
    (14,2,tandem('accelerometer_reset')),
)


def separate(a,keys,others):
    # Reuse one stream across every identical copy. A wheel with an
    # exposed bottom retains the original indices and shared attributes.
    keep={i for k in others for i in [a.parts[k]['indices'],*a.parts[k]['attributes'].values()]}
    copies={}
    for k in keys:
        part=a.parts[k]
        for host,field in [(part,'indices')]+[(part['attributes'],z) for z in part['attributes']]:
            old=host[field]
            if old not in keep:
                continue
            if old not in copies:
                spec=a.doc['accessors'][old]
                view=a.doc['bufferViews'][spec['bufferView']]
                copies[old]=len(a.doc['accessors'])
                a.doc['accessors'].append(dict(spec,bufferView=len(a.doc['bufferViews'])))
                a.doc['bufferViews'].append(dict(view,byteOffset=len(a.blob)))
                stream=a.array(old).tobytes()
                a.blob+=stream+bytes(-len(stream)%4)
            host[field]=copies[old]


def apply(a,sheet,repack):
    from check_pass3 import Export
    assert not a.pending
    model=Export(a.encode(),read_art=False)
    meta={node['name']:node.get('extras',{}) for node in a.doc['nodes']}
    controls={q['ocs_control_id']:q for q in meta.values() if 'ocs_control_id' in q}
    prior=json.loads(backs.PRIOR.read_bytes())['run']['frames']
    eyes=np.array([p['eye_rfu_mm'] for p in prior.values()])[:,[0,2,1]]*[1,1,-1]
    eyes=np.unique(np.vstack((eyes,backs.interior(),backs.extra_origins(a))),axis=0)
    shell=backs.shell(a,backs.STATIC)
    static=np.vstack([tri for tri,_ in shell.values()])
    area=np.linalg.norm(np.cross(static[:,1]-static[:,0],static[:,2]-static[:,0]),axis=1)
    order=np.argsort(-area,kind='stable')
    support=static[order[area[order]>12]]
    savings={}
    for size,ax,names in GROUPS:
        keys=family(a,names,'F2_Finishes')
        masks={}
        for k in keys:
            ex=meta[k[0]]
            assert ex['ocs_axis']=='xzy'[ax] and not ex.get('ocs_pull_mm')
            assert ex['ocs_control_kind']==('rotary' if ax==1 else 'momentary')
            travel=abs(ex.get('ocs_travel_mm',0.))
            v,n,t,f=a.unpack(k)
            mask=backs.normals(v[f])[:,ax]<-.99999
            assert mask.sum()==size
            q=v[f[mask]].reshape(-1,3)
            assert np.ptp(q[:,ax])<.0001
            if ax==1:
                # Preserve the full spindle bore, upper die, white cap
                # and indexing bar. Only the lower plane can be omitted.
                assert abs(q[0,1]-.26)<.001 and not travel
                assert mask[sum(c for _,c in a.parts[k]['extras']['source_runs'][:2]):].sum()==size
            # TACAN units share the band selector's axial motion.
            # Enclose its entire stroke as well as the rotation.
            if 'ocs_coaxial' in ex:
                slide=controls[ex['ocs_coaxial']]
                travel=abs(slide.get('ocs_pull_mm',slide.get('ocs_travel_mm')))
                assert ax==1 and travel==3.5
            if covered(eyes,support,model.transforms[k[0]],ax,q,travel,ax==1):
                masks[k]=mask
        if not masks:
            continue
        separate(a,masks,[k for k in keys if k not in masks])
        for k,mask in masks.items():
            assert np.array_equal(mask,next(iter(masks.values())))
            v,n,t,f=a.unpack(k)
            kept=v[f[~mask]].reshape(-1,3)
            assert np.array_equal(kept.min(0),v.min(0)) and np.array_equal(kept.max(0),v.max(0))
            repack(a,k,v,n,t,f,~mask)
            savings[k[0]]=size
    print('Bedded controls',len(eyes),'origins',savings,'saving',sum(savings.values()),flush=True)
