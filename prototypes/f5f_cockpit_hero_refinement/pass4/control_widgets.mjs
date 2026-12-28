// SPDX-License-Identifier: LGPL-3.0-only
// Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
// Exercise the unchanged file in an isolated local Chrome session using
// the P11 test transport. No connection to an existing browser or port.
import {spawn} from 'node:child_process';
import {readFileSync,writeFileSync,mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';
import {createHash} from 'node:crypto';
const root=fileURLToPath(new URL('../',import.meta.url));
const file=join(root,'review_packet.html'),dir=join(root,'evidence','p4controls');
const hash=()=>createHash('sha256').update(readFileSync(file)).digest('hex');
const digest=hash();
const scratch=mkdtempSync(join(tmpdir(),'ocs-f5-controls-'));
const child=spawn(process.env.CHROME_EXE||'C:/Program Files/Google/Chrome/Application/chrome.exe',[
 '--headless=new','--disable-background-networking','--disable-extensions','--no-first-run',
 '--no-default-browser-check','--remote-debugging-pipe','--user-data-dir='+scratch,'about:blank'
],{windowsHide:true,stdio:['ignore','ignore','ignore','pipe','pipe']});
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

async function exercise(){
  const q=s=>document.querySelector(s);
  const row=id=>q('[data-cid="'+id+'"]');
  const btn=(id,i=0)=>row(id).querySelectorAll("button")[i];
  function ok(x,msg){if(!x)throw Error(msg);}
  const active=b=>b.classList.contains('active');
  const search=s=>{const a=q('.ctrl-search');a.value=s;a.dispatchEvent(new Event('input'));};
  const press=(id,i=0)=>{const b=btn(id,i);ok(!b.disabled,id+' disabled');b.click();};
  function slide(id,n) {
    const el=row(id).querySelector('input'); el.value=String(n);
    el.dispatchEvent(new Event('input')); el.dispatchEvent(new Event('change'));
  }
  const ids=[...document.querySelectorAll('.ctrl-row')].map(r=>r.dataset.cid);
  ok(ids.length===456 && new Set(ids).size===456,'All binding widgets');
  for(const id of ids)ok(row(id).querySelector("button,input"),id);
  const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const report={rows:ids.length,operations:[],browser:navigator.userAgent};
  for(const pre of ['','rear_']){
    for(const [s,v] of [['adi_pitch_trim_knob',25],['airspeed_index_knob',42],['cabin_air_azimuth',14]]){
      const id=pre+s;
      slide(id,v);ok(row(id).textContent.includes(v+'%'),id);
      ok(row(id).textContent.includes('local Z'),id+' shaft');
      report.operations.push(id);
    }
    const [h,t,j]=['handle','twist','release'].map(k=>pre+'drag_chute_'+k);
    ok(btn(t,1).disabled&&btn(j).disabled,'cam must start locked');
    press(h,1);ok(active(btn(h,1))&&!btn(t,1).disabled&&btn(j).disabled,'first pull');
    press(t,1);ok(btn(h).disabled&&!btn(j).disabled,'release armed');
    press(j);ok(btn(t).disabled&&active(btn(j)),'second pull');
    await sleep(320);
    ok(!btn(t).disabled&&!active(btn(j)),'release spring');
    press(t,0);press(h,0);ok(btn(t).disabled&&active(btn(h,0)),'stowed');
    report.operations.push(h,t,j);
    const guard=pre+'fuel_shutoff_l_guard',sw=pre+'fuel_shutoff_l_sw';
    press(guard,1);press(sw,0);ok(active(btn(sw,0))&&active(btn(guard,1)),'open and toggle');
    press(sw,1);press(guard,0);
    const k=pre+'uhf_preset_set_btn';
    press(k);ok(active(btn(k)),k);await sleep(340);ok(!active(btn(k)),k+' return');
    report.operations.push(guard,sw,k);
    const side=pre+'oxygen_supply_lever',o=pre+'oxygen_diluter_lever';
    ok(btn(o,0).disabled,'regulator interlock');press(side,1);
    press(o,0);ok(active(btn(o,0)),'regulator enabled');press(side,0);
    ok(active(btn(o,1))&&btn(o,0).disabled,'regulator reset');
    report.operations.push(side,o);
    const prefix=pre||"front_",trigger=prefix+"stick_trigger";
    for (const i of [0,1]) {
      press(trigger,i);ok(active(btn(trigger,i))&&!active(btn(trigger,1-i)),trigger);
      await sleep(270);ok(!active(btn(trigger,i)),trigger+' release');
    }
    const pull=pre+'stby_adi_pull_btn',knob=pre+'stby_adi_cage_knob';
    slide(knob,35);press(pull,1);
    ok(active(btn(pull)) && active(btn(pull,1)) && row(knob).querySelector('input').value==='47','latch');
    slide(knob,25);ok(row(knob).querySelector('input').value==='47','cage must hold');
    press(pull,1);ok(!active(btn(pull))&&!active(btn(pull,1))&&row(knob).querySelector('input').value==='35','release cage');
    const grip=prefix+'ejection_handgrip_',fire=prefix+'firing_trigger_l';
    ok(btn(fire).disabled,'stowed');
    slide(grip+'l',100);slide(grip+'r',0);
    ok(!btn(fire).disabled && ['l','r'].every(side=>row(grip+side).querySelector('input').value==='100'),'locked');
    report.operations.push(trigger,pull,knob,grip+'l',grip+'r',fire);
  }
  for(const [i,k] of ['RIPL','BOMB','SAFE','RKT/DISP'].entries()){
    slide('external_stores_knob',i);
    ok(row('external_stores_knob').textContent.includes(k),k);
  }
  press('cabin_temp_sw',2);ok(active(btn('cabin_temp_trim_sw',2)),'temperature gate');
  slide('front_throttle_l',45);slide('rear_throttle_l',4);
  ok(row('front_throttle_l').querySelector('input').value==='15','rear IDLE limit');
  slide('front_throttle_l',4);ok(row('rear_throttle_l').querySelector('input').value==='4','linked throttle');
  report.operations.push('external_stores_knob','cabin_temp_sw','front_throttle_l');
  q('#btn-reset-controls').click();ok(row('airspeed_index_knob').querySelector('input').value==='9','datum');
  search('drag_chute');ok(document.querySelectorAll('.ctrl-row').length===6,'filter');
  press('drag_chute_handle',1);ok(btn('rear_drag_chute_twist').disabled,'station separation');
  return report;
}
try {
  const target = await send('Target.createTarget',{url:'about:blank'});
  ({sessionId}=await send('Target.attachToTarget',{...target,flatten:true}));
  for(const domain of ['Runtime','Page','Log','Network'])await send(domain+'.enable');
  await send('Emulation.setDeviceMetricsOverride',{width:1560,height:990,deviceScaleFactor:1,mobile:false});
  await send('Page.navigate',{url:pathToFileURL(file).href});
  for(let j=0;j<120;j++){
    if(await evaluate("document.querySelectorAll('.ctrl-row').length===456"))break;
    if(errors.length)throw Error(errors.join('\n'));
    await sleep(250);
  }
  const log=await evaluate('('+exercise.toString()+')()');
  await sleep(400);
  const shot=await send('Page.captureScreenshot',{format:'png'});
  if(errors.length||hash()!==digest)throw Error(JSON.stringify(errors));
  const pixels=Buffer.from(shot.data,'base64');
  writeFileSync(join(dir,'packet.png'),pixels);
  log.packet=digest;log.screenshot=createHash('sha256').update(pixels).digest('hex');
  writeFileSync(join(dir,'chrome.json'),JSON.stringify(log,null,2)+'\n');
  console.log(log.rows,log.operations.length,log.packet);
} finally {
  sessionId=undefined; await send('Browser.close');
  console.log('Isolated session',scratch);
}
