/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Real cameras first. Additional gazes are expressed in glTF metres, both
// vertically offset and translated aft at the instructor's eye. The nominal
// scale below is the centre derivative of a rectilinear display. Pixels per
// degree increase away from centre, so the audit also measures angular size.
export function surfaceSchedule(mounts){
  const shots=[];
  const shot=(key,name=key,settings={})=>shots.push({key,name,demo:'trim',light:'noon',dc:false,...settings});
  const group=(names,suffix='',settings={})=>{
    for(const key of names.split(/\s+/).filter(Boolean))shot(key,key+suffix,settings);
  };
  const daylight=['noon','glint','overcast','dusk','night'];
  group('pilot wso hero pilot_flight rear_flight mag_card mag_bracket camera_head power down_lights wheel aft_wheel '+
        'aft_pushlights pilot_hook rear_hook fore_port_lightplate aft_port_lightplate fore_stbd_lightplate '+
        'aft_stbd_lightplate mirror rear_mirror pilot_caution rear_caution rear_fuel rear_gyro fore_liner_l '+
        'aft_liner_r pilot_footwell rear_footwell rear_light pilot_aux groove lamp aft_lamp '+
        'fore_knees aft_knees fore_standby aft_standby power_cheek power_gate pilot_thumb rear_thumb '+
        'seat_load aft_seat_load low_strap harness boot_zipper rear_boot_zipper b8_search b8_trigger rear_b8 '+
        'pilot_port rear_stbd camera_lights instructor_aoa pilot_raking rear_raking fore_lid aft_lid '+
        'camera_assembly camera_top camera_forward camera_prism pilot_stores pedal_beam pedal_web fore_ramp aft_ramp');
  group('pilot wso pilot_flight rear_flight power fore_port_lightplate aft_stbd_lightplate mag_card '+
        'fore_knees aft_knees pilot_thumb rear_thumb seat_load harness b8_trigger fore_liner_l aft_liner_r',
        '_glint',{light:'glint'});
  group('pilot wso fore_liner_l aft_liner_r pilot_flight rear_flight','_cloud',{light:'overcast'});
  group('pilot wso mirror rear_mirror fore_liner_l aft_liner_r','_dusk',{light:'dusk'});
  group('pilot wso pilot_flight rear_flight power down_lights pilot_caution rear_caution rear_fuel rear_gyro '+
        'pilot_aux rear_light mag_card camera_head camera_assembly pilot_stores fore_standby aft_standby '+
        'lamp aft_lamp fore_liner_l aft_liner_r fore_lid fore_port_lightplate aft_stbd_lightplate',
        '_night',{demo:'dim',light:'night'});
  group('pilot wso pilot_flight rear_flight fore_standby aft_standby','_turn',{demo:'turn'});
  group('pilot_flight rear_flight fore_standby aft_standby','_offflag',{demo:'flags'});
  for(const angle of [0,1]){
    for(const key of ['pilot','wso'])for(const side of [-1,1]){
      const moving={demo:'turn',options:{near:.04,eye:[side*.032,key==='pilot'?0:.13,key==='pilot'?0:1.43]},
                    set:{tandem_canopy:angle}};
      shot(key,key+'_move_'+angle+'_'+(side<0?'l':'r'),moving);
    }
  }
  for(const seat of [0,1]){
    const key=seat?'wso':'pilot',tag=seat?'rear':'pilot',pre=seat?'rear_':'';
    const local=([x,y,z])=>[x,y+.13*seat,z+1.43*seat];
    const gaze=(eye,target,fov)=>({eye:local(eye),target:local(target),fov,near:.003});
    const values=obj=>Object.fromEntries(Object.entries(obj).map(([k,v])=>[pre+k,v]));
    const test=values({lighting_warning_sw:1});
    const dim={set:{...test,...values({lighting_flt_instr_knob:.62})},
               actions:[[pre+'lighting_interior_sw',0,true]]};
    const both={lighting_warning_sw:1,rear_lighting_warning_sw:1};
    const off={sight_reticle_int_knob:0,radar_bright_knob:0,rear_radar_bright_knob:0,rwr_int_knob:0};
    shot(key,key+'_dark',{light:'night',set:off});
    shot(key,key+'_reticle',{light:'night'});
    for(const name of ['eng_instr','flt_instr','console','flood']){
      const set=values({['lighting_'+name+'_knob']:1});
      shot(key,key+'_'+name,{light:'night',set});
      if(name==='eng_instr')shot(key,key+'_dc',{light:'night',dc:true,set});
    }
    shot(key,key+'_dc_dark',{light:'night',dc:true,set:off});
    shot(key,key+'_test',{set:test});
    shot(key,key+'_both',{set:both,light:'night'});
    shot(key,key+'_dim',{light:'night',...dim});
    shot(key,key+'_inhibit',{light:'night',...dim,set:{...dim.set,...values({lighting_flood_knob:1})}});
    const kneepad=(seat?'aft':'fore')+'_knees',well=tag+'_footwell',toe=seat?'rear':'front';
    const brakes={[toe+'_toe_brake_l']:1,[toe+'_toe_brake_r']:1};
    group(kneepad+' '+well,'_pressed',{set:brakes});
    shot(well,well+'_glint',{set:brakes,light:'glint'});
    const hook=tag+'_hook',button=pre+'arresting_hook_btn';
    for(const [label,pushed,power] of [['press',1,0],['test',0,1],['both',1,1]])
      shot(hook,hook+'_'+label,{set:{[button]:pushed},lamps:{[button]:power}});
    const gear=seat?'aft_pushlights':'down_lights',wheel=seat?'aft_wheel':'wheel';
    for(const [suffix,what] of [
      ['_test',{set:test}],['_dim',{...dim,light:'night'}],
      ['_both',{light:'night',set:both}],['_dc',{...dim,light:'night',dc:true}],
    ])group(gear+' '+wheel,suffix,what);
    for(const which of ['n','l','r'])
      shot(gear,gear+'_press_'+which,{set:values({['gear_down_test_'+which]:1})});
    // Keep the original aft close-up and its cropped field for history.
    // Translate a second view 41 mm inboard with the instructor's cluster.
    if(seat){
      const options={eye:[-.280,-.133,.812],target:[-.304,-.151,.744],near:.003,fov:50};
      for(const suffix of ['','_test','_dim','_press_n','_press_l','_press_r']){
        const original=shots.find(row=>row.name===gear+suffix);
        shots.push({...original,name:'rear_pushlights'+suffix,options,mask:true});
      }
    }
    shot(wheel,wheel+'_alone',{lamps:values({gear_warning_lamp:1})});
    // Track the bore, clear shoulder and silvered strip through the same
    // glass at both seats. Include an isolated opposite-seat command.
    const unsafe=values({gear_warning_lamp:1});
    shot(wheel,wheel+'_opposite',{lamps:{[(seat?'':'rear_')+'gear_warning_lamp']:1}});
    for(const light of ['glint','night']){
      shot(wheel,wheel+'_'+light,{light});
      shot(wheel,wheel+'_'+light+'_alone',{light,lamps:unsafe});
    }
    const axis=[-.345+.041*seat,-.34456,-.650755];
    for(const [name,delta,light] of [
      ['face',[0,.033,.089],'night'],['oblique',[.106,.018,.033],'noon']]){
      const options=gaze(axis.map((p,i)=>p+delta[i]),axis,32);
      for(const lit of [false,true])
        shot(wheel,wheel+'_'+name+(lit?'_on':'_off'),{options,light,lamps:lit?unsafe:{}});
    }
    const scope=seat?'rear_fuel rear_gyro':'pilot_caution';
    group(scope,'_test',{set:test});
    // Chronological physical movements are applied after the stationary
    // commands. Every case starts with a reset of both stations.
    for(const [part,aim,x] of [
      ['main',[.028,-.171,-.677],.027],['deck',[.355,-.582,-.551],.108],
      ['gear',[-.304,-.386,-.68],-.108],['lower',[.112,-.515,-.67],.06],
    ]){
      for(const lean of [0,1]){
        const eye=lean?[x,-.065,-.11]:[0,0,0];
        const options=gaze(eye,aim,2*Math.atan(400*Math.PI/(180*20))*180/Math.PI);
        const dark={lamps:values({oxygen_flow_indicator:0})};
        const bright={set:test,lamps:values({oxygen_flow_indicator:1})};
        for(const [name,sample] of [
          ['day',{...dark,mask:true}],['active',bright],['night',{...dark,light:'night'}],
          ['lit',{...bright,light:'night'}],['dim',{...bright,...dim,light:'night'}],
        ])shot(key,'read_'+seat+'_'+part+'_'+lean+'_'+name,{options,...sample});
        if(part==='deck'){
          // One passive oxygen shutter per station, under actual floods.
          for(const level of [0,1])shot(key,'read_'+seat+'_breath_'+lean+'_'+level,
            {options,light:'night',set:values({lighting_flood_knob:1}),
             lamps:values({oxygen_flow_indicator:level})});
        }
      }
    }
    // Close framing judges the printed legend independent of the display
    // angular-density limit. Keep the inherited caution camera as well.
    const chart=gaze([.35,-.333,-.487],[.355,-.59,-.557],27);
    for(const [name,sample] of [
      ['off',{}],['on',{set:test}],['dim',{...dim,light:'night'}],
    ])shot(key,key+'_matrix_'+name,{options:chart,...sample});
    // Six small round indicators use two optical axes and three
    // diameters. Keep every dome and its socket inside the image.
    const fcr=seat?[.218,-.183,.7361]:[.101,-.238,-.6939];
    const lenses={
      fcr:{target:fcr,eye:[fcr[0]-.018,fcr[1]+.009,fcr[2]+.105],fov:22,near:.003},
      tacan:gaze([-.002,-.510,-.522],[-.022,-.54583,-.64733],32)
    };
    if(!seat)lenses.iff=gaze([.329,-.443,-.447],[.355,-.58490,-.49882],26);
    for(const [unit,options] of Object.entries(lenses)){
      for(const [suffix,sample] of [
        ['off',{}],['on',{set:test}],['dim',{...dim,light:'night'}]
      ])shot(key,key+'_round_'+unit+'_'+suffix,{options,mask:true,...sample});
    }
    for(const [index,{foot}] of mounts.fixed[seat].entries()){
      const [x,y,z]=foot,side=Math.sign(x),brow=index<2;
      const eye=brow?[side*.142,-.236+.13*seat,-.528+1.43*seat]:[x-side*.147,y-.074,z];
      for(const value of [0,1]){
        const name=brow?'brow_'+(side<0?'l':'r'):'wall_'+(index-2)+'_';
        shot(key,key+'_'+name+value,{light:value?'night':'noon',set:values({lighting_flood_knob:value}),
             options:{eye,target:foot,fov:brow?27:29,near:.003}});
      }
    }
    const lens=gaze([.37,-.337,-.068],[.385,-.347,.077],27);
    const pool=gaze([.143,-.219,-.18],[.37,-.541,-.396],46);
    for(const [name,position,level,press,tilt] of [
      ['off',0,0,0,.5],['red',0,1,0,.5],['rose',1/3,1,0,.5],['spot',2/3,1,0,.5],
      ['wide',1,1,0,.5],['red_down',0,1,0,0],['white_down',2/3,1,0,0],
      ['white_up',2/3,1,0,1],['low',1,.15,0,.5],['press',1,.15,1,.5],
    ]){
      const set=values({utility_light_lens:position,utility_light_tilt:tilt,
                        utility_light_intensity:level,utility_light_btn:press});
      shot(key,key+'_pool_'+name,{set,light:'night',options:pool});
      if(tilt===.5)shot(key,key+'_lens_'+name,{set,light:'night',options:lens});
    }
  }
  shot('pilot','pilot_arms',{light:'night',set:{armt_light_knob:1}});
  shot('pilot','pilot_panel',{light:'night',set:{armt_light_knob:1},actions:[['sight_panel_light_btn',1,true]]});
  shot('mag_card','mag_card_eng',{light:'night',set:{lighting_eng_instr_knob:1}});
  shot('mag_card','mag_card_sw',{light:'night',set:{compass_light_sw:1}});
  for(const [i,target] of [[0,[0,0,0]],[1,[-.032,0,0]],[2,[.032,0,0]],[3,[.205,-.039,-.157]]]){
    for(const light of ['noon','night']){
      const options={eye:target,target:[.134,.065,-.562],near:.003,fov:13};
      shot('mag_card','compass_'+i+'_'+light,{light,options,
        set:{compass_light_sw:1,lighting_eng_instr_knob:.83},readings:{0:{magnetic_deg:i*90}}});
    }
  }
  for(const [i,v] of [0,1/3,2/3,1].entries()){
    for(const light of ['noon','glint']){
      const setting={light,set:{sight_camera_f_stop:v},readings:{0:{camera_motor_deg:87*i,camera_film_ft:13*i,no_film:+!i}}};
      group('camera_head camera_top camera_forward camera_prism','_'+i+'_'+light,setting);
      // On-axis witness of both clear apertures. Preserve the oblique
      // reviewer positions above including any real clipping by the bore.
      for(const [key,eye,target,fov] of [
        ['forward',[0,-.03755,-.764],[0,-.03755,-.65272],17],
        ['prism',[0,-.0419,-.49],[0,-.0419,-.59375],8]]){
        shot('camera_'+key,'camera_'+key+'_axial_'+i+'_'+light,
             {...setting,options:{eye,target,fov,near:.003}});
      }
    }
  }
  // Project the same uninterrupted metal across the divider from
  // outside and inside each rail. Include both active flood banks.
  for(const light of ['noon','overcast','glint','night']){
    const set=light==='night'?{lighting_flood_knob:1,rear_lighting_flood_knob:1}:{};
    for(const sign of [-1,1]){
      const side=sign<0?'l':'r';
      for(const [part,key,eye,target,fov] of [
        ['balance','lift_arm',[sign*.305,.035,.480],[sign*.388,.0241,.555],38],
        ['wall','rear_footwell',[sign*.219,-.392,.747],[sign*.281,-.53952,.555],36],
        ['inner','rear_footwell',[sign*.210,-.440,.690],[sign*.281,-.540,.555],42],
      ])shot(key,part+'_'+side+'_'+light,{light,set,mask:true,options:{eye,target,fov,near:.003}});
    }
  }
  for(const row of shots){
    if(['camera_top','camera_head','camera_forward','camera_prism'].includes(row.key)||
       ['down_lights','aft_pushlights','wheel','aft_wheel','pilot_hook','rear_hook','mag_card'].includes(row.name))
      row.mask=true;
  }
  return shots.sort((a,b)=>daylight.indexOf(a.light)-daylight.indexOf(b.light));
}
