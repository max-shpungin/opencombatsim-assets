"""Concealed faces inside fixed structures and the two separate seats.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

This is sampled visibility, distinct from the solid winding proof. Survey
opaque, two-sided stationary structure in the assembled GLB. Never move
an object, use an instrument as a shield or cut into moving geometry.
All distances in glTF world millimetres (+Y up, +Z aft).
"""
from collections import Counter
import hashlib
import json
from math import cos, sin, tau, tan, radians
import struct

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import instrument_audit as ia
from mesh_contract import stream
from views import VIEWS, lean_views


FIXED = {'Pilot_Panels','Pilot_Fittings','Instructor_Panels','Instructor_Fittings',
         'WindscreenBow_Front','CockpitTub_Front','CockpitTub_Rear','Intercockpit_Bulkhead'}
SEATS = {'EjectionSeat_Front','EjectionSeat_Rear'}
OMIT = ('glass','clear','crystal','acrylic','ocs_hud','amber','screen','lens','aoa dome',
        'mirror','sapphire','transparent','diffuser','shutter','light guide')
INITIAL = ((16,.012),(12,.16),(12,.49),(10,1),(8,2.4))
OFFSET = ((17,.006),(15,.115),(13,.33),(11,.68),(9,1.36),(7,3.16))
EXTENT = 2600.


def serial(doc,blob):
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    return (struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(blob),len(header),b'JSON')+
            header+struct.pack('<I4s',len(blob),b'BIN\0')+blob)


def scenery(doc,model,proof):
    """Only allow non-animated top-level structures with private mesh records."""
    guarded = set(map(tuple,proof['closed']+proof['sealed']))
    users = Counter(n['mesh'] for n in doc['nodes'] if 'mesh' in n)
    rows = Counter()
    by_name = {n['name']:n for n in doc['nodes']}
    parent = {doc['nodes'][k]['name']:n['name'] for n in doc['nodes'] for k in n.get('children',[])}
    owner = {}
    fixed = np.zeros(len(model.tri),bool)
    seat = np.zeros_like(fixed)
    begin = 0
    for p in model.parts:
        key = p.node
        mi = by_name[key]['mesh']
        pi = rows[key]
        rows[key] += 1
        pr = doc['meshes'][mi]['primitives'][pi]
        mat = doc['materials'][pr['material']]
        assert mat['name']==p.material
        group = slice(begin,begin+len(p.faces))
        begin = group.stop
        if key not in FIXED|SEATS or (mi,pi) in guarded or users[mi]!=1:
            continue
        assert not p.drive
        name = key
        while name:
            props = by_name[name].get('extras',{})
            assert not any(k in props for k in ('ocs_control_id','ocs_instrument','ocs_canopy_law',
                                                  'ocs_grip_driver','ocs_slide_driver')),key
            name = parent.get(name)
        if mat.get('alphaMode','OPAQUE')!='OPAQUE' or not mat.get('doubleSided'):
            continue
        if any(token in p.material.lower() for token in OMIT):
            continue
        assert (mi,pi) not in owner
        owner[mi,pi] = (key,group)
        (seat if key in SEATS else fixed)[group] = True
    assert begin==len(model.tri)
    # In this assembly both seat bodies can be completely covered
    # by the earlier closed-shell proof. Do not touch them in that case.
    assert FIXED|SEATS <= by_name.keys()
    for name in FIXED|SEATS:
        mi = by_name[name]['mesh']
        assert any((mi,i) in owner or (mi,i) in guarded
                   for i,p in enumerate(doc['meshes'][mi]['primitives'])),name
    assert all((mi,pi) not in guarded for mi,pi in owner)
    return owner,fixed,seat


def group(mask,t):
    ix = np.flatnonzero(mask)
    return BVHTree.FromPolygons(t[ix].reshape(-1,3).tolist(),
             np.arange(len(ix)*3).reshape(-1,3).tolist(),all_triangles=True),ix


