# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rebuild the v8 aircraft with empty hardpoints in an isolated output directory."""
from pathlib import Path
from types import SimpleNamespace
from functools import partial
import sys
import subprocess

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
P=HERE.parent
sys.path[:0]=[str(HERE),str(P),*(str(P/k) for k in
              ('closure','deflectors','whole_aircraft','canopy','underside'))]
import master
from master import generate, installation, finish, rigging
import joins, contours, detail, hardware, trim, gun_deck
from doors import auxiliary
from forging import hook_end
from reader import OUT
import bpy
import bearings, induction, hot_section, identity, develop
import station, aerial, undercarriage, gear_doors, well_skin, arrestor, lamps, decelerator
from f5e_exterior import wings_gear_stores as wg
from f5e_exterior import fuselage_empennage as hull

def controls(objects):
    joint=SimpleNamespace(CAMBER=joins.CAMBER,sweep=joins.sweep,skirt=joins.skirt,
                          formed_heel=True,formed_brakes=True,
                          closure=SimpleNamespace(hook_end=hook_end))
    undercarriage.rig(objects)
    finish.aft_equipment=arrestor.create
    finish.lettering=lambda objects,model:None
    finish.refine(objects,joint)
    from shop import pad
    detail.block=pad
    detail.refine(objects,joins.sweep,own_chute_uv=True)
    trim.refine(objects)
    contours.develop(objects['Airframe'])
    import afterbody
    afterbody.part(objects['Airframe'])
    contours.seal(objects)
    gear_doors.nose(objects)
    gear_doors.main(objects)
    gear_doors.skins(objects)
    well_skin.finish(objects)
    lamps.install(objects)
    decelerator.chute()
    bearings.supports(objects)
    identity.finishes(objects)
    bpy.context.view_layer.update()
    station.fit(objects,generate.OUT)
    bpy.context.view_layer.update()


def sockets(objects,order):
    """Preserve the P-12c attachment datums and metadata on empty transforms."""
    assert len(order)==7
    for index,name in enumerate(order,1):
        tip='Tip' in name
        centre=name=='Station_CL'
        side=-1 if name.endswith('L') else 1
        r=.064 if tip else .225 if centre else .145
        offset=(side*(.008+r),.26,0) if tip else (0,0,-.04-r)
        frame=hull.empty('Station_'+str(index),objects[name],offset)
        frame['attachment']=name
        frame['fixture_radius_m']=r
        frame['fixture_length_m']=2.88 if tip else 4.1 if centre else 2.32
    assert not any(o.name.startswith('Gauge_') for o in objects)


def build():
    generate.OUT=OUT/('aircraft-repeat' if '--repeat' in sys.argv else 'aircraft-source')
    generate.OUT.mkdir(exist_ok=True,parents=True)
    if '--reuse-maps' not in sys.argv:
        subprocess.run(['python','-B',str(HERE/'coatings.py'),str(generate.OUT/'maps')],check=True)
        sys.argv.append('--reuse-maps')
    generate.installation=SimpleNamespace(bay=installation.bay,motion=installation.motion,
        bleed=finish.bleed,auxiliary=auxiliary,lip_power=1.74,muzzle_inset=(.016,.027),
        gun_deck=gun_deck,rudder_top=3.035,shoulder_camber=joins.CAMBER,formed_edges=True,
        chute=lambda model:None)
    generate.rigging=SimpleNamespace(controls=controls)
    kit=SimpleNamespace(**vars(hardware),well_return=well_skin.well_return)
    kit.end_rib=bearings.rib
    generate.build_wings_gear_stores=partial(generate.build_wings_gear_stores,
                                             formed_petals=True,hardware=kit)
    hull.antenna=aerial.antenna
    hull.markings=identity.transfers
    hull.inlet=induction.inlet
    hull.splice_normals=induction.cowl_normals
    hull.arch=decelerator.arch
    wg.nozzle=hot_section.nozzle
    wg.brake_actuator=bearings.brake_actuator
    wg.leg=undercarriage.leg
    wg.hinge_arm=undercarriage.clevis
    wg.press=undercarriage.press
    wg.rim=gear_doors.rim
    def finish_meshes(objs,tags):
        sockets(objs,tags)
        develop.prepare(objs,generate.OUT)
    generate.fixtures=SimpleNamespace(devices=finish_meshes)
    generate.assemble()
    import basis
    basis.finish(generate.OUT/'F5E.glb')
    subprocess.run(['python','-B',str(HERE/'pigment.py'),str(generate.OUT/'F5E.glb')],check=True)


if __name__=='__main__':
    build()
