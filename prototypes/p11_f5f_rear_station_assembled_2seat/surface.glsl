/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Inputs are glTF native. All illumination, lens coverage and specular
// reflection accumulate in linear radiance, with premultiplied coverage.
in vec3 v_local,v_world_pos,v_world_norm;
in vec4 v_world_tan;
in vec2 v_uv;
flat in vec4 v_response;
out vec4 out_color;
uniform mat4 u_view,u_proj,u_shadow,u_mirror[4];
uniform vec4 u_clip,u_tile[4],u_glass,u_lamp0,u_lamp1;
uniform vec2 u_span;
uniform vec3 u_cam_pos;
uniform vec3 u_brow0,u_brow1;
uniform mat4 u_pool[14];
uniform vec4 u_base_color;
uniform float u_metallic,u_roughness,u_flood0,u_flood1;
uniform float u_has_base_tex,u_has_orm_tex,u_has_norm_tex,u_has_tangent,u_has_disp_tex;
uniform int u_shade_mode,u_finish,u_sight_mode,u_capture,u_stencil,u_labels;
uniform sampler2D u_base_tex,u_orm_tex,u_norm_tex,u_disp_tex;
uniform highp sampler2D u_sun_depth,u_pool_depth;
uniform sampler2D u_contact,u_rear,u_rear_depth;

const float PI=3.14159265359;
float sq(float x){return x*x;}
float pow5(float x){float x2=x*x;return x*x2*x2;}
float sat(float x){return clamp(x,0.,1.);}
float peak(vec3 x){return max(x.r,max(x.g,x.b));}
vec3 safe(vec3 x){return x*inversesqrt(max(dot(x,x),1e-12));}

vec3 normalMap(vec3 n){
  if(u_has_norm_tex<.5)return n;
  // Exported MikkTSpace tangent, including signed handedness. The normal
  // image is linear and G increases along tangent +Y, not DirectX -Y.
  vec3 q=texture(u_norm_tex,v_uv).rgb*2.-1.;
  vec3 t=safe(v_world_tan.xyz-n*dot(n,v_world_tan.xyz));
  vec3 b=cross(n,t)*sign(v_world_tan.w);
  return safe(n*q.z+t*q.x+b*q.y);
}

float granule(vec3 cell){
  vec3 h=fract(cell*vec3(.1033,.1131,.1277));
  h+=dot(h,h.zxy+19.19);
  return fract((h.x+h.z)*h.y);
}
float surfaceSample(vec3 p){
  vec3 a=floor(p),f=fract(p);
  f=f*f*(3.-2.*f);
  vec3 x=vec3(1,0,0),y=x.zxy,z=x.yzx;
  vec2 bottom=mix(vec2(granule(a),granule(a+y)),vec2(granule(a+x),granule(a+x+y)),f.x);
  vec2 top=mix(vec2(granule(a+z),granule(a+y+z)),vec2(granule(a+x+z),granule(a+x+y+z)),f.x);
  return dot(mix(bottom,top,f.z),vec2(1.-f.y,f.y))-.5;
}
void finishing(inout vec3 base,inout float rough,inout vec3 n){
  if(u_finish<1||u_finish>6)return;
  // In millimetres in each part's own frame. Long draw lines on the
  // plated stock, fine peen on phosphate and coarser stipple on rubber.
  vec3 pitch=vec3(.46);
  float tooth=.046,height=.015;
  if(u_finish==1){pitch=vec3(.24);tooth=.068;height=.012;}
  if(u_finish==2){pitch=vec3(.67);tooth=.09;height=.033;}
  if(u_finish==3){pitch=vec3(.23,.25,2.75);tooth=.108;height=.009;}
  if(u_finish==4){pitch=vec3(.68);tooth=.076;height=.029;}
  if(u_finish==5){pitch=vec3(.31);tooth=.085;height=.018;}
  if(u_finish==6){pitch=vec3(1.1);tooth=.119;height=.067;}
  vec3 p=v_local*1000./pitch;
  float extent=max(length(dFdx(p)),length(dFdy(p)));
  float resolve=1.-smoothstep(.35,1.7,extent);
  float grain=surfaceSample(p)*resolve;
  // Convert height slope back to world space. Fade detail away below
  // Nyquist so machining marks never float through a moving knuckle.
  vec3 dx=dFdx(v_world_pos),dy=dFdy(v_world_pos);
  vec3 a=cross(dy,n),b=cross(n,dx);
  float det=dot(dx,a);
  vec3 tilt=sign(det)*(dFdx(grain)*a+dFdy(grain)*b)/max(1.e-11,abs(det));
  n=safe(n-height*.001*tilt);
  rough=clamp(rough+grain*tooth,.085,.96);
  base*=1.+grain*(u_finish==6?.096:.047);
}

