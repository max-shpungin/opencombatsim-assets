# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Prepare lamp masks, check unchanged parts and compare the two UE imports."""
from dataclasses import replace
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'/'pass2'
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(next(HERE.parent.glob('p11_*')))]
from instrument_audit import Export,motion
from check_pass2 import atlas,streams,sweeps
from finish import approved,APPROVED

GLB=HERE/'f5f_2seat.glb'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compare(doc,blob):
    prior=approved()
    for k in prior.doc.keys()-{'asset','meshes','accessors','bufferViews','buffers'}:
        assert prior.doc[k]==doc[k],k
    assert prior.doc['asset']['copyright']==doc['asset']['copyright']
    old=list(streams(prior.doc,prior.blob))
    new=list(streams(doc,blob))
    assert len(old)+3==len(new)
    changed={i for i,(x,y) in enumerate(zip(old,new)) if x!=y}
    changed.update(range(len(old),len(new)))
    affected=[]
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        mesh=node['mesh']
        for p,q in zip(doc['meshes'][mesh]['primitives'],prior.doc['meshes'][mesh]['primitives'],strict=True):
            if node['name'] in ('fuel_boost_l_sw','fuel_boost_r_sw'):
                assert p['indices']==q['indices'] and p['material']==q['material']
                assert all(i>=len(prior.doc['accessors']) for i in p['attributes'].values())
            else:
                assert all(p[k]==q[k] for k in ('attributes','indices','material'))
            ids=[p['indices'],*p['attributes'].values()]
            for i in ids:
                if doc['accessors'][i]['bufferView'] not in changed:
                    assert doc['accessors'][i]==prior.doc['accessors'][i]
            if p==q and not any(doc['accessors'][i]['bufferView'] in changed for i in ids):
                continue
            name=node['name']
            assert name in ('Pilot_Fittings','Instructor_Fittings','Pilot_Panels','Instructor_Panels',
                            'fuel_boost_l_sw','fuel_boost_r_sw','CockpitTub_Rear','CockpitTub_Front','Dial_AuxDoors','Rear_Dial_AuxDoors') or (
                            'lighting_' in name and 'knob' in name) or name in ('EjectionSeat_Front','EjectionSeat_Rear') or (
                            name.removeprefix('Rear_') in ('ThrottleLever_L','ThrottleLever_R','speed_brake_switch','microphone_button')),name
            affected.append(name)
    maps=[i for i,img in enumerate(doc['images']) if img['bufferView'] in changed]
    assert set(maps)<={0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,28,29,30}
    # The panel enamel islands are the only permitted differences on
    # the shared B8 maps. Check each decoded sample, including all gutters.
    for i in (18,19,20):
        index=doc['images'][i]['bufferView']
        x,y=[np.array(Image.open(io.BytesIO(stream[index])).convert('RGB')) for stream in (old,new)]
        if i!=18:
            for j in (0,800):
                x[12+j:788+j,1124:1281]=y[12+j:788+j,1124:1281]
        assert np.array_equal(x,y)
    return dict(changed_nodes=sorted(set(affected)),changed_views=sorted(changed),changed_images=maps)


