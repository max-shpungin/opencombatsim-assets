"""Measure finite binocular views against the exported GLB in Blender millimetres.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
from hashlib import sha256
import json
from math import cos, degrees, hypot, radians, sin, tan, atan2
from pathlib import Path
import struct
import sys
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
X,Y,Z = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
DATUM = [Vector((0,0,0)),Vector((0,-1430,130))]
IPDS = [58,64,72]
NECK = [75,90]
SPAN = tan(radians(50))


def scene(raw, dials=None):
    if dials is None:
        dials = {}
    end = 20+struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:end])
    def load(i):
        a = doc['accessors'][i]
        view = doc['bufferViews'][a['bufferView']]
        dtype = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        assert 'byteStride' not in view
        start = end+8+view.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(raw,dtype=dtype,offset=start,count=view['byteLength']//np.dtype(dtype).itemsize).reshape(a['count'],-1)
    vertices,faces,owners,opacities = [],[],[],[]
    sight = {}
    quality = dict(triangles=0,collapsed=0,collapsed_uv_on_live=0,coincident_tub_walls=0,
                   min_normal_length=1.,min_tangent_length=1.,min_bitangent_length=1.)
    def audit(name,p,idx):
        a = p['attributes']
        xyz = load(a['POSITION']).astype('d')[idx]
        uv = load(a['TEXCOORD_0']).astype('d')[idx]
        ab,ac = xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]
        live = np.linalg.norm(np.cross(ab,ac),axis=1)>1e-14
        u,v = uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
        flat = abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])<1e-15
        quality['triangles']+=len(idx)
        quality['collapsed']+=int((~live).sum())
        quality['collapsed_uv_on_live']+=int((flat&live).sum())
        if name.startswith('CockpitTub_'):
            buried = (xyz[:,:,0]==0)&(xyz[:,:,1]<-.8569)&(xyz[:,:,1]>-.8761)
            quality['coincident_tub_walls']+=int(buried.all(axis=1).sum())
        def length(key,vec):
            assert np.isfinite(vec).all()
            quality[key]=min(quality[key],float(np.linalg.norm(vec,axis=1).min()))
        n = load(a['NORMAL'])
        length('min_normal_length',n)
        if 'TANGENT' in a:
            t = load(a['TANGENT'])
            assert (abs(t[:,3])==1).all()
            length('min_tangent_length',t[:,:3])
            length('min_bitangent_length',np.cross(n,t[:,:3]))
    def visit(i,world):
        n = doc['nodes'][i]
        x,y,z,w = n.get('rotation',[0,0,0,1])
        assert 'matrix' not in n and np.allclose(n.get('scale',[1]*3),1)
        world = world @ Matrix.Translation(Vector(n.get('translation',[0]*3))) @ Quaternion((w,x,y,z)).to_matrix().to_4x4()
        name = n['name']
        for kind in ('Trim', 'Clock'):
            if name in ('Needle_'+kind+'_0','Rear_Needle_'+kind+'_0'):
                # World origin of the articulated spindle, in cabin axes.
                u,v,t = world.translation
                dials[(int(name.startswith('Rear_')), kind)] = Vector((u,-t,v))*1000
        if 'mesh' in n:
            for p in doc['meshes'][n['mesh']]['primitives']:
                mat = doc['materials'][p['material']]
                xyz = load(p['attributes']['POSITION']) @ np.array(world.to_3x3()).T+np.array(world.translation)
                xyz = xyz[:,[0,2,1]]*[1000,-1000,1000]
                idx = load(p['indices']).reshape(-1,3)
                audit(name,p,idx)
                faces.extend((idx.astype('i4')+len(vertices)).tolist())
                vertices.extend(xyz.tolist())
                owners.extend([name]*len(idx))
                opacities.extend([mat.get('alphaMode')!='BLEND']*len(idx))
                if mat['name']=='OCS_HUD':
                    assert name=='OpticalSight_CombinerGlass' and not sight
                    sight.update(xyz=xyz, uv=load(p['attributes']['TEXCOORD_0']), idx=idx)
        for k in n.get('children',[]):
            visit(k,world)
    for i in doc['scenes'][doc['scene']]['nodes']:
        visit(i, Matrix.Identity(4))
    opaque = [i for i,a in enumerate(opacities) if a]
    tree = BVHTree.FromPolygons(vertices,faces,all_triangles=True)
    solid = BVHTree.FromPolygons(vertices,[faces[i] for i in opaque],all_triangles=True)
    return tree,solid,[owners[i] for i in opaque],sight,np.array(vertices)[faces],owners,quality


def calibration(sight):
    xyz,uv,idx = (sight[k] for k in ('xyz','uv','idx'))
    x,y,z = xyz.T
    expected = np.column_stack(((x+73)/146,1-(z-z.min())/110))
    err = float(abs(uv-expected).max())
    area = uv[idx[:,1]]-uv[idx[:,0]]
    edge = uv[idx[:,2]]-uv[idx[:,0]]
    signed = area[:,0]*edge[:,1]-area[:,1]*edge[:,0]
    center = np.array([0,(float(y.min())+float(y.max()))/2,(float(z.min())+float(z.max()))/2])
    # At infinity both eyes use the same forward angular ray. On a physical
    # sticker they converge on a point on the glass, separated by 2 atan(b/2d).
    def at(u,v):
        for f in idx:
            corners = xyz[f][:,[0,2]]
            weights = np.linalg.solve(np.vstack([corners.T,np.ones(3)]),[(u-.5)*146,center[2]+(.5-v)*110,1])
            if min(weights)>-1e-5:
                return (weights@uv[f]).round(6).tolist()
        raise AssertionError((u,v))
    result = dict(center_xyz_mm=center.round(5).tolist(),bounds=[uv.min(0).tolist(),uv.max(0).tolist()],
                  max_uv_error=round(err,9),front_facing=bool(np.all(signed<0)),
                  center=at(.5,.5),marks=[at(.2,.4),at(.72,.6),at(.5,.23)],ipd={})
    for ipd in IPDS:
        result['ipd'][ipd] = dict(glass_disparity_deg=round(2*degrees(atan2(ipd*.5,hypot(*center))),5),
                                   parallel_hit_u=[at(.5+s*ipd/292,.5)[0] for s in (-1,1)],
                                   reference_disparity_deg=0)
    return result


def lines(solid,owners):
    result = {}
    for station,d in enumerate(DATUM):
        for lean in (-140,-75,0,75,140):
            for offset in (-36,-32,-29,0,29,32,36):
                origin = d+X*(lean+offset)
                def owner(a):
                    _,_,i,_ = solid.ray_cast(origin,Vector((0,1,tan(radians(a)))))
                    return 'open' if i is None else owners[i]
                runs = []
                for i in range(-160,241):
                    a = i*.05
                    key = owner(a)
                    if not runs or runs[-1][0]!=key:
                        runs.append([key,round(a,2),round(a,2)])
                    runs[-1][-1] = round(a,2)
                result[f'{station}/{lean}/{offset}'] = dict(horizon=owner(0),intervals_deg=runs)
    return result


def instruments(solid,owners,dials):
    """Can the hood block even a portion of the two upper dials?"""
    assert len(dials)==4
    result = {}
    for (station,kind),pivot in dials.items():
        # Inscribed face radii from the instrument geometry in mm. Stop
        # 5 mm in front of the spindle to omit the dial's own cap and rim.
        radius = 14.7 if kind=='Trim' else 25.36
        lim = int(radius*2)
        disk = [pivot+X*(x*.5)+Z*(z*.5) for x in range(-lim,lim+1) for z in range(-lim,lim+1)
                if x*x+z*z<=(radius*2)**2]
        for ipd in (0,*IPDS):
            for side in ((0,) if ipd==0 else (-1,1)):
                origin = DATUM[station]+X*(side*ipd/2)
                cover = Counter()
                for point in disk:
                    d = point-origin
                    _,_,i,_ = solid.ray_cast(origin,d,d.length*(1-5/d.y))
                    if i is not None:
                        cover[owners[i]]+=1
                result[f'{station}/{kind}/{side*ipd/2:g}'] = dict(
                    rays=len(disk),blocked=sum(cover.values()),obstacles=cover)
    return result


def visibility(solid):
    """Binocular overlap at a level horizon. Glass transmits, opaque frames block."""
    out = {}
    for station,datum in enumerate(DATUM):
        for ipd in IPDS:
            both,one = [],[]
            for az in range(-18000,18001):
                a = radians(az*.005)
                f = Vector((sin(a),cos(a),0))
                clear = [solid.ray_cast(datum+X*(side*ipd/2),f)[2] is None for side in (-1,1)]
                both.append(all(clear))
                one.append(any(clear))
            for az in (20,90):
                zone = slice(18000-az*200,18001+az*200)
                out[f'{station}/{ipd}/{az}'] = dict(step_deg=.005,samples=len(both[zone]),
                    both=sum(both[zone]),either=sum(one[zone]))
    return out


def clipped(tree,triangles,owners,eye,right,up,forward,near,nearest,closest=False):
    # Intersect triangles with the complete 100 x 100 degree clipping pyramid.
    # A circumscribed sphere bounds candidates even at a frustum corner.
    radius = near*hypot(1,SPAN,SPAN)
    if nearest>=radius:
        return None
    hit = None
    for _,_,i,_ in tree.find_nearest_range(eye,radius+.001):
        poly = (triangles[i]-eye) @ np.array([right,up,forward]).T
        for plane,b in (((0,0,1),0),((0,0,-1),near),((1,0,SPAN),0),((-1,0,SPAN),0),
                        ((0,1,SPAN),0),((0,-1,SPAN),0)):
            v = poly@plane+b
            if v.max()<0:
                break
            if v.min()>=0:
                continue
            cut = []
            for j,p in enumerate(poly):
                a,c = v[j-1],v[j]
                if (a>=0)!=(c>=0):
                    cut.append((poly[j-1]*c-p*a)/(c-a))
                if c>=0:
                    cut.append(p)
            poly = np.asarray(cut)
        else:
            depth = float(poly[:,2].min())
            if hit is None or depth<hit[0]:
                hit = depth,owners[i]
            if not closest:
                break
    return hit


def cases():
    for yaw in range(-90,91,5):
        yield 'turn',yaw,0,0,(0,0,0)
    for yaw in range(-90,91,15):
        for pitch in (-65,-30,30,65):
            for roll in (-15,0,15):
                yield 'tilt',yaw,pitch,roll,(0,0,0)
    for s in (-1,1):
        for yaw in (0,45,90):
            for shift in ((s*155,95,91),(s*206,124,-204),(s*85,0,0),(0,0,115),
                          (0,0,-145),(0,180,0),(s*190,-28,44)):
                yield 'lean',s*yaw,-12,0,shift
        for yaw in range(90,181,5):
            for pitch in (-35,0,35):
                # An explicit test trajectory including torso translation.
                # No camera correction, software clamp or tracking assumption.
                yield 'shoulder',s*yaw,pitch,0,(s*145,135,15)
                yield 'fixed_neck_stress',s*yaw,pitch,0,(0,0,0)
        for height in (175,215,300):
            yield 'crown_stress',0,60,0,(s*84,0,height)
        for shift in (-75,-145,-200):
            yield 'aft_stress',s*75,0,0,(0,shift,0)


def measure(path, baseline=False):
    raw = path.read_bytes()
    dials = {}
    tree,solid,opaque,sight,tris,owners,quality = scene(raw, dials)
    result = dict(sha256=sha256(raw).hexdigest(),sight=calibration(sight),quality=quality,
                  aperture=lines(solid,opaque),turn={},crown_mm=[],pad_mm=[],sweep={},
                  upper_dials=instruments(solid,opaque,dials),horizon=visibility(solid))
    for seat,datum in enumerate(DATUM):
        result['crown_mm'].append(round(tree.ray_cast(datum,Z)[3],3))
        result['pad_mm'].append(round(tree.ray_cast(datum,-Y)[3],3))
        for radius in NECK:
            for ipd in IPDS:
                for group,yaw,pitch,roll,shift in cases():
                    f = Matrix.Rotation(radians(-yaw),3,'Z') @ Matrix.Rotation(radians(pitch),3,'X') @ Matrix.Rotation(radians(roll),3,'Y')
                    right,forward,up = [f@axis for axis in (X,Y,Z)]
                    center = datum+Vector(shift)+radius*(forward-Y)
                    for sign in (-1,1):
                        eye = center+right*(sign*ipd/2)
                        key = f'{seat}/{group}'
                        record = result['sweep'].setdefault(key,dict(eyes=0,pad_penetrations=0,min_surface_mm=999,
                                      min_pad_gap_mm=999,clips_3=0,clips_40=0,clip_surfaces=Counter(),
                                      crossed=0,first_surfaces=Counter()))
                        record['eyes']+=1
                        # A clear frustum can be entirely outside the cabin.
                        # Test the segment from the design eye through the closed
                        # configuration, including transparent skins and glazing.
                        step = eye-datum
                        _,_,first,_ = tree.ray_cast(datum,step,step.length)
                        if first is not None:
                            record['crossed']+=1
                            record['first_surfaces'][owners[first]]+=1
                            record.setdefault('first_crossing_pose',[radius,ipd,sign,yaw,pitch,roll,shift])
                        source = Vector((eye.x,datum.y+125,eye.z))
                        hit,_,i,_ = tree.ray_cast(source,-Y,420)
                        if i!=None and owners[i].startswith('EjectionSeat_'):
                            gap = round(eye.y-hit.y,3)
                            record['pad_penetrations']+=int(gap<0)
                            record['min_pad_gap_mm']=min(record['min_pad_gap_mm'],gap)
                            if abs(yaw)==90 and group=='turn':
                                name = f'{seat}/{radius}/{ipd}/{yaw}/{sign}'
                                result['turn'][name]=gap
                        _,_,which,d = tree.find_nearest(eye)
                        if d<record['min_surface_mm']:
                            record.update(min_surface_mm=round(d,3),nearest=owners[which],
                                pose=[radius,ipd,sign,yaw,pitch,roll,shift])
                        for near in (3,40):
                            clip = clipped(tree,tris,owners,eye,right,up,forward,near,d,
                                           closest=not baseline and not group.endswith('stress') and near==40)
                            if clip:
                                record[f'clips_{near}']+=1
                                record['clip_surfaces'][clip[1]]+=1
                                if near==40 and not group.endswith('stress') and not baseline:
                                    if clip[0]<record.get('min_visible_depth_mm',40.001):
                                        record.update(min_visible_depth_mm=round(clip[0],4),
                                            depth_pose=[radius,ipd,sign,yaw,pitch,roll,shift])
    for row in result['sweep'].values():
        if row['min_pad_gap_mm']==999:
            row['min_pad_gap_mm']=None
    target = HERE/'_renders'/('eyes_original.json' if baseline else 'eyes.json')
    target.write_text(json.dumps(result,indent=2)+'\n','utf8')
    print('Mesh',quality)
    print('Sight',result['sight'])
    print('Station 1 horizon',result['aperture']['1/0/0'])
    print('Level binocular aperture',result['horizon'])
    blocked = {k:v for k,v in result['upper_dials'].items() if v['blocked']}
    print('Upper dial rays',sum(v['rays'] for v in result['upper_dials'].values()),'blocked',blocked)
    assert not blocked,blocked
    print('Crown',result['crown_mm'],'pad',result['pad_mm'])
    for k,v in result['sweep'].items():
        print(k,*(v[f] for f in ('eyes','pad_penetrations','min_surface_mm','min_pad_gap_mm','clips_3','clips_40','crossed')),v['pose'])
    if not baseline:
        assert quality['collapsed']==quality['collapsed_uv_on_live']==quality['coincident_tub_walls']==0,quality
        assert min(v for k,v in quality.items() if k.startswith('min_'))>.999,quality
        assert result['sight']['max_uv_error']<2e-6 and result['sight']['front_facing']
        for seat in (0,1):
            for group in ('turn','tilt','lean','shoulder'):
                row = result['sweep'][f'{seat}/{group}']
                assert row['pad_penetrations']==row['clips_3']==row['crossed']==0,(seat,group,row)
            assert result['sweep'][f'{seat}/turn']['clips_40']==0


if __name__=='__main__':
    baseline = '--baseline' in sys.argv
    directory = HERE/'_renders/archive/042b780' if baseline else HERE
    measure(directory/'f5f_2seat.glb',baseline)
