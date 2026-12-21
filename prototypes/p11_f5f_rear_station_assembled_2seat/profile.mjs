/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

// Installed by CDP before either packet starts. The incoming packet remains
// byte-for-byte untouched. Exclude shader compilation and scene creation.
export function meter(){
  const proto=WebGL2RenderingContext.prototype;
  const audit=window.ocsCounter={frames:0,buffers:0,bytes:0,collect:false};
  let start,main,phases,total,phase,explicit=false;
  function bucket(){return {calls:0,instances:0,triangles:0,lines:0,u8:0,u16:0,u32:0,arrays:0,copies:0,clears:0}}
  function begin(gl){
    start=performance.now();main=bucket();phases={main};phase=main;total=bucket();
    if(audit.collect&&audit.timer){
      audit.query=gl.createQuery();
      gl.beginQuery(audit.timer.TIME_ELAPSED_EXT,audit.query);
    }
  }
  function end(gl){
    if(audit.query)gl.endQuery(audit.timer.TIME_ELAPSED_EXT);
    const record={...main,ms:performance.now()-start,phases,total};
    if(audit.collect){
      gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4));
      record.readMs=performance.now()-start;
    }
    audit.last=record;main=phase=null;audit.frames++;
  }
  // These hooks contain no model counts. Each command is counted against
  // the active phase and the whole frame in the WebGL prototype below.
  audit.begin=gl=>{
    if(main)throw Error('Unexpected nested cockpit frame');
    explicit=true;begin(gl);
  };
  audit.phase=key=>{phase=phases[key]??=bucket()};
  audit.end=gl=>{end(gl);explicit=false};
  function count(target,name,args,gl){
    if(name==='clear'){target.clears++;return}
    if(name==='blitFramebuffer'){target.copies++;return}
    const arrays=name.startsWith('drawArrays');
    const n=(arrays?args[3]:args[4])??1;
    target.calls++;target.instances+=n;
    if(arrays)target.arrays++;
    else if(args[2]===gl.UNSIGNED_INT)target.u32++;
    else if(args[2]===gl.UNSIGNED_BYTE)target.u8++;
    else if(args[2]===gl.UNSIGNED_SHORT)target.u16++;
    const size=n*(arrays?args[2]:args[1]);
    if(args[0]===gl.TRIANGLES)target.triangles+=size/3;
    else target.lines+=size/2;
  }
  for(const name of ['bufferData','clear','drawElements','drawElementsInstanced','drawArrays',
                      'drawArraysInstanced','blitFramebuffer','bindVertexArray']){
    const fn=proto[name];
    proto[name]=function(...args){
      if(name==='clear'&&!explicit)begin(this);
      if(name==='bufferData'){
        audit.buffers++;
        audit.bytes+=typeof args[1]==='number'?args[1]:args[1].byteLength;
      }else if(phase&&(name.startsWith('draw')||name==='blitFramebuffer'||name==='clear')){
        count(phase,name,args,this);
        count(total,name,args,this);
      }
      const result=fn.apply(this,args);
      if(!explicit&&name==='bindVertexArray'&&args[0]===null&&main?.calls)end(this);
      return result;
    };
  }
}
const invoke=(evaluate,fn,...args)=>evaluate('('+fn.toString()+')(...'+JSON.stringify(args)+')');
export async function sample(evaluate){
  return invoke(evaluate,async()=>{
    const c=document.getElementById('gl-canvas'),gl=c.getContext('webgl2');
    const debug=gl.getExtension('WEBGL_debug_renderer_info');
    const timer=ocsCounter.timer=gl.getExtension('EXT_disjoint_timer_query_webgl2');
    const report={browser:navigator.userAgent,renderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):'unknown',
      samplesPerPixel:gl.getParameter(gl.SAMPLES),
      viewport:[c.width,c.height],timerQuery:!!timer,
      nativeBufferCalls:ocsCounter.buffers,bufferBytes:ocsCounter.bytes,views:{}};
    const tick=()=>new Promise(ok=>requestAnimationFrame(ok));
    const median=values=>+values.sort((a,b)=>a-b)[Math.floor(values.length/2)].toFixed(3);
    ocsCounter.collect=true;
    for(const key of ['pilot','wso']){
      const queue=[],times=[];
      for(let i=0;i<8;i++){
        const id=ocsCounter.frames;
        document.querySelector('[data-cam="'+key+'"]').click();
        for(let j=0;id===ocsCounter.frames && j<20;j++)await tick();
        if(id===ocsCounter.frames)throw Error('Camera did not draw '+key);
        if(i)queue.push(ocsCounter.last);
        const q=ocsCounter.query;
        if(q){
          ocsCounter.query=null;
          for(let j=0;j<8&&!gl.getQueryParameter(q,gl.QUERY_RESULT_AVAILABLE);j++)await tick();
          if(gl.getQueryParameter(q,gl.QUERY_RESULT_AVAILABLE)&&!gl.getParameter(timer.GPU_DISJOINT_EXT)){
            const ns=gl.getQueryParameter(q,gl.QUERY_RESULT);
            if(i&&ns>0)times.push(ns*1e-6);
          }
          gl.deleteQuery(q);
        }
      }
      const {ms,readMs,...counts}=queue[0];
      report.views[key]={...counts,medianSubmitMs:median(queue.map(s=>s.ms)),
         medianTimerMs:times.length?median(times):null,validTimers:times.length,
         medianWithReadbackMs:median(queue.map(s=>s.readMs)),samples:queue.length};
    }
    ocsCounter.collect=false;
    return report;
  });
}

