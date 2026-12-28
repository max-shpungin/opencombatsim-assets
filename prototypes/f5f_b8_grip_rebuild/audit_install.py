# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify the two fitted copies against the approved local master and P-11c."""
from base64 import b64encode
from collections import Counter
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent/'f5f_cockpit_polish'
UE = HERE/'_renders/ue'
TARGET = HERE/'f5f_2seat.glb'
sys.path.insert(0, str(PRIOR))
import audit_candidate as checks
from audit_candidate import Input, read, digest

# Run the original P-11c readbacks against this export and its own raw UE files.
checks.HERE, checks.UE, checks.TARGET = HERE, UE, TARGET
checks.batch.HERE = HERE
SHOTS = """grip0_thumb grip0_profile grip1_pair grip1_palm hand0 hand1 steer0 steer1
shape3 sweep0_0 sweep1_2 compass_off compass_lit radio0_seat radio1_seat
track_0 track_lean0 track_lean1 MAN_0 DM_1 DM_lean0 DM_lean1 DG_1
fault_1 cleared_1 cold_0 loss_0 ue5""".split()
SHOTS += [f'{mode}_{width}' for mode in ('day','night','A','B','fitted_day','fitted_night')
          for width in (1920,2560,3440)]


def untouched(uv):
    # A separating line per triangle, including the boot and both panels.
    xy = uv * 2048
    return ((xy[:,:,0].min(1) >= 1040) | (xy[:,:,1].min(1) >= 1552)).all()


