/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Visual signal adapter for the F-2 instrument mechanisms. Values are supplied
// by the caller. No navigation, engine, sensor or other aircraft model runs here.
const radian = Math.PI/180;
function knots(points, value) {
  for (let i=1;i<points.length;i++) {
    const [x,a]=points[i-1], [y,b]=points[i];
    if(value<=y) return a+(b-a)*(value-x)/(y-x);
  }
  return points.at(-1)[1];
}
function sampleWheel(value,divisor,modulus) {
  return divisor ? Math.floor((value+1e-7)/divisor)%modulus : value;
}
function positionInstrument(node,t,q) {
  const r=node.instrument, values=node.values;
  let angle=0;
  if(r.angle) {
    for(const [key,stops] of r.angle)angle+=knots(stops,values[key])-knots(stops,r.inputs[key][2]);
    q=quatMul(q,quatFromAxisAngle(r.axis||'z',(r.sign??(r.axis==='y'?1:-1))*angle*radian));
  }
  if(r.slide) {
    const [name,distance,offset]=r.slide;
    // Caging presents the mechanical OFF shutter independently of a
    // power-loss signal. Releasing the knob leaves a supplied failure set.
    const pull=(node.station?'rear_':'')+'stby_adi_pull_btn';
    const v=name==='standby_attitude_off'?Math.max(values[name],state.controlValues[pull]||0):values[name];
    const d=(v-r.inputs[name][2])*distance*.001, a=(angle+offset)*radian;
    t[0]+=Math.cos(a)*d;
    t[1]-=Math.sin(a)*d;
  }
  if(r.v) {
    const [key,step,div,mod]=r.v;
    const [lo,hi,datum]=r.inputs[key];
    const value=r.v_trim?Math.max(lo,Math.min(hi,values[key]+values[r.v_trim])):values[key];
    node.scroll=step*(sampleWheel(value,div,mod)-sampleWheel(datum,div,mod));
  }
  return q;
}
function hoodAngle(law,t) {
  if(law[0]!=='4bar') {
    const [a,b,c,d,e,f]=law;
    return t*(a+(b+t*(c+d*t))/(1+t*(e+f*t)));
  }
  if(t===0)return 0;
  // Two fixed bearings C,D and two lifting pins A,B. Intersect
  // the circles after rotating AB by the selected hood angle.
  const [,k,ay,az,by,bz,cy,cz,dy,dz]=law;
  const st=Math.sin(t),ct=Math.cos(t);
  const u=(by-ay)*ct-(bz-az)*st, v=(by-ay)*st+(bz-az)*ct;
  const x=dy-cy-u,h=dz-cz-v,d=Math.hypot(x,h);
  const r=(ay-cy)**2+(az-cz)**2, s=(by-dy)**2+(bz-dz)**2;
  const a=(r-s+d*d)/(2*d),b=Math.sqrt(r-a*a);
  const m=(x*a-h*b)/d,n=(h*a+x*b)/d;
  const delta=(y,z,p,q)=>Math.atan2(y*q-z*p,y*p+z*q);
  if(k===1)return delta(by-dy,bz-dz,cy+m+u-dy,cz+n+v-dz);
  const crank=delta(ay-cy,az-cz,m,n);
  return k?t-crank:crank;
}
const pairedCover='tandem_canopy', pilotCover='front_canopy_clamshell', instructorCover='rear_canopy_clamshell';
const hatchKeys=[pilotCover,instructorCover],latchKeys=['canopy_lever','rear_canopy_lever'];
function showHatch(panel,id,v) {
  // Frame stroke and lock handle are separate inputs (Fig 1-68).
  // For a one-slider preview, release a locked handle and put only
  // that auto-released handle back when returning to the sill.
  const c=state.controlValues;
  for(const [i,k] of hatchKeys.entries()) {
    if(id!==pairedCover&&id!==k)continue;
    const latch=latchKeys[i];
    if(v>0&&c[latch]===0) {
      c[latch]=1;
      panel.autoRelease[i]=true;
    } else if(v===0&&panel.autoRelease[i]) {
      c[latch]=0;
      panel.autoRelease[i]=false;
    }
    c[k]=v;
  }
  c[pairedCover]=c[instructorCover];
}
function prepareInstruments(sc) {
  const station=()=>({values:{},ranges:{},dim:false});
  const panel=sc.panel={desks:[station(),station()],nodes:new Map(),levels:{},indicators:new Set()};
  panel.autoRelease=[false,false];
  for(const node of sc.nodes) {
    const e=node.extras;
    for(const i of node.children)sc.nodes[i].parent=node;
    if(e.ocs_control_id)panel.nodes.set(e.ocs_control_id,node);
    if(e.ocs_control_kind==='indicator_lamp'||e.ocs_lens_material)panel.indicators.add(e.ocs_control_id);
  }
  for(const node of sc.nodes) {
    const e=node.extras;
    if(e.ocs_canopy_driver) {
      node.hinge=JSON.parse(e.ocs_canopy_law);
      node.limitDeg=panel.nodes.get(e.ocs_canopy_driver).extras.ocs_hood_deg;
    }
    let owner=node;
    for(let parent=node;parent;parent=parent.parent) {
      if(parent.extras.ocs_light_group)node.lighting=parent.extras.ocs_light_group;
      if(!owner.extras.ocs_control_id&&parent.extras.ocs_control_id)owner=parent;
    }
    node.owner=owner;
    node.station=owner.extras.ocs_seat_id??e.ocs_instrument_seat??
        Number(/^(Rear_|Instructor_)/.test(node.name));
    const desk=panel.desks[node.station];
    if(e.ocs_instrument) {
      if(e.ocs_instrument_seat!==node.station)throw Error('Invalid instrument seat '+node.name);
      const r=node.instrument=JSON.parse(e.ocs_instrument);
      node.lighting=r.group;
      node.values=desk.values;
      for(const [k,range] of Object.entries(r.inputs)) {
        if(k in desk.ranges&&String(range)!==String(desk.ranges[k]))throw Error('Signal conflict '+k);
        desk.ranges[k]=range;
        desk.values[k]=range[2];
      }
    }
    if(e.ocs_control_id) {
      const detent=e.ocs_sound_profile==='rotary_detent'||e.ocs_control_kind.startsWith('toggle_');
      node.legacy=e.ocs_detents?.split(',').map(Number)||[];
      node.stops=e.ocs_stops?.split(',').map(Number)||(detent?node.legacy:[]);
      if(node.stops.some((v,i,a)=>!(v>=0&&v<=1)||i&&a[i-1]>=v))
        throw Error('Invalid actuator calibration '+node.name);
      node.degrees=e.ocs_stops_deg?.split(',').map(Number);
      node.gate=e.ocs_gate_deg?.split(',').map(Number);
      node.branch=e.ocs_branch_stops?.split(',').map(Number);
      if(node.degrees&&node.degrees.length!==node.stops.length)throw Error('Stops '+node.name);
      node.labels=(e.ocs_legend||e.ocs_positions||e.ocs_throw_labels)?.split(',');
      node.aliasValues=e.ocs_alias_values?.split(',').map(Number);
      node.legacyMap=e.ocs_legacy_values?.split(',').map(Number);
      if(node.legacyMap&&(node.legacyMap.length!==node.legacy.length||
         !node.legacyMap.every(v=>node.stops.includes(v))))throw Error('Legacy calibration '+node.name);
      node.valuesByStop=e.ocs_input_values?.split(',').map(Number);
    }
  }
}
function nearest(stops,v) {
  return stops.reduce((best,x)=>Math.abs(v-x)<Math.abs(v-best)?x:best);
}
function restPosition(ctrl) {
  const node=activeScene().panel.nodes.get(ctrl.control_id),e=node.extras;
  if(e.ocs_alias_of)return aliasInput(node,restPosition({control_id:e.ocs_alias_of}));
  if(e.ocs_spring_rest!=null||e.ocs_rest!=null)return e.ocs_rest??e.ocs_spring_rest;
  if(/tandem_canopy|toe_brake|ejection_handgrip|firing_trigger/.test(ctrl.control_id))return 0;
  if(e.ocs_control_kind==='rotary'&&node.stops.length)return nearest(node.stops,.5);
  return ['axis_lever','rotary','toggle_3pos'].includes(e.ocs_control_kind)?.5:0;
}
function resetPanel(sc) {
  for(const desk of sc.panel.desks) {
    for(const [key,values] of Object.entries(desk.ranges))desk.values[key]=values[2];
    desk.dim=false;
    desk.cage=null;
  }
  sc.panel.autoRelease.fill(false);
  sc.panel.sightLamp=false;
  sc.panel.levels={};
}
function assignReadings(sc,seat,data) {
  const desk=sc.panel.desks[seat];
  if(!desk)throw Error('Invalid station');
  const patch={};
  for(const [key,v] of Object.entries(data)) {
    if(!Object.hasOwn(desk.ranges,key)||!Number.isFinite(v))throw Error('Invalid input '+key);
    const [low,high]=desk.ranges[key];
    patch[key]=Math.max(low,Math.min(high,v));
  }
  Object.assign(desk.values,patch);
}
function aliasInput(n,value) {
  if(!n.aliasValues)return value;
  return n.legacy[n.aliasValues.indexOf(value)]??0;
}
function resolveControl(panel,id,val,legacy=false) {
  const n=panel.nodes.get(id);
  if(!n||!Number.isFinite(val)||val<0||val>1)throw Error('Invalid control '+id);
  if(n.extras.ocs_alias_of) {
    if(n.aliasValues)val=n.aliasValues[n.legacy.indexOf(nearest(n.legacy,val))];
    return resolveControl(panel,n.extras.ocs_alias_of,val,legacy);
  }
  if(legacy&&n.legacyMap)val=n.legacyMap[n.legacy.indexOf(nearest(n.legacy,val))];
  if(n.stops.length)val=nearest(n.stops,val);
  return {id,value:val,index:n.stops.indexOf(val)};
}
function actuator(sc,requested,value,legacy=false) {
  const panel=sc.panel,resolved=resolveControl(panel,requested,value,legacy),id=resolved.id;
  let val=resolved.value;
  const n=panel.nodes.get(id),e=n.extras,stops=n.stops;
  const old=state.controlValues[id];
  if(e.ocs_canopy_driver)showHatch(panel,id,val);
  const latch=latchKeys.indexOf(id);
  if(latch>=0) {
    if(!val&&state.controlValues[hatchKeys[latch]]>0)return old;
    panel.autoRelease[latch]=false;
  }
  const desk=panel.desks[n.station];
  const key=id.replace(/^rear_/,'');
  // The seat stays latched after either handgrip reaches its full
  // stroke. Only a reviewer reset re-stows the linked mechanism.
  if(id.includes('_ejection_handgrip_')&&old===1)return 1;
  if(e.ocs_grip_required&&state.controlValues[e.ocs_grip_required]!==1)return old;
  if(e.ocs_release_catch&&val>old&&state.controlValues[e.ocs_release_catch]!==1)return old;
  if(key==='oxygen_diluter_lever'&&state.controlValues[
      id.replace('diluter','supply')]===0)val=1;
  // Later pressure-demand regulator, Fig. 1-67. Only the local
  // diluter handle trips, never a pressure, flow or gauge source.
  if(key==='oxygen_supply_lever'&&val===0)
    state.controlValues[id.replace('supply','diluter')]=1;
  if(key==='stby_adi_pull_btn') {
    // Fig. 1-57. A straight pull springs back. While pulled, rotation
    // engages the latch without translating the miniature aircraft.
    // Turning back to the entry angle releases it in this local study.
    if(val===1) {
      if(!desk.cage)desk.cage={origin:state.controlValues[e.ocs_coaxial],locked:false};
      desk.cage.held=true;
    } else if(desk.cage) {
      desk.cage.held=false;
      if(desk.cage.locked)val=1;
      else desk.cage=null;
    }
  }
  if(key==='stby_adi_cage_knob'&&state.controlValues[e.ocs_coaxial]>0) {
    const latch=desk.cage;
    if(!latch?.held)return old;
    latch.locked=Math.abs(val-latch.origin)>1.e-6;
    state.controlValues[id]=val;
    return val;
  }
  if(e.ocs_unlock_mm!=null) {
    const axis=panel.nodes.get(e.ocs_coaxial);
    if(state.controlValues[e.ocs_coaxial]*axis.extras.ocs_travel_mm<e.ocs_unlock_mm)
      return old;
  }
  if(e.ocs_chute_stage) {
    const pre=n.station?'rear_':'',c=state.controlValues;
    const first=c[pre+'drag_chute_handle'],cam=c[pre+'drag_chute_twist'];
    const release=c[pre+'drag_chute_release'];
    if(e.ocs_chute_stage===1&&cam!==0 ||
       e.ocs_chute_stage===2&&(first!==1||release!==0) ||
       e.ocs_chute_stage===3&&(first!==1||cam!==1))return old;
  }
  // A lift is on the pilot's lever only. Either end of the mechanical
  // linkage meets the same IDLE stop when retarding toward OFF.
  if(e.ocs_lift_id&&old>=e.ocs_idle_stop&&val<e.ocs_idle_stop&&
      state.controlValues[e.ocs_lift_id]<1)val=e.ocs_idle_stop;
  state.controlValues[id]=val;
  if(e.ocs_alias_id)state.controlValues[e.ocs_alias_id]=aliasInput(panel.nodes.get(e.ocs_alias_id),val);
  if(e.ocs_linked_control)state.controlValues[e.ocs_linked_control]=val;
  if(e.ocs_branch_id)state.controlValues[e.ocs_branch_id]=n.branch[stops.indexOf(val)];
  if(e.ocs_branch_of) {
    const parent=panel.nodes.get(e.ocs_branch_of);
    state.controlValues[e.ocs_branch_of]=parent.stops[parent.branch.indexOf(val)];
  }
  if(key==='lighting_interior_sw'&&val!==.5)desk.dim=val<.5;
  if(id==='sight_panel_light_btn'&&val===1&&!old)panel.sightLamp=!panel.sightLamp;
  if(key==='altimeter_mode_sw'&&val!==.5)desk.values.pneumatic=+(val===0);
  if(key==='accelerometer_reset'&&val===1)desk.values.g_max=desk.values.g_min=desk.values.g_load;
  if(e.ocs_input) {
    const [low,high]=desk.ranges[e.ocs_input];
    const v=n.valuesByStop?n.valuesByStop[stops.indexOf(val)]:low+(high-low)*val;
    assignReadings(sc,n.station,{[e.ocs_input]:v});
  }
  return state.controlValues[requested];
}
function commandLamp(sc,id,level) {
  if(!sc.panel.indicators.has(id)||!Number.isFinite(level)||level<0||level>1)throw Error('Invalid lamp '+id);
  if(sc.panel.nodes.get(id).extras.ocs_control_kind==='indicator_lamp')state.controlValues[id]=level;
  else sc.panel.levels[id]=level;
}
function indexerSample(sc,seat,key) {
  // Fig 1-56 provides five visual examples. A flight model would select
  // their actual source and operating conditions.
  const states={off:[],slow:[0],slightlySlow:[0,1],onSpeed:[1],slightlyFast:[1,2],fast:[2]};
  if(![0,1].includes(seat)||!Object.hasOwn(states,key))throw Error('Invalid indexer sample');
  for(const [j,lamp] of ['slow','onspeed','fast'].entries()) {
    const id=(seat?'rear_':'')+'aoa_'+lamp+'_lamp';
    commandLamp(sc,id,+states[key].includes(j));
    updateWidgets(id);
  }
  state.dirty=true;
}
function returnToRest(sc,id) {
  const n=sc.panel.nodes.get(id),e=n.extras,v=state.controlValues[id];
  if(e.ocs_alias_of&&!n.aliasValues)return returnToRest(sc,e.ocs_alias_of);
  if(e.ocs_chute_stage===1&&v===1)return v;
  if(e.ocs_control_kind==='momentary')return actuateUI(sc,id,0);
  if(e.ocs_spring_rest!=null&&(e.ocs_spring_from==null||e.ocs_spring_from===v))
    return actuateUI(sc,id,e.ocs_spring_rest);
  return v;
}
function lampLevel(sc,id) {
  const panel=sc.panel,node=panel.nodes.get(id),seat=node.station,c=state.controlValues;
  const p=seat?'rear_':'',other=seat?'':'rear_';
  const shutter=id.endsWith('oxygen_flow_indicator');
  const test=t=>c[t+'lighting_warning_sw']===1||c[t+'caution_lamp_test_btn']===1;
  const fire=/(^|_)fire_(warning_)?[lr]_lamp$/.test(id);
  const value=node.extras.ocs_control_kind==='indicator_lamp'?c[id]:panel.levels[id]||0;
  if(shutter)return value;
  const local=test(p),remote=test(other);
  if(local&&remote&&/_?aoa_(slow|onspeed|fast)_lamp$/.test(id))return 0;
  let level=local||fire&&remote?1:value;
  if(id.endsWith("caution_lamp_canopy")&&latchKeys.some(k=>c[k]===1))level=1;
  if(node.extras.ocs_press_id&&c[node.extras.ocs_press_id]===1)level=1;
  if(!local&&id.startsWith('rwr_'))level=Math.min(1,level*2*c.rwr_dim_knob);
  const idFlood=p+'lighting_flood_knob', f=panel.nodes.get(idFlood).extras;
  const floodAngle=f.ocs_pointer_deg + (c[idFlood]-f.ocs_shape_rest)*f.ocs_range_deg;
  if(!fire&&panel.desks[seat].dim&&c[p+'lighting_flt_instr_knob']>0&&floodAngle<f.ocs_dim_inhibit_deg)
    return level*.2;
  return level;
}
function utilitySample(seat) {
  // Fig 1-65 and p 1-118. This is an optical sample on the lens itself,
  // independent of the warning-lamp test. It casts no cockpit light.
  const p=(seat?'rear_':'')+'utility_light_',c=state.controlValues;
  const pos=Math.round(c[p+'lens']*3);
  const white=pos>=2,flood=(pos&1)===1;
  const power=Math.max(c[p+'btn'],c[p+'intensity']);
  const color=white?[1,.885,.69]:[1,.018,.004];
  return {power,white,flood,core:color.map(x=>x*power*(flood?1.51:3.8))};
}
function lightingLevels(sc) {
  const c=state.controlValues;
  return sc.panel.desks.map((desk,seat)=>{
    const p=seat?'rear_':'',light=which=>c[p+'lighting_'+which+'_knob']||0;
    return {flight:light('flt_instr'),engine:light('eng_instr'),console:light('console'),
      armament:c.armt_light_knob||0,sight:sc.panel.sightLamp?c.armt_light_knob:0,
      compass:c.compass_light_sw?light('eng_instr'):0,flood:light('flood')};
  });
}
function scopeLevels() {
  // Reviewer controls shape a stationary test trace. The PER setting only
  // broadens its visible halo. No sweep timing or radar behavior is modeled.
  const c=state.controlValues;
  const apq=['','rear_'].map(p=>{
    const gain=part=>2*c[p+'radar_'+part+'_knob'];
    return {light:gain('bright'),pitch:gain('pitch'),cursor:gain('cursor'),
       video:gain('video')*(p?2*c.rear_video_trim:1),scale:gain('scale'),halo:gain('pers')};
  });
  return {apq,alr:2*c.rwr_int_knob,reticle:2*c.sight_reticle_int_knob};
}
function scopeSignals(sc) {
  const [a,b]=sc.panel.desks.map(d=>d.values);
  const gain=scopeLevels();
  gl.uniform1f(uniform('u_reticle_gain'),gain.reticle);
  for(const [values,index] of [[a,0],[b,1]]) {
    const g=gain.apq[index];
    gl.uniform4f(uniform('u_apq'+index),values.radar_x,values.radar_y,values.radar_video*g.light,values.radar_cursor);
    gl.uniform4f(uniform('u_gain'+index),g.pitch,g.cursor,g.video,g.scale);
    const r=radian*values.radar_tilt;
    gl.uniform4f(uniform('u_horizon'+index),Math.cos(r),Math.sin(r),values.radar_pitch,g.halo);
  }
  const r=radian*a.rwr_bearing_deg;
  gl.uniform4f(uniform('u_alr'),Math.sin(r)*a.rwr_radius,Math.cos(r)*a.rwr_radius,a.rwr_video*gain.alr,a.rwr_symbol);
}

