"""Original graph expressions for a transient, content-only UE preview.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Inputs use the dimensions and assemblies of the actual Interchange scene.
All mapped surfaces reuse UE's imported texture objects. The UE sampler
decodes the green-flipped BC5 normals and the sRGB color texture.
"""
from pathlib import Path

import unreal as ue

from ue_materials import Graph, SAMPLER


GRAIN="""
if (Process.x<=0.0) return 0.0;
float3 p=10.0*LocalCM.xzy/float3(Process.x,Process.x,Process.y);
float width=max(length(ddx(p)),length(ddy(p)));
float3 cell=floor(p),f=frac(p);
float3 weights=f*f*(3.0-2.0*f);
float h=0.;
[unroll] for(int j=0;j<8;j++){
    float3 c=float3(j%2,(j>>1)%2,j>>2);
    float3 d=lerp(1.-weights,weights,c);
    float3 q=frac((cell+c)*float3(.1033,.1131,.1277));
    q+=dot(q,q.zxy+19.19);
    h+=d.x*d.y*d.z*frac((q.x+q.z)*q.y);
}
return (h-.5)*(1.-smoothstep(.35,1.7,width));
"""


def wheel_signal():
    """Identical local profiles on the ruby annulus and clear tread."""
    source=Path(__file__).with_name('wheel.glsl').read_text('utf8')
    body=source.split('{',1)[1].rsplit('}',1)[0]
    return body.replace('vec2','float2').replace('vec3','float3')


