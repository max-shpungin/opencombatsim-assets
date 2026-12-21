/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Offline browser validation. Capture actual WebGL bytes and independent draw counts.
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pupilRows} from './guard_passes.mjs';
import {installProbe} from './gpu_probe.mjs';
import {surfaceSchedule} from './surface_schedule.mjs';

function photograph(job){
  const c=document.getElementById('gl-canvas'),g=c.getContext('webgl2');
  const api=window.ocsInstruments,p=window.ocsProbe;
  if(job.demo)api.demo(job.demo);
  if(job.key)p.camera(job.key);
  if(job.light)document.querySelector('[data-light="'+job.light+'"]').click();
  if(job.dc!=null){
    const supply=document.getElementById('dc-only');
    if(supply.getAttribute('aria-pressed')!==String(job.dc))supply.click();
    if(supply.classList.contains('active')!==job.dc||
       job.light&&!document.querySelector('[data-light="'+job.light+'"]').classList.contains('active'))
      throw Error('Light mode or supply changed independently of command');
  }
  if(job.set)p.set(job.set);
  if(job.readings)for(const [seat,data] of Object.entries(job.readings))api.set(Number(seat),data);
  if(job.actions)for(const [id,value,up] of job.actions){
    api.command(id,value);
    if(up)api.release(id);
  }
  if(job.lamps)for(const [id,val] of Object.entries(job.lamps))p.lamp(id,val);
  const t=performance.now();
  const stats=p.frame(job.options||{});
  const observed=ocsCounter.last;
  const buf=new Uint8Array(c.width*c.height*4);
  g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,buf);
  const elapsed=performance.now()-t,err=g.getError();
  if(err!==0||buf.every(x=>x===0))throw Error('WebGL error or empty capture '+err);
  let lo=255,peak=0,lit=0;
  for(let i=0;i<buf.length;i+=4){
    lo=Math.min(lo,buf[i+3]);peak=Math.max(peak,buf[i],buf[i+1],buf[i+2]);
    if(buf[i+1]>100)lit++;
  }
  const signals=Object.fromEntries(p.indicators().map(({id})=>[id,api.level(id)]).filter(entry=>entry[1]));
  const result={stats,observed,peak,lit,minAlpha:lo,elapsed,lights:p.lights(),signals,
    width:c.width,height:c.height,model:c.dataset.modelHash,png:c.toDataURL().split(',')[1]};
  const program=g.getParameter(g.CURRENT_PROGRAM);
  const matrix=name=>[...g.getUniform(program,g.getUniformLocation(program,'u_'+name))];
  result.camera={view:matrix('view'),projection:matrix('proj')};
  if(job.mask){
    // Independent first-return mask of the actual opaque triangles.
    // Compare against their analytical projected shape, including
    // partial raster coverage and a full depth test at the real near.
    p.frame({...job.options,identities:'parts'});
    if(g.getError()||JSON.stringify(result.camera)!==JSON.stringify({view:matrix('view'),projection:matrix('proj')}))
      throw Error('Part mask camera');
    result.mask=c.toDataURL().split(',')[1];
  }
  return result;
}

async function pupil(job){
  const c=document.getElementById('gl-canvas'),g=c.getContext('webgl2');
  const p=window.ocsProbe;
  const params={eye:job.eye,target:job.center,fov:job.fov,near:.003,identities:true};
  const before=new Uint8Array(c.width*c.height*4),after=new Uint8Array(before.length);
  function draw(destination,reference,identities){
    const stats=p.frame({...params,reference,identities});
    g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,destination);
    if(g.getError()||stats.calls!==ocsCounter.last.calls)throw Error('Pupil pass');
    return stats;
  }
  function compare(what){
    draw(before,true,what);
    const stats=draw(after,false,what);
    let changed=0;
    for(let i=0;i<after.length;i++){
      changed+=Number(after[i]!==before[i]);
      if((i&3)===3&&after[i]!==255)throw Error('Alpha '+job.key);
    }
    return {stats,changed,png:c.toDataURL().split(',')[1]};
  }
  const {stats,changed:moved,png}=compare(true);
  const samples=[];
  let boundaries=0;
  for(let y=4;y<c.height-4;y+=4)for(let x=4;x<c.width-4;x+=4){
    const a=4*(y*c.width+x);
    if(after[a+2]!==255)continue;
    if([-2,2,-2*c.width,2*c.width].some(d=>after[a+4*d+2]!==255)){
      boundaries++;continue;
    }
    const id=Math.round(after[a]/8)+32*Math.round(after[a+1]/8);
    samples.push([x,c.height-1-y,id]);
  }
  const {changed:glassChanged,png:acrylic}=compare('acrylic');
  const {changed:colorChanged,png:color,stats:meter}=compare(false);
  return {png,color,acrylic,moved,colorChanged,glassChanged,boundaries,samples,mirrors:stats.auxiliary.mirrors,
          meter:meter.auxiliary.mirrors};
}

