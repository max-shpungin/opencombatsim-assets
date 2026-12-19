"""Measure sky visibility near the instructor's horizon from a pair of seated eyes.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
from hashlib import sha256
import json
from math import sin, cos, tan, radians
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
CASES = ('zero', '58', '64', '72', 'left', 'right', 'high', 'low')


def aperture(raw):
    from mathutils import Vector
    from verify_eyes import scene, DATUM, IPDS
    _,tree,owners,_,_,_,_ = scene(raw)
    apr = {}
    e=DATUM[1]
    src = [('zero',e)]+[(str(width), e) for width in IPDS]
    src += [('left',e+Vector((-75.,0.,0.))), ('right',e+Vector((75.,0.,0.))),
            ('high',e+Vector((0.,0.,40.))), ('low',e+Vector((0.,0.,-40.)))]
    aa = [radians(x*.05) for x in range(-160,161)]
    ee = [radians(x*.05) for x in range(-100,101)]
    directions = [Vector((sin(a),cos(a),tan(t))) for t in ee for a in aa]
    for key,origin in src:
        ipd = 0 if key=='zero' else int(key) if key.isnumeric() else 64
        both = np.zeros((len(ee),len(aa)),dtype=np.uint8)
        cache={}
        for side in (-1,1):
            loc = origin + Vector((side*ipd/2,0,0))
            if tuple(loc) not in cache:
                cache[tuple(loc)] = np.fromiter((tree.ray_cast(loc,d)[2] is None for d in directions),
                                               count=len(directions),dtype=np.bool_).reshape(both.shape)
            both+=cache[tuple(loc)]
        apr[key]=both
    return np.stack([apr[k] for k in CASES])


def measure():
    path = HERE/'f5f_2seat.glb'
    before = sys.argv[-1]
    assert re.fullmatch('[0-9a-f]{7,40}',before)
    base = HERE.parents[1]
    result = {}
    for name,raw in [(before,subprocess.check_output(
            ['git','show',f'{before}:{path.relative_to(base).as_posix()}'],cwd=base)),
            ('present',path.read_bytes())]:
        key = sha256(raw).hexdigest()
        data = aperture(raw)
        assert data.shape == (len(CASES),201,321)
        assert key not in result or np.array_equal(data,result[key])
        result[key] = data
        result[name] = np.array(key)
    # Save only a bit mask at fixed ray directions. This does not contain
    # image samples from the review captures or the photographic material.
    path = HERE/'_renders'/'aperture.npz'
    np.savez_compressed(path,**result)


def label(canvas,pt,txt):
    from PIL import ImageDraw,ImageFont
    font = ImageFont.load_default(size=16)
    ImageDraw.Draw(canvas).text(pt,txt,font=font,fill=(228,236,239))


def diagram(fields, summary, before, out):
    from PIL import Image
    ink = np.array([[24,30,37],[87,111,137],[201,230,243]],'u1')
    names = (('58','58 mm IPD'),('64','64 mm IPD'),('72','72 mm IPD'),
             ('left','75 mm left'),('right','75 mm right'),
             ('high','40 mm up'),('low','40 mm down'))
    fig = Image.new('RGB',(1131,1584),(32,42,52))
    label(fig,(12,7),'P-11   /   Instructor view   /   16° wide by 10° high, centred on the horizon')
    label(fig,(12,33),'Sky visible to neither, one or both eyes runs dark to light.   Amber loses an eye.   Mint gains one.   Translations use 64 mm IPD.')
    for j,title in enumerate((before,summary['present'][:12],'Change in eye count')):
        label(fig,(115+j*340,62),title)
    for row,(key,title) in enumerate(names):
        i = CASES.index(key)
        b,c = fields[summary['before']][i],fields[summary['present']][i]
        delta = (ink[b].astype('f')*.47).astype('u1')
        delta[b>c] = (255,166,34)
        delta[b<c] = (32,235,174)
        y = 91+row*212
        label(fig,(8,y+82),title)
        loss = summary['cases'][key]['both']['lost']
        label(fig,(8,y+108),str(loss)+' lost')
        for j,img in enumerate((ink[b],ink[c],delta)):
            fig.paste(Image.fromarray(img[::-1]),(115+j*340,y))
    fig.save(out/'vr_instructor_field.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous',default='bdd6597',help='Seven to forty hex digits')
    previous = parser.parse_args().previous
    assert re.fullmatch('[0-9a-f]{7,40}',previous)
    out = HERE/'_renders'
    out.mkdir(parents=True,exist_ok=True)
    subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1','-t','1',
                    '-P',str(Path(__file__).resolve()),'--','--worker',previous],check=True)
    fields = np.load(out/'aperture.npz')
    report = dict(before=str(fields[previous]),present=str(fields['present']),cases={},
                  step_deg=.05,azimuth_deg=[-8,8],elevation_deg=[-5,5],samples=201*321)
    assert sha256((HERE/'f5f_2seat.glb').read_bytes()).hexdigest()==report['present']
    for i,key in enumerate(CASES):
        b,c = fields[report['before']][i],fields[report['present']][i]
        metrics = {}
        for depth,name in enumerate(('either','both'),1):
            missed = np.argwhere((b>=depth) & (c<depth))
            gain = int(((b<depth)&(c>=depth)).sum())
            limits = [(m-[100,160]).tolist() for m in (missed.min(0),missed.max(0))] if len(missed) else []
            metrics[name] = dict(previous=int((b>=depth).sum()),current=int((c>=depth).sum()),
                                 lost=len(missed),gained=gain,
                                 lost_extents_el_az_deg=(np.asarray(limits)*.05).round(3).tolist())
        report['cases'][key] = metrics
        print(key,'lost and gained, either then both',
              [(d['lost'],d['gained']) for d in metrics.values()])
    (out/'aperture.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    diagram(fields,report,previous,out)


if __name__ == '__main__':
    if len(sys.argv)>2 and sys.argv[-2]=='--worker':
        sys.dont_write_bytecode = True
        sys.path.insert(0,str(HERE))
        measure()
    else:
        main()
