/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Local, offline Chrome process. Only the private child pipe accepts commands.
import {spawn} from 'node:child_process';
import {existsSync, mkdirSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import {meter, sample, inspect} from './profile.mjs';

const device = process.argv.includes('--device');
const cyan = process.argv.includes('--cyan');
if(device && process.argv.length!==3)throw Error('Use --device alone for hardware measurements');
const diagnose = process.argv.includes('--diagnose');
const enclosure = process.argv.includes('--enclosure');
if(enclosure && (process.argv.includes('--profile')||diagnose))
  throw Error('Run --enclosure separately from --profile or --diagnose');
const profile = process.argv.includes('--profile') || diagnose || enclosure;
if(cyan && profile)throw Error('Run --profile against the review packet');
const scratch = fileURLToPath(new URL('./_renders/', import.meta.url));
mkdirSync(scratch, {recursive:true});
const chrome = process.env.CHROME_EXE || 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe';
const child = spawn(chrome, [
  '--headless=new', '--disable-background-networking', '--disable-extensions',
  '--no-first-run', '--no-default-browser-check', '--remote-debugging-pipe',
  '--user-data-dir=' + scratch + (device?'deviceStudio':'studio'),
  ...(device?['--enable-gpu']:['--use-angle=swiftshader','--enable-unsafe-swiftshader']), 'about:blank'
], {windowsHide:true, stdio:['ignore','ignore','ignore','pipe','pipe']});

child.on('error',err=>{throw err});
child.on('exit',code=>{if(pending.size)throw Error('Browser exited '+code)});
const pending = new Map(), errors = [];
let id = 0, sessionId, buffer = '';
function send(method, params={}) {
  return new Promise((resolve,reject) => {
    const request = {id:++id, sessionId, method, params};
    pending.set(id, {resolve,reject});
    child.stdio[3].write(JSON.stringify(request) + '\0');
  });
}
child.stdio[4].setEncoding('utf8').on('data', data => {
  const messages = (buffer + data).split('\0');
  buffer = messages.pop();
  for (const line of messages) {
    const {id, result, error, method, params} = JSON.parse(line);
    const response = pending.get(id);
    if (response) {
      pending.delete(id);
      if (error) response.reject(new Error(error.message));
      else response.resolve(result);
    }
    if (method === 'Runtime.exceptionThrown') errors.push(params.exceptionDetails.exception?.description);
    if (method === 'Log.entryAdded' && params.entry.level === 'error') errors.push(params.entry.text);
    if (method === 'Network.requestWillBeSent' && !/^(file|data|blob):/.test(params.request.url))
      errors.push('Unexpected network request ' + params.request.url);
  }
});
async function evaluate(expression) {
  const reply = await send('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
  if (reply.exceptionDetails) throw new Error(reply.exceptionDetails.exception?.description);
  return reply.result.value;
}
const click = css => evaluate('document.querySelector(' + JSON.stringify(css) + ').click()');
const size = (width,height) => send('Emulation.setDeviceMetricsOverride',
  {width,height,deviceScaleFactor:1,mobile:false});
async function screenshot(name) {
  await sleep(350);
  const snap = await send('Page.captureScreenshot', {format:'png'});
  writeFileSync(scratch + name + '.png',Buffer.from(snap.data,'base64'));
}

const timeout = setTimeout(() => {child.kill(); throw Error('Timed out waiting for Chrome')},profile?900000:420000);
session: try {
  const target = await send('Target.createTarget', {url:'about:blank'});
  ({sessionId} = await send('Target.attachToTarget', {...target,flatten:true}));
  for (const name of ['Page','Runtime','Network','Log']) await send(name + '.enable');
  await send('Network.emulateNetworkConditions',
    {offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  const frame = 'document.getElementById("gl-canvas")';
  async function open(url){
    await size(1550,1070);
    await send('Page.navigate',{url:url.href});
    for(let n=0; n<150; n++) {
      await sleep(400);
      if(errors.length) throw Error(errors.join(' / '));
      if(await evaluate('Number(document.querySelector("canvas")?.dataset.loaded||0)>=21')) return;
    }
    throw Error('Missing textures');
  }
  async function studio(){
    await evaluate('document.body.classList.add("studio")');
    await size(1200,800);
    await evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
  }
  const packet=new URL(cyan?'_renders/cyan.html':'review_packet.html',import.meta.url);
  if(device){
    // Use Chrome's default hardware path, without overriding driver policy.
    // Leave the controlled SwiftShader captures and evidence unchanged.
    const base=new URL('_renders/archive/042b780/review_packet.html',import.meta.url);
    if(!existsSync(base))throw Error('Archive the original P-11 review packet first');
    await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+meter.toString()+')()'});
    const deviceSamples={original:[],current:[]};
    for(const order of [['original','current'],['current','original'],['original','current']]){
      for(const name of order){
        await send('Page.navigate',{url:'about:blank'});
        await open(name==='original'?base:packet);
        await studio();
        const run=await sample(evaluate);
        if(String(run.viewport)!=='1200,800'||errors.length)throw Error(errors.join(' / ')||'Device viewport');
        console.log(name,run);
        deviceSamples[name].push(run);
        if(/swiftshader|warp|microsoft basic render|unknown|llvmpipe/i.test(run.renderer)){
          throw Error('A hardware WebGL path was not available on this adapter');
        }
      }
    }
    writeFileSync(scratch+'device.json',JSON.stringify(deviceSamples,null,2)+'\n');
    break session;
  }
  let original=null;
  if(profile){
    await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+meter.toString()+')()'});
    const baseline=new URL('_renders/archive/042b780/review_packet.html',import.meta.url);
    if(!diagnose&&!enclosure&&existsSync(baseline)){
      await open(baseline);
      await studio();
      original=await sample(evaluate);
      console.log('Original',original);
    }
    packet.hash='diagnostic';
  }
  await open(packet);
  const keys=await evaluate('Array.from(document.querySelectorAll("[data-cam]"),b=>b.dataset.cam)');
  console.log(keys,await evaluate(frame+'.dataset.loaded'));
  if(!cyan) await screenshot('packet');
  for(const seat of [0,1]){
    await click('[data-station="'+seat+'"]');
    const count=await evaluate('document.querySelectorAll(".ctrl-row").length');
    console.log("Seat",seat,count);
    if(count<100) throw Error('Seat filter');
  }
  await click('[data-station=null]');
  await studio();
  const capture=async (key,axis=false)=>{
    await evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
    const data=await evaluate('(()=>{const canvas='+frame+'; const g=canvas.getContext("webgl2");const p=g.getParameter(g.CURRENT_PROGRAM);const proj=g.getUniform(p,g.getUniformLocation(p,"u_proj"));return [g.getError(),360/Math.PI*Math.atan(1/proj[5]),proj[14]/(proj[10]-1),canvas.toDataURL().split(",")[1]]})()');
    const wide=key==='pilot_enclosure'||key==='rear_enclosure';
    if(data[0] || (axis?Math.abs(data[1]-18)>.01:wide?Math.abs(data[1]-84)>.01:data[1]<49.99 || data[1]>58.01) || data[2]>.005)
      throw Error(data.slice(0,3));
    writeFileSync(scratch+(cyan?'cyan_':'web_')+key+'.png',Buffer.from(data[3],'base64'));
    console.log(key,data.slice(0,3));
  };
  const wanted = process.argv.slice(2).filter(k=>k!=='--cyan');
  if(profile){
    await inspect({original,evaluate,click,size,scratch,diagnose,enclosure});
    await size(1200,800);
  }
  for(const key of keys){
    if(wanted.length&&!wanted.includes(key)) continue;
    await click('[data-cam="'+key+'"]');
    await capture(key);
    if(key==='mount'||key==='aft_mount'){
      const lamp=(key==='mount'?'':'rear_')+'gear_warning_lamp';
      await click('[data-cid="'+lamp+'"] button:last-child');
      await capture(key+'_lit');
      await click('#btn-reset-controls');
    }
    if(key==='aoa'||key==='instructor_aoa'){
      for (const lens of ['slow','onspeed','fast']){
        const lamp=(key==='aoa'?'':'rear_')+'aoa_'+lens+'_lamp';
        await click('[data-cid="'+lamp+'"] button:last-child');
      }
      await capture(key+'_lit');
      await click('#btn-reset-controls');
    }
    const guard={fuel:"fuel_shutoff_l_guard",rear_left:"rear_comm_nav_override_guard"}[key];
    if(guard) {
      await click('[data-cid="'+guard+'"] button:last-child');
      await capture(key+'_open');
    }
    const slide={canopy:'tandem_canopy',hero:'tandem_canopy',power:'rear_throttle_r',grip:'rear_stick_pitch_roll',
      keeper:'tandem_canopy',actuator:'tandem_canopy'}[key];
    if(slide){
      await evaluate('(()=>{const el=document.querySelector(\'[data-cid="'+slide+'"] input\');el.value=100;el.dispatchEvent(new Event("input"));})()');
      await capture(key+'_travel');
      if(key==='power' && !await evaluate('document.querySelector("[data-cid=front_throttle_r] input").value==="100"')) throw Error('throttle link');
    }
    if(slide||guard) await click('#btn-reset-controls');
    if(key==='pilot_footwell'||key==='rear_footwell'){
      const seat=key.startsWith('rear')?'rear':'front';
      for(const [value,label] of [[100,'travel'],[0,'back']]){
        for(const [id,pct] of [['rudder_pedal_l',value],['toe_brake_l',100]]){
          const selector='[data-cid="'+seat+'_'+id+'"] input';
          await evaluate('(()=>{const el=document.querySelector('+JSON.stringify(selector)+');el.value='+pct+';el.dispatchEvent(new Event("input"));})()');
        }
        await capture(key+'_'+label);
      }
      await click('#btn-reset-controls');
    }
    if(key==='placard'||key==='lever'){
      await click('[data-cid="'+(key==='lever'?'rear_':'')+'canopy_lever"] button:last-child');
      await capture(key+'_open');
      await click('#btn-reset-controls');
    }
    if(key==='gear'){
      await click('[data-cid=rear_gear_handle] button:last-child');
      await capture('gear_up');
      await click('#btn-reset-controls');
    }
    if(key==='rear_left'){
      await click('[data-cid=rear_radar_recon_override_guard] button:last-child');
      await capture('radar_override');
      await click('#btn-reset-controls');
    }
  }
  if(wanted.includes('verify')){
    for(const offset of [-32,0,32]){
      await click('[data-optic="'+offset+'"]');
      await click('[data-sight="2"]');
      await capture('optic_'+offset+'_grid',true);
      await click('[data-sight="1"]');
      await capture('optic_'+offset+'_infinity',true);
    }
    await click('[data-sight="0"]');
    await capture('optic_off',true);
    await click('[data-sight="1"]');
    await click('[data-cam="pilot"]');
  }
  const modal = await evaluate('!document.getElementById("quick-compare").hidden');
  if (wanted.includes('verify') && !modal) throw Error('Comparison missing');
  if(modal){
    await evaluate('document.body.classList.remove("studio")');
    await size(1540,1040);
    await click('#quick-compare');
    for(const key of ['pilot','wso','hero','groove']){
      await click('[data-pair="'+key+'"]');
      await sleep(200);
      if(!await evaluate('document.querySelector("dialog").open && Array.from(document.querySelectorAll("#pair img")).every(im=>im.naturalWidth===1200)')) throw Error('Modal '+key);
      if(key==='wso') await screenshot('comparison');
    }
    await click('#close-large');
  }
  const before=await evaluate(frame+'.toDataURL()');
  await send('Input.dispatchKeyEvent',{type:'keyDown',code:'KeyW',key:'w'});
  await sleep(450);
  await send('Input.dispatchKeyEvent',{type:'keyUp',code:'KeyW',key:'w'});
  if(before===await evaluate(frame+'.toDataURL()')) throw Error('Free flight');
  if(errors.length) throw Error(errors.join(' / '));
} finally {
  clearTimeout(timeout);
  child.kill();
}
