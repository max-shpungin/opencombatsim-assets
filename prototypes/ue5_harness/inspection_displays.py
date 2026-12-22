# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Transient B05/B06 samples. Parameters only, no source or package edits."""
import json
import unreal as ue

from ue_materials import Graph, SAMPLER, vector
from ue_shading import spatial

# Samples are display diagnostics only. No live data or flight model.
STATES = {
    "dark": (0, 0, None, None),  # hands remain at previous pose
    "day": (1, 20, 367, 83),
    "night": (1, 5, 283, 76),
    "track": (2, 10, 367, 83),
    "manual": (3, 40, 283, 76),
    "A": (1, 10, 236, 64),
    "B": (1, 5, 417, 88),
    "C": (1, 20, 321, 70),
}
MODE = {"rear_fcs_lamp": "MSL", "rear_camera_lamp": "DF",
        "rear_mode_lamp": "GUNS", "rear_manual_lamp": "MAN"}


def sight():
    g = Graph(unlit=True, blend=ue.BlendMode.BLEND_ALPHA_COMPOSITE)
    spatial(g)
    g.param("State", 0.)
    g.param("Gain", 0.)
    g.assign(g.custom("""
        float3 v = normalize(PositionCM-CameraCM);
        float2 p = float2(v.y,v.z)/max(.01,v.x);
        if(State==2.) p-=float2(.011,-.009);
        if(State==3.) p.y+=.04;
        float r=length(p);
        float w=max(.0001,.55*fwidth(r));
        float rim=1.-smoothstep(.00022,.00022+w,abs(r-tan(.025)));
        float dotMark=1.-smoothstep(.001,.001+w,r);
        float a=atan2(p.x,-p.y);
        float tick=(1.-smoothstep(.00028,.00028+w,abs(sin(6.*a))*r/6.))
                    *step(.025,r)*step(r,.029)*step(0.,a);
        float arc=step(0.,a)*step(a,1.9)*(1.-smoothstep(.001,.001+w,abs(r-.021)));
        float2 q=abs(p-float2(.030,.017));
        float diamond=1.-smoothstep(.00045,.00045+w,abs(q.x+q.y-.004));
        float ink=max(max(rim,dotMark),tick);
        if(State==2.) ink=max(ink,max(arc,diamond));
        return float3(.001,.005,.006)+float3(1.,.31,.024)*ink*Gain;
    """, "PositionCM CameraCM State Gain"), "EMISSIVE_COLOR")
    g.assign(g.node("Constant", r=.085), "OPACITY")
    return g.compile()


def tube():
    g = Graph(unlit=True)
    spatial(g)
    g.param("State", 0.)
    g.param("Gain", 0.)
    g.assign(g.custom("""
        float2 p=LocalCM.xz*10.;
        float2 a=abs(p);
        float2 q=max(a-32.,0.);
        float d=length(q)-9.;
        float width=max(.1,.45*fwidth(p.y));
        float grid=min(abs(d),min(abs(a.x-27.33),a.x));
        grid=min(grid,abs(frac((p.y+41.)/16.4+.5)-.5)*16.4);
        grid=min(grid,abs(length(p)-3.19));
        float scale=(1.-smoothstep(.14,.14+width,grid))*step(d,.3);
        float horizon=abs(p.y-.075*p.x+6.);
        float sweep=abs(p.x-(State==2.?-18.2:14.));
        float2 xy=State==2.?float2(2.,-1.):float2(-11.,-9.);
        float2 dev=abs(p-xy);
        float mark=State==2.?min(max(dev.x-.35,dev.y-2.28),max(dev.y-.35,dev.x-2.28)):
                   max(abs(dev.x-4.55)-.35,dev.y-2.8);
        float trace=min(sweep,horizon);
        if(State!=3.) trace=min(trace,mark);
        if(State!=2.) trace=min(trace,max(abs(p.x+11.)-2.,abs(p.y+9.)-.7));
        float video=(1.-smoothstep(.25,.25+width,trace))*step(d,0.);
        // Independent center and four edge ticks, brighter than grid or trace.
        float bars=min(max(a.x-1.3,abs(a.y-40.)-1.),max(a.y-1.3,abs(a.x-40.)-1.));
        float target=1.-smoothstep(.0,width,min(bars,length(p)-.85));
        return float3(.002,.008,.006)+Gain*(float3(.045,.79,.29)*(.33*scale+.78*video)
                  +float3(.08,1.,.87)*target);
    """, "LocalCM State Gain"), "EMISSIVE_COLOR")
    return g.compile()


