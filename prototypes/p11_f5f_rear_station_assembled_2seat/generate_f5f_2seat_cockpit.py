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


def verify_precise_controls():
    """Only the source loft stations set the resolution of this assembly."""
    for obj in bpy.context.scene.objects:
        assert not any(m.type=='DECIMATE' for m in obj.modifiers), obj.name
    bpy.context.view_layer.update()


def batch():
    # Retain required surfaces, needles and the entire moving hierarchy.
    import re
    roots = {}
    keep = {'RadarScope_APQ159','OpticalSight_CombinerGlass','Rear_RadarScope_APQ159',
            'CockpitTub_Front','CockpitTub_Rear','WindscreenBow_Front',
            'EjectionSeat_Front','EjectionSeat_Rear','Intercockpit_Bulkhead','Intercockpit_Windblast_Screen'}
    def protected(o):
        return o and ('ocs_control_id' in o or 'ocs_instrument' in o or 'ocs_canopy_law' in o or
                      o.name in keep or 'Needle_' in o.name or protected(o.parent))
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
        if rear:
            # Author fixed rear batches about the rear datum. Identical
            # local coordinates can then share exact byte ranges.
            anchor.location = f2.EYE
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
    from hardware_clearance import inspect_power, inspect_stick
    power = {}
    def check_power(g,root):
        power.update(inspect_power(g,root))
    f2.deck.build_front_consoles_pedestal(OUT,tandem=f2.instructor_decks,power_check=check_power)
    assert len(power)==22
    inventory()
    f2.main.build_front_main_panel(batch=False,repeater=f2.rear_panel)
    from f5e_cockpit import panel_contacts
    panel_contacts.bake(OUT)
    inventory()
    sticks = {}
    def check_stick(rig):
        sticks[rig.suffix] = inspect_stick(rig)
    from seat_checks import seat_detail
    seats = {}
    def check_seat(rig):
        seats[rig.suffix] = seat_detail(rig)
    f2.airframe(OUT,check_stick,check_seat)
    assert set(sticks)==set(seats)=={'Front','Rear'}
    inventory()
    bpy.context.view_layer.update()
    for obj in bpy.context.scene.objects:
        if 'ocs_instrument' in obj:
            seat = int(obj.name.startswith('Rear_'))
            assert (obj.matrix_world.translation.y < -.5) == bool(seat), obj.name
            obj['ocs_instrument_seat'] = seat
    verify_precise_controls()
    from clearance import inspect
    errors = inspect(OUT)
    assert not errors,errors
    from interiors import trim
    from seams import check_closures
    before = check_closures()
    removed = trim()
    proof = OUT/'clearance.json'
    checks = json.loads(proof.read_bytes())
    checks['installed_sticks'] = sticks
    checks['installed_seats'] = seats
    checks['power_controls'] = power
    checks['buried_triangles_removed'] = removed
    checks['closure_rays'] = check_closures()
    assert checks['closure_rays']==before
    proof.write_text(json.dumps(checks,indent=2))
    batch()
    panel_contacts.assign()
    inventory()
    path = HERE/'f5f_2seat.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
        export_extras=True,export_copyright=ASSET_COPYRIGHT,export_tangents=True,
        export_animations=False,export_image_format='AUTO')
    # P-09 strips attributes from materials with no *embedded* texture.
    # The dynamic sight has an external viewport, so retain its authored UVs.
    from solid_uv import capture_sight, pack
    display = capture_sight(path)
    pack_static_materials(path)
    from mesh_contract import prepare
    geometry = prepare(path)
    (OUT/'prepack_geometry.json').write_text(json.dumps(geometry,indent=1)+'\n','utf8')
    import subprocess
    subprocess.run(['python',HERE/'pack_maps.py'],check=True)
    pack(path, display, geometry)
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
    import hashlib
    geometry['sha256'] = hashlib.sha256(blob).hexdigest()
    (OUT/'geometry.json').write_text(json.dumps(geometry,indent=2)+'\n','utf8')
    print('Node triangles',triangles,'Bytes',len(blob))


if __name__ == '__main__':
    build()
