# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check two isolated review records and their sources. Never issue a queue receipt."""
import sys
from pathlib import Path
from reader import HERE,unpack
from records import *
from pack import package,files,links,hashes,verify_png
from audit import old_packet
from movie_checks import CLOCKED,FIXED,GUIDE,stream
from contact import FIRST,SETS

OUTLINE=HERE/'REVIEW-RECORD.json'
RECEIPT=SET/'VERIFICATION.json'


def register_jobs(quad,clock):
    roles={
        "whole": "07fcc18b7",
        "aircraft": "0e1491e50",
        "panel": "f8d3bd9d9",
        "imported": "b40f61187",
        "checker": "08733cbd2",
        "ground": "57761dce3",
        "primary": "d5edf1cc6",
        "stock_v7": "66c514478",
        "glass_v7": "876c2708f",
        "light_control": "06846b128"
    }
    roles.update(four_views=quad,playback=clock,load_test='feb2e5b95',prior_motion='7c7553f3e',prior_stills='1f6763820')
    roles.update(tyre_replay_stills='f6d09a7a7',glazing_study='a61b992bf',bow_study='66fc3b9fd')
    roles['surface_light']=load(OWNER/'Controls'/'Returns'/'controls.json')['job']
    roles['timing_retest']=load(OWNER/'Clock'/'Intervals'/'retest.json')['study']
    earlier=["68f64365b","549c36a8c","f2a01958f","1f2b47daf","f822cee4d","515d6acd4","0001c6949","1b2a93337","3264a45b4","69e25b483","72515b6fe","61444fad7"]
    jobs={}
    for code in sorted(set(roles.values())|set(earlier)):
        path=folder(code)
        run=load(path/'run.json')
        command,case,groups=load(path/'command.json')
        driver='glazing_study.py' if any('glazing_study.py' in s for s in command) else (
                'timed_editor.py' if '-nowrite' in command else 'editor.py')
        if code in {roles[k] for k in ('glazing_study','bow_study','surface_light')}:
            assert driver=='glazing_study.py' and run['aircraft_only']
        if code in {quad,clock,*(roles[k] for k in ('whole','aircraft','panel','checker','primary','glass_v7','timing_retest'))}:
            assert run['glass_response']['model']=='bow_glass'
            assert '-nowrite' in command and driver=='timed_editor.py'
        if code in {quad,clock,roles['primary']}:
            assert run['ramp_diffuse']['from_rfu']==[-810,290,405]
            assert any(shot.get('ramp_fill')==.148 for shot in run['frames'].values())
        if code in {quad,clock,*(roles[k] for k in ('whole','aircraft','panel','imported','checker','primary','load_test','tyre_replay_stills','timing_retest'))}:
            assert driver=='timed_editor.py' and any(x.endswith('AutoSaveTimeMinutes=120') for x in command)
            assert len(run['carcasses'])==3
            if case=='v8':assert all(r['updates']>0 for r in run['carcasses'].values())
        if code in (roles['prior_motion'],roles['prior_stills']):assert 'carcasses' not in run
        assert case==run['case'] and run['groups']==groups
        jobs[code]=dict(case=case,groups=groups,engine=run['engine'],
            assembly=run['sha256'],motion=run['motion'],views=len(run['frames']),
            carcasses=run.get('carcasses'),result_sha256=digest(path/'run.json'),command='python -B '+driver+' '+' '.join([case]+groups))
    return dict(roles=roles,paired_v7=earlier,jobs=jobs)


