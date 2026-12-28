# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the cabin legends from the pilot and close-up positions in the UE rig."""
from pathlib import Path
import sys
from collections import Counter
import json

from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
import rays


if __name__=='__main__':
    rays.check()
    path=rays.OUT/'geometry.json'
    geom=json.loads(path.read_bytes())
    _,solid,owners,*_=rays.scene((HERE/'f5f_2seat.glb').read_bytes())
    result={}
    for word,points in json.loads((rays.OUT/'legends.json').read_bytes()).items():
        row=result[word]=dict(samples=len(points),blocked={})
        rear=word.startswith('Rear_')
        poses=[('eye',(0,-1430,130)),('monitor',(0,-1430,180)),('detail',(194,-1050,-5))] if rear else [
            ('eye',(0,0,0)),('monitor',(0,0,18)),('detail',(51,358,-264) if word.startswith('MAN') else (259,380,-193))]
        if word=='ALL PYLONS':
            poses=[('eye',(0,0,0)),('monitor',(0,0,18)),
                   ('lower',(-102,86,-235)),('centre',(140,180,-204))]
        for label,pos in poses:
            eye=Vector(pos)
            loss=Counter()
            for q in points:
                ray=Vector(q)-eye
                _,_,idx,_=solid.ray_cast(eye,ray.normalized(),ray.length-.05)
                if idx is not None:
                    loss[owners[idx]]+=1
            row['blocked'][label]=loss
    geom['cabin_ink']=result
    print('Cabin lettering',result)
    path.write_text(json.dumps(geom,indent=2))
