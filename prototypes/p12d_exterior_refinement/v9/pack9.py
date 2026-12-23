# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble the neutral and production registers from specific UE jobs. No assets are regenerated."""
from tests9 import *
from plates import board,compare
from pathlib import Path
from shutil import copy2
from zipfile import ZipFile,ZIP_STORED
from concurrent.futures import ThreadPoolExecutor
import re
CFG=load(HERE/(sys.argv[2] if len(sys.argv)>2 and __name__=='__main__' else 'capture.json'))
root=work(CFG['tag'])
directory=CFG['folder']
assert Path(directory).name==directory and directory.startswith('acceptance-')
SET=OUT/directory
A=SET/'F5E-Director-v9'
B=SET/'F5E-v9-verification'
T=B/'Technical'
REG='F5E-49-Registered-v9'
FILMS=dict(surface9='F5E-49-Walkaround-v9',travel9='F5E-49-Inlets-v9',film9='F5E-49-Movement-v9')
jobs=[CFG[n] for n in ('pictures','movie','clock','taxi')]
old=CFG['baseline']
def write(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(body.strip()+'\n',encoding='utf8',newline='\n')
def place(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    assert src.is_file() and dest.is_relative_to(SET)
    if not dest.exists():copy2(src,dest)
    assert digest(src)==digest(dest),(src,dest)

def print_sets():
    p=[ue(id) for id in jobs]
    groups=[(p[0],None),(p[1],'apron9'),(p[2],'photos9'),(p[3],'taxi9')]
    after={}
    for source,group in groups:
        if group:
            from angles import views
            names=views(group)
        else:names=load(source/'run.json')['frames']
        for n in names:
            f=source/(n+'.png')
            assert f.is_file(),f
            assert n not in after
            after[n]=f
    earlier={k:ue(id)/(k+'.png') for id in old for k in load(ue(id)/'run.json')['frames']}
    return earlier,after

def prints():
    early,later=print_sets()
    boards=[
      ('Walkaround','Airframe and stance','01','ramp_stance ramp_flightline ramp_L ramp_R ramp_front at_clean'),
      ('Surfaces','Paint and identification','02','sky_tarmac_5 rake_tarmac_5 sky_top_8 wing_step_4 flaps_step_2 empennage_step_4 serial_L serial_R'),
      ('Station','Open flight station','03','e3_open near_open shallow_R quarter_R shelf_L_open shelf_R_open joint_L joint_R'),
      ('Arch','Inner frame and hood','04','bow_close inside_R_2 mount_L mount_R frame_0 frame_1 frame_2 frame_4'),
      ('Power','Intakes and exhausts','05','study13_L study13_R inlet_L_3_hangar_3 inlet_R_3_hangar_3 at_vanes at_rear'),
      ('Sightlines','Inlet angles at 3 m','06','apron_L_3_0 apron_R_3_0 apron_L_3_2 apron_R_3_2 apron_L_3_4 apron_R_3_4 apron_L_3_6 apron_R_3_6 apron_L_3_8 apron_R_3_8'),
      ('Signal','Navigation and runway lights','07','primary_L_noon primary_R_dusk signal_nav_trough dusk_047 beam_L_02_on beam_L_04_on beam_R_04_on beam_floor_11_on'),
      ('Movement','Airframe in motion','08','at_hiked at_transit at_brakes at_bank at_underside at_deflected probe_0 probe_3 probe_6 probe_9'),
      ('Taxi','Ground handling','09','ramp_wheel_L ramp_wheel_R turn_0 turn_4 turn_6 turn_8')]
    pairings=[
      ('01-Inlets','Inlet axis and return','inlet_L_1.5_hangar_0 inlet_L_1.5_hangar_3 inlet_L_1.5_hangar_6 inlet_L_1.5_hangar_8'),
      ('02-Depth','Starboard and port at 5 m','apron_R_5_0 apron_R_5_3 apron_L_5_4 apron_L_5_6'),
      ('03-Sky','Single sky rig and apron bounce','inlet_R_3_sky_0 apron_R_3_0 inlet_R_3_sky_4 apron_R_3_4'),
      ('04-Paint','Paint at 5 and 8 m','sky_tarmac_5 rake_tarmac_5 sky_top_8'),
      ('05-Wing','Wing roots and moving seams','wing_step_3 flaps_step_2 side_R_29 glint_3'),
      ('06-Aft','Aft sections and fin cap','serial_R empennage_step_4 trunk_step_2 cap_L'),
      ('07-Open','Raised hood','e3_open near_open shallow_R'),
      ('08-Lift','Inner bow and hinge travel','bow_close inside_R_0 inside_R_2 frame_1 frame_2'),
      ('09-Seat','Headbox and shelf','aft_R_open shell_L shell_R port_step_2'),
      ('10-Sill','Forward sill','front_pad_L front_pad_R joint_L joint_R'),
      ('11-Lens','Primary lamp response','primary_L_noon primary_R_dusk signal_nav_trough dusk_047'),
      ('12-Taxi','Projection change','beam_L_02_on beam_L_04_on beam_R_04_on beam_floor_04_on beam_floor_09_on'),
      ('13-Vane','Port vane at 1.5 m','probe_0 probe_3 probe_6 probe_9'),
      ('14-Regression','Full aircraft','ramp_stance at_underside at_transit at_deflected ramp_R'),
      ('15-Angles','Port photographic register','photo13_A64 photo13_A71 port_photo_40')]
    def plate(item):
        slug,title,no,keys=item
        def tile(k):
            table=load(later[k].parent/'run.json')['frames'] if (later[k].parent/'run.json').exists() else {}
            if k not in table:
                from angles import views
                row=views('photos9' if k.startswith(('side_','photo13','cap_','shallow_')) else 'apron9')[k]
            else:row=table[k]
            return later[k],k,f"{row['range_m']:g} m   /   {row['t']:.2f} s"
        board(A/(slug+'.png'),title,'EXTERIOR     /     '+no,[tile(n) for n in keys.split()],tag='49     /     V9')
    def paired_sheet(item):
        slug,title,keys=item
        def row(n):
            return n,[(early[n],'V8','1986    /    49'),(later[n],'V9','1986    /    49')],'UE 5.9    /    MATCHED'
        compare(B/'Comparisons'/(slug+'.png'),title,[row(n) for n in keys.split()],'AIRCRAFT     /     49',tag='V8     /     V9')
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(plate,boards))
        list(pool.map(paired_sheet,pairings))
    # First proof, subsequent full execution and two early iteration witnesses.
    proof=[(ue(CFG['port_test'])/'inlet_L_3_hangar_3.png','Port test','3 m'),
           (ue(CFG['port_test'])/'duct_R_0.png','Control side','v8 trunk'),
           (ue(CFG['root_test'])/'rake_tarmac_5.png','Wing root trial','5 m'),
           (later['rake_tarmac_5'],'Frozen assembly','5 m')]
    board(B/'Comparisons'/'00-Tests.png','Local trials','BUILD SEQUENCE',proof,tag='DEVELOPMENT     /     49')
    for k in ('photo13_A64','photo13_A71','photo13_H64','port_photo_40','ramp_flightline'):
        place(later[k],B/'Comparisons'/(k+'.png'))
    print('Completed prints',len(boards),len(pairings))

def originals():
    early,later=print_sets()
    for f in NEW:place(root/f,A/f)
    def send(item):
        k,path=item
        if k not in ('mirror_L','mirror_R'):place(path,A/'UE'/path.name)
        else:place(path,B/'Diagnostics'/path.name)
        if k in early:place(early[k],B/'V8'/path.name)
    with ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(send,later.items()))
    for f in ('freeze.json','fit.json','seams.json','joints.json','identity.json','inner.json','corners.json','streams.json',
              'streams-digest.json','ue-1.json','ue-2.json','photometry.json'):
        place(root/f,T/f)
    for f in ('ink.json','station.json','development.json'):place(root/'aircraft-source'/f,T/f)
    for f in ('check.json','uv_precision.json','render_mesh.json'):place(ue(CFG['pictures'])/f,T/f)
    for name in ('port_test','root_test'):
        place(ue(CFG[name])/'run.json',T/(name+'.json'))
    print('Placed',len(later),len(early))

