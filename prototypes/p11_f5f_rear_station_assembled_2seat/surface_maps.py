"""Audit native texture scale, basis, packing and actual level-two GPU samples.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter,defaultdict
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

from instrument_audit import Export
from verify_visibility import Snapshot


def wedge(a,b):
    return a[...,0]*b[...,1]-a[...,1]*b[...,0]


def density(part,size):
    """Tangent singular values from the triangle's exact local metric."""
    p=part.xyz[part.faces]
    uv=part.uv[part.faces]
    edge=p[:,1]-p[:,0]
    side=p[:,2]-p[:,0]
    L=np.linalg.norm(edge,axis=1)
    area2=np.linalg.norm(np.cross(edge,side),axis=1)
    assert (area2>0).all() and (L>0).all()
    along=np.einsum('ij,ij->i',side,edge)/L
    height=area2/L
    s=np.array(size)
    dx=(uv[:,1]-uv[:,0])*s/L[:,None]
    dy=((uv[:,2]-uv[:,0])*s-along[:,None]*dx)/height[:,None]
    matrix=np.stack([dx,dy],axis=1)
    large,small=np.linalg.svd(matrix,compute_uv=False).T
    area_scale=np.sqrt(np.abs(wedge(dx,dy)))
    h=uv.astype('f2').astype('f8')
    d=wedge(uv[:,1]-uv[:,0],uv[:,2]-uv[:,0])
    dh=wedge(h[:,1]-h[:,0],h[:,2]-h[:,0])
    assert np.all(d!=0)
    return np.column_stack([.5*area2,small,area_scale,large,dh==0,d*dh<0])


def metrics(parts):
    area,small,scale,large,flat,invert=np.concatenate(parts).T
    def percentiles(samples):
        order=np.argsort(samples)
        fraction=np.cumsum(area[order])/area.sum()
        return [round(float(samples[order[np.searchsorted(fraction,q)]]),4)
                for q in (.05,.5,.95)]
    return dict(triangles=len(area),area_mm2=round(float(area.sum()),3),
                slow_px_mm=percentiles(small),area_px_mm=percentiles(scale),fast_px_mm=percentiles(large),
                half_zero=int(flat.sum()),half_reversed=int(invert.sum()))


def screws(parts):
    groups=defaultdict(list)
    for p in parts:
        if p.atlas!='E3_shell_Paint':
            continue
        delta=p.uv*2048-[1928.,696.]
        hit=np.linalg.norm(delta,axis=1)<.009
        for face in p.faces[hit[p.faces].any(axis=1)]:
            assert hit[face].sum()==1
            center,=face[hit[face]]
            for i in face:
                if i!=center:
                    groups[p.node,*p.xyz[center]].append((delta[i],p.xyz[i]-p.xyz[center]))
    rows=[]
    for (node,x,y,z),rays in groups.items():
        if len(rays)<10:
            continue
        uv,offset=map(np.array,zip(*rays))
        basis,_,rank,_=np.linalg.lstsq(uv,offset,rcond=None)
        assert rank==2
        basis/=np.linalg.norm(basis,axis=1,keepdims=True)
        angles=np.degrees(np.arccos(abs(basis).max(axis=1).clip(0.,1.)))
        rows.append(dict(node=node,center_mm=[round(float(v),4) for v in (x,y,z)],
                         degrees_from_axes=angles.round(4).tolist(),aligned=bool(angles.max()<.05)))
    return rows


def channel_test(rgb,actual,srgb):
    """Compare linear-light box prediction to all real 4 × 4 footprints."""
    h,w=rgb.shape[:2]
    def boxes(a):
        return a.reshape(h//4,4,w//4,4,3)
    def decode(a):
        return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4) if srgb else a
    source=boxes(rgb.astype('f4')/255.)
    expected=decode(source).mean(axis=(1,3))
    err=abs(actual-expected)
    stats=dict(mean_code_error=(err.mean(axis=(0,1))*255).round(4).tolist(),
               max_code_error=(err.max(axis=(0,1))*255).round(4).tolist())
    if srgb:
        g=source[...,1]
        mixed=(g.max((1,3))-g.min((1,3))>=.4)&(expected[...,1]>=.035)
        if mixed.any():
            prior=decode(g.mean(axis=(1,3)))
            correct=expected[...,1][mixed]
            ratio=(actual[...,1][mixed]/correct)
            stats.update(mixed_count=int(mixed.sum()),
                         encoded_first_median=round(float(np.median(prior[mixed]/correct)),5),
                         observed_median=round(float(np.median(ratio)),5),
                         observed_p05_p95=np.quantile(ratio,[.05,.95]).round(5).tolist())
    return stats


