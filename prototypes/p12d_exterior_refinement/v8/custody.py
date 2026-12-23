# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Freeze the high-detail build and keep the earlier normal-field comparison reproducible."""
from shutil import copy2
from pathlib import Path
import json
import sys
import numpy as np
from inventory import array
from reader import OUT, HERE, MOVE, PARK, digest, unpack
from taxi import TURN

GLBS=['F5E.glb',PARK,MOVE,TURN]
REPORTS='audit counts_baseline counts_source counts_parked counts_motion counts_taxi reimport fit access lights chute flight intake exhaust rolling turn_clearance restraint curves station development playback path taxi aerial_bounds ink spindles sections response rebuild'.split()


def shade_only(src,target):
    # Verify all the bytes outside the two frame streams as well.
    d,b=unpack(src)
    e,raw=unpack(target)
    assert d==e
    restore=bytearray(raw)
    counts={}
    for obj in e['nodes']:
        if 'mesh' not in obj:continue
        for p in e['meshes'][obj['mesh']]['primitives']:
            for name,index in p['attributes'].items():
                if name not in ('NORMAL','TANGENT'):continue
                u=array(d,b,index)
                v=array(e,restore,index)
                changed=np.any(u!=v,axis=1)
                if not changed.any():continue
                if name=='TANGENT':assert np.array_equal(u[:,3],v[:,3])
                current=counts.setdefault(obj['name'],dict(NORMAL=0,TANGENT=0))
                current[name]+=int(changed.sum())
                v[:]=u
    assert restore==b
    assert all(x['NORMAL']==x['TANGENT'] for x in counts.values())
    return dict(start=digest(src),end=digest(target),changes=counts)


def rebuild(folder,audit):
    """Compare distinct Blender runs, including the maps and clips."""
    from aircraft import fingerprint,STATIONS
    from records import dump,place,load
    primary=OUT/'aircraft-source'
    repeat=OUT/'aircraft-repeat'
    def inventory(root):
        return {i.relative_to(root).as_posix():digest(i) for i in sorted(root.rglob('*')) if i.is_file()}
    files=inventory(primary)
    assert files==inventory(repeat)
    assert len([n for n in files if n.startswith('maps/')])==15
    assert all(files[k]==digest(OUT/k) for k in (MOVE,PARK,TURN,'development.json','station.json','path.json'))
    inspection,raw=unpack(OUT/'F5E.glb')
    direct,data=unpack(primary/'F5E.glb')
    original={n['name'] for n in inspection['nodes']}
    names={n['name'] for n in direct['nodes']}
    assert original-names=={'Gauge_'+str(i) for i in range(1,8)} and names<original
    assert len(names)==381 and len(direct['meshes'])==367
    assert all('mesh' not in n and not n.get('children') for n in direct['nodes'] if n['name'] in STATIONS)
    assert STATIONS<=names and not any(k.startswith('Gauge_') for k in names)
    assert fingerprint(direct,data)==fingerprint(inspection,raw)
    assert load(OUT/'response.json')['aircraft']==files[PARK]
    assert files[PARK]==audit['parked'] and files[MOVE]==audit['motion'] and files[TURN]==audit['taxi']['sha256']
    for k in ('F5E.glb','ink.json','taxi.json','playback.json'):
        place(primary/k,folder/'Airframe'/k)
    report=dict(inspection=audit['sha256'],build=files['F5E.glb'],sha256=files,
                inputs=['aircraft-source','aircraft-repeat'],nodes=len(names),meshes=len(direct['meshes']),
                sockets=sorted(STATIONS),aircraft_nodes=len(fingerprint(direct,data)[0]),
                excluded_station_gauges=sorted(original-names),included_inspection_tools=['GroundSafety_Hook','ServiceGauge_Air'],
                delivery={k:files[k] for k in (PARK,MOVE,TURN)})
    dump(OUT/'rebuild.json',report)
    print('Two matching aircraft builds',len(files),'files',files['F5E.glb'])


def freeze(previous=None,stage=False):
    from records import FREEZE
    audit=json.loads((OUT/'audit.json').read_bytes())
    folder=FREEZE
    folder.mkdir(exist_ok=True)
    for f,h in zip(GLBS,[audit['sha256'],audit['parked'],audit['motion'],audit['taxi']['sha256']]):
        assert digest(OUT/f)==h
    rebuild(folder,audit)
    extra=[]
    if previous:
        before=OUT/('review-'+previous)
        record={n:shade_only(before/n,OUT/n) for n in GLBS}
        (OUT/'normals_delta.json').write_text(json.dumps(record,indent=2))
        extra=['normals_delta','delta']
    for source in [*[OUT/n for n in GLBS],*[OUT/(n+'.json') for n in REPORTS+extra],*([] if stage else HERE.glob('*.py'))]:
        target=folder/source.name
        if not target.exists():copy2(source,target)
        else:assert digest(target)==digest(source),source
    print(folder)


if __name__=='__main__':
    if sys.argv[1:]==['--stage']:freeze(stage=True)
    else:freeze(sys.argv[1] if len(sys.argv)>1 else None)
