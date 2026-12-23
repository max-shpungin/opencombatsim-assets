# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Decode the actual exported glTF sampler data, independently of the rig."""
from mathutils import Matrix, Quaternion, Vector
from reader import Clip, MOVE, OUT, digest


class Replay:
    def __init__(self,a,select=None,path=OUT/MOVE):
        self.clip=Clip(path)
        self.hash=digest(path)
        self.rest={name:a.rest[name].decompose() for name,field in self.clip.channels
                   if (select is None or name in select)}
        if select is not None:
            self.clip.channels={k:v for k,v in self.clip.channels.items() if k[0] in select}

    def sample(self,t):
        rows=self.clip.pose(t)
        p={}
        for name,(loc,q,sc) in self.rest.items():
            if (name,'translation') in rows:
                x,z,ny=rows[name,'translation']
                loc=Vector((x,-ny,z))
            if (name,'rotation') in rows:
                x,z,ny,w=rows[name,'rotation']
                q=Quaternion((w,x,-ny,z)).normalized()
            if (name,'scale') in rows:
                x,z,y=rows[name,'scale']
                sc=Vector((x,y,z))
            if (name,'weights') in rows:p['Weight_'+name]=rows[name,'weights'][0]
            p[name]=Matrix.LocRotScale(loc,q,sc)
        return p
