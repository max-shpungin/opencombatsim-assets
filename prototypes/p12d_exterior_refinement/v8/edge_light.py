# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Keep the reviewed lights, then isolate the effect of adding a diffuse return."""
import sys


def probes():
    from cameras import shots
    from cinema import frames,camera_path
    cases={k:v for k,v in shots('supplement').items() if k.startswith('joint_')}
    cases['wing']=camera_path('wing',(593-465)/149.)
    cases['radius']=camera_path('floor',(422-375)/89.)
    cases['hook']=dict(frames()['lock_free'],t=39.32+(1398-1331)*.25/30.)
    assert len(cases)==11
    out={}
    for name,v in cases.items():
        for lab,strength,rig in [('first',0.,v['rig']),('diffuse',.148,v['rig']),('room',0.,'hangar')]:
            out[name+'_'+lab]=dict(v,rig=rig,fill=strength,aperture=1.)
    return out


def collect(code,primary,static):
    from records import OWNER,OUT,Job,place,dump,load,matches,MATCH,digest
    from PIL import Image
    from plates import Sheet,ACCENT,WARM,PAPER,FOIL
    from screen_test import distance
    import numpy as np
    audit=load(OUT/'audit.json')
    source=Job(code,'v8',audit)
    still=Job(static,'v8',audit)
    film=Job(primary,'v8',audit)
    assert source.data['aircraft_only'] and source.data['groups']==['aircraft','edge_probe']
    assert source.data['sha256']==film.data['sha256']==audit['parked']
    assert len(source.frames)==42
    root=OWNER/'Controls'/'Returns'
    record=dict(job=code,film=primary,still=static,aircraft=source.data['sha256'],motion=source.data['motion'],
                diffuse=dict(from_rfu=[-810,290,405],rgb=[.82,.91,1.],specular=0.,shadow=False,fraction=.148),
                first='Original key, lens, pose and background. For static pairs the earlier import included hidden gauges.',
                room='Four unshadowed fills, each at 26.5 percent, and the standard day key. For the radius this is the original condition.',
                rows={})
    from_film=dict(wing=('surface',593),radius=('surface',422),hook=('details',1398))
    for key,v in probes().items():
        name,label=key.rsplit('_',1)
        observed=source.frames[key]
        # Both orbit cameras have the apron setting in the original film.
        expected=dict(v,size=[1920,1080],key_shadow_bias=.29 if v.get('apron') else .5)
        assert matches(expected,observed,MATCH+('t','fill','aperture'))
        dest=root/(key+'.png')
        place(source.png(key),dest)
        with Image.open(dest) as im:
            pix=np.asarray(im.convert('RGB'))
            value=dict(camera=observed,sha256=digest(dest),
                       black_pixels=int(np.all(pix<=4,axis=2).sum()))
        if label=='first':
            if name in from_film:
                group,index=from_film[name]
                reference=film.path/group/f'f{index:05d}.png'
                shot=next(s for s in load(film.path/group/'index.json')['cuts']
                          if s['offset']<=index<s['offset']+s['count'])
                registered=dict(film.frames[shot['key']])
                if group=='surface':
                    eye,pitch,yaw=shot['path'][index-shot['offset']]
                    registered.update(eye_rfu_mm=eye,pitch=pitch,yaw=yaw)
                else:
                    registered['t']=shot['start']+shot['speed']*(index-shot['offset'])/30.
                assert matches(registered,observed,MATCH+('t',)),key
            else:
                reference=still.png(name)
                assert matches(observed,still.frames[name],MATCH+('t',))
            value['delta']=distance(dest,reference,(0,0,1920,1080))
            value['reference']=digest(reference)
            assert value['delta']['mean']<1,(key,value['delta'])
        record['rows'].setdefault(name,{})[label]=value
    for title,tag,rows in [
        ('Inlet shoulder  /  port and starboard','Joint',[(f'joint_{side}_{i}',None) for i in (0,1,2,3) for side in 'LR']),
        ('Wing joint and hook cheek','Details',[('wing',(480,102)),('radius',(302,566)),('hook',(1094,526))])]:
        w,h=512,288
        sheet=Sheet(72+3*w+28,194+len(rows)*(h+60),title,'LIGHT CONTROL','REGISTERED REPLAY    /    '+('1:1 CROPS' if tag=='Details' else '1.5 M'),WARM)
        for row,(name,box) in enumerate(rows):
            for col,(lab,head) in enumerate([('first','Original light'),('diffuse','14.8% extra diffuse'),('room','Hangar')]):
                left,top=36+col*(w+14),126+row*(h+60)
                with Image.open(root/(name+'_'+lab+'.png')) as im:
                    rgb=im.convert('RGB')
                    tile=rgb.resize((w,h),Image.Resampling.LANCZOS) if box is None else rgb.crop((*box,box[0]+w,box[1]+h))
                sheet.im.paste(tile,(left,top))
                sheet.p.rectangle((left,top+h,left+w-1,top+h+45),FOIL)
                sheet.text(left+12,top+h+22,head,18,PAPER,True)
                sheet.text(left+w-12,top+h+22,name,17,ACCENT,False,'rm')
        sheet.save(root/(tag+'.png'))
    dump(root/'controls.json',record)
    for key,r in record['rows'].items():print(key,r['first']['delta']['mean'],[v['black_pixels'] for v in r.values()])


if __name__=='__main__':
    collect(*sys.argv[1:])