def broad(t,mask,candidates,rings):
    """Two hemispheres from seven sites, including near-tangent rays."""
    tree,_ = group(mask,t)
    result = np.zeros(len(t),bool)
    pairs = [(cos(tau*i/n),sin(tau*i/n),z) for n,z in rings for i in range(n)]
    eyes = [Vector(e+s) for e in ia.EYES for s in
            ((0,0,0),(-240,0,0),(240,0,0),(0,125,-125),(0,0,-270),(0,0,270))]
    for i in np.flatnonzero(candidates):
        a,b,c = map(Vector,t[i])
        n = (b-a).cross(c-a).normalized()
        centre = (a+b+c)/3
        shift = n*.003
        if (tree.ray_cast(centre+shift,n,EXTENT)[0] is None or
                tree.ray_cast(centre-shift,-n,EXTENT)[0] is None):
            continue
        if any(tree.ray_cast(eye,centre-eye,(eye-centre).length-.08)[0] is None for eye in eyes):
            continue
        u = n.orthogonal().normalized()
        v = n.cross(u)
        rays = [n]+[(u*x+v*y+n*z).normalized() for x,y,z in pairs]
        both = [(rays,shift),([-d for d in rays],-shift)]
        points = [centre]+[s.lerp(centre,.0002) for s in (a,b,c,(a+b)/2,(b+c)/2,(c+a)/2)]
        if all(tree.ray_cast(o,d,EXTENT)[0] is not None
               for pt in points for directions,delta in both for o in (pt+delta,) for d in directions):
            result[i] = True
    return result

def viewpoints():
    views = {**VIEWS,**lean_views()}
    views['port_sill'] = ('Port sill',(-358,166,75),(-50,-168,-40),51)
    return views


def observations(model):
    # The 100-degree square has near corners under 79 mm from the
    # eye at 40 mm. Check rays to every eligible face in every direction.
    margins = {}
    for origin in ia.EYES:
        for x in ia.OFFSETS:
            margins[tuple(origin+[x,0,0])] = 80.
        for z in (-225,-95,0,170,332):
            for x in (-305,0,305):
                for y in (-225,0,188):
                    margins[tuple(origin+[x,y,z])] = 80.
    # Additional origins near each reflective surface. These do not rely
    # on the current angle or state of the mirror, light or canopy.
    for part in model.parts:
        if part.material!='Silvered mirror':
            continue
        for sign in (-1,1):
            pts = part.xyz[part.xyz[:,0]*sign>0]
            if not len(pts):
                continue
            middle = pts.mean(0)
            for p in [middle,*[pts[np.argmax((pts-middle)@d)] for d in
                       ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(1,1,0),(-1,-1,0))]]:
                margins[tuple(p)] = 12.
    for key,(label,(x,y,z),aim,angle) in viewpoints().items():
        pos = (x,z,-y)
        margins[pos] = max(80. if key.startswith('lean_') else 10.,margins.get(pos,0.))
    return [(np.array(eye),margin) for eye,margin in margins.items()]


def observer(t,opaque,candidates,eyes):
    """For every site on every surviving candidate, preserve one
    opaque blocker between the source and the extended near plane.
    Keep the nearest hit even if it would otherwise be a candidate.
    If the ray is unobstructed, keep the entire target triangle.
    """
    if not np.any(candidates):
        return candidates.copy(),np.zeros_like(candidates),0
    tree,ix = group(opaque,t)
    hidden = candidates.copy()
    reached = np.zeros_like(hidden)
    n = 0
    for turn in (1,2,3,0,4,5,6):
        idx = np.flatnonzero(hidden)
        a = t[idx]
        centre = a.mean(1)
        if turn==0:
            q = centre
        elif turn<=3:
            q = a[:,turn-1]
        else:
            q = (a[:,turn-4]+a[:,(turn-3)%3])*.5
        q = q+.0002*(centre-q)
        for eye,margin in eyes:
            d = q-eye
            dist = np.linalg.norm(d,axis=1)
            delta = d/np.maximum(dist[:,None],.00001)
            starts = eye+margin*delta
            probes = zip(starts.tolist(),delta.tolist(),(dist-margin-.002).tolist())
            first = [tree.ray_cast(a,b,r)[2] if r>0 else None for a,b,r in probes]
            ids = np.fromiter((i if i is not None else -1 for i in first),np.int64,len(idx))
            reached[ix[ids[ids>=0]]] = True
            hidden[idx[ids<0]] = False
            n += len(idx)
            use = hidden[idx]&~reached[idx]
            if not use.all():
                idx,q = idx[use],q[use]
        hidden[reached] = False
    return hidden,reached,n


