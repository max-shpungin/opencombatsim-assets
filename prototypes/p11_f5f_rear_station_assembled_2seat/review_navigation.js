/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Offline navigation. The inventory and its UI names come from the GLB and
// review_areas.json. A change of camera never writes to a simulation input.
const cockpitBrowser = (() => {
  const find=s=>document.querySelector(s);
  const el=(tag,css,text)=>{
    const n=document.createElement(tag);
    if(css)n.className=css;
    if(text!=null)n.textContent=text;
    return n;
  };
  const put=(parent,node)=>parent.appendChild(node);
  const bind=(root,name,label,fn)=>{
    const b=button(root,label,fn);
    b.id=name;
    return b;
  };
  const mark=(b,yes)=>{
    b.classList.toggle('active',!!yes);
    b.setAttribute('aria-pressed',String(!!yes));
  };
  const lower=s=>String(s).toLowerCase().replaceAll('₂','2').replace(/[^a-z0-9]+/g,' ').trim();
  const short=id=>id.replace(/^(front|rear)_/,'');
  const {navigation:zones,groups,labels,routes}=reviewGuide;
  const slots=new Map();
  const index=new Map();
  const nav={seat:0,area:0,sub:0,caption:'Forward',groups:[],all:false,station:null,
             chosen:null,returnTo:null,buttons:[],pin:null,orbitId:null};
  const family=['Pilot','Instructor'];
  const home=['gear_handle','gear_warning_lamp','master_caution_btn','sight_mode_selector',
    'radar_bright_knob','airspeed_index_knob','altimeter_baro_knob','hsi_hdg_knob',
    'canopy_clamshell','video_trim'];
  const aliases=[
    ['gear','lg wheels landing undercarriage'],
    ['throttle','throttles power quadrant hotas'],
    ['stick','hotas grip b8 b 8 joystick control column'],
    ['uhf','radio arc164 arc 164 frequency comms'],
    ['oxygen','o2 oxy lox mask'],
    ['chute','parachute dragchute'],
    ['canopy','hood hatch clamshell'],
    ['handle','lever pull'],['button','push press btn'],
    ['guard','lid cover safety guarded'],['lamps','light indication lamp annunciator'],
    ['flight','flt'],['indicator','light display'],['aoa','angle of attack alpha'],
    ['heading','hdg'],['course','crs'],['baro','pressure qnh altimeter'],
    ['seat','chair ejection'],['harness','belts straps hbu restraint buckle'],
    ['anti g','g suit antigravity'],['sight','hud optical gunsight'],
    ['sight reticle','pipper projector'],
    ['camera','film kb26a kb 26 load lock aperture'],
    ['caution','warning matrix panel annunciator'],['rwr','alr radar warning receiver'],
    ['radar','apq159 apq 159 scope repeater'],['tacan','navigation nav'],
    ['intercom','ics audio'],['iff','transponder identification'],
    ['battery','batt electrical dc'],['generator','gen electrical ac power'],
    ['jettison','jett release'],['flap','flaps'],['brake','brakes'],
    ['fire','engine'],['dispenser','ale40 ale 40 chaff flare'],
    ['pedal','pedals rudder footwell feet'],['airflow','vent air flow'],
    ['cabin','environment temperature ecs'],['damper','damping sas'],
    ['boost','pump'],['crossfeed','cross feed'],['switch','toggle sw'],
    ['rotary','knobs dial selector'],['l fuel','left fuel'],['r fuel','right fuel'],
    ['l generator','left generator'],['r generator','right generator'],
    ['press','pressure'],['hyd','hydraulic'],['left','port'],['right','starboard']
  ];
  for(const [g,[,,,ids]] of Object.entries(groups)){
    for(const id of ids.split(' ')){
      if(slots.has(id))throw Error('Duplicate group for '+id);
      slots.set(id,g);
    }
  }
  const stationOf=key=>{
    if(['hero','canopy','hatch_profile','hatch_ends'].includes(key))return null;
    return views[key][1][1]<-560?1:0;
  };
  // The main search also reaches inspection-only equipment. Use complete
  // names so a partial control ID does not fill the rail with camera hits.
  const viewIndex=new Map();
  function addView(phrase,key,seat,label){
    if(!views[key])return;
    const name=lower(phrase);
    if(!name)return;
    if(!viewIndex.has(name))viewIndex.set(name,new Map());
    viewIndex.get(name).set(key,{key,seat,label});
  }
  for(const [key,[title]] of Object.entries(views)){
    addView(key,key,stationOf(key),title);
    addView(title,key,stationOf(key),title);
  }
  for(const [terms,front,rear] of [
    ['main panel|instrument panel|dashboard|dash','main','aft_main'],
    ['lower row|standby instruments','fore_standby','aft_standby'],
    ['engine gauges|engine instruments|rpm|egt|j85','engines','aft_engines'],
    ['left console|port console','fore_port_rail','aft_port_rail'],
    ['right console|starboard console','fore_stbd_rail','aft_stbd_rail'],
    ['radio console|pedestal|radio stack','fore_rack','aft_rack'],
    ['knee space|leg openings|legroom|footwell','fore_knees','aft_knees'],
    ['stick|joystick|b8|b 8|grip','b8_port','rear_b8'],
    ['aoa indexer|indexer|angle of attack','camera_lights','instructor_aoa'],
    ['aoa visor|indexer visor|aoa glare shield|aoa shade|indexer glare shield|aoa hood|indexer hood','indexer_profile'],
    ['compass|magnetic compass|standby compass','mag_card'],
    ['hud|combiner|glass brackets|hud brackets|sight glass','camera_assembly'],
    ['film camera|kb26a|gun camera|load lock','camera_head']
  ]){
    for(const term of terms.split('|')){
      addView(term,front,0,'Pilot');
      if(rear)addView(term,rear,1,'Instructor');
    }
  }
  for(const [names,f0,f1,r0,r1] of [
    ['breaker|breakers|circuit breaker|circuit breakers|cb|cbs','left_bank','right_bank','aft_left_bank','aft_right_bank'],
    ['mirrors|mirror','fore_canopy_l','fore_canopy_r','aft_canopy_l','aft_canopy_r'],
    ['sidewall|side wall|pocket|sidewalls|side walls|pockets','pocket_lg','pocket_right','rear_pocket_lg','rear_pocket_right']
  ]){
    for(const term of names.split('|')){
      viewIndex.delete(term);
      [f0,f1,r0,r1].forEach((key,i)=>{
        const seat=i>>1,side=i%2?'Right':'Left';
        addView(term,key,seat,family[seat]+' · '+side);
        addView(side+' '+term,key,seat,family[seat]);
      });
    }
  }
  for(const term of ['reticle','projector','pipper','hud projector']){
    addView(term,'sight_left',0,'Left eye');
    addView(term,'sight_right',0,'Right eye');
  }
  function inspectionMatches(box){
    if(!state.controlSearch||state.controlFilterKind!=='All')return 0;
    const query=lower(state.controlSearch);
    const words=query.split(' ');
    const selector=w=>['front','pilot','fore'].includes(w)?0:
      ['rear','instructor','aft','wso'].includes(w)?1:null;
    const seats=new Set([nav.station,...words.map(selector)].filter(i=>i!=null));
    if(seats.size>1)return 0;
    const plain=words.filter(w=>selector(w)===null).join(' ');
    const matches=state.controlSearch.includes('_')?viewIndex.get(query):
      viewIndex.get(plain)||viewIndex.get(query);
    if(!matches)return 0;
    const list=[...matches.values()].filter(v=>!seats.size||v.seat==null||seats.has(v.seat));
    if(!list.length)return 0;
    list.sort((a,b)=>(a.seat!==nav.seat)-(b.seat!==nav.seat));
    const bar=put(box,el('nav','section-index'));
    bar.setAttribute('aria-label','Matching cockpit views');
    put(bar,el('span','index-label','Inspect'));
    for(const {key,label,seat} of list){
      const b=button(bar,label,()=>{
        remember();
        showSelection(null);
        applyCameraPreset(key);
        cameraJump(key,nav.returnTo);
        byId('nav-back').focus({preventScroll:true});
      });
      b.dataset.inspect=key;
      b.title=(family[seat]||'Tandem')+' · '+views[key][0];
      b.setAttribute('aria-label',b.title);
    }
    return list.length;
  }
  function indexControls(){
    for(const c of PAYLOAD.controls){
      const id=c.control_id,k=short(id),g=slots.get(k);
      if(!g||!labels[k])throw Error('No name for '+id);
      const e=activeScene().panel.nodes.get(id).extras;
      const label=k.startsWith('caution_lamp_')&&e.ocs_legend&&e.ocs_legend!=='SPARE'?e.ocs_legend:labels[k];
      const station=c.seat_id?'instructor rear aft wso back seat 1':'pilot front fore forward seat 0';
      const description=lower([id,label,groups[g][0],c.control_kind,
        c.control_kind==='indicator_lamp'?'lamps':'',c.control_kind.startsWith('toggle')?'switch':'',
        g==='indexer'?'aoa indexer':'',e.ocs_legend||'',e.ocs_positions||'',e.ocs_throw_labels||''].join(' '));
      const extra=aliases.filter(([s])=>description.includes(s)).map(a=>a[1]).join(' ');
      const entry={c,id,k,group:g,label,extra:e,
        tokens:[station,description,extra].join(' ')};
      index.set(id,entry);
    }
  }
  const categories={
    All:()=>true,
    Switches:(kind)=>kind.startsWith('toggle')||kind==='momentary',
    Knobs:kind=>kind==='rotary',
    Guards:kind=>kind==='guard',
    Levers:(kind,k)=>kind==='axis_lever'||/(?:handle|lever|throttle_[lr])$/.test(k),
    Lamps:kind=>kind==='indicator_lamp'
  };
  function matching(){
    const q=lower(state.controlSearch||''),words=q.split(' ');
    // Score a named control ahead of e.g. its silence switch even
    // when a station is specified after the printed name.
    const subject=words.filter(w=>!['pilot','front','instructor','rear','aft','wso'].includes(w)).join(' ')||q;
    const all=nav.all||q||nav.station!=null;
    const order=all?[]:nav.pin||nav.groups.flatMap(g=>groups[g][3].split(' '));
    const local=new Map(order.map((id,i)=>[id,i]));
    const list=[];
    for(const item of index.values()){
      const {c,id,k,label,tokens}=item;
      if(all ? nav.station!=null&&nav.station!==c.seat_id :
         c.seat_id!==nav.seat||!local.has(k))continue;
      if(!categories[state.controlFilterKind||'All'](c.control_kind,k))continue;
      if(q&&!words.every(w=>tokens.includes(w)))continue;
      const title=lower(label),clean=lower(k);
      const rank=!q?0:lower(id)===q?1:title===subject?2:clean===subject?3:
        title.startsWith(subject)?4:title.includes(subject)?5:clean.includes(subject)?6:7;
      list.push([item,rank]);
    }
    return list.sort(([a,u],[b,v])=>u-v || (
      all ? (a.c.seat_id!==nav.seat)-(b.c.seat_id!==nav.seat)||
          a.label.localeCompare(b.label,'en',{numeric:true}) :
          local.get(a.k)-local.get(b.k))).map(([a])=>a);
  }

  function switchTab(){find('[data-tab=controls]').click()}
  function showSelection(id){
    state.selectedControlId=id;
    byId('pick-feedback').textContent=index.get(id)?.label||'';
    for(const row of document.querySelectorAll('.ctrl-row.selected'))row.classList.remove('selected');
    const item=index.get(id);
    if(item){
      find('[data-cid="'+id+'"]')?.classList.add('selected');
      byId('hud-active-ctrl').textContent=item.label+' · '+id;
    }else byId('hud-active-ctrl').textContent='No selection';
    state.dirty=true;
  }
  function grouped(buttons,current){
    for(const button of buttons)mark(button,button.dataset.value===String(current));
  }
  function remember(){
    nav.returnTo={all:nav.all,station:nav.station,seat:nav.seat,area:nav.area,sub:nav.sub,
      caption:nav.caption,groups:nav.groups,pin:nav.pin,chosen:nav.chosen,orbitId:nav.orbitId,
      search:state.controlSearch,filter:state.controlFilterKind,cam:state.camPreset,
      scroll:byId('controls-list').scrollTop,selected:state.selectedControlId,
      pose:[...state.target,state.orbitYaw,state.orbitPitch,state.orbitDist]};
  }
  function back(){
    const prev=nav.returnTo;
    if(!prev)return;
    const {filter,search,cam,scroll,pose,selected,...rest}=prev;
    Object.assign(nav,rest,{returnTo:null});
    state.controlFilterKind=filter;
    state.controlSearch=search;
    applyCameraPreset(cam);
    state.target=pose.slice(0,3);
    [state.orbitYaw,state.orbitPitch,state.orbitDist]=pose.slice(3);
    showSelection(selected);
    refreshViews();
    draw();
    byId('controls-list').scrollTop=scroll;
  }
  function localMode(){
    nav.all=false;
    nav.station=null;
    state.controlSearch='';
    state.controlFilterKind='All';
    byId('kinds').hidden=true;
  }
  function setArea(i,j=0,seat=nav.seat){
    let row=zones[i][2][j];
    if(row[1+seat]==='-'||!views[row[1+seat]]){
      j=0;
      row=zones[i][2][0];
    }
    if(!views[row[1+seat]])return;
    nav.returnTo=null;
    Object.assign(nav,{seat,area:i,sub:j,groups:row[3].split(' ').filter(Boolean),
      pin:i===0&&j===0?home:null,caption:row[0],chosen:null,orbitId:null});
    localMode();
    applyCameraPreset(row[1+seat]);
    switchTab();
    showSelection(null);
    refreshViews();
    draw();
    byId('controls-list').scrollTop=0;
  }
  function contextFor(key,seat,group){
    // A clock and the instructor sight occupy the same preset.
    // On Show keep the requested group and both of its controls together.
    const matchingAngle=reviewGuide.angles[group]?.some(row=>row[1+seat]===key);
    group??=Object.keys(reviewGuide.angles).find(g=>
      reviewGuide.angles[g].some(row=>row[1+seat]===key));
    let best=-1,match;
    for(const [i,[,,sub]] of zones.entries()){
      for(const [j,row] of sub.entries()){
        const names=row[3].split(' ').filter(Boolean);
        if(row[1+seat]==='-')continue;
        const value=(key===row[1+seat]?10:0)+(group&&names[0]===group?(matchingAngle?12:5):
          names.includes(group)?2:0);
        if(value>best){best=value;match={area:i,sub:j,groups:names}}
      }
    }
    return best>0?match:{area:-1,sub:-1,groups:[]};
  }
  function focusRow(id){
    const container=byId('controls-list');
    const row=find('[data-cid="'+id+'"]');
    if(!row)return;
    const pane=container.getBoundingClientRect(),bounds=row.getBoundingClientRect();
    if(bounds.top>=pane.top+2&&bounds.bottom<=pane.bottom-2)return;
    container.scrollTop+=bounds.top-pane.top-6;
  }
  // These are mechanical neighbours. Locating one must never move the
  // other control. Let the user see the guard, lift or first step as well.
  function companion(item){
    const {id,extra,k}=item;
    const partner=extra.ocs_grip_required||extra.ocs_slide_driver||(
      k==='uhf_preset_set_btn'?id.replace('set_btn','chart_guard'):
      k==='cabin_press_ram_dump_sw'?id.replace('ram_dump_sw','guard'):
      k.endsWith('_pull_btn')?extra.ocs_coaxial:
      k.endsWith('_sw')?id.replace(/_sw$/,'_guard'):null);
    return index.get(partner);
  }
  function approach(item){
    const mate=companion(item);
    if(mate?.c.control_kind==='guard')return 'Cover · '+mate.label;
    if(item.extra.ocs_grip_required)return 'Raise a handgrip to expose the trigger';
    if(item.extra.ocs_chute_stage===2)return 'Pull the handle to the first stop';
    if(item.extra.ocs_chute_stage===3)return 'Draw the handle and turn the cam first';
    if(item.k==='missile_uncage_switch')return 'Outboard face of the left throttle';
    if(mate&&item.k.endsWith('_pull_btn'))return 'Lift for '+mate.label;
    if(!item.extra.ocs_canopy_driver&&!routes[item.id]?.[1]&&!item.extra.ocs_alias_of)
      return 'Check the cover or viewing angle';
    return '';
  }
  function inspectOutboard(id){
    if(!id||short(id)!=='missile_uncage_switch')return;
    // The left hand hides the outboard cap from an inboard view. Aim an
    // inspection orbit at its current pivot. A moving lever never moves
    // this camera. Recenter explicitly reframes the current position.
    const m=activeScene().panel.nodes.get(id).worldMat;
    state.target=[m[12]-.004,m[13],m[14]];
    // Stay in the gap inboard of the sidewall switch cases through the
    // entire arc. The button faces left and the closest case is 14 mm
    // beyond its tip at mid travel.
    const dx=-.011,dy=-.013,dz=.009;
    state.orbitDist=Math.hypot(dx,dy,dz);
    state.orbitPitch=Math.asin(dy/state.orbitDist);
    state.orbitYaw=Math.atan2(dx,dz);
    state.dirty=true;
  }
  function reveal(id,move=true){
    const src=index.get(id);
    if(!src)return;
    const item=index.get(src.extra.ocs_alias_of)||src;
    const seat=item.c.seat_id;
    const targets=routes[item.id]||[groups[item.group][seat+1]];
    const camera=targets[0];
    if(!nav.returnTo)remember();
    const ctx=contextFor(camera,seat,item.group);
    Object.assign(nav,ctx,{seat,pin:null,chosen:item.id});
    nav.groups=[item.group,...ctx.groups.filter(g=>g!==item.group)];
    nav.caption=move?groups[item.group][0]:'In this view';
    localMode();
    if(move&&views[camera]){
      applyCameraPreset(camera);
      nav.orbitId=item.k==='missile_uncage_switch'?item.id:null;
      inspectOutboard(nav.orbitId);
    }
    switchTab();
    showSelection(item.id);
    refreshViews();
    draw();
    const mate=companion(item);
    const lead=mate&&mate.group===item.group&&
      (mate.c.control_kind==='guard'||item.extra.ocs_grip_required||item.extra.ocs_chute_stage===2);
    focusRow(lead?mate.id:item.id);
    const hint=item.id!==id?'Linked to '+family[seat].toLowerCase()+' hardware':
      approach(item)||item.label;
    byId('active-view').title=hint+' · '+state.camPreset;
    byId('pick-feedback').textContent=hint;
  }
  function cameraJump(key,returnTo=null){
    byId('pick-feedback').textContent='';
    const seat=stationOf(key)??nav.seat;
    const ctx=contextFor(key,seat);
    Object.assign(nav,ctx,{seat,pin:null,chosen:null,orbitId:null,caption:views[key][0],returnTo});
    if(nav.groups.length===0){
      const seen=new Set();
      for(const [id,pair] of Object.entries(routes)){
        if(pair.includes(key)&&index.has(id))seen.add(index.get(id).group);
      }
      nav.groups=[...seen];
    }
    if(byId('view-library').open)byId('view-library').close();
    if(!nav.all||nav.station!=null||state.controlSearch){
      localMode();
      draw();
      byId('controls-list').scrollTop=0;
    }
    refreshViews();
  }

  function refreshViews(){
    const preset=state.camPreset;
    const selected=byId('active-view');
    selected.textContent=nav.caption;
    selected.title=(views[preset]?.[0]||preset)+' · '+preset;
    grouped(nav.buttons,nav.seat);
    for(const [i,b] of [...byId('area-nav').children].entries())mark(b,i===nav.area);
    const host=byId('view-row');
    host.replaceChildren();
    const menu=byId('more-list');
    menu.replaceChildren();
    const options=zones[nav.area]?.[2]||[];
    for(const [j,[label,a,b]] of options.entries()){
      const key=[a,b][nav.seat];
      if(!views[key])continue;
      const add=parent=>{
        const control=button(parent,label,()=>{
          byId('extra-views').close();
          setArea(nav.area,j);
        });
        control.dataset.shortcut=key;
        control.title=views[key][0];
        mark(control,nav.sub===j&&preset===key);
        return control;
      };
      add(host);
      add(menu);
    }
    const detail=nav.chosen&&routes[nav.chosen]?.[1];
    const closer=byId('inspect-closer');
    closer.hidden=!detail||detail===preset;
    closer.onclick=()=>{
      nav.orbitId=null;
      applyCameraPreset(detail);
      nav.caption=views[detail][0];
      refreshViews();
    };
    for(const b of document.querySelectorAll('[data-angle]'))mark(b,b.dataset.angle===preset);
    byId('nav-back').hidden=!nav.returnTo;
    fitRow();
  }
  function fitRow(){
    const host=byId('view-row'),more=byId('more-views');
    more.hidden=true;
    const buttons=[...host.children];
    for(const b of buttons)b.hidden=false;
    if(host.scrollWidth<=host.clientWidth+1)return;
    more.hidden=false;
    const active=buttons.find(b=>b.classList.contains('active'));
    for(const b of buttons.reverse()){
      if(host.scrollWidth<=host.clientWidth+1)break;
      if(b!==active)b.hidden=true;
    }
    if(active&&host.scrollWidth>host.clientWidth+1)active.hidden=true;
  }
  function angleChoices(container){
    // Stay on the current hardware. Do not rebuild any control widgets,
    // move their scroll position or cancel a held position on a slider.
    const options=reviewGuide.angles[nav.groups[0]];
    if(!options)return;
    const bar=el('nav','section-index angles');
    bar.setAttribute('aria-label','Viewing angles');
    put(bar,el('span','index-label','View'));
    for(const [label,...keys] of options){
      const key=keys[nav.seat];
      if(!views[key])continue;
      const b=button(bar,label,()=>{
        nav.orbitId=null;
        nav.caption=label;
        applyCameraPreset(key);
        byId('list-heading').textContent=nav.caption+' · '+byId('controls-list').querySelectorAll('.ctrl-row').length;
        byId('list-heading').title=nav.caption;
        refreshViews();
      });
      b.dataset.angle=key;
      b.title=views[key][0];
      mark(b,state.camPreset===key);
    }
    if(bar.children.length)container.prepend(bar);
  }
  function rowFor(item,global,section){
    const {c,k,label,id,extra,group}=item;
    const host=put(section,el('div','control-item'));
    const row=put(host,el('div','ctrl-row'));
    row.dataset.cid=id;
    row.classList.toggle('selected',state.selectedControlId===id);
    row.setAttribute('role','group');
    const name=family[c.seat_id]+' · '+label;
    row.setAttribute('aria-label',name);
    const head=put(row,el('div','ctrl-head'));
    const details=put(head,el('details','identity'));
    const title=put(details,el('summary','ctrl-id',label));
    title.title=id+' · Show identifiers and motion';
    const axis=c.axis&&c.range_deg?' · '+c.axis.toUpperCase()+' '+c.range_deg+'°':'';
    put(details,el('div','ctrl-meta',id+' · '+c.control_kind+axis));
    if(global)put(head,el('div','scope-label',family[c.seat_id]+' · '+groups[group][0]));
    const linked=extra.ocs_alias_of&&index.get(extra.ocs_alias_of);
    if(linked&&linked.c.seat_id!==c.seat_id)
      put(row,el('div','linked-note','Operates pilot hardware'));
    const note=approach(item);
    if(note)put(row,el('div','linked-note',note));
    const select=value=>{
      actuator(activeScene(),id,value);
      updateWidgets(id);
      updateSceneWorldMatrices(activeScene());
      showSelection(id);
      byId('pick-feedback').textContent=label;
    };
    controlWidget(c,row,select);
    // Identifier-only light labels can repeat a printed caption.
    for(const meta of row.querySelectorAll(':scope > .ctrl-meta'))
      if(meta.textContent&&lower(meta.textContent)===lower(label)&&c.control_kind==='indicator_lamp')meta.hidden=true;
    for(const sl of row.querySelectorAll('input'))sl.setAttribute('aria-label',name);
    const go=button(host,'Show',()=>reveal(id));
    go.className='show-control';
    go.dataset.show=id;
    go.setAttribute('aria-label','Show '+name+' in cockpit');
    go.title='Locate and highlight without operating';
    return row;
  }
  function draw(){
    const host=byId('controls-list');
    if(!host||!nav.ready)return;
    const scroll=host.scrollTop;
    const global=nav.all||!!state.controlSearch||nav.station!=null;
    const rows=matching();
    const toggle=byId('all-controls');
    mark(toggle,global);
    toggle.textContent=global?'Local':'Browse all';
    toggle.title=global?'Return to the current area':'Full control inventory, both seats';
    grouped(byId('list-seats').children,nav.station);
    grouped(byId('list-types').children,state.controlFilterKind);
    const filter=byId('filter-kinds');
    const kinds=byId('kinds');
    mark(filter,!kinds.hidden||state.controlFilterKind!=='All'||nav.station!=null);
    filter.setAttribute('aria-expanded',String(!kinds.hidden));
    const field=find('.ctrl-search');
    if(field.value!==state.controlSearch)field.value=state.controlSearch;
    byId('clear-query').hidden=!field.value;
    const scope=global?(nav.station===null?'Both seats':family[nav.station]):nav.caption;
    byId('list-heading').textContent=scope+' · '+rows.length;
    byId('list-heading').title=scope;
    host.replaceChildren();
    const box=document.createDocumentFragment();
    const sections=new Map();
    const matches=inspectionMatches(box);
    if(!rows.length&&matches)byId('list-heading').textContent='Views · '+matches;
    let group;
    for(const item of rows){
      if(!global&&!nav.pin&&group!==item.group){
        group=item.group;
        const header=put(box,el('div','area-heading',groups[group][0]));
        sections.set(group,header);
        if(!nav.chosen&&nav.groups.length===1&&nav.caption===groups[group][0])header.hidden=true;
      }
      rowFor(item,global,box);
    }
    if(sections.size>1&&rows.length>10){
      // Let the reviewer skip to the next section in place. This does
      // not refocus a camera, change the active control or fire a widget.
      const jumps=el('nav','section-index');
      jumps.setAttribute('aria-label','Jump to related controls');
      put(jumps,el('span','index-label','Jump'));
      const top=target=>{
        const origin=host.getBoundingClientRect().top;
        if(target===jumps)host.scrollTop=0;
        else host.scrollTop+=target.getBoundingClientRect().top-origin;
        target.tabIndex=-1;
        target.focus({preventScroll:true});
      };
      for(const [key,header] of sections){
        const word=groups[key][0];
        const link=button(jumps,word,()=>top(header));
        link.dataset.jump=key;
        link.title='Jump to '+word;
        const up=button(header,'Top ↑',()=>top(jumps));
        up.title='Back to related controls';
      }
      box.prepend(jumps);
    }
    if(!global&&!nav.pin)angleChoices(box);
    if(!rows.length&&!matches){
      const empty=put(box,el('div','empty-results'));
      if(global||state.controlFilterKind!=='All'){
        put(empty,el('p','', 'No controls match. Try the printed label or a shorter search.'));
        button(empty,'Clear filters',()=>allControls(null));
      }else{
        put(empty,el('p','', 'Inspection view. Click a control in the cockpit or browse both seats.'));
        button(empty,'All controls',()=>allControls(null));
      }
    }
    host.appendChild(box);
    host.scrollTop=scroll;
  }
  function redraw(){
    draw();
    byId('controls-list').scrollTop=0;
  }
  function allControls(seat){
    localMode();
    nav.all=true;
    nav.station=seat;
    redraw();
  }
  function filters(){
    const host=byId('controls-filter');
    const bar=put(host,el('div','search-bar'));
    const field=put(bar,el('div','search-field'));
    const input=put(field,el('input','ctrl-search'));
    input.type='search';
    input.autocomplete='off';
    input.spellcheck=false;
    input.placeholder='Find a control or view';
    input.setAttribute('aria-label','Search controls and views by name, label or ID');
    input.setAttribute('aria-controls','controls-list');
    const clear=()=>{
      state.controlSearch='';
      input.value='';
      redraw();
      input.focus();
    };
    const reset=bind(field,'clear-query','×',clear);
    reset.setAttribute('aria-label','Clear control search');
    bind(bar,'all-controls','Browse all',()=>{
      if(nav.all||nav.station!==null||state.controlSearch){
        localMode();
        redraw();
      }else allControls(null);
    });
    const panel=put(host,el('div'));
    panel.id='kinds';
    panel.hidden=true;
    const filter=bind(bar,'filter-kinds','',()=>{
      panel.hidden=!panel.hidden;
      filter.setAttribute('aria-expanded',String(!panel.hidden));
      draw();
    });
    filter.innerHTML='<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M2 5h16M2 15h16"/><circle cx="7" cy="5" r="2.4" fill="#11212b"/><circle cx="13" cy="15" r="2.4" fill="#11212b"/></svg>';
    filter.title='Filter by seat or type';
    filter.setAttribute('aria-label',filter.title);
    const seats=put(panel,el('div','ctrl-pills'));seats.id='list-seats';
    for(const [value,title] of [[null,'Both seats'],[0,'Pilot'],[1,'Instructor']]){
      const b=button(seats,title,()=>{nav.station=value;nav.all=true;redraw()});
      b.dataset.station=b.dataset.value=String(value);
    }
    const types=put(panel,el('div','ctrl-pills'));types.id='list-types';
    for(const category of Object.keys(categories)){
      const b=button(types,category,()=>{state.controlFilterKind=category;redraw()});
      b.dataset.value=category;
    }
    input.oninput=()=>{state.controlSearch=input.value.trimStart();redraw()};
    input.onkeydown=e=>{
      if(e.key==='Enter'){
        e.preventDefault();
        const id=matching()[0]?.id;
        if(id){reveal(id);input.blur()}
        else find('[data-inspect]')?.click();
      }else if(e.key==='Escape'){
        e.preventDefault();
        if(input.value)clear();
        else{localMode();redraw();input.blur()}
      }
    };
    window.addEventListener('keydown',e=>{
      if(e.defaultPrevented||e.ctrlKey||e.metaKey||e.altKey||find('dialog[open]')||isTypingTarget(e.target))return;
      if(e.key==='/'){e.preventDefault();switchTab();input.focus();input.select()}
      if(e.key==='Escape'){
        if(nav.returnTo)back();
        else{localMode();showSelection(null);redraw()}
      }
    });
  }

  function modal(id,label,action){
    const d=put(document.body,el('dialog','review-window'));
    d.id=id;
    d.setAttribute('aria-label',label);
    const top=put(d,el('div','review-head'));
    put(top,el('h2','',label));
    const close=button(top,'Done',()=>d.close());
    close.setAttribute('aria-label','Close '+label);
    d.onpointerdown=e=>{
      const rect=d.getBoundingClientRect();
      if(e.target===d&&(e.clientX<rect.left||e.clientX>rect.right||
          e.clientY<rect.top||e.clientY>rect.bottom))d.close();
    };
    action.onclick=()=>{d.showModal();d.querySelector('input[type=search]')?.focus()};
    action.setAttribute('aria-haspopup','dialog');
    action.setAttribute('aria-controls',id);
    return d;
  }
  function settings(d){
    const section=(label,nodes)=>{
      const box=put(d,el('section','settings-group'));
      put(box,el('h3','',label));
      for(const node of nodes)box.appendChild(node);
    };
    section('Lighting',[byId('grp-light')]);
    section('Lamp supply preview',[byId('dc-only'),el('div','supply-note',
      'With AC off, turn up ENG INSTR to check the emergency flood lights.')]);
    section('Surface',[byId('grp-shade')]);
    section('Pilot sight',[byId('grp-sight')]);
    section('Instrument samples',[find('.samples')]);
    section('Comparison',[byId('quick-compare'),byId('btn-snap-slot-a')]);
    const tech=put(d,el('details','guide-meta'));
    put(tech,el('summary','','View details and shortcuts'));
    for(const node of [find('.viewport-hud'),find('.viewport-help'),find('.header-meta'),
                       byId('hdr-class'),byId('hdr-copyright'),byId('ftr-build')])tech.appendChild(node);
    const note=put(tech,el('textarea'));
    note.readOnly=true;
    note.setAttribute('aria-label','View details for a screenshot');
    const describe=()=>{
      const mm=p=>[p[0],-p[2],p[1]].map(v=>+(1000*v).toFixed(2));
      const selected=state.selectedControlId;
      note.value=JSON.stringify({build:reviewGuide.sha.slice(0,12),seat:family[nav.seat],
        view:state.camPreset,eye_mm:mm(activeScene().batches.currentView.eye),
        aim_mm:mm(state.target),fov:views[state.camPreset][3],light:state.lightMode,dcOnly:!!state.dcOnly,
        shading:state.shadeMode,sample:find('[data-demo].active')?.dataset.demo,
        selected,value:state.controlValues[selected]});
    };
    tech.ontoggle=()=>{if(tech.open)describe()};
    const copy=button(tech,'Copy view details',async()=>{
      describe();
      try{await navigator.clipboard.writeText(note.value);copy.textContent='Copied'}
      catch{note.focus();note.select();copy.textContent='Press Ctrl+C to copy'}
      setTimeout(()=>copy.textContent='Copy view details',2200);
    });
    for(const b of d.querySelectorAll('[data-demo],[data-optic],[data-sight],#quick-compare,#btn-snap-slot-a')){
      b.addEventListener('click',()=>{
        if(b.hasAttribute('data-optic')){
          nav.seat=0;
          nav.orbitId=null;
          Object.assign(nav,contextFor('sight_controls',0,'sight'),{caption:b.title,pin:null});
          if(!nav.all)draw();
          refreshViews();
        }
        d.close();
      });
    }
    for(const b of d.querySelectorAll('[data-light],[data-shade],#dc-only')){
      b.addEventListener('click',()=>{if(tech.open)describe()});
    }
  }
  function init(){
    indexControls();
    const header=find('header');
    const bar=find('.toolbar');
    const title=byId('hdr-title');
    title.title=title.textContent;
    title.innerHTML='F-5F <span>Tiger II</span>';
    const seats=put(header,el('div','station-switch'));
    seats.setAttribute('role','group');
    seats.setAttribute('aria-label','Cockpit station');
    for(const [i,label] of family.entries()){
      const b=button(seats,label,()=>setArea(Math.max(0,nav.area),Math.max(0,nav.sub),i));
      b.dataset.seat=b.dataset.value=i;
      nav.buttons.push(b);
    }
    const tools=put(header,el('div','review-tools'));
    const library=modal('view-library','All views',bind(tools,'open-views','Views',null));
    const cf=byId('camera-filter');
    library.append(cf,byId('grp-camera'));
    cf.querySelector('input').placeholder='Search views or camera IDs';
    const display=modal('scene-tools','Scene',bind(tools,'open-scene','Scene',null));
    settings(display);
    const area=el('nav');area.id='area-nav';
    area.setAttribute('aria-label','Cockpit areas');
    for(const [i,[key,title]] of zones.entries()){
      const b=button(area,title,()=>setArea(i));
      b.dataset.area=key;
      b.title=[title,...zones[i][2].map(row=>row[0])].join(' · ');
    }
    const sub=el('div','review-sub');
    bind(sub,'nav-back','Back',back);
    const choices=put(sub,el('div'));choices.id='view-row';
    const overflow=modal('extra-views','Area views',bind(sub,'more-views','More',null));
    put(overflow,el('div')).id='more-list';
    bind(sub,'inspect-closer','Closer',null);
    const reset=byId('btn-reset-cam');
    reset.textContent='Recenter';
    reset.title='Restore this camera without resetting any controls';
    reset.addEventListener('click',()=>inspectOutboard(nav.orbitId));
    sub.appendChild(reset);
    bar.replaceChildren(area,sub);
    const bottom=find('footer');
    const label=el('span');label.id='active-view';
    const helper=el('span','review-hint','Click a part to find its controls   ·   Drag to orbit   ·   Scroll to zoom   ·   / to search');
    const status=el('span');status.id='pick-feedback';status.setAttribute('role','status');
    bottom.replaceChildren(label,helper,status,byId('ftr-status'));
    const h=find('.ctrl-heading h3');
    h.id='list-heading';h.setAttribute('aria-live','polite');
    byId('btn-reset-controls').textContent='Reset controls';
    byId('btn-reset-controls').title='Reset mechanical positions and instrument samples in both seats';
    byId('btn-reset-controls').addEventListener('click',()=>{status.textContent='Controls reset'});
    find('[data-tab=compare]').textContent='Compare';
    find('[data-tab=meta]').textContent='Asset info';
    filters();
    state.controlFilterKind='All';
    nav.ready=true;
    for(const b of library.querySelectorAll('[data-cam]')){
      const key=b.dataset.cam;
      b.title=key;
      const seat=stationOf(key);
      b.setAttribute('aria-label',(seat===null?'Tandem':family[seat])+' · '+b.textContent);
      b.dataset.place=seat===null?'Both':family[seat];
      b.addEventListener('click',()=>cameraJump(key));
    }
    const was=state.camPreset;
    if(views.pilot){
      nav.groups=zones[0][2][0][3].split(' ');
      nav.pin=home;
    }else{nav.all=true;nav.caption=views[was][0]}
    refreshViews();
    new ResizeObserver(()=>{fitRow();state.dirty=true}).observe(bar);
    window.addEventListener('resize',fitRow);
    // Selecting a surface is separate from rotating, panning and operating.
    // Only a stationary single tap is a pick. A drag must never fire it.
    let first;
    const moved=e=>Math.hypot(e.clientX-first.x,e.clientY-first.y)>5;
    canvas.addEventListener('pointerdown',e=>{
      first=e.isPrimary&&e.button===0&&!e.shiftKey?{id:e.pointerId,x:e.clientX,y:e.clientY}:null;
    });
    canvas.addEventListener('pointermove',e=>{if(first&&moved(e))first=null});
    canvas.addEventListener('pointercancel',()=>{first=null;dragMode=null});
    canvas.addEventListener('pointerup',e=>{
      if(!first||first.id!==e.pointerId||moved(e))return;
      first=null;
      const id=pickCockpitPart(activeScene(),e.clientX,e.clientY);
      if(id&&index.has(id))reveal(id,false);
      else{showSelection(null);status.textContent=''}
    });
    document.body.classList.add('review-ready');
  }
  return {init,draw};
})();
function renderControlsFilter(){cockpitBrowser.init()}
function renderControlsPanel(){cockpitBrowser.draw()}
