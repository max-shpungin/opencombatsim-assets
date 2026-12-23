# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build the human playback index and neutral source clock/camera record."""
import sys
from records import *
from movie_checks import GUIDE,FIXED
from cinema import sequence,camera_path


def label(frame):
    seconds,fr=divmod(frame,30)
    minutes,second=divmod(seconds,60)
    return f'{minutes:02d}:{second:02d}:{fr:02d}'


def shot_index(primary,quad,turn):
    audit=load(OUT/'audit.json')
    frames=[]
    rows=['# Camera and cut index · F-5E 49','',
          '[Playback guide](MOVEMENT.md) · [Camera data](movements.json) · [Still images](INDEX.md)','',
          'Film time is in minutes, seconds and frames at 30 fps starting at zero. The frame column is one-based. Source time is in seconds on the indicated glTF clip. The camera column gives lens-to-target distance at the cut. Lighting lists the rig and the editor key light setting. The extra diffuse contribution appears as a percentage of the key. In the four-view film the order is port, starboard, below, then aft or overhead. RAMP places the ground at zero. FLOOR LOWERED places the ground 60 m below the datum.','']
    for name,code in zip(FILMS,[primary,quad,primary,turn]):
        taxi=name==FILMS[-1]
        job=Job(code,'taxi' if taxi else 'v8',audit)
        angles=name==FILMS[1]
        movie=OUT/(name+'.json')
        meta=load(movie)
        assert meta['engine']=='ue'+code and meta['rate']==30
        groups=GUIDE[name]
        rows.extend(['',f"## [{name}]({name}.mp4)",'',
            f"[{TURN if taxi else MOVE}]({TURN if taxi else MOVE}) · {meta['frame_count']:,} frames",'',
            '| At | Frame | Shot | Source · s | Rate | Camera · m | Lighting |',
            '| --- | ---: | --- | --- | ---: | --- | --- |'])
        cuts=[]
        records={k:load(job.path/k/'index.json') for k in groups}
        for g,u in records.items():
            assert job.data['aircraft_only'] and u['source']==job.data['sha256']==audit['parked']
            assert u['motion']==job.data['motion']==(audit['taxi']['sha256'] if taxi else audit['motion'])
            assert u['saved']==FIXED[g] and u['rate']==30
        offset=0
        for group in groups:
            if angles and group!='quad0':continue
            group_set=groups if angles else [group]
            for j,cut in enumerate(records[group]['cuts']):
                mark=meta['markers'][len(cuts)]
                assert mark['frame']==offset+1 and mark['label']==cut['label']
                views=[]
                for g in group_set:
                    c=records[g]['cuts'][j]
                    a,b,cam,title,rate=sequence(g)[j]
                    assert all(c[k]==cut[k] for k in ('start','end','speed','count','offset'))
                    assert (a,b,cam,title,rate)==tuple(c[k] for k in ('start','end','view','label','speed'))
                    v=job.frames[c['key']]
                    view=dict(name=cam,**{key:v[key] for key in
                        ('eye_rfu_mm','pitch','yaw','hfov','air','range_m','rig','light',
                         'shadow_range_m','key_shadow_bias','size')})
                    if v.get('ramp_fill'):
                        assert cam in ('arc_open','arc_closed','canopy_sweep','canopy_return','dorsal')
                        assert v['ramp_fill']==.148 and v['rig']=='sky'
                        view['diffuse']=dict(fraction_of_key=v['ramp_fill'],**job.data['ramp_diffuse'])
                    if 'path' in c:
                        assert len(c['path'])==cut['count']
                        view['path']=c['path']
                    views.append(view)
                if angles:
                    assert mark['angles']==[v['name'] for v in views]
                    assert mark['floor']==['FLOOR LOWERED' if v['air'] else 'RAMP' for v in views]
                    for i,v in enumerate(views):v['floor_m']=-60 if v['air'] else 0
                n=cut['count']
                if group in ('surface','walk'):
                    source=[camera_path(cut['view'],k/(n-1))['t'] for k in range(n)]
                    fixed=source[0]==source[-1]
                    times=[source[0]] if fixed else source
                    speed='Held' if fixed else 'Orbit'
                else:
                    fixed=False
                    times=[cut['start']+k*cut['speed']/30 for k in range(n)]
                    speed=f"{cut['speed']:g}×"
                assert min(times)>=0 and max(times)<=(16 if taxi else 118)
                title=cut['label'].replace('  ',' ').strip()
                display=f'{times[0]:.2f}' if fixed else f"{times[0]:.2f}–{times[-1]:.2f}"
                ranges=' / '.join(f"{v['range_m']:.2f}" for v in views)
                lighting=['{} {:g}'.format(v['rig'].capitalize(),v['light']) for v in views]
                for i,val in enumerate(views):
                    if val.get('diffuse'):lighting[i]+=' + 14.8% diffuse'
                lights=lighting[0] if len(set(lighting))==1 else ' / '.join(lighting)
                rows.append(f'| {label(offset)} | {offset+1} | {title} | {display} | {speed} | {ranges} | {lights} |')
                cuts.append(dict(shot=title,first_frame=offset+1,count=n,source_time_s=times,views=views))
                offset+=n
        assert offset==meta['frame_count'] and len(cuts)==len(meta['markers'])
        frames.append(dict(file=name+'.mp4',sha256=digest(PUBLIC/(name+'.mp4')),
                          clip=TURN if taxi else MOVE,glb=job.data['motion'],assembly=job.data['sha256'],
                          glazing='Shut hood' if taxi else 'Fixed pane and moving hood with inner return through aperture',shots=cuts))
    write(PUBLIC/'CHAPTERS.md','\n'.join(rows))
    dump(PUBLIC/'movements.json',dict(engine=job.data['engine'],source=audit['parked'],
         rate_fps=30,size=[1920,1080],units='Right, forward, up in mm. Angles and horizontal fields of view in degrees.',
         path_order=['eye_rfu_mm','pitch','yaw'],index='First frame is 1. A singleton source time indicates a held pose.',
         films=frames))
    return {f['file']:len(f['shots']) for f in frames}


if __name__=='__main__':
    print(shot_index(*sys.argv[1:]))
