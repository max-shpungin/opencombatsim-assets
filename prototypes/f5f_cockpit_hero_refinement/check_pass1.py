# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read raw UE output. --freeze retains the reviewed originals once. --verify checks the archive."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

from pass1 import HERE, OUT, GLB, EXPECTED

INDEX = HERE/'pass1.json'
KEEP = ['night_lean0','day_eye1','night_eye1','day_sight0','night_sight0','cold_sight0',
        'day_low1','matte_low1','day_across1','engine_hydraulic1','flight_hydraulic1']
KEEP += [f'{k}{i}' for i in (0,1) for k in ('cold_scan','day_scan','dim_scan','night_scan',
                                             'night_bank','flat_scan')]
OLD = GLB.parent
POSE = ('seat','eye_rfu_mm','offset_rfu_mm','pitch','yaw','hfov','size')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(key):
    with Image.open(OUT/(key+'.png')) as image:
        return np.asarray(image.convert('RGB'),dtype=np.float32)


def region(a, box):
    x,y,w,h = box
    return a[y:y+h,x:x+w]


def delta(a,b,box):
    d = np.abs(region(a,box)-region(b,box)).mean(2)
    return dict(xywh=box, mean=round(float(d.mean()),3), p99=round(float(np.percentile(d,99)),2),
                pixels_above_4=int(np.sum(d>4.)))


def intensity(a,box):
    return round(float(np.percentile(region(a,box).mean(2),98)),2)


def pose(r):
    return {k:r[k] for k in POSE}


def measure():
    assert digest(GLB)==EXPECTED
    data=json.loads((OUT/'run.json').read_bytes())
    report=json.loads((OUT/'editor.json').read_bytes())
    prior=json.loads((OLD/'measurements.json').read_bytes())
    assert report['sha256']==prior['sha256']==EXPECTED
    assert not report['errors'] and not report['interchange_sides']['mismatches']
    assert len(report['bindings'])==456 and len(report['instrument_seats'])==178
    assert len([n for n in report['instrument_seats'] if 'Needle_' in n])==59
    assert data['materials']['lamps']==110
    assert data['exposure']['auto_exposure_bias']==1
    frames=data['frames']
    previous={}
    roi={}
    for seat in (0,1):
        def frame(tag,view='scan'):
            return f'{tag}_{view}{seat}'
        for tag,old in zip(('day','night'),(('day','night'),('A','B'))[seat]):
            key=old+'_1920'
            row=prior['frames'][key]
            assert digest(OLD/'evidence'/(key+'.png'))==row['sha256']
            assert pose(row['pose'])==pose(frames[frame(tag)]) and not row['pose']['hood_fitted']
            previous[key]=row['sha256']
        for view,tags in [('scan',('cold','day','dim','night','unlit','flat','matte')),
                          ('bank',('unlit','dim','night','noflood')),
                          ('low',('day','matte')),('grazing',('day','matte'))]:
            assert all(pose(frames[frame(label,view)])==pose(frames[frame(tags[0],view)]) for label in tags)
        row=roi[seat]={}
        # Fixed pixel boxes on 1920x1080 front/rear monitors and 1600x1080 console views.
        # Display RGB code values, not calibrated luminance or a legibility threshold.
        flight,engine,console = [
            ((530,522,125,117),(1330,530,172,167),(690,466,225,106)),
            ((640,604,132,137),(1376,662,183,159),(375,302,227,98))][seat]
        for box,key,view in ((flight,'flight','scan'),(engine,'engine','scan'),(console,'console','bank')):
            series=[intensity(read(frame(k,view)),box) for k in ('unlit','dim','night')]
            assert series[0]<series[1]<series[2],(seat,key,series)
            row[key]=dict(xywh=box,p98_off_dim_full=series)
        row['shadow']=delta(read(frame('day')),read(frame('flat')),(410,425,1100,530))
        row['reflection']=delta(read(frame('day','low')),read(frame('matte','low')),
                                [(220,315,450,390),(495,333,370,350)][seat])
        row['flood']=delta(read(frame('night','bank')),read(frame('noflood','bank')),console)
        for k in ('shadow','reflection','flood'):
            assert row[k]['pixels_above_4']>100
    assert pose(frames['engine_hydraulic1'])==pose(frames['flight_hydraulic1'])
    hydraulic={}
    for label,x in [('left',246),('right',313)]:
        box=(x,410,66,141)
        values=[intensity(read(k+'_hydraulic1'),box) for k in ('flight','engine')]
        assert values[1]>values[0]
        hydraulic[label]=dict(xywh=box,p98_flight_only_engine_only=values)
    logs=(OUT/'ue.log').read_text(errors='replace')
    assert 'Failed to compile Material' not in logs and 'LogPython: Error:' not in logs
    for name,meta in frames.items():
        assert 'UE1 captured '+name in logs
        with Image.open(OUT/(name+'.png')) as image:
            assert list(image.size)==meta['size']
    return dict(candidate_sha256=EXPECTED,baseline_ue=previous,exposure=data['exposure'],
                engine=data['engine'],materials=data['materials'],measurements=roi,hydraulic=hydraulic,
                import_counts=dict(bindings=len(report['bindings']),instruments=len(report['instrument_seats']),
                    slots=report['interchange_sides']['slots'],eyes_cm=report['design_eye_uu'],
                    max_translation_error_cm=report['max_translation_error_uu']),
                frames={k:frames[k] for k in KEEP},states=data['states'],
                ue_captures={f'evidence/p1/{k}.png':digest(OUT/(k+'.png')) for k in KEEP})


def main():
    cli=argparse.ArgumentParser()
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=cli.parse_args()
    if args.verify:
        assert digest(INDEX) in (HERE/'CHECKPOINT.md').read_text(encoding='utf-8')
        record=json.loads(INDEX.read_bytes())
        assert digest(GLB)==record['candidate_sha256']==EXPECTED
        for path,expected in record['ue_captures'].items():
            assert digest(HERE/path)==expected,path
        for key,expected in record['baseline_ue'].items():
            assert digest(OLD/'evidence'/(key+'.png'))==expected,key
        print('Verified',len(record['ue_captures']),'frozen frames, four originals and GLB.')
        return
    record=measure()
    print(json.dumps([record['measurements'],record['hydraulic']],indent=2))
    if args.freeze:
        if INDEX.exists() or (HERE/'evidence/p1').exists():
            raise FileExistsError('Preserve existing review. Use a new version for a revised checkpoint.')
        (HERE/'evidence/p1').mkdir(parents=True)
        for path in record['ue_captures']:
            shutil.copyfile(OUT/Path(path).name,HERE/path)
        INDEX.write_bytes((json.dumps(record,indent=2)+'\n').encode('utf-8'))


if __name__=='__main__':
    main()
