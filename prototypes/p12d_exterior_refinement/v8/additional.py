# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Supplemental profile registration and moving joint close views in the UE rig."""
from math import atan,degrees,cos,sin,radians
import json


def cameras(add,views,old):
    from cameras import shots
    # The wheel centres in the starboard photo are about 250 pixels apart.
    # Preserve horizontal coverage and centring. Long-lens range is inferred.
    hfov=degrees(2*atan(.5*788*5.156/250/75.))
    for sign,side in [(-1,'port'),(1,'starboard')]:
        for t,state in [(0,'closed'),(2.6,'open')]:
            k=f'profile_{side}_{state}'
            add(k,(0.,-.616,2.02),(sign,.0,.001),hfov,75.,t,1.735,False,'sky')
            views[k]['apron']=True
    for at in [20.25,20.75,21.]:
        lab=f'{round(at*100):04d}'
        for side,s in [('L',-1),('R',1)]:
            add(f'ear_{side}_{lab}',(.243*s,4.965,1.544),(.56*s,.96,.293),
                18,1.5,at,1.84,True,'hangar')
        for k in ('twins','ears','purge','mouth'):
            views[k+'_'+lab]=dict(shots('ports',old)[k+'_high'],t=at)
    for j,t in enumerate((0,22.9,24.4,25.6,26.9,29)):
        a=radians((2.,16.,35.,51.,72.,92.)[j])
        add('aft_orbit_'+str(j),(0.,-5.912,1.766),(sin(a),-cos(a),-.213+.042*j),
            58.,5,t,1.78,True,'sky')
        add('port_orbit_'+str(j),(0.,-5.912,1.766),(-sin(a),-cos(a),-.213+.042*j),
            58.,5,t,1.78,True,'rake')
    for j,t in enumerate((0.,1.2,2.6,4.92,5.)):
        for side,x in [('L',-1),('R',1)]:
            add(f'cockpit_{side}_{j}',(0.,1.999,2.046),(.85*x,-.42,.46),51.,5,t,1.72,False,'sky')
    for s,side in [(-1,'L'),(1,'R')]:
        for j,t in enumerate((0,24.4,29)):
            add(f'seam_wing_{side}_{j}',(1.758*s,-1.791,1.503),(.52*s,-.32,1),
                 48,1.5,t,1.78,True,'rake')
    for j,t in enumerate((6.,6.85,8.5,9.8,11.2)):
        add('warm_'+str(j),(0.,-7.17,1.618),(.31,-1,.157),37,3.,t,1.82,True,'rake')
        add('cool_'+str(j),(0.,-7.17,1.618),(.31,-1,.157),37,3.,t,1.82,True,'hangar')


def inspect_materials(rig,parts):
    ue=rig.ue
    # Check the material instance itself. The texture and material may
    # share a label on import, even when their asset paths differ.
    out={}
    for obj in ('Markings','WingTransfers_L','WingTransfers_R','Airframe','WingBox_L','StationView_E3'):
        if obj not in parts:continue
        c=parts[obj]
        stack=[]
        for i in range(c.get_num_materials()):
            m=c.get_material(i)
            item=dict(slot=i,name=m.get_name(),textures={})
            if isinstance(m,ue.MaterialInstance):
                for param in m.get_editor_property('texture_parameter_values'):
                    v=param.get_editor_property('parameter_value')
                    info=param.get_editor_property('parameter_info')
                    if v:item['textures'][str(info.get_editor_property('name'))]=v.get_name()
            stack.append(item)
        out[obj]=stack
    (rig.out/'binding.json').write_text(json.dumps(out,indent=2))