function synchronisePanel(sc,widgets=false) {
  updateSceneWorldMatrices(sc);
  if(widgets)renderControlsPanel();
  state.dirty=true;
}
function actuateUI(sc,id,val,legacy=false) {
  const v=actuator(sc,id,val,legacy);
  updateWidgets(id);
  synchronisePanel(sc);
  return v;
}
function resetSeat(sc,seat) {
  if(![0,1].includes(seat))throw Error('Invalid seat');
  const pre=seat?'rear_':'front_';
  for(const part of ['firing_trigger_','ejection_handgrip_'])
    for(const side of ['l','r'])state.controlValues[pre+part+side]=0;
  updateWidgets(pre+'ejection_handgrip_l');
  synchronisePanel(sc);
}
function updateWidgets(id) {
  const sc=activeScene(),e=sc.panel.nodes.get(id).extras;
  if(e.ocs_canopy_driver)for(const k of [pairedCover,...hatchKeys,...latchKeys])
    document.querySelector('[data-cid="'+k+'"]')?.refresh?.();
  if(id.includes('_ejection_handgrip_')){
    for(const side of ['l','r']){
      const trigger=(e.ocs_seat_id?'rear_':'front_')+'firing_trigger_'+side;
      document.querySelector('[data-cid="'+trigger+'"]')?.refresh?.();
    }
  }
  if(id.endsWith('oxygen_supply_lever')){
    const other=id.replace('supply','diluter');
    document.querySelector('[data-cid="'+other+'"]')?.refresh?.();
  }
  if(e.ocs_chute_stage) {
    const pre=e.ocs_seat_id?'rear_':'';
    for(const action of ['handle','twist','release'])
      document.querySelector('[data-cid="'+pre+'drag_chute_'+action+'"]')?.refresh?.();
  }
  for(const name of [id,e.ocs_alias_id,e.ocs_alias_of,e.ocs_linked_control,e.ocs_branch_of,
                     e.ocs_branch_id,e.ocs_coaxial]) {
    if(!name)continue;
    const row=document.querySelector('[data-cid="'+name+'"]');
    row?.refresh?.();
  }
  markSample();
}
function markSample(key) {
  for(const b of document.querySelectorAll('[data-demo]'))b.classList.toggle('active',b.dataset.demo===key);
}
function button(parent,title,handler) {
  const b=document.createElement('button');
  b.type='button';
  b.textContent=title;
  b.className='pill';
  if(handler)b.onclick=handler;
  parent.appendChild(b);
  return b;
}
function controlWidget(ctrl,row,select) {
  const id=ctrl.control_id,sc=activeScene(),node=sc.panel.nodes.get(id);
  const n=node.aliasValues?node:(sc.panel.nodes.get(node.extras.ocs_alias_of)||node),e=n.extras;
  const kind=e.ocs_control_kind,stops=n.stops,labels=n.labels||[];
  const part=(css,text)=>{
    const element=document.createElement('div');
    element.className=css;
    if(text)element.textContent=text;
    row.appendChild(element);
    return element;
  };
  if(node.extras.ocs_alias_of)part('ctrl-meta','Shared control · '+node.extras.ocs_alias_of);
  if(e.ocs_inoperative)part('ctrl-meta','Inoperative · mechanical travel only');
  if(node.labels?.length===1)part('ctrl-meta',node.labels[0]);
  const show=[];
  row.refresh=()=>show.forEach(fn=>fn(state.controlValues[id]));
  const range=kind==='axis_lever'||kind==='rotary';
  if(e.ocs_chute_stage===1||e.ocs_chute_stage===2) {
    const cam=e.ocs_chute_stage===2,keys=part('ctrl-pills');
    const buttons=(cam?['Return','Turn 90° CW']:['Push to stow','Pull to lock'])
      .map((label,v)=>button(keys,label,()=>select(v)));
    const readout=part('ctrl-meta');
    show.push(v=>{
      const c=state.controlValues,pre=n.station?'rear_':'';
      const locked=cam?(c[pre+'drag_chute_handle']!==1||c[pre+'drag_chute_release']!==0):
        c[pre+'drag_chute_twist']!==0;
      for(const [i,b] of buttons.entries()){
        b.disabled=locked;b.classList.toggle('active',v===i);
      }
      readout.textContent=cam?(locked?'Lock at first stop and release final pull':'Turn back before stowing'):
        (locked?'Return cam before stowing':'First stop · 3¼ in');
    });
  } else if(range) {
    const slider=document.createElement('input');
    slider.type='range';slider.min='0';slider.max=String(stops.length?stops.length-1:100);
    slider.step='1';slider.className='ctrl-slider';
    row.appendChild(slider);
    const readout=part('ctrl-meta');
    slider.oninput=()=>select(stops.length?stops[+slider.value]:+slider.value/100);
    if(e.ocs_spring_rest!=null)slider.onchange=()=>returnToRest(sc,id);
    if(e.ocs_release_catch) {
      const catchId=e.ocs_release_catch;
      const release=()=>returnToRest(sc,catchId);
      // The manual paddle squeezes as the same hand lifts the flap.
      // Permit the two operations with one pointer and retain both IDs.
      slider.oninput=()=>{
        const v=+slider.value/100;
        if(v>state.controlValues[id])actuateUI(sc,catchId,1);
        select(v);
      };
      slider.onchange=slider.onblur=slider.onpointercancel=release;
      slider.title='Squeeze and lift · manual latch mechanism only';
    }
    show.push(v=>{
      const index=stops.length?stops.indexOf(nearest(stops,v)):-1;
      slider.value=String(stops.length?index:Math.round(v*100));
      const hint=stops.length?'Stop '+(index+1)+' of '+stops.length:'Travel '+slider.value+'%';
      readout.textContent=hint+(labels[index]?' · '+labels[index]:'');
      if(e.ocs_hood_deg){
        const door=v===0?'Closed':v===1?'Fully open':'Partly open';
        readout.textContent=door+' · '+Number((v*e.ocs_hood_deg).toFixed(1))+'°';
      }
      if(e.ocs_release_catch)readout.textContent='Squeeze and lift · '+hint;
      if(id.includes('_ejection_handgrip_')) {
        slider.disabled=v===1;
        const phase=v===1?'Locked up':v*63<=12?'First 12° · unlocking':'Raising both legbraces';
        readout.textContent=hint+' · '+phase;
      }
      if(id.endsWith('stby_adi_cage_knob')) {
        const latch=sc.panel.desks[n.station].cage;
        slider.disabled=Boolean(latch?.locked&&!latch.held);
        if(latch)readout.textContent=(latch.locked?'Caged':'Pulled')+' · trim held';
      }
      if(e.ocs_lift_id) {
        const mark=v===0?'OFF':v===e.ocs_idle_stop?'IDLE':v===.78?'MIL':v===1?'MAX':'';
        if(mark)readout.textContent+=' · '+mark;
      }
    });
    if(id.includes('_ejection_handgrip_')) {
      const reset=button(part('ctrl-pills'),'Reset seat preview',()=>resetSeat(sc,n.station));
      reset.title='Reset the reviewer only. The raised mechanism locks.';
      show.push(v=>reset.disabled=v===0);
    }
    if(e.ocs_lift_id) {
      const choices=part('ctrl-pills');
      for(const [name,v] of [['IDLE',e.ocs_idle_stop],['MIL',.78],['MAX',1]])
        button(choices,name,()=>select(v));
      if(!n.station) {
        const lift=button(choices,'Lift to OFF',()=>{
          actuateUI(sc,e.ocs_lift_id,1);
          select(0);
          // Also make the lift accessible to a single mouse pointer.
          setTimeout(()=>returnToRest(sc,e.ocs_lift_id),360);
        });
        lift.title='Raise the pilot lift and move this lever past IDLE';
      } else part('ctrl-meta','Use the pilot lift to pass IDLE');
    }
  } else {
    const pills=part('ctrl-pills');
    const pulse=(b,value,rest)=>{
      let timer;
      const press=()=>{clearTimeout(timer);select(value)};
      const release=()=>{
        clearTimeout(timer);
        if(state.controlValues[id]===value)select(rest);
      };
      b.onpointerdown=event=>{b.setPointerCapture(event.pointerId);press()};
      b.onpointerup=b.onpointercancel=b.onlostpointercapture=release;
      b.onkeydown=event=>{
        if(event.key!==' '&&event.key!=='Enter')return;
        event.preventDefault();
        if(!event.repeat)press();
      };
      b.onkeyup=event=>{
        if(event.key!==' '&&event.key!=='Enter')return;
        event.preventDefault();release();
      };
      b.onblur=release;
      b.onclick=event=>{if(event.detail===0){press();timer=setTimeout(release,320)}};
      b.title='Hold to actuate · release to return';
    };
    if(kind==='momentary') {
      const action=id==='sight_camera_load_lock'?'Hold for LOAD':
        id==='sight_camera_test'?'Hold for test':
        e.ocs_grip_required||id.endsWith('_hbu_squeeze')?'Squeeze':
        e.ocs_chute_stage===3?'Hold final pull · 3¼ in':
        /pull|chute|gear_handle|pedal_adjust|breaker_pin/.test(id)?'Pull':'Press';
      const steps=stops.length>2?stops.slice(1):[1];
      for(const [j,v] of steps.entries()) {
        const b=button(pills,steps.length>1?labels[j+1]:action);
        pulse(b,v,0);
        if(e.ocs_grip_required)show.push(()=>{
          b.disabled=state.controlValues[e.ocs_grip_required]!==1;
          b.title=b.disabled?'Raise both legbraces using either handgrip':'Mechanical travel only';
        });
        if(e.ocs_chute_stage===3)show.push(()=>{
          b.disabled=state.controlValues[(n.station?'rear_':'')+'drag_chute_twist']!==1;
        });
        show.push(x=>b.classList.toggle('active',x===v));
      }
      if(id.endsWith('stby_adi_pull_btn')) {
        // The operating gesture is documented. This demonstration's
        // angular increment and return gesture are inferred.
        const desk=sc.panel.desks[n.station];
        const lock=button(pills,'Pull and turn',()=>{
          select(1);
          const {locked,origin}=desk.cage;
          const angle=locked ? origin : origin+(origin<.5 ? .12 : -.12);
          actuateUI(sc,e.ocs_coaxial,angle);
          select(0);
        });
        show.push(()=>{
          const on=Boolean(desk.cage?.locked);
          lock.textContent=on?'Pull and turn back':'Pull and turn';
          lock.classList.toggle('active',on);
          lock.title=on?'Inferred reverse gesture releases the cage':'Leave the knob locked out';
        });
      }
    } else {
      const positions=stops.length?stops:[0,1];
      const names=labels.length===positions.length?labels:
        /^(rear_)?gear_handle$/.test(id)?['Down','Up']:
        /^(rear_)?flap_lever$/.test(id)?['Full','Thumb','Emer up']:
        kind==='guard'?['Closed','Open']:
        kind==='indicator_lamp'?(/oxygen_flow_indicator$/.test(id)?['Black','White']:['Off','Lit']):
        positions.length===3?['0','Center','1']:['Off','On'];
      for(const [j,value] of positions.entries()) {
        const b=button(pills,names[j]);
        if(e.ocs_spring_rest!=null&&value!==e.ocs_spring_rest&&
           (e.ocs_spring_from==null||e.ocs_spring_from===value))pulse(b,value,e.ocs_spring_rest);
        else if(e.ocs_unlock_mm!=null) {
          // A single pointer can lift and move the same locking toggle.
          b.title='Pull, move to '+names[j]+', then release the cap';
          b.onclick=()=>{
            const pull=e.ocs_coaxial,lift=state.controlValues[pull]===0;
            if(lift)actuateUI(sc,pull,1);
            select(value);
            if(lift)setTimeout(()=>returnToRest(sc,pull),360);
          };
        } else b.onclick=()=>select(value);
        if(id.endsWith('oxygen_diluter_lever')&&value===0)show.push(()=>{
          b.disabled=!state.controlValues[id.replace('diluter','supply')];
          b.title=b.disabled?'Supply OFF holds this lever at 100% oxygen':'Normal dilution';
        });
        show.push(v=>b.classList.toggle('active',v===value));
      }
    }
  }
  if(kind!=='indicator_lamp'&&sc.panel.indicators.has(id)) {
    const pills=part('ctrl-pills');
    for(const [v,title] of ['Lamp off','Lamp lit'].entries()) {
      const b=button(pills,title,()=>{
        commandLamp(sc,id,v);updateWidgets(id);state.dirty=true;
      });
      show.push(()=>b.classList.toggle('active',(sc.panel.levels[id]||0)===v));
    }
  }
  row.refresh();
}

