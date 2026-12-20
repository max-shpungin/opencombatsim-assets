"""Exact solid-vertex welding and winding tests for the P-11 glTF stream.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
import struct
from collections import defaultdict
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
    eligible,by_material = [],defaultdict(list)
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
                    proof = masks[prim_id] if masks is not None else None
                    summary,values,idx = reduce_inside(values,idx,proof)
                    if summary:
                        summary['closed_before'] = bool(closed)
                        summary['scope'] = 'batch' if masks is not None else 'primitive'
                        closed = closed_outward(values['POSITION'],idx.reshape(-1,3))
                geometry[key] = ({k:store(attrs[k],v) for k,v in values.items()},
                                 store(pr['indices'],idx),closed,summary)
            attrs,pr['indices'],closed,summary = geometry[key]
            if summary:
                covered.append(dict(mesh=mesh['name'], primitive=prim_id, **summary))
            pr['attributes'] = attrs.copy()
            cull = closed and (mat.get('alphaMode')!='BLEND' or mat['name']=='Amber acrylic')
            by_material[pr['material']].append(cull)
            if cull:
                eligible.append([mesh_id,prim_id])
            elif summary.get('closed_before'):
                # Every deleted surface of a closed, opaque component lies strictly
                # inside a retained closed shell. Exterior rays hit the same front
                # faces. Keep this proof separate from actual closed topology.
                shielded.append([mesh_id,prim_id])
            if mat['name']=='Amber acrylic':
                assert closed, 'Landing gear wheel must be a closed solid'
    for index,flags in by_material.items():
        if all(flags):
            doc['materials'][index]['doubleSided'] = False
    for im in doc['images']:
        view = original['bufferViews'][im['bufferView']]
        a = view.get('byteOffset',0)
        im['bufferView']=store_view(binary[a:a+view['byteLength']])
    doc.update(bufferViews=views,accessors=accessors,buffers=[dict(byteLength=len(data))])
    header = json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(data),len(header),b'JSON')+
                     header+struct.pack('<I4s',len(data),b'BIN\0')+data)
    print('Welded solid corners',welded,'closed primitives',len(eligible))
    proof = dict(welded=welded,closed=eligible,closed_materials=sum(all(f) for f in by_material.values()))
    proof['inside'] = covered
    proof['sealed'] = shielded
    print('Protected by closed components',sum(r['saved'] for r in covered))
    return proof
