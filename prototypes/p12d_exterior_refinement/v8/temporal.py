# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspect the local image changes found by footage.scan in consecutive UE frames."""
import sys
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import numpy as np
from PIL import Image
from records import OUT,OWNER,FILMS,load,folder,digest,dump
from footage import compact
from plates import Sheet,LABEL,ACCENT,WARM,FOIL
from chapters import label

ROOT=OWNER/'Fixed'
W,H=512,288


def example(directory,sizes,indices):
    # This test detects moving high-contrast edges as well as flashes.
    # It has no motion compensation. Group neighbouring detections and
    # locate the densest 1:1 crop in the peak frame of each group.
    @lru_cache(maxsize=4)
    def grid(i):
        return compact(directory/f'f{i:05d}.png',sizes,sha256())
    largest=-1
    for n in indices:
        a,b,c=[grid(n+i) for i in (-1,0,1)]
        m=((c-b>32)&(a-b>32))|((b-c>32)&(b-a>32))
        assert m.mean()>.004
        if m.sum()>largest:
            largest=int(m.sum())
            index=n
            hot=m
    unit=sizes[0]//240
    h,w=H//unit,W//unit
    total=np.pad(hot,((1,0),(1,0))).cumsum(0).cumsum(1)
    density=total[h:,w:]-total[h:,:-w]-total[:-h,w:]+total[:-h,:-w]
    y,x=[int(k)*unit for k in np.unravel_index(density.argmax(),density.shape)]
    box=[x,y,x+W,y+H]
    return dict(candidates=indices,peak=index,area_fraction=largest/hot.size,region_ltrb=box,
                sample_sha256=[digest(directory/f'f{index+i:05d}.png') for i in (-1,0,1)])


def rows(scan):
    report=[]
    offset=0
    for part in scan['source_frames']:
        key=part['folder']
        directory=folder(scan['job'])/key
        for cut in part['shots']:
            runs=[]
            for n in cut['flashes']:
                if not runs or n-runs[-1][-1]>4:runs.append([])
                runs[-1].append(n)
            for group in runs:
                entry=example(directory,part['size'],group)
                index=entry['peak']
                assert cut['offset']<index<cut['offset']+cut['frames']-1
                report.append(dict(folder=key,view=cut['view'],timecode=label(index+offset),
                    film_frame=index+offset+1,**entry))
        if not key.startswith('quad'):offset+=part['frames']
    return report


def trace(number):
    name=FILMS[number]
    scan=load(ROOT/(name+'-scan.json'))
    assert digest(OUT/(name+'.mp4'))==scan['film']
    examples=rows(scan)
    sheets=[]
    for start in range(0,len(examples),5):
        batch=examples[start:start+5]
        tag='Peak-'+str(number+1)+'-'+str(1+start//5)+'.png'
        sheets.append(tag)
        sheet=Sheet(58+4*(W+14),187+len(batch)*(H+60),'Three successive frames','TEMPORAL CHECK',
                    name+'     /     UE SOURCE',WARM)
        for line,row in enumerate(batch):
            directory=folder(scan['job'])/row['folder']
            y=126+line*(H+60)
            for i in range(4):
                step=0 if not i else i-2
                x=36+i*(W+14)
                with Image.open(directory/('f%05d.png'%(row['peak']+step))) as f:
                    rgb=f.convert('RGB')
                    tile=rgb.crop(row['region_ltrb']) if i else rgb.resize((W,H),Image.Resampling.LANCZOS)
                sheet.im.paste(tile,(x,y))
                sheet.p.rectangle((x,y+H,x+W-1,y+H+45),FOIL)
                message=(row['folder']+' / '+row['view']).replace('_',' ') if not i else ['','Previous','Peak change','Following'][i]
                ref=row['timecode'] if not i else 'Frame '+str(row['film_frame']+step)
                sheet.text(x+12,y+H+22,message,18,LABEL,True)
                sheet.text(x+W-14,y+H+22,ref,17,WARM if i==2 else ACCENT,False,'rm')
        sheet.save(ROOT/tag)
    count=sum(len(r['candidates']) for r in examples)
    result=dict(job=scan['job'],movie=name+'.mp4',sha256=scan['film'],sheets=sheets,flagged=count,reads=examples,
         method='240 x 135 luma grid per UE source frame, ignoring cuts. Flag above 0.4 percent of cells '
                'more than 32 levels above both neighbours or below both. Group within four frames. '
                'No optical flow. The peak frame is the first largest area within each group. '
                'Left column gives context. The next three are the same native 512 x 288 region around '
                'the densest cluster. Timecode starts at zero. Film frames start at one. Source indices start at zero.')
    dump(ROOT/(name+'-motion.json'),result)
    print(name,count,len(examples),sheets,flush=True)


if __name__=='__main__':
    for n in (map(int,sys.argv[1:]) if len(sys.argv)>1 else range(4)):trace(n)