def structure(model):
    src, grip = Input(PRIOR/TARGET.name), Input(HERE/'b8_grip.glb')
    assert grip.hash == read(HERE/'owner_approval.json')['master_sha256']
    assert grip.hash == read(HERE/'isolated_checks.json')['sha256']
    for key in ('images','textures','materials','samplers','extras','scenes','scene'):
        assert src.doc[key] == model.doc[key]
    assert src.doc['asset']['copyright'] == model.doc['asset']['copyright'] == grip.doc['asset']['copyright']
    assert src.parents == model.parents
    assert len(model.doc['extras']['lens_channels']) == 110
    assert sum('Needle' in n['name'] for n in model.nodes) == 59
    for index, image in enumerate(model.doc['images']):
        if index not in (18,19,20):
            assert src.view(image['bufferView']) == model.view(image['bufferView'])
            continue
        old, new = (np.asarray(a.chart(index)) for a in (src, model))
        assert np.array_equal(new[128:1152,128:640], np.asarray(grip.chart(20-index)))
        assert np.array_equal(old[:,1024:], new[:,1024:])
        assert np.array_equal(old[1536:], new[1536:])

    parts = {n['name'][3:]:i for i,n in enumerate(grip.nodes)}
    parts['stick_roll'] = parts.pop('mould')
    shifts, changed = {}, []
    seats = [Counter(), Counter()]
    joint = np.array([0., .113, .030])
    for i,(a,b) in enumerate(zip(src.nodes, model.nodes, strict=True)):
        name = b['name']
        key,_,seat = name.rpartition('_')
        upper = key in parts and seat in ('Front','Rear')
        if upper:
            piece = grip.nodes[parts[key]]
            if 'translation' in piece:
                expected = piece['translation'] + joint
                assert np.array_equal(b['translation'],expected)
                shifts[name] = ((expected-a['translation'])*1000).round(5).tolist()
                a = dict(a, translation=expected.tolist())
        if name=='CompassLight_Front':
            assert b['extras']['ocs_range_deg']==34.
        assert a == b, name
        e = b.get('extras',{})
        if 'ocs_control_id' in e:
            row = seats[e['ocs_seat_id']]
            row['bindings'] += 1
            kind = ('direct_lamp' if e['ocs_control_kind']=='indicator_lamp' else
                    'direct_motion' if model.sections(i) else 'indirect')
            row[kind] += 1
        elif 'Needle_' in name:
            seats[e['ocs_instrument_seat']]['needles'] += 1
        for old,new in zip(src.sections(i),model.sections(i),strict=True):
            faces = model.array(new['indices']).reshape(-1,3)
            if not upper:
                assert old==new
                for k in [new['indices'], *new['attributes'].values()]:
                    assert src.array(k).tobytes()==model.array(k).tobytes()
                if new['material']==16:
                    assert untouched(model.array(new['attributes']['TEXCOORD_0'])[faces])
                continue
            changed.append(name)
            old = deepcopy(old)
            old['extras']['source_runs'][0][1] = len(faces)
            assert old == new and new['material']==16
            ref, = grip.sections(parts[key])
            count, offset = 0, 0
            if key == 'stick_roll':
                # Independently select the original subassembly by physical height.
                v = src.array(old['attributes']['POSITION'])
                f = src.array(old['indices']).reshape(-1,3)
                lower = f[v[f,1].max(1) < .11326]
                used = np.unique(lower)
                count, offset = len(lower), len(used)
                assert (count, offset)==(952,972)
                assert np.array_equal(used[faces[:count]], lower)
                assert untouched(model.array(new['attributes']['TEXCOORD_0'])[faces[:count]])
                for k in new['attributes'].values():
                    assert np.array_equal(model.array(k)[:offset],src.array(k)[used])
            assert np.array_equal(faces[count:]-offset,grip.array(ref['indices']).reshape(-1,3))
            for field,ix in new['attributes'].items():
                expected = grip.array(ref['attributes'][field])
                if field == 'TEXCOORD_0':
                    expected = expected*[.25,.5]+.0625
                if field == 'POSITION' and key == 'stick_roll':
                    expected = expected+joint
                assert np.array_equal(model.array(ix)[offset:], expected.astype('f')), (name,field)
    assert len(shifts)==10 and len(changed)==12
    assert seats == read(PRIOR/'measurements.json')['geometry']['seats']
    images = {img['name']:dict(sha256=sha256(model.view(img['bufferView'])).hexdigest(),
                               bytes=len(model.view(img['bufferView']))) for img in model.doc['images']}
    fit, hits = [read(HERE/f) for f in ('fit.json','picking.json')]
    assert model.hash == fit['sha256'] == hits['sha256'] == read(HERE/'leg_fit.json')['sha256']
    assert src.hash == fit['source'] == hits['source']
    original = read(PRIOR/'fit.json')
    for key in ('seals','clearance','sight','sweep','crown_mm','pad_mm','upper_dials'):
        assert original[key] == fit[key]
    assert len(hits['reachable']) == 18 and len(hits['steering']) == 2
    assert not any(r['lost'] or r['gained'] for r in hits['rays'])
    quality = fit['quality']
    assert quality['min_normal_length'] > .999
    assert not any(quality[k] for k in ('collapsed','opposed_normals','collapsed_uv_on_live','uv_half_invalid'))
    return dict(source=src.hash, master=grip.hash, changed_meshes=changed, shift_gltf_mm=shifts,
                stock_faces_per_station=952, lens_channels=110, needles=59, quality=quality,
                seats=seats, images=images,
                changed_first_hits=sum(r['changes'] for r in hits['rays']))


def visible(model, run):
    # Use only the command stats between this clean import and end of capture.
    root = HERE.parent/'ue5_harness/Saved/Profiling'
    start, end = [(UE/f).stat().st_mtime for f in ('editor.json','monitor.log')]
    meshes = {n['name'] for n in model.nodes if 'mesh' in n}
    result = {}
    for pose in run['costs']:
        stats, = [f for f in root.rglob(f'MeshDrawCommandStats-ue_{pose}_fixed-*.csv')
                  if start <= f.stat().st_mtime <= end]
        with stats.open(encoding='utf-8-sig') as f:
            data = [r for r in csv.DictReader(f) if int(r['VisibleInstances'])>0
                    and r['ResourceName'].strip()!='Plane' and r['Pass']=='BasePass']
        assert data and all(r['ResourceName'].strip() in meshes for r in data)
        result[pose] = dict(commands=len(data), triangles=sum(int(r['VisiblePrimitiveCount']) for r in data),
                            csv=stats.name, sha256=digest(stats))
    return result