EMISSION="""
float3 p=10.*LocalCM.xzy;
float role=Lamp.x;
float3 c=SignalRGB;
float maxInk=max(max(Chart.r,Chart.g),Chart.b);
if (role<-.5){
    if (role==-10. || role==-11.){
        float power=1.74*max(0.,Opal-.46);
        if(role==-10.){
            float2 q=UV*2048.;
            if(q.x<1136. || q.x>1417. || q.y>281.)return c;
            float r=length(q-float2(1284.5,148.5))*.1;
            float rim=(r-5.56)/.38;
            power=(.37+.96*exp(-.077*r*r))*(1.-smoothstep(4.56,4.95,r))+.083*exp(-rim*rim);
        }
        return c+float3(1.,.895,.758)*power*Lamp.y;
    }
    if (role==-1.) return c*(.021+1.85*maxInk);
    if (role==-2. || role==-3.){
        float rr=dot(p.xy,p.xy)/(13.79*13.79);
        float spot=.027+1.64*exp(-15.*rr)+.08*exp(-2.4*rr);
        float flood=1.+.48*exp(-6.*rr)-.73*rr;
        float cone=role==-3.?flood:spot;
        if(c.r>3.*max(c.g,c.b)){
            // Softer profile through the red filter. Use the nominal
            // angular pattern, independent of rheostat and exposure.
            // Keep the chart's moulded detail outside this correction.
            float focus=.59*cone*(role==-3.?1.51:3.8);
            c*=float3(1.,.25,.25)*rsqrt(1.+focus*focus);
        }
        return c*cone*(.71+1.03*Chart.g);
    }
    float nv=abs(dot(PixelN,normalize(CameraCM-PositionCM)));
    if (role==-4.){
        float3 AtMM=p;
        float Duty=c.r/5.7,Facing=nv;
        bool Tread=false;
        """+wheel_signal()+"""
    }
    if(role==-14. || role==-15. || role==-16.){
        float2 radial=role==-16.?p.xy/3.4:p.xz/(role==-14.?5.9:3.49);
        float rr=dot(radial,radial);
        float disk=.17+.93*exp(-1.52*rr)+.62*exp(-5.48*rr);
        float3 filterRGB=role==-15.?float3(.54,.51,.36):float3(.46,.57,.156);
        return c*filterRGB*disk*(.60+.40*nv);
    }
    if (role==-5. || role==-6.){
        float size=role==-5.?8.2:4.5;
        float rr=dot(p.xy,p.xy)/(size*size);
        float core=.065+.56*exp(-1.8*rr)+1.21*exp(-6.*rr);
        return c*(role==-5.?float3(.46,.57,.156):float3(.86,.89,.80))*core*(.59+.41*nv);
    }
    return c;
}
if(role>.5){
    float2 faceUV=p.xy/max(Lamp.z,.01);
    float footprint=max(.0025,.7*fwidth(faceUV.x)+.7*fwidth(faceUV.y));
    float power;
    if(role<1.5){
        float2 q=faceUV-SignalXY.xy;
        float d=length(q);
        if(Symbol>.5) d=abs(d-.067);
        if(Symbol>1.5){
            float2 edge=float2(-.078,.145);
            float2 gap=float2(abs(q.x)-.078,q.y+.062);
            d=length(gap-edge*saturate(dot(edge,gap)/dot(edge,edge)));
            d=min(d,length(float2(max(0.,abs(q.x)-.078),q.y+.062)));
        }
        if(Symbol>2.5)d=abs(abs(q.x)+abs(q.y)-.088)*.71;
        power=SignalXY.z*(1.1*(1.-smoothstep(.004,.007+footprint,d))+.31*exp(-d*43.));
    }else{
        float2 q=faceUV-.8*SignalXY.xy;
        float2 bank=float2(dot(faceUV,Bank.xy),dot(faceUV,float2(-Bank.y,Bank.x)));
        float h=length(float2(abs(bank.x)-clamp(abs(bank.x),.19,.50),bank.y-.59*Bank.z));
        float cur=length(float2(abs(faceUV.x-.75*Symbol)-.058,max(0.,abs(faceUV.y)-.09)));
        float echo=length(float2(max(0.,abs(q.x)-.061),q.y));
        float3 d=float3(h,cur,echo);
        float3 peaks=Gain*(1.1*(1.-smoothstep(.004,.007+footprint,d))+.31*Halo*exp(-d*43.));
        float energy=max(peaks.x,max(peaks.y,peaks.z));
        if(max(abs(faceUV.x),abs(faceUV.y))>.817 || abs(faceUV.x)+abs(faceUV.y)>1.373)energy=0.;
        power=SignalXY.z*(energy+.19*ScaleLight*max(0.,Chart.g-.02));
    }
    return float3(.16,1.,.46)*power;
}
if (Lamp.y<=0.)return c;
float3 light=max(0.,Chart*Body-.026);
if (ChartMask>.5) {
    // The import carries the original RGB. In this graph reconstruct
    // coverage from the filtered chart. WebGL prepares an alpha mask
    // from the same chart before mip generation.
    float3 ink=max(0.,1.055*pow(max(Chart,.0001),1./2.4)-.055);
    float neutral=step(ink.b-.009,ink.r)*step(ink.r-ink.b,.062)*step(abs(ink.g-ink.r),.038);
    float2 xy=UV*2048.;
    if(ChartMask>1.5&&(xy.x>=1920. || (xy.x>=1600.&&xy.x<1664.) || (xy.x>=960. && xy.y<1152.))) neutral=0.;
    light=.82*neutral*saturate((ink.r*255.-28.)/208.);
}
return c+float3(1.,.882,.716)*Lamp.y*.76*light;
"""


def spatial(graph):
    g=graph
    g.inputs['PositionCM']=g.node('WorldPosition')
    g.inputs['CameraCM']=g.node('CameraPositionWS')
    g.inputs['PixelN']=g.node('PixelNormalWS')
    basis=ue.MaterialPositionTransformSource
    local=g.node('TransformPosition',transform_source_type=basis.TRANSFORMPOSSOURCE_WORLD,
                 transform_type=basis.TRANSFORMPOSSOURCE_LOCAL)
    g.connect(g.inputs['PositionCM'],local,'')
    g.inputs['LocalCM']=local


def chart_color():
    """Share the two-window cell, converting World cm to glTF mm."""
    source=(Path(__file__).with_name('aperture.glsl')).read_text('utf8')
    body=source.split('{',1)[1].rsplit('}',1)[0]
    for glsl,hlsl in [('vec2','float2'),('vec3','float3'),('mix(','lerp(')]:
        body=body.replace(glsl,hlsl)
    return """
        float3 Base=lerp(Body*Chart*(1.+.062*Grain),float3(.182,.174,.151),Opal);
        if(Lamp.x!=-12.)return Base;
        float3 AtMM=10.*float3(PositionCM.yz,-PositionCM.x);
        float3 ViewMM=10.*float3(CameraCM.yz,-CameraCM.x);
        float Opening=max(2.8,Lamp.z);
    """+body