def catalogue():
    from angles import views
    early,later=print_sets()
    before={k:v for id in old for k,v in test_run(id,root,'v8')['frames'].items()}
    after={}
    provenance={}
    for i,id in enumerate(jobs):
        data=test_run(id,root,track=2 if i==3 else 1)
        for k,v in data['frames'].items():
            if k not in later:continue
            assert later[k].parent==ue(id)
            assert v['size']==[1920,1080]
            after[k]=dict(v,source_motion=data['motion'],job=id)
        provenance[id]=dict(source=data['sha256'],motion=data['motion'],engine=data['engine'],
                     groups=data['groups'],record_hash=digest(ue(id)/'run.json'))
        place(ue(id)/'run.json',T/(id+'-run.json'))
    assert len(after)==len(later)
    matches=paired(before,after)
    assert matches['count']==len(early)
    dump(T/'matched.json',matches)
    dump(T/'ue-jobs.json',provenance)
    dump(T/'original.json',before)
    for k,id in enumerate(old):place(ue(id)/'run.json',T/(id+'-run.json'))
    allrows={n:q for n,q in after.items() if (A/'UE'/(n+'.png')).is_file()}
    dump(T/'candidate.json',after)
    dump(A/'cameras.json',allrows)
    lines=['# UE 5.9 still index','',
      f'{len(allrows)} full-size frames. Ranges are camera to aim point. Time is the pose in seconds.',
      'The separate 16 s ground sequence uses names beginning with turn. All other times use the 118 s aircraft sequence.',
      'Use [the camera register](cameras.json) for lens, floor, fill, look direction, pose, eye and lamp state.','',
      '| Frame | Range | Time | Field | Rig |','| --- | ---: | ---: | ---: | --- |']
    rows=['# Registered still pairs','','Camera, pose, light, receiver and rig settings match across these shots. The editor lamp material and projection differ.','',
        '| Original | Candidate | Metres | Source seconds |','| --- | --- | ---: | ---: |']
    for n,v in sorted(after.items()):
        f=n+'.png'
        caption=v['rig']+(' + apron' if v.get('ramp_fill') else '')
        if n.startswith('beam_'):caption+=' / '+('on' if v.get('project',True) else 'off')
        if n in allrows:
            lines.append(f"| [{n}](UE/{f}) | {v['range_m']:.2f} | {v['t']:.3f} | {v['hfov']:.1f}° | {caption} |")
        if n in before:
            link='../F5E-Director-v9/UE/' if n in allrows else 'Diagnostics/'
            rows.append(f"| [{n}](V8/{f}) | [v9]({link}{f}) | {v['range_m']:.2f} | {v['t']:.3f} |")
    write(A/'INDEX.md','\n'.join(lines))
    write(B/'PAIRS.md','\n'.join(rows))
    refs=load(PUBLIC/'references.json')
    for p,v in refs['sha256'].items():assert digest(HERE.parents[2]/p)==v,p
    dump(A/'references.json',refs)
    print('Camera pairs',matches['count'])