function demoPanel(sc,key) {
  resetPanel(sc);
  state.selectedControlId=null;
  for(const ctrl of PAYLOAD.controls)state.controlValues[ctrl.control_id]=restPosition(ctrl);
  const set=(id,v)=>actuator(sc,id,v);
  const lamps=(...ids)=>ids.forEach(id=>commandLamp(sc,id,1));
  for(const [seat,p] of [[0,''],[1,'rear_']]) {
    if(key==='turn'||key==='dim') {
      set(p+'oxygen_supply_lever',1);
      set(p+'oxygen_diluter_lever',0);
      const patch={airspeed_kt:435,mach:.82,set_speed_kt:342,max_speed_kt:656,
        pitch_deg:12,standby_pitch_deg:12,bank_deg:38,standby_bank_deg:38,
        altitude_ft:25480,baro_inhg:30.16,vertical_fpm:2650,heading_deg:62,course_deg:48,
        bearing_deg:81,selected_heading_deg:102,course_deviation:-.73,to_from:2,distance_nm:71,
        alpha_units:21,pitch_trim:3.6,clock_seconds:53516,g_load:3.15,g_max:5.3,g_min:-1.2,
        rpm_left_pct:101.7,rpm_right_pct:99.3,egt_left_c:719,egt_right_c:678,
        nozzle_left_pct:54,nozzle_right_pct:35,flow_left_pph:8300,flow_right_pph:4650,
        oil_left_psi:28,oil_right_psi:48,flight_psi:2830,utility_psi:3170,
        fuel_left_lb:1020,fuel_right_lb:735,intake_doors:2,
        oxygen_liters:2.1,oxygen_psi:97,
        radar_video:.96,radar_cursor:.27,radar_tilt:38,radar_pitch:.28,radar_x:.25,radar_y:.54};
      if(!seat)Object.assign(patch,{magnetic_deg:62,cabin_ft:8450,rwr_bearing_deg:333,
        rwr_video:1,rwr_radius:.65,rwr_symbol:2,reticle_mils:83,no_film:0,
        camera_film_ft:37,camera_motor_deg:132,
        chaff_count:17,flare_count:12});
      assignReadings(sc,seat,patch);
      for(const [i,n] of (seat?[0,8,5,4,1]:[1,2,2,8,3]).entries())
        set(p+'uhf_tuning_'+(i+1)+'_knob',n/(i===0?1:i===4?3:9));
      set(p+'uhf_channel_knob',(seat?9:13)/19);
      set(p+'uhf_function_knob',.67);
      set(p+'tacan_mode_knob',.5);
      set(p+'tacan_channel_tens',seat?.42:1);
      set(p+'tacan_channel_units',seat?.89:.56);
      set(p+'tacan_band_sw',seat);
      set(p+'radar_mode_knob',.6667);
      set(p+'radar_range_knob',.6667);
      set(p+'gear_handle',1);
      if(!seat) {
        for(const [i,d] of [3,1,1,2,4,2].entries())set('iff_digit_wheel_'+(i+1),d/7);
        set('iff_selector_3',.75);
        set('sight_mode_selector',.5);
      }
      lamps(p+'radar_scale_20_lamp',p+'fcr_lamp',p+'aoa_onspeed_lamp');
      if(seat)lamps('rear_camera_lamp');
      else lamps('rwr_search_btn','rwr_pwr_btn');
      if(key==='dim') {
        for(const [name,v] of Object.entries({eng_instr:.72,flt_instr:.8,console:.78,flood:.16}))
          set(p+'lighting_'+name+'_knob',v);
        set('compass_light_sw',1);set('armt_light_knob',.85);
        sc.panel.sightLamp=true;
        set(p+'lighting_interior_sw',0);set(p+'lighting_interior_sw',.5);
        lamps(p+'master_caution_btn',p+'fire_'+(seat?'':'warning_')+'l_lamp');
      }
    } else if(key==='flags') {
      assignReadings(sc,seat,{alpha_off:1,attitude_off:1,standby_attitude_off:1,hsi_off:seat?0:1,
        hsi_df:seat?1:2,hsi_range_flag:1,pneumatic:1,to_from:0,intake_doors:1,oxygen_off:1,
        course_deviation:0});
      if(seat)set('rear_nav_mode_knob',0);
      set(p+'flap_position_indicator',1);
    } else if(key==='test'+seat) {
      set(p+'lighting_warning_sw',1);
    }
  }
  markSample(key);
  synchronisePanel(sc,true);
}

