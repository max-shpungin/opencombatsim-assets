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
    gains:[],pitch:[],nav:[],oxygen:[]};
  const clockwise=(a,b,axis)=>{
    const i=axis==='y'?0:2,j=axis==='y'?1:0;
    const dot=(m,n)=>a[m]*b[n]+a[m+1]*b[n+1]+a[m+2]*b[n+2];
    return Math.atan2(-dot(4*j,4*i),dot(4*i,4*i))*180/Math.PI;
  };
  api.demo('trim');
  const surfaces=diagnostic.surfaces();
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
    const stops=discrete?numberList(e.ocs_stops||e.ocs_detents):[0,1];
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
  }
  api.demo('trim');
  check(Object.keys(report.clockwise).length>=36,'signed wheel count');
  check(Object.keys(report.coaxial).length>=11,'coaxial travel count');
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
    diagnostic.set({[reset]:prior});
    check(!changed(zero,api.pose(physical)),id,'restored matrix');
    report.shafts[id]={zero,values,frames};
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
    bombs_arm_sw:'pilot_stores',cabin_temp_sw:'pilot_env',rear_ejection_sequence_pull_btn:'rear_sequence',
    panel_light_knob:'main',fuel_oxygen_gauge_test_btn:'pilot_aux',iff_code_pull_btn:'pilot_iff',
    iff_selector_2:'pilot_iff',iff_master_pull_btn:'pilot_iff'
  };
  for(const which of ['beacon_sw','formation_knob','nav_knob'])
    poses['rear_lighting_'+which]='pilot_test';
  for(const [seat,p] of [['pilot',''],['rear','rear_']]) {
    const prefix=p||'front_';
    // The pilot B-8 uses the instructor grip view translated by the seat offset.
    const grip=p?'grip':{eye:[.052,-.317,-.083],target:[0,-.434,-.277],fov:54};
    poses[prefix+'trim_pitch']=poses[prefix+'stick_pitch_roll']=grip;
    poses[p+'caution_lamp_test_btn']=seat+'_test';
    poses[p+'stby_adi_pull_btn']=seat+'_cage';
    poses[p+'intercom_sw']=seat+'_transfer';
    poses[p+'tacan_band_sw']=seat+'_tacan';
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
  probe.select(null);
  probe.camera('pilot');
  return results;
}
