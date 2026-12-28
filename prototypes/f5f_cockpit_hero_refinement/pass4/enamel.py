# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 4. Regenerate enamel on all four independent heel lands, preserving the formed rims."""
from pathlib import Path
from hashlib import sha256
import io,json,struct,sys
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import tread
stage=root/'_renders/pass2'
dest=root/'evidence/p4satin'
def sha(data):return sha256(data).hexdigest()
def read(p):return json.loads(p.read_bytes())
def unpack(raw):
    n=int.from_bytes(raw[12:16],'little')
    return json.loads(raw[20:20+n]),raw[28+n:]
def payload(doc,bin,i):
    v=doc['bufferViews'][i]
    return bin[v['byteOffset']:v['byteOffset']+v['byteLength']]
def check_charts(doc,bin):
    def arr(i):
        a=doc['accessors'][i]
        assert not a.get('byteOffset')
        return np.frombuffer(payload(doc,bin,a['bufferView']),{5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]).reshape(a['count'],-1)
    use=[]
    for node in doc['nodes']:
        if 'mesh' not in node:continue
        for p in doc['meshes'][node['mesh']]['primitives']:
            if doc['materials'][p['material']]['name']!='F2_Finishes':continue
            t=arr(p['attributes']['TEXCOORD_0'])*2048
            f=arr(p['indices']).reshape(-1,3)
            pts=t[f]
            for k in range(4):
                x=1230+k*230
                ids=((pts.max(1)>[x-94,700])&(pts.min(1)<[x+94,1860])).all(1)
                if not ids.any():continue
                assert ids.sum()==8 and node['name']==('Pilot_Panels','Instructor_Panels')[k//2]
                use.append(k)
    assert sorted(use)==[0,1,2,3]

def enamel(x,y,k):
    # Same common pressing as the surrounding floor. No scratches, primer,
    # rubber print, bare metal or pitting. A small change in gloss follows
    # the length of the tread. The pressure never changes the paint colour.
    color,orm,normal=tread.finish_pan(x,y,3)
    # Remove the common, quantised paint-noise spot that repeats on each land.
    # Stop short of the rolled edge, clearance pressing and adjacent lamp cells.
    # Fade continuously into the original outer enamel rather than cutting
    # the shared colour field at the material boundary. Stochastic rounding
    # keeps the one-code transition from forming isolated plateaus.
    rng=np.random.default_rng(9086+k)
    weight=tread.smooth((29-abs(x))/15)*tread.smooth((y+111)/22)*tread.smooth((191-y)/31)
    grain=rng.random(x.shape)
    color=np.floor(color+(np.array([89,97,104])-color)*weight[...,None]+grain[...,None]).astype('uint8')
    centre,length,shift,gloss=((5,92,27,17),(-4,98,6,15),(-2,86,-11,12),(3,90,22,11))[k]
    sweep=x-centre-(.035 if k%2==0 else -.03)*(y-shift)
    contact=tread.bell(sweep/19)*tread.bell((y-shift)/length)
    fade=tread.smooth((28-abs(x))/9)*tread.smooth((168-abs(y))/43)
    orm[:,:,1]-=np.rint(gloss*contact*fade).astype('uint8')
    return color,orm,normal

def build():
    old=(stage/'heelwidth.glb').read_bytes()
    previous=read(root/'evidence/p4fix/change.json')
    assert sha(old)==previous['candidate_sha256']=='348f774cd3f30710b8a70bf96d3d3d3a15d194646fdb4bd61976a2e3a4a7b81b'
    assert previous['source_sha256']==read(root/'pass3_approval.json')['candidate_sha256']
    doc,bin=unpack(old)
    check_charts(doc,bin)
    views=doc['bufferViews']
    layers=[29,28,30]
    slots=[doc['images'][i]['bufferView'] for i in layers]
    maps=[np.array(Image.open(io.BytesIO(payload(doc,bin,i)))) for i in slots]
    row,col=np.indices((1236,220))
    x,y=(col+.5-110)/3,(618-row-.5)/3
    mask=(abs(x)<31.25)&(abs(y)<193)
    counts=[]
    for k in range(4):
        m=1230+230*k
        before=tread.finish_pan(x,y,3,k)
        after=enamel(x,y,k)
        for layer,atlas,a,b in zip(layers,maps,before,after):
            chart=atlas[662:1898,m-110:m+110]
            assert np.array_equal(chart[mask],a[mask])
            changed=(a!=b).any(axis=2)
            assert not np.any(changed&~mask)
            if layer==28:assert np.array_equal(a[:,:,0],b[:,:,0])
            chart[changed]=b[changed]
            counts.append([k,layer,int(changed.sum())])
    # Replace only these three embedded images. Keep every other stream
    # byte-identical, including tangents, UVs and all animation data.
    data=bytearray(bin)
    for i,atlas in sorted(zip(slots,maps),reverse=True):
        stream=io.BytesIO()
        Image.fromarray(atlas).save(stream,'PNG',compress_level=9)
        raw=stream.getvalue()
        view=views[i]
        start=view['byteOffset']
        end=start+(view['byteLength']+3)//4*4
        block=raw+bytes(-len(raw)%4)
        data[start:end]=block
        view['byteLength']=len(raw)
        for w in views:
            if w['byteOffset']>=end:w['byteOffset']+=len(block)-(end-start)
    doc['buffers'][0]['byteLength']=len(data)
    header=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    header+=b' '*(-len(header)%4)
    raw=struct.pack('<4sIII4s',b'glTF',2,len(header)+len(data)+28,len(header),b'JSON')+header+struct.pack('<I4s',len(data),b'BIN\0')+data
    initial,_=unpack(old)
    final,actual=unpack(raw)
    for i in range(len(views)):
        if i in slots:
            assert np.array_equal(np.array(Image.open(io.BytesIO(payload(final,actual,i)))),maps[slots.index(i)])
        else: assert payload(initial,bin,i)==payload(final,actual,i)
    for key in ('buffers','bufferViews'):initial.pop(key);final.pop(key)
    assert initial==final and len(raw)<=20*1024**2
    target=stage/'clean.glb'
    if target.exists() and target.read_bytes()!=raw:
        assert sha(target.read_bytes()) in {read(root/('evidence/'+name+'/change.json'))['candidate_sha256'] for name in ('p4clean','p4enamel')}
    target.write_bytes(raw)
    dest.mkdir(exist_ok=True)
    info=dict(source_sha256=previous['source_sha256'],input_sha256=sha(old),candidate_sha256=sha(raw),
              model_bytes=len(raw),modified_images=layers,unchanged_buffer_views=len(views)-3,
              changed_texels_plate_image_count=counts)
    (dest/'change.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
    m=(stage/'heelwidth_manifest.toml').read_text().replace('heel plate UV correction','heel plate enamel').replace('heelwidth.glb','clean.glb').replace('pass4/heelguard.py','pass4/enamel.py')
    (stage/'clean_manifest.toml').write_bytes(m.encode())
    print(info)

if __name__=='__main__':build()
