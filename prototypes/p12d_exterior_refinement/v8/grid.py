# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Temporary UV0 chart on active opaque mapped slots, after binding audit."""
import unreal as ue
from ue_materials import Graph


def display(rig,doc,parts):
    g=Graph(False,False)
    g.inputs['UV']=g.node('TextureCoordinate')
    g.assign(g.custom("""
        float2 p=UV*64.;
        float2 w=max(fwidth(p),.0001);
        float2 phase=frac(p);
        float2 lines=1.-smoothstep(0.,.018+w,min(phase,1.-phase));
        float checker=fmod(floor(p.x)+floor(p.y)+2048.,2.);
        float3 paint=lerp(float3(.067,.115,.16),float3(.287,.358,.422),checker);
        float3 u=lerp(paint,float3(.86,.236,.145),lines.x);
        float3 v=lerp(u,float3(.031,.50,.58),lines.y);
        return lerp(v,float3(.175,.228,.276),smoothstep(.38,.96,max(w.x,w.y)));
    """,'UV'),'BASE_COLOR')
    g.assign(g.node('Constant',r=.48),'ROUGHNESS')
    graph=g.compile()
    count={}
    for n in doc['nodes']:
        if 'mesh' not in n:continue
        comp=parts[n['name']]
        for i,p in enumerate(doc['meshes'][n['mesh']]['primitives']):
            m=doc['materials'][p['material']]
            if m.get('alphaMode','OPAQUE')!='OPAQUE':continue
            if 'baseColorTexture' not in m['pbrMetallicRoughness'] and 'normalTexture' not in m:continue
            comp.set_material(i,graph)
            count[m['name']]=count.get(m['name'],0)+1
    rig.data['uv_chart']=count
