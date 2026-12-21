"""Exact solid-vertex welding and winding tests for the P-11 glTF stream.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
import re
import struct
from collections import defaultdict
from hashlib import sha256
import numpy as np

from solid_interior import enclosed, reduce_inside


def stream(doc,binary,index):
    a = doc['accessors'][index]
    v = doc['bufferViews'][a['bufferView']]
    assert 'byteStride' not in v
    start = v.get('byteOffset',0)+a.get('byteOffset',0)
    dtype = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
    return np.frombuffer(binary,dtype,offset=start,count=v['byteLength']//np.dtype(dtype).itemsize).reshape(a['count'],-1)


def closed_outward(points,triangles):
    """Weld position seams only for the topology test, without tolerance.
    Every oriented edge must have exactly one reverse and each separate shell
    must have strictly positive signed volume. Open or ambiguous skins stay two-sided.
    """
    _,ids = np.unique(points,axis=0,return_inverse=True)
    faces = ids.reshape(-1)[triangles]
    a,b = faces.ravel(),np.roll(faces,-1,axis=1).ravel()
    f,r = np.flatnonzero(a<b), np.flatnonzero(a>b)
    if len(f)!=len(r) or len(f)*2!=len(a):
        return False
    f = f[np.lexsort((a[f],b[f]))]
    r = r[np.lexsort((b[r],a[r]))]
    if (not np.array_equal(a[f],b[r]) or not np.array_equal(a[r],b[f]) or
            np.any((np.diff(a[f])==0)&(np.diff(b[f])==0))):
        return False
    roots = list(range(len(triangles)))
    def root(i):
        while roots[i]!=i:
            roots[i]=roots[roots[i]]
            i=roots[i]
        return i
    for i,j in zip((f//3).tolist(),(r//3).tolist()):
        roots[root(i)] = root(j)
    poly = points[triangles].astype('d')
    poly -= points.mean(axis=0,dtype='d')
    volume = np.einsum('ij,ij->i',np.cross(poly[:,0],poly[:,1]),poly[:,2])
    volumes = defaultdict(float)
    for i,v in enumerate(volume):
        volumes[root(i)]+=v
    return min(volumes.values())>1e-15


def fixed_panel_masks(doc,binary,mesh):
    """Share opaque enclosure proofs across the material slots of a rigid batch.

    Only the four fixed batches are eligible. Omit glass, displays and
    any alpha material. Never remove a draw or join material data. Keep
    these masks local to the mesh using those exact shielding triangles.
    """
    if mesh['name'] not in ('SM_Pilot_Panels','SM_Instructor_Panels',
                            'SM_Pilot_Fittings','SM_Instructor_Fittings'):
        return None
    groups = {}
    xyz = []
    for i,p in enumerate(mesh['primitives']):
        mat = doc['materials'][p['material']]
        if mat.get('alphaMode','OPAQUE')!='OPAQUE' or mat['name']=='OCS_HUD':
            continue
        v = stream(doc,binary,p['attributes']['POSITION'])
        faces = stream(doc,binary,p['indices']).reshape(-1,3)
        groups[i] = len(faces)
        xyz.append(v[faces])
    all_faces = np.concatenate(xyz).reshape(-1,3)
    protect,drop = enclosed(all_faces,np.arange(len(all_faces)).reshape(-1,3))
    removed = np.array(drop,dtype=int)
    result = {}
    start = 0
    for i,n in groups.items():
        mask = (removed>=start) & (removed<start+n)
        local = (removed[mask]-start).tolist()
        result[i] = (protect,local if len(local)<n else [])
        start += n
    return result


def corners(doc,binary,primitive):
    xyz = stream(doc,binary,primitive['attributes']['POSITION'])
    return xyz[stream(doc,binary,primitive['indices']).reshape(-1,3)]


def joined_shell(doc,binary,mesh):
    """A paint break can divide one solid across several material slots.

    Test only complete, rigid, untextured opaque meshes. Never weld
    across nodes, exclude a slot, or treat a printed face as a cap.
    """
    parts = mesh['primitives']
    if len(parts)<2:
        return False
    for pr in parts:
        mat=doc['materials'][pr['material']]
        if (mat.get('alphaMode','OPAQUE')!='OPAQUE' or mat['name'] in ('OCS_HUD','Silvered mirror')
                or 'targets' in pr or pr.get('mode',4)!=4
                or any(k.endswith('Texture') for obj in (mat,mat['pbrMetallicRoughness']) for k in obj)):
            return False
    points = np.concatenate([corners(doc,binary,pr) for pr in parts]).reshape(-1,3)
    return closed_outward(points,np.arange(len(points)).reshape(-1,3))


def assign_sides(doc,binary,proof):
    """Split a finish only when the same material serves both kinds of surface."""
    materials = doc['materials']
    protected = set(map(tuple,proof['closed']+proof['sealed']))
    by_material = defaultdict(list)
    joined,splits = [],[]
    for i,mesh in enumerate(doc['meshes']):
        parts=mesh['primitives']
        if any((i,j) not in protected for j in range(len(parts))) and joined_shell(doc,binary,mesh):
            joined.append(i)
            for j in range(len(parts)):
                if (i,j) not in protected:
                    proof['closed'].append([i,j])
                    protected.add((i,j))
        for j,pr in enumerate(parts):
            by_material[pr['material']].append((i,j))
    for k,uses in by_material.items():
        mat = materials[k]
        culled = [pair in protected for pair in uses]
        if not any(culled):
            assert mat.get('doubleSided'),mat['name']
            continue
        if all(culled):
            mat['doubleSided'] = False
            continue
        # The fixed Northrop valve, panel hardware and floor lamp mounts
        # have exact-name bindings. Keep those on their original slots.
        assert mat.get('alphaMode','OPAQUE')=='OPAQUE'
        primary_shell = mat['name']=='Northrop | Improved seat'
        mat['doubleSided'] = not primary_shell
        suffix = ' | Sheet' if primary_shell else ' | Shell'
        clone = dict(mat,name=mat['name']+suffix,doubleSided=primary_shell)
        splits.append([k,len(materials)])
        for (i,j),cull in zip(uses,culled):
            if cull!=primary_shell:
                if mat['name']=='F-2 hardware':
                    users = [n['extras'] for n in doc['nodes'] if n.get('mesh')==i]
                    assert users and all(u['ocs_control_kind']=='guard' and u['ocs_control_id'] for u in users)
                doc['meshes'][i]['primitives'][j]['material']=len(materials)
        materials.append(clone)
    # Bind each local containment proof to the precise oriented corners
    # that remain. The later pointer sweep has a separate replay.
    enclosed=[]
    for i,j in proof['sealed']:
        tri = corners(doc,binary,doc['meshes'][i]['primitives'][j])
        enclosed.append([i,j,sha256(tri.tobytes()).hexdigest()])
    proof['sidedness'] = dict(joined_meshes=joined,splits=splits,enclosed=enclosed)
    proof['closed_materials'] = sum(m['doubleSided'] is False for m in materials)


def verify_sides(doc,binary,proof):
    """Recheck actual final material slots and topology after all index changes."""
    audit = proof['sidedness']
    materials = doc['materials']
    names = {re.sub('[^a-zA-Z0-9-]','_',m['name']).casefold() for m in materials}
    assert len(names)==len(materials), 'Ambiguous Interchange material names'
    for a,b in audit['splits']:
        first,second = materials[a],materials[b]
        assert first['doubleSided'] is not second['doubleSided']
        assert second==dict(first,name=second['name'],doubleSided=second['doubleSided'])
    sealed = {(i,j):digest for i,j,digest in audit['enclosed']}
    needles = {(i,j) for i,j,_ in proof['needle_wells']['edits']}
    assert set(sealed)|needles==set(map(tuple,proof['sealed']))
    closed = set(map(tuple,proof['closed']))
    assert closed.isdisjoint(set(sealed)|needles)
    counts = [0,0]
    used = set()
    for i,mesh in enumerate(doc['meshes']):
        joined = i in audit['joined_meshes']
        if joined:
            assert joined_shell(doc,binary,mesh),mesh['name']
        for j,pr in enumerate(mesh['primitives']):
            mat = materials[pr['material']]
            pair = i,j
            used.add(pr['material'])
            single = pair in closed or pair in sealed or pair in needles
            assert mat['doubleSided'] is not single,(mesh['name'],mat['name'])
            if not single:
                continue
            assert mat.get('alphaMode','OPAQUE')=='OPAQUE' or mat['name']=='Amber acrylic'
            tri = corners(doc,binary,pr)
            if pair in sealed:
                assert sha256(tri.tobytes()).hexdigest()==sealed[pair],pair
            if pair in closed and not joined:
                assert closed_outward(tri.reshape(-1,3),np.arange(tri.size//3).reshape(-1,3)),pair
            counts[0]+=1
            counts[1]+=len(tri)
    assert len(used)==len(materials)
    assert sum(not m['doubleSided'] for m in materials)==proof['closed_materials']
    assert counts[0]==len(proof['closed'])+len(proof['sealed'])
    return dict(single_sided_primitives=counts[0],single_sided_triangles=counts[1])


def prepare(path):
    """After P-09 removal of unused UVs, remove exact duplicate solid corners.
    Prove enclosed interior removal within opaque geometry. Preserve every
    surviving attribute byte and node transform, plus relative triangle order.
    """
    raw = path.read_bytes()
    start = 20+struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:start])
    binary = memoryview(raw)[start+8:]
    original = dict(doc)
    views,data,accessors,indices = [],bytearray(),[],{}
    geometry = {}
    def store_view(payload,target=None):
        view = dict(buffer=0,byteLength=len(payload),byteOffset=len(data))
        if target:
            view['target']=target
        views.append(view)
        data.extend(payload)
        data.extend(bytes(-len(data)%4))
        return len(views)-1
    def store(old,values):
        source = original['accessors'][old]
        view = original['bufferViews'][source['bufferView']]
        assert not source.get('byteOffset',0)
        a = {k:v for k,v in source.items() if k!='bufferView'}
        a['count']=len(values)
        if source['count']!=len(values):
            for k,op in (('min',np.min), ('max',np.max)):
                if k in a:
                    a[k] = op(values,axis=0).tolist()
        payload = values.tobytes()
        key = (json.dumps(a,sort_keys=True),view.get('target'),payload)
        if key not in indices:
            a['bufferView'] = store_view(payload,view.get('target'))
            indices[key] = len(accessors)
            accessors.append(a)
        return indices[key]
    eligible = []
    welded = 0
    covered,shielded = [],[]
    for mesh_id,mesh in enumerate(doc['meshes']):
        masks = fixed_panel_masks(original,binary,mesh)
        for prim_id,pr in enumerate(mesh['primitives']):
            attrs = pr['attributes']
            mat = doc['materials'][pr['material']]
            opaque = mat.get('alphaMode','OPAQUE')=='OPAQUE' and mat['name']!='OCS_HUD'
            batch = mesh_id if masks is not None else None
            key = (tuple(sorted(attrs.items())),pr['indices'],opaque,batch)
            if key not in geometry:
                values = {k:stream(original,binary,v) for k,v in attrs.items()}
                idx = stream(original,binary,pr['indices'])
                if set(attrs)=={'POSITION','NORMAL'}:
                    # Compare all remaining float bits, including authored normal seams.
                    corners = np.hstack((values['POSITION'],values['NORMAL'])).view('u4')
                    _,first,inv = np.unique(corners,axis=0,return_index=True,return_inverse=True)
                    if len(first)!=len(corners):
                        order = np.argsort(first)
                        remap = np.argsort(order)[inv.reshape(-1)]
                        short = remap[idx].astype(idx.dtype)
                        for k,arr in values.items():
                            reduced = arr[first[order]]
                            assert np.array_equal(arr[idx],reduced[short])
                            values[k] = reduced
                        welded += len(corners)-len(first)
                        idx = short
                closed = closed_outward(values['POSITION'],idx.reshape(-1,3))
                summary = {}
                if opaque:
                    # A single-sided enclosure must remain valid independent of
                    # any other slot later trimmed by the visibility survey.
                    proof = masks[prim_id] if masks is not None and not closed else None
                    summary,values,idx = reduce_inside(values,idx,proof)
                    if summary:
                        summary['closed_before'] = bool(closed)
                        summary['scope'] = 'batch' if proof is not None else 'primitive'
                        closed = closed_outward(values['POSITION'],idx.reshape(-1,3))
                geometry[key] = ({k:store(attrs[k],v) for k,v in values.items()},
                                 store(pr['indices'],idx),closed,summary)
            attrs,pr['indices'],closed,summary = geometry[key]
            if summary:
                covered.append(dict(mesh=mesh['name'], primitive=prim_id, **summary))
            pr['attributes'] = attrs.copy()
            cull = closed and (opaque or mat['name']=='Amber acrylic')
            if cull:
                eligible.append([mesh_id,prim_id])
            elif summary.get('closed_before'):
                # Every deleted surface of a closed, opaque component lies strictly
                # inside a retained closed shell. Exterior rays hit the same front
                # faces. Keep this proof separate from actual closed topology.
                shielded.append([mesh_id,prim_id])
            if mat['name']=='Amber acrylic':
                assert closed, 'Landing gear wheel must be a closed solid'
    for im in doc['images']:
        view = original['bufferViews'][im['bufferView']]
        a = view.get('byteOffset',0)
        im['bufferView']=store_view(binary[a:a+view['byteLength']])
    doc.update(bufferViews=views,accessors=accessors,buffers=[dict(byteLength=len(data))])
    proof = dict(welded=welded,closed=eligible,inside=covered,sealed=shielded)
    assign_sides(doc,data,proof)
    header = json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(data),len(header),b'JSON')+
                     header+struct.pack('<I4s',len(data),b'BIN\0')+data)
    print('Welded solid corners',welded,'closed primitives',len(eligible))
    print('Protected by closed components',sum(r['saved'] for r in covered))
    return proof
