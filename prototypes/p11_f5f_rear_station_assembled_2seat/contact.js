/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// The opaque eye pass supplies physical depth and unfolded view normal.
// Query four horizons with a different azimuth at neighbouring pixels.
// Restrict the spatial average to the same receiver before using it on
// indirect light. Nothing survives a viewpoint or pose change.
function compileContact(vertex){
  const common=`#version 300 es
  precision highp float;
  precision highp int;
  precision highp sampler2D;
  uniform mat4 u_proj;
  uniform sampler2D u_depth,u_normal,u_raw;
  out vec4 result;
  vec3 pointAt(ivec2 index,vec2 size,vec2 projection,float depth){
    vec2 ndc=(vec2(index)+.5)*2./size-1.;
    return depth*vec3((ndc+u_proj[2].xy)/projection,-1.);
  }
  float axial(ivec2 index){
    float d=texelFetch(u_depth,index,0).r;
    return u_proj[3][2]/min(-1.e-7,2.*d-1.+u_proj[2][2]);
  }
  vec2 encodeZ(float distance){
    float z=clamp(floor(distance*8192.+.5),0.,65535.);
    return vec2(floor(z/256.),mod(z,256.))/255.;
  }
  float decodeZ(vec2 rg){return dot(rg,vec2(65280.,255.)/8192.);}
  `;
  const horizon=compileProgram(gl,vertex,common+`
  void main(){
    if(isnan(gl_FragCoord.z))discard;
    ivec2 index=ivec2(gl_FragCoord.xy),extent=textureSize(u_depth,0);
    vec2 size=vec2(extent),projection=vec2(u_proj[0][0],u_proj[1][1]);
    float z=axial(index);
    if(z>=7.999){result=vec4(1.);return;}
    vec3 p=pointAt(index,size,projection,z);
    vec3 n=normalize(texelFetch(u_normal,index,0).rgb*2.-1.);
    float pixel=.5*size.y*projection.y/z;
    float angle=float((index.x*5+index.y*7)&15)*(1.5707963/16.);
    vec2 dir=vec2(cos(angle),sin(angle));
    float lost=0.;
    const float radius[4]=float[](.0014,.0039,.0107,.0253);
    for(int j=0;j<4;j++){
      float top=0.;
      for(int i=0;i<4;i++){
        float steps=max(1.+float(i),min(radius[i]*pixel,24.*float(i+1)));
        ivec2 tap=ivec2(floor(gl_FragCoord.xy+dir*steps));
        if(any(lessThan(tap,ivec2(0)))||any(greaterThanEqual(tap,extent)))continue;
        vec3 d=pointAt(tap,size,projection,axial(tap))-p;
        float span=length(d);
        float sine=max(0.,(dot(n,d)-.00023)/max(.0001,span)-.064);
        top=max(top,sine*sine*(1.-smoothstep(.01,.047,span)));
      }
      lost+=top;
      dir=vec2(-dir.y,dir.x);
    }
    result=vec4(1.-.239*lost,encodeZ(z),max(0.,dot(-normalize(p),n)));
  }`);
  const filter=compileProgram(gl,vertex,common+`
  void main(){
    if(isnan(gl_FragCoord.z))discard;
    ivec2 index=ivec2(gl_FragCoord.xy),extent=textureSize(u_raw,0);
    vec2 size=vec2(extent),projection=vec2(u_proj[0][0],u_proj[1][1]);
    vec4 center=texelFetch(u_raw,index,0);
    float depth=decodeZ(center.gb);
    if(depth>=7.999){result=center;return;}
    vec3 p=pointAt(index,size,projection,depth);
    vec3 n=normalize(texelFetch(u_normal,index,0).rgb*2.-1.);
    float width=2.*depth/(size.y*projection.y);
    float soft=.00024+.6*width;
    vec2 sum=vec2(center.r,1.);
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){
      if(x==0&&y==0)continue;
      ivec2 tap=clamp(index+ivec2(x,y),ivec2(0),extent-1);
      vec4 value=texelFetch(u_raw,tap,0);
      vec3 d=pointAt(tap,size,projection,decodeZ(value.gb))-p;
      float plane=abs(dot(n,d));
      float weight=(1.-smoothstep(soft,soft*2.,plane))*
        (1.-smoothstep(.001+3.*width,.002+8.*width,abs(d.z)));
      sum+=vec2(value.r,1.)*weight*(x*y==0?.89:.74);
    }
    result=vec4(sum.x/sum.y,center.gba);
  }`);
  return {horizon,filter};
}

function contactField(proj){
  gl.disable(gl.DEPTH_TEST);gl.disable(gl.BLEND);gl.disable(gl.CULL_FACE);
  gl.bindVertexArray(null);
  for(const [pass,target,program] of [
    ['horizon',studio.horizons,studio.contactPass.horizon],
    ['bilateral',studio.ambient,studio.contactPass.filter],
  ]){
    phase(pass);
    gl.bindFramebuffer(gl.FRAMEBUFFER,target.fb);
    gl.useProgram(program);
    gl.uniformMatrix4fv(gl.getUniformLocation(program,'u_proj'),false,proj);
    for(const [i,key,texture] of [[0,'u_depth',studio.contact.depth],
      [1,'u_normal',studio.contact.color],[2,'u_raw',studio.horizons.color]]){
      const loc=gl.getUniformLocation(program,key);
      if(loc===null)continue;
      gl.activeTexture(gl.TEXTURE0+i);
      gl.bindTexture(gl.TEXTURE_2D,texture);
      gl.uniform1i(loc,i);
    }
    gl.drawArrays(gl.TRIANGLES,0,3);
  }
}
