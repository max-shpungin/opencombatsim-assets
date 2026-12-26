# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Metric underside development. See methods/solve53.py for the pinned fit."""
from data49 import here,load,np
table=load(here/'lower-develop.json')
cuff=load(here/'cuff-develop.json')
def develop(hand,full,fixed=False):
    original=full*4096.
    page=original.copy()
    used=np.zeros(original.shape[:2],bool)
    for a,b,delta in (cuff if fixed else table)[hand]:
        select=np.max(np.abs(original-[a,b]),axis=2)<1.e-6
        assert select.any() and not used[select].any(),(hand,a,b,delta)
        page[select,0]+=delta
        used|=select
    # Winding stays fixed on the entire leaf.
    def area(v):return np.linalg.det(v[:,1:]-v[:,:1])
    assert (area(page)*area(original)>0).all()
    return page/4096.
def mark(x,y):
    for u,v,d in table['marks']:
        if abs(x-u)+abs(y-v)<1.e-5:return x+d
    return x
