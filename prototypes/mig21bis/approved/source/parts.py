# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
from pathlib import Path
import json,sys,hashlib,struct
import numpy as np
from native import read,sha,unit
from export import glb,NOTICE,append
ROOT = Path(__file__).resolve().parent.parent
INPUTS = ROOT / 'source' / 'inputs'
D = ROOT / '_renders' / 'rebuild'
W = D / '_renders' / 'scratch'
V = np.array
origin = V([0.,7000.,1550.])

def streams(key):
    """Pack editable mesh attributes using their authored order and layout."""
    spec = json.loads((INPUTS / (key + '.json')).read_bytes())
    doc = spec['layout']
    data = bytearray(doc['buffers'][0]['byteLength'])
    with np.load(INPUTS / (key + '.npz'), allow_pickle=False) as arrays:
        for name, view in zip(spec['streams'],doc['bufferViews'],strict=True):
            raw = arrays[name].tobytes()
            assert len(raw) == view['byteLength'], name
            start = view.get('byteOffset', 0)
            data[start:start + len(raw)] = raw
    return glb(doc,data)

def reduction(level):
    prefix = INPUTS / f'reduction{level}'
    spec = json.loads(prefix.with_suffix('.json').read_bytes())
    fields = ('position','triangles','normal','uv')
    with np.load(prefix.with_suffix('.npz'), allow_pickle=False) as arrays:
        return {(node, mat): tuple(arrays[f'{node}_{mat}_{key}'] for key in fields)
                for node, mat in spec['parts']}

def store(n, x):
    (D / (n+'.json')).write_text(json.dumps(x,indent=1,default=lambda v:v.tolist()),
                                encoding='utf8', newline='\r\n')

def unpack(f):
 raw=f if isinstance(f,bytes) else f.read_bytes()
 n=struct.unpack_from('<I',raw,12)[0]
 doc=json.loads(raw[20:20+n]);blob=bytearray(raw[28+n:])
 assert doc['asset']['copyright']==NOTICE
 def array(i):
  a=doc['accessors'][i]
  v=doc['bufferViews'][a['bufferView']]
  return np.frombuffer(blob,{5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],count=a['count']*{'VEC3':3,'VEC2':2,'VEC4':4,'SCALAR':1}[a['type']],offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a['count'],-1)
 return doc,blob,array
