"""Audit P-11 material evidence directly from the delivered binary, without a renderer.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

from instrument_audit import Export, EYES
from verify_visibility import Snapshot


def panel(model, image):
    """Check the reserved charts against every indexed UV, including moving parts."""
    enamel = 'FS_36231 panel enamel'
    margin = np.inf
    contacts = {}
    for p in model.parts:
        if p.atlas != 'B8_Albedo':
            continue
        uv = 2048*p.uv[p.faces]
        if p.material != enamel:
            low,high = uv.min(axis=1),uv.max(axis=1)
            gap = np.maximum.reduce((1123-high[:,0],low[:,0]-1283,low[:,1]-1600))
            margin = min(margin,float(gap.min()))
            assert gap.min() >= 20, (p.node,p.material,gap.min())
            continue
        seat = ('Pilot_Fittings','Instructor_Fittings').index(p.node)
        assert not p.drive and p.opaque and seat not in contacts
        xyz = p.xyz[p.faces]-EYES[seat]
        assert np.allclose(xyz[:,:,2],-700.,atol=.001,rtol=0.)
        # Fit the projection to the delivered triangles, independently
        # from the Blender objects. Catch flips, stale islands and seams.
        samples = np.column_stack((xyz[:,:,:2].reshape(-1,2),np.ones(3*len(uv))))
        fit,_,rank,_ = np.linalg.lstsq(samples,uv.reshape(-1,2),rcond=None)
        assert rank==3 and np.max(abs(samples@fit-uv.reshape(-1,2))) < .001
        assert np.allclose(fit,[[0,.94],[.473,0],[1319.746,400+800*seat]],atol=.001)
        patch = image[800*seat:800*(seat+1),1123:1283,:]
        assert np.ptp(patch[:,:,0])>65
        assert np.max(abs(patch[:,:,1:].astype(int)-[158,20])) <= 8
        # Read 96 points around each installed flange. Contacts through
        # the casting must follow the new centres, not the earlier panel.
        angles = np.arange(96)*np.pi/48
        circle = np.column_stack((np.cos(angles),np.sin(angles)))
        instruments = {}
        for kind in ('RPM','EGT','Nozzle'):
            for side in ('L','R'):
                name = ('Rear_' if seat else '')+f'Needle_{kind}_{side}_0'
                origin = (model.spindles[name]-EYES[seat])[:2]

                def values(radius):
                    q = origin+circle*radius
                    xy = (q@fit[:2]+fit[2]).astype(int)
                    return image[xy[:,1],xy[:,0],0].astype(int)

                near,far = values(25.9),values(28.4)
                assert np.percentile(near,90)<192 and np.median(far-near)>26, name
                instruments[name] = [float(np.median(x)) for x in (near,far)]
        contacts[seat] = dict(receiver=p.node,faces=len(uv),low=int(patch[:,:,0].min()),
                              texels=int((patch[:,:,0]<250).sum()),rings=instruments)
    assert set(contacts)=={0,1} and np.isfinite(margin)
    return dict(charts=contacts,separation_texels=margin)


def recesses(model,image):
    # Probe the stationary lining tile and the two bay backs in each tub.
    v,u = np.mgrid[:269,:197].astype('f')
    v,u = 1-v/268,u/196
    target = 255*(1-.25*np.exp(-22*np.minimum(u,1-u))-.24*v**4)
    observed = image[1748:2017,1552:1749,0]
    assert np.max(abs(observed-np.rint(target)))<=1
    stats = {}
    for p in model.parts:
        if p.atlas != 'F2_hardware_Paint':
            continue
        uv = p.uv[p.faces]*2048
        back = ((uv > [1551,1747]) & (uv < [1750,2018])).all(axis=(1,2))
        if not back.any():
            continue
        assert p.opaque and not p.drive
        samples = uv[back].reshape(-1,2).astype(int)
        center = uv[back].mean(1).astype(int)
        red = image[samples[:,1],samples[:,0],0]
        middle = image[center[:,1],center[:,0],0]
        # The curved shoulders do not sample the square tile's corners.
        assert int(middle.max())-int(red.min())>=50 and middle.max()>=250
        stats[p.node] = dict(faces=int(back.sum()),rim_min=int(red.min()),interior_max=int(middle.max()))
    assert set(stats)=={'CockpitTub_Front','CockpitTub_Rear'}
    return stats


def boot_axes(model):
    """Read the ring centres and recover the drive axes from the four UV quarters."""
    groups={}
    origin=np.array((1763+8.5+.07*184,1843+8.5+.93*184))
    for p in model.parts:
        if p.atlas!='F2_hardware_Paint':
            continue
        delta=(2048*p.uv-origin)
        hit=np.linalg.norm(delta,axis=1)<.003
        for tri in p.faces[hit[p.faces].any(1)]:
            assert hit[tri].sum()==1
            peak,=tri[hit[tri]]
            key=(p.node,*p.xyz[peak].round(3))
            for j in tri[~hit[tri]]:
                groups.setdefault(key,[]).append([*p.xyz[j]-p.xyz[peak],*delta[j]])
    proof={}
    for name,seat in (('Pilot_Panels',0),('Instructor_Panels',1)):
        angles=[]
        points=[]
        for (node,x,y,z),corners in groups.items():
            if name!=node:
                continue
            rays=np.unique(np.array(corners).round(4),axis=0)
            # At each corner two extra points follow the intersection
            # of the 12-sided head and the bevel on the retaining strip.
            count=14 if abs(x)==71 else 12
            assert len(rays)==count and len(corners)==2*count
            assert np.max(abs(rays[:,1]+2.04))<.0003
            radius=np.linalg.norm(rays[:,(0,2)],axis=1)
            assert abs(radius.max()-4.85)<.001 and radius.min()>4.68
            assert (abs(radius-4.85)<.001).sum()>=12
            # Each mirrored quadrant carries the original 32 texels/mm
            # along the radius. Read the real drive axis through its UV seam.
            assert np.max(abs(np.linalg.norm(rays[:,3:],axis=1)-radius*32))<.007
            seams=rays[(abs(rays[:,3:])<.003).any(1)]
            assert len(seams)==4
            turn=np.degrees(np.arctan2(-seams[:,2],seams[:,0]))%90.
            assert np.ptp(turn)<.01
            angles.append(round(float(turn.mean()),2))
            points.append(tuple(np.round(np.array([x,y,z])-EYES[seat],2)))
        footprint=[(sign*u,-844.96,-295+end*v) for sign in (-1,1) for end in (-1,1)
                   for u,v in ((35,102),(71,90),(74,32))]
        assert sorted(points)==sorted(footprint)
        assert len(set(angles))>=10
        proof[name]=angles
    assert len(groups)==24
    return proof


def inspect(root):
    snap = Snapshot(root/'f5f_2seat.glb')
    doc = snap.doc
    model = Export(snap.raw,read_art=False)
    assert model.hash == snap.digest

    def pixels(name):
        im, = [item for item in doc['images'] if item['name']==name]
        return np.asarray(Image.open(BytesIO(snap.data(im['bufferView']))).convert('RGB'))

    def texture(slot):
        return doc['images'][doc['textures'][slot['index']]['source']]['name']

    lenses,finishes,charts = {},{},{}
    by_name = {m['name']:m for m in doc['materials']}
    for name,material in by_name.items():
        pbr = material['pbrMetallicRoughness']
        meta = material.get('extras',{})
        if 'baseColorTexture' in pbr:
            assert material['occlusionTexture']['index']==pbr['metallicRoughnessTexture']['index']
            assert material['occlusionTexture'].get('strength',1.)==1.
            key = texture(pbr['baseColorTexture'])
            pair = [texture(material['occlusionTexture']),texture(material['normalTexture'])]
            assert charts.setdefault(key,pair)==pair
        if 'ocs_lens_rgb' in meta:
            assert not any(material.get('emissiveFactor',[]))
            lenses[name] = meta['ocs_lens_rgb']
    assert len(charts)==8 and len(lenses)>=100
    for m in ('FS_36231_DARK_GULL_GRAY','SATIN_BLACK_PHENOLIC','Blue black anodized edges',
              'CADMIUM_CHROMATE_STEEL','Black rubber','Domed instrument crystal','Silvered mirror'):
        pbr = by_name[m]['pbrMetallicRoughness']
        finishes[m] = [round(pbr.get(k,1.),4) for k in ('roughnessFactor','metallicFactor')]
    assert len(set(map(tuple,finishes.values())))==len(finishes)
    aoa = {}
    for p in model.parts:
        if not p.node.removeprefix('Rear_').startswith(('AOA_Fast','AOA_Slow','AOA_Onspeed')):
            continue
        tint = by_name[p.material]['pbrMetallicRoughness']['baseColorFactor'][:3]
        on = lenses[p.material]
        assert max(tint)<.08 and max(on)>.9
        aoa[p.node] = dict(off_diffuse=tint,signal=on)
    assert len(aoa)==6
    assert by_name['KB-26A optical cell']['extras']['ocs_aperture_id']=='sight_camera_f_stop'
    globes = {}
    for p in model.parts:
        if p.node.endswith(('Dial_Attitude_Ball','Dial_Standby_Ball')):
            assert p.atlas=='E3_Legends' and p.drive
            left,right = np.percentile(p.uv[p.faces,0],[0,100])*2048
            globes[p.node] = [round(float(left),2),round(float(right),2)]
    assert len(globes)==4
    assert globes['Dial_Attitude_Ball'][1] < globes['Dial_Standby_Ball'][0]
    assert all(globes['Rear_'+k]==v for k,v in globes.items() if not k.startswith('Rear_'))
    result = dict(sha256=snap.digest,finishes=finishes,charts=charts,lenses=len(lenses),
                  masks=aoa,globes=globes,panels=panel(model,pixels(charts['B8_Albedo'][0])),
                  recesses=recesses(model,pixels(charts['F2_hardware_Paint'][0])),
                  boot_drives=boot_axes(model),
                  mapped_triangles=sum(len(p.faces) for p in model.parts if p.atlas))
    return result


if __name__=='__main__':
    folder = Path(__file__).resolve().parent
    evidence = inspect(folder)
    (folder/'_renders'/'native_finish.json').write_text(json.dumps(evidence,indent=2)+'\n','utf8')
    print(evidence['sha256'],evidence['mapped_triangles'],'texture-backed triangles')
    print(evidence['panels'],evidence['recesses'])
