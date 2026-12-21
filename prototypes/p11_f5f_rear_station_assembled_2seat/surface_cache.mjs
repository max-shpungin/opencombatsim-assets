/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Assert reuse on the same renderer by taking every actual 24-bit depth
// value and final RGBA sample twice. The second draw always rebuilds
// every active map. The separate layer comparison also disables culling.
import {writeFileSync} from 'node:fs';

function boundaries(){
  const run=(boxes,x=0)=>ocsProbe.beamProbe([x,0,.006],[0,0,-1],boxes);
  const frame=run([]),other=run([],.0001);
  if(frame.key===other.key||String(frame.eye)!=='0,0,0')throw Error('Translated source');
  const x=.23/frame.projection[0];
  const box=(x,z,half=0)=>[x,0,-z,half,half,half];
  const a=box(0,.2),b=box(.7,.2);
  const result={};
  function expect(tag,list,count){
    const {tile}=run(list);
    if(tile!==count)throw Error(tag+' '+tile);
    result[tag]=tile;
  }
  expect('empty',[],0);
  expect('all',null,1);
  expect('outside',[b],0);
  expect('entry',[b,a],1);
  expect('exit',[a,b],1);
  expect('near_in',[box(0,.003)],1);
  expect('near_protected',[box(0,.00251)],1);
  expect('near_miss',[box(0,.00248)],0);
  expect('near_straddle',[box(0,.001,.003)],1);
  expect('side_boundary',[box(x,.23)],1);
  expect('side_margin',[box(x+.00045,.23)],1);
  expect('side_miss',[box(x+.00076,.23)],0);
  expect('inside_corner',[box(x+.005,.23,.005)],1);
  expect('far_margin',[box(0,.69036)],1);
  expect('far_miss',[box(0,.69096)],0);
  return {result,source:[frame.key,other.key]};
}

// Independently compare the sampling transform with the actual shadow
// camera and test the commanded cone perimeter in every tile. The real
// moving utility head is also exercised through the full draw below.
function beamLayout(){
  const jobs=ocsProbe.beamLayout();
  const norm=a=>Math.hypot(...a);
  const dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
  const unit=a=>a.map(x=>x/norm(a));
  const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x];
  const boxes=[];
  let margin=Infinity,maxTexels=0,maxCosine=0,rays=0;
  for(const {slot,source,basis,rect,view,proj,eye} of jobs){
    const brow=slot%7<2;
    const [x,y,w,h]=rect;
    if(slot!==boxes.length||w!==h||w!==(brow?512:256)||x<0||y<0||x+w>1792||y+h>1024)
      throw Error('Lamp frustum '+slot);
    for(const [a,b,c,d] of boxes)if(x<a+c&&a<x+w&&y<b+d&&b<y+h)throw Error('Overlapping lamp maps');
    boxes.push(rect);
    const axis=source.axis,u=unit(cross(axis,[0,1,0])),v=cross(axis,u);
    if(norm(axis)<.999999||norm(axis)>1.000001)throw Error('Light direction');
    const lateral=brow?basis[2]:0,shift=brow?basis[1]:0;
    if(brow){basis[1]=0;basis[2]=0}
    for(const angle of [0,source.inner,source.outer]){
      const c=Math.cos(angle*Math.PI/180),s=Math.sin(angle*Math.PI/180);
      for(let k=0;k<(angle?360:1);k++){
        const a=k*Math.PI/180;
        const d=axis.map((b,i)=>b*c+(u[i]*Math.cos(a)+v[i]*Math.sin(a))*s);
        const ray=eye.map((e,i)=>e+.2*d[i]);
        const pixel=(matrix,row,q)=>q.reduce((sum,r,i)=>sum+r*matrix[i*4+row],0);
        const local=ray.map((_,i)=>pixel(view,i,[...ray,1]));
        const clip=Array.from({length:4},(_,i)=>pixel(proj,i,[...local,1]));
        const p=d.map((_,i)=>pixel(basis,i,d));
        const along=lateral*d[0]+Math.sqrt(1-lateral*lateral)*p[2];
        maxCosine=Math.max(maxCosine,Math.abs(along-dot(axis,d)));
        for(let i=0;i<2;i++){
          const cell=.5*w*(1+clip[i]/clip[3]);
          const lookup=.5*w*(1+basis[3]*p[i]/p[2]-(i?0:shift));
          maxTexels=Math.max(maxTexels,Math.abs(cell-lookup));
          margin=Math.min(margin,cell,w-cell);
        }
        rays++;
      }
    }
  }
  if(boxes.length!==14||margin<1||maxTexels>.01||maxCosine>1e-6)
    throw Error(JSON.stringify({boxes,margin,maxTexels,maxCosine}));
  return {boxes,margin,maxTexels,maxCosine,rays};
}

