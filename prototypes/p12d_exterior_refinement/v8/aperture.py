# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 test of reflected skylight inside a lifted transparency."""
import unreal as ue
from ue_materials import Graph,vector


def glass():
    g=Graph(True,True,ue.BlendMode.BLEND_TRANSLUCENT)
    g.inputs['Nrm']=g.node('PixelNormalWS')
    g.inputs['Face']=g.node('TwoSidedSign')
    g.inputs['ToEye']=g.node('CameraVectorWS')
    g.inputs['UpAxis']=g.node('ObjectOrientation')
    g.param('KeyDir',(-.46,.32,.84))
    g.param('Level',1.)
    g.param('Aperture',1.)
    base="""
        float3 N=normalize(Nrm), V=normalize(ToEye);
        float nv=saturate(abs(dot(N,V)));
        float F=.056+.89*pow(1.-nv,4.45);
        float alpha=.095+.071*pow(1.-nv,1.65)+.822*F;
        float inside=step(Face,0.);
        float T=1.-F;
        alpha=lerp(alpha,.091*T+.039*T*pow(1.-nv,2.),inside);
        F=lerp(F,.029*T*T,inside);
        // The underside of the moving dome can see the ramp through
        // the open rim. Attenuate this field behind the outer wall.
        // UpAxis is the orientation of the actual pane in the UE world.
        float gate=smoothstep(.10,.66,-dot(V,normalize(UpAxis)));
        float admit=inside*Aperture*gate;
        float acrylic=.041+.832*pow(1.-nv,4.78);
        alpha=lerp(alpha,.070+.855*acrylic,admit);
    """
    pins='Nrm ToEye Face UpAxis Aperture'
    g.assign(g.custom(base+'return alpha;',pins,1),'OPACITY')
    g.assign(g.custom(base+"""
        float3 R=reflect(-V,N);
        float3 ground=float3(.049,.043,.032);
        float3 sky=lerp(float3(.48,.56,.63), float3(.12,.20,.34),pow(saturate(R.z),.54));
        float3 env=lerp(ground,sky,smoothstep(-.027,.029,R.z));
        float3 key=normalize(KeyDir);
        float3 tangent=normalize(cross(key,float3(0.,0.,1.)));
        float2 d=float2(dot(R,tangent),dot(R,cross(key,tangent)));
        float sun=saturate(dot(R,key));
        float strip=(1.-smoothstep(.76,1.12,length(d*float2(2.25,10.5))))*pow(sun,5.);
        env+=float3(1.,.952,.854)*(1.13*strip+.54*pow(sun,16.)+7.*pow(sun,630.));
        float3 fill=normalize(float3(.45,-.85,.33));
        float3 side=normalize(cross(fill,float3(0.,0.,1.)));
        float2 m=float2(dot(R,side),dot(R,cross(fill,side)));
        float band=length(m*float2(1.43,8.2));
        float outer=(1.-smoothstep(.7,1.17,band))*pow(saturate(dot(R,fill)),2.);
        float cloud=(1.-smoothstep(.0,.32,abs(R.z-.215+.06*R.x)))*smoothstep(-.75,.35,R.y);
        env+=float3(.72,.87,1.)*(outer*.64+cloud*.176+.25*pow(saturate(dot(R,fill)),11.));
        env=lerp(env,float3(.094,.098,.108),inside);
        float3 baseLight=F*env+float3(.0008,.0049,.0068)*lerp(1.,T,inside);
        // Broad, softer return through the underside. The opening looks
        // out over the darker compartment and across the apron horizon.
        float3 low=lerp(float3(.012,.014,.017),ground,smoothstep(-.87,-.22,R.z));
        float3 broad=.54*sky+float3(.56,.67,.86)*(.092*cloud+.168*outer+.056*strip);
        float3 field=lerp(low,broad,smoothstep(-.046,.059,R.z));
        float3 through=acrylic*field+float3(.0007,.0019,.0025)*(1.-acrylic);
        return Level*lerp(baseLight,through,admit)/max(.001,alpha);
    """,pins+' KeyDir Level'),'EMISSIVE_COLOR')
    return g.compile()


def apply(parts):
    material=glass()
    mids=[]
    for key in ('Glazing','Canopy'):
        c=parts[key]
        slots=[i for i in range(c.get_num_materials()) if
               c.get_material(i).get_name().startswith(('Optical','OCS_CANOPY_GLASS'))]
        assert len(slots)==1,(key,slots)
        m=c.create_dynamic_material_instance(slots[0],material)
        m.set_scalar_parameter_value('Aperture',float(key=='Canopy'))
        mids.append(m)
    def update(level,direction,admission=1.):
        for m in mids:
            vector(m,'KeyDir',direction)
            m.set_scalar_parameter_value('Level',level)
        mids[1].set_scalar_parameter_value('Aperture',admission)
    return update