def films():
    chapter=['# UE 5.9 motion index','',
      'All three films are silent, 1920 × 1080 AVC at 30 frames per second. Frame numbers start at one. Camera ranges refer to the aim point.',
      'The camera can move around a held pose. The pose column gives the first and last aircraft times actually sampled in each cut. The lamp transition includes quarter-speed replays.','',
      'The [frame register](movements.json) records the starting lens and rig for each cut and the full camera path. Each path row gives the eye in millimetres, pitch and yaw in degrees, source time in seconds, and an optional key-light direction. Coordinates are right, forward, up.']
    cameras={}
    job=CFG['movie']
    frames=load(ue(job)/'run.json')['frames']
    for g,name in FILMS.items():
        result=film_check(job,root,g,name)
        place(root/(g+'-decode.json'),T/(g+'-decode.json'))
        place(OUT/(name+'.mp4'),A/(name+'.mp4'))
        rec=load(ue(job)/g/'index.json')
        place(ue(job)/g/'index.json',T/(g+'-frames.json'))
        cameras[name]=[]
        chapter+=['',f"## [{name}]({name}.mp4)",'',f"Duration {result['duration']:.3f} s · {rec['saved']} frames",'',
                   '| Film second | Frame | View | Range | Source pose | Rate |','| ---: | ---: | --- | ---: | --- | ---: |']
        for c in rec['cuts']:
            v=frames[c['key']]
            path=c['projection']
            timing=f'{path[0][3]:.3f}' if path[0][3]==path[-1][3] else f'{path[0][3]:.3f}–{path[-1][3]:.3f}'
            chapter.append(f"| {c['offset']/30:.3f} | {1+c['offset']} | {c['label']} | {v['range_m']:.2f} m | {timing} s | {c['speed']:g}× |")
            cameras[name].append(dict(frame=1+c['offset'],title=c['label'],camera=c['view'],rate=c['speed'],
                shot=dict(v,eye_rfu_mm=path[0][0],direction=path[0][4]),path=path))
    for k in ('clock9','slow9'):place(ue(CFG['clock'])/k/'index.json',T/(k+'.json'))
    validate_clock(CFG['clock'],root)
    place(root/'clocks.json',T/'clocks.json')
    dump(A/'movements.json',cameras)
    write(A/'CHAPTERS.md','\n'.join(chapter))
    source=OUT/(REG+'.mp4')
    dump(T/'registered-timing.json',stream(source,load(OUT/'matched/index.json')['saved']))
    place(OUT/'matched/index.json',T/'registered-index.json')
    place(source,B/source.name)
    print('Verified all four silent film tracks')

