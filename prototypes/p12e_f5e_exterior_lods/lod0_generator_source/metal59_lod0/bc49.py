# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Write native BC mip chains and decode them independently for the editor and the inspection GLB."""
from data49 import *
from PIL import Image
import ctypes as ct, ispc_texcomp as bc
import io
from functools import lru_cache
@lru_cache(None)
def ktx():
    directory=Path(os.environ.get('KTX_BIN','C:/Program Files/Blender Foundation/Blender 5.3/blender.shared'))
    with os.add_dll_directory(str(directory)):
        lib=ct.CDLL(str(directory/'ktx.dll'))
    lib.ktxTexture_GetData.restype=ct.c_void_p
    lib.ktxTexture_GetDataSize.restype=ct.c_size_t
    return lib
def encode(im,k):
    w=max(im.width,4)
    if w!=im.width:im=im.resize((w,w),Image.Resampling.NEAREST)
    if k=='N':
        a=np.ascontiguousarray(np.asarray(im)[:,:,:2])
        return bc.compress_blocks_bc5(bc.RGBASurface(a.tobytes(),w,w,w*2))
    profile=bc.BC7EncSettings.from_profile('alpha_basic' if im.mode=='RGBA' else 'basic')
    return bc.compress_blocks_bc7(bc.RGBASurface(im.convert('RGBA').tobytes(),w,w),profile)
def decode(blocks,w,k):
    n=max(w,4)
    if k=='N':
        pixels=np.array(Image.frombytes('RGB',(n,n),blocks,'bcn',(5,'BC5')))
        for y in range(0,n,256):
            a=pixels[y:y+256]
            xy=a[:,:,:2].astype('f')/127.5-1
            a[:,:,2]=np.rint(127.5*(1+np.sqrt(np.maximum(0,1-(xy*xy).sum(2)))))
        im=Image.fromarray(pixels)
    else: im=Image.frombytes('RGBA',(n,n),blocks,'bcn',(7,'BC7'))
    return im.crop((0,0,w,w)) if n!=w else im
def smaller(im,k):
    size=(im.width//2,)*2
    if k=='C':
        values=np.arange(256)/255
        lut=np.where(values<=.04045,values/12.92,((values+.055)/1.055)**2.4).astype('f')
        def avg(a):return np.asarray(Image.fromarray(a).resize(size,Image.Resampling.BOX))
        chans=[]
        alpha=np.asarray(im.getchannel('A')).astype('f')/255 if im.mode=='RGBA' else None
        for ch in im.split()[:3]:
            linear=lut[np.asarray(ch)]
            if alpha is not None:
                a=avg(alpha)
                x=np.where(a>.01,avg(linear*alpha)/np.maximum(.0001,a),avg(linear))
            else:x=avg(linear)
            chans.append(Image.fromarray(np.rint(255*np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)).astype('B')))
        if alpha is not None:chans.append(Image.fromarray(np.rint(a*255).astype('B')))
        return Image.merge(im.mode,chans)
    base=im.resize(size,Image.Resampling.BOX)
    if k=='N':
        base=Image.fromarray(np.rint(127.5+127.5*normalize(np.asarray(base).astype('f')-127.5)).astype('B'))
    return base
def verify(path,k,mode,ref=None):
    data=path.read_bytes()
    f,unit,w,h,depth,layers,faces,count,sc=struct.unpack_from('<9I',data,12)
    assert data[:12]==b'\xabKTX 20\xbb\r\n\x1a\n' and f=={'C':146,'N':141,'M':145}[k] and (w,depth,layers,faces,sc)==(h,0,0,1,0)
    assert count==w.bit_length()
    sizes=[]
    for i in range(count):
        off,size,uncompressed=struct.unpack_from('<3Q',data,80+i*24)
        assert size==uncompressed==max(4,w>>i)**2 and off%16==0
        packed=data[off:off+size]
        assert len(packed)==size and (ref is None or packed==ref[i])
        decoded=decode(packed,w>>i,k)
        if i==0:top=decoded.convert(mode)
        sizes.append(size)
    return top,dict(file=path.name,sha256=digest(path),vkFormat=f,width=w,mip_bytes=sizes,disk=len(data),gpu=sum(sizes),pixels=hashlib.sha256(top.tobytes()).hexdigest())
def compress(im,k,path):
    lib=ktx()
    w=im.width
    assert w==im.height and w&(w-1)==0
    levels=[]; cur=im
    while True:
        levels.append(encode(cur,k))
        if cur.width==1:break
        cur=smaller(cur,k)
    info=struct.pack('<IIQ7I2B6x',0,dict(C=146,N=141,M=145)[k],0,w,w,1,2,len(levels),1,1,0,0)
    obj=ct.c_void_p()
    assert lib.ktxTexture2_Create(info,1,ct.byref(obj))==0
    try:
        buf=b''.join(reversed(levels))
        assert lib.ktxTexture_GetDataSize(obj)==len(buf)
        ct.memmove(lib.ktxTexture_GetData(obj),buf,len(buf))
        assert lib.ktxTexture2_WriteToNamedFile(obj,str(path).encode())==0
    finally:lib.ktxTexture2_Destroy(obj)
    top,meta=verify(path,k,im.mode,levels)
    meta['rms']=np.sqrt(np.mean((np.asarray(top).astype('f')-np.asarray(im))**2,axis=(0,1),dtype='d')).round(4).tolist()
    return top,meta
def image(ob,i):
    return Image.open(io.BytesIO(ob.bytes(ob.d['images'][i]['bufferView'])))
def png(im):
    out=io.BytesIO()
    im.save(out,format='PNG',compress_level=2)
    return out.getvalue()
