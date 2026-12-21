/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Compare both real GLBs with all draw calls submitted. This checks the
// exporter. profile.mjs separately checks the packet's runtime culling.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

function path(name){ return new URL(name,import.meta.url); }
const hash=name=>createHash('sha256').update(readFileSync(path(name))).digest('hex');

export function buildViews(cameras){
  const rows=[];
  const gl=([x,y,z])=>[x*.001,z*.001,-y*.001];
  for(const [key,[,eye,aim,fov]] of Object.entries(cameras)){
    rows.push({key,opts:{eye:gl(eye),target:gl(aim),fov,near:.003}});
  }
  for(const station of [0,1])for(const ipd of [58,64,72]){
    const poses=[
      [0,-24,0,0,0,0],[90,0,0,0,0,90],[-90,65,0,0,0,75],
      [-45,-12,-155,95,91,90],[90,-12,190,-28,44,75],
      [45,-12,206,124,-204,90],[-135,-35,-145,135,15,75],
      [165,35,145,135,15,90],[180,0,145,135,15,75]
    ];
    for(const [k,[yaw,pitch,x,y,z,r]] of poses.entries()){
      const a=yaw*Math.PI/180,b=pitch*Math.PI/180;
      const f=[Math.sin(a)*Math.cos(b),Math.sin(b),-Math.cos(a)*Math.cos(b)];
      const right=[Math.cos(a),0,Math.sin(a)];
      for(const side of [-1,1])for(const near of [.003,.04]){
        const eye=[x,130*station+z,1430*station-y].map((u,i)=>
          (u+r*(f[i]+(i===2?1:0))+side*ipd*.5*right[i])*.001);
        const opts={near,eye,target:eye.map((u,i)=>u+f[i]),fov:100};
        rows.push({key:['stereo',station,ipd,k,side,near*1000].join('_'),square:true,opts});
      }
    }
  }
  for(const [name,controls,views] of [
    ['open',{tandem_canopy:1},'hero arch rear_six_l pilot_six_r seat_load aft_seat_load shelf_access'],
    ['pilot',{front_canopy_clamshell:1,rear_canopy_clamshell:0},'hero pilot wso arch'],
    ['rear',{front_canopy_clamshell:0,rear_canopy_clamshell:1},'hero pilot wso arch'],
    ['half',{tandem_canopy:.5},'hero arch rear_six_r pilot_six_l'],
    ['operate',{tandem_canopy:0,front_stick_pitch_roll:1,front_stick_roll:0,
      front_rudder_pedal_l:1,front_toe_brake_l:1,front_throttle_l:1,front_throttle_r:.1,
      fuel_shutoff_l_guard:1,rear_comm_nav_override_guard:1},
      'pilot wso pilot_footwell rear_footwell power rear_left fuel aft_seat_load'],
  ]){
    for(const v of views.split(' ')){
      const {opts}=rows.find(row=>row.key===v);
      rows.push({key:'pose_'+name+'_'+v,opts,controls});
    }
  }
  if(rows.length!==new Set(rows.map(r=>r.key)).size)throw Error('Duplicate view');
  return rows;
}

async function render(opts,controls,snap){
  const c=document.querySelector('#gl-canvas'),g=c.getContext('webgl2');
  if(controls)ocsProbe.set(controls);
  const stats=ocsProbe.frame({...opts,reference:true});
  if(stats.calls!==stats.source||stats.visible!==stats.source)throw Error('Missing part');
  const bytes=new Uint8Array(c.width*c.height*4);
  g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,bytes);
  if(g.getError()||g.isContextLost()||bytes.every(v=>v===0))throw Error('Readback');
  const png=snap?c.toDataURL().split(',')[1]:undefined;
  const digest=await crypto.subtle.digest('SHA-256',bytes);
  const sha=Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
  const {samples,linearHDR,mirrors}=stats.auxiliary;
  return {sha,width:c.width,height:c.height,triangles:stats.triangles,calls:stats.calls,
    samples,linearHDR,mirrors:mirrors.map(m=>[m.slot,...m.rect]),png};
}