def eye_envelope(t,mask):
    """Exclude anything reached within the 40 mm test frustum bounding
    sphere, including out-of-bounds and neck-height sensitivity probes.
    """
    from verify_eyes import NECK, IPDS, X, Y, Z, cases
    from mathutils import Matrix
    tree,index = group(mask,t)
    checked = 0
    keep = np.zeros(len(t),bool)
    for height,lean in ((0,0),(45,0),(75,0),(90,0),(90,15)):
        for radius in NECK:
            for ipd in IPDS:
                for group_name,yaw,pitch,roll,shift in cases():
                    if height and group_name.endswith('stress'):
                        continue
                    f = (Matrix.Rotation(radians(-yaw),3,'Z') @ Matrix.Rotation(radians(pitch),3,'X')
                         @ Matrix.Rotation(radians(roll),3,'Y'))
                    right,forward,up = (f@a for a in (X,Y,Z))
                    mid = Vector(shift)+radius*(forward-Y)+height*(up-Z)
                    if group_name=='tilt':
                        mid += lean*Y
                    for sign in (-1,1):
                        x,y,z = mid+right*(sign*ipd/2)
                        for station in ia.EYES:
                            eye = Vector(station+[x,z,-y])
                            for _,_,i,_ in tree.find_nearest_range(eye,80):
                                keep[index[i]] = True
                            checked += 1
    return keep,checked


def raster(t,opaque,proposed):
    """Veto direct views through very small openings, including open covers.

    No control, window, hood, dial, lamp, mirror or moving item is in
    this view of the installation. The two seat frames are present.
    """
    scene,indices = group(opaque,t)
    rows = []
    for name,(_,eye,aim,fov) in viewpoints().items():
        start = Vector((eye[0],eye[2],-eye[1]))
        look = (Vector((aim[0],aim[2],-aim[1]))-start).normalized()
        right = look.cross(Vector((0,1,0))).normalized()
        up = right.cross(look)
        pitch = tan(radians(fov/2))/108
        grid = [up*((j+.5)*pitch) for j in range(-108,108)]
        initial = proposed.sum()
        for i in range(-162,162):
            ray = look+right*((i+.5)*pitch)
            for y in grid:
                j = scene.ray_cast(start,ray+y)[2]
                if j is not None:
                    proposed[indices[j]] = False
        if proposed.sum()<initial:
            rows.append((name,int(initial-proposed.sum())))
    return rows
def bearings(t):
    """The bores are behind the quadrant lip. Preserve even wholly invisible
    walls that hold the flap journals and radar-wheel spindle in each seat.
    """
    lo,hi = np.min(t,axis=1),np.max(t,axis=1)
    result = np.zeros(len(t),bool)
    for datum in ia.EYES:
        for offset,extent in (((-404.5,-469.,-322.),(4.08,6.95,6.95)),
                              ((-395.,-473.878,-219.7595),(5.30,2.05,2.05))):
            centre = datum+offset
            hit = np.all((lo<=centre+extent)&(hi>=centre-extent),axis=1)
            assert np.any(hit)
            result |= hit
    return result



def mount_landings(model,candidate):
    """Keep hidden bearing surfaces even when no sight line reaches them.

    Preserve five millimetres around each movable centre, the full guard
    pin and both axial collars on each pedal. Use world-space boxes on
    the original indexed triangles, including both ends of each journal.
    """
    t = model.tri
    ids = np.flatnonzero(candidate)
    lo,hi = np.min(t[ids],1),np.max(t[ids],1)
    protect = np.zeros(len(ids),bool)
    guards = pedals = 0
    for node in model.nodes:
        e = node.get('extras',{})
        key = e.get('ocs_control_id')
        if not key or e['ocs_control_kind']=='indicator_lamp':
            continue
        origin = 1000*model.transforms[node['name']][:3,3]
        points = [(origin,(5.,5.,5.))]
        if e['ocs_control_kind']=='guard':
            points.append((origin,(11.5,5.1,5.1)))
            guards += 1
        if '_rudder_pedal_' in key and key.endswith(('_l','_r')):
            points.extend((origin+[x,0.,0.],(6.,10.,10.)) for x in (-98.,98.))
            pedals += 1
        for center,d in points:
            protect |= ((lo<=center+d)&(hi>=center-d)).all(1)
    # Both flanks of the mounting ridge must survive the second trim.
    # Select only the contact facets, in each seat's local pocket.
    for seat,y in ((0,356.),(0,477.),(1,426.)):
        center=ia.EYES[seat]+(-448.38,-461.08,-y)
        d=(.13,4.1,42.5)
        protect |= ((lo>=center-d)&(hi<=center+d)).all(1)
    assert pedals==4 and guards>=11
    return ids[protect]


