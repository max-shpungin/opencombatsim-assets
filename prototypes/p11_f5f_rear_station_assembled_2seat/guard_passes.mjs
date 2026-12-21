/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// In addition to the four original colour samples and biased edge trial,
// test the *actual texel centres* of the depth, light and reflection passes.
import {hoodAngle,mirrorProjection,sunProjection,beamProjection,utilityCone,SUN_RAYS} from './mirror_projection.mjs';

export function pupilRows(hood,pose,seat,side,m){
  const local=[side*.351*Math.cos(40.5*Math.PI/180),seat?.218373437:.029720064,seat?-1.209:-1.276];
  const center=[0,1,2].map(i=>m[i]*local[0]+m[i+4]*local[1]+m[i+8]*local[2]+m[i+12]);
  const shifts=[[-32,0,0],[0,0,0],[32,0,0],[120,31,-70],[-120,-40,-42],[0,95,39]];
  return (hood?[[0,0,0]]:shifts).map(([x,y,z],index)=>{
    const eye=[x*.001,(seat*130+y)*.001,(seat*1430+z)*.001];
    const range=Math.hypot(...eye.map((a,i)=>a-center[i]));
    const fov=360/Math.PI*Math.atan(.118/range);
    const key=(seat?'rear':'front')+(side>0?'R':'L')+'_h'+pose+'_eye'+index;
    return {key,seat,side,pose,hood,eye,center,fov};
  });
}

export function apertures(bytes){
  const size=bytes.readUInt32LE(12);
  const glb=JSON.parse(bytes.subarray(20,20+size).toString('utf8'));
  const lenses=[];
  for(const [seat,name] of ['PilotCanopy_Frame','InstructorCanopy_Frame'].entries()){
    let i=glb.nodes.findIndex(n=>n.name===name);
    const mesh=glb.meshes[glb.nodes[i].mesh];
    const p=mesh.primitives.find(p=>glb.materials[p.material].name==='Silvered mirror');
    const a=glb.accessors[p.attributes.POSITION],v=glb.bufferViews[a.bufferView];
    if(a.type!=='VEC3'||a.componentType!==5126||v.byteStride)throw Error('Unexpected aperture');
    const first=28+size+(v.byteOffset||0)+(a.byteOffset||0);
    const chain=[];
    while(i>=0){
      const node=glb.nodes[i];
      if(node.rotation||node.scale||node.matrix)throw Error('Unexpected mirror parent transform');
      chain.unshift({offset:node.translation||[0,0,0],law:JSON.parse(node.extras?.ocs_canopy_law||'null')});
      i=glb.nodes.findIndex(n=>n.children?.includes(i));
    }
    for(const side of [-1,1]){
      const points=[];
      for(let j=0;j<a.count;j++){
        const q=[0,1,2].map(k=>bytes.readFloatLE(first+(j*3+k)*4));
        if(q[0]*side>0)points.push(q);
      }
      if(points.length<105)throw Error('Incomplete mirror chart');
      lenses.push({seat,side,points,chain});
    }
  }
  return lenses;
}