async function stimulusFor(evaluate,driver){
  const [stimulus,live]=await evaluate('[ocsProbe.fixture(),ocsProbe.optics().transforms]');
  driver.datum??=live;
  stimulus.moved=Object.fromEntries(Object.entries(live).filter(([name,m])=>
    m.some((v,i)=>driver.datum[name][i]!==v)));
  const signature=createHash('sha256').update(JSON.stringify(stimulus)).digest('hex');
  driver.states[signature]=stimulus;
  return signature;
}

async function pupilCheck({evaluate,errors,dir,report,driver,store}){
  const run=(fn,...args)=>evaluate('('+fn.toString()+')(...'+JSON.stringify(args)+')');
  const document={model:await evaluate('document.getElementById("gl-canvas").dataset.modelHash'),
    renderer:report.renderer,resolution:[1200,800],poses:[],views:{}};
  for(const hood of [0,.25,.5,1]){
    const scene=await evaluate('document.querySelector("[data-light=noon]").click();'+
      'if(document.querySelector("#dc-only").getAttribute("aria-pressed")==="true")document.querySelector("#dc-only").click();'+
      'ocsInstruments.demo("trim");ocsProbe.set({tandem_canopy:'+hood+'});ocsProbe.optics()');
    const signature=await stimulusFor(evaluate,driver);
    const pose=document.poses.length;
    document.poses.push(scene.transforms);
    document.addresses??=scene.addresses;
    if(JSON.stringify(scene.addresses)!==JSON.stringify(document.addresses))throw Error('Optical addresses changed');
    for(const seat of [0,1])for(const side of [-1,1]){
      const m=scene.transforms[seat?'InstructorCanopy_Frame':'PilotCanopy_Frame'];
      for(const job of pupilRows(hood,pose,seat,side,m)){
        const {key}=job;
        const {png,color,acrylic,...result}=await run(pupil,job);
        result.sha256={};
        for(const [label,encoded] of [['_parts',png],['_glass',acrylic],['',color]]){
          const bytes=Buffer.from(encoded,'base64');
          store(key+label+'.png',bytes);
          result.sha256[label||'color']=createHash('sha256').update(bytes).digest('hex');
        }
        report.pupilChecks??={};
        report.pupilChecks[key]={moved:result.moved,samples:result.samples.length};
        if(errors.length)throw Error(errors.join(' / '));
        document.views[key]={...job,...result};
        driver.views[key]={key:seat?'wso':'pilot',signature,options:
          {eye:job.eye,target:job.center,fov:job.fov,near:.003}};
        console.log('Pupil',key,'interior',result.samples.length,'changed bytes',result.moved,result.glassChanged,result.colorChanged);
      }
    }
  }
  store('pupils.json',JSON.stringify(document));
  if(Object.values(document.views).some(v=>v.moved||v.glassChanged||v.colorChanged))
    throw Error('Mirror IDs, acrylic or radiance changed between submissions');
}