def carrier_webs(model, candidate):
    """Keep the full backing web of each vertical carrier, under the fittings.

    The closed interior pass can already have removed front surfaces
    under screws and lightplates. The back and the 2.2 mm folded ends
    still seal the bay when those individual fittings are absent.
    """
    kept = []
    for j,p in enumerate(model.parts):
        if p.node not in ('Pilot_Panels','Instructor_Panels') or p.material!='FS_36231_DARK_GULL_GRAY':
            continue
        seat = int(p.node=='Instructor_Panels')
        ids = np.flatnonzero((model.owner==j) & candidate)
        triangles = model.tri[ids]-ia.EYES[seat]
        height = triangles[:,:,1]
        depth = -triangles[:,:,2]
        # Both webs extend from 687 to 709 mm forward of the eye.
        # Include the seams and returns, with a 1 mm allowance for fits.
        web = ((height.max(1)<=-398.) & (depth.min(1)>=686.) & (depth.max(1)<=710.))
        kept.extend(ids[web])
    return np.asarray(kept, dtype=int)


def inspect_structure(model,owner,fixed,seat):
    t = model.tri
    eyes = observations(model)
    retain = bearings(t)
    candidate = broad(t,fixed,fixed&~retain,INITIAL)
    candidate |= broad(t,fixed|seat,seat&~retain,INITIAL)
    print('Interior candidates',int(candidate.sum()),flush=True)
    # Stagger the azimuth and elevations. Exclude *all* candidates from
    # the shielding set. Never use either seat to cull part of the tub.
    test = broad(t,fixed&~candidate,candidate&fixed,OFFSET)
    test |= broad(t,(fixed|seat)&~candidate,candidate&seat,OFFSET)
    print('Retained angular shields',int(test.sum()),flush=True)
    near,checked = eye_envelope(t,test)
    test &= ~near
    first,guard,n = observer(t,fixed,test&fixed,eyes)
    second,seen,m = observer(t,fixed|seat,test&seat,eyes)
    proposed = (first|second)&~guard&~seen
    assert not (proposed & (guard|seen|near|retain)).any()
    print('Retained lines to all origins',int(proposed.sum()),n+m,flush=True)
    restored = raster(t,fixed|seat,proposed)
    journals = mount_landings(model,proposed)
    proposed[journals] = False
    webs = carrier_webs(model,proposed)
    proposed[webs] = False
    counts = Counter()
    edits = []
    for (mi,pi),(name,selection) in owner.items():
        local = proposed[selection]
        if not local.any() or local.all():
            proposed[selection] = False
            continue
        counts[name] += int(local.sum())
        edits.append((mi,pi,np.flatnonzero(local).tolist()))
    print('Unseen faces',sum(counts.values()),flush=True)
    assert sum(counts.values())==int(proposed.sum())
    report = dict(initial=int(candidate.sum()),retained_shields=int(test.sum()+near.sum()),
                  mechanical_preserved=int(retain.sum()),head_positions=checked,near_preserved=int(near.sum()),
                  additional_mount_faces=len(journals), carrier_faces=len(webs),
                  radial_limit_mm=EXTENT,eyes=len(eyes),direct_samples=n+m,
                  sites=7,hemispheres=2,directions_per_side=[1+sum(i for i,j in ring)
                                                            for ring in (INITIAL,OFFSET)],
                  grid_views=len(viewpoints()),grid_rays=324*216*len(viewpoints()),
                  grid_restored=restored,by_node=counts,removed=int(proposed.sum()))
    return edits,report


