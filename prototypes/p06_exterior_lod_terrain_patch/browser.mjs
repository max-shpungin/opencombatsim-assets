/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Capture and smoke-test a local file in a fresh, offline headless Edge profile.
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { writeFileSync, readFileSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import assert from 'node:assert/strict';

const file = path => fileURLToPath(new URL(path,import.meta.url));
const exe = process.env.EDGE_EXE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const proc = spawn(exe, ['--headless=new','--remote-debugging-pipe','--no-first-run',
  '--disable-extensions','--disable-background-networking','--no-default-browser-check',
  '--user-data-dir='+file('_renders/profile'),'--use-angle=swiftshader',
  '--enable-unsafe-swiftshader','about:blank'],
  {windowsHide:true,stdio:['ignore','ignore','ignore','pipe','pipe']});
const timer = setTimeout(()=>{proc.kill(); throw Error('Browser timeout');},90000);
const callbacks = new Map(), errors=[];
let seq=0, sessionId, partial='';
function call(method,params={}) {
  const id=++seq;
  return new Promise((resolve,reject)=>{
    callbacks.set(id,msg=>msg.error?reject(Error(msg.error.message)):resolve(msg.result));
    proc.stdio[3].write(JSON.stringify({method,params,sessionId,id})+'\0');
  });
}
proc.stdio[4].setEncoding('utf8').on('data',chunk=>{
  const lines=(partial+chunk).split('\0');
  partial=lines.pop();
  for(const line of lines){
    const msg=JSON.parse(line), {id,method,params}=msg;
    if(id){callbacks.get(id)?.(msg); callbacks.delete(id);}
    if(method==='Runtime.exceptionThrown')errors.push(params.exceptionDetails.exception?.description);
    if(method==='Log.entryAdded'&&params.entry.level==='error')errors.push(params.entry.text);
    if(method==='Network.requestWillBeSent'&&!/^(data:|file:)/.test(params.request.url))errors.push(params.request.url);
  }
});
async function run(expression){
  const v=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
  if(v.exceptionDetails)throw Error(v.exceptionDetails.exception?.description);
  return v.result.value;
}
const screenshot=async key=>{
  await delay(300);
  const shot=await call('Page.captureScreenshot',{format:'png'});
  writeFileSync(file('_renders/'+key+'.png'),Buffer.from(shot.data,'base64'));
};
const size=(width,height)=>call('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
const click=selector=>run("document.querySelector('"+selector+"').click()");
const capture=process.argv.includes('--capture');
try {
  const target=await call('Target.createTarget',{url:'about:blank'});
  sessionId=(await call('Target.attachToTarget',{...target,flatten:true})).sessionId;
  for(const api of ['Runtime','Page','Log','Network'])await call(api+'.enable');
  await call('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await size(1280,800);
  const url=new URL(capture?'_renders/capture.html':'review_packet.html',import.meta.url).href;
  await call('Page.navigate',{url});
  for(let i=0;i<80;i++){
    if(await run("document.readyState==='complete' && !!document.querySelector('#gl-canvas')"))break;
    await delay(150);
  }
  assert.deepEqual(errors,[]);
  if(capture){
    await run("window.ready.then(()=>true)");
    for(const key of Object.keys(JSON.parse(readFileSync(file('views.json'),'utf8')))){
      const png=await run("window.take('"+key+"')");
      assert(png.startsWith('data:image/png;base64,') && png.length>20000);
      writeFileSync(file('_renders/web_'+key+'.png'),Buffer.from(png.split(',')[1],'base64'));
      console.log('WebGL2',key,png.length);
    }
  } else {
    await delay(600);
    await screenshot('review');
    assert.equal(await run("document.querySelectorAll('select').length"),0);
    assert.equal(await run("document.querySelectorAll('#hinges input').length"),14);
    const results=new Set();
    for(let i=0;i<4;i++){
      await click('#lods button:nth-child('+(i+1)+')');
      await delay(260);
      const label=await run("document.getElementById('hud-metrics').textContent");
      assert(label.includes('LOD'+i),label);
      results.add(await run("document.querySelector('canvas').toDataURL().length"));
      console.log(label);
    }
    assert.equal(results.size,4);
    await screenshot('far');
    await click('[data-cam=side]');
    await screenshot('side');
    await run("const slider=document.querySelector('#hinges input');slider.value=slider.max;slider.dispatchEvent(new Event('input'))");
    await click('[data-cam=belly]');
    await click('[data-shade=wire]');
    await screenshot('belly');
    assert.equal(await run("document.querySelector('canvas').getContext('webgl2').getError()"),0);
    await click('#compare');
    for(const key of ['apron','threshold','corridor']){
      await click('[data-view='+key+']');
      assert(await run("Promise.all([...document.querySelectorAll('#pair img')].map(im=>im.decode())).then(()=>[...document.querySelectorAll('#pair img')].every(im=>im.naturalWidth===1280))"));
    }
    await screenshot('compare');
    await run("const wipe=document.querySelector('#wipe');wipe.value=75;wipe.dispatchEvent(new Event('input'))");
    assert.match(await run("getComputedStyle(document.querySelector('#web')).clipPath"),/25%/);
    await click('[data-mode=split]');
    await click('[data-view=apron]');
    await screenshot('split');
    await click('#inspect');
    await size(390,844);
    await click('[data-cam=hero]');
    await click('[data-shade=pbr]');
    await screenshot('mobile');
    assert(await run("document.documentElement.scrollWidth<=innerWidth"));
  }
  assert.deepEqual(errors,[]);
  console.log('Offline browser pass');
}finally{
  clearTimeout(timer);
  await call('Browser.close');
}
