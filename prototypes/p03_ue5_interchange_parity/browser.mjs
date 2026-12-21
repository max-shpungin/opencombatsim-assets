/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Local, offline Edge process. Only the private child pipe accepts commands.
import {spawn} from 'node:child_process';
import {mkdirSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';

const scratch = fileURLToPath(new URL('./_renders/', import.meta.url));
mkdirSync(scratch, {recursive:true});
const edge = process.env.EDGE_EXE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const child = spawn(edge, [
  '--headless=new', '--disable-background-networking', '--disable-extensions',
  '--no-first-run', '--no-default-browser-check', '--remote-debugging-pipe',
  '--user-data-dir=' + scratch + 'edge', '--use-angle=swiftshader',
  '--enable-unsafe-swiftshader', 'about:blank'
], {windowsHide:true, stdio:['ignore','ignore','ignore','pipe','pipe']});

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

const timeout = setTimeout(() => {child.kill(); throw Error('Timed out waiting for Edge')},90000);
try {
  const target = await send('Target.createTarget', {url:'about:blank'});
  ({sessionId} = await send('Target.attachToTarget', {...target,flatten:true}));
  for (const name of ['Page','Runtime','Network','Log']) await send(name + '.enable');
  await send('Network.emulateNetworkConditions',
    {offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await size(1440,940);
  const test = process.argv.includes('--test');
  const page = test ? './review_packet.html' : '../p02_f5e_gear_flap_panel/review_packet.html';
  await send('Page.navigate',{url:new URL(page,import.meta.url).href});
  await sleep(1500);
  if (!test) {
    // Use the inherited P-02 viewer unchanged. Fix the drawing buffer size before
    // selecting its Noon cameras so a 50 degree vertical field spans both slots.
    await evaluate(`(() => {
      const canvas = document.getElementById('gl-canvas');
      if (!canvas.getContext('webgl2')) throw Error('WebGL2 unavailable');
      Object.assign(canvas.style,{position:'fixed',left:0,top:0,width:'960px',height:'800px'});
      document.querySelector('[data-light=noon]').click();
    })()`);
    await sleep(900);
    for (const name of ['gear','groove','hero']) {
      await click('[data-cam='+name+']');
      await sleep(600);
      const frame = await evaluate(`(() => {
        const c = document.getElementById('gl-canvas');
        if (c.width!==960 || c.height!==800 || c.getContext('webgl2').getError())
          throw Error('WebGL2 frame failed '+c.width+'x'+c.height);
        return c.toDataURL('image/png').split(',')[1];
      })()`);
      writeFileSync(scratch + 'web_' + name + '.png', Buffer.from(frame,'base64'));
      console.log('WebGL2',name,frame.length);
    }
  } else {
    async function verify(expression) {
      if (!await evaluate(expression)) throw Error('Failed offline check ' + expression);
    }
    await verify('!document.querySelector("select") && document.querySelector("meta[http-equiv=Content-Security-Policy]") !== null');
    await verify('document.body.scrollWidth <= innerWidth && document.querySelector("#pass").textContent.includes("95")');
    await screenshot('desktop');
    for (const view of ['gear','hero','groove']) {
      await click('[data-view='+view+']');
      await verify(`Promise.all(Array.from(document.querySelectorAll('#pair img'),async image=>{
        await image.decode(); return image.naturalWidth===960 && image.naturalHeight===800;
      })).then(values=>values.every(Boolean))`);
    }
    await click('#wipe');
    await evaluate('const bar=document.querySelector("#slider input");bar.value=35;bar.dispatchEvent(new Event("input"));');
    await verify('getComputedStyle(document.querySelector("#pair")).getPropertyValue("--split")==="35%"');
    await screenshot('wipe');
    await click('#wipe');
    await click('[data-page=audit]');
    await click('summary');
    await verify('document.querySelectorAll("#fields tbody tr").length===22');
    await screenshot('checks');
    await click('[data-page=blockout]');
    await verify('document.querySelectorAll("#controls-list .ctrl-row").length===10');
    await screenshot('live');
    await click('[data-cam=pilot]');
    await click('[data-tab=meta]');
    await verify('document.getElementById("gl-canvas").getContext("webgl2").getError()===0');
    await click('[data-page=compare]');
    await size(390,844);
    await screenshot('mobile');
    await verify('document.body.scrollWidth <= innerWidth');
    console.log('Verified six offline captures, wipe, 22 metadata rows, WebGL2 blockout and mobile layout.');
  }
  if (errors.length) throw Error(errors.join('\n'));
} finally {
  clearTimeout(timeout);
  await send('Browser.close').catch(() => child.kill());
}
