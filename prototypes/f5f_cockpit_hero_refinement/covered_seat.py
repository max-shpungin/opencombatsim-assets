# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Retain every seat face with an open ray to the crew or inspection origins.

First test the whole stock, then with all proposed internal faces gone.
A restoration only adds occlusion. No change to any retained vertex.
"""
import sys, json, subprocess, tempfile
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
sys.dont_write_bytecode=True
import backs


def certify(folder):
    with np.load(folder/'seat_test.npz') as src:
        data={'seat':(src['tri'],src['mask'])}
        active={'seat':src['mask'].astype(int)}
        origins=src['origins']
    print('Before probes',len(origins),int(active['seat'].sum()),flush=True)
    for _ in range(2):
        backs.certify(data,active,origins)
        print('After probes',int(active['seat'].sum()),flush=True)
    np.save(folder/'seat_result.npy',active['seat']>0)


def select(a,node):
    import visibility
    names=(node,)
    table=backs.shell(a,names)
    key=node+':Northrop_Albedo_PBR'
    tri,valid=table[key]
    assert len(table)==1 and valid.all()
    views,_=visibility.views(node,(160,257,319))
    frame=json.loads(backs.PRIOR.read_bytes())['run']['frames']
    eyes=np.array([p['eye_rfu_mm'] for p in frame.values()])[:,[0,2,1]]*[1,1,-1]
    origins=np.unique(np.vstack([eyes,backs.interior(),backs.extra_origins(a),views[:,:3]]),axis=0)
    exposed=visibility.sweep(views,tri,tri)
    valid[[i for i,_ in exposed]]=False
    assert np.isfinite(origins).all()
    with tempfile.TemporaryDirectory(dir=backs.OUT) as tmp:
        folder=Path(tmp)
        np.savez_compressed(folder/'seat_test.npz',tri=tri,mask=valid,origins=origins)
        subprocess.run(['blender','-b','--factory-startup','-t','1','--python-exit-code','1',
                        '-P',__file__,'--',tmp],check=True)
        mask=np.load(folder/'seat_result.npy')
    if mask.any():
        rows=visibility.confirm(table,{key:np.flatnonzero(mask)},names)
        for _,i,*_ in rows['exposed']:mask[i]=False
    print(node,'fully screened',int(mask.sum()),flush=True)
    return mask


def apply(a,sheet,repack):
    for node in ('EjectionSeat_Front','EjectionSeat_Rear'):
        k=(node,'Northrop_Albedo_PBR')
        mask=select(a,node)
        if mask.any():
            v,n,t,f=a.unpack(k)
            assert np.allclose(v[f[~mask]].min((0,1)),v.min(0))
            assert np.allclose(v[f[~mask]].max((0,1)),v.max(0))
            repack(a,k,v,n,t,f,~mask)
            from finish import refresh
            refresh(a)


if __name__=='__main__':
    certify(Path(sys.argv[sys.argv.index('--')+1]))
