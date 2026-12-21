"""Measure every pilot and instructor indication in both renderers.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The projected polygon is independent of the actual first-return image.
The latter identifies opaque fragments. A separate BVH traces bright texel
centres or the actual lens facets to explain blocked or minified samples.
The 20 px/degree hypothesis applies to the derivative at view centre. The
exact angular derivative across each stroke is evaluated independently.
No acuity, real headset, photometry or electrical simulation is implied.
"""
import base64
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE=Path(__file__).resolve().parent
SIZE=(1200,800)


def rays():
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    def data(shape,dtype):
        n=math.prod(shape)*np.dtype(dtype).itemsize
        return np.frombuffer(sys.stdin.buffer.read(n),dtype).reshape(shape)
    n,m=data((2,),'<i4')
    xyz=data((n*3,3),'<f4')
    owner=data((n,),'<i4')
    tree=BVHTree.FromPolygons(xyz.tolist(),np.arange(3*n).reshape(-1,3).tolist(),all_triangles=True)
    result=np.zeros(m,'<i4')
    for i,(a,b) in enumerate(data((m,2,3),'<f4').tolist()):
        eye=Vector(a)
        direction=Vector(b)-eye
        _,_,face,_=tree.ray_cast(eye,direction,direction.length+.05)
        result[i]=0 if face is None else owner[face]
    print('RETURNS='+base64.b64encode(result.tobytes()).decode('ascii'))


def trace(parts,addresses,points):
    triangles=[p.xyz[p.faces] for p in parts.values() if p.opaque]
    owner=np.repeat([addresses[k] for k,p in parts.items() if p.opaque],[len(t) for t in triangles])
    triangles=np.concatenate(triangles)
    counts=list(map(len,points))
    src=b''.join((np.array([len(owner),sum(counts)],'<i4').tobytes(),triangles.astype('<f4').tobytes(),
                  owner.astype('<i4').tobytes(),np.concatenate(points).astype('<f4').tobytes()))
    process=subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1',
                            '-t','1','-P',str(Path(__file__).resolve()),'--','--rays'],
                           input=src,stdout=subprocess.PIPE,check=False)
    if process.returncode or b'RETURNS=' not in process.stdout:
        raise RuntimeError(process.stdout[:2000])
    result=np.frombuffer(base64.b64decode(process.stdout.split(b'RETURNS=')[1].splitlines()[0]),'<i4')
    assert len(result)==sum(counts)
    return np.split(result,np.cumsum(counts)[:-1])


def project(camera,points):
    view=np.array(camera['view']).reshape(4,4).T
    p=np.array(camera['projection']).reshape(4,4).T
    q=(points*.001)@view[:3,:3].T+view[:3,3]
    assert q[:,2].max()<-.003
    return ((q[:,:2]/-q[:,2:])*np.diag(p)[:2]*[.5,-.5]+.5)*SIZE


def shape(screen,faces):
    lo=np.floor(screen.min(0)).astype(int)
    hi=np.ceil(screen.max(0)).astype(int)
    assert (lo>=1).all() and (hi<SIZE).all(),(lo,hi)
    y,x=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]
    # Centre plus the four standard rotated subpixel locations. The
    # centre is used for interior signal and the other four distinguish
    # true obstructions from mixed silhouette samples in the ID buffer.
    offsets=np.array([[.5,.5],[.375,.125],[.875,.375],[.125,.625],[.625,.875]])
    xy=np.stack((x,y),-1)[...,None,:]+offsets
    hit=np.zeros(xy.shape[:-1],bool)
    for a,b,c in screen[faces]:
        # Keep the complete visible footprint even on a turned lens.
        if abs(np.linalg.det([a-b,a-c]))<1.e-9:
            continue
        q=xy[...,0];r=xy[...,1]
        poly=[]
        for p,t in ((a,b),(b,c),(c,a)):
            poly.append((q-p[0])*(t[1]-p[1])-(r-p[1])*(t[0]-p[0]))
        hit|=(np.min(poly,axis=0)>=-1.e-9)|(np.max(poly,axis=0)<=1.e-9)
    return x,y,hit