def pairing(report):
    audit=load(OUT/'audit.json')
    d=load(OWNER/'Matched-cameras.json')
    assert d['engine']==load(V7/'manifest.json')['engine']
    assert d['before_motion']==load(V7/'manifest.json')['motion']
    assert d['after_source']==audit['sha256'] and d['after_motion']==audit['motion']
    shots=d['views']
    assert {i['v7_job'] for i in shots.values()}==set(report['paired_v7'])
    assert {i['v8_job'] for i in shots.values()}=={report['roles']['whole']}
    counts={k:len(list((OWNER/k).glob('*.png'))) for k in ('Before','After','Sequences','Comparisons')}
    assert counts==dict(Before=982,After=1074,Sequences=32,Comparisons=42)
    assert counts['Before']==len(shots)
    for name,v in shots.items():
        assert (OWNER/v['v8']).stem==name==(OWNER/v['v7']).stem
        for k,field in (('v7','v7_job'),('v8','v8_job')):
            dest=OWNER/v[k]
            src=folder(v[field])/(name+'.png')
            assert dest.is_file() and digest(dest)==digest(src),(k,name)
    air=load(OWNER/'Aircraft'/'preflight.json')
    assert air['frame_count']==94 and air['aircraft']==audit['parked']
    assert air['assembly']==audit['sha256'] and air['maximum_mean_channel_error']<1.
    comparison=load(OWNER/'Technical'/'replay.json')
    assert comparison['jobs']==[report['roles']['prior_stills'],report['roles']['tyre_replay_stills']]
    assert comparison['source']==audit['sha256'] and comparison['motion']==audit['motion']
    assert len(comparison['samples']['loaded'])==773
    assert len(comparison['samples']['changing_or_unloaded'])==301
    studies=OWNER/'Controls'/'Aperture'
    controls=load(studies/'controls.json')
    paired=load(studies/'film.json')
    assert controls['job']==report['roles']['bow_study']==paired['control_job']
    assert paired['job']==report['roles']['primary'] and paired['aircraft']==audit['parked']
    assert len(paired['frames'])==len(controls['views'])==24
    for name,camera in controls['views'].items():
        assert set(camera['sources'])=={'control','full','fill'}
        for row in camera['sources'].values():
            assert digest(studies/row['file'])==row['sha256']==digest(folder(controls['job'])/row['file'])
        v=paired['frames'][name]
        assert v['difference']['mean']<1
        assert digest(folder(paired['job'])/v['group']/('f%05d.png'%v['frame_index']))==v['sha256']
    light=OWNER/'Controls'/'Returns'
    response=load(light/'controls.json')
    roles=report['roles']
    assert response['job']==roles['surface_light'] and response['film']==roles['primary']
    assert response['still']==roles['whole'] and len(response['rows'])==11
    assert response['aircraft']==audit['parked'] and response['motion']==audit['motion']
    for key,states in response['rows'].items():
        assert set(states)=={'first','diffuse','room'} and states['first']['delta']['mean']<1
        for lab,data in states.items():
            name=key+'_'+lab+'.png'
            assert digest(light/name)==data['sha256']==digest(folder(roles['surface_light'])/name)
    rear=load(OWNER/'Single-seat'/'study.json')
    assert rear['job']==report['roles']['glazing_study'] and rear['source']==audit['parked']
    assert len(rear['views'])==30 and len(rear['parts'])==26
    modules=load(OWNER/'Single-seat'/'modules.json')
    assert modules['v8_clip']==audit['motion'] and modules['distinct_control_ids']==208
    assert len(modules['modules'])==5
    for part in modules['modules'].values():
        assert digest(HERE.parents[2]/part['source'])==part['sha256']
    for name,row in rear['views'].items():
        assert digest(OWNER/'Single-seat'/(name+'.png'))==row['sha256']==digest(folder(rear['job'])/(name+'.png'))
    return counts


def check_peaks(file,s):
    t=load(OWNER/'Fixed'/(file.stem+'-motion.json'))
    assert t['job']==s['job'] and t['movie']==file.name and t['sha256']==s['film']
    assert len(t['sheets'])==(len(t['reads'])+4)//5
    for k in t['sheets']:assert (OWNER/'Fixed'/k).is_file()
    hits=[(part['folder'],j) for part in s['source_frames'] for shot in part['shots'] for j in shot['flashes']]
    assert [(r['folder'],i) for r in t['reads'] for i in r['candidates']]==hits
    assert len(hits)==t['flagged']
    for r in t['reads']:
        assert r['peak'] in r['candidates'] and r['area_fraction']>.004
        root=folder(s['job'])/r['folder']
        assert [digest(root/('f%05d.png'%(r['peak']+i))) for i in (-1,0,1)]==r['sample_sha256']
    return len(hits),len(t['reads'])