def recode(doc,blob,edits):
    """Rebuild the packed views. Do not touch individual triangle corners.

    Existing meshes can share streams even if one has been trimmed. Resolve
    the new index order per primitive and intern the edited views again.
    """
    data = bytearray()
    old = dict(doc)
    interned = {}
    views,accessors = [],[]
    change = {(i,j):np.array(drop,dtype='i4') for i,j,drop in edits}
    saved = 0

    def store(payload,target=None):
        info = dict(byteOffset=len(data),byteLength=len(payload),buffer=0)
        if target:
            info['target'] = target
        views.append(info)
        data.extend(payload)
        data.extend(bytes(-len(data)%4))
        return len(views)-1

    def intern(i,a,indices=False):
        source = old['accessors'][i]
        view = old['bufferViews'][source['bufferView']]
        target = view.get('target')
        assert not source.get('byteOffset')
        header = {k:v for k,v in source.items() if k!='bufferView'}
        if len(a)!=header['count']:
            header['count'] = len(a)
            for k,fn in (('min',np.min),('max',np.max)):
                if k in header:
                    header[k] = fn(a,axis=0).tolist()
        # For FLOAT bounds, emit the shortest decimals resolving to the
        # exact same 32-bit values. No change to binary data or transforms.
        if source['componentType']==5126:
            for k,fn in (('min',np.min),('max',np.max)):
                if k in header:
                    value=np.asarray(header[k],dtype='<f4')
                    assert np.array_equal(value,fn(a,axis=0))
                    header[k]=[float(str(x)) for x in value]
                    assert np.asarray(json.loads(json.dumps(header[k])),dtype='<f4').tobytes()==value.tobytes()
        if indices:
            assert a.shape[1]==1 and source['type']=='SCALAR'
            if a.max()<255:
                # 255 must stay unused. It is a primitive-restart index.
                compact = a.astype('u1')
                assert np.array_equal(compact,a)
                a = compact
                header['componentType'] = 5121
        payload = a.tobytes()
        key = (json.dumps(header,sort_keys=True),target,payload)
        if key not in interned:
            header['bufferView'] = store(payload,target)
            interned[key] = len(accessors)
            accessors.append(header)
        return interned[key]

    for mi,mesh in enumerate(doc['meshes']):
        for pi,pr in enumerate(mesh['primitives']):
            attrs = pr['attributes']
            source = {k:stream(old,blob,v) for k,v in attrs.items()}
            idx = stream(old,blob,pr['indices'])
            assert idx.shape[1]==1
            if (mi,pi) in change:
                triangles = idx.reshape(-1,3)
                selected = np.delete(triangles,change[mi,pi],axis=0).reshape(-1)
                assert len(selected)>0
                keep,new = np.unique(selected,return_inverse=True)
                saved += len(source['POSITION'])-len(keep)
                idx = new.astype(idx.dtype).reshape(-1,1)
                for key,values in source.items():
                    a = values[keep]
                    assert values[selected].tobytes()==a[idx[:,0]].tobytes()
                    source[key] = a
            pr['attributes'] = {k:intern(attrs[k],v) for k,v in source.items()}
            pr['indices'] = intern(pr['indices'],idx,True)
    for image in doc['images']:
        view = old['bufferViews'][image['bufferView']]
        start = view.get('byteOffset',0)
        image['bufferView'] = store(blob[start:start+view['byteLength']])
    doc.update(accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(data))])
    return data,saved


def retain_panel_returns(doc, blob, edits, retain):
    """Protect fine grooves and the outer cheek joints on both stations.

    Ray and centre-sample tests alone did not cover the same silhouettes
    on the two tested rasterizers. Keep the whole slot lining and both
    sides of each panel-to-tub joint, including any spanning triangle.
    Coordinates are local glTF metres, so the same box applies aft.
    """
    count = len(retain)
    for mi, pi, ids in edits:
        prim = doc['meshes'][mi]['primitives'][pi]
        name = doc['materials'][prim['material']]['name']
        if name == 'Deep slots':
            retain.update((mi, pi, k) for k in ids)
        elif name == 'F5E | Gull gray - castings and trim':
            pos = stream(doc, blob, prim['attributes']['POSITION'])
            tri = stream(doc, blob, prim['indices']).reshape(-1, 3)
            x, y, z = pos[tri[ids]].transpose(2, 0, 1)
            lateral = (np.ptp(x, axis=1) < .000001) & (abs(x).min(1) >= .43499)
            joint = ((y.max(1) >= -.30) & (y.min(1) <= -.22) &
                     (z.min(1) <= -.58) & (z.max(1) >= -.68))
            retain.update((mi, pi, ids[k]) for k in np.flatnonzero(lateral & joint))
    return len(retain) - count