def line_lengths(bitmap,axis):
    rows=bitmap if axis==0 else bitmap.T
    book=np.diff(np.pad(rows.astype('i1'),((0,0),(1,1))),axis=1)
    return np.where(book==-1)[1]-np.where(book==1)[1]


def ink_metrics(part,eye,art):
    from instrument_audit import pixels
    uv,pts,rgb=pixels(part,np.unique(part.faces),art)
    # Compare against the stencil's own bright-ink and stock levels.
    # Sampling the midpoint of the encoded range also handles red stock.
    swatch=rgb.max(0)
    low=float(np.percentile(swatch,5))
    high=float(swatch.max())
    assert high>low+40,(part.node,low,high)
    bright=swatch>(high+low)*.5
    w,h=np.ptp(uv,axis=0)+1
    chart=bright.reshape(h,w)
    linebreaks=np.diff(np.r_[0,chart.any(1).astype(int),0])
    heights=np.where(linebreaks<0)[0]-np.where(linebreaks>0)[0]
    # Use the local projection derivative in orthogonal directions.
    positions=pts.reshape(h,w,3)
    centre=positions.mean(axis=(0,1))-eye
    steps=np.array([positions[0,1]-positions[0,0],positions[1,0]-positions[0,0]])
    unit=centre/np.linalg.norm(centre)
    perp=steps-(steps@unit)[:,None]*unit
    scale=20.*np.degrees(np.arctan2(np.linalg.norm(perp,axis=1),np.linalg.norm(centre)))
    runs=np.concatenate([line_lengths(chart,axis)*scale[axis] for axis in (0,1)])
    # Also keep the stricter 8-bit bright contour separately. Very fine
    # antialiased type can have no samples inside it at all.
    core=(swatch>128).reshape(h,w)
    strict=np.concatenate([line_lengths(core,axis)*scale[axis] for axis in (0,1)])
    return pts[bright],dict(threshold=(high+low)*.5,texels=int(bright.sum()),height_px=(heights*scale[1]).tolist(),
                            run_median_px=float(np.median(runs)),run_p10_px=float(np.percentile(runs,10)),
                            bright128_texels=int(core.sum()),
                            bright128_median_px=float(np.median(strict)) if len(strict) else None,
                            source_px_per_mm=(1./np.linalg.norm(steps,axis=1)).tolist())


def read_frame(path,signature,web):
    from PIL import Image
    if hashlib.sha256(path.read_bytes()).hexdigest()!=signature:
        raise ValueError('Changed frame '+str(path))
    with Image.open(path) as source:
        assert source.size==SIZE,path
        if web:
            assert source.mode=='RGBA' and source.getextrema()[3]==(255,255)
        return np.asarray(source.convert('RGB'))


def response(stack,yy,xx):
    if not len(xx):
        return None
    a,b,c,d,e=(frame[yy,xx].astype('f') for frame in stack)
    return dict(samples=len(xx),day=pair(a,b),night=pair(c,d),dim=pair(c,e))


def pair(dark,on):
    change=(on-dark).max(1)
    # Separate high values in the illuminated region from an unrelated
    # edge highlight already present before actuation.
    rising=(on-dark)>2
    return dict(median=float(np.median(change)),p95=float(np.percentile(change,95)),
                peak=float(change.max()),sum=float(change.sum()),increased=int((change>2).sum()),
                full_scale=int(((on>=255)&rising).any(1).sum()),
                high=int(((on>=250)&rising).any(1).sum()),
                mean_rgb=on.mean(0).tolist())


def sector(name):
    if 'caution_lamp_' in name or 'iff_' in name or 'oxygen_flow' in name:
        return 'deck'
    if 'gear_' in name or 'arresting_' in name or 'direct_gyro' in name:
        return 'gear'
    if 'tacan_' in name or '_fuel_warning_' in name:
        return 'lower'
    return 'main'


