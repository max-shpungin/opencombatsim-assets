"""Generate and check the P-08 E-3 front panel using factory-startup Blender.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import json
import struct
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tools' / 'blender'))

from f5e_cockpit import DESIGN_EYE_FRONT_M, FRONT_STICK_PIVOT_M, MODULE_BUDGETS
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
    total = 0
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH':
            continue
        mesh = obj.data
        assert tuple(obj.scale) == (1, 1, 1), obj.name
        points = [obj.matrix_world @ v.co for v in mesh.vertices]
        xz = [((p.x-DESIGN_EYE_FRONT_M[0])*1000, (p.z-DESIGN_EYE_FRONT_M[2])*1000) for p in points]
        if any(x > 91 and z > 0 for x, z in xz):
            raise ValueError(f'{obj.name} projects above the right coaming')
        for f in mesh.loop_triangles:
            tri = [xz[i] for i in f.vertices]
            for box in BAYS:
                if overlaps(tri, box):
                    raise ValueError(f'{obj.name} enters reserved bay {box} at {tri}')
            total += 1
    print(f'P-08 verified both open P-09 cutouts across {total} triangles.', flush=True)


def check_layout(doc, nodes):
    """Measure exported geometry, including child inserts, in front elevation (mm)."""
    parents = {i: n for n in doc['nodes'] for i in n.get('children', [])}
    indices = {n['name']: i for i, n in enumerate(doc['nodes'])}

    def bounds(name):
        node = nodes[name]
        accessors = [doc['accessors'][p['attributes']['POSITION']]
                     for p in doc['meshes'][node['mesh']]['primitives']]
        origin = [0., 0.]
        while node:
            # P-08 applies all rotations and scales before export.
            assert 'matrix' not in node and 'rotation' not in node and 'scale' not in node, name
            offset = node.get('translation', (0, 0, 0))
            for axis in (0, 1):
                origin[axis] += offset[axis]
            node = parents.get(indices[node['name']])
        return tuple(1000 * (origin[i] + op(a[k][i] for a in accessors))
                     for i in (0, 1) for k, op in (('min', min), ('max', max)))

    def midpoint(name):
        left, right, _, _ = bounds(name)
        return (left + right) / 2

    center = DESIGN_EYE_FRONT_M[0]*1000
    assert abs(center - FRONT_STICK_PIVOT_M[0]*1000) < .01
    stack = ('OpticalSight_CombinerGlass', 'E3_CameraBridge', 'SightCamera_Casing',
             'E3_UpperHousing', 'E3_RetIntKnob', 'E3_LowerStrip', 'RadarScope_APQ159',
             'RadarScope_APQ159_Insert', 'E3_RubberHood')
    for name in stack:
        assert abs(midpoint(name) - center) < .01, (name, midpoint(name))
    left, right = bounds('FireBar_L'), bounds('FireBar_R')
    plate = bounds('E3_UpperHousing')
    assert abs(midpoint('FireBar_L') - plate[0]) < .01
    assert abs(midpoint('FireBar_R') - plate[1]) < .01
    mirrored = (2*center - left[1], 2*center - left[0], *left[2:])
    assert all(abs(a-b) < .01 for a, b in zip(mirrored, right))
    assert left[3] < bounds('E3_LowerStrip')[2]
    scope = bounds('RadarScope_APQ159')
    gaps = (left[0] - bounds('Gauge_HSI')[1], left[0] - bounds('Gauge_Attitude')[1],
            bounds('Gauge_RWR')[0] - right[1], scope[0] - left[1], right[0] - scope[1])
    assert min(gaps) > 2., gaps
    assert not any('compass' in name.lower() for name in nodes)
    print(f'P-08 verified {len(stack)} stack meshes at X={center:g} mm, mirrored fire bars, '
          f'minimum lateral gap {min(gaps):.2f} mm and clear right coaming.', flush=True)


def check_export(path):
    raw = path.read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    assert doc['asset']['copyright'] == ASSET_COPYRIGHT
    nodes = {n['name']: n for n in doc['nodes']}
    check_layout(doc, nodes)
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
