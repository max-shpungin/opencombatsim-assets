/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
const $ = id => document.getElementById(id);
const number = n => n.toLocaleString("en-US");
function chosen(button,active){
  button.classList.toggle('active',active);
  button.setAttribute('aria-pressed',String(active));
}
function options(key,initial,onChange){
  const buttons=[...document.querySelectorAll('[data-'+key+']')];
  function select(value){
    for(const b of buttons)chosen(b,b.dataset[key]===value);
    onChange(value);
    state.dirty=true;
  }
  for(const b of buttons)b.onclick=()=>select(b.dataset[key]);
  select(initial);
  return select;
}

function updateHud(){
  const lod=PAYLOAD.lods[state.lodIndex];
  const fraction=lod.triangles/PAYLOAD.lods[0].triangles;
  $('hud-metrics').textContent=lod.label+'  /  '+number(lod.triangles)+' triangles  ·  '+(100*fraction).toFixed(1)+'% of LOD0';
}

function fit(){
  const aspect=canvas.clientWidth/Math.max(canvas.clientHeight,1);
  const presets={
    hero:[2.22,.42,11.9,13.2,-.73],side:[Math.PI/2,.03,8.5,18.4,0],
    top:[0,1.569,18.9,10.2,0],belly:[0,-1.45,18.9,10.1,0],aft:[.32,.21,12,12,1.9]
  };
  const [yaw,pitch,minD,minW,z]=presets[state.camPreset];
  const depth=state.camPreset==='hero'?3.6:0;
  Object.assign(state,{orbitYaw:yaw,orbitPitch:pitch,orbitDist:Math.max(minD,minW/aspect+depth),
    target:[0,1.77,z],dirty:true});
}

function hinges(){
  const controls=[];
  const box=$('hinges');
  const groups=[
    ['WINGS',[['LeadingEdgeFlap','Leading flap'],['TrailingEdgeFlap','Trailing flap'],['Aileron','Aileron']]],
    ['TAIL',[['Stabilator','Stabilator'],['Rudder','Rudder']]],
    ['UNDERBODY',[['SpeedBrake','Speed brake'],['LandingGear_Nose','Nose gear'],['LandingGear_Main','Main gear']]]
  ];
  function pose(){
    for(const scene of state.scenes)updateSceneWorldMatrices(scene);
    state.dirty=true;
  }
  for(const [title,rows] of groups){
    const heading=document.createElement('h3');
    heading.textContent=title; box.append(heading);
    for(const [key,label] of rows){
      for(const n of activeScene().nodes.filter(n=>n.name===key || n.name.startsWith(key+'_'))){
        const name=n.name;
        const [min,max]=n.extras.ocs_limits_deg;
        const line=document.createElement('label');
        const input=document.createElement('input'), value=document.createElement('output');
        line.append(label+(name===key?'':' · '+name.slice(-1)),input,value);
        Object.assign(input,{type:'range',min,max,step:1,value:0});
        value.textContent='0°';
        input.oninput=()=>{
          value.textContent=input.value+'°';
          state.controlValues[name]=+input.value;
          pose();
        };
        input.onfocus=()=>{state.selectedControlId=name;state.dirty=true;};
        input.onblur=()=>{state.selectedControlId=null;state.dirty=true;};
        controls.push(input); box.append(line);
      }
    }
  }
  $('neutral').onclick=()=>{for(const input of controls){input.value=0;input.oninput();}};
}

function field(){
  const {report,credit,dem,pairs,buildings}=PAYLOAD.field;
  pairs.corridor=[PAYLOAD.browser_shot,PAYLOAD.ue5_shot];
  const notes={
    corridor:'Trace the runway between the threshold bars. Color changes mark elevation bands across the 6 km patch.',
    threshold:'Compare the stepped roof on the left with the approach markings on the right. The footprints come from the world pack.',
    apron:'Check where the tires meet the pavement. The shadow is a fixed projection of the LOD0 mesh.'
  };
  options('view','corridor',key=>{
    [$('web').src,$('ue').src]=pairs[key];
    $('view-note').textContent=notes[key];
  });
  options('mode','wipe',key=>{
    $('pair').classList.toggle('split',key==='split');
    $('wipe').disabled=key==='split';
  });
  $('wipe').oninput=e=>$('pair').style.setProperty('--split',e.target.value+'%');
  $('height').textContent='The sampled center is '+dem[1].toFixed(2)+' m above the elevation datum. The two ends measure '+dem[0].toFixed(2)+' m and '+dem[2].toFixed(2)+' m.';
  $('attribution').textContent=credit;
  const errors=report.max_delta_uu;
  $('import').textContent='UE '+report.version.split('-')[0]+' imported '+report.meshes+' meshes at 100 UU per meter. The largest bounds differences were '+(errors.fighter_proxy_lod0*10).toFixed(4)+' mm on the aircraft and '+(errors.corridor*10).toFixed(4)+' mm on the patch.';
  for(const [label,v] of [['Runway','2,000 × 45 m'],['Height grid','241 × 241'],['Sample interval','25 m'],['Building footprints',buildings],['Motion tags',report.tagged+' / 14']]){
    const line=document.createElement('div'), value=document.createElement('b');
    value.textContent=v; line.className='read';line.append(label,value);$('measurements').append(line);
  }
}

function initialize(){
  PAYLOAD.lods.forEach((lod,i)=>{
    const b=document.createElement('button');
    b.textContent=lod.label;
    b.title=number(lod.triangles)+' triangles';
    b.dataset.lod=i;
    $('lods').append(b);
  });
  options('lod','0',level=>{state.lodIndex=Number(level);updateHud();});
  const cam=options('cam','hero',value=>{state.camPreset=value;fit();});
  $('reset').onclick=()=>cam('hero');
  options('light','noon',value=>state.lightMode=value);
  options('shade','pbr',value=>state.shadeMode=value);
  $('license').textContent=PAYLOAD.copyright;
  hinges();
  field();
  for(const tab of ['inspect','compare']){
    $(tab).onclick=()=>{
      document.body.classList.toggle('field',tab==='compare');
      for(const name of ['inspect','compare'])chosen($(name),name===tab);
      state.dirty=true;
    };
  }
  new ResizeObserver(()=>{if(canvas.clientWidth)fit();}).observe(canvas.parentElement);
}
