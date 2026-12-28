# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Locate potential surface defects and missing views on the installed F-5F.

Run in headless Blender. This samples a static GLB and plans inspection shots.
A camera cone can rule out coverage. It cannot prove visibility or quality.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(next(HERE.parent.glob('p11_*'))))
from instrument_audit import Export

OUT = HERE / '_renders' / 'pass2'
EYES = ('eye', 'eyeL', 'eyeR', 'leanL', 'leanR')
RAYS = 60000


def texture_sizes(raw):
    length = int.from_bytes(raw[12:16], 'little')
    doc = json.loads(raw[20:20+length])
    sizes = {}
    for image in doc['images']:
        pos = 28 + length + doc['bufferViews'][image['bufferView']].get('byteOffset', 0)
        if raw[pos:pos+8] != b'\x89PNG\r\n\x1a\n' or image['name'] in sizes:
            raise ValueError('Expected uniquely named embedded PNG charts')
        sizes[image['name']] = struct.unpack_from('>II', raw, pos+16)
    return sizes


def density(tri, uv):
    # Square root of the area ratio in texels/mm. Also return the weaker
    # principal direction so a long narrow strip cannot hide a stretched axis.
    a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    u, v = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    area = np.linalg.norm(np.cross(a, b), axis=1)
    det = np.abs(u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]) / np.maximum(area, 1e-12)
    dot = lambda x, y: np.einsum('ij,ij->i', x, y)
    trace = (dot(u, u)*dot(b, b) + dot(v, v)*dot(a, a) - 2*dot(u, v)*dot(a, b))
    trace /= np.maximum(area**2, 1e-24)
    largest = np.sqrt(np.maximum(0, (trace + np.sqrt(np.maximum(0, trace**2 - 4*det**2)))/2))
    return np.sqrt(det), det / np.maximum(largest, 1e-12)