def screen_pixels(display):
    """Check actual lit symbols separately from scripted switch values."""
    def amber(im):
        w,h = im.size
        left = int(.4*w)
        area = im.crop((left,0,int(.6*w),int(.34*h)))
        r,g,b = np.asarray(area,dtype='i').transpose(2,0,1)
        y,x = np.where((r>205) & (g>150) & (r-b>25))
        if not len(x):
            return None
        return [int(left+x.min()),int(y.min()),int(left+x.max()),int(y.max())]

    result = {}
    for mode,state in display['states'].items():
        lit = bool(state['gain'])
        row = result[mode] = dict(green_pixels=[])
        for seat,(x,y) in enumerate([(1318,1060),(1562,1113)]):
            with Image.open(UE/f'{mode}_{seat}.png') as raw:
                assert raw.size==(2560,1440)
                im = raw.convert('RGB')
            if seat==0:
                row['amber_bounds'] = amber(im)
                assert bool(row['amber_bounds'])==lit,mode
            area = im.crop((x-85,y-85,x+85,y+85))
            r,g,b = np.asarray(area,dtype='i').transpose(2,0,1)
            count = int(np.count_nonzero(g-r>30))
            row['green_pixels'].append(count)
            assert (count>0)==lit, (mode,seat)
    for mode in ('track','DM'):
        pair = []
        for side in (0,1):
            with Image.open(UE/f'{mode}_lean{side}.png') as im:
                pair.append(amber(im.convert('RGB')))
        assert pair[0] and pair[0]==pair[1]
        result[mode]['lean_bounds'] = pair
    return result


def main():
    model = Input(TARGET)
    info = structure(model)
    if '--structure' in sys.argv:
        print(info)
        return
    editor, hood = checks.imports(model)
    runs = {k:read(UE/(k+'.json')) for k in ('grips','display','powered','run')}
    packet_import = read(UE/'packet/packet_editor.json')
    assert packet_import['sha256']==model.hash and not packet_import['errors']
    assert packet_import['interchange_sides']==editor['interchange_sides']
    runs['packet'] = read(UE/'packet/packet.json')
    frames = {}
    for k,run in runs.items():
        for name,pose in run['frames'].items():
            if name.removesuffix('_base') not in run['costs']:
                raw = UE/'packet' if k=='packet' else UE
                label = {'ue5':'monitor_thumbnail','packet_grip':'ue5'}.get(name,name)
                frames[label] = dict(test=k,pose=pose,source=name,sha256=digest(raw/(name+'.png')))
    for name in SHOTS:
        file = HERE/'evidence'/(name+'.png')
        source = UE/'packet/packet_grip.png' if name=='ue5' else UE/file.name
        if '--retain' in sys.argv:
            shutil.copyfile(source,file)
        assert frames[name]['sha256']==digest(file),file
    if '--retain' in sys.argv:
        return
    lamps = checks.batch.lamp_test(model)
    packet = HERE/'review_packet.html'
    assert packet.stat().st_size <= 20*1024**2
    for file in (TARGET, HERE/'evidence/ue5.png'):
        assert b64encode(file.read_bytes()) in packet.read_bytes()
    report = dict(sha256=model.hash,glb_bytes=TARGET.stat().st_size,geometry=info,import_report=editor,
                  visible_base_pass=visible(model,runs['run']), packet_frame='ue5',
                  packet_bytes=packet.stat().st_size,packet_sha256=digest(packet),
                  travel=runs['grips']['travel'],frames=frames,lamp_readback=lamps,
                  monitor=checks.monitor(runs['run'],hood),monitor_states=runs['run']['states'],
                  display_states=runs['display']['states'],
                  display_pixels=screen_pixels(runs['display']),
                  power_readback=checks.response(runs['powered'],runs['display']))
    for key in ('compass','grip_poses','radio'):
        report[key] = runs['powered'][key]
    (HERE/'measurements.json').write_text(json.dumps(report,indent=2)+'\n')
    print(model.hash,len(frames),'UE views plus',len(lamps),'lamp tests',info['quality'])


if __name__=='__main__':
    main()
