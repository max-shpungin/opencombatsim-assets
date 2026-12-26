# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Temporary UE diagnostic for the rescue area. Identical LOD0 geometry,
timing and normals. Remove only the rescue paint, preserving ejection signs.
"""
from build49 import *
import shutil

def unprinted():
    out=scratch/'no-legend'
    (out/'runtime').mkdir(exist_ok=True,parents=True)
    src=Read(runtime)
    d,b=deepcopy(src.d),bytearray(src.b)
    check();ktx()
    doc=Read(bound)
    def clean(t):
        i,(g,k)=t
        if g in ('Port','Starboard') and k in ('C','M'):
            im=make(Read(),g,k,None,bare=True)
        elif g=='Markings':
            im=ink(Read())
            im.paste((0,0,0,0),(0,852,2048,2048))
        else:
            return bytes(doc.bytes(doc.d['images'][i]['bufferView']))
        bare,meta=compress(im,k,out/(key(g,k)+'.ktx2'))
        return png(bare)
    with ThreadPoolExecutor(4) as pool:
        for i,raw in enumerate(pool.map(clean,enumerate(textures))):
            im=d['images'][i]
            del im['uri']
            im.update(bufferView=view(d,b,raw),mimeType='image/png')
    outpath=out/bound.name
    save(d,b,outpath)
    assert Read(outpath).b[:len(src.b)]==src.b
    assert all(d[k]==src.d[k] for k in ('nodes','meshes','materials','skins','textures','accessors'))
    shutil.copyfile(runtime,out/'runtime'/runtime.name)
    shutil.copyfile(review,out/review.name)
    dump(out/'identities.json',{f.name:digest(f) for f in (runtime,review,outpath)})
    print('Unprinted inspection only',digest(outpath))
if __name__=='__main__':unprinted()

