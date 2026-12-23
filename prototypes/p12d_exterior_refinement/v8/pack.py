# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble a portable, independent first look. Re-read every archived byte."""
import re
from hashlib import sha256
from urllib.parse import unquote
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
from PIL import Image
from records import *
from reader import HERE,unpack
from contact import FIRST,SETS


def files(base):
    return {p.relative_to(base).as_posix():p for p in sorted(base.rglob('*')) if p.is_file()}


def stream_hash(f):
    h=sha256()
    for block in iter(lambda:f.read(1024*1024),b''):
        h.update(block)
    return h.hexdigest()


def hashes(paths):
    result={}
    for name,p in paths.items():
        with p.open('rb') as f:
            result[name]=stream_hash(f)
    return result


def links(base,docs):
    count=0
    for md in docs:
        src=md.read_text(encoding='utf-8-sig')
        for link in re.findall(r'\]\(([^)]+)\)',src):
            ref,_,anchor=unquote(link).partition('#')
            if ref.startswith(('https://','http://')):continue
            path=(md.parent/ref).resolve() if ref else md.resolve()
            assert path.is_relative_to(base.resolve()) and path.is_file(),(md,link)
            if anchor:
                rows=re.findall(r'^#+ (.+)$',path.read_text(encoding='utf-8-sig'),re.M)
                ids=[re.sub(r'[^\w -]','',r.lower()).replace(' ','-') for r in rows]
                assert anchor in ids,(md,link,ids)
            count+=1
    return count


def verify_png(p,dimensions=None):
    with Image.open(p) as im:
        assert im.format=='PNG',p
        if dimensions:assert im.size==dimensions,p
        im.verify()


def library():
    project=HERE.parents[2]
    refs=project/'reference_docs'
    pack=refs/'visual_refs'/'packs'/'f5e_f2_exterior_stores'/'views'
    cockpit=refs/'visual_refs'/'airframes'/'f5e_tiger_ii'/'cockpit_front_e3'
    items=[]
    for j in (1,3,4,5,6,7,8,10,11,12,13):
        path,=pack.glob(f'{j:02}_*')
        items.append(path)
    for file in ('cockpit_lampcheck_pd','payerne_6147','payerne_6148','payerne_6150'):
        items.append(cockpit/('f5e_swiss_'+file+'.jpg'))
    items.extend(refs/'papers'/('USAF-TO-1F-5E-'+name+'.pdf') for name in ('1-1984','34-1-1-1980'))
    items.append(project/'prototypes'/'p08_f5e_front_main_panel_sight'/'f5e_front_main_panel.glb')
    return dict(base='Project root. Consult the reference library after the first impression.',
                sha256=hashes({p.relative_to(project).as_posix():p for p in items}))


def package():
    target=PUBLIC.with_suffix('.zip')
    ledger=PUBLIC/'manifest.json'
    immutable=target.exists()
    audit=load(OUT/'audit.json')
    data=load(PUBLIC/'cameras.json')
    motion=load(PUBLIC/'movements.json')
    expected={'cameras.json','movements.json','CHAPTERS.md','INDEX.md','references.json'}
    register=PUBLIC/'references.json'
    if immutable:assert load(register)==library()
    else:dump(register,library())
    for f in (HERE/'review').glob('*.md'):
        dest=PUBLIC/f.name
        content=f.read_text(encoding='utf-8-sig').rstrip()+'\n'
        if immutable:assert content==dest.read_text(encoding='utf8')
        else:write(dest,content)
        expected.add(f.name)
    glbs={PARK:audit['parked'],MOVE:audit['motion'],TURN:audit['taxi']['sha256']}
    assert data['source']==audit['sha256'] and motion['source']==glbs[PARK]
    assert data['motion']==glbs[MOVE] and data['engine']==motion['engine']
    license_text=unpack(OUT/'F5E.glb')[0]['asset']['copyright']
    for key,h in glbs.items():
        p=PUBLIC/key
        assert digest(p)==h
        d,b=unpack(p)
        assert d['asset']['copyright']==license_text
        assert all('uri' not in i for i in d['images']+d['buffers'])
        assert not re.search(r'(?i)users[\\/]|ocs-assets[\\/]|reference_docs|file:',json.dumps(d))
        expected.add(key)
    assert {f['file'] for f in motion['films']}=={n+'.mp4' for n in FILMS}
    for film in motion['films']:
        assert film['assembly']==motion['source'] and film['glb']==glbs[film['clip']]
        assert film['clip']==(TURN if film['file']==FILMS[-1]+'.mp4' else MOVE)
        expected.add(film['file'])
    boards={s[0]+'.png' for s in FIRST}
    assert set(data['frames'])=={k for title,keys in SETS for k in keys.split()}
    views={'UE/'+k+'.png' for k in data['frames']}
    paths=files(PUBLIC)
    paths.pop('manifest.json',None)
    assert set(paths)==expected|views|boards,sorted(set(paths)^(expected|views|boards))
    for key,p in paths.items():
        if p.suffix=='.png':
            verify_png(p,(1920,1080) if key in views else None)
        if p.suffix in ('.md','.json'):
            assert not re.search(r'(?i)\bv7\b|v7-review|[a-z]:[\\/]users|file:|DISPOSITION\.md|evidence/0[1-4]|owner[-_ ]',p.read_text(encoding='utf8')),p
    checked=hashes(paths)
    for film in motion['films']:assert checked[film['file']]==film['sha256']
    manifest=dict(subject='F-5E 49 / 527th TFTAS / 1986',version='v8',scope='High-detail exterior, independent review',
                  engine=data['engine'],source=audit['sha256'],still_source=data['source'],film_source=motion['source'],
                  parked=glbs[PARK],motion=glbs[MOVE],
                  turn=glbs[TURN],copyright=license_text,views=len(views),boards=len(boards),
                  sha256=checked,bytes={k:p.stat().st_size for k,p in paths.items()})
    if immutable:assert load(ledger)==manifest
    else:dump(ledger,manifest)
    paths[ledger.name]=ledger
    count=links(PUBLIC,PUBLIC.rglob('*.md'))
    members={PUBLIC.name+'/'+key:p for key,p in paths.items()}
    if not immutable:
        temporary=target.with_suffix('.building')
        with ZipFile(temporary,'w',allowZip64=True) as z:
            for k,p in members.items():
                z.write(p,k,compress_type=ZIP_DEFLATED if p.suffix in ('.md','.json','.glb') else ZIP_STORED)
    else:temporary=target
    with ZipFile(temporary) as z:
        assert sorted(z.namelist())==sorted(members)
        for key,p in members.items():
            assert z.getinfo(key).file_size==p.stat().st_size
            h=checked[p.relative_to(PUBLIC).as_posix()] if p!=ledger else digest(ledger)
            with z.open(key) as f:assert stream_hash(f)==h,key
    if not immutable:temporary.rename(target)
    return dict(source=audit['sha256'],manifest=digest(ledger),archive=hashes({'zip':target})['zip'],
                bytes=target.stat().st_size,entries=len(members),links=count)


if __name__=='__main__':
    print(package())
