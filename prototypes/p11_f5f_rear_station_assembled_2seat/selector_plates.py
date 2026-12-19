"""Inspect selector stops in face-normal projection using the delivered art and measured poses.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from instrument_audit import Export


def paint(block, pos, maps, dim, size, image=None):
    """Depth-buffer against the installed hardware. Nearest texel, no lighting or post effects."""
    if image is None:
        z = np.full((dim,dim),-12., 'f')
        rgb = np.zeros((dim,dim,3), 'u1')
    else:
        z, rgb = [q.copy() for q in image]
    a = np.array([dim/size,-dim/size,1.])
    b = np.array([(dim-1)/2,(dim-1)/2,0])
    for p, verts in zip(block,pos,strict=True):
        loc = verts*a+b
        tri = loc[p.faces]
        lo = np.ceil(tri[:,:,:2].min(1)).astype(int).clip(0,dim)
        hi = np.floor(tri[:,:,:2].max(1)).astype(int).clip(-1,dim-1)
        a0,a1,a2 = tri[:,0],tri[:,1],tri[:,2]
        d,e = a1-a0,a2-a0
        det = d[:,0]*e[:,1]-d[:,1]*e[:,0]
        # Keep both sides for this inspection, except near-parallel triangles.
        test = ((abs(det)>1.e-6)&(tri[:,:,2].max(1)>=-12)&(tri[:,:,2].min(1)<32)&
                (lo<=hi).all(1))
        texture = maps.get(p.atlas)
        for k in np.flatnonzero(test):
            x,y = lo[k]
            X,Y = hi[k]+1
            g,f = np.mgrid[y:Y,x:X]
            u,v = f-a0[k,0],g-a0[k,1]
            i = (u*e[k,1]-v*e[k,0])/det[k]
            j = (d[k,0]*v-d[k,1]*u)/det[k]
            h = a0[k,2]+i*d[k,2]+j*e[k,2]
            keep = (i>=-1.e-6)&(j>=-1.e-6)&(i+j<=1.000001)&(h<32)&(h>z[g,f])
            if not keep.any():
                continue
            r,c = g[keep],f[keep]
            z[r,c] = h[keep]
            if texture is not None:
                t,l,m = p.uv[p.faces[k]]
                address = np.floor(t+(l-t)*i[keep,None]+(m-t)*j[keep,None]).astype(int)
                rgb[r,c] = texture[address[:,1]%texture.shape[0],address[:,0]%texture.shape[1]]
            else:
                rgb[r,c] = p.preview
    return z,rgb


def strip(model, node, poses, dim=256):
    e = node['extras']
    mount = model.transforms[node['name']]
    pivot = mount[:3,3]*1000
    normal = mount[:3,'xzy'.index(e['ocs_axis'])]
    y = np.cross(normal,[1,0,0])
    y /= np.linalg.norm(y)
    basis = np.column_stack([np.cross(y,normal),y,normal])
    key = e['ocs_control_id']
    field = {'ejection_sequence':64, 'external_stores_knob':78,
             'sight_mode_selector':62,'rudder_trim_knob':72,
             'tacan_mode_knob':68}.get(key.removeprefix('rear_'),53)
    nearby = np.unique(model.owner[(np.abs(model.tri.mean(1)-pivot) <
        np.abs(model.tri-model.tri.mean(1)[:,None,:]).max(1)+field).all(1)])
    installed, fixed, mobile, local = [], [], [], []
    for n in nearby:
        p = model.parts[n]
        if not p.opaque:
            continue
        if p.node==node['name']:
            mobile.append(p)
            local.append((p.xyz-pivot) @ mount[:3,:3])
        else:
            installed.append(p)
            fixed.append((p.xyz-pivot) @ basis)
    plate = paint(installed, fixed, model.atlases,dim,field)
    labels = e['ocs_legend'].split(',')
    angles = e['ocs_stops_deg'].split(',')
    assert len(angles)==len(labels)==len(poses)
    out = Image.new('RGB',((dim+4)*len(labels),dim+46),(32,44,51))
    pen = ImageDraw.Draw(out)
    pen.text((4,3),key,fill=(152,238,196))
    for k,(word,angle,pose) in enumerate(zip(labels,angles,poses)):
        world = np.asarray(pose).reshape(4,4).T
        body = [(v @ world[:3,:3].T+world[:3,3]*1000-pivot) @ basis for v in local]
        rgb = paint(mobile, body, model.atlases,dim,field, plate)[1]
        out.paste(Image.fromarray(rgb),((dim+4)*k+2,20))
        pen.text(((dim+4)*k+4,dim+24),f'{word}   {angle} deg',fill=(245,228,199))
    return out


def arrange(model, measured, dim, only=None):
    records = []
    for node in model.nodes:
        e = node.get('extras',{})
        if not e.get('ocs_stops_deg') or e.get('ocs_control_kind')!='rotary':
            continue
        key = e['ocs_control_id']
        if only and key not in only:
            continue
        record = strip(model,node,measured[key]['frames'],dim)
        width = 6*(dim+4)
        for x in range(0,record.width,width):
            records.append(record.crop((x,0,min(record.width,x+width),record.height)))
    sheet = Image.new('RGB',(max(r.width for r in records),sum(r.height for r in records)),(14,25,30))
    y = 0
    for r in records:
        sheet.paste(r,(0,y))
        y += r.height
    return sheet


def main():
    data = (HERE / 'f5f_2seat.glb').read_bytes()
    out = HERE / '_renders'
    model = Export(data)
    chunk = int.from_bytes(data[12:16], 'little')
    materials = json.loads(data[20:20+chunk])['materials']
    colours = {m['name']: m['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[:3] for m in materials}
    for part in model.parts:
        part.preview = (255*np.power(colours[part.material],1/2.2)).clip(0,255).astype('u1')
    measured = json.loads((out / 'instruments.json').read_text(encoding='utf8'))
    assert measured['sha256']==model.hash
    sheet = arrange(model,measured['shafts'],300)
    sheet.save(out / 'selector_plates.png')


if __name__=='__main__':
    main()