function cameraChooser() {
  // Preserve the camera buttons and their original transforms. The long
  // camera list scrolls independently of the canvas and the control panel.
  const root=document.getElementById('grp-camera');
  const choices=[...root.querySelectorAll('[data-cam]')];
  const bar=document.createElement('div');
  bar.id='camera-filter';
  const input=document.createElement('input');
  input.type='search';
  input.placeholder='Search views or camera IDs';
  input.setAttribute('aria-label',input.placeholder);
  bar.appendChild(input);
  const count=document.createElement('span');
  count.setAttribute('role','status');
  const tabs=[];
  let chosen='All';
  const filter=()=>{
    const query=input.value.toLowerCase().trim().replaceAll('_',' ');
    let available=0;
    for(const b of choices) {
      const name=(b.dataset.cam.replaceAll('_',' ')+' '+b.textContent).toLowerCase();
      const found=(chosen==='All'||b.dataset.category===chosen)&&
        query.split(/\s+/).every(word=>name.includes(word));
      b.hidden=!found;
      if(found)available++;
    }
    for(const b of tabs) {
      b.classList.toggle('active',b.textContent===chosen);
      b.setAttribute('aria-pressed',String(b.textContent===chosen));
    }
    count.textContent=available?(available===1?'1 camera':available+' cameras'):'No matching camera';
    root.scrollTop=0;
    const active=choices.find(b=>!b.hidden&&b.classList.contains('active'));
    if(active)root.scrollTop=Math.max(0,active.getBoundingClientRect().bottom-root.getBoundingClientRect().bottom);
  };
  for(const group of ['All','Cockpit','Instruments','Hardware','Enclosure','VR']) {
    if(group==='All'||choices.some(b=>b.dataset.category===group))
      tabs.push(button(bar,group,()=>{chosen=group;filter()}));
  }
  bar.appendChild(count);
  root.before(bar);
  input.oninput=filter;
  input.onkeydown=event=>{
    if(event.key==='Enter')choices.find(b=>!b.hidden)?.click();
    if(event.key==='Escape'){input.value='';filter()}
  };
  filter();
}

