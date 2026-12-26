# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Decode the two published KTX2 chains independently of the import materials.
Reconstruct BC footprints from the input pixels. Track which deltas disappear
in compression and where a block re-fit changes neighbouring texels.
"""
from data49 import *
from bc49 import decode,smaller,Image
import io
from collections import defaultdict
from scipy.ndimage import label,find_objects
def box(mask):
    yy=np.flatnonzero(mask.any(1));xx=np.flatnonzero(mask.any(0))
    if not len(xx):return None
    return [int(xx[0]),int(yy[0]),int(xx[-1])+1,int(yy[-1])+1]
def unpack(o,k):
    tex,=[f for f in o.d['images'] if f['name']==k]
    return Image.open(io.BytesIO(o.bytes(tex['bufferView'])))
def shrink(a,f):
    return a.reshape(a.shape[0]//f,f,a.shape[1]//f,f).any((1,3))
def blocks(m):return shrink(m,4) if m.shape[0]>=4 else np.array([[m.any()]])
def sha(raw):return hashlib.sha256(raw).hexdigest()
def clumps(mask,step):
    z,n=label(shrink(mask,step),structure=np.ones((3,3)))
    ans=[]
    for i,(y,x) in enumerate(find_objects(z)):
        q=mask[y.start*step:y.stop*step,x.start*step:x.stop*step]
        cover=(z[y,x]==(i+1)).repeat(step,0).repeat(step,1)&q
        ans.append([int(cover.sum()),*(np.array(box(cover))+[x.start*step,y.start*step]*2).tolist()])
    assert sum(a[0] for a in ans)==mask.sum()
    return sorted(ans,reverse=True)
def readlevel(z,i,k,dim):
    pos,n,b=struct.unpack_from('<3Q',z,80+i*24)
    assert pos%16==0 and n==b==max(dim,4)**2
    blob=z[pos:pos+n]
    return blob,np.asarray(decode(blob,dim,k))
def compare(name,original,targets,subjects,files,decodes,out):
    record=[]
    key=name[:-5]
    size=0
    for idx in range(2):
        h=targets[idx][name]
        assert h['ktx2']==sha(files[idx])
        assert subjects[idx].name in ('temp','review-ed0a8a648e65-1cf2379d4c')
        record.append(h)
    first,second=record
    k=first['kind']
    assert second['kind']==k and first['mode']==second['mode']
    header=struct.unpack_from('<9I',files[0],12)
    assert header==struct.unpack_from('<9I',files[1],12)
    fmt,unit,w,h,depth,layers,faces,n,s=header
    assert fmt==dict(C=146,M=145,N=141)[k] and (unit,w,depth,layers,faces,n,s)==(1,h,0,0,1,w.bit_length(),0)
    assert len(files[0])==len(files[1])
    assert all(b[:12]==bytes.fromhex('ab4b5458203230bb0d0a1a0a') for b in files)
    raw=[Image.open(f/(key+'.png')) for f in original]
    info=dict(file=name,format=fmt,bytes=len(files[0]),width=w,levels=n,original=first['ktx2'],
              revision=second['ktx2'],identical=(files[0]==files[1]),mips=[])
    prev=None;packed={}
    for i in range(n):
        dim=w>>i
        chunks,imgs=zip(*(readlevel(f,i,k,dim) for f in files))
        assert all(sha(v)==rec['levels'][i]['bc'] for v,rec in zip(chunks,record))
        assert all(sha(v.tobytes())==rec['levels'][i]['raw'] for v,rec in zip(raw,record))
        if i==0:
            for a,b in zip(imgs,decodes):
                p=unpack(b,key)
                assert np.array_equal(np.array(Image.fromarray(a).convert(p.mode)),np.array(p))
        old,new=[np.array(m) for m in raw]
        actual=(old!=new).any(2)
        if prev is not None:assert not (actual&~shrink(prev,2)).any()
        support=blocks(actual)
        prev=actual
        bc=(np.frombuffer(chunks[0],'V16')!=np.frombuffer(chunks[1],'V16')).reshape(support.shape)
        px=(imgs[0]!=imgs[1]).any(2)
        assert not np.any(bc&~support)
        assert not np.any(blocks(px)&~bc)
        stats=dict(level=i,width=dim,raw=int(actual.sum()),changed_blocks=int(bc.sum()),decoded=int(px.sum()),
                   block_neighbours=int((px&~actual).sum()),off_footprint=0,box_exclusive=box(px),
                   sha256=[sha(a.tobytes()) for a in imgs])
        if i==0:
            assert info['identical']==(not actual.any())
            sheet=key.split('_')[1]
            if sheet in ('Port','Starboard'):assert not px[:1312,:2816].any()
            if not info['identical']:
                Image.fromarray(np.uint8(255)*px).save(out/(key+'.png'))
                stats['clusters_count_and_bounds']=clumps(px,48 if w%48==0 else 32)
                np.savez_compressed(out/(key+'-base.npz'),raw=np.packbits(actual,axis=1),bc=np.packbits(bc,axis=1))
                active=px
            else:active=None
        assert not info['identical'] or not px.any()
        if not info['identical']:
            packed['level_'+str(i)]=np.packbits(px,axis=1)
        info['mips'].append(stats)
        if i+1<n:raw=[smaller(v,k) for v in raw]
    if packed:np.savez_compressed(out/(key+'-levels.npz'),**packed)
    print(name,info['identical'],info['mips'][0]['decoded'],'neighbours',info['mips'][0]['block_neighbours'],flush=True)
    return info,active
def main(tag):
    subs=[control,scratch]
    # Accept a previous reconstruction only on a complete KTX2 hash match.
    raw=[work/'material'/q for q in ('control',tag)]
    meta=[{t['file']:t for t in load(f/'source.json')} for f in raw]
    out=scratch/'masks'
    out.mkdir(exist_ok=True)
    bindings=[Read(f/'Bound.glb') for f in subs]
    items={};masks={}
    for name in sorted(meta[0]):
        files=[(f/'runtime/maps'/name).read_bytes() for f in subs]
        rec,mask=compare(name,raw,meta,subs,files,bindings,out)
        items[name]=rec
        if mask is not None:
            g=name.split('_')[1]
            if g in masks:masks[g]|=mask
            else:masks[g]=mask
    assert len(items)==20 and sum(v['levels'] for v in items.values())==251
    assert sum(v['identical'] for v in items.values())==5
    group={}
    for k,m in masks.items():
        group[k]=dict(pixels=int(m.sum()),clusters=clumps(m,32))
        Image.fromarray(np.uint8(255)*m).save(out/(k+'.png'))
    dump(scratch/'decoded-delta.json',dict(original=digest(control/'runtime/f5e_exterior_lod0.glb'),
         revision=digest(scratch/'runtime/f5e_exterior_lod0.glb'),chains=items,regions=group))
if __name__=='__main__':main(sys.argv[1])
