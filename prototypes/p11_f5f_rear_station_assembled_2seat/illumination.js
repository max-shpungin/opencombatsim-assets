/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// RGB in the GLB is left intact. The three opaque chart uploads also
// have room for a linear lightplate aperture in their unused alpha byte.
// Derive it at source density, before the colour charts are minified.
const STENCILS=new Set(['Console_Color','Instructor_Color','Quadrant_Color']);
function lampStencil(name,image){
  if(!STENCILS.has(name))return;
  const {width:w,height:h}=image;
  const ctx=new OffscreenCanvas(w,h).getContext('2d',{willReadFrequently:true});
  ctx.drawImage(image,0,0);
  const rgba=ctx.getImageData(0,0,w,h).data;
  const quadrant=name==='Quadrant_Color';
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const a=(j*w+i)*4,r=rgba[a],g=rgba[a+1],b=rgba[a+2];
    // Neutral engraved ink over the 28/30/33 black stock. Exclude gray
    // castings, paper, safety yellow, the throttle grip and metallic rims.
    const neutral=r>=b-2&&r-b<=15&&Math.abs(g-r)<9;
    const painted=quadrant&&(i>=1920||i>=1600&&i<1664||i>=960&&j<1152);
    rgba[a+3]=neutral&&!painted?Math.min(255,Math.max(0,(r-28)*255/208)):0;
  }
  return new Uint8Array(rgba.buffer);
}
// The review chamber has no OTW scene. A directional sky and diffuse
// ground are the only far-field sources, including through open glazing.
// The same function supplies rays missed by the finite mirror captures.
const COMMON_LIGHT=`
precision highp float;
precision highp int;
precision highp sampler2D;
uniform vec3 u_sun_dir, u_sun_col, u_sky_col, u_ground_col;
vec3 horizon(vec3 dir,float spread){
  vec3 s=normalize(u_sun_dir);
  float y=clamp(dir.y,-1.,1.),cosine=max(0.,dot(dir,s));
  float air=pow(1.-max(0.,y),3.);
  vec3 sky=u_sky_col*vec3(.44,1.27,2.74);
  vec3 ground=u_ground_col*vec3(.76,.63,.48);
  vec3 haze=mix(u_sky_col*vec3(1.63,1.92,2.21),vec3(1.,.57,.33)*u_sun_col,.13);
  float a=.004+spread*.38;
  vec3 terrain=mix(ground,haze,.21*pow(1.-max(0.,-y),7.));
  vec3 col=mix(terrain,mix(sky,haze,air),smoothstep(-a,a,y));
  float sun=36.*exp((cosine-1.)/(.000018+spread*spread*.045))/(1.+spread*spread*2500.);
  return col+u_sun_col*(sun+.43*pow(cosine,13.)+.09*pow(cosine,2.));
}
`;

