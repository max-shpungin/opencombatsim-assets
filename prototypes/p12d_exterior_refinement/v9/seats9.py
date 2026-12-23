# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Identify permanently seated joints in the parked export by intersected materials."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths9 import *
from fit import Assembly
import bpy
from collections import Counter
root=work(sys.argv[-1])
a=Assembly(root/NEW[0])
def material(n,i):
    ob=bpy.data.objects[n]
    return ob.data.materials[ob.data.loop_triangles[i].material_index].name
out={}
for n,k in [('Mirror_L','Canopy'),('Mirror_R','Canopy'),('StandbyCompass','Fittings')]:
    pairs=a.tree(n).overlap(a.tree(k))
    out[n]=dict(Counter(material(n,i)+' / '+material(k,j) for i,j in pairs))
print(out)
dump(root/'joints.json',out)
