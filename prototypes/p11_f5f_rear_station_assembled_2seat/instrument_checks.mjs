/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// This function executes inside the real offline packet. It only uses the
// public owner interface and the same #diagnostic observer as profile.mjs.
export function verifyInstruments() {
  const api=window.ocsInstruments,diagnostic=window.ocsProbe;
  const controls=api.controls(),indicators=diagnostic.indicators();
  const check=(ok,...args)=>{if(!ok)throw Error('Instrument check '+JSON.stringify(args))};
  const numberList=value=>value.split(',').map(Number);
  const close=(a,b,tol=1e-6)=>Math.abs(a-b)<=tol;
  const finite=pose=>pose.length===16&&pose.every(Number.isFinite);
  const changed=(a,b)=>a.some((x,i)=>!close(x,b[i],1e-7));
  const report={controls:Object.keys(controls).length,stops:{},commands:0,legacy:0,
    clockwise:{},coaxial:{},indexers:[],nestedSurfaces:{},
    aliases:{},presses:{},returns:{},lamps:indicators.length,samples:[],signals:[],mechanisms:0,
    gains:[],pitch:[],cage:{},nav:[],oxygen:[]};
  const clockwise=(a,b,axis)=>{
    // Report positive Blender +Y rotation about glTF -Z, and positive
    // +X rotation about glTF +X for the port canopy vanes.
    const i=axis==='y'?0:2,j=axis==='x'||axis==='y'?1:0;
    const dot=(m,n)=>a[m]*b[n]+a[m+1]*b[n+1]+a[m+2]*b[n+2];
    return Math.atan2(-dot(4*j,4*i),dot(4*i,4*i))*180/Math.PI;
  };
  api.demo('trim');
  const surfaces=diagnostic.surfaces();
  // Exercise the full original interval on each actuator after opening
  // its physical catch. The locked cases are exercised separately below.
  const prepare=e=>{
    const positions=[];
    const open=(id,v)=>{
      positions.push([id,api.position(id)]);
      api.command(id,v);
    };
    if(e.ocs_grip_required) {
      api.command(e.ocs_grip_required,1);
      return ()=>api.resetSeat(e.ocs_seat_id);
    }
    if(e.ocs_control_id.includes('_ejection_handgrip_'))return ()=>api.resetSeat(e.ocs_seat_id);
    if(e.ocs_release_catch)open(e.ocs_release_catch,1);
    if(e.ocs_lift_id)open(e.ocs_lift_id,1);
    if(e.ocs_control_id.endsWith('oxygen_diluter_lever'))
      open(e.ocs_control_id.replace('diluter','supply'),1);
    if(e.ocs_unlock_mm!=null)open(e.ocs_coaxial,1);
    if(e.ocs_chute_stage>1)open((e.ocs_seat_id?'rear_':'')+'drag_chute_handle',1);
    if(e.ocs_chute_stage>2)open((e.ocs_seat_id?'rear_':'')+'drag_chute_twist',1);
    return ()=>{for(const [id,v] of positions.reverse())api.command(id,v)};
  };
  for(const [id,e] of Object.entries(controls)) {
    const kind=e.ocs_control_kind,seat=e.ocs_seat_id;
    const target=surfaces[id];
    check(target.length&&target.every(child=>controls[child]),id,'no selectable geometry');
    if(!target.includes(id))report.nestedSurfaces[id]=target;
    check(finite(api.pose(id)),id,'initial matrix');
    if(e.ocs_alias_of) {
      const target=e.ocs_alias_of;
      const initial=api.position(target);
      check(controls[target].ocs_alias_id===id,id,'two-way alias');
      const values=e.ocs_alias_values?numberList(e.ocs_alias_values):null;
      const stops=values?numberList(e.ocs_detents):
        numberList(controls[target].ocs_stops||controls[target].ocs_detents);
      const poses=[];
      for(const [i,v] of stops.entries()) {
        const desired=values?values[i]:v;
        api.command(id,v);
        check(close(api.position(id),v)&&close(api.position(target),desired),id,target,v,desired);
        const current=api.pose(id);
        check(finite(current)&&!changed(current,api.pose(target)),id,'single moving shaft');
        api.command(target,desired);
        check(close(api.position(id),v)&&!changed(current,api.pose(target)),id,'reverse');
        poses.push(current);
      }
      check(changed(poses[0],poses.at(-1)),id,'alias motion');
      const original=numberList(e.ocs_detents);
      const mapped=values||numberList(controls[target].ocs_legacy_values||e.ocs_detents);
      for(const [i,v] of original.entries()) {
        const resolved=api.resolve(id,v,true);
        api.command(id,v,true);
        check(resolved.id===target&&close(resolved.value,mapped[i])&&close(api.position(target),mapped[i]),
          id,'legacy alias',v);
        const index=stops.indexOf(values?v:mapped[i]);
        check(index>=0&&!changed(api.pose(id),poses[index]),id,'legacy alias pose',v);
        report.legacy++;
      }
      report.aliases[id]={target,stops,original,mapped};
      api.command(target,initial);
      continue;
    }
    const discrete=kind.startsWith('toggle_')||kind==='guard'||e.ocs_sound_profile==='rotary_detent'||e.ocs_stops;
    const circular=!discrete&&kind==='rotary'&&Math.abs(e.ocs_range_deg)===360;
    const stops=discrete?numberList(e.ocs_stops||e.ocs_detents):
      circular?Array.from({length:9},(_,i)=>i/8):[0,1];
    const degrees=e.ocs_stops_deg?numberList(e.ocs_stops_deg):null;
    const readings=e.ocs_input_values?numberList(e.ocs_input_values):null;
    const rest=api.position(id);
    if(discrete)check(stops.some(x=>close(x,rest)),id,'between stops',rest,stops);
    if(degrees)check(degrees.length===stops.length,id,'calibration');
    if(readings)check(close(api.read(seat)[e.ocs_input],readings[stops.findIndex(x=>close(x,rest))]),
                      id,'wheel at rest',rest,api.read(seat)[e.ocs_input]);
    if(/tacan_mode_knob$/.test(id))check(close(rest,.5),id,'T/R');
    if(/uhf_function_knob$/.test(id))check(close(rest,.33),id,'MAIN');
    if(kind==='indicator_lamp')continue;
    const restore=prepare(e);
    const poses=[];
    for(const [i,v] of stops.entries()) {
      const q=api.resolve(id,v),result=api.command(id,v);
      check(q.id===id&&close(q.value,v)&&close(result,v)&&close(api.position(id),v),id,v,q,result);
      if(readings)check(close(api.read(seat)[e.ocs_input],readings[i]),id,v,readings[i]);
      // A forked detent path can share the same pitch on two different
      // branches. Compare the actual bat after both axles have moved.
      const matrix=api.pose(e.ocs_branch_id||id);
      if(e.ocs_branch_id) {
        const branch=e.ocs_branch_id, expected=numberList(e.ocs_branch_stops)[i];
        check(close(api.position(branch),expected),id,v,'branch',branch,expected);
        check(controls[branch].ocs_branch_of===id&&controls[branch].ocs_axis!==e.ocs_axis,
              id,'missing transverse pivot');
        check(!poses.some(q=>!changed(q,matrix)),id,'missing throw',v);
      }
      check(finite(matrix),id,'nonfinite');
      if(poses.length)check(changed(poses.at(-1),matrix),id,'stationary',v);
      if(degrees&&poses.length){
        const actual=clockwise(poses.at(-1),matrix,e.ocs_axis);
        check(close(actual,degrees[i]-degrees[i-1],.002),id,'wrong clock angle',actual,degrees);
      }
      poses.push(matrix);
      report.commands++;
    }
    if(circular) {
      // The two end commands represent the same physical orientation.
      // Require all eight consecutive throws and an exact return.
      check(!changed(poses[0],poses.at(-1)),id,'wrap closure');
      const vane=/^(rear_)?canopy_air_vane$/.test(id);
      const axis=vane?'x':'y';
      check(e.ocs_axis===axis,id,'turning axis',axis);
      if(vane)for(const m of poses){
        check([0,1,2,12,13,14].every(k=>close(m[k],poses[0][k],.000002)),id,'vane pivot');
      }
      let sum=0;
      for(let i=1;i<poses.length;++i) {
        const a=clockwise(poses[i-1],poses[i],axis);
        check(close(a,e.ocs_range_deg/8,.002),id,'increment',i,a);
        sum+=a;
      }
      check(close(sum,e.ocs_range_deg,.002),id,'full turn',sum);
      report.clockwise[id]={datum:e.ocs_shape_rest,degrees:sum,steps:8};
    }
    if(degrees||e.ocs_gate_deg)report.stops[id]={stops,degrees:degrees||numberList(e.ocs_gate_deg),
                                               labels:e.ocs_legend,branch:e.ocs_branch_id};
    if(e.ocs_direction&&kind==='rotary'&&e.ocs_axis==='z'&&!degrees) {
      const sequence=discrete?stops:Array.from({length:11},(_,j)=>j/10);
      let total=0;
      api.command(id,sequence[0]);
      let before=api.pose(id);
      for(let i=1;i<sequence.length;++i) {
        api.command(id,sequence[i]);
        const after=api.pose(id);
        const measured=clockwise(before,after,'z');
        const expected=-e.ocs_direction*e.ocs_range_deg*(sequence[i]-sequence[i-1]);
        const gap=measured-expected;
        check(close(gap,360*Math.round(gap/360),.002),id,'clockwise travel',measured,expected);
        total+=measured-360*Math.round(gap/360);
        before=after;
      }
      check(close(total,-e.ocs_direction*e.ocs_range_deg,.002),id,'sum of rotary stops',total);
      report.clockwise[id]={datum:e.ocs_shape_rest??.5,degrees:total,steps:sequence.length-1};
    }
    if(e.ocs_pull_mm) {
      const actual=poses.at(-1).slice(12,15).map((v,i)=>(v-poses[0][12+i])*1000);
      const expected=poses[0].slice(4,7).map(v=>v*e.ocs_pull_mm);
      check(actual.every((v,i)=>close(v,expected[i],.001)),id,'off-axis pull',actual,expected);
    }
    if(e.ocs_coaxial&&(e.ocs_travel_mm||e.ocs_pull_mm)){
      const alias=e.ocs_coaxial,child=controls[alias].ocs_alias_of||alias;
      const rotor=controls[child],initial=api.position(child);
      const angles=rotor.ocs_sound_profile==='rotary_smooth'?[0,.5,1]:
        numberList(rotor.ocs_stops||rotor.ocs_detents);
      const distance=e.ocs_pull_mm||e.ocs_travel_mm;
      const dir=e.ocs_axis==='y'?-1:1;
      const axis=e.ocs_axis==='y'?8:4;
      const expected=poses[0].slice(axis,axis+3).map(x=>x*dir*distance);
      for(const v of angles){
        // Reset the sliding axis before changing trim. Changing the
        // shaft angle while pulled operates the mechanical latch.
        if(id.endsWith('stby_adi_pull_btn'))api.command(id,0);
        api.command(child,v);
        api.command(id,0);
        const before=api.pose(child);
        api.command(id,1);
        const after=api.pose(child);
        const shift=after.slice(12,15).map((x,i)=>(x-before[i+12])*1000);
        check(shift.every((x,i)=>close(x,expected[i],.001)),id,child,'nested slide',v,shift,expected);
        check(!changed(before.slice(0,12),after),id,child,'rotation changed on pull');
        check(close(api.position(child),v),id,child,'rotation reset on pull');
      }
      if(id.endsWith('stby_adi_pull_btn'))api.command(id,0);
      api.command(child,initial);
      report.coaxial[id]={child,distance,stops:angles.length};
    }
    if(e.ocs_lens_material) {
      check(api.level(id)===0,id,'press lit independent lens');
      api.lamp(id,1);
      check(!changed(poses.at(-1),api.pose(id))&&api.level(id)===1,id,'lamp moved button');
      api.release(id);
      check(api.level(id)===1&&!changed(poses[0],api.pose(id)),id,'button reset lamp');
      api.lamp(id,0);
      const travel=Math.hypot(...poses[0].slice(12,15).map((x,i)=>1000*(poses.at(-1)[i+12]-x)));
      check(close(travel,Math.abs(e.ocs_travel_mm),.001),id,'stroke',travel);
      report.presses[id]=travel;
    }
    if(e.ocs_spring_rest!=null) {
      for(const v of stops) {
        api.command(id,v);
        const desired=e.ocs_spring_from==null||e.ocs_spring_from===v?e.ocs_spring_rest:v;
        check(close(api.release(id),desired),id,'spring',v,desired);
      }
      report.returns[id]=e.ocs_spring_rest;
    }
    if(e.ocs_stops) {
      const values=e.ocs_legacy_values?numberList(e.ocs_legacy_values):null;
      for(const [i,v] of numberList(e.ocs_detents).entries()) {
        const target=api.resolve(id,v,true);
        api.command(id,v,true);
        check(stops.some(x=>close(x,target.value))&&close(api.position(id),target.value),id,'legacy',v);
        check(close(api.position(id),values?values[i]:v),id,'unmapped original stop',v);
        if(/tacan_mode_knob$/.test(id))check(close(target.value,[0,.25,.5,1][i]),id,v);
        if(/tacan_channel_tens$/.test(id))check(api.read(seat).tacan_tens===i,id,v);
        report.legacy++;
      }
    }
    api.command(id,rest);
    restore();
  }
  api.demo('trim');
  check(Object.keys(report.clockwise).length>=36,'signed wheel count');
  check(Object.keys(report.coaxial).length>=11,'coaxial travel count');
  report.power={};
  const point=(m,[x,y,z])=>[0,1,2].map(i=>m[i]*x+m[i+4]*y+m[i+8]*z+m[i+12]*1000);
  const local=(m,xyz)=>[0,4,8].map(i=>xyz.reduce((s,x,j)=>s+m[i+j]*(x-1000*m[12+j]),0));
  const sub=(a,b)=>a.map((x,i)=>x-b[i]);
  report.seats={};
  for(const [seat,stem] of ['Front','Rear'].entries()) {
    const pre=stem.toLowerCase()+'_';
    const braces='EjectionSeat_braces_'+stem;
    const other='EjectionSeat_braces_'+(seat?'Front':'Rear');
    const read=(id,angle)=>{
      const m=api.pose(id);
      check(close(Math.atan2(m[6],m[5])*180/Math.PI,angle,.001),id,'angle',angle,m);
      return m;
    };
    const key=(b,type)=>b.dispatchEvent(new KeyboardEvent(type,{key:' ',bubbles:true,cancelable:true}));
    const buttons=id=>[...document.querySelectorAll('[data-cid="'+id+'"] .ctrl-pills button')];
    const initial=diagnostic.component(other);
    const checks=report.seats[stem]={braces,runs:{},switches:{}};
    const lid=pre+'anti_g_dust_cap';
    const cover=document.querySelector('[data-cid="'+lid+'"] input[type="range"]');
    const otherCap=(seat?'front_':'rear_')+'anti_g_dust_cap';
    const original=api.pose(otherCap);
    const idleCap=read(lid,0);
    cover.value=cover.max;
    cover.dispatchEvent(new Event('input'));
    const fullyOpen=read(lid,-107);
    check(api.position(lid)===1&&!changed(api.pose(otherCap),original),lid,'isolated lift');
    cover.dispatchEvent(new Event('change'));
    const released=read(lid,0);
    check(api.position(lid)===0&&!changed(released,idleCap),lid,'dust spring');
    checks.suit={idle:idleCap,lift:fullyOpen,release:released};
    for(const side of 'lr') {
      const grip=pre+'ejection_handgrip_'+side;
      const trigger=pre+'firing_trigger_'+side;
      const peer=controls[grip].ocs_linked_control;
      const [press]=buttons(trigger),[reset]=buttons(grip);
      check(controls[trigger].ocs_grip_required===grip&&press?.disabled,trigger,'stowed');
      const poses=checks.runs[grip]=[];
      for(let degree=0;degree<=63;degree++) {
        const u=degree/63;
        api.command(grip,u);
        check(api.position(peer)===u&&api.position(grip)===u,grip,'linked',degree);
        const pair=diagnostic.component(braces);
        check(close(Math.atan2(pair[6],pair[5])*180/Math.PI,41*Math.max(0,degree-12)/51,.001),
              grip,'brace',degree);
        const left=read(grip,degree),right=read(peer,degree),blade=api.pose(trigger);
        check(!changed(initial,diagnostic.component(other)),grip,'cross-seat linkage');
        if(degree<63) {
          check(press.disabled&&api.command(trigger,1)===0&&
                !changed(blade,api.pose(trigger)),trigger,'premature squeeze',degree);
        }
        poses.push({degree,pair,left,right,blade});
      }
      check(api.command(peer,0)===1&&api.position(grip)===1&&!press.disabled,peer,'lock');
      key(press,'keydown');
      read(trigger,66.8);
      check(api.position(trigger)===1,trigger,'raised');
      key(press,'keyup');
      check(api.position(trigger)===0&&!changed(api.pose(trigger),poses[63].blade),trigger,'spring');
      reset.click();
      check(api.position(peer)===0&&api.position(grip)===0&&press.disabled,peer,'preview reset');
    }
    const adjust=pre+'seat_adjust',lock=pre+'shoulder_harness_lock';
    const [lower,neutral,raise]=buttons(adjust);
    check(lower.textContent==='DOWN'&&raise.textContent==='UP'&&neutral.textContent==='CENTER',
          adjust,'detents');
    const start=read(adjust,0);
    for(const [b,sign] of [[lower,-1],[raise,1]]){
      key(b,'keydown');
      const pose=read(adjust,sign*17);
      const travel=sub(point(pose,[0,18,0]),point(start,[0,18,0]));
      check(sign*travel[2]>5.2,adjust,'direction',travel);
      checks.switches[b.textContent]=pose;
      key(b,'keyup');
      check(!changed(start,api.pose(adjust))&&api.position(adjust)===.5,adjust,'spring');
    }
    for(const [slot,label] of ['AUTO','LOCK'].entries()) {
      api.command(lock,slot);
      checks.switches[label]=read(lock,slot?-24:24);
    }
    api.command(lock,0);
    const flap=pre+'hbu_release',catchId=pre+'hbu_squeeze';
    const rest=read(flap,0),idle=api.pose(catchId);
    check(controls[flap].ocs_release_catch===catchId,flap,'catch binding');
    check(api.command(flap,.4)===0&&!changed(rest,api.pose(flap)),flap,'locked');
    check(api.command(catchId,.93)===.93&&api.command(flap,.5)===0,flap,'squeeze incomplete');
    api.release(catchId);
    const [paddle]=buttons(catchId);
    key(paddle,'keydown');
    const held=api.pose(catchId);
    const gap=sub(point(held,[0,0,0]),point(idle,[0,0,0]));
    check(close(gap[1],-1.42,.001)&&Math.hypot(gap[0],gap[2])<.001,flap,'vertical stroke',gap);
    const rise=checks.hbu=[];
    for(let angle=0;angle<=58;angle++){
      api.command(flap,angle/58);
      rise.push({angle,body:read(flap,angle),held:read(catchId,angle)});
    }
    const lip=sub(point(rise.at(-1).body,[0,0,-34]),point(rest,[0,0,-34]));
    check(lip[1]>28&&lip[2]>15,flap,'lift direction',lip);
    key(paddle,'keyup');
    check(api.position(catchId)===0&&api.position(flap)===1,flap,'release while raised');
    api.command(flap,0);
    check(!changed(rest,api.pose(flap))&&!changed(idle,api.pose(catchId)),flap,'returned');
    const slider=document.querySelector('[data-cid="'+flap+'"] input[type="range"]');
    slider.value='50';
    slider.dispatchEvent(new Event('input'));
    check(api.position(flap)===.5&&api.position(catchId)===1,flap,'one-pointer squeeze');
    slider.dispatchEvent(new Event('change'));
    check(api.position(flap)===.5&&api.position(catchId)===0,flap,'one-pointer release');
    api.command(flap,0);
  }
  api.demo('trim');
  report.regulator={};
  for(const [seat,pre] of ['','rear_'].entries()){
    const supply=pre+'oxygen_supply_lever',diluter=pre+'oxygen_diluter_lever';
    const emergency=pre+'oxygen_emergency_lever',flow=pre+'oxygen_flow_indicator';
    const buttons=(id,labels)=>{
      const controls=[...document.querySelectorAll('[data-cid="'+id+'"] .ctrl-pills button')];
      check(controls.map(b=>b.textContent).join(',')===labels,id,'labels');
      return controls;
    };
    const [off,on]=buttons(supply,'OFF,ON');
    const [mixed,pure]=buttons(diluter,'NORMAL OXYGEN,100% OXYGEN');
    const blades=buttons(emergency,'EMERGENCY,NORMAL,TEST MASK');
    const other=[supply,diluter,emergency].map(id=>id.replace(/^(rear_)?/,seat?'':'rear_'));
    const old=other.map(id=>api.pose(id));
    const checkPose=(key,val,expected)=>{
      const m=api.pose(key);
      // Both starboard rails descend towards the nose by 8.5 degrees.
      // Check the signed angle relative to the engraved plate normal.
      const angle=8.5+Math.atan2(m[6],m[5])*180/Math.PI;
      check(api.position(key)===val&&close(angle,expected,.001),key,'signed stop',val,angle);
      return m;
    };
    const sample=[];
    for(const flag of [0,1]) {
      api.lamp(flow,flag);
      api.set(seat,{oxygen_liters:flag?1.4:4,oxygen_psi:flag?73:190,oxygen_off:flag});
      const before=JSON.stringify(api.read(seat)),initial=diagnostic.signalPoses();
      const sources=Object.keys(initial).filter(k=>Object.keys(initial[k].mapping.inputs)
        .some(key=>key.startsWith('oxygen_')));
      check(sources.length>=6,'oxygen needles and shutters',sources);
      for(const [j,button] of blades.entries()){
        button.click();
        const held=checkPose(emergency,j/2,22*(j-1));
        on.click();
        const opened=checkPose(supply,1,-18);
        check(!mixed.disabled&&pure.classList.contains('active'),supply,'restore');
        mixed.click();
        const normal=checkPose(diluter,0,18);
        off.click();
        const closed=checkPose(supply,0,18),tripped=checkPose(diluter,1,-18);
        check(mixed.disabled&&pure.classList.contains('active')&&
              api.command(diluter,0)===1,diluter,'interlocked');
        check(!changed(held,api.pose(emergency)),emergency,'spurious trip');
        check(api.level(flow)===flag&&JSON.stringify(api.read(seat))===before,flow,'coupling');
        const after=diagnostic.signalPoses();
        for(const name of sources)check(!changed(initial[name].pose,after[name].pose),name,'coupling');
        check(other.every((id,i)=>!changed(old[i],api.pose(id))),supply,'cross-seat trip');
        sample.push({flag,held,opened,normal,closed,tripped});
      }
    }
    report.regulator[supply]={diluter,emergency,flow,sample};
  }
  api.demo('trim');
  report.gearTests={};
  for(const station of ['','rear_']) {
    const warning=station+'lighting_warning_sw';
    for(const which of 'nlr') {
      const lens=station+'gear_down_lamp_'+which;
      const id=station+'gear_down_test_'+which;
      const other=(station?'':'rear_')+'gear_down_lamp_'+which;
      const begin=api.pose(lens);
      const records=report.gearTests[id]=[];
      check(controls[lens].ocs_press_id===id&&controls[lens].ocs_control_kind==='indicator_lamp'&&
            controls[lens].ocs_sound_profile==='silent_lamp',id,'dedicated lamp');
      for(const [demand,test] of [[0,0],[1,0],[0,1],[1,1]]) {
        api.command(warning,test?1:.5);
        api.lamp(lens,demand);
        const old=api.level(lens),neighbour=api.level(other);
        check(old===Math.max(demand,test),lens,'state',old,demand,test);
        api.command(id,1);
        const moved=api.pose(lens);
        const travel=sub(moved.slice(12,15),begin.slice(12,15)).map(x=>1000*x);
        check(close(travel[0],0,.002)&&close(travel[1],0,.002)&&close(travel[2],-2.2,.002),
              id,'push',travel);
        check(api.level(lens)===1&&api.level(other)===neighbour&&api.position(lens)===demand,
              id,'press leaked',lens);
        api.release(id);
        check(!changed(api.pose(lens),begin)&&api.level(lens)===old&&api.level(other)===neighbour,
              id,'spring return',lens);
        records.push({demand,test,travel});
      }
      api.lamp(lens,0);api.command(warning,.5);
    }
  }
  api.demo('trim');
  report.chutes={};
  for(const station of ['','rear_']) {
    const root=station+'drag_chute_',handle=root+'handle',cam=root+'twist',grip=root+'release';
    const pre=station?'Rear_':'';
    const guide=(j,i)=>pre+'Chute_Guide_'+j+'_'+i;
    const parts=[pre+'DragChute_T_Handle',guide(1,1),guide(1,2),pre+'DragChute_Cam',
                 guide(2,1),guide(2,2),pre+'DragChute_Release'];
    const initial=api.pose(grip),states={};
    const angles=mat=>Math.atan2(-mat[1],mat[0])*180/Math.PI;
    check(api.command(cam,1)===0&&api.command(grip,1)===0,root,'unlock out of order');
    for(const [id,count] of [[handle,83],[cam,90],[grip,83]]) {
      const rows=states[id]=[];
      for(let step=0;step<=count;++step) {
        const u=step/count;
        diagnostic.set({[id]:u});
        const transforms=parts.map(name=>diagnostic.component(name));
        const target=transforms.at(-1);
        const expected=82.55*(api.position(handle)+api.position(grip));
        check(close(1000*(target[14]-initial[14]),expected,.002)&&
              close(target[12],initial[12])&&close(target[13],initial[13])&&
              close(angles(target),90*api.position(cam),.002),id,u,'grip path',expected,target);
        rows.push({u,transforms});
      }
      if(id===handle)check(api.release(id)===1&&api.command(grip,1)===0,root,'first stop');
      if(id===cam)check(api.command(handle,0)===1,root,'cannot stow with rotated T');
      if(id===grip)check(api.command(cam,0)===1,root,'cam return while pulling');
    }
    check(api.release(grip)===0&&!changed(api.pose(grip),states[cam].at(-1).transforms.at(-1)),
          root,'spring return to first stop');
    check(api.command(cam,0)===0&&api.command(handle,0)===0&&!changed(api.pose(grip),initial),
          root,'restore T');
    report.chutes[handle]={parts,states};
  }
  // Each input drives a particular subset of the six joints. Exercise
  // handles, independent lights and a mix of asymmetric frame positions.
  api.demo('trim');
  const paired='tandem_canopy',fore='front_canopy_clamshell',aft='rear_canopy_clamshell';
  const lock=['canopy_lever','rear_canopy_lever'];
  const warning=['caution_lamp_canopy','rear_caution_lamp_canopy'];
  const lampPair=v=>warning.every(k=>close(api.level(k),v));
  const home=api.canopy();
  const still=()=>Object.entries(api.canopy()).every(([k,v])=>!changed(home[k],v));
  check(still()&&Object.keys(home).length===6&&lampPair(0),'both locked');
  for(const [i,k] of lock.entries()) {
    api.command(k,1);
    check(still()&&lampPair(1)&&api.position(lock[1-i])===0,k,'unlock');
    api.command([fore,aft][i],.45);
    api.command([fore,aft][i],0);
    check(still()&&lampPair(1)&&api.position(k)===1,k,'returned closed and unlocked');
    api.command(k,0);
    check(still()&&lampPair(0),k,'locked');
    api.lamp(warning[i],1);
    check(close(api.level(warning[i]),1)&&close(api.level(warning[1-i]),0),'individual lens');
    api.lamp(warning[i],0);
  }
  report.hoods=[];
  for(const input of [paired,fore,aft]) {
    const steps=[...new Set([0,.02,.1,.5,...Array.from({length:38},(_,i)=>i+1),
                        ...Array.from({length:11},(_,i)=>38*i/10)])].sort((a,b)=>a-b);
    for(const deg of steps) {
      const value=deg/38;
      api.command(input,value);
      const matrices=api.canopy();
      check(lampPair(deg>0?1:0),input,deg,'lights');
      for(const [i,k] of [fore,aft].entries()) {
        const u=input===paired||input===k?value:0;
        check(close(api.position(k),u)&&api.position(lock[i])===(u>0?1:0),input,k,deg,'clutch');
        const m=matrices[i?'InstructorCanopy_Frame':'PilotCanopy_Frame'];
        check(close(m[5],Math.cos(38*u*Math.PI/180))&&close(m[6],Math.sin(38*u*Math.PI/180)),input,k,deg,'up');
      }
      report.hoods.push({input,value,matrices});
    }
    api.command(input,0);
    check(lampPair(0)&&still(),input,'stowed');
  }
  for(const [front,rear] of [[.25,.75],[1,.33],[.68,.1]]) {
    api.command(fore,front);
    const carry=api.canopy().PilotCanopy_Frame;
    api.command(aft,rear);
    check(!changed(carry,api.canopy().PilotCanopy_Frame),'isolated front');
    api.command(lock[1],0);
    check(api.position(lock[1])===1&&lampPair(1),'prevent false lock');
  }
  api.command(paired,0);
  check(still()&&lampPair(0),'paired reset');
  report.trim={};
  for(const [seat,p] of ['','rear_'].entries()) {
    const lamp=p+'utility_light_',pin=p+'canopy_breaker_pin';
    const button=id=>document.querySelector('[data-cid="'+id+'"] button');
    const key=(id,down)=>button(id).dispatchEvent(new KeyboardEvent(down?'keydown':'keyup',
                                                      {key:' ',cancelable:true}));
    const samples=[];
    api.demo('trim');
    for(const pos of [0,.5,1]) {
      api.command(lamp+'tilt',pos);
      for(let i=0;i<4;i++) {
        const slider=document.querySelector('[data-cid="'+lamp+'lens"] input');
        slider.value=String(i);
        slider.dispatchEvent(new Event('input'));
        const setting=api.utility(seat);
        check(close(api.position(lamp+'lens'),i/3,1e-6)&&setting.white===(i>=2)&&
              setting.flood===(i%2===1),lamp,'lens stop',i,setting);
        for(const level of [0,.37,1]) {
          api.command(lamp+'intensity',level);
          const id=lamp+'btn',before=api.pose(id);
          check(close(api.utility(seat).power,level),id,'dimmer');
          key(id,true);
          const pressed=api.pose(id),on=api.utility(seat);
          const d=pressed.slice(12,15).map((v,j)=>1000*(v-before[12+j]));
          check(d.every((v,j)=>close(v,-1.87*before[8+j],.001))&&on.power===1&&
                api.utility(1-seat).power===0&&close(api.position(lamp+'intensity'),level),
                id,'momentary',d,on);
          key(id,false);
          check(!changed(before,api.pose(id))&&close(api.utility(seat).power,level),id,'release');
          samples.push({pos,i,level,core:on.core,d});
        }
      }
    }
    api.demo('trim');
    const stowed=[];
    for(const value of [0,.5,1]) {
      api.command('tandem_canopy',value);
      const before=api.pose(pin),lid=api.pose('tandem_canopy');
      key(pin,true);
      const d=api.pose(pin).slice(12,15).map((v,j)=>1000*(v-before[12+j]));
      check(d.every((v,j)=>close(v,12*lid[8+j],.001)),pin,'pull',value,d);
      key(pin,false);
      check(!changed(before,api.pose(pin))&&!changed(lid,api.pose('tandem_canopy')),pin,'return');
      stowed.push({value,d});
    }
    report.trim[lamp]={samples,stowed};
  }
  api.demo('trim');
  report.sticks={};
  for(const station of ['front_','rear_']) {
    const id=station+'stick_trigger',prior=api.pose(id);
    const row=document.querySelector('[data-cid="'+id+'"]');
    const buttons=[...row.querySelectorAll('button')];
    check(buttons.length===2&&buttons.every((b,j)=>b.textContent==='Stage '+(j+1)),id,'trigger buttons');
    const inert=station==='rear_';
    check(row.textContent.includes('Inoperative')===inert&&!!controls[id].ocs_inoperative===inert,
          id,'station status');
    const stages=[];
    for(const [j,b] of buttons.entries()) {
      const value=(j+1)/2;
      b.dispatchEvent(new KeyboardEvent('keydown',{key:' ',cancelable:true}));
      const held=api.pose(id);
      const dot=(s,t)=>prior.slice(s,s+3).reduce((r,x,k)=>r+x*held[t+k],0);
      const angle=Math.atan2(dot(8,4),dot(4,4))*180/Math.PI;
      check(close(api.position(id),value)&&close(angle,-8*value,.001)&&b.classList.contains('active'),
            id,'hold',value,angle);
      b.dispatchEvent(new KeyboardEvent('keyup',{key:' ',cancelable:true}));
      check(api.position(id)===0&&!changed(prior,api.pose(id))&&!b.classList.contains('active'),
            id,'release',value);
      stages.push({value,angle,held});
    }
    report.sticks[id]={inert,stages};
    for(const name of ['trim_pitch','trim_roll']) {
      const axis=station+name,start=api.pose(axis),slider=document.querySelector('[data-cid="'+axis+'"] input');
      const samples=[];
      for(const v of [0,1]) {
        slider.value=String(v*100);
        slider.dispatchEvent(new Event('input'));
        samples.push(api.pose(axis));
        check(api.position(axis)===v&&changed(samples.at(-1),start),axis,'held trim',v);
        slider.dispatchEvent(new Event('change'));
        check(api.position(axis)===.5&&!changed(start,api.pose(axis)),axis,'trim return',v);
      }
      report.sticks[axis]={start,samples};
    }
  }
  for(const side of ['l','r']) {
    const lift='front_finger_lift_'+side,alias='rear_finger_lift_'+side;
    const pilot='front_throttle_'+side,aft='rear_throttle_'+side;
    const idle=controls[pilot].ocs_idle_stop;
    for(const [power,lever] of [[pilot,lift],[aft,alias]]) {
      api.command(power,.5);
      api.command(power,0);
      check(api.position(pilot)===idle&&api.position(aft)===idle,power,'IDLE stop');
      const pin=diagnostic.physical(alias);
      for(let j=0;j<=20;j++) {
        api.command(lever,j/20);
        const stem=diagnostic.physical(lift);
        check(!changed(pin,diagnostic.physical(alias)),alias,'second rotation');
        const xyz=local(pin,point(stem,[0,0,-26]));
        const turn=Math.atan2(xyz[1],-xyz[2])*180/Math.PI;
        check(close(turn,j,.001)&&close(Math.hypot(...xyz),26,.001),lever,'angle',turn,j);
      }
      api.command(power,0);
      check(api.position(pilot)===0&&api.position(aft)===0,power,'lift to OFF');
      api.release(lever);
      check(api.position(alias)===0&&api.position(lift)===0,lever,'lower');
      const stops=[];
      for(const value of [0,idle,.5,.78,1]) {
        api.command(power,value);
        const a=api.pose(pilot),b=api.pose(aft);
        const shift=sub(point(b,[0,82,0]),point(a,[0,82,0]));
        const angle=Math.atan2(a[6],a[5])*180/Math.PI;
        check(shift.every((x,i)=>close(x,[0,130,1430][i],.002)),power,'cross-seat',shift);
        check(close(angle,(.5-value)*58,.001),power,'stop',value,angle);
        stops.push([value,angle]);
      }
      report.power[power]={lift:lever,stops,liftDegrees:20,aliasSamples:21};
    }
    api.command(pilot,.5);
  }
  for(const p of ['','rear_']) {
    const arm=(p||'front_')+'throttle_r',e=controls[arm];
    const thumb=p+'flap_thumb_switch',brake=p+'speed_brake_switch';
    const samples=[];
    api.command(e.ocs_lift_id,1);
    api.command(arm,0);
    api.release(e.ocs_lift_id);
    for(const level of [0,e.ocs_idle_stop,.5,.78,1]) {
      api.command(arm,level);
      const grip=api.pose(arm);
      for(const v of [0,.5,1]) {
        api.command(thumb,v);
        api.command(brake,v);
        const shoe=local(grip,point(api.pose(thumb),[0,0,0]));
        const slide=sub(shoe,[22,65,5]);
        const y=8.4*(v-.5);
        check(close(slide[0],0,.002)&&close(slide[2],-y,.002)&&
              close(slide[1],-y*Math.tan(16*Math.PI/180),.002),thumb,'rail',v,slide);
        const cap=sub(local(grip,point(api.pose(brake),[25,0,0])),[4,85.3,4]);
        const angle=Math.atan2(-cap[2],cap[0])*180/Math.PI;
        check(close(cap[1],0,.002)&&close(angle,(v-.5)*12,.002),brake,'rocker',v,cap);
        samples.push({level,v,slide,angle});
        for(const key of [thumb,brake])check(api.release(key)===(p?.5:v),key,'spring response');
      }
    }
    report.power[thumb]={brake,samples,maintained:!p};
    api.command(arm,.5);
  }
  api.demo('trim');
  report.locking={};
  for(const id of ['fuel_auto_balance_sw','select_jett_sw']) {
    const e=controls[id],pull=e.ocs_coaxial;
    check(e.ocs_unlock_mm===2.4&&controls[pull].ocs_travel_mm===2.5,id,'lock dimensions');
    const zero=api.pose(pull),samples=[];
    for(const v of [0,1,.5]) {
      const last=api.position(id);
      check(api.command(id,v)===last,id,'locked at rest');
      api.command(pull,.95);
      check(api.command(id,v)===last,id,'locked below 2.4 mm');
      api.command(pull,1);
      check(api.command(id,v)===v,id,'released');
      const pose=api.pose(id);
      check(api.release(pull)===0&&api.position(id)===v,id,'seat lock');
      const cap=api.pose(id);
      check(!changed(zero,api.pose(pull)),pull,'return to bearing');
      const stroke=Math.hypot(...pose.slice(12,15).map((x,i)=>1000*(x-cap[12+i])));
      check(close(stroke,2.5,.001),id,'positive lock travel',stroke);
      const lateral=id.startsWith('fuel');
      const angle=Math.atan2(cap[lateral?4:5],cap[6])*180/Math.PI;
      check(close(angle,34*(v-.5),.002),id,'signed throw',v,angle);
      samples.push({v,angle,stroke});
    }
    report.locking[id]=samples;
  }
  api.demo('trim');
  for(const [seat,p] of ['','rear_'].entries()){
    const other=1-seat,stem=seat?'Rear_':'',initial=diagnostic.signalPoses();
    const globe=stem+'Dial_Attitude_Ball',plane=stem+'Dial_Standby_Aircraft';
    const shutter=stem+'Dial_StandbyPower';
    const reference=JSON.stringify(api.read(other));
    for(const value of [0,1,.5]) {
      api.command(p+'adi_pitch_trim_knob',value);
      api.command(p+'stby_adi_cage_knob',value);
      const test=diagnostic.signalPoses(),sign=value*2-1;
      const offset=1000*(test[plane].pose[13]-initial[plane].pose[13]);
      check(close(offset,1.9*sign,.001),p,'standby aircraft travel',offset);
      check(close(test[globe].scroll,sign*4*test[globe].mapping.v[1]),p,'pitch scroll');
      check(JSON.stringify(api.read(other))===reference,p,'trim leak');
      report.pitch.push({seat,value,offset,horizonDegrees:api.read(seat).horizon_trim_deg});
    }
    api.command(p+'stby_adi_pull_btn',1);
    api.command(p+'stby_adi_cage_knob',1);
    const caged=diagnostic.signalPoses();
    check(changed(caged[shutter].pose,initial[shutter].pose),p,'cage flag');
    check(!changed(caged[plane].pose,initial[plane].pose),p,'trim while caged');
    api.set(seat,{standby_attitude_off:1});
    api.release(p+'stby_adi_pull_btn');
    check(!changed(caged[shutter].pose,diagnostic.signalPoses()[shutter].pose),p,'lost power flag');
    const pull=p+'stby_adi_pull_btn',knob=p+'stby_adi_cage_knob';
    const row=document.querySelector('[data-cid="'+pull+'"]');
    const selector=document.querySelector('[data-cid="'+knob+'"] input');
    const button=[...row.querySelectorAll('button')].find(b=>b.textContent==='Pull and turn back');
    const held=api.pose(knob);
    check(button&&selector.disabled&&api.position(pull)===1,pull,'latch retained');
    check(api.command(knob,0)===1&&!changed(held,api.pose(knob)),knob,'blocked');
    const off=()=>!changed(caged[shutter].pose,diagnostic.signalPoses()[shutter].pose);
    api.set(seat,{standby_attitude_off:0});
    check(off()&&api.read(seat).standby_attitude_off===0,pull,'power restored while caged');
    api.set(seat,{standby_attitude_off:1});
    button.click();
    check(!selector.disabled&&api.position(pull)===0&&api.position(knob)===.5&&off(),
          pull,'power independent of release');
    api.set(seat,{standby_attitude_off:0});
    check(!off()&&button.textContent==='Pull and turn',pull,'free');
    const cycles=[];
    for(const v of [0,.25,.5,.75,1]) {
      api.command(knob,v);
      const position=api.pose(knob),trim=diagnostic.signalPoses()[plane].pose;
      api.command(pull,1);
      const shaft=api.pose(knob);
      const delta=Math.hypot(...sub(point(shaft,[0,0,0]),point(position,[0,0,0])));
      check(close(delta,2.4,.001)&&off(),pull,'straight pull',v,delta);
      check(api.release(pull)===0&&!off()&&!changed(position,api.pose(knob)),pull,'spring');
      button.click();
      const locked=api.pose(knob),angle=clockwise(shaft,locked,'y');
      check(close(Math.abs(angle),32.4,.001)&&api.position(pull)===1&&off(),pull,'lock',v,angle);
      check(api.release(pull)===1&&!changed(locked,api.pose(knob)),pull,'retained');
      check(!changed(trim,diagnostic.signalPoses()[plane].pose),knob,'protected trim');
      check(JSON.stringify(api.read(other))===reference&&
            api.position((seat?'':'rear_')+'stby_adi_pull_btn')===0,pull,'cross-seat');
      button.click();
      check(!off()&&api.position(knob)===v&&!changed(position,api.pose(knob)),knob,'unlock',v);
      cycles.push({v,position,shaft,delta,locked,angle});
    }
    report.cage[pull]={knob,held,cycles};
    api.demo('trim');
    const range=stem+'Dial_HSI_range_flag',course=stem+'Dial_HSI_Course';
    const windows=[stem+'Dial_HSI_ToFrom',stem+'Dial_HSI_df'];
    for(const v of [0,1,2]) {
      api.set(seat,{hsi_range_flag:1,course_deg:280,hsi_df:v,to_from:v});
      const sampled=diagnostic.signalPoses();
      const slide=1000*(sampled[range].pose[13]-initial[range].pose[13]);
      check(close(slide,-5.48,.001),p,'range flag',slide);
      for(const key of windows) {
        const part=sampled[key],step=part.mapping.v[1];
        check(close(part.scroll,step*(v-(key===windows[0]?1:0))),key,'indication',v);
        check(!changed(part.pose.slice(0,12),sampled[course].pose),key,'course alignment',v);
      }
      report.nav.push({seat,v,slide});
    }
    for(const [key,scale,rest] of [
        ['oxygen_liters',[[0,-90],[1,-54],[2,-18],[3,18],[4,54],[5,90]],30.6],
        ['oxygen_psi',[[0,-90],[20,-72],[40,-54],[60,-36],[80,-18],[100,0],
          [200,22.5],[300,45],[400,67.5],[500,90]],-16.2]]) {
      const id=stem+'Needle_'+key,base=initial[id].pose;
      for(const [value,expected] of scale) {
        api.set(seat,{[key]:value});
        const pose=diagnostic.signalPoses()[id].pose;
        const dot=i=>base[i]*pose[0]+base[i+1]*pose[1]+base[i+2]*pose[2];
        const result=rest+Math.atan2(dot(8),dot(0))*180/Math.PI;
        check(close(result,expected,.0001),id,'scale',result,expected);
        report.oxygen.push({seat,key,value,expected,result});
      }
    }
    api.demo('trim');
  }
  for(const [seat,p] of ['','rear_'].entries()) {
    const gains={pitch:'pitch',scale:'scale',cursor:'cursor',bright:'light',video:'video',pers:'halo'};
    for(const [knob,signal] of Object.entries(gains)) {
      const id=p+'radar_'+knob+'_knob';
      for(const v of [0,1,.5]) {
        api.command(id,v);
        const matrix=diagnostic.scopeLevels().apq;
        check(close(matrix[seat][signal],2*v)&&close(matrix[1-seat][signal],1),id,'gain or leak');
      }
      report.gains.push(id);
    }
  }
  for(const [id,sample] of [['rear_video_trim',s=>s.apq[1].video],
      ['rwr_int_knob',s=>s.alr],['sight_reticle_int_knob',s=>s.reticle]]) {
    for(const v of [0,1,.5]) {
      api.command(id,v);
      check(close(sample(diagnostic.scopeLevels()),2*v),id,'trace gain');
    }
    report.gains.push(id);
  }
  api.lamp('rwr_search_btn',1);
  api.command('rwr_dim_knob',.1);
  check(close(api.level('rwr_search_btn'),.2),'RWR indicator level');
  report.gains.push('rwr_dim_knob');
  api.demo('trim');
  const states={slow:'100',slightlySlow:'110',onSpeed:'010',slightlyFast:'011',fast:'001',off:'000'};
  const lamps=['slow','onspeed','fast'];
  for(const [s,p] of ['','rear_'].entries()){
    const colors=lamps.map(key=>controls[p+'aoa_'+key+'_lamp'].ocs_lens_color);
    check(String(colors)==='red,green,yellow',p,'indexer palette',colors);
    for(const [key,wanted] of Object.entries(states)){
      api.indexer(s,key);
      const read=prefix=>lamps.map(k=>api.level(prefix+'aoa_'+k+'_lamp')).join('');
      check(read(p)===wanted&&read(p?'':'rear_')==='000',key,'indexer illumination',read(p));
      report.indexers.push({seat:s,state:key,lamps:wanted});
    }
  }
  for(const p of ['','rear_']) {
    const fire=p+'fire_'+(p?'':'warning_')+'l_lamp';
    const master=p+'master_caution_btn',test=p+'lighting_warning_sw';
    const opposite=p?'':'rear_';
    api.command(test,1);
    for(const {id} of indicators) {
      const l=controls[id],inSeat=l.ocs_seat_id===Number(!!p);
      const emits=inSeat&&!id.endsWith('oxygen_flow_indicator')||/(^|_)fire_(warning_)?[lr]_lamp$/.test(id);
      check(api.level(id)===Number(emits),id,p,'local test',api.level(id),emits);
    }
    api.command(opposite+'lighting_warning_sw',1);
    for(const s of ['','rear_'])for(const color of ['slow','onspeed','fast']) {
      check(!api.level(s+'aoa_'+color+'_lamp'),'simultaneous test',s,color);
    }
    check(api.level(fire)===1,fire,'double test');
    api.release(test);
    api.release(opposite+'lighting_warning_sw');
    for(const {id} of indicators)check(api.level(id)===0,id,'test release');
    api.lamp(master,1);api.lamp(fire,1);
    api.command(p+'lighting_interior_sw',0);api.release(p+'lighting_interior_sw');
    check(api.level(master)===1,master,'FLT INSTR OFF');
    api.command(p+'lighting_flt_instr_knob',.5);
    api.command(p+'lighting_flood_knob',.859);
    check(api.level(master)===.2&&api.level(fire)===1,master,'dim or fire');
    api.command(p+'lighting_flood_knob',.86);
    check(api.level(master)===1,master,'three o clock');
    api.command(p+'lighting_flood_knob',0);
    api.command(p+'lighting_interior_sw',1);api.release(p+'lighting_interior_sw');
    check(api.level(master)===1,master,'BRT');
    api.demo('trim');
    const cells=Object.keys(controls).filter(id=>id.startsWith(p+'caution_lamp_')&&controls[id].ocs_lens_material);
    check(cells.length===21&&cells.filter(id=>controls[id].ocs_lamp_test_only).length===3,p,'matrix',cells);
  }
  const names=indicators.map(m=>m.id),materials=indicators.map(m=>m.material);
  const wanted=Object.keys(controls).filter(id=>controls[id].ocs_control_kind==='indicator_lamp'||controls[id].ocs_lens_material);
  check(String([...names].sort())===String(wanted.sort()),'address coverage',wanted.filter(k=>!names.includes(k)));
  check(new Set(names).size===names.length,'duplicate addresses');
  for(const [i,lens] of indicators.entries()) {
    const e=controls[lens.id];
    if(e.ocs_lens_material)check(lens.material===e.ocs_lens_material, lens.id,lens.material);
    if(e.ocs_legend_lens||e.ocs_lens_material)
      check(materials.indexOf(lens.material)===i,lens.id,'material shared',lens.material);
  }
  for(const [i,seat] of [0,1].entries()){
    const ranges=api.ranges(seat),other=JSON.stringify(api.read(1-i));
    const rest=diagnostic.signalPoses();
    const names=Object.keys(rest).filter(name=>rest[name].seat===seat);
    for(const name of names) {
      const n=rest[name];
      check(Number(n.pose[14]>.5)===seat&&name.startsWith('Rear_')===!!seat,name,'wrong desk');
    }
    report.mechanisms+=names.length;
    for(const [key,[lo,hi,normal]] of Object.entries(ranges)){
      check(lo<hi&&lo<=normal&&normal<=hi,key,'scale',lo,hi,normal);
      const matching=names.filter(name=>key in rest[name].mapping.inputs);
      check(matching.length,key,'no binding');
      const changedParts=new Set();
      for(const val of [lo,hi,lo+.371*(hi-lo)]) {
        api.set(seat,{[key]:val});
        check(close(api.read(seat)[key],val),key,'readback');
        const sample=diagnostic.signalPoses();
        for(const name of matching){
          const a=rest[name],b=sample[name];
          check(finite(b.pose)&&Number.isFinite(b.scroll),name,key,val);
          if(b.mapping.tube||changed(a.pose,b.pose)||a.scroll!==b.scroll)changedParts.add(name);
        }
      }
      api.set(seat,{[key]:normal});
      check(JSON.stringify(api.read(1-i))===other,key,'cross-station leak');
      check(changedParts.size,key,'no visual response');
      report.signals.push({seat,key,lo,hi,normal,changed:[...changedParts]});
    }
  }
  {
    // Actual rendered world transforms, UVs and decoded values. Camera test
    // is a contact, independent film and motor signals belong to the host.
    api.demo('trim');
    report.camera={feet:[],drive:[],shutter:[]};
    const datum=diagnostic.signalPoses();
    const pilotStart=JSON.stringify(api.read(0)),otherStart=JSON.stringify(api.read(1));
    const wheel='Dial_CameraMotor',mask='Dial_Camera';
    const axes=['sight_camera_test','sight_camera_load_lock','sight_camera_overrun',
      'sight_camera_fps','sight_camera_f_stop'];
    for(const id of axes)check(controls[id].ocs_seat_id===0,id,'pilot installation');
    const button=axes[0],before=api.pose(button);
    api.command(button,1);
    const pushed=api.pose(button);
    const travel=pushed.slice(12,15).map((x,k)=>1000*(x-before[12+k]));
    check(close(travel[0],-1.5,.001)&&Math.hypot(...travel.slice(1))<.001,button,'press',travel);
    check(JSON.stringify(api.read(0))===pilotStart,button,'generated a reading');
    check(api.release(button)===0&&!changed(api.pose(button),before),button,'return');
    report.camera.test_mm=travel;
    const controlsAtRest=axes.map(id=>api.pose(id));
    check(datum[mask].mapping.inputs.no_film[2]===1&&api.read(0).no_film===1,'NO FILM rest');
    for(const value of [1,0,.5,1,0]){
      api.set(0,{no_film:value});
      const moved=diagnostic.signalPoses()[mask];
      const dy=(moved.pose[13]-datum[mask].pose[13])*1000;
      check(close(dy,11.42*(1-value),.001)&&close(moved.scroll,(value-1)*moved.mapping.v[1]),
        mask,'shutter',value,dy,moved.scroll);
      report.camera.shutter.push({value,dy,scroll:moved.scroll});
    }
    for(const ft of [0,1,8.99,9,9.99,10,19.999,20,37,50,61,64.99,65]){
      api.set(0,{camera_film_ft:ft});
      const poses=diagnostic.signalPoses();
      const digits=['Dial_Film_0','Dial_Film_1'].map((id,index)=>{
        const step=poses[id].mapping.v[1],digit=poses[id].scroll/step;
        check(close(digit,Math.floor(ft/(index?1:10))%10),id,'counter',ft,digit);
        return Math.round(digit);
      });
      report.camera.feet.push({ft,digits});
    }
    for(let deg=0;deg<=360;deg+=15){
      api.set(0,{camera_motor_deg:deg});
      const q=diagnostic.signalPoses()[wheel].pose;
      const a=deg*Math.PI/180;
      check(close(q[5],Math.cos(a),.000002)&&close(q[6],-Math.sin(a),.000002)&&
        [0,1,2,12,13,14].every(k=>close(q[k],datum[wheel].pose[k])),wheel,'motor',q,deg);
      report.camera.drive.push(deg);
    }
    check(JSON.stringify(api.read(1))===otherStart,'Camera affected the rear station');
    check(axes.every((id,i)=>!changed(api.pose(id),controlsAtRest[i])),'Reading changed an actuator');
    api.demo('trim');
    check(JSON.stringify(api.read(0))===pilotStart,'Camera reset');
  }
  for(const key of ['turn','flags','test0','test1','dim','trim']){
    api.demo(key);
    if(key==='turn'||key==='dim')
      check(api.position('gear_handle')===1&&api.position('rear_gear_handle')===1,'up',key);
    report.samples.push({key,pilot:api.read(0),instructor:api.read(1),lights:diagnostic.lights()});
  }
  api.demo('trim');
  // Observe the actual transforms used by the offline viewer. Retain the
  // physical world pose including any transformed parent and nested shaft.
  report.shafts={};
  for(const [id,e] of Object.entries(controls)) {
    if(e.ocs_alias_of)continue; // one physical actuator per shared shaft
    const restore=prepare(e);
    const physical=e.ocs_branch_id||id;  // outer tilt also drives the lateral branch
    const reset=e.ocs_branch_of||id;
    const rest=api.position(id),prior=api.position(reset);
    const discrete=e.ocs_stops||(
      e.ocs_control_kind.startsWith('toggle_')||e.ocs_sound_profile==='rotary_detent'
      ?e.ocs_detents:null);
    const values=e.ocs_control_kind==='indicator_lamp'?[rest]:
      discrete?numberList(discrete):
      (e.ocs_control_kind==='guard'||id.endsWith('uhf_preset_set_btn'))?[0,1]:Array.from({length:11},(_,i)=>i/10);
    const zero=api.pose(physical);
    const frames=[];
    for(const u of values) {
      diagnostic.set({[id]:u});
      const m=api.pose(physical);
      check(finite(m)&&close(api.position(id),u),id,'readback',u);
      frames.push(m);
    }
    if(id.includes('_ejection_handgrip_'))api.resetSeat(e.ocs_seat_id);
    diagnostic.set({[reset]:prior});
    check(!changed(zero,api.pose(physical)),id,'restored matrix');
    report.shafts[id]={zero,values,frames};
    restore();
  }
  api.demo('trim');
  // Retain the measured world poses at each end and midpoint of every
  // angular calibration segment. This also covers secondary functions
  // sharing a pivot, for example course and heading on the HSI.
  report.scales={};
  const origin=diagnostic.signalPoses();
  for(const [name,{mapping,seat,pose}] of Object.entries(origin)) {
    if(!mapping.angle)continue;
    const readings={};
    for(const [key,knots] of mapping.angle) {
      const [low,high,datum]=mapping.inputs[key];
      const x=knots.map(([value])=>value);
      check(x.length>=2&&x.every((u,k)=>k===0||u>x[k-1]),name,key,'unsorted');
      if (key==='oxygen_psi')x.push(0,20,40,60,80,100,200,300,400,500);
      if (key==='oxygen_liters')x.push(...Array.from({length:26},(_,k)=>k/5));
      const values=Array.from(new Set([low,high,datum,...x])).filter(v=>v>=low&&v<=high)
        .sort((a,b)=>a-b);
      const tests=values.flatMap((v,j)=>j===0?[v]:[(v+values[j-1])/2,v]);
      readings[key]=tests.map(value=>{
        api.set(seat,{[key]:value});
        const sample=diagnostic.signalPoses()[name].pose;
        check(finite(sample),name,key,value);
        return [value,sample];
      });
      api.set(seat,{[key]:datum});
      check(!changed(pose,diagnostic.signalPoses()[name].pose),name,key,'return to datum');
    }
    report.scales[name]={pose,readings};
  }
  api.demo('trim');
  return report;
}