def closeups(model,doc,blob):
    # Review geometry on the exported mesh, independently of source normals.
    results={}
    art=list(streams(doc,blob))
    def pixels(i):
        return np.asarray(Image.open(io.BytesIO(art[doc['images'][i]['bufferView']])).convert('RGB'))
    rgb=pixels(29)
    import tread
    orm,normal=pixels(28),pixels(30)
    row,col=np.indices((1236,220))
    areas=[]
    for i,seat in enumerate(('Pilot','Instructor')):
        p,=[q for q in model.parts if q.node==seat+'_Fittings' and q.material=='F2_Finishes']
        uv=p.uv*2048
        face=(uv[:,0]>460)&(uv[:,0]<650)&(uv[:,1]>635)&(uv[:,1]<825)
        ring=p.xyz[face]
        assert len(ring)==76 and np.ptp(ring[:,2])<.001
        center=(ring[:,:2].max(0)+ring[:,:2].min(0))/2
        rad=np.linalg.norm(ring[:,:2]-center,axis=1)
        assert np.sum(abs(rad-9.50)<.002)==44 and rad.max()<9.501
        rim=(abs(uv[:,1]-759)<.01)&(uv[:,0]>200)&(uv[:,0]<400)
        barrel=p.xyz[rim,:2]-center
        assert len(barrel)==45 and np.max(abs(np.linalg.norm(barrel,axis=1)-10.52))<.002
        chords=np.linalg.norm(np.diff(barrel,axis=0),axis=1)
        assert np.ptp(chords)<.001
        results[seat]=dict(barrel_segments=len(chords),window_segments=len(ring)-len(chords),
                           runout_mm=float(np.ptp(np.linalg.norm(barrel,axis=1))))
        p,=[q for q in model.parts if q.node==seat+'_Panels' and q.material=='F2_Finishes']
        u,v=p.uv.T*2048
        for j in range(2):
            start=1120+(2*i+j)*230
            area=(u>start)&(u<start+220)&(v>662)&(v<1898)
            assert area[p.faces].all(1).sum()==8
            coords=p.xyz[area][:,[0,2]]
            assert np.allclose(np.ptp(coords,0),[64,402],atol=.01)
            assert np.allclose(abs(coords-coords.min(0))*3,
                abs(np.c_[u[area],v[area]]-[u[area][coords[:,0].argmin()],v[area].min()]),atol=.01)
            field=rgb[662:1898,start:start+220,0].astype(int)
            # The border is a bleed from the pressed ribs and dark pedal pad.
            # Check the full independent contact field, excluding that bleed.
            field=field[110:-110,39:-39]
            # Inspect the continuous polish separately from chipped enamel,
            # fastener relief and the edge of the raised sheet. Then check
            # every texel on every exported chart, including its bleed.
            k=2*i+j
            x,y=(col+.5-110)/3,(618-row-.5)/3
            polish=np.rint(tread.heel(x,y,k)[-1]*25)
            assert max(abs(np.diff(polish,axis=ax)).max() for ax in [0,1])<=6
            for source,expected in zip([rgb,orm,normal],tread.finish_pan(x,y,3,k)):
                assert np.array_equal(source[662:1898,start:start+220],expected)
            assert (field<65).any() and (field>89).any()
            assert field.max()-field.min()>=10
            areas.append(sha256(field.tobytes()).hexdigest())
    assert len(set(areas))==4
    return dict(bezel=results,heel_land_sha256=areas)


