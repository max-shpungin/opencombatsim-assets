# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Frame advance at the final seating, catch and contact points of the UE film."""
import sys

# Fixed 1:1 crops with the same bounds throughout each shot. The listed
# times select the closest image on that shot's real source clock.
STOPS=[
    ('heel_R_open',(348,345),'Canopy heel',(4.68,4.84,5.00)),
    ('lock_free',(521,355),'Hook release',(39.45,39.79,39.86)),
    ('patch_N_impact',(592,501),'Nose wheel',(41.09,41.34,41.64)),
    ('keeper_home',(557,303),'Uplock reset',(46.47,46.77,46.98))]
WIDTH,HEIGHT=720,416


def locate(markers):
    result=[]
    for view,(x,y),label,times in STOPS:
        cut,=[c for c in markers if c['key'].startswith('details_') and c['view']==view]
        for t in times:
            n=round((t-cut['start'])*30/cut['speed'])
            assert 0<=n<cut['count']
            source=cut['start']+n*cut['speed']/30.
            assert abs(source-t)<=cut['speed']/60.+1.e-6
            result.append(dict(camera=view,action=label,film_frame=cut['frame']+n,
                source_s=source,rate=cut['speed'],details_index=cut['offset']+n,
                crop_ltrb=[x,y,x+WIDTH,y+HEIGHT]))
    return result


def run(code):
    from chapters import label
    from movie_checks import index,FIXED
    from records import Job,OUT,OWNER,FILMS,load,digest,dump
    from plates import Sheet,LABEL,ACCENT,FOIL
    from screen_test import distance
    from PIL import Image
    name=FILMS[0]
    job=Job(code,'v8',load(OUT/'audit.json'))
    meta=load(OUT/(name+'.json'))
    assert meta['engine']=='ue'+code and meta['rate']==30 and job.data['aircraft_only']
    register=index(job,'details')[0]
    cuts={c['key']:c for c in register['cuts']}
    rows=locate(meta['markers'])
    for row in rows:
        shot=next(c for c in cuts.values() if c['view']==row['camera'])
        j=row['details_index']
        i=row['film_frame']
        assert i==1+FIXED['walk']+FIXED['film']+j
        assert shot['offset']<=j<shot['offset']+shot['count']
        assert abs(shot['start']+(j-shot['offset'])*shot['speed']/30-row['source_s'])<1.e-8
        first=job.path/'details'/f'f{j:05d}.png'
        second=OUT/(name+'-decoded')/f'play{i:05d}.png'
        box=row['crop_ltrb']
        diff=distance(first,second,tuple(box))
        row.update(film_time=label(i-1),ue=digest(first),decoded=digest(second),difference=diff)
        assert diff['mean']<5,(row,diff)
    assert len(rows)==12 and len({r['film_frame'] for r in rows})==12
    dest=OWNER/'Fixed'
    for source,title in [('Replays','UE EDITOR'),('Decoded','H.264 DECODE')]:
        sheet=Sheet(58+3*(WIDTH+14),187+4*(HEIGHT+60),'Closure and contact','FILM    /    '+title,
                    'V8    /    FRAME AT 30 FPS    /    SOURCE SECONDS')
        for j,row in enumerate(rows):
            x,y=36+(j%3)*(WIDTH+14),126+(j//3)*(HEIGHT+60)
            i=row['film_frame']
            raw=job.path/'details'/('f%05d.png'%row['details_index'])
            clip=OUT/(name+'-decoded')/f'play{i:05d}.png'
            with Image.open(raw if source=='Replays' else clip) as im:
                assert im.size==(1920,1080)
                sheet.im.paste(im.crop(row['crop_ltrb']).convert('RGB'),(x,y))
            sheet.p.rectangle((x,y+HEIGHT,x+WIDTH-1,y+HEIGHT+45),FOIL)
            sheet.text(x+14,y+HEIGHT+22,row['action'],20,LABEL,True)
            sheet.text(x+WIDTH-14,y+HEIGHT+22,
                 f"{row['film_time']}     /     #{i}     /     {row['source_s']:.3f} s",18,ACCENT,False,'rm')
        sheet.save(dest/(source+'.png'))
    data=dict(job=code,aircraft=job.data['sha256'],clip=job.data['motion'],movie=name+'.mp4',
              sha256=digest(OUT/(name+'.mp4')),frames=rows,
              units='MM:SS:FF at 30 fps from zero. Film frames start at one. Details indices start at zero. '
                    'The crops are pixel coordinates in the 1920 x 1080 image, with the right and bottom edges excluded.')
    dump(dest/'stops.json',data)
    print('Stops',len(rows),'maximum average RGB error',max(r['difference']['mean'] for r in rows))


if __name__=='__main__':run(sys.argv[1])
