# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reconcile a frozen P-11b export and the corresponding inspection folder."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

sys.dont_write_bytecode = True
from pack import HERE, SOURCE, TARGET, Input, DISPLAYS, PROTECTED, LAMP

HARNESS = HERE.parent/'ue5_harness'
BASE = HERE.parent/'pue1_ue5_inspection'
sys.path.insert(0,str(HARNESS))
from reduce_f5 import series, marks, aperture, compare, Export, read, digest


def geometry(old, new):
    protected = read(PROTECTED)
    assert old.hash == protected['files']['P-11']['sha256']
    assert new.doc['asset']['copyright'] == old.doc['asset']['copyright']
    assert new.parents == old.parents and new.doc['scenes']==old.doc['scenes']
    assert len(old.nodes)==len(new.nodes)==703
    seats = [Counter(),Counter()]
    counts, use, motion = Counter(), Counter(), Counter()
    static_slots = set()
    points = 0

    def backed(i):
        return bool(new.sections(i)) or any(backed(k) for k in new.nodes[i].get('children',[]))

    def facets(src,i):
        # Exact corner bytes in each original local frame, independent of
        # winding and vertex/primitive numbering. Every hit keeps its owner.
        result = []
        for p in src.sections(i):
            xyz = src.array(p['attributes']['POSITION'])
            tri = src.array(p['indices']).reshape(-1,3)
            v = np.ascontiguousarray(xyz[tri]).view('S12').reshape(-1,3)
            result.append(np.sort(v,axis=1).view('V36').ravel())
        return np.unique(np.concatenate(result))

    for i, (before, after) in enumerate(zip(old.nodes,new.nodes)):
        assert {k:v for k,v in before.items() if k!='extras'} == {k:v for k,v in after.items() if k!='extras'}
        name = after['name']
        e = after.get('extras',{})
        original = before.get('extras',{})
        assert {k:v for k,v in original.items() if k!='ocs_lens_material'} == {
            k:v for k,v in e.items() if k not in ('ocs_lens_material','ocs_atlas_id')}
        cid = e.get('ocs_control_id')
        if cid:
            assert protected['controls'][cid]==name and backed(i)
            row = seats[e['ocs_seat_id']]
            row['bindings'] += 1
            if e['ocs_control_kind']=='indicator_lamp':
                group = 'direct_lamp'
            elif new.sections(i):
                group = 'direct_motion'
                motion['angle' if e.get('ocs_range_deg') else 'mm' if e.get('ocs_travel_mm')
                       else 'vector' if e.get('ocs_travel_m') else 'unknown'] += 1
            else:
                group = 'indirect'
            row[group] += 1
        elif 'Needle_' in name:
            assert 'angle' in json.loads(e['ocs_instrument'])
            group = 'needles'
            seats[e['ocs_instrument_seat']][group] += 1
        elif 'ocs_instrument' in e:
            group = 'other_instruments'
        elif new.owner(i) or e or 'Pointer_' in name:
            group = 'followers_and_inserts'
        else:
            group = 'fixed_and_structural'
        sections = new.sections(i)
        if not sections:
            continue
        original_facets = facets(old,i)
        assert np.array_equal(original_facets,facets(new,i)),name
        points += len(original_facets)
        use[group] += len(sections)
        counts[group] += 1
        for p in sections:
            m = new.doc['materials'][p['material']]
            if group=='fixed_and_structural':
                static_slots.add(p['material'])
            if new.owner(i).get('ocs_control_kind')=='indicator_lamp':
                assert m['name']==LAMP
            if name in DISPLAYS or m['name'] in DISPLAYS.values():
                assert DISPLAYS[name]==m['name']
            if m['name']=='OCS_CANOPY_GLASS':
                xyz = new.installed(i,new.array(p['attributes']['POSITION']))
                uv = new.array(p['attributes']['TEXCOORD_0'])
                assert np.max(abs(uv[:,1]-(xyz[:,2]+1.4)/3.8)) < 1e-7
    assert len(new.doc['materials'])<=24 and len(new.doc['textures'])<=32
    assert not any(t.get('doubleSided') and t.get('alphaMode')!='BLEND' for t in new.doc['materials'])
    assert counts['direct_lamp']==96 and counts['needles']==59 and counts['direct_motion']==329
    assert len(new.doc['extras']['lens_channels'])==110 and 'unknown' not in motion
    return dict(seats=seats, sections=use, nodes_with_geometry=counts, direct_motion=motion,
                rigid_floor=counts['direct_motion']+counts['needles'], verified_local_facets=points,
                fixed_materials=len(static_slots), uses=sum(use.values()),
                hypothetical_cross_station_fixed_merge=sum(use.values())-use['fixed_and_structural']+len(static_slots))


