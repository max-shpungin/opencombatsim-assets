# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble local evidence for independent visual review. No queue or receipt handling."""
from paths10 import *
from compare10 import generate,ref
import shutil,statistics

ROOT=work('masterG')
STILLS='f84f9d76c'
EXTRA='6aa0d9c8a'
MOTION='5842afa73'
TURN='bc1ce9929'
INLET='e8078d7f5'
WALK='d4e603283'
CLOCK='8a7014c28'
FLIGHT='0ef4d7900'
B1,B2='adeae2203','5d20e0d8e'
TITLE='F5E-Director-v10'
KEY=digest(ROOT/NEW[0])[:10]
REVIEW=OUT/('review-'+KEY)
CD=REVIEW/TITLE
SECOND=REVIEW/'Verification'
META=SECOND/'Technical'
PAIR=SECOND/'Comparisons'
def folder(j):return OUT/('ue'+j)/'detail'
def put(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.exists():assert digest(src)==digest(dst),dst
    else:shutil.copy2(src,dst)
def start():
    preflight()
    assert not REVIEW.exists()
    CD.mkdir(parents=True)
    for f in NEW:put(ROOT/f,CD/f)
    for f in ROOT.glob('*.json'):put(f,META/f.name)
    for f in (ROOT/'aircraft-source').glob('*.json'):put(f,META/'Source'/f.name)
    for f in ('local-check','recheck','frozen-first'):put(OUT/(f+'.json'),META/(f+'.json'))
    for j in (STILLS,B1,B2):
        path=folder(j)
        if j==STILLS:
            for f in path.glob('*.json'):put(f,META/'UE'/f.name)
        else:
            put(path/'run.json',META/'Prior'/(j+'.json'))
        for f in path.glob('*.png'):
            put(f,(CD/'UE' if j==STILLS else SECOND/'V9')/f.name)
    generate(PAIR,folder(STILLS),folder(B1),folder(B2))
    # Keep the references linked to the original library.
    docs=load(PUBLIC/'references.json')['sha256']
    docs.update(load(PAIR/'originals.json'))
    for k,h in docs.items():assert digest(HERE.parents[2]/k)==h,k
    dump(META/'reference-digests.json',docs)
    for stage,j,keys in [('Port-A','1f74c6e60','study13_L entry_L_6 profile_port'),
                            ('Port-B','8c32f2380','study13_L entry_L_6 profile_port'),
                            ('Pair','4b76edaa6','back_R2 case_0 aux_L2'),
                            ('Review-A','f711232f1','gearclose rail_R bottom_L sidewall_L sidecase profile_starboard_open'),
                            ('Review-C','7d1be2fe3','bottom_R sidewall_L')]:
        d=folder(j)
        put(d/'run.json',SECOND/'Iterations'/stage/'run.json')
        for key in keys.split():
            if (d/(key+'.png')).exists():put(d/(key+'.png'),SECOND/'Iterations'/stage/(key+'.png'))

SECTIONS=[(WALK,'surface9','01-Walkaround'),(MOTION,'airframe','02-Mechanisms'),
         (MOTION,'flight','03-Gear-and-controls'),(INLET,'systems','04-Canopy-and-lights'),
         (INLET,'travel9','05-Intake-passes'),(EXTRA,'rotors','06-Compressor'),(TURN,'ground','07-Turn')]
def timecode(t):
    return f'{int(t//60):02d}:{t%60:05.2f}'
def assemble():
    lines=['# Film index','',
           'All films are silent UE 5.9 editor captures. Each chapter is continuous within its cut. ',
           'The 1× films use 30 captured frames per second. The ¼× files present those frames at 7.5 fps. Multiply the start time by four for the slower file. No intermediate pictures are synthesized.',
           '', 'Source intervals below are in seconds, with the end excluded. For camera-only passes, the pose time can stay fixed. The JSON index records every camera, time and frame.','']
    results={}
    for job in (STILLS,TURN,INLET,MOTION,EXTRA,WALK,CLOCK,FLIGHT):
        d=folder(job)
        run=load(d/'run.json')
        assert run['sha256']==digest(CD/NEW[0])
        assert run['motion']==digest(CD/NEW[2 if job==TURN else 1])
        assert not run['checks']['missing'] and not run['checks']['differences']
        if job!=STILLS:put(d/'run.json',META/'Replay'/(job+'.json'))
        if job in (TURN,EXTRA):
            for f in d.glob('*.png'):put(f,CD/'UE'/f.name)
        results[job]=dict(sha256=run['sha256'],motion=run['motion'],groups=run['groups'])
    for job,group,title in SECTIONS:
        d=folder(job)/group
        raw=load(d/'index.json')
        assert raw['motion']==results[job]['motion']
        assert raw['saved']==sum(t['count'] for t in raw['cuts'])
        put(d/'index.json',CD/'Cameras'/(title+'.json'))
        lines.extend(['## '+title.replace('-',' '),'','Source GLB is '+('Ground Turn' if job==TURN else 'Exterior Motion')+'.',''])
        files=[]
        for label in ['normal']+([] if group=='surface9' else ['quarter']):
            stem=OUT/'films'/job/(group+'-'+label)
            movie=stem.with_suffix('.mp4')
            rec=load(stem.with_suffix('.json'))
            assert rec['frames']==raw['saved'] and rec['source']==raw['motion']
            assert digest(movie)==rec['sha256']
            assert rec['rate']==(30 if label=='normal' else 7.5)
            name=title+('-1x' if label=='normal' else '-quarter')+'.mp4'
            put(movie,CD/'Films'/name)
            files.append('['+('1×' if label=='normal' else '¼×')+'](Films/'+name+')')
            put(stem.with_suffix('.json'),META/'Decode'/(name+'.json'))
        lines.extend(['  ·  '.join(files),'','| Film at 1× | Shot | Source interval | Actual pose range |',
                      '|---|---|---|---|'])
        for cut in raw['cuts']:
            times=[r[3] for r in cut['projection']]
            lines.append(f"| {timecode(cut['offset']/30)} | {cut['label']} | {cut['start']:.2f}–{cut['end']:.2f} | {min(times):.3f}–{max(times):.3f} |")
        lines.append('')
    (CD/'TIME-INDEX.md').write_text('\n'.join(lines),encoding='utf8')
    for job,name in [(CLOCK,'frontreview'),(FLIGHT,'aftreview'),(TURN,'turnreview'),(EXTRA,'powerreview')]:
        p=folder(job)/name/'index.json'
        put(p,META/'Elapsed'/(name+'.json'))
        trace=load(p)
        assert trace['mode']=='elapsed' and trace['motion']==results[job]['motion']
        for rate in (1.,.25):
            cuts=[k for k in trace['cuts'] if k['speed']==rate]
            assert cuts and all(k['clock'][-1]==k['end'] for k in cuts)
            steps=[y-x for k in cuts for x,y in zip(k['clock'],k['clock'][1:])]
            results[job][str(rate)]=dict(cuts=len(cuts),poses=sum(len(k['clock']) for k in cuts),
                seconds=sum(k['until_out_s'] for k in cuts),max_source_step=max(steps),median_source_step=statistics.median(steps))
    dump(META/'replay.json',results)
def manifest(root):
    f=root/'manifest.json'
    assert not f.exists()
    files={p.relative_to(root).as_posix():digest(p) for p in sorted(root.rglob('*')) if p.is_file()}
    dump(f,dict(algorithm='SHA-256',files=files))
    for k,v in load(f)['files'].items():assert digest(root/k)==v
    print(len(files),digest(f))
def freeze():
    for f in HERE.iterdir():
        if f.suffix in ('.py','.md','.json'):put(f,SECOND/'Source'/f.name)
    put(HERE/'START-HERE.md',CD/'START-HERE.md')
    put(HERE/'SECOND-LOOK.md',SECOND/'START-HERE.md')
    manifest(CD)
    manifest(SECOND)
    manifest(REVIEW)
if __name__=='__main__':
    {'start':start,'assemble':assemble,'freeze':freeze}[sys.argv[1]]()
