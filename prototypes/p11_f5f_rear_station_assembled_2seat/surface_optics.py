"""Independent first-opaque-return check for both fitted moving mirror pairs.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from instrument_audit import Export
from mirror_audit import design, unit, normal, reflect


def pose_at(keys, node):
    m = np.array(keys[node]).reshape((4,4)).T
    assert np.max(np.abs(m[:3,:3] @ m[:3,:3].T - np.eye(3))) < .00001
    return m


def geometry(model, pose, acrylic=False):
    faces, names = [], []
    for part in model.parts:
        keep = part.material=='Blown acrylic' if acrylic else part.opaque
        if not keep:
            continue
        rest = model.transforms[part.node]
        current = pose_at(pose, part.node)
        local = (part.xyz - rest[:3,3]*1000) @ rest[:3,:3]
        active = local @ current[:3,:3].T + current[:3,3]*1000
        faces.append(active[part.faces])
        names.extend([(part.node,part.material)] * len(part.faces))
    triangles = np.concatenate(faces)
    tree = BVHTree.FromPolygons(triangles.reshape(-1,3).tolist(),
        np.arange(3*len(triangles)).reshape(-1,3).tolist(), all_triangles=True)
    return tree,names


def dense(root,row,size,sparse):
    """Reload the native framebuffer IDs and the separate blend probe."""
    import bpy
    w,h=size
    def image(suffix):
        path=root/(row['key']+suffix+'.png')
        assert sha256(path.read_bytes()).hexdigest()==row['sha256'][suffix]
        image=bpy.data.images.load(str(path))
        image.colorspace_settings.name='Non-Color'
        pixels=np.empty(4*w*h,np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        result=np.rint(pixels.reshape(h,w,4)[::-1]*255).astype(int)
        assert np.all(result[:,:,3]==255)
        return result
    identity,acrylic=image('_parts'),image('_glass')
    x,y,samples=sparse.T
    addr=(identity[:,:,0]+4)//8+32*((identity[:,:,1]+4)//8)
    assert np.array_equal(samples,addr[y,x])
    silver=identity[:,:,2]==255
    interior=silver.copy()
    for dx in range(-2,3):
        for dy in range(-2,3):
            interior &= np.roll(silver,(dy,dx),axis=(0,1))
    interior[:2]=interior[-2:]=False
    interior[:,:2]=interior[:,-2:]=False
    y,x=np.nonzero(interior)
    return np.column_stack((x,y,addr[y,x])),acrylic


def acrylic_paths(glazing,points,eye,incoming,outgoing,range_mm,mask):
    """Compare physical paths and translucent coverage independently of color."""
    tree,labels=glazing
    def first(starts,dirs,stops,channel):
        names=[]
        for start,d,stop in zip(starts,dirs,stops):
            _,_,index,_=tree.ray_cast(start,d,float(stop))
            names.append(labels[index][0] if index is not None else '')
        rays=np.array(names)!=''
        samples=channel>0
        return dict(physical=int(rays.sum()),gpu=int(samples.sum()),
                    first_sheet=Counter(n for n in names if n),
                    disagreement=int(np.count_nonzero(rays!=samples)),
                    alpha_min_max_mean_255=(
                        [int(channel[samples].min()),int(channel.max()),round(float(channel[samples].mean()),3)]
                        if np.any(samples) else None))
    return dict(incident=first(np.broadcast_to(eye,points.shape),incoming,
                               np.linalg.norm(points-eye,axis=1),mask[:,0]),
                reflected=first(points+.01*outgoing,outgoing,range_mm,mask[:,1]))


def components(xy):
    active=set(map(tuple,xy.tolist()))
    clusters=[]
    while active:
        queue=[active.pop()]
        for x,y in queue:
            for i in range(x-1,x+2):
                for j in range(y-1,y+2):
                    if (i,j) in active:
                        active.remove((i,j))
                        queue.append((i,j))
        box=np.array(queue)
        clusters.append((len(queue),[*box.min(0).tolist(),*box.max(0).tolist()]))
    return dict(total=len(xy),components8=len(clusters),largest=sorted(clusters,reverse=True)[:4])


def characterize(xy,actual,expected,rays,lens,size):
    """Distance to a silhouette of the proper opaque return.

    Edge samples lie halfway between adjacent *independent trace* pixel
    centers with different returns. Use both framebuffer pixels and the
    angular projection in this aperture's actual capture texels. Do not
    silently classify a missing target as being near the next visible edge.
    """
    names=sorted(set(v[0] for v in expected+actual))
    ref=np.array([names.index(v[0]) for v in expected])
    gpu=np.array([names.index(v[0]) for v in actual])
    selected=np.flatnonzero(ref!=gpu)
    distance=np.full((len(selected),2),np.inf)
    matrix=np.asarray(lens['matrix']).reshape(4,4).T
    projected=rays@matrix[:,:3].T
    assert np.all(projected[:,3]>0)
    tile=np.array(lens['rect'][2:])
    uv=.5*tile*projected[:,:2]/projected[:,3:4]
    grid=np.full(size[::-1],-1,int)
    grid[xy[:,1],xy[:,0]]=np.arange(len(xy))
    a=np.concatenate([grid[:,:-1].ravel(),grid[:-1,:].ravel()])
    b=np.concatenate([grid[:,1:].ravel(),grid[1:,:].ravel()])
    used=(a>=0)&(b>=0)&(ref[a]!=ref[b])
    a,b=a[used],b[used]
    def pairs(rows):
        return dict(Counter(names[ref[k]]+' -> '+names[gpu[k]] for k in rows).most_common())
    for desired in np.unique(gpu[selected]):
        which=(ref[a]==desired)|(ref[b]==desired)
        if not np.any(which):
            continue
        for index,coords in enumerate((xy,uv)):
            limits=.5*(coords[a[which]]+coords[b[which]])
            for j in np.flatnonzero(gpu[selected]==desired):
                offset=limits-coords[selected[j]]
                distance[j,index]=np.sqrt(np.min(np.sum(offset*offset,axis=1)))
    present=np.isfinite(distance[:,1])
    def quantiles(k):
        if not np.any(present):
            return []
        return np.round(np.percentile(distance[present,k],[50,95,99,100]),4).tolist()
    def far(limit):
        rows=selected[distance[:,1]>limit]
        return dict(**components(xy[rows]),pairs=pairs(rows))
    return dict(resolution=tile.tolist(),pairs=pairs(selected),
                absent=pairs(selected[~present]),camera_px_p50_p95_p99_peak=quantiles(0),
                angular_texel_p50_p95_p99_peak=quantiles(1),beyond_one=far(1),beyond_two=far(2))


def evaluate(row, size, keys, model, pose, scene, root=None, glazing=None):
    w,h = size
    eye = np.asarray(row['eye'])*1000
    seat,side = row['seat'],row['side']
    name = ('Instructor' if seat else 'Pilot')+'Canopy_Frame'
    c,n = design(seat, side)
    moving = pose_at(pose,name) @ np.linalg.inv(model.transforms[name])
    center = moving[:3,:3] @ c + 1000*moving[:3,3]
    axis = unit(moving[:3,:3] @ n)
    delta = np.linalg.norm(center - np.asarray(row['center'])*1000)
    assert delta < .001, (delta,name)
    forward = unit(center-eye)
    right = unit(np.cross(forward,[0.,1.,0.]))
    up = np.cross(right,forward)
    pixels = h*.5/np.tan(np.radians(row['fov']*.5))
    data = np.asarray(row['samples'])
    if root:
        data,glass = dense(root,row,size,data)
    if not len(data):
        return dict(samples=0, mirror_center_mm=center.tolist())
    x,y,sample = data.T
    rays = unit(pixels*forward+np.outer(x+.5-w/2,right)+np.outer(h/2-y-.5,up))
    bvh,labels = scene
    mirror = name,'Silvered mirror'
    points,indices = [],[]
    other = Counter()
    for i,ray in enumerate(rays):
        start = eye+ray*(3./(ray@forward))
        point,_,index,_ = bvh.ray_cast(start, ray)
        if index is not None and labels[index] == mirror:
            points.append(tuple(point))
            indices.append(i)
        else:
            other[str(labels[index] if index is not None else None)]+=1
    assert indices, row['key']
    points = np.array(points)
    outgoing = reflect(rays[indices],normal(points,center,axis))
    outside = ('outside','')
    actual,expected,range_mm = [],[],[]
    illegal = Counter()
    for point,d,k in zip(points,outgoing,indices):
        _,_,hit,dist = bvh.ray_cast(point+d*.01,d)
        range_mm.append(dist if hit is not None else 1e5)
        expected.append(labels[hit] if hit is not None else outside)
        key = str(sample[k])
        if key != '0' and key not in keys:
            illegal[key]+=1
        actual.append(tuple(keys.get(key, outside)))
    scene_error = sum((a==outside)!=(b==outside) for a,b in zip(expected,actual))
    part_error = sum(a[0]!=b[0] for a,b in zip(expected,actual))
    material_error = sum(a!=b for a,b in zip(expected,actual))
    n = len(indices)
    def count(values):
        return dict(Counter(k[0] for k in values).most_common())
    extra={}
    if root:
        xy = data[indices,:2]
        lens, = [item for item in row['mirrors'] if item['slot']==seat*2+int(side>0)]
        extra['residuals'] = characterize(xy,actual,expected,outgoing,lens,size)
        extra['glazing'] = acrylic_paths(glazing,points,eye,rays[indices],outgoing,range_mm,
                                           glass[xy[:,1],xy[:,0]])
    return dict(samples=n,mirror_center_mm=center.tolist(),first_miss=len(data)-n,other_apertures=other,
                invalid_ids=illegal,ambiguous_boundary_samples=row['boundaries'],
                expected=count(expected),gpu=count(actual),sky_mismatches=scene_error,
                part_mismatches=part_error,material_mismatches=material_error,
                expected_sky_pct=round(100*expected.count(outside)/n,3),
                gpu_sky_pct=round(100*actual.count(outside)/n,3),
                part_error_pct=round(100*part_error/n,3),
                surface_error_pct=round(100*material_error/n,3),**extra)


def main():
    import re
    label = sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'surfaces'
    if not re.fullmatch('[A-Za-z0-9_-]+',label):
        raise ValueError(label)
    root = HERE/'_renders'/'p5bench'/label
    capture = (root/'pupils.json').read_bytes()
    raw = json.loads(capture)
    model = Export((HERE/'f5f_2seat.glb').read_bytes(),read_art=False)
    assert model.hash==raw['model']
    assert sorted(map(tuple,raw['addresses'].values()))==sorted((p.node,p.material) for p in model.parts)
    report = dict(model=model.hash,views={},capture=sha256(capture).hexdigest())
    for pose_id, pose in enumerate(raw['poses']):
        scene = geometry(model,pose)
        glazing = geometry(model,pose,acrylic=True)
        for key,row in raw['views'].items():
            if row['pose']!=pose_id:
                continue
            coarse = evaluate(row,raw['resolution'],raw['addresses'],model,pose,scene)
            r = evaluate(row,raw['resolution'],raw['addresses'],model,pose,scene,root,glazing)
            r['stride4']=coarse
            report['views'][key]=r
            if r['samples']:
                print(key,r['samples'],r['expected_sky_pct'],r['gpu_sky_pct'],
                      r['part_error_pct'],r['surface_error_pct'],r['first_miss'],r['invalid_ids'])
    views = list(report['views'].values())
    report.update(cameras=len(views),tested=sum(r['samples']>0 for r in views),
                  samples=sum(r['samples'] for r in views),
                  mismatch=sum(r.get('part_mismatches',0) for r in views))
    report['part_error_pct']=round(100*report['mismatch']/report['samples'],4)
    print('Aggregate',report['part_error_pct'],'percent over',report['samples'],'reflected rays')
    (root/'pupil_check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    assert len(views)==36 and all(r['samples']>2500 for r in views)
    assert not any(row['moved'] or row['glassChanged'] or row['colorChanged']
                   for row in raw['views'].values())
    assert not any(r.get('invalid_ids') for r in views)
    # An offset instructor can see the pilot mirror in the distance.
    # Classify that separate piece of glass and check all interior rays
    # to the requested aperture, including rows near the visible arch.
    assert all(set(r['other_apertures']) <= {str(('PilotCanopy_Frame','Silvered mirror'))}
               for r in views)
    assert max(r['part_error_pct'] for r in views)<3. and report['part_error_pct']<1.5
    assert max(abs(r['expected_sky_pct']-r['gpu_sky_pct']) for r in views)<1.5
    assert max(r['stride4']['part_error_pct'] for r in views)<3.
    assert sum(r['stride4']['part_mismatches'] for r in views)<.015*sum(r['stride4']['samples'] for r in views)
    assert max(abs(r['stride4']['expected_sky_pct']-r['stride4']['gpu_sky_pct']) for r in views)<1.5


if __name__=='__main__':
    main()