// Installed once in the same local Chrome process, receiving the same
// protected/candidate streams. No material or additional triangle is
// allowed to hide a proposed deletion.
function secondary(data,ranges,perspective,lookAt,lenses){
  const canvas=document.createElement('canvas');
  const g=canvas.getContext('webgl2',{antialias:false,preserveDrawingBuffer:true});
  const program=g.createProgram();
  function shader(type,source){
    const s=g.createShader(type);
    g.shaderSource(s,source);g.compileShader(s);
    if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));
    g.attachShader(program,s);
  }
  shader(g.VERTEX_SHADER,`#version 300 es
    precision highp float;
    layout(location=0) in vec3 a_pos;
    layout(location=1) in vec4 a_color;
    layout(location=4) in mat4 model;
    uniform mat4 view,proj;
    flat out vec4 code;
    out vec3 world;
    void main(){
      vec4 wp=vec4((model*vec4(a_pos,1.)).xyz,1.);
      world=wp.xyz;code=a_color;
      gl_Position=proj*view*wp;
    }`);
  shader(g.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    flat in vec4 code;
    in vec3 world;
    uniform vec4 clip;
    out vec4 frag;
    void main(){
      if(isnan(gl_FragCoord.z)||dot(vec4(world,1.),clip)<0.)discard;
      frag=code;
    }`);
  g.linkProgram(program);
  if(!g.getProgramParameter(program,g.LINK_STATUS))throw Error(g.getProgramInfoLog(program));
  g.useProgram(program);
  g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,data,g.STATIC_DRAW);
  g.enableVertexAttribArray(0);g.vertexAttribPointer(0,3,g.FLOAT,false,28,0);
  g.enableVertexAttribArray(1);g.vertexAttribPointer(1,4,g.FLOAT,false,28,12);
  g.vertexAttrib4f(4,1,0,0,0);g.vertexAttrib4f(5,0,1,0,0);g.vertexAttrib4f(6,0,0,1,0);
  g.enable(g.DEPTH_TEST);g.disable(g.CULL_FACE);g.disable(g.BLEND);g.disable(g.DITHER);
  g.clearColor(0,0,0,0);
  const clear=[0,0,0,0],pixels=new Uint8Array(4*1792*2560);
  const uniform=key=>g.getUniformLocation(program,key);
  const viewField=uniform('view'),projField=uniform('proj'),clipField=uniform('clip');
  function sample(view,proj,w,h,clip=clear,x=0,y=0){
    if(x+w>canvas.width||y+h>canvas.height){
      canvas.width=Math.max(canvas.width,x+w);canvas.height=Math.max(canvas.height,y+h);
    }
    g.viewport(x,y,w,h);
    g.uniformMatrix4fv(viewField,false,view);
    g.uniformMatrix4fv(projField,false,proj);
    g.uniform4fv(clipField,clip);
    g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
    for(const [i,list] of ranges.entries()){
      g.depthFunc(i?g.LEQUAL:g.LESS);
      for(const [first,count,q] of list){
        g.vertexAttrib4f(7,...q,1);g.drawArrays(g.TRIANGLES,first,count);
      }
    }
    g.readPixels(x,y,w,h,g.RGBA,g.UNSIGNED_BYTE,pixels);
    if(g.getError()!==g.NO_ERROR||g.isContextLost())throw Error('Secondary visibility readback');
    const hits=new Set();
    let samples=0;
    for(let j=0;j<4*w*h;j+=4){
      if(!pixels[j+3])continue;
      const a=pixels[j]/4,b=pixels[j+1]/4,c=pixels[j+2]/4;
      const q=c>>2,k=a+b*64+q*4096;
      if(pixels[j+3]!==252||!Number.isInteger(k)||(k*23+b*5+q)%4!==c%4)
        throw Error('Secondary visibility code');
      hits.add(k);samples++;
    }
    return {hits:[...hits],samples};
  }
  function matrix(chain,level){
    let m=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
    for(const {law,offset} of chain){
      const theta=law?hoodAngle(law,level*38*(Math.PI/180)):0;
      const y=Math.sin(theta*.5),z=Math.cos(theta*.5);
      const c=1-y*(y+y),s=z*(y+y);
      const local=new Float32Array([1,0,0,0,0,c,s,0,0,-s,c,0,...offset,1]),out=new Float32Array(16);
      for(let j=0;j<16;j+=4)for(let i=0;i<4;i++)
        out[j+i]=m[i]*local[j]+m[i+4]*local[j+1]+m[i+8]*local[j+2]+m[i+12]*local[j+3];
      m=out;
    }
    return m;
  }
  window.lightVeto=direction=>{
    const {view,proj,w,h}=sunProjection(direction,lookAt);
    return sample(view,proj,w,h);
  };
  window.beamVeto=(source,slot,params)=>{
    if(params){
      const [angle,flood]=params,a=angle*Math.PI/180;
      const axis=[0,Math.sin(a),-Math.cos(a)];
      source=utilityCone(source.map((v,i)=>v+.03*axis[i]),axis,flood);
    }
    const {view,proj,rect:[x,y,w,h]}=beamProjection(source,slot,lookAt,perspective);
    return sample(view,proj,w,h,clear,x,y);
  };
  window.pupilVeto=()=>[0,.25,.5,1].flatMap((hood,pose)=>
    lenses.flatMap(({seat,side,chain})=>pupilRows(hood,pose,seat,side,matrix(chain,hood))
      .map(({eye,center,fov})=>({opts:{eye,target:center,fov,near:.003},
                                controls:{tandem_canopy:hood}}))));
  window.viewVeto=(opts,w,h,controls)=>{
    const view=lookAt(opts.eye,opts.target,opts.up||[0,1,0]);
    const proj=perspective(opts.fov*Math.PI/180,w/h,opts.near,200);
    const contact=sample(view,proj,w,h),mirrors=[];
    for(const {chain,points,side,seat} of lenses){
      const lid=controls[seat?'rear_canopy_clamshell':'front_canopy_clamshell']??controls.tandem_canopy??0;
      const m=matrix(chain,lid);
      const plan=mirrorProjection(view,proj,opts.eye,w,h,m,points,seat,side);
      if(!plan)continue;
      const [x,y,l,t]=plan.rect;
      mirrors.push({...sample(plan.view,plan.proj,l,t,plan.clip,x,y),slot:plan.slot});
    }
    return {contact,mirrors};
  };
  if(g.getParameter(g.DEPTH_BITS)<24||g.getParameter(g.SAMPLES)!==0)throw Error('Depth target format');
}
export function secondarySource(lenses){
  return '(function(){'+[pupilRows,hoodAngle,mirrorProjection,sunProjection,beamProjection,utilityCone,secondary].map(f=>f.toString()).join('\n')+
    '\nreturn (...args)=>secondary(...args,'+JSON.stringify(lenses)+')})()';
}
export async function inspectSecondary({rows,evaluate,errors,seen,count,mounts}){
  const tally=()=>({frames:0,samples:0,additional:0});
  const sun=tally(),contacts=tally(),reflections=tally(),lenses=[0,0,0,0];
  function record(t,record){
    t.frames++;t.samples+=record.samples;
    for(const id of record.hits){
      if(!Number.isInteger(id)||id<0||id>=count)throw Error('Invalid secondary sample');
      if(!seen.has(id))t.additional++;
      seen.add(id);
    }
  }
  for(const [key,ray] of Object.entries(SUN_RAYS)){
    record(sun,await evaluate('lightVeto('+JSON.stringify(ray)+')'));
    console.log('Light coverage',key,sun.additional);
  }
  const floods=tally(),utility=tally();
  for(const [seat,lamps] of mounts.fixed.entries()){
    for(const [index,source] of lamps.entries()){
      const args=[source,seat*7+index];
      record(floods,await evaluate('beamVeto(...'+JSON.stringify(args)+')'));
      console.log('Brow and console lamp',seat,index,floods.additional);
    }
    for(const flood of [false,true])for(let t=-23;t<=23;t++){
      const args=[mounts.utility[seat],seat*7+6,[t,flood]];
      record(utility,await evaluate('beamVeto(...'+JSON.stringify(args)+')'));
    }
    console.log('Utility lamp',seat,utility.additional);
  }
  const pupils=await evaluate('pupilVeto()');
  if(pupils.length!==36)throw Error('Missing translated eyes');
  for(const {opts,square,controls} of [...rows,...pupils]){
    const args=[opts,square?672:1200,square?672:800,controls||{}];
    const trial=await evaluate('viewVeto(...'+JSON.stringify(args)+')');
    if(errors.length)throw Error(errors.join(' / '));
    record(contacts,trial.contact);
    for(const item of trial.mirrors){record(reflections,item);lenses[item.slot]++}
  }
  if(lenses.some(n=>n===0))throw Error('Missing reflected aperture');
  const result={sun,floods,utility,contacts,reflections,lenses,pupils:pupils.length,retained:seen.size};
  console.log('Secondary protection',result);
  return result;
}