def lit(textures,two_sided=True):
    """UE Default Lit handles metallic, specular, skylight and all shadows."""
    g=Graph(two_sided=two_sided)
    spatial(g)
    for name in ('Body','Factors','Lamp','Process','SignalRGB','SignalXY','Bank','Gain','Brow'):
        g.param(name)
    for name in ('Symbol','Halo','ScaleLight','Scroll','ChartMask','HeightMM'):
        g.param(name,0.)
    g.inputs['MapUV']=g.node('TextureCoordinate')
    g.inputs['UV']=g.custom('return MapUV+float2(0,Scroll);','MapUV Scroll',2)
    if textures:
        for name,key,kind in [('Chart','BaseColorTexture',SAMPLER.SAMPLERTYPE_COLOR),
                              ('Response','MetallicRoughnessTexture',SAMPLER.SAMPLERTYPE_LINEAR_COLOR),
                              ('Detail','NormalTexture',SAMPLER.SAMPLERTYPE_NORMAL)]:
            t=g.tex(name,textures[key],kind,False)
            # Interchange marks these repeat maps TF_TRILINEAR. Using
            # that texture sampler blurs the console text at grazing
            # angles. Use the shared world filter with the same wrap and
            # automatic mip derivatives on all three correlated maps.
            t.set_editor_property('sampler_source',ue.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
            g.connect(g.inputs['UV'],t,'UVs')
        g.assign(g.inputs['Detail'],'NORMAL')
        g.inputs['Grain']=g.node('Constant',r=0.)
        g.assign(g.inputs['Response'],'AMBIENT_OCCLUSION','R')
    else:
        white=g.node('Constant3Vector',constant=ue.LinearColor(1.,1.,1.,1.))
        g.inputs['Chart']=g.inputs['Response']=white
        g.inputs['Grain']=g.custom(GRAIN,'LocalCM Process',1)
        # Differentiate the physical grain in cm in the same frame as
        # the interpolated geometric normal. These sections use no chart.
        g.material.set_editor_property('tangent_space_normal',False)
        g.inputs['SmoothWS']=g.node('VertexInterpolator')
        g.connect(g.node('VertexNormalWS'),g.inputs['SmoothWS'],'')
        normal=g.custom("""
            float3 n=normalize(SmoothWS);
            float3 dx=ddx(PositionCM),dy=ddy(PositionCM);
            float3 a=cross(dy,n),b=cross(n,dx);
            float det=dot(dx,a);
            float3 slope=sign(det)*(ddx(Grain)*a+ddy(Grain)*b)/max(1.e-8,abs(det));
            return normalize(n-.1*HeightMM*slope);
        """,'Grain HeightMM PositionCM SmoothWS')
        g.assign(normal,'NORMAL')
    g.inputs['Opal']=g.custom("""
        if (Lamp.x!=-11.)return 0.;
        float3 p=.01*float3(abs(PositionCM.y),PositionCM.z,-PositionCM.x)-Brow;
        float r=length(p.xz/float2(.0092,.0047));
        float rim=(r-.938)/.042;
        float bezel=.44*exp(-rim*rim);
        float opal=(.53+.57*exp(-2.6*r*r))*(1.-smoothstep(.782,.85,r));
        return abs(p.y)<.005?opal+bezel:0.;
    """,'Lamp PositionCM Brow',1)
    g.assign(g.custom(chart_color(),'Body Chart Grain Opal Lamp PositionCM CameraCM'),'BASE_COLOR')
    g.assign(g.custom('return Factors.x*Response.b;','Factors Response',1),'METALLIC')
    # The studio SkyLight captures the entire horizon. The actual gear
    # lenses and hook lenses see mostly dark structure, with an opening
    # towards the canopy. Estimate that visibility on the dielectric lobe
    # from the same physical patch used by the WebGL material.
    g.assign(g.custom("""
        if (Lamp.x!=-5. && Lamp.x!=-6.) return .5;
        float3 r=reflect(normalize(PositionCM-CameraCM),normalize(PixelN));
        r=float3(r.y,r.z,-r.x);
        float3 p=.01*float3(PositionCM.yz,-PositionCM.x);
        if (p.z>.555) p-=float3(0.,.13,1.43);
        float t=max(.034,.046-p.y)/max(.00001,r.y);
        float2 hit=abs(p.xz+r.xz*t+float2(0.,.019))-float2(.40,.675);
        float rough=Factors.y*Response.g;
        float width=.051+min(1.5,t)*rough*rough;
        float corner=max(hit.x,hit.y)+.026*exp(-abs(hit.x-hit.y)*9.);
        float visible=smoothstep(-.01,.09,r.y)*(1.-smoothstep(-width,width,corner));
        return .062+.438*visible;
    """,'Lamp Factors Response PositionCM CameraCM PixelN',1),'SPECULAR')
    g.assign(g.custom('return clamp(Factors.y*Response.g+Process.z*Grain,.065,1.);',
                      'Factors Response Process Grain',1),'ROUGHNESS')
    inputs='Lamp SignalRGB Chart Body UV ChartMask LocalCM PositionCM CameraCM PixelN Opal '
    expr=g.custom(EMISSION,inputs+'SignalXY Symbol Gain Bank Halo ScaleLight')
    g.assign(expr,'EMISSIVE_COLOR')
    g.compile()
    return g


def glass(two_sided):
    """Premultiplied attenuation, curved reflections and a collimated test ring."""
    g=Graph(unlit=True,two_sided=two_sided,blend=ue.BlendMode.BLEND_ALPHA_COMPOSITE)
    spatial(g)
    for name in ('Body','Interface','Ceiling','Ground','Beam','KeyRGB','Line'):
        g.param(name)
    g.param('Brightness',0.)
    g.param('WheelDuty',0.)
    g.inputs['Guide']=g.custom("""
        if(WheelDuty<=0.)return float3(0.,0.,0.);
        float3 AtMM=10.*LocalCM.xzy;
        float Duty=WheelDuty;
        float Facing=saturate(abs(dot(normalize(PixelN),normalize(CameraCM-PositionCM))));
        bool Tread=true;
        """+wheel_signal(),'WheelDuty LocalCM PixelN CameraCM PositionCM')
    result=g.custom("""
        float3 ray=normalize(PositionCM-CameraCM);
        float3 n=normalize(PixelN);
        float nv=saturate(abs(dot(ray,n)));
        float3 r=reflect(ray,n);
        float material=Interface.x;
        float3 incident=lerp(.36*Ground,.74*Ceiling,.5+.5*n.z);
        float f0=material==7.?.012:.039;
        float f=f0+(1.-f0)*pow(1.-nv,5.);
        float opacity=Interface.z+(1.-Interface.z)*f;
        float rough=Interface.y;
        float spec=max(.002,rough*rough*rough*rough);
        float highlight=spec/(spec+1.-saturate(dot(r,normalize(Beam))));
        float upper=smoothstep(-.08,.12,r.z);
        float3 light=lerp(.14*Ground,Ceiling,upper);
        float3 reflected=f*(light+4.*KeyRGB*highlight*highlight);
        float pigment=.51;
        if(material==7.){
            opacity=.036+.78*f;
            reflected*=.19;
            pigment=.10;
        }
        if(material==8.){
            opacity=.037+.87*f;
            pigment=.085;
        }
        if(material==10.){
            opacity=.085+.80*f;
            if(Brightness>0. && ray.x>0.){
                float d=length(cross(ray,normalize(Line)));
                float sz=max(.00006,.55*fwidth(d));
                float rim=1.-smoothstep(.00018,.00018+sz,abs(d-sin(.025)));
                float dotMark=1.-smoothstep(.001,.001+sz,d);
                float ring=Brightness*max(rim,dotMark);
                reflected+=float3(.412,1.,.671)*2.4*ring;
                opacity=max(opacity,.97*saturate(ring));
            }
        }
        float path=saturate(Interface.z/(.53+.47*nv));
        return float4(Body*path*incident*pigment+reflected+Guide,opacity);
    """,'Body Interface CameraCM PositionCM PixelN Ceiling Ground Beam KeyRGB Line Brightness Guide',4)
    g.inputs['Layer']=result
    g.assign(g.custom('return Layer.rgb;','Layer'),'EMISSIVE_COLOR')
    g.assign(g.custom('return Layer.a;','Layer',1),'OPACITY')
    g.compile()
    return g
