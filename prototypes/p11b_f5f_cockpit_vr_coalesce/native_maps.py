# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build and read back native, external BC mip chains for B02, separate from editor PNGs."""
import ctypes as C
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
from pack import HERE, TARGET, Input, srgb

sys.path.insert(0,str(HERE.parents[1]/'tools/proto'))
from ue5_env import resolve_ue5_root


class Surface(C.Structure):
    _fields_ = [('data', C.c_void_p), ('width', C.c_int), ('height', C.c_int), ('stride', C.c_int)]


def mipmaps(image, fmt):
    current = np.asarray(image)
    while True:
        yield current
        h,w = current.shape[:2]
        if h*w == 1:
            break
        # Filter albedo/emission in linear light. Preserve glTF +Y.
        a = current.astype('f')/255
        if fmt == 146:
            a = np.where(a < .04045,a/12.92,((a+.055)/1.055)**2.4)
        if fmt == 141:
            a = 2*a-1
        a = a.reshape(max(1,h//2),min(h,2),max(1,w//2),min(w,2),3).mean(axis=(1,3))
        if fmt == 141:
            a = .5+.5*a/np.maximum(1e-6,np.linalg.norm(a,axis=2,keepdims=True))
        current = srgb(a) if fmt == 146 else np.rint(np.clip(a,0,1)*255).astype('uint8')


def compress(codec, pixels, fmt):
    h,w = pixels.shape[:2]
    a = np.pad(pixels, ((0,-h%4),(0,-w%4),(0,0)),mode='edge')
    if fmt == 141:
        a = np.ascontiguousarray(a[:,:,:2])
    else:
        a = np.pad(a,((0,0),(0,0),(0,1)), constant_values=255)
    surface = Surface(a.ctypes.data,a.shape[1],a.shape[0],a.strides[0])
    buf = C.create_string_buffer(surface.width*surface.height)
    if fmt == 141:
        codec.CompressBlocksBC5(C.byref(surface),buf)
    else:
        profile = C.create_string_buffer(128)
        codec.GetProfile_basic(profile)
        codec.CompressBlocksBC7(C.byref(surface),buf,profile)
    return buf.raw


def check(code):
    if code:
        raise ValueError('libktx error '+str(code))


def write(lib, codec, image, fmt, path):
    w,h = image.size
    levels = max(w,h).bit_length()
    info = struct.pack('<IIQ7I2B6x',0,fmt,0,w,h,1,2,levels,1,1,0,0)
    tex = C.c_void_p()
    check(lib.ktxTexture2_Create(info,1,C.byref(tex)))
    chains = []
    try:
        data = lib.ktxTexture_GetData(tex)
        size = lib.ktxTexture_GetDataSize(tex)
        for i, pixels in enumerate(mipmaps(image,fmt)):
            payload = compress(codec,pixels,fmt)
            offset = C.c_size_t()
            check(lib.ktxTexture2_GetImageOffset(tex,i,0,0,C.byref(offset)))
            assert offset.value+len(payload) <= size
            C.memmove(data+offset.value,payload,len(payload))
            chains.append(payload)
        assert sum(map(len,chains)) == size and len(chains) == levels
        check(lib.ktxTexture2_WriteToNamedFile(tex,str(path).encode()))
    finally:
        lib.ktxTexture2_Destroy(tex)
    raw = path.read_bytes()
    assert raw[:12] == b'\xabKTX 20\xbb\r\n\x1a\n'
    assert struct.unpack_from('<9I',raw,12)==(fmt,1,w,h,0,0,1,levels,0)
    for i,payload in enumerate(chains):
        offset,length,actual = struct.unpack_from('<QQQ',raw,80+24*i)
        assert length==actual==len(payload) and raw[offset:offset+length]==payload
    decoded = Image.frombytes('RGB' if fmt==141 else 'RGBA',(w,h),chains[0],'bcn',5 if fmt==141 else 7)
    n = 2 if fmt==141 else 3
    source = np.asarray(image).astype('i2')[:,:,:n]
    check_rgb = np.asarray(decoded)[:,:,:n]
    mae = np.abs(check_rgb-source).mean(axis=(0,1))
    return dict(file=path.name,sha256=sha256(raw).hexdigest(),vkFormat=fmt,dimensions=[w,h],
                levels=levels,bytes=len(raw),mip_bytes=size,base_mae_8bit=mae.round(4).tolist())


def build():
    engine = Path(resolve_ue5_root()['ue5_root'])/'Engine'
    codec = C.CDLL(str(engine/'Binaries/ThirdParty/Intel/ISPCTexComp/Win64-Release/ispc_texcomp.dll'))
    directory = Path(os.environ.get('KTX_BIN','C:/Program Files/Blender Foundation/Blender 5.3/blender.shared'))
    with os.add_dll_directory(str(directory)):
        lib = C.CDLL(str(directory/'ktx.dll'))
    lib.ktxTexture_GetData.restype = C.c_void_p
    lib.ktxTexture_GetDataSize.restype = C.c_size_t
    src = Input(TARGET)
    out = HERE/'_renders/native'
    out.mkdir(parents=True,exist_ok=True)
    role = {}
    for mat in src.doc['materials']:
        for block,key,fmt in [(mat,'normalTexture',141),(mat,'emissiveTexture',146),
                             (mat['pbrMetallicRoughness'],'baseColorTexture',146),
                             (mat['pbrMetallicRoughness'],'metallicRoughnessTexture',145)]:
            if key in block:
                i = block[key]['index']
                assert role.setdefault(i,fmt)==fmt
    entries = []
    for i,img in enumerate(src.doc['images']):
        print(i,img['name'],flush=True)
        entry = write(lib,codec,src.chart(i),role[i],out/(img['name']+'.ktx2'))
        entry.update(image=i,png_sha256=sha256(src.view(img['bufferView'])).hexdigest())
        entries.append(entry)
    distinct = {e['sha256']:e for e in entries}
    report = dict(glb=src.hash,files=entries,unique=len(distinct),file_bytes=sum(e['bytes'] for e in entries),
                  unique_mip_bytes=sum(e['mip_bytes'] for e in distinct.values()))
    (HERE/'native_maps.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    build()