function prepareDemos() {
  cameraChooser();
  const sc=activeScene(),panel=sc.panel;
  const samples={trim:'Datum',turn:'Turn',flags:'Flags',test0:'Front test',test1:'Rear test',dim:'Dim'};
  const demo=key=>{
    if(!Object.hasOwn(samples,key))throw Error('Unknown sample');
    demoPanel(sc,key);
    document.getElementById('hud-active-ctrl').textContent='Instrument sample · '+samples[key];
  };
  const host=document.createElement('section');
  host.className='samples';
  const title=document.createElement('div');
  title.className='ctrl-meta';
  title.textContent='Instrument samples · synthetic inputs';
  host.appendChild(title);
  const choices=document.createElement('div');
  choices.className='ctrl-pills';
  host.appendChild(choices);
  for(const [key,label] of Object.entries(samples)) {
    const b=button(choices,label,()=>demo(key));
    b.dataset.demo=key;
    if(key==='trim')b.classList.add('active');
  }
  document.getElementById('controls-filter').before(host);
  document.getElementById('btn-reset-controls').addEventListener('click',()=>markSample('trim'));
  window.ocsInstruments=Object.freeze({
    demo,
    resetSeat:seat=>resetSeat(sc,seat),
    ranges:seat=>structuredClone(panel.desks[seat].ranges),
    read:seat=>({...panel.desks[seat].values}),
    set:(seat,data)=>{assignReadings(sc,seat,data);markSample();synchronisePanel(sc)},
    resolve:(id,val,legacy=false)=>resolveControl(panel,id,val,legacy),
    command:(id,val,legacy=false)=>actuateUI(sc,id,val,legacy),
    release:id=>returnToRest(sc,id),
    position:id=>state.controlValues[id],
    indexer:(seat,key)=>indexerSample(sc,seat,key),
    lamp:(id,v)=>{commandLamp(sc,id,v);updateWidgets(id);state.dirty=true},
    level:id=>lampLevel(sc,id),
    utility:seat=>utilitySample(seat),
    controls:()=>Object.fromEntries([...panel.nodes].map(([id,n])=>[id,structuredClone(n.extras)])),
    pose:id=>[...panel.nodes.get(panel.nodes.get(id).extras.ocs_alias_of||id).worldMat],
    canopy:()=>Object.fromEntries(sc.nodes.filter(n=>n.hinge).map(n=>[n.name,[...n.worldMat]])),
  });
}