export async function verifySurfaces({evaluate,scratch,errors,packet,options,hardwareProbe,size}){
  const {tag='surfaces',keys=['pilot','wso','hero'],jobs,settings={}}=options;
  const hatch=process.argv.includes('--hatch-diffuse');
  if(!/^[A-Za-z0-9_-]+$/.test(tag))throw Error('Invalid sample key');
  const dir=scratch+'p5bench/'+(hatch?'hatch':tag)+'/';
  mkdirSync(dir,{recursive:true});
  const digest=b=>createHash('sha256').update(b).digest('hex');
  const renderer=await evaluate('('+function(){
    const g=document.getElementById('gl-canvas').getContext('webgl2');
    const ext=g.getExtension('WEBGL_debug_renderer_info');
    return ext?g.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown';
  }.toString()+')()');
  console.log(renderer);
  if(hardwareProbe&&/swiftshader|warp|microsoft basic render|unknown|llvmpipe/i.test(renderer))
    throw Error('Hardware WebGL was not available on this adapter');
  const report={packet:digest(readFileSync(packet)),renderer,views:{}};
  if(process.argv.includes('--fallback')){
    const path=dir+'normalized/';
    mkdirSync(path,{recursive:true});
    const master=JSON.parse(readFileSync(dir+'summary.json'));
    if(master.renderer!==renderer||master.packet!==report.packet)throw Error('Use the matching HDR packet');
    for(const key of ['pilot','wso','hero','pilot_glint','wso_glint','pilot_test','wso_test',
        'pilot_dark','wso_dark','pilot_dim','wso_dim','pilot_night','wso_night',
        'down_lights_test','aft_pushlights_test','wheel_both','aft_wheel_both','mirror','rear_mirror',
        'pilot_pool_red_down','wso_pool_white_down','pilot_flight','rear_flight']){
      const reference=master.views[key],job={...reference.input,mask:false};
      const {png,...row}=await evaluate('('+photograph.toString()+')('+JSON.stringify(job)+')');
      const a=row.stats.auxiliary,b=reference.stats.auxiliary;
      if(errors.length)throw Error(errors.join(' / '));
      if(row.model!==reference.model||row.minAlpha!==255||a.linearHDR||!b.linearHDR||
         JSON.stringify(row.camera)!==JSON.stringify(reference.camera)||
         JSON.stringify(row.signals)!==JSON.stringify(reference.signals)||
         String(a.mirrors.map(r=>r.slot))!==String(b.mirrors.map(r=>r.slot)))
        throw Error('Fallback camera, alpha, controls or projection '+key);
      const bytes=Buffer.from(png,'base64');
      writeFileSync(path+key+'.png',bytes);
      report.views[key]={...row,sha256:digest(bytes)};
      console.log('Normalized',key,a.samples,a.targetBytes);
    }
    writeFileSync(path+'summary.json',JSON.stringify(report,null,1)+'\n');
    return;
  }
  const replay=process.argv.includes('--match-preview');
  if(replay&&(options.tag||jobs||!hardwareProbe))throw Error('Use the complete packet on the original device');
  function store(file,bytes){
    if(!replay)return writeFileSync(dir+file,bytes);
    if(digest(readFileSync(dir+file))!==digest(bytes))throw Error('Changed after preview '+file);
  }
  if(replay){
    const prior=JSON.parse(readFileSync(dir+'summary.json'));
    if(prior.renderer!==renderer||prior.packet===report.packet)throw Error('Expected new packet on same device');
    report.preview=prior.packet;
  }
  if(process.argv.includes('--tile-cache')){
    const {tileAudit}=await import('./surface_cache.mjs');
    return tileAudit({dir,evaluate,errors,report,size,hardwareProbe,installProbe});
  }
  if(process.argv.includes('--phase')){
    const {costs}=await import('./surface_cost.mjs');
    report.model=await evaluate('document.getElementById("gl-canvas").dataset.modelHash');
    return costs({dir,evaluate,errors,report});
  }
  if(!hatch&&(!options.tag||options.mips)){
    await evaluate('('+installProbe.toString()+')()');
    const glb=readFileSync(new URL('f5f_2seat.glb',import.meta.url));
    const size=glb.readUInt32LE(12),doc=JSON.parse(glb.subarray(20,20+size).toString('utf8'));
    report.mips={};
    for(const {name,bufferView} of doc.images){
      if(!/^[A-Za-z0-9_]+$/.test(name))throw Error(name);
      const offset=28+size+(doc.bufferViews[bufferView].byteOffset||0);
      const width=glb.readUInt32BE(offset+16),height=glb.readUInt32BE(offset+20);
      const args=JSON.stringify([name,width/4,height/4]);
      const {base64,...meta}=await evaluate('ocsGpu.mip(...'+args+')');
      report.mips[name]=meta;
      store(name+'.rgba.gz',Buffer.from(base64,'base64'));
    }
    if(Object.keys(report.mips).length!==24)throw Error('Atlas count');
  }
  report.sun=[];
  for(const lift of [0,.25,.5,.75,1]){
    const spans=await evaluate('ocsProbe.set({tandem_canopy:'+lift+'});ocsProbe.sunBounds()');
    report.sun.push({hood:38*lift,spans});
    if(Object.keys(spans).length!==5||Object.values(spans).some(row=>row.count<100000||
       row.low.some((x,i)=>!(x>-.995&&x<0&&row.high[i]>0&&row.high[i]<.995))))
      throw Error('Cropped shadow projection '+JSON.stringify(report.sun.at(-1)));
  }
  await evaluate('ocsInstruments.demo("trim")');
  const driver={model:await evaluate('document.getElementById("gl-canvas").dataset.modelHash'),
                coatings:await evaluate('ocsProbe.coatings()'),mounts:await evaluate('ocsProbe.mounts()'),
                states:{},views:{}};
  const schedule=hatch?diffuseHatches(scratch,driver.model):
    jobs??(options.tag&&!options.full?keys.map(key=>({key,options:settings})):surfaceSchedule(driver.mounts));
  report.addresses=await evaluate('ocsProbe.optics().addresses');
  for(const job of schedule){
    const id=job.name||job.key;
    if(!/^[A-Za-z0-9_-]+$/.test(id)||id in report.views)throw Error('Sample name '+id);
    const {png,mask,...result}=await evaluate('('+photograph.toString()+')('+JSON.stringify(job)+')');
    if(errors.length)throw Error(errors.join(' / '));
    const bytes=Buffer.from(png,'base64');
    if(mask){
      const parts=Buffer.from(mask,'base64');
      store(id+'_opaque.png',parts);
      result.mask=digest(parts);
    }
    report.views[id]={...result,input:job,sha256:digest(bytes)};
    const signature=await stimulusFor(evaluate,driver);
    driver.views[id]={...job,signature};
    if(result.width!==1200||result.height!==800||result.minAlpha!==255)throw Error('Surface camera or alpha '+id);
    console.log(id,'alpha',result.minAlpha,'peak',result.peak,'read ms',Math.round(result.elapsed),
                'main draws',result.stats.calls,'triangles',result.stats.triangles,'lit',Object.keys(result.signals).length);
    store(id+'.png',bytes);
    if(hatch&&id==='crank_head_open'){
      const bg=await evaluate('ocsProbe.frame({empty:true});'+
        'document.getElementById("gl-canvas").toDataURL().split(",")[1]');
      const negative=Buffer.from(bg,'base64');
      if(errors.length||!bytes.equals(negative))throw Error('Diffuse empty crank lens');
      store('crank_head_sky.png',negative);
      report.empty_sha256=digest(negative);
    }
  }
  if(!hatch&&(options.pupils||!options.tag))await pupilCheck({evaluate,errors,dir,report,driver,store});
  store('driver.json',JSON.stringify(driver));
  writeFileSync(dir+(replay?'replay':'summary')+'.json',JSON.stringify(report,null,2)+'\n');
}

// Independent of the ordinary noon review. Measure all opening states
// under one fixed diffuse daylight preset with every camera held still.
function diffuseHatches(scratch,model){
  const {sha256,openings,fov}=JSON.parse(readFileSync(scratch+'cameras.json'));
  if(sha256!==model)throw Error('Hatch source mismatch');
  const keys=new Set(['pilot']),raised=[];
  function pose(key,suffix='',front=0,rear=0){
    if(!fov[key])throw Error('Unknown hatch camera '+key);
    return {key,name:key+suffix,light:'overcast',demo:'trim',dc:false,
      set:{front_canopy_clamshell:front/38,rear_canopy_clamshell:rear/38}};
  }
  for(const [suffix,front,rear,names] of openings)for(const key of names.split(' ')){
    keys.add(key);
    raised.push(pose(key,'_'+suffix,front,rear));
  }
  if(raised.length<29)throw Error('Incomplete hatch schedule');
  return [...Array.from(keys,key=>pose(key)),...raised];
}