def verify_lights(schedule,driver):
    """Verify actual command response independently of colour and projection."""
    def state(key):
        return driver['states'][driver['views'][key]['signature']]
    nodes=Counter(r['control'] for r in driver['coatings'] if r.get('lit'))
    assert len(nodes)==110 and set(nodes.values())=={1}
    for seat,key,pre in [(0,'pilot',''),(1,'wso','rear_')]:
        assert state(key+'_dark')['scope']['reticle']==0
        assert state(key+'_reticle')['scope']['reticle']==1
        for label,target in [('flt_instr','flight'),('eng_instr','engine'),('console','console'),('flood','flood'),
                             ('dc','flood'),('dc_dark','')]:
            for i,levels in enumerate(state(key+'_'+label)['lights']):
                for k,v in levels.items():
                    assert v==int(k==target and i==seat),(key,label,k,v)
        for name in ('off','red','rose','spot','wide','low','press'):
            utility=state(key+'_lens_'+name)['utility']
            assert utility[1-seat]['power']==0
            item=utility[seat]
            assert item['power']=={'off':0,'low':.15}.get(name,1)
            assert item['white']==(name in ('spot','wide','low','press'))
            assert item['flood']==(name in ('rose','wide','low','press'))
        for location in ('l','r','n'):
            duty=state(('aft_pushlights' if seat else 'down_lights')+'_press_'+location)['duty']
            assert [k for k,v in duty.items() if v]==[pre+'gear_down_lamp_'+location],duty
        for row in driver['coatings']:
            if not row.get('lit'):
                continue
            name=row['control']
            local=row['station']==seat
            fire='fire_' in name
            breathing='oxygen_flow' in name
            indexer='aoa_' in name
            for label in ['test','both','dim','inhibit']:
                expected=int((label=='both' and not indexer or label!='both' and (local or fire)) and not breathing)
                if label=='dim' and not fire:
                    expected*=.2
                actual=state(key+'_'+label)['duty'][name]
                assert expected==actual,(key,label,name,actual,expected)
    for key,which,power in [('pilot_arms','sight',0),('pilot_panel','sight',1),('pilot_panel','armament',1),
                            ('mag_card_eng','compass',0),('mag_card_sw','compass',0),('mag_card_night','compass',.72)]:
        assert state(key)['lights'][0][which]==power,(key,which)
    for i,number in enumerate([2.8,5.6,11,22]):
        for side in ['forward','prism']:
            for lighting in ['noon','glint']:
                key=f'camera_{side}_axial_{i}_{lighting}'
                assert state(key)['fNumber']==number,key
    cell,=[r for r in driver['coatings'] if r['role']==-12]
    assert cell['node']=='Pilot_Panels' and not cell['lit'] and not cell['group']
    assert all(v['minAlpha']==255 and v['stats']['calls']==v['observed']['calls'] for v in schedule.values())