float sunlight(vec3 area,vec3 light){
  // Evaluate the *triangle plane* at each contributing depth texel.
  // Applying one normal offset to the filtered footprint leaves parallel
  // bands on steep metal and detaches shadows under the small fittings.
  vec3 g=area*inversesqrt(max(dot(area,area),1.e-35));
  float nl=dot(g,light);
  if(nl<=.001)return 0.;
  vec3 p=.5+.5*(u_shadow*vec4(v_world_pos,1.)).xyz;
  ivec2 size=textureSize(u_sun_depth,0);
  vec2 uv=p.xy*vec2(size)-.5,f=fract(uv);
  ivec2 base=ivec2(floor(uv));
  if(any(lessThan(base,ivec2(1)))||any(greaterThan(base,size-3)))return 1.;
  // Two millimetre shadow map pitch, 8.4 m range. The inverse XY
  // projection converts the geometric normal to the sun's view space.
  vec2 slope=.002*vec2(1.792,2.560)*(u_shadow*vec4(g,0.)).xy;
  vec4 wx=vec4(1.-f.x,1.,1.,f.x),wy=vec4(1.-f.y,1.,1.,f.y);
  float visible=0.;
  for(int j=0;j<4;j++){
    for(int i=0;i<4;i++){
      ivec2 stepIJ=ivec2(i-1,j-1);
      float dz=(dot(slope,vec2(stepIJ)-f)-.000075)/nl;
      float z=texelFetch(u_sun_depth,base+stepIJ,0).r;
      visible+=wx[i]*wy[j]*step(p.z+clamp(dz,-.046,.046)/8.4,z);
    }
  }
  return visible/9.;
}
float contact(){
  if(u_capture!=0)return 1.;
  // The opaque pre-pass uses one sample. A covered MSAA silhouette
  // sample may instead belong to a different surface at the same pixel.
  vec4 q=texelFetch(u_contact,ivec2(gl_FragCoord.xy),0);
  float z=dot(q.gb,vec2(65280.,255.)/8192.);
  float pixel=2.*z/(float(textureSize(u_contact,0).y)*u_proj[1][1]);
  float dz=abs(z-1./gl_FragCoord.w);
  float limit=.00036+pixel/max(.15,q.a);
  return mix(q.r,1.,smoothstep(limit,2.*limit,dz));
}
vec3 fresnel(vec3 f0,float cosine){return f0+(1.-f0)*pow5(1.-sat(cosine));}
vec3 directLight(vec3 n,vec3 v,vec3 l,vec3 f0,vec3 diffuse,float rough){
  float nl=sat(dot(n,l)),nv=max(.0001,dot(n,v));
  vec3 h=safe(l+v);
  float nh=sat(dot(n,h)),a=rough*rough,a2=a*a;
  float d=a2/(PI*sq(1.+nh*nh*(a2-1.)));
  float g=.5/max(1e-6,nl*sqrt(a2+nv*nv*(1.-a2))+nv*sqrt(a2+nl*nl*(1.-a2)));
  vec3 f=fresnel(f0,dot(v,h));
  return nl*((1.-f)*diffuse/PI+d*g*f);
}
float lampBeam(int slot,vec3 n,vec3 g,float area){
  mat4 beam=u_pool[slot];
  vec3 delta=v_world_pos-beam[3].xyz;
  float d2=dot(delta,delta);
  if(d2>.69*.69)return 0.;
  float inv=inversesqrt(max(.000001,d2));
  float nL=-dot(n,delta)*inv,nG=-dot(g,delta);
  if(nL<=0.||nG<=.00001)return 0.;
  // A brow frustum has its X axis on aircraft X. Two zeroes
  // carry the principal shift and transverse component of the cone axis.
  bool brow=slot%7<2;
  float lateral=brow?beam[0].z:0.;
  float shift=brow?beam[0].y:0.;
  if(brow)beam[0].yz=vec2(0.);
  vec3 p=mat3(beam)*delta;
  float along=brow?lateral*delta.x+sqrt(1.-lateral*lateral)*p.z:p.z;
  float cone=smoothstep(beam[2].w,beam[1].w,along*inv);
  if(cone==0.||p.z<.003)return 0.;
  // For perspective depth z=A-B/d, where d is depth on the
  // receiver plane, 1/d is affine in light-space screen coordinates.
  // Compare each texel against that plane with a 90 micron tolerance.
  const float A=.69/(.69-.003),B=.003*A;
  float f=beam[0].w;
  int width=brow?512:256;
  int seat=slot/7,tile=slot-2*(seat+1);
  ivec2 origin=brow?ivec2(slot%7,seat)*512:ivec2(1024,0)+ivec2(tile%3,tile/3)*256;
  vec2 xy=(.5+.5*(f*p.xy/p.z-vec2(shift,0.)))*float(width)-.5;
  vec2 fracXY=fract(xy);
  ivec2 base=ivec2(floor(xy));
  vec2 slope=(mat3(beam)*g).xy*(2.*B/(float(width)*f*nG));
  float reference=A-B*(1.+.00009/nG)/p.z;
  float seen=0.;
  if(brow){
    // Integrate a three-texel square continuously over the receiver.
    // The four central emitters have a finer angular pitch.
    vec4 wx=vec4(1.-fracXY.x,1.,1.,fracXY.x);
    vec4 wy=vec4(1.-fracXY.y,1.,1.,fracXY.y);
    for(int j=0;j<4;j++)for(int i=0;i<4;i++){
      ivec2 at=clamp(base+ivec2(i-1,j-1),ivec2(0),ivec2(511));
      float z=texelFetch(u_pool_depth,origin+at,0).r;
      vec2 diff=vec2(at-base)-fracXY;
      seen+=wx[i]*wy[j]*step(reference+dot(slope,diff),z);
    }
    seen/=9.;
  }else{
    for(int j=0;j<2;j++)for(int i=0;i<2;i++){
      ivec2 s=ivec2(i,j);
      vec2 diff=vec2(s)-fracXY;
      float z=texelFetch(u_pool_depth,origin+clamp(base+s,ivec2(0),ivec2(255)),0).r;
      vec2 weights=1.-abs(diff);
      seen+=weights.x*weights.y*step(reference+dot(slope,diff),z);
    }
  }
  float range=sq(1.-sq(d2/(.69*.69)));
  return beam[3].w*cone*nL*range*seen/(area+d2);
}

