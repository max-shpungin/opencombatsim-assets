/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// A/B *only* the hidden cap change against the recorded solid assembly.
// Use uninstanced, two-sided opaque surfaces for both, including all
// distant casters. Transparent skins retain their real-sided interface.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {installProbe} from './gpu_probe.mjs';

async function render(job,stream='solid'){
  const {demo,key,light,end,near,hood,eye,target,fov}=job;
  const p=window.ocsProbe,api=window.ocsInstruments,u=window.ocsGpu;
  api.demo(demo);
  if(end!=null){
    for(const seat of [0,1]){
      const sample={};
      for(const [id,range] of Object.entries(api.ranges(seat))){
        if(!Array.isArray(range)||!Number.isFinite(range[end]))throw Error('Instrument endpoints '+id);
        sample[id]=range[end];
      }
      api.set(seat,sample);
    }
  }
  p.camera(key);p.set({tandem_canopy:hood});
  if(job.set)p.set(job.set);
  document.querySelector('[data-light="'+light+'"]').click();
  const opts={near,eye,target,fov,reference:stream!=='optimized',backfaces:stream!=='solid'};
  const stats=p.frame(opts),mirrors=stats.auxiliary.mirrors.map(m=>m.slot);
  if(opts.reference&&(stats.calls!==stats.source||stats.visible!==stats.source))throw Error('Missing part');
  const c=document.getElementById('gl-canvas');
  if(c.width!==1200||c.height!==800)throw Error('Resolution');
  const rgba=u.read(c.width,c.height);
  const fields=await u.layers(mirrors.length);
  p.frame({...opts,identities:'parts'});
  const ids=await u.hash(u.read(c.width,c.height));
  p.frame({...opts,identities:true});
  const silver=await u.hash(u.read(c.width,c.height));
  return {sha:c.dataset.modelHash,triangles:stats.triangles,calls:stats.calls,visible:stats.visible,source:stats.source,
    layers:{rgba:await u.hash(rgba),ids,silver,fields,mirrors}};
}

export async function compareWells({scratch,send,open,studio,evaluate,errors,hardwareProbe}){
  const hash=path=>createHash('sha256').update(readFileSync(path)).digest('hex');
  const plan=JSON.parse(readFileSync(scratch+'retained.json'));
  const before=plan.pointers.solid_sha256,after=plan.input_sha256;
  if(before!==hash(scratch+'before_needles.glb')||after!==hash(scratch+'before_visibility.glb'))
    throw Error('Stale pointer proof');
  if(plan.sha256!==hash(new URL('f5f_2seat.glb',import.meta.url)))throw Error('Stale final assembly');
  if(process.argv.includes('--check-layers'))
    return compareLayers({scratch,send,open,studio,evaluate,errors,hardwareProbe,hash,plan});
  const report={before,after,packet:hash(new URL('review_packet.html',import.meta.url)),
    output:plan.sha256,hardwareProbe,views:{},mismatches:[]};
  const jobs=[];
  const add=(demo,light,key,near=.003,hood=0,props={})=>jobs.push({demo,light,key,near,hood,...props});
  for(const near of [.003,.04]){
    for(const key of ['pilot','wso']){
      add('trim','noon',key,near);
      add('turn','glint',key,near);
      add('flags','overcast',key,near,.5);
      add('dim','night',key,near);
      add('trim','dusk',key,near,1);
    }
    // The translated pupil is close to the other station's headrest.
    add('turn','glint','wso',near,0,{eye:[-.138,.162,1.43],target:[-.10,-.043,-.57],fov:56});
  }
  for(const end of [0,1])for(const key of ['pilot_flight','rear_flight','engines','aft_engines']){
    add('trim',end?'glint':'noon',key,.003,0,{end});
  }
  for(const key of ['pilot_nav','rear_nav','pilot_cage','rear_cage','pilot_footwell','rear_footwell'])
    add('turn','noon',key);
  for(const phase of ['solid','reclaimed']){
    await send('Page.navigate',{url:'about:blank'});
    const first=phase==='solid';
    const url=new URL('_renders/'+(first?'solid_needles.html':'previsibility.html')+'#diagnostic',import.meta.url);
    await open(url);await studio();
    const renderer=await evaluate('('+installProbe.toString()+')()');
    if(hardwareProbe&&/swiftshader|warp|microsoft basic render|unknown|llvmpipe/i.test(renderer))
      throw Error('Hardware WebGL was not available on this adapter');
    report.renderer??=renderer;
    if(report.renderer!==renderer)throw Error('Renderer changed');
    for(const [index,job] of jobs.entries()){
      const data=await evaluate('('+render.toString()+')('+JSON.stringify(job)+')');
      if(errors.length)throw Error(errors.join(' / '));
      if(data.sha!==(first?before:after)||data.triangles!==plan.pointers.indexed[first?'before':'after']||
        data.calls!==plan.pointers.indexed.draws)throw Error('Model changed');
      const row=report.views[index]??={job};
      row[phase]=data;
      if(!first&&JSON.stringify(data.layers)!==JSON.stringify(row.solid.layers))
        report.mismatches.push(index);
      console.log(phase,index,job.key,job.light,job.near,job.demo,data.triangles,data.layers.mirrors);
    }
  }
  const count=Object.values(report.views).length;
  report.pixels=count*1200*800;
  writeFileSync(scratch+'pointer_frames'+(hardwareProbe?'_device':'')+'.json',JSON.stringify(report,null,2)+'\n');
  console.log('Pointer pairs',count,'at 1200 x 800, mismatches',report.mismatches);
  if(report.mismatches.length)throw Error('Changed pointer, scene depth, contact or reflection field');
}

