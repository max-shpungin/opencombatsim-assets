# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Trace selected UE highlight pixels back to surfaces in the animated glTF."""
import math
import sys
import numpy as np
from PIL import Image
from inventory import array
from records import OUT,OWNER,PARK,MOVE,dump,digest,load,folder
from reader import unpack,Clip
from cinema import camera_path
from plates import Sheet,FOIL,ACCENT,PAPER,WARM


def parts(doc,data,pose,names):
    nodes=doc['nodes']
    parent={i:n for n,o in enumerate(nodes) for i in o.get('children',[])}
    for j,n in enumerate(nodes):
        if 'mesh' not in n or n['name'] not in names:continue
        for p in doc['meshes'][n['mesh']]['primitives']:
            vs=array(doc,data,p['attributes']['POSITION']).astype(float)
            k=j
            while k is not None:
                node=nodes[k]
                assert 'matrix' not in node
                q=pose.get((node['name'],'rotation'),node.get('rotation',[0,0,0,1]))
                tr=pose.get((node['name'],'translation'),node.get('translation',[0,0,0]))
                vs*=node.get('scale',[1,1,1])
                delta=np.cross(q[:3],vs)*2.
                vs+=delta*q[3]+np.cross(q[:3],delta)+tr
                k=parent.get(k)
            vs=vs[:,[0,2,1]]*[1.,-1.,1.]
            tri=array(doc,data,p['indices']).reshape(-1,3)
            yield n['name'],doc['materials'][p['material']]['name'],vs[tri].transpose(1,0,2)


def closest(geometry,view,xy):
    eye=np.array(view['eye_rfu_mm'])*.001
    forward=np.array(view['aim_rfu_m'])-eye
    forward/=np.linalg.norm(forward)
    right=np.cross(forward,[0.,0.,1.])
    right/=np.linalg.norm(right)
    up=np.cross(right,forward)
    f=960./math.tan(math.radians(view['hfov']*.5))
    result={}
    for name,mat,(a,b,c) in geometry:
        e,h,w=b-a,c-a,eye-a
        normal=np.cross(e,h)
        d=np.einsum('ij,ij->i',normal,w)
        u,v=np.cross(w,h),np.cross(e,w)
        for x,y in xy:
            r=forward*f+right*(x-959.5)-up*(y-539.5)
            r/=np.linalg.norm(r)
            m,s,t=[-np.einsum('ij,j->i',g,r) for g in (normal,u,v)]
            hits=(d>0)&(m>0)&(s>=0)&(t>=0)&(s+t<=m)
            for i in np.flatnonzero(hits):
                distance=float(d[i]/m[i])
                if (x,y) in result and result[x,y]['distance_m']<=distance:continue
                result[x,y]=dict(pixel=[x,y],node=name,material=mat,index_in_primitive=int(i),
                    distance_m=distance,rfu_mm=((eye+r*distance)*1000).tolist(),
                    face_rfu=(normal[i]/np.linalg.norm(normal[i])).tolist())
    assert len(result)==len(xy)
    return [result[k] for k in xy]


def review(film,still):
    doc,data=unpack(OUT/PARK)
    clip=Clip(OUT/MOVE)
    src=folder(film)
    master=load(src/'run.json')
    assert master['sha256']==digest(OUT/PARK) and master['motion']==digest(OUT/MOVE)
    record=dict(aircraft=master['sha256'],motion=master['motion'],film=film,still=still,
        method='Nearest front facing triangle at the original pixel centre among the named meshes. '
               'Uses the glTF positions, actual sampled pose and the registered perspective camera. '
               'No ray offsets or antialiasing. Pixels and raw frame indices start at zero. '
               'This identifies supporting geometry. It does not calculate reflected radiance.',rows=[])
    plan=[
        ('Port upper surface','surface',593,(480,102),['WingBox_L','Airframe'],
            [(704,241),(704,242),(704,243),(721,243),(722,243)]),
        ('Starboard leading radius','surface',422,(302,566),['WingBox_R','Duct_R','Airframe'],
            [(x,730) for x in range(573,598)]),
        ('Port inlet shoulder','joint_L_1',None,(173,500),['Airframe','Duct_L','WingBox_L'],
            [(430,y) for y in range(614,817,3)]),
        ('Hook and cheek','details',1398,(1094,526),['Hook_arm','Fittings_Hook','Airframe'],
            [(1350,647),(1350,678),(1350,694)])]
    w,h=512,288
    sheet=Sheet(72+3*w+28,194+len(plan)*(h+60),'Surface details in motion','LOCAL SURFACE CHECK','UE SOURCE    /    NATIVE CROPS',WARM)
    for row,(title,key,i,(x,y),names,xy) in enumerate(plan):
        if i is None:
            v=load(folder(still)/'run.json')['frames'][key]
            t=v['t']
            path=folder(still)/(key+'.png')
            assert digest(path)==digest(OWNER/'After'/path.name)
        else:
            cut=next(c for c in load(src/key/'index.json')['cuts'] if c['offset']<=i<c['offset']+c['count'])
            j=i-cut['offset']
            v=master['frames'][cut['key']]
            t=cut['start']+j*cut['speed']/30.
            if key=='surface':
                v=camera_path(cut['view'],j/(cut['count']-1))
                t=v['t']
            path=src/key/f'f{i:05d}.png'
        hits=closest(parts(doc,data,clip.pose(t),names),v,xy)
        before=OWNER/'Before'/path.name if i is None else path.with_name(f'f{i-1:05d}.png')
        images=(path,before,path)
        with Image.open(path) as im:
            assert im.size==(1920,1080)
            rgb=im.convert('RGB')
            for u in hits:u['rgb']=list(rgb.getpixel(tuple(u['pixel'])))
        record['rows'].append(dict(view=key,frame=i,time_s=t,sha256=digest(path),previous=digest(before),
            meshes=names,crop=[x,y,x+w,y+h],samples=hits))
        for col,p in enumerate(images):
            left=36+col*(w+14)
            top=126+row*(h+60)
            with Image.open(p) as im:
                rgb=im.convert('RGB')
                tile=rgb.crop((x,y,x+w,y+h)) if col else rgb.resize((w,h),Image.Resampling.LANCZOS)
            sheet.im.paste(tile,(left,top))
            sheet.p.rectangle((left,top+h,left+w-1,top+h+45),FOIL)
            text=title if not col else (['','V7','V8'][col] if i is None else f'Raw frame {i+col-2}')
            sheet.text(left+12,top+h+22,text,18,PAPER,True)
            sheet.text(left+w-12,top+h+22,key if not col else f'{x}, {y}    /    1:1',17,ACCENT,False,'rm')
    a,b,c,d=[x['samples'] for x in record['rows']]
    assert all(abs(a[j]['rfu_mm'][0]+905.)<.001 and a[j]['material']=='Equipment' for j in (1,3,4))
    assert a[0]['material']==a[2]['material']=='Wing'
    assert all(x['node']=='WingBox_R' for x in b)
    assert all(x['node'] in ('Airframe','Duct_L') for x in c)
    assert all(x['node']=='Hook_arm' for x in d)
    root=OWNER/'Fixed'
    sheet.save(root/'Edges.png')
    dump(root/'edges.json',record)
    print('Registered sight lines',len(a),len(b),len(c),len(d))


if __name__=='__main__':
    review(*sys.argv[1:])