let gpuEpoch=0,restoring,resumeUploads;
function watchStudio(){
  // No navigation or state reset. Keep the cockpit, including selectors,
  // instrument signals and the current free-look eye, entirely in memory.
  const notice=message=>{document.getElementById('hud-metrics').textContent=message};
  gl.canvas.addEventListener('webglcontextlost',event=>{
    event.preventDefault();
    studio.lost=true;
    gpuEpoch++;
    restoring??=new Promise(ok=>{resumeUploads=ok});
    gl.canvas.dataset.loaded='0';
    gl.canvas.dataset.context='lost';
    notice('Waiting for WebGL to restore the cockpit.');
  });
  gl.canvas.addEventListener('webglcontextrestored',()=>{
    gl.canvas.dataset.context='restoring';
    notice('WebGL restored. Reloading the cockpit materials.');
    try{
      createPrograms();
      for(const sc of state.scenes)sc.rebuild();
      resumeUploads();
      restoring=null;
      state.dirty=true;
    }catch(error){
      studio.lost=true;
      gl.canvas.dataset.context='failed';
      notice('WebGL could not restore resources. Reopen the local packet.');
      throw error;
    }
  });
}
function rangeSource(shader,linear){
  if(linear)return shader;
  // Four units of linearly blended radiance in a normalized attachment.
  // Preserve alpha. Compensate at every read, including the mirror leg.
  // Data passes do not contain radiance and use no scale.
  return shader.replace('#version 300 es','#version 300 es\n#define NORMALIZED_TARGET');
}
function createStudio(cyan,linear){
  const vertex=`#version 300 es
  precision highp float;
  out vec2 v_ndc;
  void main(){
    v_ndc=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
    gl_Position=vec4(v_ndc,1.,1.);
  }`;
  const skyProg=compileProgram(gl,vertex,rangeSource('#version 300 es\n'+COMMON_LIGHT+`
    in vec2 v_ndc;
    uniform mat4 u_view,u_proj;
    out vec4 frag;
    void main(){
      vec2 p=(v_ndc+u_proj[2].xy)/vec2(u_proj[0][0],u_proj[1][1]);
      vec3 d=normalize(vec3(p,-1.)*mat3(u_view));
      frag=vec4(horizon(d,0.),1.);
      #ifdef NORMALIZED_TARGET
        frag.rgb*=.25;
      #endif
    }`,linear));
  const present=compileProgram(gl,vertex,rangeSource(`#version 300 es
    precision highp float;
    uniform highp sampler2D u_frame;
    uniform bool u_data;
    out vec4 frag;
    void main(){
      vec4 c=texelFetch(u_frame,ivec2(gl_FragCoord.xy),0);
      if(u_data){frag=c;return;}
      #ifdef NORMALIZED_TARGET
        c.rgb*=4.;
      #endif
      // One fixed display transform. Blend all transmissive interfaces
      // and resolve hardware samples in linear light before encoding.
      vec3 linear=max(c.rgb,vec3(0.));
      vec3 display=linear/(vec3(1.)+linear);
      frag=vec4(mix(12.92*display,1.055*pow(display,vec3(1./2.4))-.055,
                    greaterThan(display,vec3(.0031308))),c.a);
    }`,linear));
  const depthProg=compileProgram(gl,PBR_VS,`#version 300 es
    precision highp float;
    in vec3 v_world_norm;
    uniform mat4 u_view;
    out vec4 normal;
    void main(){
      if(isnan(gl_FragCoord.z)) discard;
      vec3 n=normalize(mat3(u_view)*v_world_norm);
      normal=vec4(.5+(gl_FrontFacing?.5:-.5)*n,1.);
    }`);
  const color=linear?gl.RGBA16F:gl.SRGB8_ALPHA8;
  const counts=f=>gl.getInternalformatParameter(gl.RENDERBUFFER,f,gl.SAMPLES);
  const samples=Array.from(counts(color)).find(n=>n<=4&&counts(gl.DEPTH_COMPONENT24).includes(n))||0;
  return {cyan,linear,color,samples,skyProg,present,depthProg,contactPass:compileContact(vertex),
          depthView:gl.getUniformLocation(depthProg,'u_view'),
          depthProj:gl.getUniformLocation(depthProg,'u_proj')};
}
function frameTarget(w,h,kind){
  const fb=gl.createFramebuffer(),multi=kind==="multisample";
  const release=[()=>gl.deleteFramebuffer(fb)];
  gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
  function attach(format,attachment,filter){
    if(multi||filter===null){
      const store=gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER,store);
      gl.renderbufferStorageMultisample(gl.RENDERBUFFER,multi?studio.samples:0,format,w,h);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER,attachment,gl.RENDERBUFFER,store);
      release.push(()=>gl.deleteRenderbuffer(store));
      return null;
    }
    const tex=gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D,tex);
    gl.texStorage2D(gl.TEXTURE_2D,1,format,w,h);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,filter);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,filter);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,attachment,gl.TEXTURE_2D,tex,0);
    release.push(()=>gl.deleteTexture(tex));
    return tex;
  }
  let color,depth;
  const data=kind==='field'||kind==='contact',hasDepth=kind!=='resolve'&&kind!=='field';
  if(kind!=="depth")color=attach(data?gl.RGBA8:studio.color,gl.COLOR_ATTACHMENT0,data?gl.NEAREST:gl.LINEAR);
  else{
    gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
  }
  if(hasDepth)depth=attach(gl.DEPTH_COMPONENT24,gl.DEPTH_ATTACHMENT,gl.NEAREST);
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)
    throw Error('Incomplete '+kind+' render target');
  const bytes=w*h*(multi?Math.max(1,studio.samples):1)*
    ((kind==='depth'?0:studio.linear&&!data?8:4)+(hasDepth?4:0));
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);
  return {w,h,fb,color,depth,bytes,dispose:()=>release.forEach(drop=>drop())};
}
function resizeStudio(w,h){
  if(studio.main?.w===w&&studio.main.h===h)return;
  studio.lampKey=null;
  if(studio.sun)studio.sun.key=null;
  for(const key of ['main','frame','contact','horizons','ambient'])studio[key]?.dispose();
  studio.main=frameTarget(w,h,'multisample');
  studio.frame=frameTarget(w,h,'resolve');
  studio.contact=frameTarget(w,h,'contact');
  studio.horizons=frameTarget(w,h,'field');
  studio.ambient=frameTarget(w,h,'field');
  studio.sun??=frameTarget(1792,2560,'depth');
  studio.reflections??=frameTarget(1024,1024,'mirror');
}
function phase(name){window.ocsCounter?.phase(name)}
function startTarget(target,rect){
  gl.bindFramebuffer(gl.FRAMEBUFFER,target.fb);
  gl.viewport(...(rect||[0,0,target.w,target.h]));
  gl.disable(gl.BLEND);gl.disable(gl.CULL_FACE);
  gl.depthMask(true);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LESS);
  if(!rect){
    gl.clearColor(0,0,0,1);
    gl.clear(gl.DEPTH_BUFFER_BIT+(target.color||target===studio.main?gl.COLOR_BUFFER_BIT:0));
  }
}
function lightCamera(prog,view,proj,light){
  gl.useProgram(prog);
  const field=prog===pbrProg?uniform:name=>gl.getUniformLocation(prog,name);
  gl.uniformMatrix4fv(field("u_view"),false,view);
  gl.uniformMatrix4fv(field("u_proj"),false,proj);
  gl.uniform3fv(field("u_sun_dir"),light.sunDir);
  gl.uniform3fv(field("u_sun_col"),light.sunCol);
  gl.uniform3fv(field("u_sky_col"),light.skyCol);
  gl.uniform3fv(field("u_ground_col"),light.gndCol);
}
function sky(view,proj,light,data,mirror){
  if(data||studio.cyan&&!mirror){
    if(studio.cyan&&!mirror){
      gl.clearColor(0,65504,65504,1);
      gl.clear(gl.COLOR_BUFFER_BIT);
    }
    return;
  }
  gl.disable(gl.DEPTH_TEST);
  lightCamera(studio.skyProg,view,proj,light);
  gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
  gl.enable(gl.DEPTH_TEST);
}
function bindSample(id,name,texture){
  gl.activeTexture(gl.TEXTURE0+id);
  gl.bindTexture(gl.TEXTURE_2D,texture);
  gl.uniform1i(uniform(name),id);
}