// Distinguish triangle removal from instancing and conservative culling.
// The first replay draws the pre-visibility model, the second draws the
// complete packed model, the third draws exactly the public packet.
async function compareLayers({scratch,send,open,studio,evaluate,errors,hardwareProbe,hash,plan}){
  const jobs=[],report={before:plan.input_sha256,after:plan.sha256,hardwareProbe,
    packet:hash(new URL('review_packet.html',import.meta.url)),views:{},mismatches:[]};
  for(const near of [.003,.04]){
    for(const key of ['pilot','wso']){
      for(const [demo,light,hood] of [
        ['trim','noon',0],['turn','glint',.25],['flags','overcast',.5],
        ['turn','dusk',1],['dim','night',0]
      ])jobs.push({near,key,light,demo,hood});
      for(const tilt of [0,.5,1]){
        const set={utility_light_intensity:1,rear_utility_light_intensity:.57,
          utility_light_tilt:tilt,rear_utility_light_tilt:1-tilt,
          utility_light_lens:tilt===.5?1:0,rear_utility_light_lens:tilt===.5?0:1,
          lighting_flood_knob:.83,rear_lighting_flood_knob:.61};
        jobs.push({near,key,light:'night',demo:'turn',set,hood:0});
      }
    }
    for(const fov of [22,56])jobs.push({
      near,key:'wso',light:'noon',hood:0,demo:'test0',eye:[-.138,.162,1.43],
      target:[-.103,-.014,-.618],fov
    });
  }
  for(const stage of ['before','reference','optimized']){
    await send('Page.navigate',{url:'about:blank'});
    const before=stage==='before',fast=stage==='optimized';
    const url=new URL((before?'_renders/previsibility.html':'review_packet.html')+'#diagnostic',import.meta.url);
    await open(url);await studio();
    const renderer=await evaluate('('+installProbe.toString()+')()');
    if(hardwareProbe&&/swiftshader|warp|microsoft basic render|unknown|llvmpipe/i.test(renderer))
      throw Error('Hardware WebGL was not available on this adapter');
    report.renderer??=renderer;
    if(report.renderer!==renderer)throw Error('Renderer changed');
    for(const [index,job] of jobs.entries()){
      const data=await evaluate('('+render.toString()+')(...'+JSON.stringify([job,stage])+')');
      if(errors.length)throw Error(errors.join(' / '));
      if(data.sha!==report[before?'before':'after']||data.source!==plan.indexed.draws||
         (!fast&&(data.calls!==data.source||data.triangles!==plan.indexed[before?'before':'after']))||
         data.calls>data.visible||data.calls<=0)
        throw Error('Unexpected submission '+stage+' '+index);
      const row=report.views[index]??={job};
      row[stage]=data;
      if(!before){
        const base=row[fast?'reference':'before'].layers;
        const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
        const names=new Set([...Object.keys(base.fields),...Object.keys(data.layers.fields)]);
        const changed=[...names].filter(k=>!same(base.fields[k],data.layers.fields[k]));
        for(const k of ['rgba','ids','silver','mirrors'])if(!same(base[k],data.layers[k]))changed.push(k);
        if(changed.length)report.mismatches.push({stage,index,changed});
      }
      console.log(stage,index,job.key,job.light,job.near,job.demo,data.triangles,data.layers.mirrors);
    }
  }
  report.pixels=jobs.length*1200*800;
  writeFileSync(scratch+'layer_frames'+(hardwareProbe?'_device':'')+'.json',JSON.stringify(report,null,2)+'\n');
  console.log('Layer triplets',jobs.length,'at 1200 x 800, mismatches',report.mismatches);
  if(report.mismatches.length)throw Error('Layer disagreement. See recorded cases');
}