def emitter(texture):
    g = Graph(unlit=True)
    g.param("Color")
    if texture:
        g.tex("Chart", texture, SAMPLER.SAMPLERTYPE_COLOR, object_only=False)
        value = g.custom("return Chart*(.24+Color);", "Chart Color")
    else:
        value = g.inputs["Color"]
    g.assign(value, "EMISSIVE_COLOR")
    return g.compile()


def deflection(spec, reading):
    # Exported hands are already at the default pose. Rotate the difference
    # in local X/Z after import, using each instrument's own calibration.
    key, knots = spec["angle"][0]

    def angle(v):
        for (x0, a0), (x1, a1) in zip(knots, knots[1:]):
            if x0 <= v <= x1:
                return a0+(a1-a0)*(v-x0)/(x1-x0)
        raise ValueError(v)
    return angle(spec["inputs"][key][2])-angle(reading)


class Samples:
    def __init__(self, scene, components):
        self.nodes = {n["name"]: n for n in scene.doc["nodes"]}
        self.components = components
        self.glass = components["OpticalSight_CombinerGlass"].create_dynamic_material_instance(0, sight())
        material = tube()
        self.scopes = [components[p+"Dial_APQ159"].create_dynamic_material_instance(0, material)
                       for p in ("", "Rear_")]
        self.emitters = {}
        addresses = {}
        for n in self.nodes.values():
            e = n.get("extras", {})
            if "ocs_lens_material" in e:
                addresses[e["ocs_lens_material"]] = e["ocs_control_id"]
        graphs = {}
        for n in self.nodes.values():
            if "mesh" not in n:
                continue
            part = components[n["name"]]
            for index, primitive in enumerate(scene.doc["meshes"][n["mesh"]]["primitives"]):
                mat = scene.doc["materials"][primitive["material"]]
                address = addresses.get(mat["name"])
                if not address or not any(x in address for x in
                        ("radar_", "fire_", "master_caution", "aoa_onspeed", "fcr_lamp", *MODE)):
                    continue
                textures = part.get_material(index).get_editor_property("texture_parameter_values")
                chart = next((p.parameter_value for p in textures if str(p.parameter_info.name)=="BaseColorTexture"), None)
                if bool(chart) not in graphs:
                    graphs[bool(chart)] = emitter(chart)
                mid = part.create_dynamic_material_instance(index, graphs[bool(chart)])
                if chart:
                    mid.set_texture_parameter_value("Chart", chart)
                assert address not in self.emitters
                self.emitters[address] = mid
        assert set(MODE) <= self.emitters.keys()
        ue.AutomationLibrary.finish_loading_before_screenshot()

    def apply(self, key):
        state, scale, speed, rpm = STATES[key]
        gain = 0. if not state else (.21 if key in ("night", "B", "C") else 1.)
        for i, mid in enumerate([self.glass, *self.scopes]):
            mid.set_scalar_parameter_value("State", float(state))
            mid.set_scalar_parameter_value("Gain", gain*(3.5 if i==0 else .91))
        duty = {}
        for addr, mid in self.emitters.items():
            name = addr.removeprefix("rear_")
            lit = name in (f"radar_scale_{scale}_lamp", "master_caution_btn", "aoa_onspeed_lamp",
                           "fire_warning_l_lamp", "fire_l_lamp") or addr == "fcr_lamp"
            lit |= MODE.get(addr) == ("MAN" if state == 3 else "MSL")
            lit |= state == 2 and name in ("radar_in_range_lamp", "radar_lock_on_lamp")
            if key in ("A", "B", "C") and name.startswith("fire_"):
                lit = key != "C" and name in ("fire_r_lamp", "fire_warning_r_lamp")
            tint = (1., .95, .86)
            if "fire" in name:
                tint = (1., .021, .004)
            elif "master" in name or "aoa" in name:
                tint = (1., .56, .016)
            elif "fcr" in name:
                tint = (.018, .7, .08)
            power = (1.65*gain if lit else 0.)
            vector(mid, "Color", [v*power for v in tint])
            if power:
                duty[addr] = power
        if state:
            for prefix in ("", "Rear_"):
                for name, value in [("Airspeed_0", speed), ("RPM_L_0", rpm), ("RPM_L_units", rpm)]:
                    node = prefix + "Needle_" + name
                    spec = json.loads(self.nodes[node]["extras"]["ocs_instrument"])
                    self.components[node].set_relative_rotation(ue.Rotator(pitch=deflection(spec, value)), False, True)
        return dict(state=state, scale=scale, airspeed_kt=speed, rpm_left_pct=rpm, emitting=duty)
