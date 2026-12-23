# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Keep the glass-only and lighting controls separate. Register the film on each camera."""
from pathlib import Path
from PIL import Image
import sys
from records import Job,OWNER,OUT,load,dump,place,digest,matches,MATCH
from plates import Sheet,LABEL,ACCENT,WARM
from screen_test import distance

OPEN=(0,9,18,28,36,41,45,50,56,64,74,89,102,117,132,149)
SHUT=(0,78,133,179)
SAMPLES=(.8,1.2,1.6,2.6)
GROUPS={'control':(0.,0.),'full':(1.,0.),'fill':(1.,.148)}
DEST=OWNER/'Controls'/'Aperture'


def print_sheet(job,items,title,labels,tag,name,box):
    a,b,c,d=box
    w,h=c-a,d-b
    sheet=Sheet(2*w+86,186+len(items)*(h+60),title,'V8    /    MATERIAL STUDY',tag)
    for i,prefix in enumerate(items):
        y=126+i*(h+60)
        for j,(key,label) in enumerate(labels):
            x=36+j*(w+14)
            with Image.open(job.png(prefix+'_'+key)) as f:
                assert f.size==(1920,1080)
                sheet.im.paste(f.crop(box).convert('RGB'),(x,y))
            sheet.text(x+10,y+h+23,label,18,LABEL,True)
            sheet.text(x+w-12,y+h+23,items[prefix],17,(WARM,ACCENT)[j],False,'rm')
    sheet.save(DEST/(name+'.png'))


def compare(code,film=None):
    from cinema import camera_path
    audit=load(OUT/'audit.json')
    test=Job(code,'v8',audit)
    assert test.data['aircraft_only'] and 'lip_probe' in test.data['groups']
    keys={**{f'arc{i:03d}':('walk','arc_open',i) for i in OPEN},
          **{f'shut{i:03d}':('walk','arc_closed',i) for i in SHUT},
          **{f'seat{i:03d}':('film','canopy_sweep',round(t*30)) for i,t in enumerate(SAMPLES)}}
    controls={}
    for k in keys:
        ref=test.frames[k+'_control']
        group,view,i=keys[k]
        if group=='walk':
            v=camera_path(view,i/(149. if view=='arc_open' else 179.))
            assert matches(ref,dict(v,size=[1920,1080]),MATCH+('t',))
        else:
            assert abs(ref['t']-i/30.)<1.e-6
        samples={}
        for s,values in GROUPS.items():
            key=k+'_'+s
            v=test.frames[key]
            assert matches(ref,v,MATCH+('t',)) and (v['aperture'],v['fill'])==values
            p=test.png(key)
            if not film:place(p,DEST/p.name)
            samples[s]=dict(file=p.name,sha256=digest(p))
        controls[k]=dict(camera={f:ref[f] for f in (*MATCH,'t')},sources=samples)
    assert len(controls)==24
    if not film:
        region=(778,202,1133,370)
        for key in ('arc000','arc036','shut000','shut078','shut133','shut179'):
            area=region if key.startswith('arc') else (0,0,1920,1080)
            diff=distance(test.png(key+'_control'),test.png(key+'_full'),area)
            controls[key].update(roi_ltrb=area,delta=diff)
            print(key,diff)
        print_sheet(test,{'arc000':'Nose','arc036':'Forward quarter','arc074':'Port quarter','arc102':'Along the sill'},
              'Inner return in the raised hood',
              [('control','Original inner reflection'),('full','Return through the open bow')],
              'SAME LIGHT    /    5 M    /    1 TO 1','Inside',(561,94,1493,581))
        print_sheet(test,{'seat001':'Lift   /   1.20 s','seat003':'Raised   /   2.60 s','arc089':'Quarter   /   5 m','arc117':'Sill   /   5 m'},
              'Hinge and shoulder in shade',
              [('full','Original sky rig'),('fill','Added diffuse light at 14.8% of key')],
              'SAME GLASS    /    1 TO 1','Shoulder',(738,298,1638,804))
        dump(DEST/'controls.json',dict(job=code,source=test.data['sha256'],motion=test.data['motion'],
             model='bow_glass.py',parameters=['Aperture','diffuse fraction of key'],settings=GROUPS,
             units='Pixel regions are left, top, right, bottom. Each sheet shows crops at 1 to 1.',
             views=controls))
        return
    live=Job(film,'v8',audit)
    assert live.data['sha256']==test.data['sha256'] and live.data['motion']==test.data['motion']
    assert live.data['glass_response']['model']=='bow_glass'
    assert load(DEST/'controls.json')['job']==code
    paths={g:{c['view']:c for c in load(live.path/g/'index.json')['cuts']} for g in ('walk','film')}
    result={}
    for k,(group,view,i) in keys.items():
        shot=paths[group][view]
        ref=test.frames[k+'_fill']
        got=live.frames[shot['key']].copy()
        if group=='walk':
            got['eye_rfu_mm'],got['pitch'],got['yaw']=shot['path'][i]
        else:got['t']=shot['start']+i*shot['speed']/30.
        assert got['ramp_fill']==ref['fill'] and matches(ref,got,MATCH+('t',))
        pos=i+shot['offset']
        frame=live.path/group/('f%05d.png'%pos)
        delta=distance(frame,test.png(k+'_fill'),(0,0,1920,1080))
        result[k]=dict(group=group,frame_index=pos,sha256=digest(frame),difference=delta)
    high=max(r['difference']['mean'] for r in result.values())
    print('Matched glass and film',len(result),'largest mean absolute RGB difference',high)
    assert high<1.
    dump(DEST/'film.json',dict(job=film,control_job=code,aircraft=audit['parked'],motion=audit['motion'],
        frames=result,frame_origin=0,lighting=live.data['ramp_diffuse'],shader=live.data['glass_response']))


if __name__=='__main__':compare(*sys.argv[1:])
