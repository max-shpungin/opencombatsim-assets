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


def run():
    from pathlib import Path
    import hashlib,struct
    job,group,playback=sys.argv[sys.argv.index('--')+1:]
    assert playback in ('normal','quarter')
    assert group in ('ground','flight','airframe','surface9','travel9','systems','rotors')
    assert job.isalnum() and len(job)==9
    folder=OUT/('ue'+job)/'detail'/group
    name=group+'-'+playback
    record=json.loads((folder/'index.json').read_bytes())
    assert record['rate']==30 and record['mode']=='fixed' and record['size']==[1280,720]
    count=record['saved']
    target=OUT/'films'/job
    target.mkdir(parents=True,exist_ok=True)
    path=target/(name+'.mp4')
    existing=path.exists()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    q=scene.sequence_editor_create()
    footage(q,folder,1,count)
    scene.frame_start=1
    scene.frame_end=count
    scene.view_settings.view_transform='Standard'
    r=scene.render
    r.resolution_x,r.resolution_y=record['size']
    r.resolution_percentage=100
    r.use_sequencer=True
    r.fps=30 if playback=='normal' else 15
    r.fps_base=1. if playback=='normal' else 2.
    fps=r.fps/r.fps_base
    r.image_settings.media_type='VIDEO'
    r.image_settings.file_format='FFMPEG'
    enc=r.ffmpeg
    enc.format='MPEG4'
    enc.codec='H264'
    enc.audio_codec='NONE'
    enc.constant_rate_factor='CUSTOM'
    enc.custom_constant_rate_factor=15
    enc.ffmpeg_preset='REALTIME'
    enc.gopsize=20
    r.use_file_extension=True
    r.filepath=str(path)
    if not existing:bpy.ops.render.render(animation=True)
    assert path.is_file()
    payload=path.read_bytes()
    def atom(start,end,key):
        p=start
        while p+8<=end:
            length,name=struct.unpack_from('>I4s',payload,p)
            assert 8<=length<=end-p
            if name==key:return p,length
            p+=length
        raise ValueError(key)
    box,length=atom(0,len(payload),b'moov')
    k=atom(box+8,box+length,b'mvhd')[0]+4
    version=payload[k+4]
    off=k+(24 if version else 16)
    scale,duration=struct.unpack_from('>IQ' if version else '>II',payload,off)
    assert abs(duration/scale-count/fps)<.01,(duration,scale,fps,count)
    # Decode entry, midpoint of each cut, last. No crossfades or speed effects.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.view_settings.view_transform='Standard'
    r=sc.render
    r.fps=30 if playback=='normal' else 15
    r.fps_base=1. if playback=='normal' else 2.
    r.resolution_x,r.resolution_y=record['size']
    r.resolution_percentage=100
    r.use_sequencer=True
    movie=sc.sequence_editor_create().strips.new_movie('Encoded',str(path),1,1)
    assert movie.frame_duration==count,(movie.frame_duration,count)
    spot=target/(name+'-decoded')
    spot.mkdir(exist_ok=True)
    r.image_settings.file_format='PNG'
    points=sorted({1,count,*[c['offset']+1+c['count']//2 for c in record['cuts']]})
    for i in points:
        sc.frame_set(i)
        r.filepath=str(spot/f'play{i:05d}.png')
        bpy.ops.render.render(write_still=True)
    path.with_suffix('.json').write_text(json.dumps(dict(sha256=hashlib.sha256(payload).hexdigest(),
        frames=count,rate=fps,seconds=duration/scale,decoded=points,source=record['motion']),indent=2))
    print('ENCODED',name,count,fps)

if __name__=='__main__':run()