def retest(audit,clock):
    from timing_check import ROOT,GROUPS,COMPARE
    doc=load(ROOT/'retest.json')
    assert doc['source']==audit['parked'] and doc['motion']==audit['motion']
    assert doc['original']==clock
    src=folder(doc['study'])
    for group in ('timing','timing_detail'):
        assert digest(src/group/'index.json')==digest(ROOT/(group+'.json'))
    assert [r['group'] for r in doc['intervals']]==list(GROUPS)
    assert [a['frame'] for r in doc['intervals'] for a in r['fixed']]==list(range(408))
    for i,r in enumerate(doc['intervals']):
        assert [p['rate'] for p in r['timed']]==[1.,.25]
        assert r['timed'][0 if r['group'].startswith('run') else 1]['peak_source_gap_ms']<r['source_gap_ms']
        for j,p in enumerate(r['timed']):
            name='f%05d.png'%(i+4*j)
            assert digest(src/'timing'/name)==p['end_sha256']==digest(ROOT/name)
        for a in r['fixed']:
            assert digest(src/'timing_detail'/('f%05d.png'%a['frame']))==a['sha256']
        assert [a['frame'] for a in r['matches']]==[a['frame'] for a in r['fixed'][::4]]
        for a in r['matches']:
            assert a['peer']==COMPARE[i] and a['difference']['mean']<1.
            name='f%05d.png'%a['index']
            assert digest(folder(doc['quad' if i else 'primary'])/a['peer']/name)==a['sha256']
    rim=doc['rim']['samples']
    assert [a['frame'] for a in rim]==list(range(211,219))
    assert all(abs(a['lowest_luma_row_centre']-a['predicted'])<2 for a in rim)
    for a,b in zip(rim,rim[1:]):
        assert b['predicted']<a['predicted']
        assert 0<=a['lowest_luma_row_centre']-b['lowest_luma_row_centre']<=1
    return dict(extra_renders=sum(p['renders'] for r in doc['intervals'] for p in r['timed']),
        extra_fixed=sum(len(r['fixed']) for r in doc['intervals']),
        extra_pairs=sum(len(r['matches']) for r in doc['intervals']),rim=len(rim))