def cabin(model,doc,blob):
    panel,=[p for p in model.parts if p.node=='Pilot_Panels' and p.material=='Console_Color_PBR']
    u,v=panel.uv.T*2048
    use=(u>825)&(u<1690)&(v>357)&(v<694)&(abs(panel.xyz[:,2]+682)<.01)
    basis=np.c_[u[use],v[use],np.ones(use.sum())]
    xyz=panel.xyz[use]
    affine=np.linalg.lstsq(basis,xyz,rcond=None)[0]
    assert np.max(abs(basis@affine-xyz))<.01
    image=list(streams(doc,blob))[doc['images'][5]['bufferView']]
    ink=np.array(Image.open(io.BytesIO(image)).convert('RGB'))[:,:,0]
    legends={}
    # A visibility ray proves nothing about ink already lost to an atlas edit.
    # First compare the complete glyphs in every channel to the approved art.
    import finish
    baseline=approved()
    for i in (0,1,2):
        # All lettering unchanged on the top breaker row, including the
        # complete relief and roughness. No ink against the new rule.
        ref=np.array(finish.sheet(baseline,i).convert('RGB'))
        new=np.array(Image.open(io.BytesIO(list(streams(doc,blob))[doc['images'][i]['bufferView']])).convert('RGB'))
        assert np.array_equal(ref[322:365,876:1316],new[322:365,876:1316])
        if i==2:
            assert np.max(new[319:322,876:1316,0])<80
            assert np.min(new[317:319,876:1316,0])>200
            plate,=[q for q in model.parts if q.node=='Pilot_Panels' and q.material=='F2_hardware_Paint_PBR']
            uv=plate.uv*2048
            for corner in ([848.5,316.5],[1342.5,316.5]):
                assert np.min(np.linalg.norm(uv-corner,axis=1))<.01
    for name,left,x,w in [('MAN COLD',1000,1011,34),('MAN HOT',1048,1050,31)]:
        for layer in [3,4,5]:
            src=finish.sheet(baseline,layer).convert('RGB')
            ref=np.array(src)[490:519,left:left+w]
            new=np.array(Image.open(io.BytesIO(list(streams(doc,blob))[doc['images'][layer]['bufferView']])).convert('RGB'))
            glyph=np.array(finish.sheet(baseline,5).convert('RGB'))[490:519,left:left+w,0]>=115
            target=new[512:541,x:x+w]
            assert np.array_equal(target[glyph],ref[glyph]),(name,layer)
        assert np.array_equal(glyph,ink[512:541,x:x+w]>=115),name
        j,i=np.where(glyph)
        pts=np.c_[i+x+.5,j+512.5,np.ones(len(i))]@affine
        legends[name]=(pts[:,[0,2,1]]*[1,-1,1]).tolist()
    # The selective-jettison legend sits immediately above a sloped cover.
    # Sample the actual atlas, projecting every ink point through the plate.
    use=(u>1688)&(u<1880)&(v>5)&(v<346)&(abs(panel.xyz[:,2]+682)<.01)
    basis=np.c_[u[use],v[use],np.ones(use.sum())]
    transform=np.linalg.lstsq(basis,panel.xyz[use],rcond=None)[0]
    assert np.max(abs(basis@transform-panel.xyz[use]))<.01
    for layer in (6,7,8):
        before=np.array(finish.sheet(baseline,layer).convert('RGB'))
        after=np.asarray(Image.open(io.BytesIO(list(streams(doc,blob))[doc['images'][layer]['bufferView']])).convert('RGB'))
        glyph=np.asarray(finish.sheet(baseline,8).convert('RGB'))[608:633,760:851,0]>115
        assert glyph.sum()==430
        assert np.array_equal(before[608:633,760:851][glyph],after[404:429,1120:1211][glyph]),layer
        # Verify both rings against the original pitched washer print.
        washer=before[547:589,706:749]
        ink_ring=np.asarray(finish.sheet(baseline,8).convert('RGB'))[547:589,706:749,0]>66
        assert ink_ring.sum()>100
        assert np.array_equal(washer[ink_ring],after[547:589,706:749][ink_ring]),layer
        assert np.array_equal(washer[ink_ring],after[381:423,1074:1117][ink_ring]),layer
        assert np.array_equal(before[608:633,760:851][glyph],after[608:633,760:851][glyph]),layer
    # Preserve the original gray ceiling around MAP CASE. Bright flecks
    # in this shared region lit up like lettering under console power.
    case=np.s_[365:980,0:424,0]
    assert np.all(after[case]<=before[case])
    region=ink[311:340,1707:1756]
    ref=np.array(finish.sheet(baseline,5).convert('RGB'))[304:333,1727:1776,0]
    assert np.array_equal(region>=115,ref>=115)
    j,i=np.where(region>=115)
    assert len(i)>90
    pts=np.c_[i+1707.5,j+311.5,np.ones(len(i))]@transform
    legends['ALL PYLONS']=(pts[:,[0,2,1]]*[1,-1,1]).tolist()
    lum=np.array(Image.open(io.BytesIO(list(streams(doc,blob))[doc['images'][14]['bufferView']])).convert('RGB'))[:,:,0]
    for prefix in ('','Rear_'):
        part,=[p for p in model.parts if p.node==prefix+'Dial_AuxDoors']
        for tag,shift in [('CLOSE',0),('OPEN',176)]:
            points=[]
            for face in part.faces:
                uv=part.uv[face]*2048
                left,top=np.ceil(uv.min(0)-.5).astype(int)
                right,bottom=np.ceil(uv.max(0)-.5).astype(int)
                j,i=np.where(lum[top+shift:bottom+shift,left:right]>128)
                weights=np.c_[i+left+.5,j+top+.5,np.ones(len(i))]@np.linalg.inv(np.c_[uv,np.ones(3)])
                valid=weights.min(1)>=-1.e-6
                points.extend(weights[valid]@part.xyz[face])
            assert len(points)>400
            legends[prefix+tag]=(np.array(points)[:,[0,2,1]]*[1,-1,1]).tolist()
    (OUT/'legends.json').write_text(json.dumps(legends))


