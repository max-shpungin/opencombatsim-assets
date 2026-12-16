"""Generate and check the P-08 E-3 front panel using factory-startup Blender.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import json
import struct
import sys
from itertools import combinations
from math import atan2, degrees
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tools' / 'blender'))

from f5e_cockpit import (
    DESIGN_EYE_FRONT_M, FRONT_STICK_PIVOT_M, GLARESHIELD_LIP_Z_M,
    MAIN_PANEL_BOTTOM_Z_M, MODULE_BUDGETS,
)
from f5e_cockpit.front_main_panel import BAYS, build_front_main_panel
from ocs_mil_std import ASSET_COPYRIGHT


def overlaps(tri, box):
    """Triangle/rectangle separating axes in the panel plane, including thin edges."""
    l, b, r, t = box
    if (max(p[0] for p in tri) <= l or min(p[0] for p in tri) >= r or
            max(p[1] for p in tri) <= b or min(p[1] for p in tri) >= t):
        return False
    for (x, z), (u, v) in zip(tri, tri[1:] + tri[:1]):
        a, c = z-v, u-x
        lo = min(a*l, a*r) + min(c*b, c*t)
        hi = max(a*l, a*r) + max(c*b, c*t)
        if hi > lo:
            offsets = [a*i+c*j for i, j in tri]
            if max(offsets) <= lo or min(offsets) >= hi:
                return False
    return True


def inspect_scene():
    bpy.context.view_layer.update()
    casting = bpy.data.objects['E3_MainPanelCasting']
    support = BVHTree.FromPolygons(
        [casting.matrix_world @ v.co for v in casting.data.vertices],
        [f.vertices[:] for f in casting.data.loop_triangles], all_triangles=True)
    total = 0
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH':
            continue
        mesh = obj.data
        assert tuple(obj.scale) == (1, 1, 1), obj.name
        points = [obj.matrix_world @ v.co for v in mesh.vertices]
        if obj.name.startswith('Gauge_') or obj.name in ('AuxIntakeDoors', 'HookGuard'):
            for v in points:
                if support.ray_cast((v.x, DESIGN_EYE_FRONT_M[1], v.z), (0, 1, 0))[0] is None:
                    raise ValueError(f'{obj.name} extends past casting at {v}')
        xz = [((p.x-DESIGN_EYE_FRONT_M[0])*1000, (p.z-DESIGN_EYE_FRONT_M[2])*1000) for p in points]
        for f in mesh.loop_triangles:
            tri = [xz[i] for i in f.vertices]
            for box in BAYS:
                if overlaps(tri, box):
                    raise ValueError(f'{obj.name} enters reserved bay {box} at {tri}')
            total += 1
    print(f'P-08 verified both open P-09 cutouts across {total} triangles.', flush=True)


def check_layout(doc, nodes, binary):
    """Measure the exported GLB in world right, up, aft coordinates (mm)."""
    parents = {i: n for n in doc['nodes'] for i in n.get('children', [])}
    indices = {n['name']: i for i, n in enumerate(doc['nodes'])}

    def bounds(name):
        node = nodes[name]
        accessors = [doc['accessors'][p['attributes']['POSITION']]
                     for p in doc['meshes'][node['mesh']]['primitives']]
        origin = [0., 0., 0.]
        while node:
            # P-08 applies all rotations and scales before export.
            assert 'matrix' not in node and 'rotation' not in node and 'scale' not in node, name
            offset = node.get('translation', (0, 0, 0))
            for axis in range(3):
                origin[axis] += offset[axis]
            node = parents.get(indices[node['name']])
        return tuple(1000 * (origin[i] + op(a[k][i] for a in accessors))
                     for i in range(3) for k, op in (('min', min), ('max', max)))

    def midpoint(name):
        left, right = bounds(name)[:2]
        return (left + right) / 2

    center = DESIGN_EYE_FRONT_M[0]*1000
    assert abs(center - FRONT_STICK_PIVOT_M[0]*1000) < .01
    stack = ('OpticalSight_CombinerGlass', 'E3_CameraBridge', 'SightCamera_Casing',
             'E3_UpperHousing', 'E3_RetIntKnob', 'E3_LowerStrip', 'RadarScope_APQ159',
             'RadarScope_APQ159_Insert', 'E3_RubberHood')
    for name in stack:
        assert abs(midpoint(name) - center) <= .1, (name, midpoint(name))

    def dimensions(name):
        a, b, c, d = bounds(name)[:4]
        return b-a, d-c

    casting = bounds('E3_MainPanelCasting')
    assert casting[3] <= GLARESHIELD_LIP_Z_M*1000+.5, casting
    assert casting[2] >= MAIN_PANEL_BOTTOM_Z_M*1000-1, casting
    w, h = dimensions('E3_MainPanelCasting')
    assert 750 <= w <= 765 and abs(h-293) <= 1., (w, h)
    for size, names in [(84.14, ('Airspeed', 'Attitude', 'Altimeter', 'HSI', 'RWR')),
                        (60.33, ('AOA', 'Standby', 'VSI', 'Clock', 'Accel'))]:
        for name in names:
            dims = dimensions('Gauge_'+name)
            assert all(abs(v-size) <= .5 for v in dims), (name, dims)
    for name in ('RPM_L', 'RPM_R', 'EGT_L', 'EGT_R', 'Nozzle_L', 'Nozzle_R',
                 'FuelFlow', 'FuelQty', 'Oil', 'Cabin', 'Hydraulic_L', 'Hydraulic_R', 'Trim'):
        expected = 37.5 if name.startswith(('Hydraulic', 'Trim')) else 53.
        assert abs(dimensions('Gauge_'+name)[0] - expected) <= .5, name
    for name, count in [('Cabin', 1), ('Oil', 2), ('FuelFlow', 2)]:
        assert sum(k.startswith('Needle_'+name+'_') for k in nodes) == count, name
    scope = bounds('RadarScope_APQ159')
    sw, sh = dimensions('RadarScope_APQ159')
    assert sw >= 148 and .95 <= sw/sh <= 1.1, scope
    for name, width, height in [('E3_CameraBridge', 234, 52), ('E3_LampCarrier', 124, 49),
                                ('E3_UpperHousing', 136, 89), ('E3_LowerStrip', 136, 43.5),
                                ('AuxIntakeDoors', 26, 62), ('HookGuard', 22, 69),
                                ('FireBar_L', 15, 65), ('FireBar_R', 15, 65)]:
        dw, dh = dimensions(name)
        assert abs(dw-width) < .5 and abs(dh-height) < .5, (name, dw, dh)
    hook, alt = bounds('ArrestingHook_Plunger'), bounds('Gauge_Altimeter')
    assert BAYS[0][2] < hook[0] < hook[1] < alt[0], (hook, alt)
    assert abs(sum(hook[2:4])-sum(alt[2:4])) < 1., (hook, alt)
    assert abs(bounds('Gauge_AOA')[0]-bounds('HookGuard')[0]) < .1
    assert abs(bounds('Gauge_VSI')[1]-bounds('Gauge_HSI')[1]) < .1
    left, right = bounds('FireBar_L'), bounds('FireBar_R')
    mirrored = (2*center - left[1], 2*center - left[0], *left[2:])
    assert all(abs(a-b) < .01 for a, b in zip(mirrored, right))
    assert left[3] < bounds('E3_LowerStrip')[2]
    gaps = (left[0] - bounds('Gauge_HSI')[1], left[0] - bounds('Gauge_Attitude')[1],
            bounds('Gauge_RWR')[0] - right[1], scope[0] - left[1], right[0] - scope[1])
    assert min(gaps) > 2., gaps
    assert not any('compass' in name.lower() for name in nodes)

    # The HUD primitive is a single inclined surface. Include the separate
    # laminated edge in the clearance test, but exclude it from the slope.
    glass = 'OpticalSight_CombinerGlass'
    g = bounds(glass)
    prim, = doc['meshes'][nodes[glass]['mesh']]['primitives']
    acc = doc['accessors'][prim['attributes']['POSITION']]
    view = doc['bufferViews'][acc['bufferView']]
    assert acc['componentType'] == 5126 and acc['type'] == 'VEC3'
    start = view.get('byteOffset', 0)+acc.get('byteOffset', 0)
    yz = [struct.unpack_from('<ff', binary, start+i*view.get('byteStride', 12)+4)
          for i in range(acc['count'])]
    # Positive glTF Z is aft. Checking actual vertices also rejects a
    # forward-leaning pane with the very same axis-aligned bounds.
    bottom, top = min(yz), max(yz)
    rise, run = top[0]-bottom[0], top[1]-bottom[1]
    tilt = degrees(atan2(run, rise))
    assert all(abs(d-bottom[1]-(h-bottom[0])*run/rise) < 1e-5 for h, d in yz)
    mid = (g[2]+g[3])/2
    assert 36 <= tilt <= 44 and abs(mid-DESIGN_EYE_FRONT_M[2]*1000) <= 15, (tilt, mid)
    assert 144 <= g[1]-g[0] <= 148 and 109.99 <= g[3]-g[2] <= 115
    parts = ('AOA_Indexer', 'CombinerClip_L', 'CombinerClip_R', glass, 'E3_CameraBridge')
    boxes = {k: bounds(k) for k in parts}
    edge = bounds(glass+'_Insert')
    boxes[glass] = tuple((min if i%2 == 0 else max)(a, b) for i, (a, b) in enumerate(zip(g, edge)))
    for name in parts[1:3]:
        assert dimensions(name)[1] <= .45*(g[3]-g[2]), name
    for a, b in combinations(parts, 2):
        # A strictly separating world axis proves even the closed volumes disjoint.
        u, v = boxes[a], boxes[b]
        assert any(u[i+1] < v[i] or v[i+1] < u[i] for i in (0, 2, 4)), (a, b, u, v)
    print(f'P-08 casting {w:.1f} x {h:.1f} mm, 10 square and 13 round bezels, '
          f'{sw:.1f} x {sh:.1f} mm scope, minimum lateral gap {min(gaps):.2f} mm.', flush=True)
    print(f'P-08 verified {len(stack)} centered meshes, {tilt:.2f} deg glass, midpoint '
          f'{mid:.2f} mm, 10 pairwise clearances and mirrored fire bars.', flush=True)


def check_export(path):
    raw = path.read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    assert doc['asset']['copyright'] == ASSET_COPYRIGHT
    nodes = {n['name']: n for n in doc['nodes']}
    assert raw[24+size:28+size] == b'BIN\x00'
    check_layout(doc, nodes, memoryview(raw)[28+size:])
    prims = doc['meshes'][nodes['OpticalSight_CombinerGlass']['mesh']]['primitives']
    hud = [p for p in prims if doc['materials'][p['material']]['name'] == 'OCS_HUD']
    assert len(hud) == 1 and 'TEXCOORD_0' in hud[0]['attributes']
    assert doc['materials'][hud[0]['material']]['alphaMode'] == 'BLEND'
    assert 'mesh' in nodes['RadarScope_APQ159']
    assert not any(m['name'].startswith('OCS_MFD') for m in doc['materials'])
    count = 0
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            mat = doc['materials'][prim['material']]
            if 'normalTexture' in mat:
                assert 'TANGENT' in prim['attributes']
                assert mat['occlusionTexture']['index'] == mat['pbrMetallicRoughness']['metallicRoughnessTexture']['index']
            count += doc['accessors'][prim['indices']]['count'] // 3
    budget = MODULE_BUDGETS['P-08']
    print(f"P-08 exported {count} triangles, {len(doc['images'])} images, {len(raw)} bytes.", flush=True)
    assert count <= budget['max_triangles']
    assert len(raw) <= budget['max_file_bytes']
    assert len(doc['images']) <= budget['max_textures']


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    build_front_main_panel()
    inspect_scene()
    path = HERE / 'f5e_front_main_panel.glb'
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format='GLB', export_yup=True, export_extras=True,
        export_copyright=ASSET_COPYRIGHT, export_tangents=True, export_animations=False,
        export_image_format='AUTO', export_materials='EXPORT')
    check_export(path)
