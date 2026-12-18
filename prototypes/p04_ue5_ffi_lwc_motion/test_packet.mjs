/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {mkdirSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {setTimeout as delay} from 'node:timers/promises';

const scratch = fileURLToPath(new URL('_renders/',import.meta.url));
mkdirSync(scratch,{recursive:true});
const browser = spawn(process.env.EDGE_EXE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',[
  '--headless=new','--disable-background-networking','--no-first-run','--disable-extensions',
  '--remote-debugging-pipe','--user-data-dir='+scratch+'p04-edge','--use-angle=swiftshader',
  '--enable-unsafe-swiftshader','about:blank'
],{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});
const calls = new Map(), errors = [];
let seq = 0, sessionId, stream = '';
function rpc(method,params={}) {
  const id = ++seq;
  return new Promise((resolve,reject)=>{
    calls.set(id,{resolve,reject});
    browser.stdio[3].write(JSON.stringify({method,params,sessionId,id})+'\0');
  });
}
browser.stdio[4].setEncoding('utf8').on('data',chunk=>{
  const parts = (stream+chunk).split('\0');
  stream = parts.pop();
  for (const part of parts) {
    const {id,method,params,error,result} = JSON.parse(part);
    if (calls.has(id)) {
      const job = calls.get(id);
      calls.delete(id);
      if (error) job.reject(Error(error.message)); else job.resolve(result);
    }
    if (method==='Runtime.exceptionThrown') errors.push(params.exceptionDetails.exception?.description);
    if (method==='Log.entryAdded' && params.entry.level==='error') errors.push(params.entry.text);
    if (method==='Network.requestWillBeSent' && !/^(file|data|blob):/.test(params.request.url))
      errors.push('External request '+params.request.url);
  }
});
const timeout = setTimeout(()=>{browser.kill();throw Error('Offline test timeout')},90000);
async function evaluate(expression) {
  const r = await rpc('Runtime.evaluate',{expression,returnByValue:true});
  assert.ok(!r.exceptionDetails,r.exceptionDetails?.exception?.description);
  return r.result.value;
}
const click = selector=>evaluate('document.querySelector('+JSON.stringify(selector)+').click()');
const viewport = (width,height)=>rpc('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
async function snapshot(name) {
  await delay(400);
  assert.ok(await evaluate('document.body.scrollWidth<=innerWidth'),name+' overflows');
  const shot = await rpc('Page.captureScreenshot',{format:'png'});
  writeFileSync(scratch+name+'.png',Buffer.from(shot.data,'base64'));
}
try {
  const {targetId} = await rpc('Target.createTarget',{url:'about:blank'});
  sessionId = (await rpc('Target.attachToTarget',{targetId,flatten:true})).sessionId;
  for (const domain of ['Page','Network','Log','Runtime']) await rpc(domain+'.enable');
  await rpc('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await viewport(1360,964);
  await rpc('Page.navigate',{url:new URL('review_packet.html',import.meta.url).href});
  await delay(900);
  assert.deepEqual(errors,[]);
  assert.ok(await evaluate('!document.querySelector("select") && document.querySelector("meta[http-equiv=Content-Security-Policy]").content.includes("sha256-")'));
  assert.ok(await evaluate('document.querySelector("#verdict").textContent.includes("4 of 4")'));
  await snapshot('motion');
  for (const mode of ['recorded','live']) {
    await click('[data-mode='+mode+']');
    for (const hz of [90,120]) {
      await click('[data-hz="'+hz+'"]');
      assert.equal(await evaluate('+document.querySelector("#frame").max'),6*hz);
      await click('#slowest');
      assert.equal(await evaluate('document.querySelector("#fields dd:nth-of-type(5)").textContent'),
                   await evaluate('document.querySelectorAll("#times b")[2].textContent'));
      await evaluate('{ const s=document.querySelector("#frame");s.value=s.max;s.dispatchEvent(new Event("input")) }');
      assert.equal(await evaluate('document.querySelector("#elapsed").textContent'),'6.000 s');
      await click('#back');
      assert.equal(await evaluate('+document.querySelector("#frame").value'),6*hz-1);
    }
  }
  await click('[data-page=audit]');
  assert.equal(await evaluate('document.querySelectorAll("#audit tbody tr").length'),8);
  await snapshot('checks');
  await click('summary');
  assert.equal(await evaluate('JSON.parse(document.getElementById("source").textContent).ffi.interpolation_calls'),2524);
  await click('[data-page=context]');
  await snapshot('blockout');
  await click('[data-cam=pilot]');
  assert.equal(await evaluate('document.querySelectorAll("#controls-list .ctrl-row").length'),10);
  assert.equal(await evaluate('document.getElementById("gl-canvas").getContext("webgl2").getError()'),0);
  await click('[data-page=motion]');
  await viewport(390,844);
  await snapshot('mobile');
  await click('[data-page=audit]');
  await snapshot('mobile-checks');
  assert.deepEqual(errors,[]);
  console.log('Offline packet passed all four trace selections, frame controls, peak lookup, tables, JSON, WebGL2 and responsive layout.');
} finally {
  clearTimeout(timeout);
  await rpc('Browser.close').catch(()=>browser.kill());
}