def measure(root=HERE,tag='surfaces',unreal=None):
    from instrument_audit import Export
    out=root/'_renders'/'p5bench'/tag
    driver=json.loads((out/'driver.json').read_bytes())
    summary=json.loads((out/'summary.json').read_bytes())
    web=summary['views']
    model=Export((root/'f5f_2seat.glb').read_bytes())
    assert driver['model']==model.hash
    stations={k['control']:k for k in driver['coatings'] if k.get('lit')}
    verify_lights(web,driver)
    addresses={tuple(v):int(k) for k,v in summary['addresses'].items()}
    parts={(p.node,p.material):p for p in model.parts}
    assert set(parts)==set(addresses) and len(parts)==len(model.parts)
    state=driver['states'][driver['views']['read_0_main_0_day']['signature']]
    for part in parts.values():
        node=part.node
        src=model.transforms[node]
        dest=np.array(state['moved'].get(node,driver['datum'][node])).reshape(4,4).T
        part.xyz[:]=1000.*(((part.xyz*.001-src[:3,3])@src[:3,:3])@dest[:3,:3].T+dest[:3,3])
    result=dict(model=model.hash,renderer=summary['renderer'],inputs=hashlib.sha256(
        (out/'driver.json').read_bytes()).hexdigest(),readings={})
    if unreal:
        evidence=json.loads((unreal/'physical.json').read_bytes())
        assert evidence['input_sha256']==result['inputs'] and evidence['sha256']==result['model']
        assert set(evidence['views'])==set(driver['views'])
        assert set(evidence['addresses'])==set(stations)
        ue=evidence['views']
    probes=[]
    readings=[]
    for seat in [0,1]:
        for label in ['main','deck','gear','lower']:
            for lean in [0,1]:
                key=f'read_{seat}_{label}_{lean}_'
                keys=[key+s for s in ('day','active','night','lit','dim')]
                camera=web[keys[0]]['camera']
                eye=np.array(web[keys[0]]['input']['options']['eye'])*1000
                assert all(web[k]['camera']==camera for k in keys)
                assert abs(camera['projection'][5]*400*math.pi/180-20)<.00001
                mask=read_frame(out/(keys[0]+'_opaque.png'),web[keys[0]]['mask'],True)
                stacks={'web':[read_frame(out/(k+'.png'),web[k]['sha256'],True) for k in keys]}
                if unreal:
                    stacks['ue']=[read_frame(unreal/(k+'.png'),ue[k]['sha256'],False) for k in keys]
                for name,item in sorted(stations.items()):
                    if item['station']!=seat or sector(name)!=label:
                        continue
                    link=(item['node'],item['material'])
                    part=parts[link]
                    index=addresses[link]
                    assert part.opaque
                    points=part.xyz[part.faces].mean(1)
                    record=dict(node=part.node,material=part.material,index=index,key=key)
                    if item['role']==-1:
                        points,record['ink']=ink_metrics(part,eye,model.atlases[part.atlas])
                    probes.append(np.stack((np.broadcast_to(eye,points.shape),points),axis=1))
                    readings.append(record)
                    x,y,coverage=shape(project(camera,part.xyz),part.faces)
                    returned=(mask[y,x]==[8*(index%32),8*(index//32),255]).all(2)
                    core=coverage.all(2)
                    sample=core & returned
                    record.update(covered=int(coverage[:,:,0].sum()),interior=int(core.sum()),
                                  visible=int(sample.sum()),any_return=int((returned & coverage.any(2)).sum()))
                    for kind,stack in stacks.items():
                        record[kind]=response(stack,y[sample],x[sample])
                        if 'oxygen_flow' in name and record[kind]:
                            keys=[f'read_{seat}_breath_{lean}_{v}' for v in (0,1)]
                            assert all(web[k]['camera']==camera for k in keys)
                            folder,meta=(out,web) if kind=='web' else (unreal,ue)
                            values=[read_frame(folder/(k+'.png'),meta[k]['sha256'],kind=='web')[
                                y[sample],x[sample]].astype('f') for k in keys]
                            record[kind]['breathing_flood']=pair(*values)
                    result['readings'].setdefault(name,[]).append(record)
                print('Signals',key,len(probes),flush=True)
    assert len(readings)==len(stations)*2
    for record,ids in zip(readings,trace(parts,addresses,probes)):
        first=Counter(int(v) for v in ids)
        visible=first.pop(record['index'],0)
        record['rays']=dict(samples=len(ids),visible=visible,occluders=[
            dict(count=n,part=summary['addresses'].get(str(j),'beyond')) for j,n in first.most_common()])
    dest=out/('signal_both.json' if unreal else 'signal_web.json')
    dest.write_text(json.dumps(result,indent=1)+'\n','utf8')
    for kind in stacks:
        seen=[row for row in readings if row[kind]]
        print(kind,'interior return',len(seen),'of',len(readings))
        assert len(seen)==220
        active=[row for row in seen if 'breathing_flood' not in row[kind]]
        shutters=[row for row in seen if 'breathing_flood' in row[kind]]
        assert (len(active),len(shutters))==(216,4)
        for label in ('day','night','dim'):
            print(label,'95th percentile increases by more than 2 codes',
                  sum(row[kind][label]['p95']>2 for row in seen),'of',len(seen))
            for row in active:
                assert row[kind][label]['p95']>2,(kind,label,row)
                assert not row[kind][label]['full_scale'],(kind,label,row)
        for row in shutters:
            for label in ('day','breathing_flood'):
                print(kind,'mechanical shutter',row['node'],row['key'],label,row[kind][label]['p95'])
                assert row[kind][label]['p95']>2,(kind,label,row)
    return result


if __name__=='__main__':
    sys.dont_write_bytecode=True
    if '--rays' in sys.argv:
        rays()
    else:
        sys.path.insert(0,str(HERE))
        measure(unreal=HERE/'_renders'/'p5bench'/'ue' if '--ue' in sys.argv else None)