def verify_films(audit):
    films=load(OWNER/'Fixed'/'films.json')
    elapsed=load(OWNER/'Clock'/'summary.json')
    assert set(elapsed)==set(CLOCKED)
    for k,d in elapsed.items():
        assert d['source']==audit['parked'] and d['target_s']==CLOCKED[k]
        assert d['motion']==(audit['taxi']['sha256'] if k.startswith('turn') else audit['motion'])
        assert d['measured_to_last_s']>=d['target_s'] and d['renders']>0
    replay=load(OWNER/'Clock'/'replay.json')
    assert replay['aircraft']==audit['parked'] and replay['clip']==audit['motion']
    assert replay['taxi']==audit['taxi']['sha256'] and replay['clock']==elapsed['run']['job']
    assert len(replay['same_endpoint'])==87 and len(replay['earlier_frame'])==118
    for label,t in (('same_endpoint',0),('earlier_frame',1/30)):
        for pair in replay[label]:
            assert abs(pair['first']['source_s']-pair['second']['source_s']-t)<1.e-6
            for sample in (pair['first'],pair['second']):
                stem='f%05d.png'%sample['frame']
                assert digest(folder(sample['job'])/sample['group']/stem)==sample['sha256']
    groups=flagged=0
    for film in films:
        file=PUBLIC/film['file']
        s=load(OWNER/'Fixed'/(file.stem+'-scan.json'))
        assert s['film']==film['sha256']==digest(file)
        count,n=check_peaks(file,s)
        groups+=n
        flagged+=count
        assert stream(file,film['frames'])==film['stream']
        assert film['source']==s['source']==audit['parked']
        assert s['motion']==film['animation'] and len(s['decodes'])==film['decoded']
        assert [a['folder'] for a in s['source_frames']]==GUIDE[file.stem]
        assert all(FIXED[a['folder']]==a['frames'] for a in s['source_frames'])
    assert {Path(f['file']).stem for f in films}==set(FILMS)
    assert sum(i['frames'] for i in films)==12662
    stops=load(OWNER/'Fixed'/'stops.json')
    assert stops['sha256']==digest(PUBLIC/stops['movie']) and stops['movie']==FILMS[0]+'.mp4'
    assert stops['aircraft']==audit['parked'] and stops['clip']==audit['motion']
    assert len(stops['frames'])==len({r['film_frame'] for r in stops['frames']})==12
    for r in stops['frames']:
        assert r['ue']==digest(folder(stops['job'])/'details'/('f%05d.png'%r['details_index']))
        assert r['decoded']==digest(OUT/(FILMS[0]+'-decoded')/('play%05d.png'%r['film_frame']))
        assert r['difference']['mean']<5
    overlay=load(OWNER/'Fixed'/'screen-check.json')
    assert overlay['moving_job']==stops['job']
    edge=load(OWNER/'Fixed'/'edges.json')
    assert edge['film']==stops['job'] and edge['aircraft']==audit['parked'] and edge['motion']==audit['motion']
    assert sum(len(c['samples']) for c in edge['rows'])==101
    for r in edge['rows']:
        if r['frame'] is None:
            for key,sub in [('sha256','After'),('previous','Before')]:
                assert r[key]==digest(OWNER/sub/(r['view']+'.png'))
        else:
            for key,i in [('sha256',0),('previous',-1)]:
                assert r[key]==digest(folder(edge['film'])/r['view']/('f%05d.png'%(r['frame']+i)))
    assert len(overlay['matching_angles'])==14 and overlay['aircraft']==audit['parked']
    assert len(overlay['lamp_samples'])==3
    assert len(overlay['surface_pairs'])==21
    for row in overlay['surface_pairs']:
        assert row['difference']['mean']<1.
        assert row['still_sha256']==digest(OWNER/'After'/(row['still']+'.png'))
        assert row['ue_sha256']==digest(folder(overlay['moving_job'])/'surface'/('f%05d.png'%(row['frame']-1)))
    assert load(OWNER/'Technical'/'indexing.json')['animation']==audit['motion']
    probe=load(OWNER/'Technical'/'footprint.json')
    actual=load(OWNER/'Technical'/'touchdown.json')
    assert actual['aircraft']==probe['source']==audit['parked']
    assert actual['motion']==probe['clip']==audit['motion']
    assert len(probe['poses'])==3 and all(len(v)==20 for v in probe['poses'].values())
    assert len(actual['samples'])==143 and actual['worst_average_px']<1 and actual['worst_column_px']<3
    assert actual['job']==overlay['moving_job']
    for r in actual['samples']:
        assert digest(folder(actual['job'])/'details'/("f%05d.png"%r['frame']))==r['sha256']
    return dict(locked=sum(FIXED.values()),decoded=sum(f['decoded'] for f in films),detail_checks=len(stops['frames']),
        seconds=sum(v['target_s'] for v in elapsed.values()),sampled=sum(v['renders'] for v in elapsed.values()),
        flagged_frames=flagged,groups=groups,same_endpoint=len(replay['same_endpoint']),
        previous_frame=len(replay['earlier_frame']),retest=retest(audit,elapsed['run']['job']))


