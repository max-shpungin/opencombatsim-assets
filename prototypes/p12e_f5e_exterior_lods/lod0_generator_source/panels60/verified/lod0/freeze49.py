# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Preserve a matched immutable LOD0 snapshot and its UE register."""
from data49 import *
import shutil
def freeze(t,ref):
    l=load(t/'identities.json')
    name=next(k for k in l if k.startswith('f5e_'))
    play=next(k for k in l if k.startswith('F-5E-'))
    tag='review-'+l[name][:12]+'-'+l[play][:10]
    dest=work/tag
    act=load(t/'export-check.json')
    record=load(work/ref/'detail/run.json')
    assert (record['source'],record['sha256'],record['playback'])==(l[name],l['Bound.glb'],l[play])
    assert not record['assembly']['errors'] and not record['stock']['missing']
    assert record['scene_result'] and record['case']=='batch'
    files=[t/'runtime'/name,t/'runtime/asset_manifest.toml',t/play,t/'Bound.glb',
          t/'identities.json',t/'export-check.json',t/'sdk.json',t/'metric.json',t/'packed.json',
          t/'Gauges.glb',t/'registration.json',t/'geometry.json',t/'costs.json']
    assert act['identities']['model']==l[name]
    files.extend([t/'blender.json',t/'installation.json',t/'datums.json'])
    files.extend(sorted((t/'checks'/l[name][:12]).glob('*.json')))
    assert len(files)==28
    for m in act['maps']['external_maps']:
        f=t/'runtime/maps'/m['file']
        assert digest(f)==m['sha256']
        files.append(f)
    kept={}
    for f in files:
        path=f.relative_to(t);target=dest/path
        target.parent.mkdir(exist_ok=True,parents=True)
        h=digest(f)
        if not target.exists():shutil.copyfile(f,target)
        assert digest(target)==h
        kept[path.as_posix()]=h
    frame={p.name:digest(p)for p in (work/ref/'detail').glob('*.png')}
    assert {k+'.png'for k in record['frames']}==set(frame)
    obj=dict(files=kept,ue=ref,sha256=frame)
    ix=dest/'snapshot.json'
    if ix.exists():assert load(ix)==obj
    else:dump(ix,obj)
    print(tag,len(frame),'frames',digest(ix))
if __name__=='__main__':freeze(scratch,sys.argv[1])