async function update(job){
  const p=window.ocsProbe,api=window.ocsInstruments,gpu=window.ocsGpu;
  const c=document.getElementById('gl-canvas'),gl=c.getContext('webgl2');
  if(job.initial){
    document.querySelector('[data-light=night]').click();
    p.camera('pilot');api.demo('turn');p.expireLamps();
  }
  if(job.select)p.select(job.select);
  if(job.camera)p.camera(job.camera);
  if(job.demo)api.demo(job.demo);
  if(job.read)api.set(...job.read);
  if(job.set)p.set(job.set);
  if(job.dc!=null){
    const button=document.getElementById('dc-only');
    if(String(job.dc)!==button.getAttribute('aria-pressed'))button.click();
  }
  async function take(){
    const stats=p.frame({near:job.near||.003}),a=stats.auxiliary.lamps;
    const calls=window.ocsCounter.last.phases.lamps?.calls||0;
    const tiles=(a.shots||[]).map(s=>s.slot),kept=a.retained||0;
    const f=p.fields();
    if(tiles.length+kept!==a.active||!!f.lamps!==!!a.active)throw Error('Active sources');
    const rgba=await gpu.hash(gpu.read(c.width,c.height));
    let depth=null;
    if(f.lamps){
      const {depth:texture,w,h}=f.lamps;
      if(w!==1792||h!==1024)throw Error('Lamp atlas extent');
      depth=await gpu.hash(gpu.field(texture,w,h,{depth:true}));
    }
    if(gl.isEnabled(gl.SCISSOR_TEST)||gl.isContextLost()||gl.getError())throw Error('Invalid GL state');
    return {rgba,depth,tiles,kept,calls,active:a.active,width:c.width,height:c.height};
  }
  const live=await take();
  p.expireLamps();
  const forced=await take();
  if(forced.kept||forced.active!==live.active||live.rgba!==forced.rgba||live.depth!==forced.depth)
    throw Error('Stale lighting '+JSON.stringify({live,forced}));
  const state=[p.reviewPose(),p.fixture(),p.optics().transforms];
  return {live,forced,pose:await gpu.hash(new TextEncoder().encode(JSON.stringify(state)))};
}

async function loss(){
  const c=document.getElementById('gl-canvas'),g=c.getContext('webgl2');
  const api=g.getExtension('WEBGL_lose_context');
  if(!api)return {available:false};
  const start=performance.now();
  async function wait(key){
    for(let i=0;i<1200;i++){
      if(c.dataset.context===key)return;
      await new Promise(ok=>setTimeout(ok,50));
    }
    throw Error('Resource initialization '+key+' '+c.dataset.context+' '+c.dataset.loaded);
  }
  const original=performance.timeOrigin;
  api.loseContext();
  await wait('lost');
  if(!g.isContextLost()||c.dataset.loaded!=='0')throw Error('Lost textures retained');
  api.restoreContext();
  await wait('ready');
  if(g.isContextLost()||c.dataset.loaded!=='24'||performance.timeOrigin!==original)
    throw Error('Unexpected reload');
  await new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
  return {available:true,elapsed:performance.now()-start};
}

export async function tileAudit({dir,evaluate,errors,report,size,hardwareProbe,installProbe}){
  const run=(fn,...args)=>evaluate('('+fn.toString()+')(...'+JSON.stringify(args)+')');
  report.model=await evaluate('document.getElementById("gl-canvas").dataset.modelHash');
  if(await run(installProbe)!==report.renderer)throw Error('Renderer changed');
  report.boundaries=await run(boundaries);
  report.layout=await run(beamLayout);
  const all={
    lighting_flood_knob:.72,rear_lighting_flood_knob:.61,utility_light_intensity:.83,
    rear_utility_light_intensity:.47,utility_light_lens:1,rear_utility_light_lens:0,
    utility_light_tilt:.5,rear_utility_light_tilt:.5,lighting_eng_instr_knob:.7,
    rear_lighting_eng_instr_knob:.51
  };
  const result=report.views;
  async function test(key,changes={}){
    const row=result[key]=await run(update,changes);
    const {live,forced}=row;
    console.log(key,'Updated',live.tiles.length,'retained',live.kept,'calls',live.calls,'/',forced.calls);
    if(errors.length)throw Error(errors.join(' / '));
    return row;
  }
  await test('all',{initial:true,set:all});
  await test('hold');
  await test('front_needle',{read:[0,{airspeed_kt:322}]});
  await test('rear_needle',{read:[1,{airspeed_kt:283}],near:.04,camera:'wso'});
  await test('roll',{set:{front_stick_pitch_roll:.9,front_stick_roll:.12}});
  await test('both',{set:{front_stick_pitch_roll:.1,rear_stick_pitch_roll:.91,rear_stick_roll:.81}});
  await test('open',{set:{tandem_canopy:1}});
  await test('close',{set:{tandem_canopy:0}});
  await test('tilt',{set:{utility_light_tilt:1}});
  await test('angle',{set:{rear_utility_light_tilt:.175}});
  await test('selector',{set:{rear_utility_light_lens:1}});
  await test('utility_only',{set:{lighting_flood_knob:0,rear_lighting_flood_knob:0}});
  await test('off',{set:{utility_light_intensity:0,rear_utility_light_intensity:0}});
  await test('new_power',{set:all});
  await test('dc',{dc:true});
  await test('back',{dc:false,near:.04});
  await test('demo',{demo:'trim'});
  await test('select',{set:all,camera:'pilot',select:'sight_camera_f_stop'});
  await size(1080,684);
  await test('resize');
  await size(1200,800);
  const before=await test('restore_size');
  if(before.live.width!==1200||before.live.height!==800||
     result.resize.live.width!==1080||result.resize.live.height!==684)
    throw Error('Expected resized canvas');
  report.loss=[];
  for(let i=0;i<2;i++){
    const behavior=await run(loss);
    report.loss.push(behavior);
    if(!behavior.available)break;
    if(await run(installProbe)!==report.renderer)throw Error('Renderer changed');
    const after=await test('restore_'+i);
    if(before.pose!==after.pose||before.live.depth!==after.live.depth||before.live.rgba!==after.live.rgba)
      throw Error('Restore changed pose or pixels');
  }
  if(result.hold.live.kept!==14||result.off.live.active||result.new_power.live.tiles.length!==14||
    !Object.values(result).some(({live:s})=>s.kept>0&&s.kept<14&&s.tiles.length))
    throw Error('No reuse observed');
  writeFileSync(dir+'cache_'+(hardwareProbe?'device':'software')+'.json',JSON.stringify(report,null,1)+'\n');
}