def costs(folder, run, src):
    root = HARNESS/'Saved/Profiling'
    names = {n['name'] for n in src.nodes if 'mesh' in n}
    rows = {}
    for pose, rec in run['costs'].items():
        row = rows[pose] = dict(mirrors=rec['live'])
        for kind in ('base','fixed','live'):
            key = folder.name+'_'+pose+'_'+kind
            path, = root.rglob(key+'.csv')
            row[kind] = series(path)['RHI/DrawCalls']
            if kind=='live':
                continue
            cmd, = root.rglob('MeshDrawCommandStats-'+key+'-*.csv')
            with cmd.open(encoding='utf-8-sig') as f:
                data = [r for r in csv.DictReader(f) if int(r['VisibleInstances'])>0
                        and r['ResourceName'].strip()!='Plane']
            assert all(r['ResourceName'].strip() in names for r in data)
            if kind=='base':
                assert not data
            else:
                row.update(visible=Counter(r['Pass'] for r in data),
                           triangles=sum(int(r['VisiblePrimitiveCount']) for r in data if r['Pass']=='BasePass'))
                assert row['visible']['BasePass']>0
        row['mirror_increment'] = row['live'][0]-row['fixed'][0]
    return rows


def audit(folder):
    glb = Input(TARGET)
    info = geometry(Input(SOURCE),glb)
    run = read(folder/'run.json')
    editor = read(folder/'editor.json')
    fit = read(HERE/'fit.json')
    assert glb.hash == fit['sha256'] == editor['sha256']
    assert not editor['errors'] and not editor['interchange_sides']['mismatches']
    assert editor['interchange_sides']['slots']==info['uses']
    assert len(editor['bindings'])==456 and len(editor['instrument_sha256'])==178
    assert all(s['flip_green'] and not s['srgb'] for s in editor['normal_maps'].values())
    model = Export(TARGET.read_bytes(),False)
    xyz = np.concatenate([p.xyz for p in model.parts])[:,[2,0,1]]*[-.1,.1,.1]
    bounds = np.r_[xyz.min(0),xyz.max(0)]
    err = float(abs(bounds-run['imports']['p11']['bounds_cm']).max())
    assert err < .001
    # Recover the original hood within the coalesced slot without relying on material naming.
    parts = []
    for part in model.parts:
        if part.node!='Pilot_Fittings':
            continue
        i = next(j for j,n in enumerate(glb.nodes) if n['name']==part.node)
        prim, = [p for p in glb.sections(i) if glb.doc['materials'][p['material']]['name']==part.material]
        first = 0
        for role,length in prim['extras']['source_runs']:
            if role=='Folded rubber':
                parts.append(SimpleNamespace(node=part.node,material=role,xyz=part.xyz,faces=part.faces[first:first+length]))
            first += length
        assert first==len(part.faces)
    frames = {}
    for k,v in run['frames'].items():
        file = folder/(k+'.png')
        if k.split('_')[0] in ('day','night','A','B'):
            row = frames[k] = dict(pose=v,sha256=digest(file),cyan=marks(v,file))
            if v['seat']==0:
                row['obstruction'] = aperture(SimpleNamespace(parts=parts),v)
    assert len(frames)==12
    for label in ('static0','static1'):
        file = folder/(label+'.png')
        frames[label] = dict(pose=run['frames'][label],sha256=digest(file),
                             rgb_change=compare(BASE/'evidence'/file.name,file))
    for label in ('DM','DG','manual','dark','ue5'):
        frames[label] = dict(pose=run['frames'][label],sha256=digest(folder/(label+'.png')))
    for file in (HERE/'evidence').glob('*.png'):
        assert frames[file.stem]['sha256']==digest(file)
    for k,expected in [('DM',{'camera','fcs'}),('DG',{'camera','mode'}),('manual',{'manual'}),('dark',set())]:
        on = run['states'][k]['emitting']
        assert {s for s in ('camera','fcs','mode','manual') if f'rear_{s}_lamp' in on}==expected
    summary = {k:editor[k] for k in ('engine','actors','method','interaction_fields','design_eye_uu',
        'max_translation_error_uu','normal_maps','errors','portable_controls','imported_nanite')}
    summary.update(bounds_error_cm=err, bindings=len(editor['bindings']), instruments=len(editor['instrument_sha256']),
                   materials=editor['interchange_sides'], visible_costs=costs(folder,run,glb))
    report = dict(sha256=glb.hash,glb_bytes=TARGET.stat().st_size,geometry=info,
                  packet_sha256=digest(HERE/'review_packet.html'),packet_bytes=(HERE/'review_packet.html').stat().st_size,
                  import_report=summary,frames=frames,states=run['states'])
    (HERE/'measurements.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(info,indent=2),summary['visible_costs'])


if __name__ == '__main__':
    audit(Path(sys.argv[1]))
