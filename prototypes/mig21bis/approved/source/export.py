# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Single root, rigid poses, fixed socket frames and glTF Y-up conversion."""
import numpy as np
from pathlib import Path
import json,struct,hashlib
NOTICE="Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets). Licensed under Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/, provided AS-IS without warranties per Section 5)."
def glb(doc,blob):
    blob+=b'\0'*(-len(blob)%4)
    doc['buffers']=[dict(byteLength=len(blob))]
    h=json.dumps(doc,separators=(',',':')).encode(); h+=b' '*(-len(h)%4)
    return struct.pack('<4sIII4s',b'glTF',2,len(h)+len(blob)+28,len(h),b'JSON')+h+struct.pack('<I4s',len(blob),b'BIN\0')+blob
def append(doc,raw,d):
 d=np.ascontiguousarray(d)
 ty={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4',16:'MAT4'}[d.shape[1] if d.ndim==2 else 1]
 entry=dict(bufferView=len(doc['bufferViews']),componentType={'f':5126,'H':5123,'I':5125,'L':5125,'B':5121}[d.dtype.char],type=ty,count=len(d))
 if ty=='VEC3':entry.update(min=d.min(0).tolist(),max=d.max(0).tolist())
 raw+=bytes(-len(raw)%4)
 doc['bufferViews'].append(dict(buffer=0,byteOffset=len(raw),byteLength=d.nbytes))
 raw+=d.tobytes();doc['accessors'].append(entry)
 return len(doc['accessors'])-1