def build_report(quad,clock):
    audit=load(OUT/'audit.json')
    frozen=FREEZE
    assert old_packet()==audit['v7']==load(frozen/'audit.json')['v7']
    assert audit['v7']['file_count']==58
    assert audit['v7']['archive']=='a19f7bc39f29e3c947d0310ec57d03f4369d2f5db68d12fb25de8e725d0b0e1f'
    assert audit['v7']['manifest']=='71261e37f5e62fd1d8fb0c4fc3136e823f87cac65f384ada3079fa17ddb7520c'
    build=load(OWNER/'Technical'/'rebuild.json')
    assert build['inspection']==audit['sha256']==digest(frozen/'F5E.glb')
    assert build['build']==digest(frozen/'Airframe'/'F5E.glb')
    for name,sha in build['delivery'].items():
        assert digest(frozen/name)==digest(PUBLIC/name)==digest(OUT/name)==sha
        for root in build['inputs']:assert digest(OUT/root/name)==sha
        doc,_=unpack(PUBLIC/name)
        assert len(doc['nodes'])==379 and len(doc['meshes'])==365
        assert not any(n['name'].startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for n in doc['nodes'])
    assert digest(SET/'F-5E-1986-Aircraft-Only-Master-v8.glb')==audit['parked']
    assert digest(SET/'F-5E-1986-Aircraft-Only-All-Motion-v8.glb')==audit['motion']
    assert load(OWNER/'Aircraft'/'views.json')['clean']==audit['parked']
    assert len(load(OWNER/'Aircraft'/'views.json')['shots'])==9
    assert load(OWNER/'Aircraft'/'readback.json')['tests']==13489
    from technical import interlock
    inhibition=interlock(build)
    entries=register_jobs(quad,clock)
    captures=load(PUBLIC/'movements.json')
    assert captures['source']==audit['parked']
    assert all(f['assembly']==audit['parked'] for f in captures['films'])
    assert load(PUBLIC/'cameras.json')['source']==audit['sha256']
    counts=pairing(entries)
    stats=verify_films(audit)
    return dict(version='v8',base='c76a39514dd07cec9d4c57ab01034ea645aa944b',branch='proto/p-12d',
        limits='High-detail source. Blender 5.3.1 and UE 5.9 editor. Fresh Creative Director decision pending.',
        original=audit['v7'],inspection=build['inspection'],airframe=build['build'],delivery=build['delivery'],
        captured=counts,films=stats,hook_requests=inhibition,**entries)

def inventory():
    """Build an owner inventory outside the unbriefed review folder."""
    report=load(OUTLINE)
    folder_src=FREEZE
    author={p.relative_to(HERE).as_posix():p for p in [*HERE.glob('*.py'), *HERE.glob('*.md'),
        *HERE.glob('*.in'),OUTLINE,*sorted((HERE/'review').glob('*.md'))]}
    for k,p in author.items():
        if p.suffix!='.py':continue
        data=p.read_text(encoding='utf-8-sig')
        assert 'SPDX-License-Identifier: LGPL-3.0-only' in data and 'Max Shpungin & OpenCombatSim Contributors' in data,p
        compile(data,k,'exec')
    proof=files(OWNER)
    for k,p in proof.items():
        if p.suffix=='.png':verify_png(p)
        if p.suffix=='.json':load(p)
    cold=package()
    assert cold['source']==report['inspection']
    for k,p in files(folder_src).items():
        if p.suffix=='.py':assert digest(p)==digest(HERE/k),k
    assert all(digest(folder_src/p.name)==digest(p) for p in HERE.glob('*.py'))
    return dict(aircraft=report['delivery'],neutral=cold,verification_files=len(proof),
                verification_bytes=sum(p.stat().st_size for p in proof.values()),
                verification_sha256=hashes(proof),versioned_source_sha256=hashes(files(folder_src)),
                source_and_notes_sha256=hashes(author))


def confirm(file,record,create):
    if create and not file.exists():dump(file,record)
    assert load(file)==record,file


def close(quad,clock,create):
    report=build_report(quad,clock)
    confirm(OUTLINE,report,create)
    data=inventory()
    confirm(RECEIPT,data,create)
    root=HERE.parent
    pages=[*HERE.glob('*.md'),root/'CHECKPOINT.md',*OWNER.rglob('*.md')]
    n=links(root,pages)
    print('NEUTRAL',data['neutral'])
    print('OWNER',data['verification_files'],data['verification_bytes'],n,'links')
    print('DIRECTOR MANIFEST',digest(PUBLIC/'manifest.json'))
    print('OWNER INVENTORY',digest(RECEIPT))


if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--seal':
        close(sys.argv[2],sys.argv[3],True)
    else:
        assert len(sys.argv)==1
        jobs=load(OUTLINE)['roles']
        close(jobs['four_views'],jobs['playback'],False)