function projectSun(sc,light,options){
  // Reuse the lamp-space depth field only while all model transforms,
  // light direction and submission mode remain identical. Moving an
  // unselected control, lid or needle also invalidates this cache.
  const sun=studio.sun;
  const key=light.sunDir.join('/')+'/'+Number(!!options.reference);
  let changed=sun.key!==key;
  sun.pose??=new Float32Array(sc.nodes.length*16);
  let cursor=0;
  for(const n of sc.nodes)for(const x of n.worldMat){
    changed||=sun.pose[cursor]!==x;
    sun.pose[cursor++]=x;
  }
  if(!changed)return {cached:true};
  sun.key=key;
  // Fixed in aircraft coordinates for every eye and camera. Two mm
  // per shadow texel, with room for raised canopies and both stations.
  const {eye,view,proj,w,h}=sunProjection(light.sunDir,mat4LookAt);
  if(w!==sun.w||h!==sun.h||String(SUN_RAYS[state.lightMode])!==String(light.sunDir))
    throw Error('Unvalidated shadow projection');
  sun.projection=mat4Mul(proj,view);
  phase('sun');startTarget(sun);
  return drawCockpit(sc,view,proj,eye,{reference:options.reference,depth:true,frustum:false});
}

function invalidatedCasters(sc,repeat){
  // Remember the exact world frame, including the previous positions
  // of moving occluders and of rigid followers several links away.
  // Light, material and observer state do not change depth coverage.
  const moved=new Map(),pose=studio.beams.pose??=new Map();
  for(const node of sc.nodes){
    const current=node.worldMat,prior=pose.get(node);
    if(!prior||prior.some((v,i)=>v!==current[i])){
      moved.set(node,prior);
      pose.set(node,current.slice());
    }
  }
  if(!repeat)return null;
  const boxes=[];
  for(const group of sc.batches.ordered){
    if(group.p.alpha)continue;
    for(const entry of group.entries){
      if(!moved.has(entry.node))continue;
      const old=moved.get(entry.node);
      if(!old)return null;
      boxes.push(boundsAt(entry,old,new Float64Array(6)),worldBounds(entry));
    }
  }
  return boxes;
}
function lampKey(sources,reference){
  // The dot products, projection scale and translated world origin
  // all matter, even if two lamp axes happen to be parallel.
  return Number(!!reference)+'/'+sources.flatMap(s=>[s.slot,...s.basis]).join('/');
}
function affectedTiles(sources,boxes){
  // Same 0.5 mm conservative box test used for fresh depth draws.
  // A tile can be reused only if every previous AND current moving
  // surface lies entirely outside its unchanged projection.
  if(!boxes)return sources;
  return sources.filter(({view,proj})=>{
    const planes=frustum(view,proj);
    return boxes.some(box=>!planes.some(p=>distance(p,box,1)<0));
  });
}
function projectLamps(sc,options,unchanged){
  const sources=[],levels=lightingLevels(sc);
  sc.utility??=['Front','Rear'].map(s=>sc.nodes.find(n=>n.name==='UtilityLens_'+s));
  for(const [seat,level] of levels.entries()){
    const m=sc.utility[seat].worldMat;
    const lamp=utilitySample(seat);
    const cone=utilityCone(transformPoint(m,[0,0,0]),[-m[8],-m[9],-m[10]],lamp.flood);
    for(const [i,source] of [...FLOOD_MOUNTS.fixed[seat],cone].entries()){
      const slot=7*seat+i;
      if(i===6?!lamp.power:!level.flood)continue;
      const plan=beamProjection(source,slot,mat4LookAt,mat4Perspective);
      sources.push({...plan,slot});
    }
  }
  // Each bank can reach across the divider. Cull only beyond every
  // active emitter's 690 mm range, rounded out by one millimetre.
  studio.reach=[-1e4,1e4];
  for(const {slot,eye} of sources){
    if(slot<7)studio.reach[0]=Math.max(studio.reach[0],eye[2]+.691);
    else studio.reach[1]=Math.min(studio.reach[1],eye[2]-.691);
  }
  if(!sources.length){
    studio.lampKey=null;
    return {active:0};
  }
  const signature=lampKey(sources,options.reference);
  const repeat=studio.lampKey===signature;
  if(unchanged&&repeat)return {active:sources.length,cached:true,retained:sources.length};
  studio.lampKey=signature;
  // Four 512² brow tiles at left, ten 256² side and utility tiles at
  // right. Allocate the 7 MiB atlas only on a local lighting command.
  studio.beams??=frameTarget(1792,1024,'depth');
  const boxes=invalidatedCasters(sc,repeat&&!options.reference);
  const dirty=affectedTiles(sources,boxes);
  const retained=sources.length-dirty.length;
  if(!dirty.length)return {active:sources.length,cached:true,retained};
  studio.sources=new Float32Array(14*16);
  for(const {slot,basis} of sources)studio.sources.set(basis,16*slot);
  phase('lamps');
  if(!retained)startTarget(studio.beams);
  else gl.enable(gl.SCISSOR_TEST);
  const shots=[];
  for(const {view,proj,eye,rect,slot} of dirty){
    startTarget(studio.beams,rect);
    if(retained){
      gl.scissor(...rect);
      gl.clear(gl.DEPTH_BUFFER_BIT);
    }
    shots.push({slot,...drawCockpit(sc,view,proj,eye,{depth:true,reference:options.reference})});
  }
  if(retained)gl.disable(gl.SCISSOR_TEST);
  return {active:sources.length,shots,retained};
}

