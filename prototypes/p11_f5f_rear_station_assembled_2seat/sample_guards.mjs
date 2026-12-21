/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Extra veto on the exporter's candidate list. No production shader,
// colour, depth bias, exposure or camera is modified. The independent
// full/cut comparison in retained_views.mjs still checks every RGBA byte.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {buildViews} from './retained_views.mjs';
import {apertures,secondarySource,inspectSecondary} from './guard_passes.mjs';

// Reproduce the viewer's calculation order and precision. Parent
// transforms are resolved in the exporter. Moving and optical parts
// have been removed from both the blocker and the candidate sets.
function create(chunks,ranges,secondary){
  function mat4Perspective(fovYRad, aspect, near, far) {
    const f = 1.0 / Math.tan(fovYRad * 0.5);
    const nf = 1.0 / (near - far);
    return new Float32Array([
      f/aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far+near)*nf, -1,
      0, 0, 2*far*near*nf, 0,
    ]);
  }
  function mat4LookAt(eye, target, up) {
    let zx = eye[0]-target[0], zy = eye[1]-target[1], zz = eye[2]-target[2];
    let zl = Math.hypot(zx, zy, zz) || 1;
    zx /= zl; zy /= zl; zz /= zl;
    let xx = up[1]*zz - up[2]*zy;
    let xy = up[2]*zx - up[0]*zz;
    let xz = up[0]*zy - up[1]*zx;
    let xl = Math.hypot(xx, xy, xz) || 1;
    xx /= xl; xy /= xl; xz /= xl;
    const yx = zy*xz - zz*xy;
    const yy = zz*xx - zx*xz;
    const yz = zx*xy - zy*xx;
    return new Float32Array([
      xx, yx, zx, 0,
      xy, yy, zy, 0,
      xz, yz, zz, 0,
      -(xx*eye[0]+xy*eye[1]+xz*eye[2]),
      -(yx*eye[0]+yy*eye[1]+yz*eye[2]),
      -(zx*eye[0]+zy*eye[1]+zz*eye[2]),
      1,
    ]);
  }
  const raw=atob(chunks.join('')), bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
  secondary(bytes,ranges,mat4Perspective,mat4LookAt);
  const canvas=document.createElement('canvas');
  canvas.width=1200;canvas.height=800;
  const g=canvas.getContext("webgl2",{antialias:true,preserveDrawingBuffer:true});
  const program=g.createProgram();
  function shader(type,src){
    const s=g.createShader(type);g.shaderSource(s,src);g.compileShader(s);
    if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));
    g.attachShader(program,s);
  }
  shader(g.VERTEX_SHADER,`#version 300 es
    precision highp float;
    layout(location=0) in vec3 a_pos;
    layout(location=1) in vec4 a_color;
    layout(location=4) in mat4 u_model;
    uniform mat4 u_view,u_proj;
    flat out vec4 v;
    void main(){
      vec4 wp=vec4((u_model*vec4(a_pos,1.)).xyz,1.);
      gl_Position=u_proj*u_view*wp;v=a_color;
    }`);
  shader(g.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    flat in vec4 v;
    out vec4 out_color;
    void main(){out_color=v;}`);
  g.linkProgram(program);
  if(!g.getProgramParameter(program,g.LINK_STATUS))throw Error(g.getProgramInfoLog(program));
  g.useProgram(program);
  const u_view=g.getUniformLocation(program,'u_view'),u_proj=g.getUniformLocation(program,'u_proj');
  const bb=g.createBuffer();
  g.bindBuffer(g.ARRAY_BUFFER,bb);
  g.bufferData(g.ARRAY_BUFFER,bytes,g.STATIC_DRAW);
  g.enableVertexAttribArray(0);g.vertexAttribPointer(0,3,g.FLOAT,false,28,0);
  g.enableVertexAttribArray(1);g.vertexAttribPointer(1,4,g.FLOAT,false,28,12);
  g.enable(g.DEPTH_TEST);g.disable(g.CULL_FACE);g.disable(g.BLEND);g.disable(g.DITHER);
  g.vertexAttrib4f(4,1,0,0,0);g.vertexAttrib4f(5,0,1,0,0);g.vertexAttrib4f(6,0,0,1,0);
  g.clearColor(0,0,0,0);
  const pixels=new Uint8Array(1200*800*4),last=new Uint8Array(pixels.length);
  window.guard=(o,w,h,bias)=>{
    if(w*h*4>pixels.length)throw Error('Camera dimensions');
    if(w!==canvas.width||h!==canvas.height){canvas.width=w;canvas.height=h;}
    g.viewport(0,0,w,h);
    g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
    const view=mat4LookAt(o.eye,o.target,[0,1,0]);
    const proj=mat4Perspective((o.fov*Math.PI)/180,w/h,o.near,200.);
    g.uniformMatrix4fv(u_view,false,view);
    g.uniformMatrix4fv(u_proj,false,proj);
    const hits=new Set();
    let n=0;
    last.fill(0);
    // Opaque blockers first. Draw possible cuts last, winning ties.
    // Repeat once with a quarter-pixel slope allowance and two extra
    // depth units in favour of retaining nearly exposed edges.
    for(let pass=1;pass<=4;pass++){
      for(let i=pass===1?0:1;i<ranges.length;++i){
        if(i){
          g.enable(g.SAMPLE_COVERAGE);
          g.sampleCoverage(pass*.25,false);
        }else g.disable(g.SAMPLE_COVERAGE);
        g.depthFunc(i?g.LEQUAL:g.LESS);
        if(i&&bias){
          g.enable(g.POLYGON_OFFSET_FILL);
          g.polygonOffset(-.25,-2);
        }else g.disable(g.POLYGON_OFFSET_FILL);
        for(const [first,count,q] of ranges[i]){
          g.vertexAttrib4f(7,...q,1);
          g.drawArrays(g.TRIANGLES,first,count);
        }
      }
      g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,pixels);
      if(g.getError()!==g.NO_ERROR||g.isContextLost())throw Error('Visibility readback');
      // Incremental coverage isolates the four samples. Each code
      // channel is a multiple of four so the resolve is exact. The
      // alpha increment and blue checksum must agree at every sample.
      for(let i=0;i<4*w*h;i+=4){
        const da=pixels[i+3]-last[i+3];
        if(da===0)continue;
        const a=pixels[i]-last[i],b=pixels[i+1]-last[i+1],c=pixels[i+2]-last[i+2];
        const high=c>>2,k=a+b*64+high*4096;
        if(da!==63||a<0||b<0||c<0||a>63||b>63||c>63||(k*23+b*5+high)%4!==c%4)
          throw Error('Invalid coverage code');
        n++;
        hits.add(k);
      }
      last.set(pixels);
    }
    return {samples:n,hits:[...hits]};
  };
  return [g.getParameter(g.DEPTH_BITS),g.getParameter(g.SAMPLES)];
}

export async function protect({scratch,evaluate,errors,trial=false}){
  const source=readFileSync(scratch+'edge_probes.json');
  const plan=JSON.parse(source);
  const payload=readFileSync(scratch+'edge_probes.bin');
  const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
  if(digest(payload)!==plan.payload)throw Error('Stale geometry');
  const before=readFileSync(scratch+'before_visibility.glb');
  if(digest(before)!==plan.input_sha256)throw Error('Stale previsibility model');
  const rows=buildViews(plan.cameras),seen=new Set();
  await evaluate('window.payload=[]');
  for(let j=0;j<payload.length;j+=300000){
    const chunk=payload.subarray(j,j+300000).toString('base64');
    await evaluate('payload.push("'+chunk+'")');
  }
  const init='('+create.toString()+')(payload,'+JSON.stringify(plan.ranges)+','+secondarySource(apertures(before))+')';
  const [depth,samples]=await evaluate(init);
  if(depth<24||samples!==4)throw Error('Expected 24-bit depth and four samples');
  if(trial){
    const previous=JSON.parse(readFileSync(scratch+'edge_protection.json'));
    if(previous.plan!==digest(source))throw Error('Stale edge guard');
    for(const k of previous.protect)seen.add(k);
    const mounts=plan.mounts||JSON.parse(readFileSync(scratch+'p5bench/trial_mounts.json'));
    const test=await inspectSecondary({rows,evaluate,errors,seen,count:plan.count,mounts});
    writeFileSync(scratch+'p5bench/guard_trial.json',JSON.stringify({test,retained:[...seen]},null,2));
    return;
  }
  const passes=[];
  for(const bias of [false,true]){
    const tally={biased:bias,samples:0,frames:0};
    for(const {key,opts,square} of rows){
      const args=[opts,square?672:1200,square?672:800,bias];
      const row=await evaluate('guard(...'+JSON.stringify(args)+')');
      if(errors.length)throw Error(errors.join(' / '));
      for(const id of row.hits){
        if(!Number.isInteger(id)||id<0||id>=plan.count)throw Error('Invalid triangle in '+key);
        seen.add(id);
      }
      tally.samples+=row.samples;
      tally.frames++;
    }
    tally.retained=seen.size;
    passes.push(tally);
    console.log('Edge veto',tally);
  }
  const secondary=await inspectSecondary({rows,evaluate,errors,seen,count:plan.count,mounts:plan.mounts});
  const stats={depth,samples,passes,secondary,retained:seen.size};
  const report={plan:digest(source),stats,protect:[...seen].sort((a,b)=>a-b)};
  writeFileSync(scratch+'edge_protection.json',JSON.stringify(report)+'\n');
}
