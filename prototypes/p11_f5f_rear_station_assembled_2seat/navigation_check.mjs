/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Exercise the owner controls on the offline page using the real DOM and
// the matrices exported from the same packet. Keep inventory checks separate.
export function navigationCheck(){
  const q=s=>document.querySelector(s);
  const all=s=>[...document.querySelectorAll(s)];
  const click=s=>{const b=q(s);if(!b)throw Error('Missing '+s);b.click()};
  const names=()=>all('.ctrl-row').map(r=>r.dataset.cid);
  const c=id=>'[data-cid="'+id+'"]';
  const has=(items,msg)=>{if(!items.every(id=>names().includes(id)))throw Error(msg+' '+names())};
  const selected=()=>q('[data-cam].active')?.dataset.cam;
  const check=(v,msg)=>{if(!v)throw Error(msg)};
  const set=(s,v)=>{
    const el=q(s);el.value=v;el.dispatchEvent(new Event('input'));return el;
  };
  const handled=[];
  const result={};
  for(let seat=0;seat<=1;seat++){
    click('[data-seat="'+seat+'"]');
    for(const b of all('[data-area]')){
      b.click();
      for(const [i,key] of all('#view-row [data-shortcut]').map((n,i)=>[i,n.dataset.shortcut])){
        const jump=all('#view-row [data-shortcut]')[i];
        check(jump.dataset.shortcut===key,'Stale position '+key);
        jump.click();
        check(selected()===key&&q('#view-row .active')?.textContent===jump.textContent,'Wrong view '+key);
        check(!names().some(id=>id.startsWith('rear_')!==!!seat),'Mixed stations at '+key);
        handled.push([seat,b.dataset.area,key,names().length]);
      }
    }
  }
  result.shortcuts=handled;
  click('[data-seat="0"]');
  click('[data-area=left]');
  has(['front_throttle_l','front_throttle_r','flap_lever'],'Power quadrant');
  const camera=selected();
  set(c('front_throttle_l')+' input',78);
  set(c('front_throttle_r')+' input',100);
  check(selected()===camera,'Throttle moved camera');
  const api=window.ocsInstruments;
  check(api.position('front_throttle_r')===1,'Throttle position');
  click('[data-seat="1"]');
  check(selected()==='aft_port_rail','No matched rear console');
  has(['rear_throttle_l','rear_throttle_r','rear_flap_lever'],'Instructor console');
  check(api.position('front_throttle_r')===1,'Seat change reset throttle');
  click('[data-seat="0"]');
  click('[data-area=panel]');
  click('[data-shortcut="chute_draw"]');
  const chute=['drag_chute_handle','drag_chute_twist','drag_chute_release'];
  has([...chute,'gear_down_test_l','gear_handle','arresting_hook_btn'],'Gear and chute');
  check(!q('#pick-feedback').textContent,'Stale feedback');
  click('[data-jump=chute]');
  check(q('#controls-list').scrollTop>10&&selected()==='chute_draw','Chute group jump');
  click('.area-heading:focus button');
  check(q('#controls-list').scrollTop===0,'Group return');
  const fire=c(chute[2])+' button';
  check(q(fire).disabled,'Unguarded chute');
  click(c(chute[0])+' button:last-child');
  click(c(chute[1])+' button:last-child');
  check(!q(fire).disabled&&selected()==='chute_draw','Chute sequence');
  click('[data-cid="gear_down_lamp_l"] .ctrl-pills button:last-child');
  click('#btn-reset-cam');
  check(selected()==='chute_draw'&&api.position(chute[0])===1&&api.position('gear_down_lamp_l')===1,'Recenter changed values');
  click('#btn-reset-controls');
  click('[data-shortcut="camera_head"]');
  has(['sight_camera_load_lock','sight_camera_f_stop'],'Camera controls');
  const latch=q(c('sight_camera_load_lock')+' button');
  const key=(n,type,k)=>n.dispatchEvent(new KeyboardEvent(type,{key:k,bubbles:true,cancelable:true}));
  key(latch,'keydown',' ');
  check(api.position('sight_camera_load_lock')===1,'LOAD');
  key(latch,'keyup',' ');
  check(api.position('sight_camera_load_lock')===0,'LOCK');
  set(c('sight_camera_f_stop')+' input',3);
  check(api.position('sight_camera_f_stop')===1&&selected()==='camera_head','Camera f-stop');
  const checkAngles=(key,ids,expected)=>{
    const raw=JSON.stringify(ids.map(id=>[id,api.position(id),api.pose(id)]));
    const list=names().join(' ');
    const tests=all('[data-angle]');
    check(tests.length===expected,'Missing angles '+key);
    for(const button of tests){
      button.click();
      check(selected()===button.dataset.angle&&button.getAttribute('aria-pressed')==='true',
        'Wrong angle '+button.dataset.angle);
      check(names().join(' ')===list,'Changed control group at '+button.dataset.angle);
      check(JSON.stringify(ids.map(id=>[id,api.position(id),api.pose(id)]))===raw,
        'Moved hardware when changing view '+button.dataset.angle);
    }
    result.angles[key]=tests.map(b=>b.dataset.angle);
  };
  result.angles={};
  checkAngles('camera',['sight_camera_f_stop','sight_camera_load_lock','sight_camera_test',
    'sight_camera_fps','sight_camera_overrun'],8);
  click('[data-angle=camera_head]');
  for(const seat of [0,1]){
    click('[data-seat="'+seat+'"]');
    click('[data-area=center]');
    click('[data-shortcut="'+(seat?'rear_b8':'b8_port')+'"]');
    const stick=names().find(id=>id.endsWith('stick_pitch_roll'));
    check(stick,'Missing grip');
    const reset=api.position(stick);
    api.command(stick,.38);
    checkAngles(seat?'instructor':'pilot',names(),7);
    api.command(stick,reset);
    click('[data-area=panel]');
    const prefix=seat?'rear_':'';
    click('[data-shortcut="'+(seat?'aft_standby':'fore_standby')+'"]');
    const clock=['clock_set_knob','clock_aux_knob'].map(k=>prefix+k);
    has(clock,'Clock controls');
    checkAngles(prefix+'standby',[...clock,prefix+'accelerometer_reset',prefix+'stby_adi_cage_knob'],4);
    click('[data-shortcut="'+(seat?'aft_draw':'chute_draw')+'"]');
    checkAngles(prefix+'gear',['gear_handle','arresting_hook_btn'].map(k=>prefix+k),4);
    click('[data-shortcut="'+(seat?'scope_case':'sight_controls')+'"]');
    checkAngles(prefix+'sight',[seat?'rear_video_trim':'sight_mode_selector'],seat?3:4);
    if(!seat)for(const group of ['camera','sight']){
      const angles=result.angles[group];
      check(['camera_lights','indexer_profile'].every(k=>angles.includes(k)),'Indexer angles '+group);
    }
  }
  click('[data-seat="0"]');
  click('[data-area=panel]');
  click('[data-shortcut="camera_head"]');
  result.searches={};
  for(const [search,id] of [
      ['gear warning rear','rear_gear_warning_lamp'],['left boost off','rear_fuel_warning_3'],
      ['instructor oxygen supply','rear_oxygen_supply_lever'],['front master caution','master_caution_btn'],
      ['kb26a','sight_camera_f_stop'],['landing gear handle','gear_handle'],
      ['camera test','sight_camera_test'],['fps','sight_camera_fps'],['overrun','sight_camera_overrun'],
      ['rear_lighting_beacon_sw','rear_lighting_beacon_sw'],
      ['caution lamp cabin','caution_lamp_cabin'],['rear antenna test','rear_iff_ant_test_sw'],
      ['rear_mode_lamp','rear_mode_lamp'],['rear_clock_set_knob','rear_clock_set_knob'],
      ['clock_set_knob','clock_set_knob'],['clock_aux_knob','clock_aux_knob'],
      ['rear_clock_aux_knob','rear_clock_aux_knob'],['rear_video_trim','rear_video_trim'],
      ['rear_att_hdg_power_sw','rear_att_hdg_power_sw'],
      ['rear chute twist','rear_drag_chute_twist'],['rear canopy clamshell','rear_canopy_clamshell'],
      ['tandem canopy','tandem_canopy'],['front firing trigger','front_firing_trigger_l'],
      ['rear master','rear_master_caution_btn'],['master arm','master_arm_sw']]){
    const input=set('.ctrl-search',search);
    has([id],'Search '+search);
    const prev=api.position(id);
    if(search==='gear warning rear')key(input,'keydown','Enter');
    else click('[data-show="'+id+'"]');
    const chosen=id==='rear_lighting_beacon_sw'?'lighting_beacon_sw':id;
    check(q(c(chosen))?.classList.contains('selected'),
          'Did not locate '+id+', selected '+q('.ctrl-row.selected')?.dataset.cid+' at '+selected());
    if(id==='caution_lamp_cabin')check(q(c(id)+' .ctrl-id').textContent==='IFF','Lamp ID leaked');
    check(api.position(id)===prev,'Show actuated '+id);
    if(id==='rear_mode_lamp')check(selected()==='repeat','GUNS framing');
    if(id.startsWith('rear_clock_'))check(selected()==='scope_case','Both rear clock knobs');
    if(id.startsWith('clock_'))check(selected()==='hood','Both pilot clock knobs');
    if(id==='rear_video_trim')check(selected()==='repeat','Video trim and all four lamps');
    if(id==='rear_att_hdg_power_sw'||id==='rear_iff_ant_test_sw'){
      check(selected()==='shelf_access','Instructor shelf orientation');
      has(['rear_att_hdg_power_sw','rear_iff_ant_test_sw','rear_missile_select_sw',
        'rear_aux_inlet_test_sw'],'Aft shelf');
    }
    if(id==='rear_drag_chute_twist')check(selected()==='aft_draw','Chute framing');
    if(id==='tandem_canopy'||id==='rear_canopy_clamshell')check(selected()==='canopy','Hood framing');
    if(id==='master_arm_sw'||id==='front_firing_trigger_l'){
      const anchor=id==='master_arm_sw'?'master_arm_guard':'front_ejection_handgrip_l';
      const p=q(c(anchor)).getBoundingClientRect();
      const list=q('#controls-list').getBoundingClientRect();
      check(p.top>=list.top-1&&p.bottom<=list.bottom&&api.position(anchor)===0,'Missing adjacent '+anchor);
    }
    result.searches[search]=[chosen,selected()];
    click('#nav-back');
    check(q('.ctrl-search').value===search&&selected()==='camera_head','Back lost search');
    click('#clear-query');
  }
  result.lookups={};
  const snapshot=()=>JSON.stringify(Object.fromEntries(
    ['gear_handle','sight_camera_f_stop','sight_reticle_int_knob','aoa_fast_lamp',
     'rear_aoa_slow_lamp','front_throttle_l','tandem_canopy'].map(id=>[id,api.position(id)])));
  for(const [word,keys] of [
    ['breakers','left_bank right_bank aft_left_bank aft_right_bank'],
    ['rear circuit breaker','aft_left_bank aft_right_bank'],
    ['pilot right cb','right_bank'],['sidewalls','pocket_lg pocket_right rear_pocket_lg rear_pocket_right'],
    ['rear left mirror','aft_canopy_l'],['magnetic compass','mag_card'],
    ['main panel','main aft_main'],['joystick','b8_port rear_b8'],
    ['pilot aoa indexer','camera_lights'],['instructor indexer','instructor_aoa'],
    ['aoa hood','indexer_profile'],
    ['hud brackets','camera_assembly'],['kb26a','camera_head'],
    ['pipper','sight_left sight_right'],['projector','sight_left sight_right'],
    ['engine gauges','engines aft_engines'],['leg openings','fore_knees aft_knees']
  ]){
    const field=set('.ctrl-search',word);
    const got=all('[data-inspect]').map(n=>n.dataset.inspect);
    check(got.join(' ')===keys,'Inspection results '+word+' '+got);
    if(word==='projector'||word==='pipper'){
      has(['sight_reticle_int_knob','sight_reticle_depr_knob'],word);
      check(!names().some(x=>x.startsWith('sight_camera_')),'Film camera in '+word);
    }
    if(word==='pilot aoa indexer')has(['aoa_fast_lamp','aoa_onspeed_lamp','aoa_slow_lamp'],word);
    const before=snapshot();
    for(const angle of got){
      if(word==='pilot right cb')key(field,'keydown','Enter');
      else click('[data-inspect="'+angle+'"]');
      check(selected()===angle&&!q('#nav-back').hidden,'Missing '+angle+' or Back');
      click('#nav-back');
      check(field.value===word&&selected()==='camera_head','Lost query after '+angle);
      check(before===snapshot(),'View changed controls '+word);
    }
    result.lookups[word]=got;
    click('#clear-query');
  }
  click('#btn-reset-controls');
  click('[data-area=home]');
  check(selected()==='pilot'&&api.position('front_throttle_r')!==1,'Home or reset');
  return result;
}