// Compare the selected parent's actual pixels with the child's. Use the
// existing close-up pose where each attached part can normally be seen.
export function verifySelections() {
  const probe=window.ocsProbe,gl=document.querySelector('#gl-canvas').getContext('webgl2');
  const poses={
    rear_finger_lift_l:'pilot_lifts',rear_finger_lift_r:'pilot_lifts',
    bombs_arm_sw:'pilot_stores',cabin_temp_sw:'pilot_env',rear_ejection_sequence_pull_btn:'rear_sequence',
    panel_light_knob:'main',fuel_oxygen_gauge_test_btn:'pilot_aux_face',iff_code_pull_btn:'pilot_iff_face',
    iff_selector_2:'pilot_iff_face',iff_master_pull_btn:'pilot_iff_face'
  };
  for(const which of ['beacon_sw','formation_knob','nav_knob'])
    poses['rear_lighting_'+which]='pilot_test_face';
  for(const [seat,p] of [['pilot',''],['rear','rear_']]) {
    const prefix=p||'front_';
    // The pilot B-8 uses the instructor grip view translated by the seat offset.
    const grip=p?'grip':{eye:[.052,-.317,-.083],target:[0,-.434,-.277],fov:54};
    poses[prefix+'trim_pitch']=poses[prefix+'stick_pitch_roll']=grip;
    poses[p+'caution_lamp_test_btn']=seat+'_test_face';
    poses[p+'stby_adi_pull_btn']=seat+'_cage';
    poses[p+'intercom_sw']=seat+'_transfer_face';
    poses[p+'tacan_band_sw']=seat+'_tacan';
    for(const which of 'nlr')poses[p+'gear_down_test_'+which]=p?'aft_mount':'mount';
  }
  const snap=(id,camera)=>{
    probe.select(id);
    probe.frame(camera);
    const pixels=new Uint8Array(gl.drawingBufferWidth*gl.drawingBufferHeight*4);
    gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    if(gl.getError())throw Error('Selection capture '+id);
    return pixels;
  };
  const results={};
  for(const [id,targets] of Object.entries(probe.surfaces())) {
    if(targets.includes(id))continue;
    const view=poses[id];
    if(!view||targets.length!==1)throw Error('No unique surface proof for '+id);
    const camera=typeof view==='string'?{}:view;
    if(typeof view==='string')probe.camera(view);
    const off=snap(null,camera),parent=snap(id,camera),child=snap(targets[0],camera);
    let visible=0;
    for(let i=0;i<off.length;i+=4) {
      for(let j=i;j<i+4;j++)if(parent[j]!==child[j])throw Error('Selection leaked '+id);
      if([i,i+1,i+2].some(j=>Math.abs(off[j]-parent[j])>2))visible++;
    }
    if(!visible)throw Error('No highlighted pixels for '+id);
    results[id]={view,child:targets[0],pixels:visible};
  }
  // The release head, switch lever or canopy frame can hide a driving
  // shaft completely. Check the visible part in its own close view.
  const together=[
    ['fuel_auto_balance_pull_btn','fuel_auto_balance_sw','toggle_lock'],
    ['select_jett_pull_btn','select_jett_sw','jett_sleeve'],
    ['tandem_canopy','front_canopy_clamshell','hatch_profile'],
    ['tandem_canopy','rear_canopy_clamshell','hatch_profile']
  ];
  for(const side of ['','rear_'])for(const stage of ['handle','twist'])
    together.push([side+'drag_chute_'+stage,side+'drag_chute_release',side?'rear_chute':'pilot_chute']);
  const linked=[],mapping=probe.surfaces();
  for(const [id,part,view] of together) {
    if(!mapping[id].includes(id)||!mapping[id].includes(part))throw Error('Missing linked surface '+id);
    probe.camera(view);
    const off=snap(null,{}),group=snap(id,{}),single=snap(part,{});
    let pixels=0,matched=0;
    for(let i=0;i<off.length;i+=4) {
      if(Math.max(Math.abs(single[i]-off[i]),Math.abs(single[i+1]-off[i+1]),
          Math.abs(single[i+2]-off[i+2]))<=2)continue;
      pixels++;
      if(single[i]===group[i]&&single[i+1]===group[i+1]&&single[i+2]===group[i+2])matched++;
    }
    if(!pixels||!matched)throw Error('No shared highlight '+id+' / '+part);
    linked.push({id,part,view,pixels,matched});
  }
  probe.select(null);
  probe.camera('pilot');
  return {selection:results,linkedSelection:linked};
}
