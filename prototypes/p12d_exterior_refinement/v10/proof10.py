# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Independent face binding, mapped differential and print-mask checks."""
from paths10 import *
from inventory import array
from PIL import Image
from io import BytesIO
import numpy as np

def image(d,b,n):
    i=next(x for x in d['images'] if x['name']==n)
    v=d['bufferViews'][i['bufferView']]
    offset=v.get('byteOffset',0)
    return Image.open(BytesIO(b[offset:offset+v['byteLength']]))
def main(root):
    d,b=unpack(root/NEW[0])
    src,prior=unpack(PUBLIC/OLD[0])
    result={'park':digest(root/NEW[0]),'alpha_pixels_changed':{},'normal_checks':{},
            'pages':{},'samplers':d['samplers']}
    for n in ('Numbers','Transfers'):
        delta=int((np.asarray(image(d,b,n))[:,:,3]!=np.asarray(image(src,prior,n))[:,:,3]).sum())
        assert delta==0
        result['alpha_pixels_changed'][n]=delta
    for name,px,py,ux,uy,title in [
           ('WingNormal',2025,751,2025,751,'port upper'),
           ('WingNormal',2025,751,1028,2311,'starboard upper'),
           ('Low_WingNormal',2025,751,882,3521,'lower'),
           ('Normal',3125,2084,3125,2084,'aft'),
           ('RH_Normal',3125,2084,3125,2084,'aft right'),
           ('Normal',1380,3190,1380,3190,'fin')]:
        def stats(im,x,y):
            out=[]
            for j in range(4):
                patch=np.array(im.crop((x-10,y-10,x+11,y+11)),float)
                delta=np.max(abs(patch[:,:,:2]-128),2)
                out.append([int(np.count_nonzero(delta>2)),int(delta.max())])
                if j<3:
                    im=im.resize((im.width//2,im.height//2),Image.Resampling.BOX)
                    x,y=x//2,y//2
            return out
        a=stats(image(src,prior,name.split('_')[-1]),ux,uy)
        c=stats(image(d,b,name),px,py)
        print(title,a[0],c[0],flush=True)
        result['normal_checks'][title]=dict(previous=[ux,uy],current=[px,py],v9=a,v10=c)
    data={}
    for node in d['nodes']:
        if 'mesh' not in node:continue
        for p in d['meshes'][node['mesh']]['primitives']:
            mat=d['materials'][p['material']]
            name=mat['name']
            if name not in ('Wing','Starboard walk','Lower planes','Weathered alloy','Starboard alloy'):continue
            q=p['attributes']
            tri=array(d,b,p['indices']).reshape(-1,3)
            pos=array(d,b,q['POSITION']).astype(float)[tri]
            uv=array(d,b,q['TEXCOORD_0']).astype(float)[tri]*4096
            e=pos[:,1:]-pos[:,:1]
            tex=uv[:,1:]-uv[:,:1]
            w=np.linalg.norm(np.cross(e[:,0],e[:,1]),axis=1)/2
            sv=np.linalg.svd(np.linalg.solve(tex,e),compute_uv=False)
            data.setdefault(name,[]).append(np.column_stack((w,1/sv[:,0],1/sv[:,1],sv[:,0]/sv[:,1])))
            row=result['pages'].setdefault(name,{})
            row.setdefault('triangles',{})[node['name']]=len(tri)
            pb=mat['pbrMetallicRoughness']
            row['maps']=[d['images'][d['textures'][t['index']]['source']]['name']
                 for t in (pb['baseColorTexture'],pb['metallicRoughnessTexture'],mat['normalTexture'])]
    for page,items in data.items():
        a=np.concatenate(items)
        for j,key in enumerate(('sparse_px_m','dense_px_m','aspect'),start=1):
            s=a[a[:,j].argsort()]
            w=s[:,0].cumsum()
            result['pages'][page][key]=np.interp([.05,.5,.95],w/w[-1],s[:,j]).round(3).tolist()
    for n in ('WingBox_L','WingBox_R'):
        assert result['pages']['Lower planes']['triangles'][n]>0
    assert result['pages']['Starboard walk']['maps']==['RH_WingColor','RH_WingORM','WingNormal']
    dump(root/'surface.json',result)
if __name__=='__main__':main(work(sys.argv[1]))
