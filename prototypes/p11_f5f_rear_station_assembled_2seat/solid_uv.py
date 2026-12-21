"""Give untextured fittings a stable basis for Interchange tangent generation.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path
import struct
import numpy as np


def project(points, faces):
    # Choose the least edge-on view of the worst triangle. No image samples
    # these coordinates, so different parts can overlap in the same chart.
    tri = points[faces]
    normals = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    length = np.linalg.norm(normals,axis=1)
    live = length>1e-14
    normals = normals[live]/length[live,None]
    i = np.arange(64)+.5
    z = i/64
    a = i*np.pi*(3-5**.5)
    r = np.sqrt(1-z*z)
    axes = np.column_stack([np.cos(a)*r,np.sin(a)*r,z])
    axis = axes[np.abs(normals @ axes.T).min(axis=0).argmax()]
    u = np.cross(axis,[0,0,1])
    u /= np.linalg.norm(u)
    uv = (points-points.mean(axis=0)) @ np.stack((u,np.cross(axis,u))).T
    return (uv/np.ptp(uv,axis=0).max()).astype('<f4')


def compact_basis(uv, faces):
    """Preserve UV winding for untextured, isotropic surfaces.

    The input is the projected placeholder UV stream. Rescale only connected
    islands uniformly, retaining handedness and the assembled vertex count.
    The check covers normalized U16 and half storage after GPU decoding.
    Never call this for a texture, dynamic viewport or authored UV set.
    """
    def area(x, f):
        a,b,c = x[f].transpose(1,0,2)
        u,v = b-a,c-a
        return u[:,0]*v[:,1]-u[:,1]*v[:,0]

    parent = list(range(len(uv)))

    def link(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a,b,c in faces.tolist():
        i = link(a)
        parent[link(b)] = i
        parent[link(c)] = i
    roots = np.array([link(i) for i in range(len(uv))])
    minima = np.full((len(uv),2), np.inf)
    peaks = -minima
    np.minimum.at(minima,roots,uv)
    np.maximum.at(peaks,roots,uv)
    span = np.maximum(1.e-18,(peaks-minima).max(1)[roots])
    coords = [(uv-minima[roots])/span[:,None], (peaks[roots]-uv)/span[:,None]]
    orientation = area(uv.astype('d'), faces)
    assert (orientation != 0).all()
    best, best_error = None, np.inf
    # Translation and an optional half turn put the thin returns close to
    # the origin where float16 has finer spacing. Use deterministic offsets.
    for step in range(256):
        pad = .18*((step*53)%251)/251
        offset = pad*np.array(((step*139%233)/233, (step*47%211)/211))
        projected = coords[step%2]
        packed = np.rint(((1-pad)*projected+offset)*65535).astype('<u2')
        exact = packed.astype('f4')/65535
        half = exact.astype('f2').astype('f4')
        after = area(exact,faces)
        gpu = area(half,faces)
        if (after*orientation<=0).any() or (gpu*orientation<=0).any():
            continue
        scale = (span[faces[:,0]]/(1-pad))**2
        error = (np.max(abs(np.log(after/orientation*scale))) +
                 .03*np.max(abs(np.log(gpu/orientation*scale))))
        if error < best_error:
            best, best_error = packed, error
        if best_error<.18:
            break
    if best is None:
        raise ValueError("No orientation-safe basis for this set of solid faces")
    return best


def preserve_corners(uv, faces):
    """Keep the tub's small fillets oriented after UE packs the UVs into half floats."""
    def area(v):
        a,b = v[:,1]-v[:,0],v[:,2]-v[:,0]
        return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    orig = uv.copy()
    def failures():
        packed = uv.astype('f2').astype('f4')
        return np.flatnonzero(area(orig[faces])*area(packed[faces])<=0)
    bad = failures()
    while len(bad):
        # Move a corner across its nearest rounding boundary, always by
        # less than half a texel. Test incident faces on both sides.
        options = []
        for i in np.unique(faces[bad]):
            for k in (0,1):
                v = orig[i,k]
                rounded = np.float16(v)
                for direction in (-1,1):
                    adjacent = np.nextafter(rounded,np.float16(direction*np.inf))
                    step = .5*(float(rounded)+float(adjacent))-v+direction*1e-7
                    if abs(step)<.5/2048:
                        options.append((abs(step),i,k,v+step))
        for _,i,k,value in sorted(options):
            saved = uv[i,k]
            uv[i,k] = value
            remaining = failures()
            if len(remaining)<len(bad):
                bad = remaining
                break
            uv[i,k] = saved
        else:
            raise ValueError('Tub UV precision: unresolved corners')
    print('Half precision tub UVs',np.count_nonzero(orig!=uv),'adjustments')


