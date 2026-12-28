# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only image provenance investigation. No approval or exemption mechanism.
The production finisher remains authoritative. Retain each positive with both
hashes and the affected source paths, including repeated capture names.
"""
import hashlib, json, re, sys, base64, io, os, tomllib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.dont_write_bytecode=True
task=Path(__file__).resolve().parents[1]
repo=task.parents[1]
main=repo.parent/'ocs-assets'
sys.path.insert(0,str(main/'tools/proto'))
import finish_task as gate
from PIL import Image
refs=repo/'reference_docs/visual_refs'
sha=lambda b:hashlib.sha256(b).hexdigest()
def refrow(p):
    raw=p.read_bytes()
    with Image.open(io.BytesIO(raw)) as image:
        dh,std=gate.compute_dhash_and_luma_std(image)
    return (p.relative_to(refs).as_posix(),sha(raw),dh,std)
def init(refdata):
    global exact,probes
    exact={s:i for i,s,_,_ in refdata if s}
    probes=[(int(dh,16),i,s,dh) for i,s,dh,std in refdata if dh and gate._is_informative_dhash(dh,std)]
def inspect(args):
    digest,key,blob=args
    raw=blob if blob is not None else (repo/key).read_bytes()
    assert sha(raw)==digest
    if digest in exact:return (digest,dict(kind='verbatim',reference=exact[digest]))
    if b'OCS_REF_COMPARISON_SHEET' in raw:return (digest,dict(kind='sheet'))
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if str(image.info.get('OCS_REF_COMPARISON_SHEET',''))=='1':return (digest,dict(kind='sheet'))
            for tag,sub in [('full',image),*gate._iter_contact_sheet_subregions(image)]:
                dh,std=gate.compute_dhash_and_luma_std(sub)
                if not gate._is_informative_dhash(dh,std):continue
                sig=int(dh,16)
                for code,ref,refsha,refdh in probes:
                    dist=(sig^code).bit_count()
                    if dist<=3 or (tag=='full' and dist<=4):
                        return digest,dict(kind='similarity',region=tag,reference=ref,reference_sha256=refsha,
                            region_dhash=dh,reference_dhash=refdh,distance=dist)
    except Exception as e:
        return digest,dict(kind='decode',reason=str(e))
    return digest,None
def run():
    spec=next(x for x in tomllib.loads((repo/'queue.toml').read_text())['tasks'] if x['id']=='f5f-cockpit-hero-refinement')
    assert not spec.get('owner_study')
    for pack in spec['ref_packs']:
        ok,why,_=gate.verify_pack_on_disk(repo,pack)
        assert ok,why
    m=json.loads((refs/'MANIFEST.json').read_bytes())
    records=[(x.get('source_id') or x.get('local_rel_path'),x.get('sha256'),
              x.get('dhash_hex') if x.get('source_kind')=='photo' else None,float(x.get('luma_std',0.))) for x in m['sources']+m['pack_views']]
    study=sorted(p for p in (refs/'owner_study').rglob('*') if p.is_file() and p.suffix.lower() in gate.IMAGE_EXTS)
    print('Local study images',len(study),flush=True)
    with ProcessPoolExecutor(max_workers=4) as pool:records.extend(pool.map(refrow,study,chunksize=4))
    print('Study complete',len(records),flush=True)
    committed,working=gate.collect_touched_paths(repo,gate.main_ref(repo))
    paths=set(committed+working)
    paths.update(p.relative_to(repo).as_posix() for p in task.rglob('*') if p.is_file())
    labels=defaultdict(list)
    jobs={}
    def add(key,raw,embedded=False):
        digest=sha(raw)
        labels[digest].append(key)
        jobs.setdefault(digest,(digest,key,raw if embedded else None))
    for rel in sorted(paths):
        f=repo/rel
        if '_renders' in f.parts or not f.is_file():continue
        low=rel.lower()
        if low.endswith(gate.LOOSE_IMAGE_EXTS):add(rel,f.read_bytes())
        elif low.endswith('.glb'):
            for name,raw in gate._extract_glb_embedded_images(f):add(rel+'#'+name.split('#',1)[1],raw,True)
        elif low.endswith(('.html','.htm')):
            for i,z in enumerate(re.finditer(r'data:image/[A-Za-z0-9.+-]+;base64,([A-Za-z0-9+/=]+)',f.read_text(encoding='utf8',errors='ignore'))):
                add(rel+'#data_uri[%d]'%i,base64.b64decode(z.group(1)),True)
    print('Unique images',len(jobs),'all paths',sum(map(len,labels.values())),flush=True)
    def priority(t):
        p=t[1]
        if 'blade.png' in p or 'p4_bench_shoulder0.png' in p:return 0
        if 'p4controls' in p or 'evidence/control/' in p or '#' in p:return 1
        return 2
    results=[]
    with ProcessPoolExecutor(max_workers=8,initializer=init,initargs=(records,)) as pool:
        for i,(digest,result) in enumerate(pool.map(inspect,sorted(jobs.values(),key=priority),chunksize=4)):
            if i and i%500==0:print(i,'of',len(jobs),flush=True)
            if result:
                results.append(dict(sha256=digest,files=labels[digest],**result))
                print(digest[:12],labels[digest][0],len(labels[digest]),result['kind'],result.get('reference',''),flush=True)
    report=dict(candidate=sha((task/'f5f_2seat.glb').read_bytes()),tool=sha(Path(gate.__file__).read_bytes()),ref_count=len(records),
                unique=len(jobs),paths=sum(map(len,labels.values())),signals=results)
    out=task/'evidence/p4controls/reference_diagnostic.json'
    out.write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print('signals',len(results),sum(len(row['files']) for row in results))
if __name__=='__main__':run()