vec3 localLight(vec3 n,vec3 diffuse,vec3 f0,vec3 receiver){
  // The banks overlap. The .w bounds only reject fragments outside
  // range. Use the projected cone and shadow tile for each real light.
  if(v_world_pos.z>u_lamp0.w&&v_world_pos.z<u_lamp1.w)return vec3(0.);
  vec3 g=receiver*inversesqrt(max(dot(receiver,receiver),1.e-35));
  vec3 flux=vec3(0.);
  for(int seat=0;seat<2;seat++){
    bool aft=seat==1;
    if(aft?v_world_pos.z<u_lamp1.w:v_world_pos.z>u_lamp0.w)continue;
    float gain=aft?u_flood1:u_flood0;
    vec3 utility=aft?u_lamp1.rgb:u_lamp0.rgb;
    int slot=seat*7;
    if(gain>0.){
      float sum=0.;
      for(int i=0;i<6;i++)sum+=lampBeam(slot+i,n,g,i<2?.011:.016);
      flux+=vec3(1.,.895,.758)*gain*sum;
    }
    if(utility.r>0.)flux+=utility*lampBeam(slot+6,n,g,.0064);
  }
  return flux*(diffuse+f0*.16);
}

float opal(){
  // A flush insert on the formed under-brow skin only. Station, side,
  // height and fore-aft positions refer to the actual fitted support.
  vec3 q=v_world_pos;
  q.x=abs(q.x);
  q-=abs(q.z-u_brow0.z)<abs(q.z-u_brow1.z)?u_brow0:u_brow1;
  float radius=length(q.xz/vec2(.0092,.0047));
  float bezel=.44*exp(-sq((radius-.938)/.042));
  float opal=(.53+.57*exp(-2.6*radius*radius))*(1.-smoothstep(.782,.85,radius));
  return abs(q.y)<.005?opal+bezel:0.;
}
float consoleAperture(){
  // Only the optical islands on the F2 hardware portion of each tub.
  vec2 uv=v_uv*2048.;
  if(uv.x<1136.||uv.x>1417.||uv.y>281.)return 0.;
  float r=length(uv-vec2(1284.5,148.5))*.1;
  return (.37+.96*exp(-.077*r*r))*(1.-smoothstep(4.56,4.95,r))+
    .083*exp(-sq((r-5.56)/.38));
}
vec3 reflected(vec3 n,vec3 v){
  vec3 r=reflect(-v,n);
  int id=(v_local.x>0.?1:0)+(v_instrument.z< -7.5?2:0);
  vec4 tile=u_tile[id];
  if(tile.z<1.)return u_labels>0?vec3(1.,1.,0.):horizon(r,.07);
  vec4 x=u_mirror[id]*vec4(v_world_pos,1.);
  vec4 d=u_mirror[id]*vec4(r,0.);
  vec4 trial=x+.94*d;
  vec2 uv=(.5+.5*trial.xy/max(trial.w,.00001))*tile.zw;
  float z=2.*textureLod(u_rear_depth,(tile.xy+clamp(uv,vec2(.5),tile.zw-.5))/1024.,0.).r-1.;
  float t=(z*x.w-x.z)/(d.z-z*d.w);
  // One depth reprojection. For empty rays use angular coordinates at
  // infinity. Capture the scene through its actual intervening glazing.
  vec4 at=z>.999999?d:x+clamp(t,.001,20.)*d;
  vec2 a=(.5+.5*at.xy/max(.0001,at.w))*tile.zw;
  if(at.w<=0.||any(lessThan(a,vec2(0.)))||any(greaterThan(a,tile.zw)))
    return u_labels>0?vec3(1.,1.,0.):horizon(r,.07);
  vec2 position=tile.xy+clamp(a,vec2(.5),tile.zw-.5);
  if(u_labels==1)return texelFetch(u_rear,ivec2(position),0).rgb;
  vec3 value=textureLod(u_rear,position/1024.,0.).rgb;
  #ifdef NORMALIZED_TARGET
    if(u_labels==0)value*=4.;
  #endif
  return value;
}