def capture_sight(path):
    """Read the actual exported display island, before packing shared hardware."""
    raw = path.read_bytes()
    end = 20+struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:end])
    node, = [n for n in doc['nodes'] if n['name']=='OpticalSight_CombinerGlass']
    pr, = [p for p in doc['meshes'][node['mesh']]['primitives']
           if doc['materials'][p['material']]['name']=='OCS_HUD']
    def values(key, width):
        acc = doc['accessors'][pr['attributes'][key]]
        view = doc['bufferViews'][acc['bufferView']]
        assert 'byteStride' not in view and acc['componentType']==5126
        start = end+8+view.get('byteOffset',0)+acc.get('byteOffset',0)
        return np.frombuffer(raw,'<f4',acc['count']*width,start).reshape(-1,width).copy()
    vertices, uv = values('POSITION',3), values('TEXCOORD_0',2)
    # The plate inclines at 40 degrees. It is the frontal aperture, not
    # the slant length of the glass, that spans the 146 x 110 mm display.
    expected = np.column_stack((.5+vertices[:,0]/.146,1-vertices[:,1]/.110))
    assert np.max(abs(uv-expected))<2e-6
    assert np.allclose(uv.min(0),[0,0]) and np.allclose(uv.max(0),[1,1])
    return vertices, uv


def pack(path, display, geometry):
    raw = path.read_bytes()
    end = 20+struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:end])
    blob = bytearray(raw[end+8:])

    def read(idx,width):
        acc = doc['accessors'][idx]
        view = doc['bufferViews'][acc['bufferView']]
        offset = view.get('byteOffset',0)+acc.get('byteOffset',0)
        dtype = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[acc['componentType']]
        assert 'byteStride' not in view
        return np.frombuffer(raw,dtype,count=acc['count']*width,offset=end+8+offset).reshape(-1,width)

    groups = {}
    for mesh in doc['meshes']:
        for pr in mesh['primitives']:
            attrs = pr['attributes']
            if mesh['name'].startswith('SM_CockpitTub_'):
                acc = doc['accessors'][attrs['TEXCOORD_0']]
                offset = doc['bufferViews'][acc['bufferView']]['byteOffset']+acc.get('byteOffset',0)
                uv = read(attrs['TEXCOORD_0'],2).copy()
                preserve_corners(uv,read(pr['indices'],1).reshape(-1,3))
                blob[offset:offset+uv.nbytes] = uv.tobytes()
            if 'TEXCOORD_0' not in attrs:
                mat = doc['materials'][pr['material']]
                assert not any(k.endswith('Texture') for obj in (mat,mat['pbrMetallicRoughness']) for k in obj)
                groups.setdefault(attrs['POSITION'],[]).append(pr)
    for position,prims in groups.items():
        points = read(position,3).astype('d')
        faces = np.concatenate([read(i,1) for i in sorted({pr['indices'] for pr in prims})]).reshape(-1,3)
        if any(doc['materials'][p['material']]['name']=='OCS_HUD' for p in prims):
            assert len(prims)==1 and np.array_equal(points,display[0])
            uv = display[1]
            chart = dict(componentType=5126)
        else:
            # The shader never fetches these UVs. Interchange needs a
            # non-degenerate tangent basis even for a flat material.
            assert all('TANGENT' not in p['attributes'] for p in prims)
            uv = compact_basis(project(points,faces),faces)
            chart = dict(componentType=5123, normalized=True)
        for pr in prims:
            pr['attributes']['TEXCOORD_0'] = len(doc['accessors'])
        doc['accessors'].append(dict(bufferView=len(doc['bufferViews']),type='VEC2',
                                     count=len(points),**chart))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(blob),byteLength=uv.nbytes,target=34962))
        blob.extend(uv.tobytes())
    from visibility_trim import refine
    import needle_wells
    # Keep the complete pointer export for a second sweep. Only flat
    # undersides enclosed by continuous opaque rings qualify.
    out=path.parent/'_renders'
    blob=needle_wells.reclaim(doc,blob,geometry,out,goal=14)
    blob = refine(doc,blob,geometry,path.parent/'_renders')
    prepack = len(blob)
    from shared_ranges import reuse, reuse_ends, reuse_contained
    blob = reuse_contained(doc,reuse_ends(doc,reuse(doc,blob)))
    geometry['shared_bytes'] = prepack-len(blob)
    doc['buffers'][0]['byteLength'] = len(blob)
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    total = 28+len(header)+len(blob)
    assert total<=14680064,total
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,total,len(header),b'JSON')+
                     header+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
    print(len(groups),'solid projections,',total,'bytes')


    final_vertices, final_uv = capture_sight(path)
    assert np.array_equal(final_vertices, display[0]) and np.array_equal(final_uv, display[1])
    needle_wells.verify(path.read_bytes(),geometry,(out/'before_needles.glb').read_bytes())
    from mesh_contract import verify_sides
    geometry['sidedness']['packed']=verify_sides(doc,blob,geometry)