// Compare the instanced stream with all primitives drawn separately at
// identical sidedness. Then isolate sidedness and check opaque coverage
// with a flat mask, independent of normals and multisample edge shading.
function install(){
  const c=document.getElementById('gl-canvas'),gl=c.getContext('webgl2');
  const probe=window.ocsProbe;
  const pixels=()=>{
    const data=new Uint8Array(4*c.width*c.height);
    gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,data);
    const error=gl.getError();
    if(error)throw Error('WebGL '+error);
    return data;
  };
  const image=()=>c.toDataURL().split(',')[1];
  function compare(a,b){
    let changed=0,peak=0,over2=0,sum=0,first;
    for(let i=0;i<a.length;i+=4){
      const d=Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),
                       Math.abs(a[i+2]-b[i+2]),Math.abs(a[i+3]-b[i+3]));
      if(d){
        changed++;sum+=d;peak=Math.max(d,peak);
        if(d>2){over2++;first??=[i/4%c.width,c.height-1-Math.floor(i/4/c.width)];}
      }
    }
    return {changed,peak,over2,sum,first};
  }
  function compareCoverage(a,b){
    const delta=compare(a,b);
    // Coverage is white for closed candidates, black for other geometry.
    // A differing sample on an antialiased boundary does not imply a hole.
    delta.interior=0;delta.wholePixels=0;
    const w=c.width,h=c.height;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const i=4*(y*w+x);
      if(a[i]===b[i])continue;
      if(Math.abs(a[i]-b[i])===255)delta.wholePixels++;
      let low=255,high=0;
      for(let v=Math.max(0,y-1);v<=Math.min(h-1,y+1);v++){
        for(let u=Math.max(0,x-1);u<=Math.min(w-1,x+1);u++){
          const k=4*(v*w+u);
          if(k===i)continue;
          low=Math.min(low,a[k],b[k]);
          high=Math.max(high,a[k],b[k]);
        }
      }
      if(high-low<4&&Math.abs(a[i]-b[i])>128)delta.interior++;
    }
    return delta;
  }
  window.auditPair=(options,snap,inspectFaces)=>{
    const full=probe.frame({...options,reference:true});
    if(full.calls!==ocsCounter.last.calls||full.source!==full.visible||full.calls!==full.source)
      throw Error('Reference missed draws');
    const before=pixels();
    const optimized=probe.frame(options),observed=ocsCounter.last;
    if(optimized.calls!==observed.calls||optimized.triangles!==observed.triangles||
        optimized.visible!==observed.instances||optimized.source!==optimized.visible+optimized.frustum+optimized.occluded)
      throw Error('Independent WebGL counter mismatch');
    const after=pixels(),delta=compare(before,after);
    const result={optimized,observed,delta,png:snap===true?image():null};
    if(!inspectFaces)return result;
    probe.frame({...options,reference:true,backfaces:false});
    const twoSided=pixels();
    result.twoSidedShading=compare(before,twoSided);
    probe.frame({...options,reference:true,coverage:true});
    const coverage=pixels();
    probe.frame({...options,reference:true,coverage:true,backfaces:false});
    result.coverage=compareCoverage(coverage,pixels());
    if(snap==='delta'){
      const ctx=document.createElement('canvas').getContext('2d');
      ctx.canvas.width=c.width;ctx.canvas.height=c.height;
      const overlay=ctx.createImageData(c.width,c.height);
      for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
        const a=4*(x+c.width*y),b=4*(x+c.width*(c.height-1-y));
        const d=Math.max(Math.abs(before[a]-twoSided[a]),Math.abs(before[a+1]-twoSided[a+1]),Math.abs(before[a+2]-twoSided[a+2]));
        overlay.data.set(d?[255,237,12,255]:[after[a],after[a+1],after[a+2],255],b);
      }
      ctx.putImageData(overlay,0,0);
      result.png=ctx.canvas.toDataURL().split(',')[1];
    }
    return result;
  };
  window.auditOptic=(options,expected)=>{
    probe.frame({...options,sight:0});
    const bare=pixels();
    probe.frame(options);
    const lit=pixels(),w=c.width,h=c.height;
    let sum=0,mx=0,my=0,total=0;
    const sectors=Array.from({length:12},()=>({sum:0,angle:0}));
    let dotWeight=0,dotPeak=0,dotArea=0,stray=0;
    const px=.5*h/Math.tan(options.fov*Math.PI/360);
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const i=(y*w+x)*4,weight=lit[i+1]-bare[i+1];
      if(weight<15)continue;
      total++;
      const dx=x+.5-expected,dy=y+.5-h/2,r=Math.hypot(dx,dy);
      if(options.sight===1) {
        const mrad=1000*Math.atan(r/px);
        if(mrad<4){
          dotArea++;
          dotWeight+=weight;
          dotPeak=Math.max(dotPeak,weight);
        }else if(mrad>21&&mrad<29) {
          const j=Math.floor((Math.atan2(dy,dx)/Math.PI+1)*6)%12;
          sectors[j].sum+=weight;
          sectors[j].angle+=mrad*weight;
        }else stray++;
      }
      if(r<25){
        sum+=weight;mx+=(x+.5)*weight;my+=(y+.5)*weight;
      }
    }
    if(!sum||total<150)throw Error('Missing sight '+JSON.stringify({options,expected,total}));
    const measured={};
    if(options.sight===1) {
      const axes=sectors.map(q=>2*q.angle/q.sum);
      const dot=2000*Math.atan(Math.sqrt(dotWeight/(dotPeak*Math.PI))/px);
      const coverage=2000*Math.atan(Math.sqrt(dotArea/Math.PI)/px);
      // Diameters in milliradians on the rendered image. Coverage also
      // includes edge antialiasing. A plus or tick must fail this check.
      Object.assign(measured,{axes,dot,coverage,stray});
      if(axes.some(d=>!(Math.abs(d-50)<.8))||!(dot>1.45&&dot<2.80)||
         !(coverage<3.3)||stray)throw Error('Optical pattern '+JSON.stringify(measured));
    }
    return {targetX:expected,crossX:mx/sum,crossY:my/sum,total,...measured,png:image()};
  };
  window.auditControls=()=>{
    const render=key=>{probe.camera(key);probe.frame();return pixels();};
    const front='gear_warning_lamp',rear='rear_gear_warning_lamp';
    const changed=(a,b)=>compare(a,b).over2;
    const off=render('mount'),aftOff=render('aft_mount');
    probe.set({[front]:1});
    const frontOnly=changed(off,render('mount')),aftLeak=changed(aftOff,render('aft_mount'));
    probe.set({[front]:0,[rear]:1});
    const aftOnly=changed(aftOff,render('aft_mount')),frontLeak=changed(off,render('mount'));
    probe.set({[rear]:0});
    const id='rear_gear_down_lamp_l';
    probe.set({[id]:1,rear_gear_handle:1});
    render('mount');
    const stayed=probe.control(id)===1&&probe.control('rear_gear_handle')===1;
    const moved=render('aft_mount');
    const handle=changed(aftOff,moved);
    probe.set({rear_gear_handle:0});
    const on=render('aft_mount'),lamp=changed(aftOff,on);
    probe.select(id);
    const selected=changed(on,render('aft_mount'));
    probe.select(null);probe.set({[id]:0});
    const restored=changed(aftOff,render('aft_mount'));
    const result={frontOnly,aftLeak,aftOnly,frontLeak,stayed,handle,lamp,selected,restored};
    if(!frontOnly||!aftOnly||aftLeak||frontLeak||!stayed||handle<=lamp||!lamp||!selected||restored)
      throw Error('Control response '+JSON.stringify(result));
    return result;
  };
  window.auditUpload=()=>{
    const snap=()=>{probe.frame({sight:1});return pixels();};
    probe.camera('pilot');
    const before=snap();
    // Transparent input clears the reticle. A bright centre square in a
    // second frame must change only the projected glass region.
    const pixels8=new Uint8Array(64*64*4);
    probe.upload(pixels8,64,64);
    const empty=snap();
    for(let y=27;y<37;y++)for(let x=27;x<37;x++)pixels8.set([24,255,142,255],4*(x+64*y));
    probe.upload(pixels8,64,64);
    const block=snap();
    probe.frame({sight:2});
    const restored=snap();
    const result={clear:compare(before,empty),patch:compare(empty,block),restored:compare(before,restored)};
    if(!result.clear.over2||!result.patch.over2||result.restored.changed)throw Error('Texture upload');
    return result;
  };
  window.auditIndicators=()=>{
    const lamps=probe.indicators(),results={};
    for(const {id,material,on,off,box,seat} of lamps){
      if(Object.hasOwn(results,id))throw Error('Duplicate lens '+id);
      const target=box.slice(0,3);
      const ray=[0,.13*seat,1.43*seat].map((v,i)=>v-target[i]);
      const eye=ray.map((v,i)=>target[i]+.082*v/Math.hypot(...ray));
      const camera={eye,target,fov:42};
      probe.lamp(id,0);
      probe.frame(camera);
      const before=pixels();
      probe.lamp(id,1);
      probe.frame(camera);
      const delta=compare(before,pixels());
      probe.lamp(id,0);
      results[id]={material,on,off,delta};
    }
    return results;
  };
}