def edges(tri):
    # Weld exact position seams inside one primitive only. A turn can be a
    # legitimate joint or chamfer. Inspect the connecting parts in UE.
    normals = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    _, ids = np.unique(tri.reshape(-1, 3), axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3).astype(np.int64)
    key = np.minimum(ids, np.roll(ids, 1, 1)) * (ids.max()+1) + np.maximum(ids, np.roll(ids, 1, 1))
    _, counts = np.unique(key, return_counts=True)
    order = np.argsort(key.ravel(), kind='stable')
    pos = (np.cumsum(counts)-2)[counts == 2]
    i, j = order[pos], order[pos+1]
    cosine = np.einsum('ij,ij->i', normals[i//3], normals[j//3])
    lengths = np.linalg.norm(tri - np.roll(tri, 1, 1), axis=2).ravel()[i]
    turns = np.zeros(len(tri), bool)
    facets = np.zeros(len(tri), bool)
    for mask, result in [((lengths >= 12) & (cosine <= .500001), turns),
                         ((lengths >= 8) & (cosine < np.cos(np.deg2rad(15))) & (cosine > .500001), facets)]:
        result[i[mask]//3] = result[j[mask]//3] = True
    return turns, facets


def repeated(uv, atlas_id, centres):
    # Vertex order independent. Ignore coincident triangles. A match means
    # shared coordinates, not necessarily repeated visible wear.
    order = np.lexsort((uv[:, :, 1], uv[:, :, 0]), axis=1)
    sorted_uv = np.take_along_axis(uv, order[:, :, None], axis=1)
    key = np.column_stack([atlas_id, np.rint(sorted_uv.reshape(-1, 6)*16)]).astype('i8')
    _, group = np.unique(key, axis=0, return_inverse=True)
    group = group.ravel()
    lo = np.full_like(centres, np.inf)
    hi = -lo
    np.minimum.at(lo, group, centres)
    np.maximum.at(hi, group, centres)
    return ((hi-lo).max(axis=1)[group] >= 15) & (atlas_id >= 0)


def inspect(model, sizes):
    uv, atlas, turns, facets = [], [], [], []
    for part in model.parts:
        uv.append(part.uv[part.faces]*sizes.get(part.atlas, (0, 0)))
        atlas.append(np.full(len(part.faces), list(sizes).index(part.atlas) if part.atlas else -1))
        a, b = edges(part.xyz[part.faces])
        turns.append(a)
        facets.append(b)
    uv, atlas = np.concatenate(uv), np.concatenate(atlas)
    mean, weak = density(model.tri, uv)
    flags = dict(unmapped=atlas < 0, coarse=(atlas >= 0) & (mean < .5),
                 stretched=(atlas >= 0) & (weak < .5) & (mean >= .5),
                 reused=repeated(uv, atlas, model.tri.mean(axis=1)),
                 hard_turn=np.concatenate(turns), facet=np.concatenate(facets))
    return flags, mean, weak


def directions(n):
    # Equal solid angle over a sphere, without oversampling the poles.
    k = np.arange(n) + .5
    z = 1 - 2*k/n
    a = k*np.pi*(3-np.sqrt(5))
    r = np.sqrt(1-z*z)
    return np.column_stack((np.cos(a)*r, np.sin(a)*r, z)).tolist()


def cones(points, cameras):
    # Deliberately optimistic. Allow unlit targets, ignore occluders, motion,
    # grazing angles, pixel size and clipping. Repeated lighting is one angle.
    seen = np.zeros(len(points), bool)
    close = np.zeros(len(points), bool)
    for eye, yaw, pitch, fov, aspect in cameras:
        yaw, pitch, fov = np.deg2rad([yaw, pitch, fov])
        x, y, z = (points-eye).T
        side = x*np.cos(yaw) - y*np.sin(yaw)
        ahead = x*np.sin(yaw) + y*np.cos(yaw)
        high = z*np.cos(pitch) - ahead*np.sin(pitch)
        half = (ahead*np.cos(pitch) + z*np.sin(pitch))*np.tan(fov/2)
        inside = (np.abs(side) <= half) & (np.abs(high) <= half*aspect)
        seen |= inside
        close |= inside & (x*x+y*y+z*z <= 500**2)
    return seen, close


def camera(frame):
    w, h = frame['size']
    return (tuple(frame['eye_rfu_mm']), frame['yaw'], frame['pitch'], frame['hfov'], h/w)


def survey(tree, face_ids, origins):
    # Whole unoccupied assembly, as exported. BLEND surfaces are omitted.
    # Keep ray hits in RFU millimetres for directly reproducible shot targets.
    directions_list = directions(RAYS)
    points, faces, poses, ranges = [], [], [], []
    for name, eye in origins.items():
        for direction in directions_list:
            p, normal, i, dist = tree.ray_cast(eye, direction, 1200.)
            if i is None or dist <= 0 or normal.dot(direction) >= 0:
                continue
            points.append(tuple(p))
            faces.append(face_ids[i])
            poses.append(name)
            ranges.append(dist)
    if not faces:
        raise ValueError('Empty station sample')
    return np.array(points), np.array(faces), np.array(poses), np.array(ranges)

def binding_bounds(model, seat, cameras):
    # A box may enter a cone even if the mesh misses it. Conversely, wholly
    # outside one clipping plane is sufficient to exclude the entire box.
    parts = {}
    controls = {n['name']: n['extras'] for n in model.nodes
                if 'mesh' in n and n.get('extras', {}).get('ocs_seat_id') == seat
                and 'ocs_control_id' in n['extras']}
    for part in model.parts:
        if part.node in controls:
            parts.setdefault(part.node, []).append(part.xyz[part.faces.ravel()])
    bounds = []
    for name, arrays in parts.items():
        points = np.vstack(arrays)[:, [0, 2, 1]] * [1, -1, 1]
        bounds.append([points.min(0), points.max(0)])
    lo, hi = np.array(bounds).transpose(1, 0, 2)
    centre = (lo+hi)/2
    extent = (hi-lo)/2
    counts = np.zeros((2, len(bounds)), dtype=int)
    for eye, yaw, pitch, fov, aspect in cameras:
        yaw, pitch, fov = np.deg2rad([yaw, pitch, fov])
        side = np.array([np.cos(yaw), -np.sin(yaw), 0])
        depth = np.array([np.sin(yaw)*np.cos(pitch), np.cos(yaw)*np.cos(pitch), np.sin(pitch)])
        vertical = np.cross(side, depth)
        width = np.tan(fov/2)*depth
        planes = np.stack([depth, width+side, width-side, width*aspect+vertical, width*aspect-vertical])
        delta = centre-eye
        possible = ((delta @ planes.T + extent @ abs(planes).T) >= -1e-5).all(1)
        near = np.linalg.norm(np.maximum(0, abs(delta)-extent), axis=1) <= 500
        counts[0] += possible
        counts[1] += possible & near
    missing = {}
    for i, name in enumerate(parts):
        if not counts[1, i]:
            missing[name] = dict(cones=int(counts[0, i]), legend=controls[name].get('ocs_legend', ''),
                                 centre_rfu_mm=centre[i].round(1).tolist())
    return dict(mesh_nodes=len(bounds), outside_all=int(sum(counts[0] == 0)),
                outside_500mm=len(missing), single_500mm=int(sum(counts[1] == 1)),
                missing_close_targets=missing)


def report(model, flags, mean, weak, samples, cameras, seat, writer):
    points, faces, poses, distances = samples
    seen, close = cones(points, cameras)
    labels = {key: mask[faces] for key, mask in flags.items()}
    labels.update(outside_cones=~seen, no_close_cone=~close)
    owners = model.owner[faces]
    # Keep separate stations, materials and 100 mm spatial cells even on
    # merged nodes. Give each risk a real hit, not the cell centre.
    cells, group = np.unique(np.column_stack([owners, np.floor(points/100)]).astype(int),
                             axis=0, return_inverse=True)
    group = group.ravel()
    starts = np.cumsum([0]+[len(p.faces) for p in model.parts])
    rank = np.argsort(distances, kind='stable')
    for key, selected in labels.items():
        counts = np.bincount(group[selected], minlength=len(cells))
        nearest = np.full(len(cells), len(faces), dtype=int)
        ranks = np.flatnonzero(selected[rank])
        np.minimum.at(nearest, group[rank[ranks]], ranks)
        for j in np.argsort(-counts, kind='stable')[:np.count_nonzero(counts)]:
            i = rank[nearest[j]]
            owner = owners[i]
            part = model.parts[owner]
            f = faces[i]
            writer.writerow([seat, key, counts[j], part.node, part.material,
                             f-starts[owner], poses[i], *points[i].round(2),
                             round(distances[i], 1), round(mean[f], 4), round(weak[f], 4)])
    text = ~labels['unmapped']
    counts = {}
    for name, mask in [('all', distances > 0), ('within_400mm', distances <= 400)]:
        counts[name] = dict(hits=int(mask.sum()), mapped=int((mask & text).sum()),
                            **{k: int((mask & v).sum()) for k, v in labels.items()})
    return dict(unique_cameras=len(cameras), **counts, bindings=binding_bounds(model, seat, cameras))


def scan(path, index):
    raw = path.read_bytes()
    model = Export(raw, read_art=False)
    evidence = json.loads(index.read_bytes())
    if model.hash != evidence['candidate_sha256']:
        raise ValueError('View index belongs to another export')
    frames = dict(evidence['run']['frames'])
    if set(frames) != set(evidence['frames']):
        raise ValueError('Unindexed poses')
    if 'oblique' in evidence:
        extra = evidence['oblique']
        for run, digest in extra['models'].items():
            if digest == model.hash:
                frames.update(extra['runs'][run]['frames'])
    flags, mean, weak = inspect(model, texture_sizes(raw))
    tri = model.tri[:, :, [0, 2, 1]] * [1, -1, 1]
    solid = np.array([p.opaque for p in model.parts])[model.owner]
    ids = np.flatnonzero(solid)
    tree = BVHTree.FromPolygons(tri[ids].reshape(-1, 3).tolist(),
                                np.arange(3*len(ids)).reshape(-1, 3).tolist(), all_triangles=True)
    output = dict(candidate_sha256=model.hash, index_sha256=sha256(index.read_bytes()).hexdigest(),
                  frames=len(frames), rays_per_origin=RAYS, origins=EYES,
                  triangles=len(tri), primitives=len(model.parts), stations={})
    OUT.mkdir(exist_ok=True, parents=True)
    hits = OUT / 'surface_targets.csv'
    with hits.open('w', newline='', encoding='utf8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['seat', 'risk', 'hits_in_cell', 'node', 'material', 'primitive_face',
                         'pose', 'right_mm', 'forward_mm', 'up_mm', 'range_mm',
                         'texels_per_mm', 'weak_axis_texels_per_mm'])
        for seat, name in enumerate(('pilot', 'instructor')):
            origins = {key: frames[f'study_day_{key}{seat}']['eye_rfu_mm'] for key in EYES}
            cams = sorted({camera(f) for f in frames.values() if f['seat'] == seat})
            samples = survey(tree, ids, origins)
            data = report(model, flags, mean, weak, samples, cams, seat, writer)
            output['stations'][name] = data
            bindings = data['bindings']
            print(name, len(cams), 'frusta,', bindings['outside_500mm'], 'of', bindings['mesh_nodes'],
                  'mesh bindings without a close cone,', data['within_400mm'], flush=True)
    output['targets_sha256'] = sha256(hits.read_bytes()).hexdigest()
    (OUT / 'surface_summary.json').write_text(json.dumps(output, indent=2)+'\n', encoding='utf8')
    print('Surface survey only. Both visual decisions require independent evidence.')


def self_test():
    tri = np.array([[[0., 0., 0.], [8., 0., 0.], [0., 2., 0.]]])
    uv = np.array([[[0., 0.], [2., 0.], [0., 8.]]])
    mean, weak = density(tri, uv)
    np.testing.assert_allclose([mean[0], weak[0]], [1., .25])
    other = np.concatenate([uv, uv[:, ::-1], uv, uv])
    hits = repeated(other, np.array([0, 0, 1, 2]), np.eye(4, 3)*20)
    np.testing.assert_array_equal(hits, [True, True, False, False])
    tests = np.array([[100, 0, 0], [550, 0, 0], [-30, 0, 0], [100, 0, 55]])
    seen, close = cones(tests, [((0, 0, 0), 90, 0, 90, .5)])
    np.testing.assert_array_equal(seen, [True, True, False, False])
    np.testing.assert_array_equal(close, [True, False, False, False])
    wall = np.array([[[0., 0., 0.], [20., 0., 0.], [0., 0., 1.]],
                     [[20., 0., 0.], [0., 0., 0.], [0., 1., 0.]]])
    turn, facet = edges(wall)
    np.testing.assert_array_equal(turn, [True, True])
    np.testing.assert_array_equal(facet, [False, False])


if __name__ == '__main__':
    cmd = argparse.ArgumentParser()
    cmd.add_argument('--model', type=Path, default=HERE/'f5f_2seat.glb')
    cmd.add_argument('--index', type=Path, default=HERE/'detail_review.json')
    args = cmd.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    self_test()
    scan(args.model, args.index)
