# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify gear and position-light permissives on the two exported head rotations."""
import math,sys
from records import *
from reader import Clip,unpack
from events import power,TAGS


def angle(q):
    return math.degrees(2*math.atan2(math.hypot(*q[:3]),abs(q[3])))


def gates():
    clip=Clip(OUT/MOVE)
    clip.channels={k:v for k,v in clip.channels.items() if k[0].startswith(('LandingGear_','Light_Landing_'))}
    assert len(clip.channels)==5
    hz=240
    end=round(clip.end*hz)
    result={}
    maximum=0.
    previous=0.
    for j in range(end+1):
        t=j/hz
        pose=clip.pose(t)
        legs=[angle(pose['LandingGear_'+n,'rotation']) for n in TAGS]
        l,r=[angle(pose['Light_Landing_'+s,'rotation']) for s in 'LR']
        controls=power(t)
        assert abs(l-r)<.0001
        maximum=max(maximum,abs(l-controls['angle_deg']))
        if controls['level']>0:
            assert max(legs)<.0001 and controls['nav'] and controls['request']
            assert l>11.98
        if not controls['nav']:assert l<.0001
        if 36<t<40.2:
            for k,v in zip(TAGS,legs):
                if v<.0001:result.setdefault(k,t)
            if l>.0001:result.setdefault('movement',t)
            if controls['level']:result.setdefault('light',t)
            if l>84.9999:result.setdefault('extended',t)
        if l>previous+.0001:assert max(legs)<.0001
        if 85<=t<=105:assert l<.0001 and not controls['level']
        previous=l
    assert max(result[k] for k in TAGS)<result['movement']<result['light']<result['extended']<40.23
    assert maximum<.019
    ground=Clip(OUT/TURN)
    for s in 'LR':
        times,quats=ground.channels['Light_Landing_'+s,'rotation']
        assert len(quats)==961 and len(set(quats))==1
        assert (times[0],times[-1])==(0.,16.) and abs(angle(quats[0])-73)<.0001
    return dict(source=digest(OUT/'F5E.glb'),motion=digest(OUT/MOVE),ground=digest(OUT/TURN),
        hz=hz,tests=end+1,normal_extension_thresholds_s=result,
        threshold_deg=.0001,maximum_delta_deg=maximum)


def colours(job):
    # Sample only the flat centre of each lens. Coordinates are in the
    # full-resolution UE PNGs. These are displayed RGB, not light units.
    from PIL import Image,ImageStat
    samples={}
    for side in 'LR':
        for lamp,y in [('rail',707),('white',540)]:
            for suffix in ('off','nav','bright','crest','trough'):
                k=f'{lamp}_{side}_{suffix}'
                v=job.frames[k]
                active=suffix in ('bright','crest','trough')
                assert v['lamps']['formation']==active,(k,v['lamps'])
                assert v['lamps']['nav']==(suffix!='off')
                with Image.open(job.png(k)) as im:
                    assert im.size==(1920,1080)
                    rgb=ImageStat.Stat(im.crop((950,y-10,971,y+11)).convert('RGB')).median
                if not active:
                    assert max(rgb)<115,(k,rgb)
                elif lamp=='white':
                    assert min(rgb)>170 and max(rgb)-min(rgb)<12,(k,rgb)
                elif side=='L':
                    assert rgb[0]>175 and rgb[0]-max(rgb[1:])>80,(k,rgb)
                else:
                    assert rgb[1]>175 and rgb[1]-max(rgb[0],rgb[2])>35,(k,rgb)
                samples[k]=dict(t=v['t'],formation=active,median_rgb=rgb,centre_px=[960,y],
                                width_px=21,sha256=digest(job.png(k)))
    return samples


def audit(id):
    row=gates()
    job=Job(id,'v8',load(OUT/'audit.json'))
    assert row['source']==job.data['sha256'] and row['motion']==job.data['motion']
    f=job.frames
    for key,v in f.items():
        p=power(v['t'])
        assert all(v['lamps'][k]==value for k,value in p.items()),key
    names=set(tuple(v) for v in job.data['lamp_slots'])
    assert len(names)==17
    for side,colour in (('L','Lens_Red'),('R','Lens_Green')):
        assert {k for n,k in names if n=='Light_Form_'+side}=={'Lens_Form',colour}
        assert ('Light_Wing_'+side,colour) in names
    for s in 'LR':
        assert all(('Light_White_'+s,k) in names for k in ('Lens_Belly','Lens_Tail'))
    for k in ('off','bright','crest','trough'):
        for cell in ('nav','tip','tail','pair'):
            v=f[f'signal_{cell}_{k}']['lamps']
            assert v['primary']==v['tail']==int(k in ('bright','crest'))
            assert v['auxiliary']==int(k!='off') and v['fuselage']==int(k in ('crest','trough'))
    row.update(editor=id,slots=sorted(names),views=len(f),lens_patches=colours(job),states={k:v['lamps'] for k,v in f.items()
        if k.startswith(('signal_','sequence_','bucket_','rail_L_nav','rail_R_nav','white_'))})
    dump(OWNER/'Technical'/'lights-command.json',row)
    print('LIGHTS',len(names),len(f),row['normal_extension_thresholds_s'])


if __name__=='__main__':
    if len(sys.argv)>1:audit(sys.argv[1])
    else:print(gates())