export async function retained({scratch,send,open,studio,size,evaluate,errors,retainedGPU=false,readAdapter}){
  const plan=JSON.parse(readFileSync(scratch+'retained.json'));
  if(plan.input_sha256!==hash('_renders/before_visibility.glb')||plan.sha256!==hash('f5f_2seat.glb'))
    throw Error('Re-run verify_visibility.py for current files');
  const rows=buildViews(plan.cameras);
  const report={input_sha256:plan.input_sha256,sha256:plan.sha256,
    review:hash('review_packet.html'),uncut:hash('_renders/previsibility.html'),
    plan:hash('_renders/retained.json'),mode:retainedGPU?'hardware':'swiftshader',
    pixels:0,count:0,mismatched:[],views:{}};
  async function collect(before,snap=false){
    await send('Page.navigate',{url:'about:blank'});
    const target=path(before?'_renders/previsibility.html':'review_packet.html');
    target.hash='diagnostic';
    await open(target);
    await studio();
    const device=await readAdapter();
    console.log(before?'Full':'Kept',report.mode,device.renderer);
    if(report.device&&JSON.stringify(device)!==JSON.stringify(report.device))
      throw Error('Renderer changed between retained comparison runs');
    report.device=device;
    let square=false, completed=0;
    const started=Date.now();
    for(const {key,opts,controls,square:sq=false} of rows){
      if(sq!==square){
        await size(...(sq?[672,672]:[1200,800]));
        await evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
        square=sq;
      }
      const need=snap&&report.mismatched.includes(key);
      if(snap&&!need&&!controls)continue;
      const args=JSON.stringify([opts,controls,need]);
      const {png,...actual}=await evaluate('('+render.toString()+')(...'+args+')');
      if(errors.length)throw Error(errors.join(' / '));
      if(actual.triangles!==plan.indexed[before?'before':'after']||actual.calls!==plan.indexed.draws||
         actual.width!==(sq?672:1200)||actual.height!==(sq?672:800))
        throw Error(key+' '+JSON.stringify(actual));
      if(need)writeFileSync(scratch+'delta_'+(before?'full_':'kept_')+key+'.png',Buffer.from(png,'base64'));
      if(snap)continue;
      if(before){
        report.views[key]={opts,controls,full:actual};
      }else{
        const row=report.views[key];
        row.kept=actual;
        if(row.full.samples!==actual.samples||row.full.linearHDR!==actual.linearHDR||
            JSON.stringify(row.full.mirrors)!==JSON.stringify(actual.mirrors))
          throw Error('Render targets changed in '+key);
        if(row.full.sha!==actual.sha)report.mismatched.push(key);
        report.pixels+=actual.width*actual.height;
        report.count++;
      }
      // Full software readbacks can take several hours on a laptop.
      if(++completed%25===0||completed===rows.length)
        console.log(before?'Full':'Kept',completed+'/'+rows.length,key,
          ((Date.now()-started)*.001/completed).toFixed(2),'seconds per frame');
    }
  }
  await collect(true);
  await collect(false);
  if(report.count!==rows.length||report.pixels!==rows.reduce((sum,r)=>sum+(r.square?672*672:1200*800),0))
    throw Error('Incomplete retained comparison');
  const data=JSON.stringify(report,null,2)+'\n';
  writeFileSync(scratch+'retained_frames_'+report.mode+'.json',data);
  writeFileSync(scratch+'retained_frames.json',data);
  console.log(report.count,'frame pairs',report.pixels,'pixels, unequal frames',report.mismatched);
  if(report.mismatched.length){
    await collect(true,true);
    await collect(false,true);
    throw Error('Visible difference in '+report.mismatched.join(' '));
  }
}