def edge_veto(doc,blob,model,owner,edits,survey,out):
    """An extra veto at native review resolution using the local offline viewer.

    Preserve ambiguous depths. Do not use a seat to hide a shell, moving
    assemblies to hide a panel, or one candidate to hide a retained face.
    Compare public GLB and private input again in verify_visibility.py.
    """
    from pathlib import Path
    import subprocess

    proposed = {(i,j):q for i,j,q in edits}
    ranges = [[],[]]
    buffers = []
    corner = 0
    legend = []
    for (i,j),(name,_) in owner.items():
        if name in SEATS:
            # Keep the seat frames intact, including hidden mating faces.
            continue
        transform = model.transforms[name]
        assert np.array_equal(transform[:3,:3],np.eye(3))
        offset = transform[:3,3].tolist()
        pr = doc['meshes'][i]['primitives'][j]
        pos = stream(doc,blob,pr['attributes']['POSITION'])
        faces = stream(doc,blob,pr['indices']).reshape(-1,3)
        assert pos.dtype==np.dtype('<f4')
        selected = np.zeros(len(faces),bool)
        selected[proposed.get((i,j),[])] = True
        for layer,use in enumerate((~selected,selected)):
            if not use.any():
                continue
            points = pos[faces[use]].reshape(-1,3)
            data = np.zeros((len(points),7),dtype='<f4')
            data[:,:3] = points
            if layer:
                start = len(legend)
                legend.extend((i,j,k) for k in np.flatnonzero(use).tolist())
                ids = np.arange(start,len(legend))
                a,b = ids%64,(ids//64)%64
                high = ids//4096
                code = np.column_stack((a,b,high*4+(ids*23+b*5+high)%4,np.full_like(a,63)))
                data[:,3:] = np.repeat(code,3,axis=0)*(4./255)
            ranges[layer].append((corner,len(points),offset))
            buffers.append(data.tobytes())
            corner += len(points)
    assert len(legend)<=65536, 'Sixteen-bit edge code overflow'
    raw = b''.join(buffers)
    from flood_mounts import mounts
    plan = dict(input_sha256=model.hash,ranges=ranges,cameras=viewpoints(),mounts=mounts(model),
                count=len(legend),payload=hashlib.sha256(raw).hexdigest())
    source = json.dumps(plan,separators=(',',':')).encode()
    (out/'edge_probes.json').write_bytes(source)
    (out/'edge_probes.bin').write_bytes(raw)
    subprocess.run(['node',Path(__file__).with_name('capture.mjs'),'--guard-edges'],check=True)
    report = json.loads((out/'edge_protection.json').read_bytes())
    assert report['plan']==hashlib.sha256(source).hexdigest()
    stats = report['stats']
    assert stats['depth']>=24 and stats['samples']==4
    normal,margin = stats['passes']
    assert not normal['biased'] and margin['biased']
    assert normal['frames']==margin['frames']==len(viewpoints())+216+27
    extra = stats['secondary']
    assert extra['pupils']==36 and extra['contacts']['frames']==margin['frames']+36
    assert extra['sun']['frames']==5
    assert extra['floods']['frames']==12 and extra['utility']['frames']==188
    assert extra['reflections']['frames']==sum(extra['lenses']) and min(extra['lenses'])>0
    added = sum(extra[k]['additional'] for k in ('sun','floods','utility','contacts','reflections'))
    assert len(set(report['protect']))==stats['retained']==extra['retained']==margin['retained']+added
    assert all(0<=index<len(legend) for index in report['protect'])
    retain = {legend[index] for index in report['protect']}
    survey['panel_returns'] = retain_panel_returns(doc,blob,edits,retain)
    result = []
    by_node = Counter()
    for i,j,ids in edits:
        name = owner[i,j][0]
        if name in SEATS:
            continue
        cut = [k for k in ids if (i,j,k) not in retain]
        if cut:
            result.append((i,j,cut))
            by_node[name] += len(cut)
    assert sum(by_node.values())+len(retain)==len(legend)
    survey.update(before_edge_test=survey['removed'],edge_test=stats,
                  by_node=by_node,removed=sum(by_node.values()))
    print('Protected edges',len(retain),'final candidates',survey['removed'],flush=True)
    return result


def refine(doc,blob,proof,out):
    """Retain a full, uncut comparison snapshot for independent review."""
    doc['buffers'][0]['byteLength'] = len(blob)
    src = serial(doc,blob)
    model = ia.Export(src,read_art=False)
    (out/'before_visibility.glb').write_bytes(src)
    owner,fixed,seat = scenery(doc,model,proof)
    edits,survey = inspect_structure(model,owner,fixed,seat)
    edits = edge_veto(doc,blob,model,owner,edits,survey,out)
    survey['input_sha256'] = model.hash
    survey['primitives'] = len(edits)
    survey['vertices_before'] = sum(len(p.xyz) for p in model.parts)
    packed,survey['removed_vertices'] = recode(doc,blob,edits)
    survey['unshared_bytes_saved'] = int(len(blob)-len(packed))
    survey['indices8'] = sum(a['componentType']==5121 for a in doc['accessors'])
    (out/'visibility.json').write_text(json.dumps(dict(survey=survey,edits=edits),indent=1)+'\n','utf8')
    proof['survey'] = survey
    return packed
