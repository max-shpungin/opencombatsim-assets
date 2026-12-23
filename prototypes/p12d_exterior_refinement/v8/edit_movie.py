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


def split_screen(scene,files):
    # Four aligned sequences use the same integer frame numbers. No
    # retiming, optical interpolation or resampling between cameras.
    q=scene.sequence_editor_create()
    records=[json.loads((f/'index.json').read_bytes()) for f in files]
    assert len(records)==4
    main=records[0]
    count=main['saved']
    markers=[]
    for n,(folder,record) in enumerate(zip(files,records)):
        assert record['rate']==30 and record['size']==[960,540] and record['saved']==count
        assert all(record[k]==main[k] for k in ('source','motion'))
        strip=footage(q,folder,1,count,n+1)
        strip.blend_type='ALPHA_OVER'
        strip.transform.scale_x=strip.transform.scale_y=1.
        strip.transform.offset_x=480 if n%2 else -480
        strip.transform.offset_y=-270 if n>=2 else 270
    cameras=json.loads((files[0].parent/'run.json').read_bytes())['frames']
    for j,c in enumerate(main['cuts']):
        others=[r['cuts'][j] for r in records]
        assert all(o['count']==c['count'] and o['offset']==c['offset'] for o in others)
        at=1+c['offset']
        labels=('PORT','STARBOARD','BELOW','OVERHEAD' if others[3]['view']=='dorsal' else 'AFT')
        deck=['FLOOR LOWERED' if cameras[o['key']]['air'] else 'RAMP' for o in others]
        for i,(label,ground) in enumerate(zip(labels,deck)):
            x,y=.012+.5*(i%2),.968-.5*(i//2)
            # The extended wheel sweeps through the upper left of the
            # underside view. Keep both keels clear for the entire stroke.
            align='LEFT'
            if i==1:x,align=.988,'RIGHT'
            if i==2:x,align=.487,'RIGHT'
            if i==3 and others[i]['view']=='stern_form':y=.032
            text(q,label+'   /   '+ground,5+i,x,y,at,c['count'],18,(.76,.94,1.,1.),align)
        markers.append(dict(frame=at,seconds=c['offset']/30,angles=[o['view'] for o in others],floor=deck,**c))
        title='CHUTE TRAVEL CHECK AND RESET' if c['label']=='Chute and reset' else c['label'].upper()
        text(q,'F-5E    /    '+title,10,.25,.968 if c['view']=='canopy_L_open' else .538,at,c['count'],21,(1.,1.,1.,1.),'CENTER')
    change=main['cuts'][1]['offset']
    breaks=sorted({0,change,count,*range(0,count,30)})
    for lo,hi in zip(breaks,breaks[1:]):
        text(q,f'T + {lo//30:03d} s   /   1×',11,.75,.538 if lo>=change else .968,
             lo+1,hi-lo,21,(1.,.97,.88,1.),'CENTER')
    # Adjacent views are mirrored in framing. Divide the touching wings
    # at the centre without scaling a camera or changing its pixel grid.
    for i,(w,h) in enumerate(((2,1080),(1920,2))):
        divider=q.strips.new_effect('Divider','COLOR',12+i,1,length=count)
        divider.color=(.005,.012,.02)
        divider.blend_type='ALPHA_OVER'
        divider.transform.scale_x=w/1920
        divider.transform.scale_y=h/1080
    scene.frame_start=1
    scene.frame_end=count
    scene.render.fps=30
    return markers


def timeline(scene,files):
    if files[0].name.startswith('quad'):
        return split_screen(scene,files)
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
            # Label the rigid deployment envelope at the point of use.
            # Keep the camera register's original shot names and clock.
            if label in ('CHUTE RELEASE','CHUTE BAY'):
                section+='  /  TRAVEL CHECK'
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
    folder=OUT/('ue'+folders.pop(0))/'detail'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.view_settings.view_transform='Standard'
    r=scene.render
    r.resolution_x,r.resolution_y=1920,1080
    r.resolution_percentage=100
    r.use_sequencer=True
    markers=timeline(scene,[folder/f for f in folders])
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
    if folders[0]=='quad0':
        record['cut_edges']=sorted({i for m in markers for i in (m['frame'],m['frame']+m['count']-1)})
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
    if name=='F5E-49-v8':
        sys.path.insert(0,str(HERE))
        from stops import locate
        frames.extend(r['film_frame'] for r in locate(markers))
    for i in sorted(set(frames)):
        sc.frame_set(i)
        r.filepath=str(spot/f'play{i:05d}.png')
        bpy.ops.render.render(write_still=True)
    print('ENCODED',name,movie.frame_duration)


if __name__=='__main__':
    run()
