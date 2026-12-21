/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';

const file = name => fileURLToPath(new URL(name, import.meta.url));
const trace = JSON.parse(readFileSync(file('switch_roundtrip_trace.json')));
mkdirSync(file('_renders'), {recursive:true});
const browser = spawn(process.env.CHROME_EXE || 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe', [
  '--headless=new', '--no-first-run', '--disable-background-networking', '--disable-extensions',
  '--user-data-dir=' + file('_renders/p05-chrome'), '--remote-debugging-pipe', '--use-angle=swiftshader',
  '--enable-unsafe-swiftshader', 'about:blank'
], {windowsHide:true, stdio:['ignore','ignore','pipe','pipe','pipe']});
let lastLog = '';
browser.stderr.on('data', chunk => { lastLog = (lastLog + chunk).slice(-900); });

let serial = 0, sessionId, buffer = '';
const replies = new Map(), errors = [];
const timeout = setTimeout(() => { browser.kill(); throw Error('Browser test timed out at request ' + serial + ' ' + lastLog); }, 90000);
browser.on('exit', code => {
  for (const job of replies.values()) job.reject(Error('Browser exit ' + code + ' ' + lastLog));
});
function send(method, params = {}) {
  const id = ++serial;
  return new Promise((resolve, reject) => {
    replies.set(id, {resolve,reject});
    browser.stdio[3].write(JSON.stringify({id, sessionId, method, params}) + '\0');
  });
}
browser.stdio[4].setEncoding('utf8');
browser.stdio[4].on('data', chunk => {
  const messages = (buffer + chunk).split('\0');
  buffer = messages.pop();
  for (const message of messages) {
    const {id, result, error, method, params} = JSON.parse(message);
    if (id) {
      const job = replies.get(id);
      replies.delete(id);
      if (error) job.reject(Error(error.message)); else job.resolve(result);
    } else if (method === 'Runtime.exceptionThrown') errors.push(params.exceptionDetails.exception?.description);
    else if (method === 'Log.entryAdded' && params.entry.level === 'error') errors.push(params.entry.text);
    else if (method === 'Network.requestWillBeSent' && !/^(file|data):/.test(params.request.url))
      errors.push('Unexpected request ' + params.request.url);
  }
});
async function page(expression) {
  const answer = await send('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
  assert.ok(!answer.exceptionDetails, answer.exceptionDetails?.exception?.description);
  return answer.result.value;
}
const click = selector => page('document.querySelector('+JSON.stringify(selector)+').click()');
const size = (width,height) => send('Emulation.setDeviceMetricsOverride', {width,height,deviceScaleFactor:1,mobile:false});
async function screen(name) {
  await sleep(350);
  assert.ok(await page('document.documentElement.scrollWidth<=innerWidth'), name + ' overflow');
  const png = await send('Page.captureScreenshot', {format:'png'});
  writeFileSync(file('_renders/'+name+'.png'), Buffer.from(png.data, 'base64'));
}
try {
  const {targetId} = await send('Target.createTarget', {url:'about:blank'});
  sessionId = (await send('Target.attachToTarget', {targetId, flatten:true})).sessionId;
  for (const name of ['Page','Runtime','Log','Network']) await send(name+'.enable');
  await send('Network.emulateNetworkConditions', {offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await size(1380,1050);
  await send('Page.navigate', {url:new URL('review_packet.html',import.meta.url).href});
  for (let i=0; i<100 && !await page('document.querySelectorAll("#chart button").length===12'); ++i) await sleep(100);
  await sleep(1300);
  assert.deepEqual(errors, []);
  assert.deepEqual(await page('JSON.parse(document.querySelector("#trace").textContent)'), trace);
  assert.ok(await page('!document.querySelector("select") && document.querySelector("meta[http-equiv=Content-Security-Policy]").content.includes("sha256-")'));
  await screen('applied');
  const pixels = () => page('document.querySelector("canvas").toDataURL()');
  const down = await pixels();
  await click('[data-phase=queued]');
  await screen('queued');
  const up = await pixels();
  assert.ok(up !== down && up.length>15000, 'expected the WebGL pose to change');
  await click('[data-phase=before]');
  await sleep(300);
  assert.ok(up === await pixels(), 'early rotation or lamp change');
  for (const e of trace.events) {
    await click(e.trial ? '#chart button:nth-child('+e.trial+')' : '#miss');
    for (const phase of ['before','queued','applied']) {
      await click('[data-phase='+phase+']');
      assert.deepEqual(await page('[+document.querySelector("#sw").textContent,parseFloat(document.querySelector("#pitch").textContent),document.querySelectorAll(".lit").length]'),
        [e[phase].switch,e[phase].pitch_deg,e[phase].lit_mask ? 3 : 0]);
    }
  }
  await click('#prev');
  await click('#next');
  await click('[data-view=side]');
  await screen('side');
  await click('#evidence summary');
  assert.equal(await page('document.querySelectorAll("tbody tr").length'),13);
  await click('[data-view=front]');
  await size(390,844);
  await screen('mobile');
  await size(320,720);
  await screen('narrow');
  assert.equal(await page('document.querySelector("canvas").getContext("webgl2").getError()'),0);
  assert.deepEqual(errors, []);
  console.log('PASS offline: 39 states, WebGL before = queued, applied differs, 13 rows, JSON, CSP and three widths');
} finally {
  clearTimeout(timeout);
  if (browser.exitCode === null) await send('Browser.close').catch(() => browser.kill());
}