vec3 emission(vec3 base,vec3 chart,float aperture,float nv){
  float role=round(v_instrument.z);
  vec3 e=max(v_response.rgb,vec3(0.));
  if(role== -10.||role== -11.){
    float coverage=role== -11.?1.74*max(0.,opal()-.46):consoleAperture();
    return e+coverage*v_instrument.w*vec3(1.,.895,.758);
  }
  if(role>.5)return e+phosphor(v_instrument.xy,role,chart.g);
  if(role== -1.){
    // Existing stencil coverage is continuous in linear light, even
    // below a single pixel. Keep the unprinted rim optically separate.
    return e*(.021+1.85*peak(chart));
  }
  if(role== -2.||role== -3.){
    float rr=dot(v_instrument.xy,v_instrument.xy);
    float beam=role== -3.?1.+.48*exp(-6.*rr)-.73*rr:
      .027+1.64*exp(-15.*rr)+.08*exp(-2.4*rr);
    return e*beam*(.71+1.03*chart.g);
  }
  if(role== -4.)return wheelSignal(v_local*1000.,e.r/5.7,nv,false);
  if(role== -13.)return wheelSignal(v_local*1000.,v_instrument.w,nv,true);
  if(role== -14.||role== -15.||role== -16.){
    vec2 radial=role== -16.?v_local.xy/.0034:v_local.xz/(role== -14.?.0059:.00349);
    float rr=dot(radial,radial);
    float disk=.17+.93*exp(-1.52*rr)+.62*exp(-5.48*rr);
    vec3 filterRGB=role== -15.?vec3(1.,.94,.66):vec3(.77,1.,.55);
    return e*filterRGB*disk*(.60+.40*nv);
  }
  if(role== -5.||role== -6.){
    vec2 radial=v_local.xy/(role== -5.?.0082:.0045);
    float rr=dot(radial,radial);
    float core=.065+.56*exp(-1.8*rr)+1.21*exp(-6.*rr);
    return e*(role== -5.?vec3(.77,1.,.53):vec3(1.,1.,.9))*core*(.59+.41*nv);
  }
  if(role<0.)return e;
  float power=v_instrument.w;
  if(power<=0.)return e;
  // Internally lit ink and edge-lit legends. A continuous coverage
  // response preserves small lettering and leaves dark stock unlit.
  vec3 ink=u_stencil!=0?vec3(.82*aperture):max(base-vec3(.026),vec3(0.));
  return e+vec3(1.,.882,.716)*power*.76*ink;
}

