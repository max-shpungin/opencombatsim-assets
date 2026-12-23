# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read UVs and surface names at inspection pixels using the parked export."""
from paths10 import *
from inventory import array
import numpy as np

def trace(tag,job,requests):
    d,b=unpack(work(tag)/NEW[0])
    views=load(OUT/('ue'+job)/'detail/run.json')['frames']
    pages=[]
    for node in d['nodes']:
        n=node['name']
        if n not in ('Duct_L','Duct_R','Airframe','WingBox_L','WingBox_R','VerticalFin'):continue
        for p in d['meshes'][node['mesh']]['primitives']:
            t=array(d,b,p['indices']).reshape(-1,3)
            q=p['attributes']
            tr=array(d,b,q['POSITION'])[t]+np.asarray(node.get('translation',[0.,0.,0.]))
            tri=tr[:,:,[0,2,1]]*[1,-1,1]
            uv=array(d,b,q['TEXCOORD_0'])[t]*4096
            pages.append((n,d['materials'][p['material']]['name'],tri,uv))
    for name,locs in requests.items():
        view=views[name]
        eye=np.asarray(view['eye_rfu_mm'])/1000
        direction=np.array(view['aim_rfu_m'])-eye
        direction/=np.linalg.norm(direction)
        right=np.cross(direction,[0,0,1.])
        right/=np.linalg.norm(right)
        up=np.cross(right,direction)
        print(name)
        for x,y in locs:
            v=direction+np.tan(np.deg2rad(view['hfov']*.5))*((x-960)*right+(540-y)*up)/960
            hits=[]
            for n,m,t,uv in pages:
                a,b,c=t.transpose((1,0,2))
                p,q,r=b-a,c-a,eye-a
                h=np.cross(v,q)
                det=(h*p).sum(1)
                h2=np.cross(r,p)
                u=(r*h).sum(1)/(det+1e-30)
                w=(v*h2).sum(1)/(det+1e-30)
                z=(q*h2).sum(1)/(det+1e-30)
                for i in np.where((det>1.e-9)&(u>=0)&(w>=0)&(u+w<=1)&(z>0))[0]:
                    out=np.array([1-u[i]-w[i],u[i],w[i]])@uv[i]
                    hits.append((round(float(z[i]),4),n,m,out.round().astype(int).tolist()))
            print(x,y,sorted(hits)[:2])

if __name__=='__main__':
    trace('masterA','f711232f1',{'gearclose':[(1180,219),(1050,144),(1122,189)],
         'bottom_L':[(575,790),(532,768),(481,788),(398,713),(527,649)],
         'aft_R':[(1730,452),(1609,439),(1662,347),(1578,474)]})
