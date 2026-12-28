// SPDX-License-Identifier: LGPL-3.0-only
// Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
// Exercise emitted functions verbatim, including their local-to-world recursion.
// The candidate is the reviewed local build, never third-party HTML.
import fs from 'node:fs';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import vm from 'node:vm';
const task=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const dir=path.join(task,'evidence','p4controls');
const read=f=>fs.readFileSync(path.join(dir,f));
const get=f=>JSON.parse(read('ue/'+f+'.json'));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const packet=read(process.argv[2]||'review_packet.html');
const html=packet.toString();
const payload=JSON.parse(html.split('id="ocs-review-payload" type="application/json">')[1].split('</script>')[0]);
const file=Buffer.from(payload.lods[0].b64,'base64');
const glb=JSON.parse(file.toString('utf8',20,20+file.readUInt32LE(12)));
const script=html.split('<script>')[1].split('</script>')[0];
new vm.Script(script);
assert(html.includes('sha256-'+crypto.createHash('sha256').update(script).digest('base64')));
const r=get('samples'),run=get('ctrl_run'),freeze=get('freeze');
assert.equal(r.run,run.run);
assert.equal(sha(file),r.candidate);
assert.equal(freeze.candidate,r.candidate);
assert.equal(sha(fs.readFileSync(path.join(task,'f5f_2seat.glb'))),r.candidate);
for(const [name,h] of Object.entries(freeze.files)) assert.equal(sha(read('ue/'+name)),h);
const section=(a,b)=>script.slice(script.indexOf(a),script.indexOf(b,script.indexOf(a)));
const scene={nodes:glb.nodes.map(n=>({children:[],translation:[0,0,0],scale:[1,1,1],
           rotation:[0,0,0,1],extras:{},...n})), roots:glb.scenes[glb.scene].nodes};
const byName=new Map(scene.nodes.map(n=>[n.name,n]));
const state={controlValues:{}};
const ctx=vm.createContext({scene,state});
const current=script.includes('function f2Controls(');
const src=section('function mat4Identity','function mat4Perspective')+
     section(current?'function f2Controls(':'function updateSceneWorldMatrices','// Load all embedded LODs')+
     'function activeScene(){return scene;}\n'+section('function defaultControlValue','for (const c of PAYLOAD.controls)');
vm.runInContext(src,ctx);
const rig=current ? scene.controls=ctx.f2Controls(scene.nodes) : null;
const init=Object.fromEntries(payload.controls.map(k=>[k.control_id,ctx.defaultControlValue(k)]));
const ids=Object.keys(init);
assert.equal(ids.length,456);
const compare={};
function errors(name,pose) {
  const w=byName.get(name).worldMat;
  const observed=[3,0,1,2].map(i=>[-w[i*4+2],w[i*4],w[i*4+1]]);
  const diff=(i,j)=>Math.abs(observed[i][j]-pose[i][j]*(i===0?.01:1));
  return [Math.hypot(diff(0,0),diff(0,1),diff(0,2))*1000,
       Math.max(...[1,2,3].flatMap(i=>[0,1,2].map(j=>diff(i,j))))];
}
let peak=[0,0],measurements=0;
const failures=new Set();
function record(id,v,world) {
  ctx.updateSceneWorldMatrices(scene);
  const e=compare[id] ||= {commands:0,peak_mm:0,peak_basis:0};
  e.commands++;
  for(const [name,pose] of Object.entries(world)) {
    const [mm,unit]=errors(name,pose);
    assert(Number.isFinite(mm+unit));
    e.peak_mm=Math.max(e.peak_mm,mm);
    e.peak_basis=Math.max(e.peak_basis,unit);
    peak=[Math.max(peak[0],mm),Math.max(peak[1],unit)];
    measurements++;
    if (mm>.012 || unit>.00002) {
      if (!failures.has(id) && failures.size<14) console.log('Mismatch',id,v,name,mm,unit);
      failures.add(id);
    }
  }
}
function start() {
  rig?.reset();
  state.controlValues={...init};
  return state.controlValues;
}
start();
if(current) {
  record('datum',0,r.rest);
  record('zero_return',0,r.return);
  for (const k of ['home','first','second','third']) {
    const q=get(k);
    state.controlValues=q.values;
    record('capture_'+k,0,q.world);
  }
}
for(const [id,v,poses] of r.samples) {
  const c=start();
  if (rig) {
    const e=rig.byId.get(id).e, previous=e.ocs_seat_id?'rear_':'';
    if (id.endsWith('oxygen_diluter_lever')) rig.command(previous+'oxygen_supply_lever',1,c);
    if(e.ocs_chute_stage>1) rig.command(previous+'drag_chute_handle',1,c);
    if(e.ocs_chute_stage===3) rig.command(previous+'drag_chute_twist',1,c);
    if(e.ocs_grip_required) rig.command(e.ocs_grip_required,1,c);
    if(e.ocs_release_catch) rig.command(e.ocs_release_catch,1,c);
    if(e.ocs_unlock_mm) rig.command(e.ocs_coaxial,1,c);
    if(e.ocs_lift_id && v<e.ocs_idle_stop) rig.command(e.ocs_lift_id,1,c);
    rig.command(id,v,c);
  } else {
    const e=byName.get(payload.controls.find(k=>k.control_id===id).node_name).extras;
    c[id]=e.ocs_control_kind==='toggle_3pos'?v*2:v;
  }
  record(id,v,poses);
}
assert(ids.every(id=>compare[id]?.commands>=2));
if (rig) for(const pre of ['','rear_']) {
  const c=start();
  const [h,t,j]=['handle','twist','release'].map(k=>pre+'drag_chute_'+k);
  const sequence=[[t,1,'000'],[j,1,'000'],[h,1,'100'],[j,1,'100'],[t,1,'110'],[h,0,'110'],
                  [j,1,'111'],[t,0,'111'],[j,0,'110'],[t,0,'100'],[h,0,'000']];
  for(const [id,v,expected] of sequence) {
    rig.command(id,v,c);
    assert.equal([c[h],c[t],c[j]].join(''),expected);
  }
}
const out={candidate:r.candidate,packet:sha(packet),engine:run.engine,bindings:ids.length,
  samples:r.samples.length,measurements,peak_mm:peak[0],peak_basis:peak[1],failed:[...failures],compare};
console.log(ids.length,r.samples.length,measurements,peak,failures.size,[...failures].slice(0,35));
if (current) assert.equal(failures.size,0);
else assert(failures.has('airspeed_index_knob') && failures.has('drag_chute_handle'));
fs.writeFileSync(path.join(dir,current?'parity.json':'returned.json'),JSON.stringify(out,null,2)+'\n');
