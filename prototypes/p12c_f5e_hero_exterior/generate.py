# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Generate the local F-5E inspection master. Run under Blender 5.3."""
import json
import sys
import struct
from pathlib import Path
import bpy

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = HERE / '_renders'
OUT.mkdir(exist_ok=True)
sys.path[:0] = [str(HERE),str(HERE.parents[1]/'tools/blender'),str(next(HERE.parent.glob('p12b_*')))]
from ocs_mil_std.controls import stamp_ocs_control_extras
from f5e_exterior.fuselage_empennage import build_fuselage_empennage, empty
from f5e_exterior.wings_gear_stores import build_wings_gear_stores, VENTRAL
import installation
import rigging
import fixtures
import verification

# The legacy kit constant diverges from Gate 1D. Keep the historical
# generators and their exports untouched.
ASSET_COPYRIGHT = (
    "Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors "
    "(https://github.com/max-shpungin/opencombatsim-assets). Licensed under Creative Commons "
    "Attribution-ShareAlike 4.0 International (CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/, "
    "provided AS-IS without warranties per Section 5)."
)


def assemble():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if '--verify' in sys.argv:
        # Historical kit regression at the original module boundary, including
        # its temporary liner. The integrated export has a separate sweep.
        old = build_fuselage_empennage(OUT/'maps',nozzle_blanks=False,
                                       ventral_offset=VENTRAL,rebake=False)
        verification.verify(old,build_wings_gear_stores(OUT/'maps',fuselage=old,rebake=False))
        bpy.ops.wm.read_factory_settings(use_empty=True)
    root = empty('F5E_1986',None)
    settings = dict(parent=root,rebake='--reuse-maps' not in sys.argv)
    hull = build_fuselage_empennage(OUT/'maps',liner=False,nozzle_blanks=False,
                                    ventral_offset=VENTRAL,assembly=installation,**settings)
    build_wings_gear_stores(OUT/'maps',fuselage=hull,installed=True,**settings)
    objects = bpy.context.scene.objects
    rigging.controls(objects)
    for o in objects:
        if '.' in o.name:
            o.name = o.name.replace('.','_')
    objects['PilotSocket_Front'].name = 'PilotSocket_0'
    pivot = objects['TailplanePivot']
    for key in list(pivot.keys()):
        del pivot[key]
    for side in 'LR':
        installation.motion(objects['Stabilator_'+side],'Pitch',(1,0,0),-17,5)
        stamp_ocs_control_extras(objects['Stabilator_'+side],
            'ext_all_movable_stabilators_lr'+('_right' if side=='R' else ''),
            'axis_lever',axis='x',range_deg=22,sound_profile='axis_mechanical')
        installation.motion(objects['Aileron_'+side],'Roll',(1,0,0),-35,25)
    mapping = json.loads((HERE.parent/'p12audit_exterior_audit/measurements.json').read_bytes())['interfaces']
    fixtures.devices(objects,[k for k in mapping if k.startswith('Station_')])
    for name in mapping:
        node = objects[name]
        if name.startswith('Station_'):
            continue
        law = json.loads(node['ocs_motion'])
        if name.startswith('SpeedBrake'):
            law['travel'] = [0,45]
            node['ocs_motion'] = json.dumps(law)
        node['ocs_part'] = name
        node['ocs_range_deg'] = float(abs(law['travel'][1]-law['travel'][0]))
        node['ocs_hinge'] = law['axis']
        node['ocs_limits_deg'] = law['travel']
    for mat in bpy.data.materials:
        mat.use_backface_culling = True
    for o in objects:
        if o.get('ocs_control_id','').startswith('front_'):
            # The exterior seat is passive. Cockpit input remains in P-11s.
            for key in list(o.keys()):
                if key.startswith('ocs_'):
                    del o[key]
        if o.name.startswith('J85_Feather'):
            data = json.loads(o['ocs_motion'])
            data['group'] = 'Nozzle_'+o.name.split('_')[2]
            o['ocs_motion'] = json.dumps(data)
        elif o.name.startswith(('BrakeJack_', 'BrakeRod_')):
            data = json.loads(o['ocs_motion'])
            data.update(travel=[0,45],solver='pin_to_pin_rigid')
            o['ocs_motion'] = json.dumps(data)
    bpy.context.view_layer.update()
    path = OUT/'F5E.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,export_extras=True,
                            export_copyright=ASSET_COPYRIGHT,export_tangents=True)
    data = path.read_bytes()
    doc = json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
    assert doc['asset']['copyright']==ASSET_COPYRIGHT
    assert '"'+ASSET_COPYRIGHT+'"' in (HERE.parents[1]/'AGENTS.md').read_text(encoding='utf8')
    assert not any(m.get('doubleSided') and m.get('alphaMode')!='BLEND' for m in doc['materials'])
    print('Export',len(data),len(doc['nodes']),len(doc['materials']))


if __name__=='__main__':
    assemble()
