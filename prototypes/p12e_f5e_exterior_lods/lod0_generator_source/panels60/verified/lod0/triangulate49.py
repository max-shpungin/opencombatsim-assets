# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Constrained re-triangulation of a narrow band of original v10 skin."""
from pathlib import Path
import mathutils,sys,json
from mathutils.geometry import delaunay_2d_cdt
path=Path(sys.argv[-1])
cases=json.loads(path.read_bytes())
result=[]
for points,edges in cases:
    # Original UV chart, measured in mm in its local tangent plane.
    v,e,f,vi,ei,fi=delaunay_2d_cdt([mathutils.Vector(u) for u in points],edges,[],0,0.00001,True)
    lookup=[x[0] if len(x)==1 else -1 for x in vi]
    print('extra',[(list(p),list(ii)) for p,ii in zip(v,vi) if len(ii)!=1][:8],len(v),len(points))
    assert min(lookup)>=0 and len(v)==len(points),(len(v),len(points),lookup.count(-1))
    result.append([[lookup[k] for k in face] for face in f])
path.with_suffix('.solved').write_text(json.dumps(result))

