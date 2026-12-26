# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Unlit witness background. Cast no shadow and touch no aircraft slot."""
def install(rig):
    old=rig.snap
    def snap(key):
        view=rig.data['frames'][key]
        ue=rig.ue
        if not hasattr(rig,'screen49'):
            from ue_materials import Graph
            g=Graph(True,True);g.param('Luma',.004)
            g.assign(g.custom('return float3(Luma,Luma,Luma);','Luma'),'EMISSIVE_COLOR')
            actor=rig.actors.spawn_actor_from_object(ue.load_asset('/Engine/BasicShapes/Sphere'),
                                                      ue.Vector(0.,0.,0.),transient=True)
            actor.set_actor_scale3d(ue.Vector(180.,180.,180.))
            screen=actor.get_component_by_class(ue.StaticMeshComponent)
            screen.set_cast_shadow(False)
            rig.screen49=(screen,screen.create_dynamic_material_instance(0,g.compile()))
            ue.AutomationLibrary.finish_loading_before_screenshot()
        screen,mid=rig.screen49
        screen.set_visibility('luma' in view,False)
        if 'luma' in view:mid.set_scalar_parameter_value('Luma',view['luma'])
        yield from old(key)
    rig.snap=snap
