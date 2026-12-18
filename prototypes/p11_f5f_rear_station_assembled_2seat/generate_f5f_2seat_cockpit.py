"""Generate the F-2 trainer from its shared parametric modules in headless Blender.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path
import tomllib
import sys
import bpy

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
OUT.mkdir(exist_ok=True)
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parents[1]/'tools/blender'), str(HERE),
                str(HERE.parent/'p09_f5e_front_consoles_vertical_pedestal')]
from f5e_cockpit import rear_station_f5f as f2
from ocs_mil_std import ASSET_COPYRIGHT
from generate_f5e_front_consoles import pack_static_materials


def inventory():
    bpy.context.view_layer.update()
    rows = []
    for o in bpy.context.scene.objects:
        count = sum(len(f.vertices)-2 for f in o.data.polygons) if o.data else 0
        rows.append((o.name, o.parent.name if o.parent else '-', count, o.get('ocs_control_id','-')))
    (OUT/'parts.json').write_text(json.dumps(rows,indent=1))
    print('Triangles',sum(row[2] for row in rows),len(rows),flush=True)


def simplify():
    # Per-piece quadric collapse leaves print islands, 16-sided breaker collars,
    # hinging guards and all pressure seal chords at full tessellation.
    meshes = {}
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        if o.data in meshes:
            o.data = meshes[o.data]
            continue
        n = o.name
        if any(k in n for k in ('breakers','Insert','CockpitTub','TandemCanopy',
                                'WindscreenBow','Needle_','guard','uhf_tuning','PressureReturn','Intercockpit','Weatherstrip','HingePins')):
            continue
        if sum(len(f.vertices)-2 for f in o.data.polygons) < 75:
            continue
        ratio = .66
        if 'EjectionSeat' in n or 'stick_roll' in n:
            ratio = .93
        elif 'Gauge_' in n or 'RubberHood' in n or 'knob' in n:
            ratio = .72 if "Gauge_" in n else .55
        old = o.data
        mod = o.modifiers.new('Assembly tessellation','DECIMATE')
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        deps = bpy.context.evaluated_depsgraph_get()
        data = bpy.data.meshes.new_from_object(o.evaluated_get(deps),depsgraph=deps)
        o.modifiers.remove(mod)
        meshes[old] = data
        o.data = data
    bpy.context.view_layer.update()


def batch():
    # Retain required surfaces, needles and the entire moving hierarchy.
    import re
    roots = {}
    keep = {'RadarScope_APQ159','OpticalSight_CombinerGlass','Rear_RadarScope_APQ159',
            'CockpitTub_Front','CockpitTub_Rear','WindscreenBow_Front',
            'EjectionSeat_Front','EjectionSeat_Rear','Intercockpit_Bulkhead'}
    def protected(o):
        return o and ('ocs_control_id' in o or o.name in keep or 'Needle_' in o.name or protected(o.parent))
    scene = bpy.context.scene
    for o in list(scene.objects):
        if o.type != 'MESH' or protected(o):
            continue
        rear = o.matrix_world.translation.y < -.5
        mapped = bool(o.data.uv_layers)
        roots.setdefault((rear,mapped),[]).append(o)
    for (rear,mapped),group in roots.items():
        name = ('Instructor' if rear else 'Pilot') + ('_Panels' if mapped else '_Fittings')
        anchor = bpy.data.objects.new(name,bpy.data.meshes.new(name))
        scene.collection.objects.link(anchor)
        for o in group:
            for c in list(o.children):
                if c in group:
                    continue
                world = c.matrix_world.copy()
                c.parent = None
                c.matrix_world = world
            if mapped:
                o.data.uv_layers.active.name = 'UVMap'
        bpy.context.view_layer.update()
        with bpy.context.temp_override(active_object=anchor, selected_editable_objects=[anchor,*group]):
            bpy.ops.object.join()
        if mapped:
            anchor.data.uv_layers.active_index = 0
            anchor.data.uv_layers[0].active_render = True
    for o in list(scene.objects):
        if o.type=='EMPTY' and not o.children and 'ocs_control_id' not in o:
            bpy.data.objects.remove(o,do_unlink=True)
            continue
        o.name = re.sub('[^a-zA-Z0-9_]', '_', o.name)
        if o.data:
            if o.data.users>1:
                o.data = o.data.copy()
            o.data.name = 'SM_'+o.name
    bpy.context.view_layer.update()


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    f2.deck.build_front_consoles_pedestal(OUT,tandem=f2.instructor_decks)
    inventory()
    f2.main.build_front_main_panel(batch=False,repeater=f2.rear_panel)
    inventory()
    f2.airframe(OUT)
    inventory()
    simplify()
    from clearance import inspect
    errors = inspect(OUT)
    assert not errors,errors
    batch()
    inventory()
    path = HERE/'f5f_2seat.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
        export_extras=True,export_copyright=ASSET_COPYRIGHT,export_tangents=True,
        export_animations=False,export_image_format='AUTO')
    pack_static_materials(path)
    import subprocess
    subprocess.run(['python',HERE/'pack_maps.py'],check=True)
    from solid_uv import pack
    pack(path)
    import struct
    blob = path.read_bytes()
    doc = json.loads(blob[20:20+struct.unpack_from('<I',blob,12)[0]])
    budget = tomllib.loads((HERE/'asset_manifest.toml').read_text('utf8'))
    triangles = sum(doc['accessors'][p['indices']]['count']//3 for n in doc['nodes'] if 'mesh' in n
                    for p in doc['meshes'][n['mesh']]['primitives'])
    nodes = {n['name']:n for n in doc['nodes']}
    bindings = [n['extras'] for n in nodes.values() if 'ocs_control_id' in n.get('extras',{})]
    controls = {e['ocs_control_id']:e for e in bindings}
    assert len(controls)==len(bindings)
    for key,row in f2.deck.SPEC.items():
        if row['interactivity_tier']=='interactive_bound':
            for field,value in row.items():
                if field.startswith('ocs_'):
                    assert controls[key].get(field)==value,(key,field,controls[key].get(field),value)
        for name in row.get('required_node_names',[]):
            assert 'mesh' in nodes[name], name
    print('Spec entries verified',len(f2.deck.SPEC))
    assert triangles<=budget['max_triangles']
    assert len(doc['textures'])<=budget['max_textures']
    assert len(blob)<=budget['max_file_bytes']
    print('Node triangles',triangles,'Bytes',len(blob))


if __name__ == '__main__':
    build()
