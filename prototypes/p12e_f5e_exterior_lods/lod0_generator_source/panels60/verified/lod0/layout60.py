# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Develop the lower skins of the installed F-5E. Distances are in millimetres.
Continue the existing rivet rows through the fitted returns. Preserve the
lamp and its rear skin joint, the intake lip and all 20 texture maps.
"""
from data49 import np
from belly58 import mm
FRAME=7100.
SPLICE=7200.

def register(name,t):
    x,y,d=np.moveaxis(mm(t),2,0)
    x=abs(x)
    uv=t[:,:,6:8]*4096.
    u,v=np.moveaxis(uv,2,0)
    duct=name.startswith('Duct')
    web=name.startswith('Diverter')
    if duct:
        assert u.max()<1180.1
        sheet=(v.max(1)>3660.)&(d.max(1)>6443.)
    elif web:
        shell=(u.max(1)<2500.)&(u.min(1)>1570.)&(v.max(1)>2950.)&(v.min(1)<3300.)
        inner=shell&(x.min(1)<382.)&(d.max(1)>6400.)
        sheet=shell&~inner&(d.max(1)>6443.)
    else:
        assert name=='Fittings' and len(t)==132
        inner=x.max(1)<500.
        assert inner.sum()==44
        root=~inner&(d.max(1)>FRAME)&(d.min(1)<FRAME)
        assert root.sum()==4
        # Reverse the riveted T across the rolled joint. Its crossbar
        # follows the existing root line and its stem ends inboard.
        u[root]=1390.-.56*(d[root]-FRAME)
        v[root]=4740.-v[root]
    if duct or web:
        # One continuous painted sheet up to the lip. The extra length at
        # the outer roll keeps the fastener spacing even on the radius.
        radius=.53*np.maximum(0.,y-1112.)*np.clip((x-620.)/70.,0.,1.)
        width=x-643.55+.0292*(d-SPLICE)+radius
        # The sheet narrows on the forward plain portion of the chart.
        # Keep a single transform on both sides of every shared edge.
        plain=np.minimum(d-6910.,0.)
        u[sheet]=1390.+.56*width[sheet]+.08*plain[sheet]
        v[sheet]=2370.-.56*(d[sheet]-FRAME)+.30*plain[sheet]
        assert u[sheet].min()>1100. and u[sheet].max()<1620.
        assert v[sheet].min()>2300. and v[sheet].max()<2640.
        assert not np.any(sheet&(d.min(1)<6910.)&(d.max(1)>FRAME))
    if not duct:
        # The earlier forebody seam meets the curved flange here. Keep
        # one straight taper in bottom view, with clearance for the first
        # complete head on both sides of the overlap.
        offset=x-(369.30+(6524.5-d)*.139)
        u[inner]=1030.+.59*(d[inner]-6650.)-.18*np.minimum(0.,d[inner]-6585.)
        v[inner]=2370.+1.01*offset[inner]
        # The engraved corner on the donor chart is slightly skewed.
        # Undo its slope in UV space, leaving the transverse edge on FRAME.
        corner=inner&(d.max(1)>7075.)
        u[corner]=499.28+.857*(FRAME-d[corner])
        v[corner]=3875.30-.0882*(u[corner]-499.28)+.86*offset[corner]
    assert np.isfinite(uv).all() and uv.min()>0. and uv.max()<4096.
    t[:,:,6:8]=uv/4096.
