# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the actual GLBs and decoded maps. Trace the five mating surfaces
on both sides of the installed model in the belly plan, in millimetres.
Run from the assets repo with python -B, without optimization.
"""
from stage60 import study,old,loads,digest,verifytree,write,sys
from pathlib import Path
code=study/'verified/lod0'
sys.path.insert(0,str(code))
from data49 import Read,np
from belly58 import mm
temp=code/'temp'
evidence=study/'evidence'
runtime='runtime/f5e_exterior_lod0.glb'
movie='F-5E-1986-IHQ-LOD0-Inspection.glb'
pub=study.parent.parent/'exports/F-5E-1986-IHQ-LOD0-bcccc792e9e4-Inspection.glb'
previous='c53466429bb829a2b6d19db86b04bfa417ac5bcef67706bad270af4c98911caf'
current='bcccc792e9e4beb71995d1f67865e1993bc6da77beae174bf28d2688feb85343'
inspection='e4a7e8e2680981f6f9bd6db67d970247a36d936d7c5672e07a649ea06270da32'

from slotcheck51 import ranges
from surface import Surface
from PIL import Image

def skin(rg,hand,maxz=8520):
 r=[]
 for (name,k,mat,ow),data in rg.items():
    if name not in ['Diverter_'+hand,'Duct_'+hand,'Airframe','Fittings','WingBox_'+hand]:continue
    sign=1 if hand=='R' else -1
    p=mm(data['POSITION'].astype(float))
    s=(p[:,:,2].min(1)<maxz)&(p[:,:,2].max(1)>6100.)&((sign*p[:,:,0]).max(1)>0)&((sign*p[:,:,0]).min(1)<1250.)&(p[:,:,1].min(1)<1380)
    if not s.any() or k not in [9,77,78]:continue
    i={'Airframe':0,'Duct':1,'Diverter':2,'Fittings':3,'WingBox':4}[name.split('_')[0]]
    q=p[s].copy();q[:,:,0]*=sign
    x=np.dstack([q,data['TEXCOORD_0'][s].astype(float)*4096,np.ones(q.shape[:2]+(3,))*[i,k,mat]])
    r.append(x[:,::sign])
 return Surface(np.vstack(r))
from scipy.ndimage import map_coordinates
tex={k:np.asarray(Image.open(temp/('decoded/F5E_'+k+'_Color.png')))[:,:,0].astype('f') for k in ('Starboard','Port')}
def center(b,pts,cross,half=3.2):
 # Sample darkness across the riveted seams on the actual mapped surface.
 offset=np.linspace(-half,half,33)
 pp=(pts[:,None,:]+offset[None,:,None]*np.array(cross)).reshape(-1,2)
 r=b.sample(pp)
 val=np.full(len(r),255.)
 for i,k in enumerate(['Port','Starboard']):
    use=np.isclose(r[:,7],i)
    val[use]=map_coordinates(tex[k],(r[use,3:5]-.5).T[::-1],order=1)
 val=val.reshape(len(pts),-1)
 score=np.maximum(0.,155.-val)**2
 dx=(score@offset)/np.maximum(score.sum(1),1e-6)
 return dx,val.min(1)
def measure(a,b):
 # Find the old outer edge on its actual UV chart. Measure sideways
 # displacement relative to its own endpoints, skipping the T-junction.
 z=np.arange(6477.,7199.)
 lo=z*0+616.
 hi=z*0+703.
 for _ in range(17):
    x=.5*(lo+hi)
    q=a.sample(np.c_[x,z])
    assert np.allclose(q[:,5],1.)
    u,v=q[:,3:5].T
    mask=v>np.maximum(3842.2,3875.30-.0882*(u-499.28))
    lo[mask]=x[mask]
    hi[~mask]=x[~mask]
 dx,ink=center(a,np.c_[x,z],[1.,0.],3.8)
 assert ink.max()<146.
 line=x+dx
 offset=abs(line-np.linspace(line[0],line[-1],len(line)))
 valid=np.abs(z-6873.)>15.
 result={'prior':dict(samples=int(valid.sum()),run_mm=[6477,7198],
         max_departure_from_chord_mm=round(float(offset[valid].max()),3))}
 # These are three different, newly laid out edges. Sample the dark
 # groove in the decoded map over each, including across chart changes.
 x=np.arange(295.,834.,1.)
 z=np.arange(6529.,7095.)
 z3=np.arange(7105.,7320.)
 for n,pts,axis in [
    ('cross_joint',np.c_[x,0.*x+7100.],[0.,1.]),
    ('inboard',np.c_[369.30+.139*(6524.5-z),z],[1.,0.]),
    ('light_run',np.c_[643.55-.0292*(z3-7200.),z3],[1.,0.])]:
    step,colour=center(b,pts,axis)
    assert colour.max()<146. and abs(step).max()<.90
    result[n]=dict(samples=len(pts),first=pts[0].tolist(),last=pts[-1].tolist(),
       max_ink_deviation_mm=round(float(abs(step).max()),4),
       p95_mm=round(float(np.percentile(abs(step),95)),4))
 # The root branch must meet the visible longitudinal seam on the
 # rolled edge. Check its endpoints away from the dark crossbar.
 pts=np.array([[823.,7100.],[831.,7100.],[835.,7100.],[844.,7100.],[852.,7100.]])
 tq=b.sample(pts)
 assert np.allclose(tq[:,5],3.) and np.max(abs(tq[:,3]-1390.))<.01
 assert tq[2,4]<2370.<tq[3,4]
 assert max(center(b,pts[:3],[0.,1.])[1])<147
 assert min(center(b,pts[3:],[0.,1.])[1])>147
 return result

def scope():
 assert digest(old/'temp'/runtime)==previous and digest(temp/runtime)==current
 assert digest(temp/movie)==digest(pub)==inspection
 for f in (runtime,'Bound.glb',movie):
    a,b=Read(old/'temp'/f),Read(temp/f)
    assert {k for k in b.d if b.d[k]!=a.d[k]}<=set(['buffers','bufferViews','accessors','images'])
    assert a.d.keys()==b.d.keys() and 'CC BY-SA 4.0' in b.d['asset']['copyright']
    for c in b.d.get('animations',[]):
        for s in c['samplers']:
            for att in ('input','output'):assert np.array_equal(a.arr(s[att]),b.arr(s[att]))
    for i,j in zip(a.d['images'],b.d['images']):
        assert i==j
        if 'uri' in i:
            assert digest(old/'temp/runtime'/i['uri'])==digest(temp/'runtime'/j['uri'])
        else:
            assert a.bytes(i['bufferView'])==b.bytes(j['bufferView'])==(temp/'decoded'/(j['name']+'.png')).read_bytes()
 assert len(b.d['animations'])==3 and len(b.d['images'])==20
 oldr,newr=[dict(ranges(Read(q/runtime))) for q in [old/'temp',temp]]
 assert oldr.keys()==newr.keys() and len(newr)==1122
 changes={}
 for k,aa in oldr.items():
    bb=newr[k]
    assert aa.keys()==bb.keys()
    for attr,data in aa.items():
        if np.array_equal(data,bb[attr]):continue
        assert k[0] in ['Duct_L','Duct_R','Diverter_L','Diverter_R','Fittings'] and k[1:]==(77,1,381)
        assert attr in ['TANGENT','TEXCOORD_0']
        mask=(data!=bb[attr]).any((1,2))
        # Attribute seams split a vertex fan. Check the exact corners,
        # including changed tangents on the adjoining triangles.
        corners=(data!=bb[attr]).any(2)
        change=(aa['TEXCOORD_0']!=bb['TEXCOORD_0']).any(2)
        positions=aa['POSITION']
        assert set(map(tuple,positions[corners]))<=set(map(tuple,positions[change]))
        p=mm(positions.astype(float))[corners]
        assert p[:,1].max()<1241 and p[:,2].min()>6296. and p[:,2].max()<7201.
        changes.setdefault(k[0],{})[attr]=int(mask.sum())
 assert len(changes)==5
 return dict(changed_faces=changes,traces={h:measure(skin(oldr,h),skin(newr,h)) for h in 'LR'})

def captures():
 results={}
 def read(folder,source,n):
    base=study/folder/'detail'
    rec=loads(base/'run.json')
    assert rec['engine'].startswith('5.9.0-61469031') and len(rec['frames'])==n
    assert rec['source']==digest(source/runtime) and rec['sha256']==digest(source/'Bound.glb')
    assert rec['playback']==digest(source/movie)
    assert rec['aircraft_only'] and rec['scene_result'] and not rec['stock']['missing']
    assert not rec['assembly']['errors'] and len(rec['stock']['textures'])==20
    for k,props in rec['frames'].items():
        with Image.open(base/(k+'.png'))as im:
            assert list(im.size)==props['size']
            im.verify()
    results[folder]=dict(frames=n,assembly=rec['assembly']['tests'],hash=rec['source'])
    return rec
 for a,b,num in [('uec9352eb3a9','ue3981d5bb2d',8),('ue390554fde4','ue68c2763f1b',51)]:
    p,q=read(a,old/'temp',num),read(b,temp,num)
    assert p['frames']==q['frames'] and p['groups']==q['groups']
    for k in ('markers','joints','native_slots','original_positions_cm'):assert p['assembly'][k]==q['assembly'][k]
    if num==8:
        differences={}
        for frame in p['frames']:
            aa,bb=[np.asarray(Image.open(study/t/'detail'/(frame+'.png')),dtype='i2') for t in [a,b]]
            e=abs(aa-bb)
            assert e.max()<=4 and e.mean()<.0001
            differences[frame]=int((e.max(axis=2)>0).sum())
        results['neutral_differing_pixels']=differences
 orig=loads(study.parent/'metal59/ue705b3df767/detail/run.json')
 common=orig['frames'].keys()&q['frames'].keys()
 assert len(common)==19 and all(orig['frames'][k]==q['frames'][k]for k in common)
 results['original_matched']=len(common)
 return results

def test():
 assert sys.flags.optimize==0
 record=loads(evidence/'repeat.json')
 verifytree(code,record)
 assert list(map(len,record.values()))==[162,368,40,24]
 lock=loads(evidence/'review-lock.json')['files']
 assert len(lock)==111
 for key,h in lock.items():assert digest(study/key)==h,key
 proof=loads(temp/'export-check.json')
 assert proof['identities']['model']==current and proof['identities']['inspection']==inspection
 assert proof['interfaces']==loads(old/'temp/export-check.json')['interfaces']
 assert len(proof['auxiliary'])==16 and proof['maps']['levels']==251
 m=loads(temp/'motion-check.json')
 assert m['sha256']==current and not any(row['contacts']for row in m['tests'].values())
 assert m['total_pairs']==2273567 and m['group_states']==19825
 sdk=loads(temp/'sdk.json')
 assert sdk['copyright_ok'] and len(sdk['warnings'])==1 and 'headroom' in sdk['warnings'][0]
 return dict(source=current,standalone=inspection,bytes=pub.stat().st_size,**scope(),engine=captures(),
             verified=proof['summary'],motion=m,warnings=sdk['warnings'])
if __name__=='__main__':
 result=test()
 path=evidence/'checks.json'
 snap=study/'verified/snapshot.json'
 if sys.argv[1:]==['--record']:
    assert not path.exists() and not snap.exists()
    write(path,result)
    print(result['changed_faces'],result['traces'])
 else:
    assert not sys.argv[1:] and result==loads(path)
    for key,h in loads(snap)['files'].items():assert digest(study/key)==h,key
    print('Verified',len(loads(snap)['files']),digest(snap))
 print('OK',current,inspection)
