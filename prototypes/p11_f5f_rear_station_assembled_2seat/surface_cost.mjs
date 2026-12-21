/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Independent WebGL timestamps for the original commands in the packet.
// Each frame alternates the moving instrument across two positions. The
// still companion uses the same final pose with unchanged lamp transforms.
// No frame-wide timer query is active during the individual intervals.
import {writeFileSync} from 'node:fs';

async function census(key,light,moving,near,force=false){
  const canvas=document.getElementById('gl-canvas'),g=canvas.getContext('webgl2');
  const api=window.ocsInstruments,p=window.ocsProbe,c=window.ocsCounter;
  const ext=g.getExtension('EXT_disjoint_timer_query_webgl2');
  if(c.collect||c.query||g.isContextLost())throw Error('Invalid timing scope');
  const seat=Number(key==='wso'||key.startsWith('rear_'));
  api.demo(light==='night'?'dim':'trim');
  if(light==='night')p.set({
    utility_light_intensity:.7,rear_utility_light_intensity:.7,
    utility_light_lens:1,rear_utility_light_lens:0,
    lighting_flood_knob:.83,rear_lighting_flood_knob:.83
  });
  document.querySelector('[data-light="'+light+'"]').click();
  p.camera(key);
  const frame=()=>p.frame({near});
  const tick=()=>new Promise(r=>requestAnimationFrame(r));
  const read=()=>{
    g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,new Uint8Array(4));
    if(g.getError()||g.isContextLost())throw Error('Readback');
  };
  for(let i=0;i<3;i++){
    api.set(seat,{airspeed_kt:300});
    frame();read();
  }
  const trials=[];
  const {phase,begin,end}=c;
  for(let i=0;i<9;i++){
    if(moving)api.set(seat,{airspeed_kt:300+11*((i+1)%2)});
    if(force)p.expireLamps();
    const queries=[],intervals={};
    let name,origin,t0,t1;
    function stamp(key){
      const t=performance.now();
      if(name){
        if(ext)g.endQuery(ext.TIME_ELAPSED_EXT);
        intervals[name].cpu=t-origin;
      }
      name=key;origin=t;
      if(key){
        if(Object.hasOwn(intervals,key))throw Error('Repeated phase '+key);
        intervals[key]={};
        if(ext){
          const q=g.createQuery();
          g.beginQuery(ext.TIME_ELAPSED_EXT,q);
          queries.push([key,q]);
        }
      }
    }
    c.begin=context=>{begin(context);t0=performance.now();stamp('prepare')};
    c.phase=key=>{stamp(key);phase(key)};
    c.end=context=>{stamp(null);t1=performance.now();end(context)};
    let stats;
    try{stats=frame()}finally{Object.assign(c,{begin,end,phase})}
    read();
    const elapsed=performance.now()-t0;
    const {phases,total}=c.last;
    if(total.triangles<1||phases.main.calls!==stats.calls||!!stats.auxiliary.sun.cached===moving)
      throw Error('Unexpected cache invalidation or draw count');
    const lamps=stats.auxiliary.lamps;
    if(light==='night'&&(lamps.active!==14||(lamps.shots||[]).length+(lamps.retained||0)!==14||
        force&&lamps.retained||!moving&&!force&&lamps.retained!==14))throw Error('Missing lamp shadow');
    if(ext){
      for(let j=0;j<20&&!queries.every(([,q])=>g.getQueryParameter(q,g.QUERY_RESULT_AVAILABLE));j++)
        await tick();
      const bad=g.getParameter(ext.GPU_DISJOINT_EXT);
      for(const [phase,q] of queries){
        if(!bad&&g.getQueryParameter(q,g.QUERY_RESULT_AVAILABLE)){
          const ns=g.getQueryParameter(q,g.QUERY_RESULT);
          if(ns>0)intervals[phase].gpu=ns*1.e-6;
        }
        g.deleteQuery(q);
      }
    }
    if(g.getError())throw Error('Timestamp query');
    const result={intervals,elapsed,submission:t1-t0,phases,total,retained:lamps.retained||0};
    result.targetBytes=stats.auxiliary.targetBytes;
    result.samples=stats.auxiliary.samples;
    result.linear=stats.auxiliary.linearHDR;
    result.tiles=stats.auxiliary.mirrors.map(row=>row.rect);
    trials.push(result);
  }
  return {key,light,moving,near,force,trials,timerAvailable:!!ext,mesh:p.info().memory};
}

function median(values){
  if(!values.length)return null;
  const order=[...values].sort((a,b)=>a-b);
  return +(.5*(order[Math.floor(order.length/2)]+order[Math.floor((order.length-1)/2)])).toFixed(4);
}
function describe(trials){
  function group(match){
    const cpu=[],gpu=[],calls=[],triangles=[];
    for(const t of trials){
      const keys=Object.keys(t.intervals).filter(key=>match.test(key));
      const sum=(fn)=>keys.reduce((n,k)=>n+fn(k),0);
      calls.push(sum(k=>t.phases[k]?.calls||0));
      triangles.push(sum(k=>t.phases[k]?.triangles||0));
      cpu.push(sum(k=>t.intervals[k].cpu));
      if(keys.length&&keys.every(k=>Number.isFinite(t.intervals[k].gpu)))gpu.push(sum(k=>t.intervals[k].gpu));
    }
    return {medianCpuMs:median(cpu),medianGpuMs:median(gpu),valid:gpu.length,calls:median(calls),triangles:median(triangles)};
  }
  const sections={submitMs:median(trials.map(t=>t.submission)),readMs:median(trials.map(t=>t.elapsed)),
    plan:group(/^lamp_plan$/),retained:median(trials.map(t=>t.retained)),
    sun:group(/^sun$/),lamps:group(/^lamps$/),contact:group(/^(contact|horizon|bilateral)$/),
    mirrors:group(/^reflection/),main:group(/^main$/),resolve:group(/^resolve$/)};
  return sections;
}

export async function costs({dir,evaluate,errors,report}){
  report.cost={};
  for(const [key,light,moving,near] of [
    ['pilot','noon',false,.003],['wso','noon',false,.003],
    ['wso','noon',true,.04],['pilot','noon',true,.04],
    ['mirror','glint',false,.003],['rear_mirror','glint',false,.003],
    ['pilot','night',true,.003],['wso','night',true,.003],
    ['wso','night',false,.04],['pilot','night',false,.04],
  ]){
    const row=await evaluate('('+census.toString()+')(...'+JSON.stringify([key,light,moving,near])+')');
    if(errors.length)throw Error(errors.join(' / '));
    const name=key+'_'+light+(moving?'_moving':'_still');
    row.medians=describe(row.trials);
    console.log(name,JSON.stringify(row.medians));
    report.cost[name]=row;
  }
  // Alternate the same moving inputs with an unconditional rebuild.
  // The earlier benchmark times include normal cache management too.
  report.movingPairs=[];
  for(const order of [[false,true],[true,false],[false,true]]){
    const pair={};
    for(const key of ['pilot','wso']){
      pair[key]={};
      for(const force of order){
        const args=[key,'night',true,.003,force];
        const row=await evaluate('('+census.toString()+')(...'+JSON.stringify(args)+')');
        if(errors.length)throw Error(errors.join(' / '));
        row.medians=describe(row.trials);
        pair[key][force?'forced':'normal']=row;
        console.log('Motion',key,force,row.medians.retained,row.medians.readMs,row.medians.lamps.medianGpuMs);
      }
    }
    report.movingPairs.push(pair);
  }
  writeFileSync(dir+'cost.json',JSON.stringify(report,null,1)+'\n');
}
