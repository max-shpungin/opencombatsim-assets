/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Local, offline Chrome process. Only the private child pipe accepts commands.
import {spawn} from 'node:child_process';
import {existsSync, mkdirSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import {meter, sample, inspect} from './profile.mjs';
import {verifyInstruments,verifySelections} from './instrument_checks.mjs';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';

const device = process.argv.includes('--device');
const secondaryTrial=process.argv.includes('--light-trial');
const pointerWells=process.argv.includes('--needle-wells');
const retainedGPU=process.argv.includes('--retained-gpu');
const gpuFixture=process.argv.includes('--gpu-fixture');
const cyan = process.argv.includes('--cyan');
const args=process.argv.slice(2);
if(args.includes('--hatch-diffuse')){
  const mode=['--surfaces','--gpu-fixture','--hatch-diffuse'];
  if(args.includes('--match-preview'))mode.push('--match-preview');
  if(args.length!==mode.length||!mode.every(x=>args.includes(x))||process.env.P11_SAMPLE)
    throw Error('Use --surfaces --gpu-fixture --hatch-diffuse with optional --match-preview');
}
const allCameras=args.includes('--all-cameras');
const cameraReplay=allCameras&&gpuFixture&&args.includes('--match-preview');
if(allCameras&&args.length!==1+Number(gpuFixture)+Number(cameraReplay))
  throw Error('Use --all-cameras alone or with --gpu-fixture and optional --match-preview');
const cameraFixture=gpuFixture&&(cyan||allCameras);
const comparePacked = retainedGPU||process.argv.includes('--retained');
const guardEdges = process.argv.includes('--guard-edges');
if(guardEdges && process.argv.length!==3)throw Error('Use --guard-edges separately');
if(comparePacked && process.argv.length!==3)throw Error('Use --retained or --retained-gpu separately');
if(device && process.argv.length!==3)throw Error('Use --device alone for hardware measurements');
const diagnose = process.argv.includes('--diagnose');
const enclosure = process.argv.includes('--enclosure');
const checks = process.argv.includes('--instrument-check');
const layout = process.argv.includes('--layout');
const instruments = checks||process.argv.includes('--instruments');
const inspection=layout||instruments||enclosure;
const hardwareProbe=retainedGPU||cameraFixture||(gpuFixture&&
  (inspection||process.argv.includes('--surfaces')||secondaryTrial||pointerWells));
if(gpuFixture&&!hardwareProbe)throw Error('Name a GPU fixture, for example --all-cameras --gpu-fixture');
if(cameraFixture&&args.length!==2+Number(cameraReplay))throw Error('Use --cyan or --all-cameras with --gpu-fixture');
if((layout||instruments||(enclosure&&gpuFixture))&&process.argv.length!==3+Number(gpuFixture))
  throw Error('Use one inspection option, optionally with --gpu-fixture');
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
  '--user-data-dir=' + scratch + (device?'deviceStudio':guardEdges?'edgeStudio':'studio'),
  ...(device||hardwareProbe?['--enable-gpu']:['--use-angle=swiftshader','--enable-unsafe-swiftshader']), 'about:blank'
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
async function readAdapter(){
  const device=await evaluate('('+function(){
    const g=document.querySelector('#gl-canvas').getContext('webgl2');
    const ext=g.getExtension('WEBGL_debug_renderer_info');
    return {renderer:ext?g.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown',
      version:g.getParameter(g.VERSION),browser:navigator.userAgent};
  }.toString()+')()');
  if(hardwareProbe&&/swiftshader|warp|microsoft basic render|unknown|llvmpipe|software rasterizer/i.test(device.renderer))
    throw Error('Hardware comparison requested but unavailable: '+device.renderer);
  console.log('Renderer',device.renderer);
  return device;
}
const click = css => evaluate('document.querySelector(' + JSON.stringify(css) + ').click()');
const size = (width,height) => send('Emulation.setDeviceMetricsOverride',
  {width,height,deviceScaleFactor:1,mobile:false});
async function screenshot(name) {
  await sleep(350);
  const snap = await send('Page.captureScreenshot', {format:'png'});
  writeFileSync(scratch + name + '.png',Buffer.from(snap.data,'base64'));
}

// A full run now renders more than 430 views in software. This watchdog
// bounds the batch only. Keep the texture load and motion checks separate.
const timeout = setTimeout(() => {child.kill(); throw Error('Timed out waiting for Chrome')},
  (comparePacked?5:profile?2:3)*3600000);
session: try {
  const target = await send('Target.createTarget', {url:'about:blank'});
  ({sessionId} = await send('Target.attachToTarget', {...target,flatten:true}));
  for (const name of ['Page','Runtime','Network','Log']) await send(name + '.enable');
  await send('Network.emulateNetworkConditions',
    {offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  const frame = 'document.getElementById("gl-canvas")';
  // The original comparison packet loads 21 images. Only that exact
  // archived file may use the earlier contract, even in the device runs.
  const baseline=new URL('_renders/archive/042b780/review_packet.html',import.meta.url);
  const originalSHA='faf3d242e7c9a5889b4e2998b4bbf24055fac5f16976577ad86a9472670baced';
  async function open(url){
    const archived=url.href===baseline.href;
    if(archived && createHash('sha256').update(readFileSync(url)).digest('hex')!==originalSHA)
      throw Error('The archived 042b780 packet has changed');
    const expected=archived?21:24;
    await size(1550,1070);
    await send('Page.navigate',{url:url.href});
    let loaded=0;
    for(let n=0; n<150; n++) {
      await sleep(400);
      if(errors.length) throw Error(errors.join(' / '));
      loaded=await evaluate('Number(document.getElementById("gl-canvas")?.dataset.loaded||0)');
      if(loaded===expected) {
        if(!archived){
          const file=url.pathname.endsWith('/previsibility.html')?'_renders/before_visibility.glb':
            url.pathname.endsWith('/solid_needles.html')?'_renders/before_needles.glb':'f5f_2seat.glb';
          const model=createHash('sha256').update(readFileSync(new URL(file,import.meta.url))).digest('hex');
          if(await evaluate(frame+'.dataset.modelHash')!==model)throw Error('Browser decoded GLB differs from '+file);
        }
        return;
      }
      if(loaded>expected) break;
    }
    throw Error('Loaded '+loaded+' of '+expected+' textures from '+url.href);
  }
  async function studio(){
    await evaluate('document.body.classList.add("studio")');
    await size(1200,800);
    await evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
  }
  if(guardEdges||secondaryTrial){
    const {protect}=await import('./sample_guards.mjs');
    await protect({scratch,evaluate,errors,trial:secondaryTrial});
    break session;
  }
  if(comparePacked){
    const {retained}=await import('./retained_views.mjs');
    await retained({scratch,send,open,studio,size,evaluate,errors,retainedGPU,readAdapter});
    break session;
  }
  if(pointerWells){
    const {compareWells}=await import('./compare_wells.mjs');
    await compareWells({scratch,send,open,studio,evaluate,errors,hardwareProbe});
    break session;
  }
  const packet=new URL(cyan?'_renders/cyan.html':'review_packet.html',import.meta.url);
  if(process.argv.includes('--surfaces')){
    const {verifySurfaces}=await import('./surface_checks.mjs');
    const options=JSON.parse(process.env.P11_SAMPLE||'{}');
    if(options.tag)packet.pathname=packet.pathname.replace(/review_packet.html$/,'_renders/p5bench/transport.html');
    packet.hash='diagnostic';
    if(process.argv.includes('--fallback')){
      // Simulate the absence of float render targets only. Never use
      // this capability restriction for standard or timing comparisons.
      await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+function(){
        const p=WebGL2RenderingContext.prototype,get=p.getExtension;
        p.getExtension=function(name){
          return name==='EXT_color_buffer_float'?null:get.call(this,name);
        };
      }.toString()+')()'});
    }
    await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+meter.toString()+')()'});
    await open(packet);
    await studio();
    await verifySurfaces({evaluate,scratch,errors,packet,options,hardwareProbe,size});
    break session;
  }
  if(device){
    // Use Chrome's default hardware path, without overriding driver policy.
    // Leave the controlled SwiftShader captures and evidence unchanged.
    if(!existsSync(baseline))throw Error('Archive the original P-11 review packet first');
    await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+meter.toString()+')()'});
    const deviceSamples={original:[],current:[]};
    for(const order of [['original','current'],['current','original'],['original','current']]){
      for(const name of order){
        await send('Page.navigate',{url:'about:blank'});
        await open(name==='original'?baseline:packet);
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
    if(!diagnose&&!enclosure&&existsSync(baseline)){
      await open(baseline);
      await studio();
      original=await sample(evaluate);
      console.log('Original',original);
    }
    packet.hash='diagnostic';
  }
  if(instruments)packet.hash='diagnostic';
  await open(packet);
  const adapter=(inspection&&gpuFixture)||cameraFixture?await readAdapter():null;
  const keys=await evaluate('Array.from(document.querySelectorAll("[data-cam]"),b=>b.dataset.cam)');
  const wanted=args.filter(k=>!['--cyan','--all-cameras','--gpu-fixture'].includes(k)&&
    !(cameraReplay&&k==='--match-preview'));
  if(!layout&&!instruments){
    for(const k of wanted){
      if(k==='verify'||keys.includes(k))continue;
      if(profile&&['--profile','--diagnose','--enclosure'].includes(k))continue;
      throw Error('Unknown inspection camera or option '+k);
    }
  }
  console.log(keys,await evaluate(frame+'.dataset.loaded'));
  // Compare the actual rows with the binding and seat on the exported node.
  // A matching total alone would miss duplicates and cross-seat exchanges.
  const glb=readFileSync(new URL('f5f_2seat.glb',import.meta.url));
  const exported=JSON.parse(glb.toString('utf8',20,20+glb.readUInt32LE(12)));
  const active=exported.nodes.map(n=>n.extras).filter(e=>e?.ocs_control_id);
  if(active.length<453 || new Set(active.map(e=>e.ocs_control_id)).size!==active.length)
    throw Error('Missing or duplicate GLB control IDs');
  async function rowsForSeat(seat=null) {
    const ids=active.filter(e=>seat===null||e.ocs_seat_id===seat).map(e=>e.ocs_control_id).sort();
    const actual=await evaluate('Array.from(document.querySelectorAll(".ctrl-row"),r=>r.dataset.cid).sort()');
    if(actual.length!==ids.length || actual.some((id,i)=>id!==ids[i]))
      throw Error('Control list differs from the GLB at seat '+seat);
    return actual.length;
  }
  // Initial navigation shows related hardware. Exercise the full, visible
  // inventory through the same explicit switch available to the owner.
  const allList=async()=>{
    if(await evaluate('document.getElementById("all-controls").getAttribute("aria-pressed")')!=='true')
      await click('#all-controls');
    return rowsForSeat();
  };
  if(layout){
    const test=async fn=>evaluate('('+fn.toString()+')()');
    const metrics=()=>({
      width:innerWidth,height:innerHeight,
      overlap:((hud,help)=>hud.width&&help.width&&hud.right>help.left)(
        document.querySelector('.viewport-hud').getBoundingClientRect(),
        document.querySelector('.viewport-help').getBoundingClientRect()),
      overflow:['.app','.workspace','.viewport-pane','.toolbar','#camera-filter','#grp-camera',
        '#tab-controls','#controls-list','footer'].filter(q=>{
        const el=document.querySelector(q);
        return el.scrollWidth>el.clientWidth+1;
      }),
      view:[document.querySelector('#gl-canvas').clientWidth,document.querySelector('#gl-canvas').clientHeight],
      controls:document.querySelectorAll('.ctrl-row').length,
      cameras:document.querySelectorAll('[data-cam]:not([hidden])').length
    });
    const report={viewports:[],home:[]};
    if(adapter)report.adapter=adapter;
    const sizes=[[1200,768],[1550,1070],[1920,1080],[820,960],[760,970],[390,844],[320,640]];
    for(const pair of sizes){
      await size(...pair);
      await screenshot('layout_'+pair.join('x'));
      const local=await test(metrics);
      local.shown=await test(()=>{
        const bottom=document.querySelector('#controls-list').getBoundingClientRect().bottom;
        return [...document.querySelectorAll('.ctrl-row')].filter(n=>n.getBoundingClientRect().bottom<=bottom+.5).length;
      });
      report.home.push(local);
      if(!local.shown||local.overflow.length||local.overlap||local.cameras!==keys.length||
         local.controls<4||local.controls>=active.length||local.view[0]<Math.min(local.width,320)||
         local.view[1]<Math.min(local.height*.3,175))throw Error('Home view '+JSON.stringify(local));
      await allList();
      report.viewports.push(await test(metrics));
      await click('#all-controls');
    }
    await size(1200,768);
    const {navigationCheck}=await import('./navigation_check.mjs');
    report.navigation=await test(navigationCheck);
    // Inspect-only searches provide real camera routes, never simulated buttons.
    const equipment=async()=>test(()=>{
      const input=document.querySelector('.ctrl-search');
      input.value='breakers';
      input.dispatchEvent(new Event('input'));
      const links=[...document.querySelectorAll('[data-inspect]')];
      const viewport=document.querySelector('#controls-list').getBoundingClientRect();
      return [links.length,links.every(b=>{
        const r=b.getBoundingClientRect();
        return r.width>0&&r.left>=viewport.left&&r.right<=viewport.right&&r.bottom<=viewport.bottom;
      })];
    });
    report.inspect=[];
    for(const [w,h] of [[390,844],[1200,768]]){
      await size(w,h);
      const [count,visible]=await equipment();
      if(count!==4||!visible)throw Error('Bank search '+w+' '+count);
      report.inspect.push({w,h,count,visible});
      await screenshot('layout_banks_'+w);
      await click('#clear-query');
    }
    const {verifyClicks}=await import('./navigation_check.mjs');
    const coverage=JSON.parse(readFileSync(scratch+'review_sightlines.json'));
    const table=JSON.parse(readFileSync(scratch+'review_routes.json'));
    if(table.sha256!==coverage.sha256||coverage.sha256!==createHash('sha256').update(glb).digest('hex'))
      throw Error('Stale surface sample points');
    const taps=await verifyClicks({send,click,evaluate,evidence:coverage.visible,
      routes:table.routes,selector48:coverage.selector48,screenshot});
    report.taps=taps.proof;
    report.outboard=taps.results;
    report.selector48=taps.fast;
    await click('[data-area=panel]');
    await click('[data-shortcut="chute_draw"]');
    await screenshot('layout_gear');
    await click('[data-seat="1"]');
    await screenshot('layout_gear_instructor');
    await click('[data-area=right]');
    await click('[data-shortcut="rear_regulator"]');
    await screenshot('layout_oxygen');
    await click('#open-views');
    await screenshot('layout_views');
    report.filters=await test(()=>{
      const query=s=>document.querySelector(s);
      const buttons=s=>Array.from(document.querySelectorAll(s));
      const byText=(s,name)=>buttons(s).find(b=>b.textContent===name).click();
      const change=(field,value)=>{
        const el=query(field);
        el.value=value;
        el.dispatchEvent(new Event('input'));
        return el;
      };
      if(query('select'))throw Error('Unexpected dropdown in reviewer');
      const options=buttons('#camera-filter button');
      const categories={};
      for(const b of options){
        b.click();
        const cams=buttons('[data-cam]:not([hidden])');
        if(!cams.length||cams.some(c=>b.textContent!=='All'&&c.dataset.category!==b.textContent))
          throw Error('Camera category '+b.textContent);
        categories[b.textContent]=cams.length;
      }
      if(options.length!==6||Object.values(categories).reduce((a,b)=>a+b)!==2*categories.All)
        throw Error('Incomplete camera categories');
      byText('#camera-filter button','Instruments');
      const find=change('#camera-filter input','Rear_regulator');
      if(buttons('[data-cam]:not([hidden])').length!==1)throw Error('Camera search');
      find.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter'}));
      if(!query('[data-cam=rear_regulator]').classList.contains('active'))throw Error('Enter camera');
      find.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
      if(find.value)throw Error('Failed to clear camera search');
      query('#filter-kinds').click();
      query('[data-station="1"]').click();
      byText('#controls-filter button','Lamps');
      change('.ctrl-search','gear warning');
      if(buttons('.ctrl-row').length!==1||!query('[data-cid=rear_gear_warning_lamp]'))
        throw Error('Station, type and control search');
      query('[data-demo=turn]').click();
      if(!query('[data-demo=turn].active'))throw Error('Demo selection');
      return categories;
    });
    await screenshot('layout_filters');
    await click('#btn-reset-controls');
    if(!await evaluate('document.querySelector("[data-demo=trim]").classList.contains("active")'))
      throw Error('Demo reset');
    if(errors.length)throw Error(errors.join(' / '));
    writeFileSync(scratch+'layout.json',JSON.stringify(report,null,2)+'\n');
    console.log(report);
    for(const r of report.viewports) {
      if(r.overlap||r.overflow.length||r.cameras!==keys.length||r.controls!==active.length||
          r.view[0]<Math.min(r.width,320)||r.view[1]<Math.min(r.height*.3,175))
        throw Error('Layout '+JSON.stringify(r));
    }
    break session;
  }
  const cameras=JSON.parse(readFileSync(scratch+(cyan?'cyan_cameras.json':'cameras.json')));
  const signature=createHash('sha256').update(glb).digest('hex');
  if(cameras.sha256!==signature||keys.length!==Object.keys(cameras.fov).length||
    keys.some(k=>!(k in cameras.fov)))throw Error('Camera set differs from current assembly');
  if(!cyan) await screenshot('packet');
  await allList();
  await click('#filter-kinds');
  for(const seat of [0,1]){
    await click('[data-station="'+seat+'"]');
    const count=await rowsForSeat(seat);
    console.log("Seat",seat,count);
    if(count<100) throw Error('Seat filter');
  }
  await click('[data-station=null]');
  await rowsForSeat();
  await studio();
  // A hardware instrument replay must use the same adapter and produce
  // the complete ordered list of original PNGs from the preview.
  const hardwareDigest=bytes=>createHash('sha256').update(bytes).digest('hex');
  let witness,source;
  if(cameraFixture){
    witness={adapter,model:signature,packet:hardwareDigest(readFileSync(packet)),
      fixture:cyan?'cyan':'cameras',expected:keys,frames:[]};
    if(cameraReplay){
      source=JSON.parse(readFileSync(scratch+'cameras_hardware.json'));
      if(source.model!==signature||source.packet===witness.packet||
          JSON.stringify(source.adapter)!==JSON.stringify(adapter)||
          JSON.stringify(source.expected)!==JSON.stringify(keys))
        throw Error('Use the complete packet with the original model, cameras and hardware');
      witness.preview=source.packet;
    }
  }
  if(adapter&&instruments&&!checks){
    const final=await evaluate('!!document.querySelector("[data-pair]")');
    witness={adapter,model:signature,packet:hardwareDigest(readFileSync(packet)),final,frames:[]};
    if(final){
      source=JSON.parse(readFileSync(scratch+'instruments_hardware_preview.json'));
      if(source.final||source.model!==signature||JSON.stringify(source.adapter)!==JSON.stringify(adapter))
        throw Error('Rebuild the instrument preview on this device and model');
    }
  }
  const capture=async (key,axis=false,suffix='')=>{
    await evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
    const data=await evaluate('(()=>{const canvas='+frame+'; const g=canvas.getContext("webgl2");const p=g.getParameter(g.CURRENT_PROGRAM);const proj=g.getUniform(p,g.getUniformLocation(p,"u_proj"));return [g.getError(),360/Math.PI*Math.atan(1/proj[5]),proj[14]/(proj[10]-1),canvas.toDataURL().split(",")[1]]})()');
    const name=axis?'optic':(key==='radar_override'?'rear_left':
      key==='gear_up'?'gear':keys.includes(key)?key:key.replace(/_(lit|open|travel|back)$/,''));
    const expected=axis?18:cameras.fov[name];
    if(!Number.isFinite(expected))throw Error('Missing projection for '+name);
    const wide=name==='pilot_enclosure'||name==='rear_enclosure';
    const pressure=/^(pilot|rear)_pressure_[lr]$/.test(name);
    const detail={b8_trim:30,b8_nws:47,b8_trigger:46,b8_search:42};
    const fixed=axis?18:wide?84:pressure?(name.startsWith('rear')?8:21):detail[name];
    if(data[0]||Math.abs(data[1]-expected)>.01||Math.abs(data[2]-.003)>.00001||
       (fixed!==undefined&&expected!==fixed))throw Error(name+' '+data.slice(0,3));
    const png=Buffer.from(data[3],'base64');
    if(witness){
      if(png.readUInt32BE(16)!==1200||png.readUInt32BE(20)!==800)
        throw Error('Capture dimensions '+key+suffix);
      witness.frames.push([key+suffix,hardwareDigest(png)]);
    }
    const path=scratch+(cyan?'cyan_':'web_')+key+suffix+'.png';
    if(cameraReplay){
      if(!png.equals(readFileSync(path)))throw Error('Camera PNG differs from preview '+key+suffix);
    }else writeFileSync(path,png);
    if(!cyan&&key+suffix==='crank_head_open'){
      // Same sky, lighting and projection as the negative mechanism view.
      const sky=await evaluate('ocsProbe.frame({empty:true});'+frame+'.toDataURL().split(",")[1]');
      const empty=Buffer.from(sky,'base64');
      if(witness){
        if(empty.readUInt32BE(16)!==1200||empty.readUInt32BE(20)!==800)
          throw Error('Hatch background dimensions');
        witness.frames.push(['crank_head_sky',hardwareDigest(empty)]);
      }
      writeFileSync(scratch+'web_crank_head_sky.png',empty);
    }
    console.log(key+suffix,data.slice(0,3));
  };
  if(instruments) {
    const proof=await evaluate('('+verifyInstruments.toString()+')()');
    if(adapter)proof.adapter=adapter;
    await size(480,320);
    await evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
    Object.assign(proof,await evaluate('('+verifySelections.toString()+')()'));
    await size(1200,800);
    proof.sha256=createHash('sha256').update(readFileSync(new URL('f5f_2seat.glb',import.meta.url))).digest('hex');
    writeFileSync(scratch+'instruments.json',JSON.stringify(proof,null,2)+'\n');
    console.log(proof.controls,'controls',proof.commands,'poses',proof.mechanisms,'mechanisms',proof.lamps,'lamps');
    if(checks) {
      if(errors.length)throw Error(errors.join(' / '));
      break session;
    }
    const series=async (sample,cams,values={},suffix=sample)=>{
      await click('[data-demo="'+sample+'"]');
      await evaluate('ocsProbe.set('+JSON.stringify(values)+')');
      for(const key of cams.split(' ')) {
        if(!keys.includes(key))throw Error('Missing camera '+key);
        await click('[data-cam="'+key+'"]');
        await capture(key,false,'_'+suffix);
      }
    };
    await series('turn','pilot wso main aft_main pilot_flight rear_flight pilot_nav rear_nav pilot_cage rear_cage engines aft_engines pilot_fuel rear_fuel camera apq alr repeat video pilot_pressure_l rear_pressure_l rear_pressure_r pilot_uhf rear_uhf');
    await series('flags','pilot_flight rear_flight pilot_cage rear_cage pilot_nav rear_nav rear_drum flaps');
    await series('flags','pilot_quantity rear_quantity');
    for(const [i,stop] of [0,.333333,.666667,1].entries()){
      await series('trim','camera_top camera_head',
        {sight_camera_f_stop:stop,sight_camera_load_lock:i%2},'aperture'+i);
      await series(i%2?'turn':'trim','camera_assembly camera_prism camera_run camera_drive',
        {sight_camera_f_stop:stop,sight_camera_test:i%2,sight_camera_overrun:stop,
         sight_camera_load_lock:i%2,sight_camera_fps:i%2},'film'+i);
    }
    await series('turn','camera_scale camera_head camera_lights camera_shade indexer_profile',{sight_camera_load_lock:0});
    await series('turn','pilot_quantity rear_quantity pilot_regulator rear_regulator');
    await series('test0','main aft_main pilot_switches pilot_light apq alr aoa camera_lights mount pilot_jett');
    await series('test1','main aft_main rear_switches rear_light repeat video instructor_aoa aft_mount rear_fuel rear_gyro rear_jett');
    await series('dim','pilot wso main aft_main pilot_light rear_light apq alr pilot_nav aft_engines pilot_uhf');
    await series('dim','pilot_stores camera camera_lights pilot_compass pilot_flight rear_flight rear_uhf rear_tacan');
    await series('test0','pilot_caution pilot_iff pilot_hook');
    await series('test1','rear_caution rear_hook');
    for(const [label,front,rear,cams] of cameras.openings)
      await series('trim',cams,{front_canopy_clamshell:front/38,rear_canopy_clamshell:rear/38},label);
    for(const [label,yaw,tilt,flow,vane] of [
      ['across',.25,1,0,.25],['at_eye',.5,.6,1,.5],['part',.75,.3,.5,0],['stowed',1,0,0,.75]
    ]){
      const settings={tandem_canopy:0};
      for(const p of ['','rear_']) {
        settings[p+'cabin_air_azimuth']=yaw;
        settings[p+'cabin_air_tilt']=tilt;
        settings[p+'cabin_air_flow']=flow;
        settings[p+'canopy_air_vane']=vane;
      }
      await series('trim','fore_vent aft_vent fore_honeycomb aft_honeycomb fore_jet aft_jet fore_jetside aft_jetside',settings,label);
    }
    const raised={};
    for(const p of ['','rear_']){
      raised[p+'fuel_shutoff_l_guard']=raised[p+'fuel_shutoff_r_guard']=1;
      raised[p+'fuel_shutoff_l_sw']=1;
    }
    await series('trim','fore_lid aft_lid fore_port_lightplate aft_port_lightplate',raised,'raised');
    await series('trim','fore_ramp aft_ramp fore_stbd_lightplate aft_stbd_lightplate',
      {canopy_jettison_handle:1,rear_canopy_jettison:1},'extended');
    await series('turn','mag_card mag_bracket fore_rack aft_rack fore_knees aft_knees');
    await series('dim','mag_card mag_bracket fore_port_lightplate aft_port_lightplate fore_stbd_lightplate aft_stbd_lightplate');
    await series('test0','fore_port_lightplate fore_stbd_lightplate fore_plan');
    await series('test1','aft_port_lightplate aft_stbd_lightplate aft_plan');
    await series('trim','pilot_caution rear_caution',{canopy_lever:1},'fore_warn');
    await series('trim','pilot_caution rear_caution',{rear_canopy_lever:1},'aft_warn');
    await series('trim','fore_canopy_l fore_canopy_r aft_canopy_l aft_canopy_r fore_jet aft_jet',
      {canopy_breaker_pin:1,rear_canopy_breaker_pin:1},'withdrawn');
    for(const [key,end] of [['first',.5],['full',1]]) {
      const pose={};
      for(const station of ['front_','rear_']) {
        pose[station+'stick_trigger']=end;
        pose[station+'pitch_damper_cutoff']=1;
        pose[station+'nosewheel_steering']=1;
        pose[station+'weapon_release']=1;
        pose[station+'trim_pitch']=pose[station+'radar_search']=end===1?1:0;
        pose[station+'trim_roll']=end===1?0:1;
      }
      await series('trim','b8_port b8_trim b8_trigger b8_nws b8_search rear_b8',pose,key);
    }
    for(const [key,end] of [['auto',0],['up',1]]) {
      const pose={};
      for(const station of ['','rear_']) {
        pose[station+'flap_thumb_switch']=pose[station+'speed_brake_switch']=end;
        pose[station+'microphone_button']=pose[station+'sight_cage_button']=1;
        pose[station+'chaff_flare_release_button']=pose[station+'missile_uncage_switch']=1;
      }
      await series('trim','power_cheek pilot_thumb rear_thumb power_track power_chaff',pose,key);
    }
    await series('trim','pilot_lifts rear_shanks power_gate',
      {front_finger_lift_l:1,front_finger_lift_r:1,front_throttle_l:0,front_throttle_r:0},'cutoff');
    for(const [suffix,angle,release] of [['lock',0,0],['cw',1,0],['release',1,1]]) {
      const pose={};
      for(const seat of ['','rear_']) {
        pose[seat+'drag_chute_handle']=1;
        pose[seat+'drag_chute_twist']=angle;
        pose[seat+'drag_chute_release']=release;
      }
      await series('trim','chute_draw aft_draw chute_barrel',pose,suffix);
    }
    await series('trim','pilot_arch rear_arch',{arresting_hook_btn:1,rear_arresting_hook_btn:1},'pressed');
    await series('test0','pilot_arch wheel down_lights');
    await series('test1','rear_arch aft_wheel aft_pushlights');
    for(const key of 'nlr')await series('trim','down_lights aft_pushlights',
      {['gear_down_test_'+key]:1,['rear_gear_down_test_'+key]:1},'ptt_'+key);
    await series('trim','alternate alternate_side alt_bore egress aft_egress egress_side aft_egress_side jettison_guide rear_jettison_guide',
      {alternate_gear_handle:1,canopy_jettison_handle:1,rear_canopy_jettison:1},'draw');
    await series('trim','adjuster aft_adjuster pedal_liner adjust_shank aft_adjust_shank',
      {rudder_pedal_adjust:1,rear_rudder_pedal_adjust:1},'draw');
    await series('trim','pedal_web pedal_beam',
      {front_rudder_pedal_l:1,front_toe_brake_l:1},'depressed');
    await series('trim','boot_lace rear_boot_lace boot_screws boot_zipper rear_boot_zipper',
      {front_stick_pitch_roll:1,front_stick_roll:1,rear_stick_pitch_roll:1,rear_stick_roll:1},'deflected');
    await series('trim','gear_retainer',{gear_handle:1},'up');
    await series('trim','pilot_lock aft_lock lock_journal lock_palm',
      {canopy_lever:1,rear_canopy_lever:1},'aft');
    await series('trim','tool aft_tool tool_pin aft_pin',
      {canopy_breaker_pin:1,rear_canopy_breaker_pin:1},'pull');
    for(const [i,label] of ['red_spot','red_flood','white_spot','white_flood'].entries()){
      const pose={};
      for(const p of ['utility_light_','rear_utility_light_']){
        pose[p+'lens']=i/3;
        pose[p+'intensity']=.64;
        pose[p+'btn']=i%2;
      }
      await series('trim','light_head aft_head',pose,label);
    }
    await series('trim','light_tail aft_tail',
      {utility_light_intensity:1,utility_light_btn:1,rear_utility_light_intensity:1,
       rear_utility_light_btn:1},'press');
    for(const pos of [0,1])await series('trim','lamp aft_lamp light_cord',
      {utility_light_tilt:pos,rear_utility_light_tilt:pos},pos?'raised':'lowered');
    await series('trim','shelf_access bus_access',{tandem_canopy:1},'open');
    await series('trim','shelf shelf_access',{tandem_canopy:1,
      rear_att_hdg_power_sw:0,rear_aux_inlet_test_sw:0,
      rear_iff_ant_test_sw:0,rear_missile_select_sw:1},'operate');
    for(const value of [0,1]) {
      const pose={};
      for(const prefix of ['','rear_'])for(const [side,lever] of [['l',value],['r',1-value]]){
        pose[prefix+'fuel_shutoff_'+side+'_guard']=1;
        pose[prefix+'fuel_shutoff_'+side+'_sw']=lever;
      }
      await series('trim','pilot_fuel_guard aft_fuel_guard fuel_shutoff',pose,'shut'+value);
      await series('trim','toggle_lock toggle_pull',{fuel_auto_balance_pull_btn:1,
        fuel_auto_balance_sw:value,select_jett_pull_btn:1,select_jett_sw:value},'pulled'+value);
      await series('trim','selector_lean selector_eye jett_housing',
        {select_jett_pull_btn:1,select_jett_sw:value},'stop'+value);
    }
    for(const [emergency,diluter,name] of [[0,1,'emergency'],[1,0,'test'],[.5,0,'mixed']]) {
      const pose={};
      for(const p of ['','rear_']){
        pose[p+'oxygen_supply_lever']=1;
        pose[p+'oxygen_diluter_lever']=diluter;
        pose[p+'oxygen_emergency_lever']=emergency;
        pose[p+'oxygen_flow_indicator']=Number(name==='test');
      }
      await series('trim','regulator_handles aft_regulator_handles pilot_regulator rear_regulator',
                   pose,name);
    }
    // Trip from normal dilution. Flow and the gauge inputs stay put.
    for(const key of ['pilot_regulator','rear_regulator']) {
      const id=(key==='pilot_regulator'?'':'rear_')+'oxygen_supply_lever';
      await evaluate("ocsInstruments.command('"+id+"',0)");
      await click('[data-cam="'+key+'"]');
      await capture(key,false,'_tripped');
    }
    await series('trim','flow_window',{oxygen_flow_indicator:1},'white');
    await series('trim','g_cap g_open g_open2 g_kit',
      {front_anti_g_dust_cap:1,rear_anti_g_dust_cap:1},'raised');
    await series('trim','g_open g_open2',
      {front_anti_g_dust_cap:.5,rear_anti_g_dust_cap:.5},'half');
    for(const v of [0,1]){
      const pose={};
      for(const p of ['','rear_']){
        pose[p+'radar_tdc_slew_az']=v;
        pose[p+'radar_tdc_slew_cap']=1-v;
        pose[p+'radar_acq_btn']=1;
        pose[p+'radar_elev_wheel']=v;
      }
      await series('trim','hand_acquire aft_hand_acquire hand_elevation aft_hand_elevation hand_slew aft_hand_slew',
                   pose,'slew'+v);
    }
    await series('turn','pilot_iff_face pilot_aux_face pilot_test_face rear_test_face pilot_transfer_face rear_transfer_face');
    for(const [label,angle] of [['unlocked',12],['raising',35],['raised',63]]){
      const pose={front_ejection_handgrip_r:angle/63,rear_ejection_handgrip_l:angle/63};
      await series('trim','brace aft_brace brace_side grip_pocket firing_blade aft_firing_blade',pose,label);
    }
    await series('trim','firing_blade aft_firing_blade',
      {front_ejection_handgrip_l:1,rear_ejection_handgrip_r:1,
       front_firing_trigger_r:1,rear_firing_trigger_r:1},'squeeze');
    for(const [label,v] of [['down',0],['up',1]])
      await series('trim','seat_trim aft_seat_trim arm_controls aft_arm_controls',
          {front_seat_adjust:v,rear_seat_adjust:v,
           front_shoulder_harness_lock:1-v,rear_shoulder_harness_lock:1-v},label);
    for(const [label,v] of [['press',0],['tilt',.35],['lift',1]])
      await series('trim','lap_belt aft_lap_belt latch_pivot aft_latch_pivot latch_guide',
          {front_hbu_squeeze:1,rear_hbu_squeeze:1,
           front_hbu_release:v,rear_hbu_release:v},label);
    await series('trim','master_guard guard_edge master_hinge ram_guard guard_flare hinge_flare override_guard',
      {master_arm_guard:1,master_arm_sw:1,cabin_press_guard:1,cabin_press_ram_dump_sw:1,
       flare_jettison_guard:1,flare_jettison_sw:1,rear_radar_recon_override_guard:1,
       rear_radar_recon_override_sw:0,rear_comm_nav_override_guard:1,
       rear_comm_nav_override_sw:1},'open');
    await click('[data-demo=trim]');
    for(const pattern of ['slow','slightlySlow','onSpeed','slightlyFast','fast']){
      for(const [seat,key] of ['aoa','instructor_aoa'].entries()){
        await evaluate('ocsInstruments.indexer('+seat+',"'+pattern+'")');
        await click('[data-cam="'+key+'"]');
        await capture(key,false,'_'+pattern);
        if(!seat){
          await click('[data-cam="camera_lights"]');
          await capture('camera_lights',false,'_'+pattern);
        }
      }
    }
    await series('turn','pilot_tacan rear_tacan pilot_iff pilot_program pilot_compass');
    const chart={uhf_preset_chart_guard:1,rear_uhf_preset_chart_guard:1};
    await series('trim','pilot_uhf rear_uhf radio pedestal',chart,'open');
    await series('trim','pilot_uhf rear_uhf',{...chart,uhf_preset_set_btn:1,rear_uhf_preset_set_btn:1},'set');
    for(const [val,key] of [[0,'solo'],[1,'dual']]){
      await series('trim','pilot_flight rear_flight pilot_cage rear_cage',
                   {adi_pitch_trim_knob:val,rear_adi_pitch_trim_knob:val,
                    stby_adi_cage_knob:val,rear_stby_adi_cage_knob:val},'trim'+val);
      await series('trim','rear_sequence',{rear_ejection_sequence:val},key);
      await series('trim','sequence_index sequence_side',
        {rear_ejection_sequence_pull_btn:1,rear_ejection_sequence:val,
         rear_lighting_flt_instr_knob:1,rear_lighting_console_knob:1},key);
      await series('trim','armt_light_face',{armt_light_knob:val},'lighting'+val);
      await series('trim','pilot_manuv rear_manuv pilot_outboard rear_outboard pilot_stores pilot_env',
                   {aoa_manuv_sw:val,rear_aoa_manuv_sw:val,bombs_arm_sw:val,cabin_temp_sw:val},'stop'+val);
    }
    // Turn only after both shafts reach full extension. Show the latch
    // remaining engaged once both momentary controls have been released.
    await series('trim','pilot_cage rear_cage cage_end aft_cage_end',
                 {stby_adi_pull_btn:1,rear_stby_adi_pull_btn:1,
                  stby_adi_cage_knob:.62,rear_stby_adi_cage_knob:.62},'held');
    for(const [p,key] of [['','pilot_cage'],['rear_','rear_cage']]){
      if(1!==await evaluate("ocsInstruments.release('"+p+"stby_adi_pull_btn')"))throw Error(key);
      await click('[data-cam="'+key+'"]');
      await capture(key,false,'_latched');
    }
    for(const [cam,actuator,stops] of [
      ['store_index store_socket','external_stores_knob',[0,.3333,.6667,1]],
      ['mode_skirt lcos_dials','sight_mode_selector',[0,.25,.5,.75,1]],
      ['cabin_index','cabin_temp_knob',[0,.5,1]],
      ['msl_volume','missile_volume_knob',[0,1]],
      ['dimmer_turn','lighting_flt_instr_knob',[0,1]],
      ['range_bar','radar_range_knob',[0,1]]])
      for(const [index,value] of stops.entries())
        await series('trim',cam,{[actuator]:value},'mark'+index);
    await series('trim','jett_housing jett_sleeve jett_crown aft_jett_crown',
      {emer_all_jett_btn:1,rear_emer_all_jett_btn:1,select_jett_btn:1},'pressed');
    await series('trim','band_knob aft_band_knob iff_lift phone_lift',
      {tacan_band_sw:1,rear_tacan_band_sw:1,tacan_channel_units:.5556,
       iff_code_pull_btn:1,iff_selector_1:.6667,intercom_sw:1},'extended');
    await series('turn','hsi_return hsi_shoulder aft_hsi_return manual_tune',
      {hsi_crs_knob:.27,rear_hsi_hdg_knob:.17,uhf_channel_knob:.51,
       uhf_tuning_1_knob:1,uhf_tuning_3_knob:.72},'rotated');
    await series('trim','pilot_stores pilot_jett pilot_env',{master_arm_guard:1,master_arm_sw:1,
      bombs_arm_sw:.75,external_stores_knob:1,select_jett_pull_btn:1,select_jett_sw:0,cabin_temp_sw:.75},'operate');
    await series('trim','rear_sequence pilot_iff pilot_cage rear_cage pilot_tacan rear_tacan',
      {rear_ejection_sequence_pull_btn:1,iff_master_pull_btn:1,iff_code_pull_btn:1,
       stby_adi_pull_btn:1,rear_stby_adi_pull_btn:1,tacan_band_sw:1,rear_tacan_band_sw:1},'extended');
    await series('turn','apq repeat alr',{radar_scale_knob:.9,radar_cursor_knob:0,
       radar_pers_knob:.22,rear_radar_pitch_knob:0,rear_video_trim:.1,
       rwr_int_knob:.1,rwr_dim_knob:.12},'gain');
    await click('[data-demo=trim]');
    if(errors.length) throw Error(errors.join(' / '));
    if(witness){
      const suffix=witness.final?'final':'preview';
      writeFileSync(scratch+'instruments_hardware_'+suffix+'.json',JSON.stringify(witness,null,2)+'\n');
      console.log('Hardware instrument captures',suffix,witness.frames.length);
      if(source&&JSON.stringify(source.frames)!==JSON.stringify(witness.frames))
        throw Error('Instrument capture list or PNG differs from the hardware preview');
    }
    break session;
  }
  if(profile){
    await inspect({original,evaluate,click,size,scratch,diagnose,enclosure});
    if(enclosure&&adapter){
      const hardware={adapter,model:signature,packet:hardwareDigest(readFileSync(packet)),
        profile:hardwareDigest(readFileSync(scratch+'enclosure_profile.json'))};
      writeFileSync(scratch+'enclosure_hardware.json',JSON.stringify(hardware,null,2)+'\n');
    }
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
  if(cameraFixture){
    const recorded=new Set(witness.frames.map(([k])=>k));
    if(!keys.length||recorded.size!==witness.frames.length||keys.some(k=>!recorded.has(k)))
      throw Error('Incomplete hardware camera sweep');
    if(cameraReplay&&JSON.stringify(source.frames)!==JSON.stringify(witness.frames))
      throw Error('Camera captures differ from complete preview');
    writeFileSync(scratch+witness.fixture+(cameraReplay?'_hardware_final':'_hardware')+'.json',
      JSON.stringify(witness,null,2)+'\n');
    console.log('Hardware cameras',keys.length,'images',recorded.size);
  }
} finally {
  clearTimeout(timeout);
  child.kill();
}
