# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Sections of the actual exported fixed arch, forward lining and shoulder."""
from sections50 import *
from surface import Surface

def inspect_part(s):
    # Intersect cut faces at every millimetre along the short bent carrier.
    fixed=Stations(surface(s,'Fittings')[0]*1000,1)
    plate=Stations(surface(s,'StandbyCompass')[0]*1000,1)
    cuts=np.arange(2096.5,2181.)
    hits=np.array([len(intersections(fixed(y),plate(y))) for y in cuts])
    # Take the facing side of the inner tub. Test from the actual glass
    # boundary 0.05, 0.5, 1, 2 and 3 mm aft at quarter-mm spacing.
    pane=Stations(surface(s,'Glazing',[21])[0]*1000,0)
    xx=np.arange(-410.,410.,.25)+.125
    points=np.array([[x,pane(x)[:,:,1].min()]for x in xx])
    under=Surface(surface(s,'PressureBay')[0]*1000,(0,2),1)
    strips=[]
    for d in (.05,.5,1.,2.,3.):
        y=under.sample(points+[0,d])[:,1]
        strips.append(dict(aft_mm=d,samples=len(y),misses=int(sum(~np.isfinite(y))),min_mm=np.nanmin(y),max_mm=np.nanmax(y)))
    out=dict(arch=dict(cuts=len(cuts),contact=int(sum(hits>0)),min_hits=int(hits.min())),lining=strips)
    # On a common vertical plane parallel to the centreline, extract the highest
    # exterior at 583 mm off centre. This avoids comparing photographs
    # with different pitch, perspective and camera height.
    for side,sign,m in [('L',-1,9),('R',1,77)]:
        body=np.vstack([surface(s,'Duct_'+side,[77])[0],surface(s,'Airframe',[m])[0]])*1000
        b=Stations(body)
        off=sign*583.
        d=np.arange(6250.,9000.1,25.)
        y=np.array([max(at(b(t),off)) for t in d])
        out[side]=dict(offset_mm=off,roof_mm=np.c_[d,y].round(4).tolist(),rise_to_7200_mm=y[38]-y[0],rise_to_8600_mm=y[94]-y[0])
    return out

if __name__=='__main__':
    data={'parent':digest(previous),'revision':digest(runtime)}
    for key,f in [('before',previous),('after',runtime)]:
        rec=data[key]=inspect_part(triangles(Read(f)))
        print(key,rec['arch'],[x['misses'] for x in rec['lining']],[round(rec[h]['rise_to_7200_mm'],3) for h in 'LR'])
    dump(scratch/'backing-check.json',data)
    a=data['after']
    assert a['arch']['contact']==85
    assert all(t['misses']==0 and t['min_mm']>1940. for t in a['lining'])
    for h in 'LR':
        assert 85.<a[h]['rise_to_7200_mm']<108. and 230.<data['before'][h]['rise_to_7200_mm']
        assert a[h]['rise_to_8600_mm']>190.
