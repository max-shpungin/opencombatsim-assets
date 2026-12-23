# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Match glTF weight indices to imported UE targets and refresh the editor pose."""
import json
from cameras import shots

WHEELS={'N':'Carcass_Nose','L':'Carcass_Main_L','R':'Carcass_Main_R'}
WEIGHTS=(0.,.25,.5,.75,1.,.5,0.)
BINDINGS={}
OPTION='visibility_based_anim_tick_option'


def bind(rig,doc,parts):
    # Interchange generates unique asset names when meshes repeat a target
    # name. SetMorphTarget and GetMorphTarget accept keys with no target.
    # Only the target attached to each imported mesh is authoritative.
    ue=rig.ue
    sub=ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    nodes={n['name']:n for n in doc['nodes']}
    for name in WHEELS.values():
        c=parts[name]
        mesh=c.get_skeletal_mesh_asset()
        index=nodes[name]['mesh']
        source=doc['meshes'][index]
        assert source['extras']['targetNames']==['Airborne']
        assert source['weights']==[0.] and all(len(p['targets'])==1 for p in source['primitives'])
        m,=mesh.get_all_morph_target_names()
        info,=sub.list_morph_targets(mesh)
        assert m==info.name and 0 in info.lod_indices and not c.get_editor_property('disable_morph_target')
        assert c.get_morph_target(m)==0.
        c.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        c.set_editor_property(OPTION,ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        c.set_update_animation_in_editor(True)
        c.set_component_tick_enabled(True)
        BINDINGS[name]=dict(asset=mesh.get_name(),mesh=index,index=0,gltf='Airborne',
                            target=m,lods=list(info.lod_indices),updates=0)
    rig.data['carcasses']=BINDINGS
    (rig.out/'targets.json').write_text(json.dumps(BINDINGS,indent=2))


def read(c,name):
    return c.get_morph_target(BINDINGS[name]['target'])


def set_weight(ue,c,name,v):
    entry=BINDINGS[name]
    key=entry['target']
    assert -1.e-6<=v<=1.+1.e-6
    if c.get_morph_target(key)!=v:
        c.set_morph_target(key,v,False)
        # Explicit same-value post-edit notification on the transient
        # component refreshes its evaluated mesh in an offscreen, non-PIE
        # level. This changes no material, light, asset or project setting.
        c.set_editor_property(OPTION,c.get_editor_property(OPTION),
                              notify_mode=ue.PropertyAccessChangeNotifyMode.ALWAYS)
        entry['updates']+=1
    assert abs(read(c,name)-v)<1.e-5,name


def views():
    rubber=shots('rubber')
    left=rubber['patch_M_impact']
    right=dict(left,eye_rfu_mm=[-left['eye_rfu_mm'][0],*left['eye_rfu_mm'][1:]],
               aim_rfu_m=[-left['aim_rfu_m'][0],*left['aim_rfu_m'][1:]],yaw=-left['yaw'])
    out={}
    for side,view,t in [('N',rubber['patch_N_impact'],41.33),('L',left,40.23),('R',right,40.49)]:
        for i,v in enumerate(WEIGHTS):
            out[f'fixed_{side}_{i}']=dict(view,t=t,air=True,override=[WHEELS[side],v])
        for i,dt in enumerate((-.22,-.12,-.04,0.,.03,.06,.09,.12,.15,.18,.21,.28,.43)):
            out[f'land_{side}_{i:02d}']=dict(view,t=round(t+dt,6),air=False)
    return out
