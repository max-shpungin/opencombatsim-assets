/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Injected only by the offline CDP tests, after the measured draw.
// D24 texture values are read as binary32, never a grayscale conversion.
export function installProbe(){
  const g=document.getElementById('gl-canvas').getContext('webgl2');
  const ext=g.getExtension('WEBGL_debug_renderer_info');
  const renderer=ext?g.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown';
  const program=g.createProgram();
  function link(type,source){
    const shader=g.createShader(type);
    g.shaderSource(shader,source);g.compileShader(shader);
    if(!g.getShaderParameter(shader,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(shader));
    g.attachShader(program,shader);
    g.deleteShader(shader);
  }
  link(g.VERTEX_SHADER,`#version 300 es
    void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,1.,1.);}`);
  link(g.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    precision highp int;
    uniform highp sampler2D source;
    uniform int level;
    uniform ivec2 origin;
    uniform bool depth;
    out vec4 color;
    void main(){
      if(isnan(gl_FragCoord.z))discard;
      vec4 c=texelFetch(source,ivec2(gl_FragCoord.xy)+origin,level);
      if(!depth)color=c;
      else{
        uint z=floatBitsToUint(c.r);
        color=vec4(uvec4(z,z>>8,z>>16,z>>24)&255u)/255.;
      }
    }`);
  g.linkProgram(program);
  if(!g.getProgramParameter(program,g.LINK_STATUS))throw Error(g.getProgramInfoLog(program));
  const target=g.createFramebuffer();
  const output=g.createTexture();
  function field(texture,w,h,{x=0,y=0,level=0,depth=false}={}){
    const prog=g.getParameter(g.CURRENT_PROGRAM),vp=g.getParameter(g.VIEWPORT);
    const slot=g.getParameter(g.ACTIVE_TEXTURE),dither=g.isEnabled(g.DITHER);
    g.useProgram(program);g.bindVertexArray(null);
    g.disable(g.CULL_FACE);g.disable(g.DEPTH_TEST);g.disable(g.BLEND);
    g.disable(g.DITHER);
    g.activeTexture(g.TEXTURE0);
    g.bindTexture(g.TEXTURE_2D,output);
    g.texImage2D(g.TEXTURE_2D,0,g.RGBA8,w,h,0,g.RGBA,g.UNSIGNED_BYTE,null);
    g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.NEAREST);
    g.bindFramebuffer(g.FRAMEBUFFER,target);
    g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,output,0);
    if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('Probe target');
    g.viewport(0,0,w,h);
    g.bindTexture(g.TEXTURE_2D,texture);
    g.uniform1i(g.getUniformLocation(program,'source'),0);
    g.uniform1i(g.getUniformLocation(program,'level'),level);
    g.uniform2i(g.getUniformLocation(program,'origin'),x,y);
    g.uniform1i(g.getUniformLocation(program,'depth'),+depth);
    g.drawArrays(g.TRIANGLES,0,3);
    const bytes=read(w,h);
    g.bindFramebuffer(g.FRAMEBUFFER,null);
    g.useProgram(prog);g.activeTexture(slot);g.viewport(...vp);
    if(dither)g.enable(g.DITHER);
    return bytes;
  }
  function read(w,h,fp=false){
    const bytes=fp?new Float32Array(w*h*4):new Uint8Array(w*h*4);
    g.readPixels(0,0,w,h,g.RGBA,fp?g.FLOAT:g.UNSIGNED_BYTE,bytes);
    const err=g.getError();
    if(err)throw Error('GPU probe '+err);
    return bytes;
  }
  async function hash(bytes){
    const d=await crypto.subtle.digest('SHA-256',bytes);
    return Array.from(new Uint8Array(d),v=>v.toString(16).padStart(2,'0')).join('');
  }
  async function layers(mirrors){
    const f=ocsProbe.fields(),output={};
    if(!f.linear)throw Error('Expected the linear floating point path');
    for(const name of ['resolve','sun','contact','ambient',...(mirrors?['mirrors']:[]),...(f.lamps?['lamps']:[])]){
      const {fb,w,h,depth,color}=f[name];
      if(depth){
        const b=field(depth,w,h,{depth:true});
        const d=new Float32Array(b.buffer);
        let hits=0;
        for(const z of d){
          if(!(z>=0&&z<=1))throw Error('Depth format '+name);
          hits+=Number(z<1);
        }
        if(name!=='mirrors'&&!hits)throw Error('No coverage '+name);
        output[name+'_D24']={w,h,hits,digest:await hash(b)};
      }
      if(color){
        g.bindFramebuffer(g.FRAMEBUFFER,fb);
        const b=read(w,h,name==='resolve'||name==='mirrors');
        g.bindFramebuffer(g.FRAMEBUFFER,null);
        if(b instanceof Float32Array){
          for(let i=0;i<b.length;i++)if(!Number.isFinite(b[i])||i%4===3&&b[i]!==1)
            throw Error('Nonfinite radiance or lost opacity '+name+' '+i+' '+b[i]);
        }
        output[name+'_color']={w,h,digest:await hash(b)};
      }
    }
    return output;
  }
  async function mip(name,w,h){
    const chart=ocsProbe.charts().find(x=>x.name===name);
    if(!chart)throw Error('Unknown chart '+name);
    const bytes=field(chart.texture,w,h,{level:2});
    const stream=new Blob([bytes]).stream().pipeThrough(new CompressionStream('gzip'));
    const data=new Uint8Array(await new Response(stream).arrayBuffer());
    let binary='';
    for(let i=0;i<data.length;i+=8192)binary+=String.fromCharCode(...data.subarray(i,i+8192));
    return {w,h,srgb:chart.srgb,digest:await hash(bytes),base64:btoa(binary)};
  }
  window.ocsGpu={renderer,field,layers,hash,read,mip};
  return renderer;
}