vec3 apertureEdge(vec3 a,vec3 b){
  vec3 x=cross(a,b);
  float len=max(.00001,length(x));
  return x*(atan(len,dot(a,b))/len);
}
float opening(vec3 p,vec3 n){
  // Project the four long edges of the light opening onto the unit
  // sphere. The integral of its cosine-weighted solid angle is the
  // sum of the four oriented arcs, divided by 2 pi. This gives the
  // footwell and the raised shoulders different *directional* fill.
  vec3 c=vec3(0.,.046,-.019)-p;
  c.y=max(.034,c.y);
  vec3 x=vec3(.4,0.,0.),z=vec3(0.,0.,.675);
  vec3 a=c-x-z,b=c-x+z,d=c+x+z,f=c+x-z;
  vec3 integral=apertureEdge(a,b)+apertureEdge(b,d)+apertureEdge(d,f)+apertureEdge(f,a);
  return sat(dot(n,integral)/(2.*PI));
}
float skyPatch(vec3 p,vec3 r,float rough){
  // A rough reflected lobe sees either an opening towards the canopy
  // or the much darker structure and seat below the rails.
  float t=max(.034,.046-p.y)/max(.00001,r.y);
  vec2 hit=abs(p.xz+r.xz*t+vec2(0.,.019))-vec2(.40,.675);
  float width=.051+min(1.5,t)*rough*rough;
  float corner=max(hit.x,hit.y)+.026*exp(-abs(hit.x-hit.y)*9.);
  return smoothstep(-.01,.09,r.y)*(1.-smoothstep(-width,width,corner));
}

vec4 canopyLight(vec3 p,vec3 n,vec3 r,float rough){
  float cabin=(1.-smoothstep(.411,.451,max(abs(p.x),.36*abs(p.z))))*(1.-smoothstep(.015,.12,p.y));
  float vault=opening(p,n);
  vec3 upper=u_sky_col*vec3(1.,1.,.96);
  vec3 lower=u_ground_col*vec3(1.22,1.04,.86);
  float depth=smoothstep(-.94,-.015,p.y);
  vec3 incident=mix(mix(lower,upper,.5+.5*n.y),
    lower*(.16+.40*depth)*(.86+.14*n.y)+upper*(.047+.091*depth+.057*(1.+n.y)+.84*vault),cabin);
  return vec4(incident,mix(1.,skyPatch(p,r,rough),cabin));
}

vec4 cabinLight(vec3 n,vec3 r,float rough){
  // Across the raised divider blend the two fixed openings' irradiance
  // and reflection visibility. Translating one opening through the
  // bulkhead would introduce a spurious overhead highlight.
  const vec3 offset=vec3(0.,.13,1.43);
  float weight=smoothstep(.44,.74,v_world_pos.z);
  vec4 light=canopyLight(v_world_pos-(weight>=1.?offset:vec3(0.)),n,r,rough);
  if(weight>0.&&weight<1.)
    light=mix(light,canopyLight(v_world_pos-offset,n,r,rough),weight);
  return light;
}