function setupSurface(sc,view,proj,eye,light,clip){
  lightCamera(pbrProg,view,proj,light);
  gl.uniform3fv(uniform("u_cam_pos"),eye);
  gl.uniform4fv(uniform("u_clip"),clip||[0,0,0,0]);
  gl.uniform1i(uniform("u_capture"),clip?1:0);
  gl.uniformMatrix4fv(uniform("u_shadow"),false,studio.sun.projection||view);
  if(studio.sources)gl.uniformMatrix4fv(uniform("u_pool[0]"),false,studio.sources);
  for(const [i,item] of lightingLevels(sc).entries()){
    const lamp=utilitySample(i);
    gl.uniform3fv(uniform("u_brow"+i),FLOOD_MOUNTS.fixed[i][1].foot);
    gl.uniform4f(uniform("u_lamp"+i),...lamp.core,studio.reach?.[i]??(i?1e4:-1e4));
    gl.uniform1f(uniform("u_flood"+i),item.flood);
  }
  bindSample(4,"u_sun_depth",studio.sun.depth);
  bindSample(5,"u_contact",studio.ambient.color);
  bindSample(6,"u_rear",clip?WHITE_TEX:studio.reflections.color);
  bindSample(7,"u_rear_depth",clip?WHITE_TEX:studio.reflections.depth);
  bindSample(8,"u_pool_depth",studio.beams?.depth||studio.sun.depth);
}
function mirrorApertures(sc){
  const apertures=[];
  for(const g of sc.batches.ordered){
    if(g.p.material.finish!==11)continue;
    for(const item of g.entries){
      const xyz=sc.batches.read(item.p.positions);
      for(const side of [-1,1]){
        const points=[];
        for(let i=0;i<xyz.length;i+=3)if(xyz[i]*side>0)points.push([xyz[i],xyz[i+1],xyz[i+2]]);
        if(points.length<105)throw Error('Mirror aperture');
        apertures.push({node:item.node,seat:item.role===-8?1:0,side,points});
      }
    }
  }
  if(apertures.length!==4)throw Error('Missing front or rear mirror');
  return apertures;
}
function drawReflections(sc,view,proj,eye,light,options){
  const results=[];
  const matrices=new Float32Array(64),bounds=new Float32Array(16);
  sc.apertures??=mirrorApertures(sc);
  for(const {node,seat,side,points} of sc.apertures){
    const lens=mirrorProjection(view,proj,eye,canvas.width,canvas.height,node.worldMat,points,seat,side);
    if(!lens)continue;
    phase('reflection'+lens.slot);
    if(!results.length)startTarget(studio.reflections);
    startTarget(studio.reflections,lens.rect);
    sky(lens.view,lens.proj,light,!!options.identities,true);
    setupSurface(sc,lens.view,lens.proj,lens.eye,light,lens.clip);
    const stats=drawCockpit(sc,lens.view,lens.proj,lens.eye,
      {clip:lens.clip,reference:options.reference,backfaces:options.backfaces,identities:options.identities});
    matrices.set(mat4Mul(lens.proj,lens.view),16*lens.slot);
    bounds.set(lens.rect,4*lens.slot);
    const matrix=options.identities?Array.from(matrices.subarray(16*lens.slot,16*lens.slot+16)):undefined;
    results.push({slot:lens.slot,eye:lens.eye,axis:lens.axis,rect:lens.rect,matrix,stats});
  }
  gl.useProgram(pbrProg);
  gl.uniformMatrix4fv(uniform('u_mirror[0]'),false,matrices);
  gl.uniform4fv(uniform('u_tile[0]'),bounds);
  return results;
}
function runStudio(sc,view,proj,eye,options){
  const w=canvas.width,h=canvas.height;
  resizeStudio(w,h);
  const light=lightingParams(),data=!!options.coverage||state.shadeMode!=="pbr"||!!options.identities;
  const aux={samples:studio.samples,linearHDR:studio.linear};
  gl.useProgram(pbrProg);
  gl.uniform1i(uniform("u_labels"),options.identities==="parts"?3:
    options.identities==="acrylic"?2:Number(!!options.identities));
  if(!data){
    aux.sun=projectSun(sc,light,options);
    phase('lamp_plan');
    aux.lamps=projectLamps(sc,options,aux.sun.cached);
    phase("contact");startTarget(studio.contact);
    aux.contact=drawCockpit(sc,view,proj,eye,{reference:options.reference,depth:true});
    contactField(proj);
  }
  aux.targetBytes=['sun','contact','horizons','ambient','main','frame','reflections','beams'].reduce(
    (n,k)=>n+(studio[k]?.bytes||0),0);
  if(!data||options.identities)aux.mirrors=drawReflections(sc,view,proj,eye,light,options);
  phase("sky");startTarget(studio.main);sky(view,proj,light,data,false);
  phase("main");
  setupSurface(sc,view,proj,eye,light,null);
  if(!options.empty){
    const stats=drawCockpit(sc,view,proj,eye,options);
    stats.auxiliary=aux;
  }
  phase("resolve");
  gl.disable(gl.DEPTH_TEST);gl.disable(gl.BLEND);
  gl.bindFramebuffer(gl.READ_FRAMEBUFFER,studio.main.fb);
  gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,studio.frame.fb);
  gl.blitFramebuffer(0,0,w,h,0,0,w,h,gl.COLOR_BUFFER_BIT,gl.NEAREST);
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,studio.frame.color);
  gl.useProgram(studio.present);
  gl.uniform1i(gl.getUniformLocation(studio.present,"u_data"),Number(data));
  gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
  // Leave the primary material program and real projection accessible
  // to the existing independent FOV and near-plane checks.
  gl.useProgram(pbrProg);
}
