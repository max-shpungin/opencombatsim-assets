# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Companion comparison of the archived v7 models and the four inspection files."""
from collections import Counter
import hashlib
import re
import numpy as np
from inventory import collect,array
from reader import unpack
from custody import GLBS
from records import *


def optics(model):
    doc,data=unpack(model)
    result={}
    for k in ('Glazing','Canopy'):
        n=next(n for n in doc['nodes'] if n['name']==k)
        mesh=doc['meshes'][n['mesh']]
        p=next(p for p in mesh['primitives'] if doc['materials'][p['material']]['name']=='OCS_CANOPY_GLASS')
        attr=p['attributes']
        pos=array(doc,data,attr['POSITION']).astype(float)
        u=array(doc,data,attr['TEXCOORD_0']).astype(float)
        tangent=array(doc,data,attr['TANGENT'])
        z=pos[:,2]
        slope,intercept=np.polyfit(z,u[:,1],1)
        residual=max(abs(z*slope+intercept-u[:,1]))
        assert slope>0 and residual<.00001 and 0<=u.min()<=u.max()<=1.
        result[k]=dict(samples=len(pos),v_per_metre_aft=slope,residual=residual,
            bounds=[u.min(0).tolist(),u.max(0).tolist()],
            xyzuvt=hashlib.sha256(np.column_stack((pos,u,tangent)).tobytes()).hexdigest())
    assert result['Canopy']['bounds'][0][1]>result['Glazing']['bounds'][1][1]
    return result


def images(model):
    doc,bin=unpack(model)
    result={}
    for mat in doc['materials']:
        if mat['name'] not in ('Numbers','Transfers','Insignia'): continue
        idx=mat['pbrMetallicRoughness']['baseColorTexture']['index']
        t=doc['textures'][idx]
        im=doc['images'][t['source']]
        view=doc['bufferViews'][im['bufferView']]
        a=view.get('byteOffset',0)
        result[mat['name']]=dict(texture=idx,sampler=t['sampler'],image=t['source'],name=im['name'],
            digest=hashlib.sha256(bin[a:a+view['byteLength']]).hexdigest())
    assert result['Transfers']['digest']==result['Insignia']['digest']!=result['Numbers']['digest']
    assert result['Transfers']['image']==result['Insignia']['image']
    return result


def compare():
    proof=OWNER/'Technical'
    audit=load(proof/'audit.json')
    data=load(V7/'manifest.json')
    for k,glb in [('parked',PARK),('motion',MOVE)]:
        name=glb.replace('-v8.','-v7.')
        assert digest(V7/name)==data['sha256'][name]
        counts=collect(V7/name)
        dump(proof/('v7-'+k+'.json'),counts)
        print(k,counts['totals'])
    source=FREEZE
    original=optics(source/'F5E.glb')
    slots=images(source/'F5E.glb')
    for name in GLBS:
        assert optics(source/name)==original and images(source/name)==slots
    bound=load(proof/'binding.json')
    names={'Numbers':'Numbers','Transfers':'Transfers','Insignia':'Transfers1'}
    for n in ['Markings','WingTransfers_L','WingTransfers_R']:
        for m in bound[n]:
            assert m['textures']['BaseColorTexture']==names[m['name']]
    log=(OUT/audit['engine']['folder']/'detail'/'editor.log').read_text(errors='replace')
    assert '/Textures/Transfers1]' in log
    warnings=Counter(x.split(']')[-1] for x in re.findall(r'^\[.*?\]\[.*?\](.*?): Warning:',log,re.M))
    repeat=OUT/'reproduce'/'F5E.glb'
    assert digest(repeat)==audit['sha256']
    analysis=dict(source=audit['sha256'],airflow=original,transfers=slots,editor=names,
                  warnings=warnings,static_readback_warnings=log.count('Warning: Calling GetSectionFromStaticMesh on '))
    dump(proof/'surface-check.json',analysis)
    print(original,analysis['warnings'])


if __name__=='__main__':compare()