def measure():
    raw=GLB.read_bytes()
    size=int.from_bytes(raw[12:16],'little')
    doc=json.loads(raw[20:20+size])
    blob=raw[28+size:]
    model=Export(raw,read_art=False)
    OUT.mkdir(parents=True,exist_ok=True)
    atlas(model,doc,blob)
    cabin(model,doc,blob)
    diff=compare(doc,blob)
    subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1','-P',str(HERE/'rays3.py')],check=True)
    geom=json.loads((OUT/'geometry.json').read_bytes())
    assert geom['sha256']==digest(GLB)
    details=closeups(model,doc,blob)
    test=sweeps(model,doc)
    assert not test['conflicts'],test['conflicts']
    assert all(geom['quality'][k]==0 for k in ('collapsed','collapsed_uv_on_live','opposed_normals','uv_half_invalid'))
    assert geom['quality']['min_normal_length']>.999
    assert all(not row['blocked'][rise] for row in geom['lamp_ink'].values() for rise in ('50','70'))
    for sweep in geom['outside'].values():
        assert sweep['offset']=={'clear':363} and sweep['offset_horizon']=={'clear':81}
    assert geom['ring_rise_mils_lateral_mm']['18/25/0']['rim']=={'clear':720}
    assert all(not blocked for legend in geom['cabin_ink'].values() for blocked in legend['blocked'].values())
    geom['motion']=dict(rotors=len(test['rotors']),flags=len(test['linear_flags']),
                        adjacent_pairs=test['adjacent_pairs'],margin_mm=test['margin_mm'],
                        conflicts=test['conflicts'])
    (OUT/'motion.json').write_text(json.dumps(test,indent=2))
    return dict(delta=diff,geometry=geom,closeups=details)



BOTH="""day_aux stripe_aux open_aux night_aux rake_rim day_monitor night_monitor
night_deck bench_deck bench_floor bench_left bench_pad bench_bank bench_wall bench_rail day_sleeve stripe_sleeve open_sleeve
day_jet rake_paint day_paint bench_corner bench_metal""".split()
VIEWS=[f'{base}{i}' for i in (0,1) for base in BOTH]+[
    'day_type0','day_bankeye0','day_boost0','day_check0','day_guard0','night_guard0','day_card0','day_brow1','night_brow1']
KEEP=[prefix+v for v in VIEWS for prefix in ('prior_','p3_')]


DETAILS="""bench_foot bench_pedals bench_cushion bench_head bench_port bench_power bench_radios
bench_starboard bench_centre bench_lower bench_flight bench_grip bench_seat bench_throttle
bench_toe bench_buckle bench_high day_high day_throttle day_foot day_floor rake_floor rake_pad
night_starboard night_port night_throttle""".split()
R1_VIEWS=[f'{base}{s}' for s in (0,1) for base in DETAILS]+VIEWS
KEEP+=['r1_'+name for name in R1_VIEWS]+['p3_'+name for name in R1_VIEWS if name not in VIEWS]
R1_HASH='104a7d7e61d3e1bf03acac30a6f96dbfcb09f58d691b0881bf45ac44234aecce'


