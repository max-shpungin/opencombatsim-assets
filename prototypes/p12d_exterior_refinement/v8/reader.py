# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Common sampling of exported glTF channels for UE and offline checks."""
import bisect
import hashlib
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
OLD = HERE.parent/'closure'/'_renders'
V7 = OLD/'F5E-Director-v7'
PARK = 'F-5E-1986-Whole-Aircraft-v8.glb'
MOVE = 'F-5E-1986-Exterior-Motion-v8.glb'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unpack(path):
    data = path.read_bytes()
    ident, version, length, size, tag = struct.unpack_from('<4sIII4s',data)
    assert (ident,version,length,tag)==(b'glTF',2,len(data),b'JSON')
    return json.loads(data[20:20+size]),data[28+size:]


def save(doc,blob,path):
    doc['buffers'][0]['byteLength']=len(blob)
    raw=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    raw+=b' '*(-len(raw)%4)
    pad=bytes(-len(blob)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(raw)+len(blob)+len(pad),len(raw),b'JSON')
                     +raw+struct.pack('<I4s',len(blob)+len(pad),b'BIN\0')+blob+pad)


def interpolate(times,rows,t,quat):
    i=bisect.bisect_right(times,t)
    if not i or i==len(times):
        return rows[0 if not i else -1]
    a,b=rows[i-1],rows[i]
    f=(t-times[i-1])/(times[i]-times[i-1])
    if f==0 or a==b:
        return a
    if not quat:
        return tuple(l*(1-f)+r*f for l,r in zip(a,b))
    cos=sum(l*r for l,r in zip(a,b))
    if cos<0:
        b=tuple(-x for x in b)
    if abs(cos)>.99999:
        q=tuple(l*(1-f)+r*f for l,r in zip(a,b))
        n=math.hypot(*q)
        return tuple(x/n for x in q)
    theta=math.acos(abs(cos))
    x,y=math.sin(theta*(1-f))/math.sin(theta),math.sin(theta*f)/math.sin(theta)
    return tuple(l*x+r*y for l,r in zip(a,b))


class Clip:
    def __init__(self,path):
        doc,blob=unpack(path)
        self.channels={}
        self.end=0
        def rows(i,n):
            a=doc['accessors'][i]
            v=doc['bufferViews'][a['bufferView']]
            assert a['componentType']==5126 and 'byteStride' not in v
            off=v.get('byteOffset',0)+a.get('byteOffset',0)
            return tuple(struct.iter_unpack('<'+'f'*n,blob[off:off+v['byteLength']]))
        clip,=doc['animations']
        for c in clip['channels']:
            s=clip['samplers'][c['sampler']]
            assert s.get('interpolation','LINEAR')=='LINEAR'
            i=c['target']['node']
            name=doc['nodes'][i]['name']
            field=c['target']['path']
            times=[v[0] for v in rows(s['input'],1)]
            width=4 if field=='rotation' else 3
            if field=='weights':
                width=doc['accessors'][s['output']]['count']//len(times)
            values=rows(s['output'],width)
            assert len(times)==len(values) and all(x<y for x,y in zip(times,times[1:]))
            self.channels[name,field]=times,values
            self.end=max(times[-1],self.end)

    def pose(self,t):
        return {key:interpolate(times,rows,t,key[1]=='rotation')
                for key,(times,rows) in self.channels.items()}