// Send actual browser pointer events at unoccluded sample points from
// review_targets.py. A tap selects a row, a drag should only move the view.
export async function verifyClicks({send,click,evaluate,evidence,routes,selector48,screenshot}){
  const settle=()=>evaluate('new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))');
  const read=()=>evaluate(`(()=>{
    const id=document.querySelector('.ctrl-row.selected')?.dataset.cid||null;
    const box=document.querySelector('#gl-canvas').getBoundingClientRect();
    return [id,document.querySelector('[data-cam].active')?.dataset.cam,
      box.left,box.top,box.width,box.height];
  })()`);
  const proof={};
  let fast=null;
  for(const id of ['gear_handle','sight_camera_load_lock','sight_camera_f_stop',
      'sight_camera_test','sight_camera_fps','sight_camera_overrun',
      'clock_set_knob','clock_aux_knob','rear_clock_set_knob','rear_clock_aux_knob',
      'accelerometer_reset','rear_accelerometer_reset','stby_adi_cage_knob','rear_stby_adi_cage_knob',
      'arresting_hook_btn','rear_video_trim','rear_arresting_hook_btn','front_throttle_l','rear_throttle_r','rear_oxygen_supply_lever']){
    const key=routes[id][0];
    const [,,u,v]=evidence[id][key];
    const value=()=>evaluate('ocsInstruments.position('+JSON.stringify(id)+')');
    await click('[data-cam="'+key+'"]');
    await settle();
    const before=await value();
    const [initial,cam,left,top,width,height]=await read();
    if(key!==cam||initial===id)throw Error('Stale preset '+key);
    const x=left+(width+height*u)*.5,y=top+height*(1-v)*.5;
    const mouse=(type,offset=0)=>send('Input.dispatchMouseEvent',{
      type,x:x+offset,y,button:'left',buttons:type==='mouseReleased'?0:1,clickCount:1});
    if(!Object.keys(proof).length){
      await mouse('mousePressed');
      await mouse('mouseMoved',21);
      await mouse('mouseMoved',0);
      await mouse('mouseReleased');
      const [picked]=await read();
      if(picked!==null)throw Error('Drag selected '+picked);
      await click('[data-cam="'+key+'"]');
      await settle();
    }
    await mouse('mousePressed');
    await mouse('mouseReleased');
    const [picked,active]=await read();
    const after=await value();
    console.log('Tap',id,key,picked,active,x,y);
    if(picked!==id||active!==key||before!==after)
      throw Error('Could not select without actuating '+id);
    proof[id]=[key,x,y,before,after];
    if(id==='sight_camera_fps'){
      if(before!==0)throw Error('Expected 24 frames per second');
      const pill='[data-cid="sight_camera_fps"] .ctrl-pills button';
      await click(pill+':last-child');
      // Leave and reopen the angle. Choosing 48 highlights its row.
      // Prove the subsequent canvas tap reselects it from nothing.
      await click('[data-area="panel"]');
      await click('[data-cam="camera_drive"]');
      await settle();
      const [prior,view,l,t,w,h]=await read();
      const [,,xx,yy]=selector48[key];
      const tx=l+(w+h*xx)*.5,ty=t+h*(1-yy)*.5;
      if(prior||view!==key||await value()!==1)throw Error('Expected 48 frames per second');
      await screenshot('layout_fps48');
      for(const type of ['mousePressed','mouseReleased'])
        await send('Input.dispatchMouseEvent',{type,x:tx,y:ty,button:'left',
          buttons:type==='mousePressed'?1:0,clickCount:1});
      const [picked48,active48]=await read();
      if(picked48!==id||active48!==key||await value()!==1)
        throw Error('Could not pick frame selector at 48');
      fast=[key,tx,ty,1,await value()];
      await click(pill+':first-child');
      await settle();
      if(await value()!==0)throw Error('Could not restore 24');
    }
  }
  const results={};
  // Confirm the two outer throttle caps can be found and picked with
  // the levers at idle, at mid travel and fully forward. Restore through
  // the actual review buttons after each seat.
  for(const seat of [0,1]){
    const id=(seat?'rear_':'')+'missile_uncage_switch';
    const throttle=(seat?'rear_':'front_')+'throttle_l';
    results[id]=[];
    const show=async()=>{
      await evaluate(`(()=>{
        const q=document.querySelector('.ctrl-search');
        q.value='${id}';
        q.dispatchEvent(new Event('input'));
        document.querySelector('[data-show="${id}"]').click();
      })()`);
      await settle();
    };
    await click('[data-seat="'+seat+'"]');
    for(const v of [15,50,100]){
      await click('[data-area=left]');
      await evaluate(`(()=>{
        const s=document.querySelector('[data-cid="${throttle}"] input');
        s.value=${v};
        s.dispatchEvent(new Event('input'));
      })()`);
      await show();
      const [,cam,left,top,w,h]=await read();
      const x=left+w*.5,y=top+h*.5;
      await click('#btn-reset-cam');
      await settle();
      if(v===50)await screenshot('layout_uncage_'+seat);
      for(const type of ['mousePressed','mouseReleased'])
        await send('Input.dispatchMouseEvent',{type,x,y,button:'left',
          buttons:type==='mousePressed'?1:0,clickCount:1});
      const [picked,active]=await read();
      const value=await evaluate('ocsInstruments.position("'+throttle+'")');
      if(picked!==id||active!==cam||Math.abs(value-v/100)>1.e-5||
          await evaluate('ocsInstruments.position("'+id+'")')!==0)
        throw Error('Outer throttle cap '+id+' '+v+' '+picked+' '+value);
      results[id].push([active,value]);
    }
    await click('#btn-reset-controls');
  }
  await click('[data-seat="0"]');
  await click('[data-area=home]');
  if(!fast)throw Error('No frame selector travel test');
  return {proof,results,fast};
}