def check_core():
    preflight()
    f=load(root/'freeze.json')
    assert f['sha256']==load(work(CFG['again'])/'build.json')['files']=={n:digest(root/n) for n in NEW}
    for n,h in f['inputs'].items():assert digest(HERE/n)==h
    verify_import(root,jobs[0])
    verify_import(root,jobs[3],2)
    projection_check(root,jobs[0],old[1])
    s=seams(root)
    assert all(a==b and c==0 for a,b,c in s['through_station_7_2'].values())
    assert s['primitive_deltas']['Fittings']==['Duct_Shade','Diffuser','Rotor_Foil']
    fit=load(root/'fit.json')
    assert fit['park_sha']==digest(root/NEW[0]) and fit['cycle_sha']==digest(root/NEW[1])
    assert not any(fit[n]['hits'] for n in ('bow','vane','trunks'))
    assert not fit['trunks']['rotor_hits'] and load(root/'inner.json')=={}
    assert all('GLASS' not in k for m in load(root/'joints.json').values() for k in m)
    print('Source, clearances, UE, seams, replays and lighting measurements checked')

def hashes(folder,skip=None):
    return {f.relative_to(folder).as_posix():digest(f) for f in sorted(folder.rglob('*')) if f.is_file() and f!=skip}
def links(files,pending=()):
    n=0
    for f in files:
        for rel in re.findall(r'\]\(([^)]+)\)',f.read_text(encoding='utf8')):
            if rel.startswith(('https:','http:','#')):continue
            dest=(f.parent/rel.split('#')[0]).resolve()
            if dest in pending:continue
            assert dest.is_file(),(f,dest)
            if f.is_relative_to(A):assert dest.is_relative_to(A)
            n+=1
    return n

def write_docs():
    for folder,dest in [('review',A),('production',B)]:
        for src in (HERE/folder).glob('*.md'):place(src,dest/src.name)

def validate():
    manifest=A/'manifest.json'
    data=load(manifest)
    assert data['sha256']==hashes(A,manifest)
    assert all(digest(A/n)==digest(root/n) for n in NEW)
    assert all(digest(HERE.parents[2]/k)==v for k,v in load(A/'references.json')['sha256'].items())
    assert set(i.stem for i in (A/'UE').glob('*.png'))==set(load(A/'cameras.json'))
    def verify(path):
        with Image.open(path) as im:
            if path.parent in (A/'UE',B/'V8'):assert im.size==(1920,1080)
            im.verify()
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(verify,[*A.rglob('*.png'),*B.rglob('*.png')]))
    count=links([*A.rglob('*.md'),*B.rglob('*.md'),*HERE.glob('*.md')])
    src={}
    for path in [*sorted(HERE.glob('*.py')),*sorted(HERE.glob('*.md')),*sorted(HERE.glob('*.json')),
                  *sorted((HERE/'review').glob('*.md')),*sorted((HERE/'production').glob('*.md'))]:
        if path.suffix=='.py':
            code=path.read_text(encoding='utf8')
            assert 'SPDX-License-Identifier: LGPL-3.0-only' in code and 'Max Shpungin & OpenCombatSim Contributors' in code
            compile(code,path.name,'exec')
        src[path.relative_to(HERE).as_posix()]=digest(path)
    z=A.with_suffix('.zip')
    with ZipFile(z) as archive:
        allfiles=hashes(A)
        assert len(archive.infolist())==len(allfiles)
        for k,h in allfiles.items():
            assert hashlib.sha256(archive.read(A.name+'/'+k)).hexdigest()==h,k
    print('Review packet',len(allfiles),'files',count,'local links')
    return dict(reference=list(EXPECTED),aircraft=load(root/'freeze.json')['sha256'],manifest=digest(manifest),
                 zip_sha256=digest(z),documentation_and_sources=src,verification=hashes(B))

def freeze():
    manifest=A/'manifest.json'
    assert not manifest.exists()
    dump(manifest,dict(aircraft='F-5E 49 / 01549',version=9,scope='High-detail exterior',engine='UE 5.9 editor',
           sha256=hashes(A,manifest)))
    archive=A.with_suffix('.zip')
    with ZipFile(archive,'x',compression=ZIP_STORED,allowZip64=True) as z:
        for f in sorted(A.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(SET).as_posix())
    print('Sealed',manifest,archive)

if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd in ('prepare','freeze','publish'):assert not (A/'manifest.json').exists()
    if cmd=='prepare':
        check_core()
        prints()
        originals()
    elif cmd=='publish':
        catalogue()
        films()
        write_docs()
        print('Links',links([*A.rglob('*.md'),*B.rglob('*.md'),HERE/'DISPOSITION.md'],(A/'manifest.json',)))
    elif cmd=='freeze':
        freeze()
    elif cmd in ('record','verify'):
        preflight()
        record=SET/'VERIFICATION.json'
        result=validate()
        if cmd=='record':
            assert not record.exists()
            dump(record,result)
        assert load(record)==result
        print('Packet SHA-256',result['manifest'],result['zip_sha256'])
        print('Evidence inventory SHA-256',digest(record))
    else:raise ValueError(cmd)