export async function inspect({original,evaluate,click,size,scratch,diagnose,enclosure}){
  if(enclosure){
    const {sha256,poses}=JSON.parse(readFileSync(scratch+'enclosure_views.json','utf8'));
    const hash=createHash('sha256').update(readFileSync(new URL('f5f_2seat.glb',import.meta.url))).digest('hex');
    if(hash!==sha256 || Object.keys(poses).length!==32)
      throw Error('Rebuild the diagnostic camera list with build_packet.py --cyan');
    await invoke(evaluate,install);
    const gltf=([x,y,z])=>[x*.001,z*.001,-y*.001];
    const report={sha256,views:{},changed:0,peak:0};
    for(const [key,[,eye,target,fov]] of Object.entries(poses)){
      const camera={eye:gltf(eye),target:gltf(target),fov,near:.003};
      const {optimized,observed,delta}=await invoke(evaluate,o=>auditPair(o,false,false),camera);
      report.views[key]={camera,optimized,observed,delta};
      report.changed+=delta.changed;
      report.peak=Math.max(report.peak,delta.peak);
      if(delta.changed)console.log(key,delta);
    }
    // Very small triangles crossing the top clip boundary once showed
    // through the rear footwell. Compare the complete frame at each
    // position, including subpixel movement and a 64 mm eye pair.
    const datum=report.views.rear_footwell.camera;
    report.depth=[];
    for(const near of [.003,.04])for(const dx of [0,-.032,.032,-.000125,.000125]){
      const right=[datum.eye[2]-datum.target[2],0,datum.target[0]-datum.eye[0]];
      const move=p=>p.map((x,i)=>x+right[i]*dx/Math.hypot(...right));
      const camera={eye:move(datum.eye),target:move(datum.target),fov:datum.fov,near};
      const {optimized,observed,delta}=await invoke(evaluate,o=>auditPair(o,false,false),camera);
      report.depth.push({dx,camera,optimized,observed,delta});
      report.changed+=delta.changed;
      report.peak=Math.max(report.peak,delta.peak);
      if(delta.changed)console.log('Rear footwell',dx,near,delta);
    }
    writeFileSync(scratch+'enclosure_profile.json',JSON.stringify(report,null,2)+'\n');
    console.log('Extra footwell comparisons',report.depth.length);
    console.log('Enclosure comparison',Object.keys(report.views).length,'frames, changed pixels',report.changed);
    if(report.changed)throw Error('Enclosure pixel disagreement');
    return;
  }
  if(diagnose){
    await invoke(evaluate,install);
    for(const key of ['pilot','wso','mount','hero']){
      await click('[data-cam="'+key+'"]');
      const result=await invoke(evaluate,()=>auditPair({},'delta',true));
      console.log(key,result.delta,result.twoSidedShading,result.coverage);
      if(result.png)writeFileSync(scratch+'profile_'+key+'_delta.png',Buffer.from(result.png,'base64'));
    }
    return;
  }
  const report={sha256:createHash('sha256').update(readFileSync(new URL('f5f_2seat.glb',import.meta.url))).digest('hex'),
    original,current:await sample(evaluate),options:{},views:{},optic:{}};
  await invoke(evaluate,install);
  const info=report.info=await evaluate('ocsProbe.info()');
  if(info.memory.wireBytes||!info.blockers)throw Error('Initial allocation or blocker list');
  console.log('Current',report.current,info);
  const emit=(name,png)=>writeFileSync(scratch+name+'.png',Buffer.from(png,'base64'));
  const pair=async(key,options={},snap=false,faces=false)=>{
    const {png,...result}=await invoke(evaluate,(o,t,f)=>auditPair(o,t,f),options,snap,faces);
    report.options[key]=options;
    report.views[key]=result;
    if(png)emit('profile_'+key,png);
    if(result.delta.changed)console.log(key,result.delta);
    if(result.coverage?.changed)console.log(key,'coverage',result.coverage);
  };
  for(const key of ['pilot','wso','hero','mount','aft_mount','headbox','rear_six_l','pilot_six_r']){
    await click('[data-cam="'+key+'"]');
    await pair(key,{},false,true);
  }
  report.control=await evaluate('auditControls()');
  console.log('Independent responses',report.control);
  report.rgba8=await evaluate('auditUpload()');
  // Exercise animated UV wheels, steerable hands, both tubes, dimming
  // and lamps through the same unculled pixel comparison as the rest pose.
  for(const [demo,cameras] of Object.entries({
    turn:['pilot_nav','rear_nav','pilot_flight','rear_flight','engines','aft_engines','apq','alr','repeat'],
    flags:['pilot_cage','rear_cage'],dim:['main','aft_main'],test0:['pilot_caution'],test1:['rear_caution']
  })) {
    await click('[data-demo="'+demo+'"]');
    for(const camera of cameras){
      await click('[data-cam="'+camera+'"]');
      await pair(demo+'_'+camera);
    }
  }
  await click('[data-demo=trim]');
  const focal=info.focus,dist=Math.hypot(...focal);
  for(const ipd of [58,64,72]){
    for(const mode of ['glass','infinity']){
      const row=report.optic[ipd+'_'+mode]={};
      for(const sign of [-1,1]){
        const eye=[sign*ipd*.0005,0,0],fov=18;
        const options={eye,target:focal.map((v,i)=>v+eye[i]),fov,sight:mode==='glass'?2:1};
        const x=600-(mode==='glass'?eye[0]*400/(dist*Math.tan(fov*Math.PI/360)):0);
        const {png,...mark}=await invoke(evaluate,(o,x)=>auditOptic(o,x),options,x);
        const side=sign===-1?'L':'R';
        row[side]=mark;
        emit('hud_'+ipd+'_'+side+'_'+mode,png);
        if(Math.abs(mark.crossX-x)>1||Math.abs(mark.crossY-400)>1)throw Error('Misregistered sight '+JSON.stringify(mark));
      }
      row.deltaPx=+(row.L.crossX-row.R.crossX).toFixed(3);
      row.expectedPx=+(row.L.targetX-row.R.targetX).toFixed(3);
      if(Math.abs(row.deltaPx-row.expectedPx)>1)throw Error('Stereo projection');
      console.log('Sight',ipd,mode,row.deltaPx,row.expectedPx);
    }
  }
  const pose=(seat,side,yaw,pitch,shift=[0,0,0],radius=90,ipd=72)=>{
    const a=yaw*Math.PI/180,b=pitch*Math.PI/180;
    const f=[Math.sin(a)*Math.cos(b),Math.sin(b),-Math.cos(a)*Math.cos(b)];
    const r=[Math.cos(a),0,Math.sin(a)];
    const eye=[0,130*seat,1430*seat].map((v,i)=>
      (v+shift[i]+radius*(f[i]+(i===2?1:0))+side*ipd*.5*r[i])*.001);
    return {eye,target:f.map((v,i)=>v+eye[i]),fov:100};
  };
  for(const station of [0,1])for(const side of [-1,1]){
    const tag=(station?'aft':'front')+(side<0?'_L':'_R');
    await pair(tag+'_turn',pose(station,side,90,0),true,true);
    await pair(tag+'_shoulder',pose(station,side,-135,-35,[-145,15,-135]),true,true);
  }
  await size(560,560);
  report.indicators=await evaluate('auditIndicators()');
  const dark=Object.entries(report.indicators).filter(([,v])=>!v.delta.over2);
  const file=readFileSync(new URL('f5f_2seat.glb',import.meta.url));
  const doc=JSON.parse(file.subarray(20,20+file.readUInt32LE(12)).toString());
  const expected=doc.nodes.filter(n=>n.extras?.ocs_control_kind==='indicator_lamp'||n.extras?.ocs_lens_material)
    .map(n=>n.extras.ocs_control_id).sort();
  const seen=Object.keys(report.indicators).sort();
  if(expected.length<110||String(seen)!==String(expected))
    throw Error('GLB / viewer indicator coverage '+JSON.stringify({
      missing:expected.filter(k=>!seen.includes(k)),extra:seen.filter(k=>!expected.includes(k))}));
  console.log('Responding indicators',Object.keys(report.indicators).length-dark.length,'misses',dark.map(([id])=>id));
  for(const station of [0,1])for(const side of [-1,1]){
    const tag=(station?'aft':'front')+(side<0?'_L':'_R');
    for(const [key,camera] of Object.entries({
      down:pose(station,side,0,-24,[0,0,0],0,64),level:pose(station,side,0,0),
      tilt:pose(station,side,-90,65),port:pose(station,side,-45,-12,[-155,91,-95]),
      starboard:pose(station,side,90,-12,[190,44,28]),
      shoulder:pose(station,side,145,35,[145,15,-135])})){
      for(const near of [.003,.04])await pair(tag+'_'+key+'_'+Math.round(near*1000),{...camera,near});
    }
  }
  const sideView={eye:[1.9,.75,.5],target:[0,-.22,.62],fov:62};
  for(const stroke of [0,.5,1]){
    await evaluate('ocsProbe.set({tandem_canopy:'+stroke+'})');
    await pair('lid_'+stroke,sideView);
    await pair('mirror_'+stroke,pose(1,1,0,14));
    await pair('free_'+stroke,{eye:[-.88,.43,1.4],target:[.12,-.13,-.54],fov:80});
  }
  await evaluate('ocsProbe.set({tandem_canopy:0})');
  await click('[data-shade=normal]');
  await pair('normal',sideView);
  await click('[data-shade=wire]');
  report.wire=await invoke(evaluate,o=>{
    const stats=ocsProbe.frame(o),first=ocsProbe.info().memory.wireBytes;
    ocsProbe.frame(o);
    const again=ocsProbe.info().memory.wireBytes;
    if(!first||first!==again||!stats.wire)throw Error('Wire allocation');
    return {first,again,stats};
  },sideView);
  await click('[data-shade=pbr]');
  const deltas=Object.values(report.views).map(v=>v.delta);
  report.comparison={frames:deltas.length,changed:deltas.reduce((n,d)=>n+d.changed,0),
      max:Math.max(...deltas.map(d=>d.peak)),over2:deltas.reduce((n,d)=>n+d.over2,0)};
  const masks=Object.values(report.views).filter(v=>v.coverage);
  report.sidedness={frames:masks.length,shadeChanges:masks.reduce((n,v)=>n+v.twoSidedShading.changed,0),
      coverageChanges:masks.reduce((n,v)=>n+v.coverage.changed,0),
      wholePixels:masks.reduce((n,v)=>n+v.coverage.wholePixels,0),
      interior:masks.reduce((n,v)=>n+v.coverage.interior,0)};
  writeFileSync(scratch+'profile.json',JSON.stringify(report,null,2)+'\n');
  console.log('Comparison',report.comparison,'sidedness',report.sidedness,'wire',report.wire);
  if(dark.length||seen.length!==expected.length)throw Error('Indicator response');
  if(report.sidedness.interior)throw Error('Interior coverage disagreement');
  if(report.comparison.changed)throw Error('Pixel disagreement');
}
