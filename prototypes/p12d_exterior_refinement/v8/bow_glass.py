# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 inspection material for fixed and moving panes in the P-12d ramp rig."""
import unreal as ue
from ue_materials import Graph,vector


def glass():
    g=Graph(True,True,ue.BlendMode.BLEND_TRANSLUCENT)
    g.inputs['Nrm']=g.node('PixelNormalWS')
    g.inputs['Face']=g.node('TwoSidedSign')
    g.inputs['ToEye']=g.node('CameraVectorWS')
    g.inputs['UpAxis']=g.node('ObjectOrientation')
    g.inputs['LensPos']=g.node('WorldPosition')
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
        float3 axis=normalize(UpAxis);
        float raised=smoothstep(.105,.49,length(axis.xy));
        // Analytic aperture of the raised bow and sills. Coordinates
        // relative to the Canopy pivot. The rig has no roll during lift.
        float3 sideRFU=float3(0.,1.,0.);
        float3 forward=normalize(cross(sideRFU,axis));
        float3 D=float3(dot(sideRFU,V),dot(forward,V),dot(axis,V));
        // The initial lift is complete before gate admission.
        float st=saturate(-axis.x);
        float3 pivot=float3(0.,.8405+.55*axis.z+.073*st,2.079+.55*st-.073*axis.z);
        float3 FromPivot=.01*LensPos-pivot.yxz;
        float3 P=float3(dot(sideRFU,FromPivot),dot(forward,FromPivot),dot(axis,FromPivot));
        float distToSill=max(0.,P.z-.018)/max(.001,-D.z);
        float distToBow=max(0.,.830-P.y)/max(.001,D.y);
        float3 exitPt=P+D*min(distToSill,distToBow);
        float crossing=length(float2(exitPt.x/.442,max(0.,exitPt.z-.01)/.423));
        float exposed=(1.-smoothstep(.943,1.024,crossing))*smoothstep(-.49,-.35,exitPt.y);
        float gate=raised*exposed*smoothstep(.01,.30,-D.z);
        float admit=inside*Aperture*gate;
        float front=.042+.915*pow(1.-nv,4.55);
        float acrylic=2.*front/(1.+front);
        alpha=lerp(alpha,.056+.936*acrylic,admit);
    """
    pins='Nrm ToEye Face UpAxis Aperture LensPos'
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
        // Broad lower-hemisphere return. Follow the reflected ray to
        // a proxy for the opening under this hood. There are no
        // reflection captures in the transient rig.
        float3 localRay=float3(R.y,R.x,R.z);
        float3 rayStart=.01*LensPos.yxz;
        float3 rayEnd=rayStart+localRay*max(0.,rayStart.z-2.03)/max(.045,-localRay.z);
        float opening=1.-smoothstep(.365,.49,abs(rayEnd.x));
        float inBay=opening*smoothstep(.65,1.00,rayEnd.y)*(1.-smoothstep(2.26,2.88,rayEnd.y));
        float3 low=lerp(ground*2.92,float3(.011,.014,.018),inBay);
        float shoulders=(1.-smoothstep(.50,.74,abs(rayEnd.x)))*(1.-opening)*smoothstep(.42,1.10,rayEnd.y)*(1.-smoothstep(2.43,3.35,rayEnd.y));
        low+=float3(.088,.091,.098)*shoulders;
        // Resolve both air interfaces as a single, broadened specular return.
        float3 broad=.90*sky+float3(.56,.67,.86)*(.22*cloud+.35*outer+.35*strip);
        broad+=float3(1.,.945,.83)*(.44*pow(sun,16.)+2.7*pow(sun,350.));
        float3 field=lerp(low,broad,smoothstep(-.027,.04,R.z));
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
