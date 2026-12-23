# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 inspection shaders. All overrides are transient and recorded."""
import unreal as ue
from ue_materials import Graph, vector

# Directional broad-source test environment in the same frame as the rig.
# Sky and concrete use the analytic horizon since the rig has no reflection
# captures. No screen projection, camera-space overlay or baked highlights.
def glass():
    g=Graph(True,True,ue.BlendMode.BLEND_TRANSLUCENT)
    g.inputs['Nrm']=g.node('PixelNormalWS')
    g.inputs['Face']=g.node('TwoSidedSign')
    g.inputs['ToEye']=g.node('CameraVectorWS')
    g.param('KeyDir',(-.46,.32,.84))
    g.param('Level',1.)
    base="""
        float3 N=normalize(Nrm), V=normalize(ToEye);
        float nv=saturate(abs(dot(N,V)));
        // Outer lacquer and unresolved inner reflection. Absorption rises
        // with the path length through the laminate near the roll.
        float F=.056+.89*pow(1.-nv,4.45);
        float alpha=.095+.071*pow(1.-nv,1.65)+.822*F;
        // On the distant wall of the bubble the exterior field transmits
        // through the acrylic. The weak return is illuminated by the bay.
        // Two bright sky lobes across the same grazing ray double the sun
        // and make the result depend on triangle submission order.
        float inside=step(Face,0.);
        float T=1.-F;
        alpha=lerp(alpha,.091*T+.039*T*pow(1.-nv,2.),inside);
        F=lerp(F,.029*T*T,inside);
    """
    g.assign(g.custom(base+'return alpha;', 'Nrm ToEye Face',1),'OPACITY')
    g.assign(g.custom(base+"""
        float3 R=reflect(-V,N);
        float3 ground=float3(.049,.043,.032);
        float3 sky=lerp(float3(.48,.56,.63), float3(.12,.20,.34),pow(saturate(R.z),.54));
        float3 env=lerp(ground,sky,smoothstep(-.027,.029,R.z));
        float3 key=normalize(KeyDir);
        float3 tangent=normalize(cross(key,float3(0.,0.,1.)));
        float2 d=float2(dot(R,tangent),dot(R,cross(key,tangent)));
        float sun=saturate(dot(R,key));
        float3 strip=(1.-smoothstep(.76,1.12,length(d*float2(2.25,10.5))))*pow(sun,5.);
        env+=float3(1.,.952,.854)*(1.13*strip+.54*pow(sun,16.)+7.*pow(sun,630.));
        // Broad cool return from the rig's second source, broken at
        // the horizon. Reflected world vectors follow all hinge motion.
        float3 fill=normalize(float3(.45,-.85,.33));
        float3 side=normalize(cross(fill,float3(0.,0.,1.)));
        float2 m=float2(dot(R,side),dot(R,cross(fill,side)));
        float band=length(m*float2(1.43,8.2));
        float outer=(1.-smoothstep(.7,1.17,band))*pow(saturate(dot(R,fill)),2.);
        float cloud=(1.-smoothstep(.0,.32,abs(R.z-.215+.06*R.x)))*smoothstep(-.75,.35,R.y);
        env+=float3(.72,.87,1.)*(outer*.64+cloud*.176+.25*pow(saturate(dot(R,fill)),11.));
        env=lerp(env,float3(.094,.098,.108),inside);
        return Level*(F*env+float3(.0008,.0049,.0068)*lerp(1.,T,inside))/max(.001,alpha);
    """,'Nrm ToEye Face KeyDir Level'),'EMISSIVE_COLOR')
    return g.compile()


def apply(parts):
    material=glass()
    mids=[]
    for key in ('Glazing','Canopy'):
        c=parts[key]
        slots=[i for i in range(c.get_num_materials()) if
               c.get_material(i).get_name().startswith(('Optical','OCS_CANOPY_GLASS'))]
        assert len(slots)==1,(key,slots)
        mids.append(c.create_dynamic_material_instance(slots[0],material))
    def update(level,direction):
        for m in mids:
            vector(m,'KeyDir',direction)
            m.set_scalar_parameter_value('Level',level)
    return update