def renders():
    old,revision,new=[json.loads((OUT/(k+'import.json')).read_bytes()) for k in ('prior_','r1_','p3_')]
    assert revision['sha256']==R1_HASH
    assert old['sha256']==APPROVED and new['sha256']==digest(GLB)
    for k in ('bindings','instrument_sha256','instrument_seats','interaction_fields','design_eye_uu',
              'source_nodes','engine','normal_maps','followers','actors','portable_controls'):
        assert old[k]==revision[k]==new[k],k
    for report in [old,revision,new]:
        assert not report['errors'] and not report['interchange_sides']['mismatches']
        assert len(report['bindings'])==456 and len(report['instrument_seats'])==178
        assert len([n for n in report['instrument_seats'] if 'Needle_' in n])==59
    before,previous,after=[json.loads((OUT/(k+'run.json')).read_bytes()) for k in ('prior_','r1_','p3_')]
    for k in ('index_lights','states','engine','materials','front_envelope_rfu_mm','exposure','sun'):
        assert before[k]==previous[k]==after[k],k
    assert after['materials']['lamps']==110
    states=after['states']
    assert after['index_lights']==10
    for tag,step in [('day',0),('stripe',1),('open',2),('night',0)]:
        for prefix in ('','Rear_'):
            assert states[tag]['motion'][prefix+'Dial_AuxDoors']==[0,step*88/2048,0,0]
    frames=after['frames']|previous['frames']|before['frames']
    assert len(after['frames'])==len(previous['frames'])==135
    assert len(before['frames']) in (81,135)
    assert len(frames)==270+len(before['frames']) and len(KEEP)==len(set(KEEP))
    for name,row in before['frames'].items():
        assert row==after['frames']['p3_'+name.removeprefix('prior_')],name
    for name,row in after['frames'].items():
        assert row==previous['frames']['r1_'+name.removeprefix('p3_')],name
        assert row['occupied']==bool(row['seat']) and not row['hood']
    for label in ('day','night'):
        for seat in (0,1):
            assert frames[f'p3_{label}_monitor{seat}']['offset_rfu_mm']==[0,0,50 if seat else 18]
    for name in frames:
        with Image.open(OUT/(name+'.png')) as im:
            assert list(im.size)==frames[name]['size']
            im.verify()
    summary={k:after[k] for k in ('index_lights','engine','materials','front_envelope_rfu_mm','states','sun','exposure')}
    summary['frame_pairs_tested']=len(after['frames'])
    summary['imports']={k:new[k] for k in ('method','design_eye_uu','max_translation_error_uu',
                                          'source_nodes','errors','instrument_sha256')}
    summary['frames']={name:frames[name] for name in KEEP}
    summary['revision1_sha256']=revision['sha256']
    summary['pass2_pairs_tested']=len(before['frames'])
    summary['before_sha256']=old['sha256']
    summary['candidate_sha256']=new['sha256']
    summary['ue_captures']={f'evidence/p3/{key}.png':digest(OUT/(key+'.png')) for key in KEEP}
    # Compare the returned details with the exact earlier review, in addition
    # to the complete matched approved baseline. Never re-render a defect.
    root=HERE.name
    def original(file):
        return subprocess.check_output(['git','show',f'74f5c78:prototypes/{root}/'+file],cwd=HERE)
    sent=original('pass3.json')
    assert sha256(sent).hexdigest()=='92470825887c4faba097e7052f05bcd22dca8c6ca8f0a40c1b1576f8e869defa'
    prior=json.loads(sent)
    summary['returned_sha256']=prior['candidate_sha256']
    for base in ('day_aux0','day_aux1','day_guard0','bench_floor0','bench_floor1','bench_left0','bench_left1'):
        original_name='p3_'+base
        returned='sent_'+base
        row=prior['frames'][original_name]
        assert row==summary['frames'][original_name]
        summary['frames'][returned]=row
        source='evidence/p3/'+original_name+'.png'
        png=original(source)
        assert sha256(png).hexdigest()==prior['ue_captures'][source]
        (OUT/(returned+'.png')).write_bytes(png)
        summary['ue_captures']['evidence/p3/'+returned+'.png']=sha256(png).hexdigest()
    # The stick obscures the left toe in the wide shot. Import the same
    # two bytesets again for the opposite side. Require identical setup.
    names=[f'bench_{view}{seat}' for view in ('heel','lefttoe') for seat in (0,1)]
    targets={}
    for tag,report in (('r1_feet_',revision),('p3_feet_',new)):
        reimport=json.loads((OUT/(tag+'import.json')).read_bytes())
        assert reimport==report
        take=json.loads((OUT/(tag+'run.json')).read_bytes())
        for field in ('index_lights','states','engine','materials','front_envelope_rfu_mm','exposure','sun'):
            assert take[field]==after[field],field
        assert set(take['frames'])=={tag+n for n in names}
        for n in names:
            key=tag+n
            row=take['frames'][key]
            assert targets.setdefault(n,row)==row
            assert row['occupied']==bool(row['seat']) and not row['hood']
            path=OUT/(key+'.png')
            with Image.open(path) as im:
                assert list(im.size)==row['size']
                im.verify()
            summary['frames'][key]=row
            summary['ue_captures']['evidence/p3/'+path.name]=digest(path)
    summary['frame_pairs_tested']+=len(names)
    return summary