def audit(root,observed,packed):
    src=Snapshot(root/'f5f_2seat.glb')
    doc=src.doc
    model=Export(src.raw,read_art=False)
    report=json.loads((observed/'summary.json').read_bytes())
    driver=json.loads((observed/'driver.json').read_bytes())
    channel=json.loads((packed/'channel_packing.json').read_bytes())
    normals=json.loads((packed/'normal_packing.json').read_bytes())
    assert driver['model']==src.digest
    assert len(report['mips'])==len(doc['images'])==len(channel)==24
    assert len(normals)==8
    def name(slot):
        return doc['images'][doc['textures'][slot['index']]['source']]['name']
    charts={}
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        if 'baseColorTexture' in pbr:
            assert m['occlusionTexture']['index']==pbr['metallicRoughnessTexture']['index']
            label=name(pbr['baseColorTexture'])
            pair=(name(pbr['metallicRoughnessTexture']),name(m['normalTexture']))
            assert charts.setdefault(label,pair)==pair
    assert len(charts)==8
    data={}
    for im in doc['images']:
        label=im['name']
        actual=report['mips'][label]
        blob=src.data(im['bufferView'])
        png=Image.open(BytesIO(blob))
        rgb=np.array(png.convert('RGB'))
        digest=sha256(rgb.tobytes()).hexdigest()
        size=png.size
        assert list(size)==channel[label]['size'] and digest==channel[label]['packed']
        assert max(size)<=2048 and actual['srgb']==(label in charts)
        assert (actual['w']*4,actual['h']*4)==size
        pixels=gzip.decompress((observed/(label+'.rgba.gz')).read_bytes())
        assert sha256(pixels).hexdigest()==actual['digest']
        readback=np.frombuffer(pixels,'u1').reshape(actual['h'],actual['w'],4)
        stats=channel_test(rgb,readback[...,:3]/255.,actual['srgb'])
        data[label]=dict(bytes=len(blob),png_sha256=sha256(blob).hexdigest(),
                         packing=channel[label],mip=stats,srgb=actual['srgb'])
        if label in normals:
            n=normals[label]['final']
            assert digest==n['packed_sha256']
            if n.get('exact'):
                assert png.mode=='RGB'
            else:
                for mode in ('direction','reconstruct_z'):
                    assert n[mode]['over8']==0
                    assert n[mode]['max_deg']<normals[label]['previous_method'][mode]['max_deg']
            data[label]['angles']=n
        print(label,'native',size,'mip',stats,flush=True)
    # Compute density over authored triangles, weighting quantiles by
    # physical surface area. Include deliberate tiled and solid patches.
    groups=defaultdict(list)
    families=Counter()
    coatings={(r['node'],r['material']):r for r in driver['coatings']}
    for part in model.parts:
        row=coatings[part.node,part.material]
        families[str(row['finish'])]+=len(part.faces)
        if not part.atlas:
            continue
        for key in (part.atlas,*charts[part.atlas]):
            groups[key].append(density(part,data[key]['packing']['size']))
    assert len(groups)==24
    for key,items in groups.items():
        data[key]['density']=metrics(items)
    heads=screws(model.parts)
    untrimmed=screws(Export((root/'_renders'/'before_visibility.glb').read_bytes(),read_art=False).parts)
    # Fingerprints are sorted head centers in the c7d69e7 export, separated
    # by visibility stage. Nine shell faces never meet the retained views.
    def centers(heads):
        return sha256(json.dumps(sorted((h['node'],*h['center_mm']) for h in heads)).encode()).hexdigest()
    assert len(untrimmed)==404 and centers(untrimmed)=='06aef872d4f378179ac43336f8a63acd5d67c52c1849303d13929595ab3d85e4'
    assert len(heads)==395 and centers(heads)=='1e9ef9186592f29be4e1a190eeb5c23bcc665cf865877bde55f9caf1edc76c2c'
    assert not any(h['aligned'] for h in untrimmed+heads)
    compass=[r for r in heads if r['node']=='WindscreenBow_Front' and
             all(abs(x-y)<32 for x,y in zip(r['center_mm'],[124.,65.,-550.]))]
    assert len(compass)==8 and not any(r['aligned'] for r in compass)
    assert len({round(r['degrees_from_axes'][0],1) for r in compass})==8
    result=dict(sha256=src.digest,renderer=report['renderer'],charts=data,
                finishes=families,triangles=sum(families.values()),heads=heads,compass=compass,
                full_heads=len(untrimmed),center_hashes=[centers(untrimmed),centers(heads)],
                mapped=metrics([p for key in charts for p in groups[key]]))
    print('Mapped',result['mapped'],'crossheads',len(heads),'aligned',sum(x['aligned'] for x in heads))
    (observed/'maps.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
    for label,item in data.items():
        stats=item['mip']
        assert max(stats['max_code_error'])<4.1,(label,stats)
        if label in ('E3_Legends','Console_Color','Instructor_Color'):
            assert stats['mixed_count']>100 and .97<stats['observed_median']<1.03
    return result


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    audit(root,root/'_renders'/'p5bench'/'surfaces',root/'_renders')