vec3 metalReflection(vec3 base,vec3 r,float nv,float rough,float seesSky,vec3 outside,vec3 incident){
  // A blocked reflection sees nearby paint. Use the *opposing* surface
  // orientation under the diffuse sky and ground, rather than lighting
  // a second copy of the receiver with its own aperture and normal.
  vec3 paint=.18*mix(u_sky_col,u_ground_col,.5+.5*r.y);
  vec3 incoming=mix(mix(paint,outside,seesSky),incident,rough);
  // Cosine-weighted GGX single-scatter energy at unit reflectance.
  // Fit to angular integration of directLight, with alpha=rough^2.
  float alpha=rough*rough;
  float loss=alpha*rough/(1.+.69*alpha*alpha);
  vec3 f0=clamp(base,0.,1.);
  vec3 f=f0+(1.-f0)*pow5(1.-nv)/(1.+6.*alpha);
  // Mean Schlick Fresnel under cosine sampling. Returned paths form
  // a geometric series, each attenuated by another reflection.
  vec3 meanF=f0+(1.-f0)/21.;
  vec3 multiple=meanF*meanF*loss/(1.-meanF*loss);
  return (1.-loss)*(f*incoming+multiple*incident);
}

float acrylicAlpha(float f){return .037+.87*f;}

#ifdef NORMALIZED_TARGET
void shadeSurface(){
#else
void main(){
#endif
  vec3 receiver=cross(dFdx(v_world_pos),dFdy(v_world_pos));
  if(isnan(gl_FragCoord.z))discard;
  if(u_capture!=0&&dot(vec4(v_world_pos,1.),u_clip)<0.)discard;
  if(u_shade_mode>=4){out_color=vec4(vec3(u_shade_mode==4?1.:0.),1.);return;}
  if(u_shade_mode==3){out_color=vec4(mix(vec3(.08,.78,.54),vec3(.98,.75,.15),v_response.w),1.);return;}
  if(u_shade_mode==2){out_color=vec4(.055,.08,.105,1.);return;}
  vec3 pointing=safe(v_world_norm),face=gl_FrontFacing?pointing:-pointing;
  if(u_labels==2){
    // Diagnostic of the actual blend paths. Red measures incident
    // acrylic opacity. Green measures reflected acrylic as received.
    if(u_finish==11&&u_capture==0&&gl_FrontFacing)
      out_color=vec4(0.,reflected(face,safe(u_cam_pos-v_world_pos)).g,1.,1.);
    else if(u_finish==8){
      float a=acrylicAlpha(fresnel(vec3(.039),sat(dot(face,safe(u_cam_pos-v_world_pos)))).g);
      out_color=u_capture==0?vec4(a,0.,0.,a):vec4(0.,a,0.,a);
    }else out_color=vec4(0.,0.,0.,u_base_color.a<.99?0.:1.);
    return;
  }
  if(u_labels==3){
    float id=v_response.w;
    out_color=vec4(vec2(mod(id,32.),floor(id/32.))*(8./255.),1.,1.);
    return;
  }
  if(u_labels==1){
    // First opaque return. Preserve depth testing, clipping, glass motion
    // and projection while replacing radiance by the primitive address.
    vec3 value=vec3(0.);
    if(u_capture!=0){
      float id=v_response.w;
      value.rg=vec2(mod(id,32.),floor(id/32.))*(8./255.);
    }else if(u_finish==11&&gl_FrontFacing){
      value=reflected(face,safe(u_cam_pos-v_world_pos));
      value.b=1.;
    }
    out_color=vec4(value,1.);
    return;
  }
  vec3 n=normalMap(pointing);
  if(!gl_FrontFacing)n=-n;
  if(u_shade_mode==1){out_color=vec4(n*.5+.5,1.);return;}
  vec3 v=safe(u_cam_pos-v_world_pos),l=normalize(u_sun_dir);
  vec4 color=u_has_base_tex>.5?texture(u_base_tex,v_uv):vec4(1.);
  vec3 base=(v_response.x<0.?-v_response.rgb:u_base_color.rgb)*color.rgb;
  if(u_finish==19)base=cameraCell(base,1000.*v_world_pos,1000.*u_cam_pos,v_instrument.w);
  if(v_instrument.z== -11.)base=mix(base,vec3(.182,.174,.151),opal());
  vec3 orm=u_has_orm_tex>.5?texture(u_orm_tex,v_uv).rgb:vec3(1.);
  float rough=clamp(u_roughness*orm.g,.065,1.),metal=sat(u_metallic*orm.b);
  finishing(base,rough,n);
  float nv=sat(dot(n,v));
  vec3 r=reflect(-v,n);
  if(u_finish==11&&gl_FrontFacing&&u_capture==0){
    out_color=vec4(reflected(n,v)*vec3(.858,.887,.89),1.);
    return;
  }
  bool glass=u_base_color.a<.99;
  bool crystal=u_finish==7;
  // Widen only unresolved microfacets. The fourth power of roughness
  // below is the GGX squared slope, not the perceptual slider.
  float sigma=.085*(dot(dFdx(n),dFdx(n))+dot(dFdy(n),dFdy(n)));
  rough=sqrt(clamp(rough*rough+min(.12,sigma),.0064,1.));
  float ao=orm.r*(glass?1.:contact());
  vec3 f0=glass?vec3(crystal?.012:.039):mix(vec3(.04),base,metal);
  if(u_finish==2)f0=vec3(.028);
  vec3 diffuse=(1.-metal)*base;
  vec3 direct=directLight(n,v,l,f0,glass?vec3(0.):diffuse,rough)*u_sun_col;
  if(dot(n,l)>0.)direct*=sunlight(receiver,l);else direct*=0.;
  // The opening overhead subtends less of the hemisphere deep in
  // either tub. Direct shadows above use the actual aircraft geometry.
  vec4 aperture=cabinLight(n,r,rough);
  vec3 incident=aperture.rgb;
  if(!glass)direct*=1.7;
  vec3 ambient=ao*incident*diffuse*(1.-f0);
  float seesSky=aperture.a;
  vec3 outside=horizon(r,max(.085,rough));
  vec3 reflectedSky=mix(mix(.127*incident,outside,seesSky),incident,rough);
  vec3 f=fresnel(f0,nv);
  vec3 envSpec=f*reflectedSky*(1.-.64*rough)*ao;
  if(!glass&&metal>0.){
    vec3 dielectric=fresnel(vec3(.04),nv)*reflectedSky*(1.-.64*rough);
    vec3 conductor=metalReflection(base,r,nv,rough,seesSky,outside,incident);
    envSpec=ao*mix(dielectric,conductor,metal);
  }
  vec3 e=emission(base,color.rgb,color.a,nv);
  if(v_response.a>.01)e+=vec3(.95,.65,.12)*(.28+pow5(1.-nv))*v_response.a;
  if(!glass){
    vec3 diffuseLamp=localLight(n,diffuse,f0,receiver)*ao;
    out_color=vec4(ambient+direct+envSpec+e+diffuseLamp,1.);
    return;
  }
  float alpha=sat(u_base_color.a*color.a+f.g*(1.-u_base_color.a));
  float path=clamp(u_base_color.a/(.53+.47*nv),0.,1.);
  if(crystal){
    // Coated instrument glass sees only a fraction of the outside
    // hemisphere through its hood. The dial itself is behind it.
    envSpec*=.19;alpha=.036+.78*f.g;
  }
  if(u_finish==8)alpha=acrylicAlpha(f.g);
  if(u_finish==10)alpha=.085+.8*f.g;
  if(u_has_disp_tex>.5&&u_sight_mode!=0){
    // Parallel sight rays share the same illuminated point. Preserve the
    // separate glass-bound calibration grid and asymmetric test pattern.
    vec3 ray=v_world_pos-u_cam_pos;
    vec2 st=v_uv;
    float denom=ray.z-u_glass.w*ray.y;
    if(u_sight_mode!=2){
      float depth=(u_glass.z-u_glass.w*u_glass.y)/min(-.0001,denom);
      st=vec2(.5)+(depth*ray.xy-u_glass.xy)*vec2(1.,-1.)/u_span;
    }
    vec4 glyph=texture(u_disp_tex,st);
    if(denom<-.001&&all(greaterThanEqual(st,vec2(0.)))&&all(lessThanEqual(st,vec2(1.)))){
      float gain=u_sight_mode==1?u_reticle_gain:1.;
      e+=glyph.rgb*glyph.a*(2.4*gain);
      alpha=max(alpha,glyph.a*.97*min(1.,gain));
    }
  }
  vec3 tint=path*incident*base*(u_finish==8?.085:crystal?.1:.51);
  out_color=vec4(tint+envSpec+direct+e,alpha);
}
#ifdef NORMALIZED_TARGET
void main(){
  shadeSurface();
  if(u_labels==0&&u_shade_mode==0)out_color.rgb*=.25;
}
#endif
