# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble numbered UE renders using Blender's video sequencer. No optical flow."""
import sys,json
from pathlib import Path
import bpy

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'


def footage(q,folder,start,count,channel=1):
    strip=q.strips.new_image(folder.name,str(folder/'f00000.png'),channel,start)
    for i in range(1,count):
        f=folder/f'f{i:05d}.png'
        assert f.is_file() and f.stat().st_size>10000,f
        strip.elements.append(f.name)
    strip.frame_final_duration=count
    return strip


def text(q,line,at,x,y,start,span,size,colour,align='LEFT',box=True):
    s=q.strips.new_effect(line,'TEXT',at,start,length=span)
    s.text=line
    s.font_size=size
    s.anchor_x=align
    s.anchor_y='CENTER'
    s.location=(x,y)
    s.color=colour
    s.use_shadow=True
    s.shadow_offset=.052
    if box:
        s.use_box=True
        s.box_color=(.003,.008,.014,.80)
        s.box_margin=.007
        s.box_roundness=.08
    return s


def timeline(scene,files):
    q=scene.sequence_editor_create()
    markers=[]
    at=1
    rate=30
    for folder in files:
        record=json.loads((folder/'index.json').read_bytes())
        assert record['mode']=='fixed' and record['rate']==rate and record['size']==[1920,1080]
        count=record['saved']
        footage(q,folder,at,count)
        for item in record['cuts']:
            i=at+item['offset']
            n=item['count']
            markers.append(dict(frame=i,seconds=(i-1)/rate,**item))
            label=item['label'].upper()
            time=item['start']
            section='49  /  '+label
            text(q,section,3,.028,.052,i,n,25,(.972,.985,1.,1.))
            stamp=(f"T  {time:06.2f} – {item['end']:06.2f} s    {item['speed']:g}×" if 'path' not in item else 'UE 5.9    /    EDITOR')
            text(q,stamp,4,.972,.052,i,n,23,(.736,.917,.994,1.),'RIGHT')
        at+=count
    text(q,'OPENCOMBATSIM   /   F-5E   ·   1986',5,.028,.948,1,min(at-1,rate*4),26,(1.,1.,1.,1.))
    scene.frame_start=1
    scene.frame_end=at-1
    scene.render.fps=rate
    return markers


def run():
    argv=sys.argv[sys.argv.index('--')+1:]
    name,folders=argv[0],argv[1:]
    assert name.startswith('F5E-49-') and name.endswith('-v9') and Path(name).name==name
    job=folders.pop(0)
    assert job.isalnum() and len(job)==9 and folders in (['surface9'],['travel9'],['film9'],['matched'])
    folder=OUT/('ue'+job)/'detail'
    assert not (OUT/(name+'.mp4')).exists()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.view_settings.view_transform='Standard'
    r=scene.render
    r.resolution_x,r.resolution_y=1920,1080
    r.resolution_percentage=100
    r.use_sequencer=True
    if folders==['matched']:
        record=json.loads((OUT/'matched/index.json').read_bytes())
        footage(scene.sequence_editor_create(),OUT/'matched',1,record['saved'])
        markers=[dict(k,frame=k['offset']+1,seconds=k['offset']/30) for k in record['cuts']]
        scene.frame_start=1
        scene.frame_end=record['saved']
        scene.render.fps=30
    else:markers=timeline(scene,[folder/f for f in folders])
    r.image_settings.media_type='VIDEO'
    r.image_settings.file_format='FFMPEG'
    enc=r.ffmpeg
    enc.format='MPEG4'
    enc.codec='H264'
    enc.audio_codec='NONE'
    enc.constant_rate_factor='CUSTOM'
    enc.custom_constant_rate_factor=16
    enc.ffmpeg_preset='GOOD'
    enc.gopsize=30
    r.use_file_extension=True
    r.filepath=str(OUT/(name+'.mp4'))
    record=dict(duration=scene.frame_end/r.fps,frame_count=scene.frame_end,
             rate=r.fps,engine=folder.parent.name,markers=markers)
    (OUT/(name+'.json')).write_text(json.dumps(record,indent=2))
    bpy.ops.render.render(animation=True)
    assert Path(r.filepath).is_file(),r.filepath
    # Decode both ends and a frame in each cut from the finished movie.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.view_settings.view_transform='Standard'
    r=sc.render
    r.fps=30
    r.resolution_x,r.resolution_y=1920,1080
    r.resolution_percentage=100
    r.use_sequencer=True
    movie=sc.sequence_editor_create().strips.new_movie('Encoded',str(OUT/(name+'.mp4')),1,1)
    assert movie.frame_duration==markers[-1]['frame']+markers[-1]['count']-1,movie.frame_duration
    spot=OUT/(name+'-decoded')
    spot.mkdir(exist_ok=True)
    r.image_settings.file_format='PNG'
    frames=[1,*[k['frame']+k['count']//2 for k in markers],movie.frame_duration]
    frames.extend(record.get('cut_edges',[]))
    for i in sorted(set(frames)):
        sc.frame_set(i)
        r.filepath=str(spot/f'play{i:05d}.png')
        bpy.ops.render.render(write_still=True)
    print('ENCODED',name,movie.frame_duration)


if __name__=='__main__':
    run()
