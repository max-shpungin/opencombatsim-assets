# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reduce consecutive captures, retaining original CSV samples and integrity digests."""
from pathlib import Path
import hashlib, json, math, datetime, csv
from statistics import median
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
import os
variant=os.getenv('OCS_HEEL_GUARD')
repeat=variant in ('1','u','clean','controls')
rerun='evidence/p4controls' if variant=='controls' else 'evidence/p4satin' if variant=='clean' else 'evidence/p4fix' if variant=='u' else 'evidence/p4uv'
dest=root/(rerun if repeat else 'evidence/p4')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
spec=read(root/'_renders/preserve/GPU-Baseline-250k/benchmark.json')
models=dict(A=spec['baseline'],B=read(dest/'change.json' if repeat else root/'pass3_approval.json')['candidate_sha256'])
order='ABBABAAB'
out=dict(models=models,order=order,metric='UE 5.9 CSV GPUTime ms',condition=spec['frozen_views'],target_ms=.5,
         reduction='Discard 16 at each end of 128. Median and nearest-rank p95 by arm. Pair consecutive launches and subtract A from B using per-launch medians.',runs={},summary={})
data=defaultdict(lambda:defaultdict(list))
launches=defaultdict(dict)
def metric(x):
    return dict(n=len(x),median=round(median(x),6),p95=sorted(x)[math.ceil(.95*len(x))-1],minimum=min(x),maximum=max(x))
samples=[]
for i,arm in enumerate(order):
    name=f'{i:02d}'+arm
    d=dest/'gpu'/name
    r=read(d/'record.json')
    assert r['model']==models[arm]==sha(root/r['source']) and r['key']==name
    assert r['frames']==spec['frozen_views'] and r['states']['day']==spec['day_state']
    for f,h in r['hashes'].items(): assert sha(d/f)==h
    imp=read(d/'import.json')
    assert imp['sha256']==r['model'] and len(imp['bindings'])==456
    info=out['runs'][name]=dict(engine=r['engine'],sha256=sha(d/'record.json'),shots={k:v for k,v in r['hashes'].items() if k.endswith('.png')})
    rows=list(csv.reader((d/'telemetry.csv').read_text().splitlines(),skipinitialspace=True))[1:]
    hw=[]
    for row in rows:
        if len(row)!=10:continue
        t=datetime.datetime.strptime(row[0],'%Y/%m/%d %H:%M:%S.%f').timestamp()
        if any(s['start']<=t<=s['end'] for s in r['series']):hw.append(row)
    assert hw
    info.update(device=hw[0][1],driver=hw[0][2],sampled_clocks_MHz=metric([int(v[4]) for v in hw]),
                temperature_C=metric([int(v[6]) for v in hw]),power_states=sorted(set(v[3] for v in hw)))
    assert len(r['series'])==8
    buckets=defaultdict(list)
    for seq in r['series']:
        group=('pilot','instructor')[seq['seat']]+'_'+seq['mode']
        values=seq['rows']
        csvpath=root.parent/'ue5_harness/Saved/Profiling/CSV'/(seq['label']+'.csv')
        if csvpath.exists():assert sha(csvpath)==seq['file_sha256']
        for k,v in values.items():
            assert len(v)==128 and min(v[16:-16])>0
            data[group,arm][k].extend(v[16:-16])
        buckets[group].extend(values['GPUTime'][16:-16])
        for j in range(128):
            samples.append([name,group,seq['label'],j,int(16<=j<112),*[values[k][j] for k in ('GPUTime','FrameTime','RHI/DrawCalls','RHI/PrimitivesDrawn')]])
    for group,values in buckets.items():
        assert len(values)==192
        launches[group][name]=median(values)
for group,byname in launches.items():
    stats={arm:{k:metric(x) for k,x in data[group,arm].items()} for arm in 'AB'}
    ga,gb=[stats[k]['GPUTime'] for k in 'AB']
    assert ga['n']==gb['n']==768
    diffs=[]
    for j in range(0,8,2):
        pair={order[i]:byname[f'{i:02d}'+order[i]] for i in (j,j+1)}
        diffs.append(round(pair['B']-pair['A'],6))
    delta=round(gb['median']-ga['median'],6)
    print(group,ga['median'],gb['median'],delta,'p95',ga['p95'],gb['p95'],'pairs',diffs)
    out['summary'][group]=dict(stats=stats,launch_medians=byname,pairs=diffs,median_delta=delta,
         p95_delta=round(gb['p95']-ga['p95'],6),margin=round(.5-delta,6),median_within_target=delta<=.5)
assert len(launches)==4
with (dest/'gpu-frames.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['run','seat_mode','series','frame','retained','gpu_ms','frame_ms','rhi_draws','rhi_primitives'])
    w.writerows(samples)
out['frames_sha256']=sha(dest/'gpu-frames.csv')
(dest/'benchmark.json').write_bytes((json.dumps(out,indent=2)+'\n').encode())