def verify():
    index=HERE/'pass3.json'
    data=json.loads(index.read_bytes())
    record=json.loads((HERE/'production_review.json').read_bytes())
    assert digest(GLB)==data['candidate_sha256']==record['sha256'][GLB.name]
    assert digest(index) in (HERE/'CHECKPOINT.md').read_text('utf8')
    images=data['ue_captures'].copy()
    for i in (1,2):
        entry=record['pass_approvals'][i-1]
        path=HERE/f'pass{i}.json'
        assert record['sha256'][path.name]==digest(path)
        prior=json.loads(path.read_bytes())
        assert entry['decision']=='approved' and entry['pass']==i
        assert entry['candidate_sha256']==prior['candidate_sha256']
        assert entry['ue_captures']==prior['ue_captures']
        images.update(prior['ue_captures'])
    assert data['before_sha256']==prior['candidate_sha256']==APPROVED
    for path,value in images.items():
        assert digest(HERE/path)==value==record['sha256'][path] and path in record['ue_captures'],path
    assert set(record['ue_captures'])==images.keys()
    print('Approvals for passes 1 and 2, pass 3 export and',len(images),'frames verified.')


def main():
    import argparse
    import shutil
    parser=argparse.ArgumentParser()
    cmd=parser.add_mutually_exclusive_group()
    cmd.add_argument('--verify',action='store_true')
    cmd.add_argument('--freeze',action='store_true')
    args=parser.parse_args()
    if args.verify:
        verify()
        return
    result=renders()|measure()
    if args.freeze:
        directory=HERE/'evidence'/'p3'
        directory.mkdir(parents=True,exist_ok=False)
        for name,value in result['ue_captures'].items():
            shutil.copyfile(OUT/Path(name).name,HERE/name)
            assert digest(HERE/name)==value
        with (HERE/'pass3.json').open('x',encoding='utf8',newline='\n') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
        print('Pass 3 index',digest(HERE/'pass3.json'))
    print(len(result['ue_captures']),'views',result['candidate_sha256'])


if __name__=='__main__':
    main()
