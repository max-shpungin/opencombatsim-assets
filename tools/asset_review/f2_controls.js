// SPDX-License-Identifier: LGPL-3.0-only
// Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
// P11 INSTRUMENTS, actuator and canopy conventions. Only for the F-2 binding
// set. glTF nodes keep their original transforms and their local pivots.
function f2Controls(nodes) {
  const byId = new Map();
  const rules = new Map();
  const numberList = s => s ? s.split(",").map(Number) : [];
  const rad = Math.PI / 180;
  const nearest = (a,v) => a.reduce((x,y) => Math.abs(y-v)<Math.abs(x-v) ? y : x);
  const front = "front_canopy_clamshell", rear = "rear_canopy_clamshell", both = "tandem_canopy";
  const locks = new Map([[front,"canopy_lever"], [rear,"rear_canopy_lever"]]);
  const autoReleased = new Set();
  const cages = new Map();

  for (const node of nodes) {
    const e = node.extras;
    const id = e.ocs_control_id;
    if (!id && !e.ocs_canopy_law && !e.ocs_grip_driver && !e.ocs_slide_driver) continue;
    const kind = e.ocs_control_kind || "";
    const key = (id || "").replace(/^(front|rear)_/, "");
    const native = e.ocs_axis_frame === "glTF" ||
      /^(stick_|trim_|weapon_release|pitch_damper_cutoff|nosewheel_steering|radar_search)/.test(key);
    const axis = e.ocs_axis || "x";
    const index = (native ? "xyz" : "xzy").indexOf(axis);
    const sign = !native && axis==="y" ? -1 : 1;
    const quantized = kind.startsWith("toggle_") || e.ocs_sound_profile==="rotary_detent";
    const stops = numberList(e.ocs_stops || (quantized ? e.ocs_detents : ""));
    const degrees = numberList(e.ocs_stops_deg);
    const gate = numberList(e.ocs_gate_deg);
    if ((degrees.length && degrees.length!==stops.length) || (gate.length && gate.length!==stops.length))
      throw Error("Invalid actuator stops for "+id);
    const unipolar = kind==="guard" || kind==="momentary" ||
      /^(gear_handle|toe_brake_|canopy_lever|ejection_handgrip_)/.test(key);
    const zero = unipolar ? 0 : e.ocs_shape_rest ?? 0.5;
    const invert = (axis==="x" && kind==="toggle_2pos" && key!=="canopy_lever") ||
      /^(flap_lever|throttle_[lr]|radar_tdc_slew_cap)$/.test(key);
    const span = sign * (e.ocs_direction ?? (invert ? -1 : 1)) * (e.ocs_range_deg || 0);
    const centered = ["rotary","axis_lever","toggle_3pos"].includes(kind);
    const rest = e.ocs_rest ?? e.ocs_spring_rest ?? (centered ? zero : 0);
    const r = {e, id, key, kind, index, sign, span, zero, rest, stops, degrees, gate,
      branch:numberList(e.ocs_branch_stops), alias:numberList(e.ocs_alias_values),
      labels:(e.ocs_legend || e.ocs_throw_labels || "").split(","),
      law:e.ocs_canopy_law ? JSON.parse(e.ocs_canopy_law) : null};
    rules.set(node,r);
    if (id) byId.set(id,r);
  }

  // Solve the fitted four-bar linkage on its installed branch. Rear hinges
  // carry a rational law. Both are relative rotations, never absolute poses.
  function hinge(law,t) {
    if (!t) return 0;
    if (law[0]!=="4bar") {
      const [a,b,c,d,e,f] = law;
      return t*(a+(b+t*(c+t*d))/(1+t*(e+t*f)));
    }
    const [,joint,ay,az,by,bz,cy,cz,dy,dz] = law;
    const u=(by-ay)*Math.cos(t)-(bz-az)*Math.sin(t);
    const v=(by-ay)*Math.sin(t)+(bz-az)*Math.cos(t);
    const x=dy-cy-u, h=dz-cz-v, d=Math.hypot(x,h);
    const r=(ay-cy)**2+(az-cz)**2, s=(by-dy)**2+(bz-dz)**2;
    const a=(r-s+d*d)/(2*d), b=Math.sqrt(r-a*a);
    const m=(x*a-h*b)/d, n=(h*a+x*b)/d;
    const angle=(y,z,p,q)=>Math.atan2(y*q-z*p,y*p+z*q);
    if (joint===1) return angle(by-dy,bz-dz,m+cy+u-dy,n+cz+v-dz);
    const arm=angle(ay-cy,az-cz,m,n);
    return joint===0 ? arm : t-arm;
  }

  function pose(node,c,t,q) {
    const r=rules.get(node);
    if (!r) return q;
    const {e,id,kind,index,sign,span,zero,stops,gate,degrees,law}=r;
    const v=c[id] ?? r.rest;
    if (law) {
      const driver=byId.get(e.ocs_canopy_driver);
      const theta=(c[driver.id] ?? driver.rest)*driver.e.ocs_hood_deg*rad;
      return quatMul(q,quatFromAxisAngle("x",hinge(law,theta)));
    }
    if (e.ocs_grip_driver) {
      const driver=byId.get(e.ocs_grip_driver);
      const range=driver.e.ocs_range_deg;
      const u=Math.max(0,((c[driver.id] ?? 0)*range-e.ocs_unlock_deg)/(range-e.ocs_unlock_deg));
      return quatMul(q,quatFromAxisAngle("x",u*e.ocs_rise_deg*rad));
    }
    if (e.ocs_slide_driver) t[2]+=(c[e.ocs_slide_driver] ?? 0)*e.ocs_draw_mm/1000;
    if (!id || e.ocs_alias_of || kind==="indicator_lamp") return q;
    if (e.ocs_travel_m || e.ocs_travel_mm!=null || e.ocs_pull_mm!=null) {
      // The offset runs along the mounted shaft, including sloping panels.
      const m=mat4FromTRS([0,0,0],q,[1,1,1]);
      const d=[0,0,0];
      if (e.ocs_travel_m) {
        for (let j=0;j<3;j++) d[j]=v*e.ocs_travel_m[j];
      } else if (e.ocs_rail_deg!=null) {
        d[2]=-(v-zero)*e.ocs_travel_mm/1000;
        d[1]=-d[2]*Math.tan(e.ocs_rail_deg*rad);
      } else if (e.ocs_pull_mm!=null) d[1]=e.ocs_pull_mm*v/1000;
      else d[index]=sign*e.ocs_travel_mm*v/1000;
      for (let j=0;j<3;j++) t[j]+=m[j]*d[0]+m[4+j]*d[1]+m[8+j]*d[2];
      return q;
    }
    let angle=(v-zero)*span;
    if (degrees.length || gate.length) {
      const i=stops.indexOf(nearest(stops,v));
      angle=gate.length ? gate[i] : e.ocs_pointer_deg-degrees[i];
    }
    return quatMul(q,quatFromAxisAngle("xyz"[index],angle*rad));
  }

  function mirror(r,value) {
    return r.alias.length ? Math.max(0,r.alias.indexOf(value)) : value;
  }
  function initial(id) {
    const r=byId.get(id);
    return r.e.ocs_alias_of ? mirror(r,byId.get(r.e.ocs_alias_of).rest) : r.rest;
  }
  function blocked(id,c) {
    const {e}=byId.get(id);
    const pre=e.ocs_seat_id ? "rear_" : "";
    if (e.ocs_chute_stage===1) return c[pre+"drag_chute_twist"]!==0;
    if (e.ocs_chute_stage===2) return c[pre+"drag_chute_handle"]!==1 || c[pre+"drag_chute_release"]!==0;
    if (e.ocs_chute_stage===3) return c[pre+"drag_chute_twist"]!==1 || c[pre+"drag_chute_handle"]!==1;
    if (e.ocs_grip_required) return c[e.ocs_grip_required]!==1;
    if (id.endsWith("oxygen_diluter_lever")) return c[pre+"oxygen_supply_lever"]===0;
    return false;
  }
  function command(id,value,c) {
    const r=byId.get(id), e=r.e;
    if (e.ocs_alias_of) return command(e.ocs_alias_of,r.alias.length?r.alias[Math.round(value)]:value,c);
    if (blocked(id,c)) return;
    let v=r.stops.length ? nearest(r.stops,value) : value;
    if (r.key.startsWith("ejection_handgrip_") && c[id]===1) return;
    if (r.key==="stby_adi_pull_btn") {
      if (v===1) {
        if (!cages.has(id)) cages.set(id,{origin:c[e.ocs_coaxial],locked:false});
        cages.get(id).held=true;
      } else if (cages.has(id)) {
        const latch=cages.get(id);
        latch.held=false;
        if (latch.locked) v=1;
        else cages.delete(id);
      }
    }
    if (r.key==="stby_adi_cage_knob" && c[e.ocs_coaxial]>0) {
      const latch=cages.get(e.ocs_coaxial);
      if (!latch?.held) return;
      latch.locked=Math.abs(v-latch.origin)>1e-6;
    }
    if (e.ocs_lift_id && c[id]>=e.ocs_idle_stop && v<e.ocs_idle_stop && c[e.ocs_lift_id]<1)
      v=e.ocs_idle_stop;
    if (e.ocs_release_catch && v>c[id] && c[e.ocs_release_catch]!==1) return;
    if (e.ocs_unlock_mm && c[e.ocs_coaxial]*byId.get(e.ocs_coaxial).e.ocs_travel_mm<e.ocs_unlock_mm)
      return;
    for (const [lid,lock] of locks) {
      if (id===lock && !v && c[lid]) return;
      if (id!==both && id!==lid) continue;
      if (v && !c[lock]) { c[lock]=1; autoReleased.add(lock); }
      if (!v && autoReleased.delete(lock)) c[lock]=0;
      c[lid]=v;
      if (lid===rear) c[both]=v;
    }
    c[id]=v;
    if (e.ocs_linked_control) c[e.ocs_linked_control]=v;
    if (e.ocs_alias_id) c[e.ocs_alias_id]=mirror(byId.get(e.ocs_alias_id),v);
    if (e.ocs_branch_id) c[e.ocs_branch_id]=r.branch[r.stops.indexOf(v)];
    if (e.ocs_branch_of) {
      const master=byId.get(e.ocs_branch_of);
      c[master.id]=master.stops[master.branch.indexOf(v)];
    }
    if (r.key==="oxygen_supply_lever" && v===0) c[id.replace("supply","diluter")]=1;
  }
  const timers=new Map();
  function cancel(id) {
    clearTimeout(timers.get(id));
    timers.delete(id);
  }
  function reset() {
    autoReleased.clear();
    cages.clear();
    for (const id of timers.keys()) cancel(id);
  }
  function description(id) {
    const {e,kind,span,index,gate,degrees}=byId.get(id);
    if (e.ocs_alias_of) return "Linked · "+e.ocs_alias_of;
    if (e.ocs_chute_stage) return ["","Deploy · pull 82.55 mm","Jettison cam · 90°","Jettison · pull 82.55 mm"][e.ocs_chute_stage];
    if (kind==="indicator_lamp") return "Indicator";
    if (e.ocs_hood_deg) return "Canopy · "+e.ocs_hood_deg+"°";
    if (e.ocs_pull_mm!=null) return "Push / pull · "+e.ocs_pull_mm+" mm";
    if (e.ocs_rail_deg!=null) return "Slide · "+e.ocs_travel_mm+" mm";
    if (e.ocs_travel_m) return "Press · "+(1000*Math.hypot(...e.ocs_travel_m)).toFixed(2)+" mm";
    if (e.ocs_travel_mm!=null) return "Travel · "+Math.abs(e.ocs_travel_mm)+" mm";
    const angles=degrees.length ? degrees : gate;
    const extent=angles.length ? Math.max(...angles)-Math.min(...angles) : Math.abs(span);
    return kind+" · local "+"XYZ"[index]+" "+extent+"°";
  }

  // Bind the existing packet widgets to normalized physical positions. In
  // particular a four-stop gate is not the integer 0/1/2 three-way widget.
  function bind(row,id,c,select) {
    const source=byId.get(id);
    const r=source.e.ocs_alias_of && !source.alias.length ? byId.get(source.e.ocs_alias_of) : source;
    const {e,kind,stops,labels}=r;
    const add=(parent,tag,css,label)=>{
      const child=document.createElement(tag);
      child.className=css;
      if (label) child.textContent=label;
      if (tag==="button") child.type="button";
      parent.appendChild(child);
      return child;
    };
    const soon=(value,ms)=>{
      cancel(id);
      timers.set(id,setTimeout(()=>{ timers.delete(id); select(value); },ms));
    };
    const stage=e.ocs_chute_stage;
    if (stage===3 || (kind==="momentary" && !stage)) {
      const pulling=e.ocs_axis==="y" ? e.ocs_travel_mm<0 && r.key!=="sight_cage_button"
                                      : e.ocs_axis==="z" && e.ocs_travel_mm>0;
      const box=add(row,"div","ctrl-pills");
      const values=stops.length>2 ? stops.slice(1) : [1];
      const action=r.key==="hbu_squeeze" ? "Squeeze" : pulling ? "Pull" : "Press";
      let held=null;
      const buttons=values.map((value,i)=>{
        const b=add(box,"button","pill amber",values.length>1 ? labels[i+1] : action);
        const down=()=>{ cancel(id); held=b; select(value); };
        const up=()=>{ if (held===b) { held=null; soon(0,180); } };
        b.onpointerdown=ev=>{
          if (ev.button!==0) return;
          b.setPointerCapture(ev.pointerId);
          down();
        };
        b.onpointerup=b.onpointercancel=b.onlostpointercapture=b.onblur=up;
        b.onkeydown=ev=>{
          if (ev.key!==" " && ev.key!=="Enter") return;
          ev.preventDefault();
          if (!ev.repeat) down();
        };
        b.onkeyup=ev=>{
          if (ev.key!==" " && ev.key!=="Enter") { return; }
          ev.preventDefault();
          up();
        };
        b.onclick=ev=>{ if (ev.detail===0) { down(); up(); } };
        return b;
      });
      const latch=r.key==="stby_adi_pull_btn" && add(box,"button","pill");
      if (latch) {
        // P11 review gesture. The angular increment and reversal are illustrative.
        latch.title="Preview latch. Turn back to the original setting to release.";
        latch.onclick=()=>{
          cancel(id);
          select(1);
          const {locked,origin}=cages.get(id);
          command(e.ocs_coaxial,locked ? origin : origin+(origin<.5 ? .12 : -.12),c);
          select(0);
        };
      }
      if (e.ocs_inoperative) add(row,"div","ctrl-meta","Mechanical travel only · inoperative");
      row.refresh=()=>{
        buttons.forEach((b,i)=>{
          b.disabled=blocked(id,c);
          b.classList.toggle("active",c[id]===values[i]);
          if (stage===3) b.textContent=b.disabled?"Turn cam first":"Pull to jettison";
          if (e.ocs_grip_required) b.textContent=b.disabled?"Raise handgrip first":"Squeeze";
        });
        if (latch) {
          const locked=Boolean(cages.get(id)?.locked);
          latch.textContent=locked ? "Pull and turn back" : "Pull and turn";
          latch.classList.toggle("active",locked);
        }
      };
    } else if (stage!==2 && (kind==="axis_lever" || kind==="rotary")) {
      const slider=add(row,"input","ctrl-slider");
      slider.type="range"; slider.min="0"; slider.max=String(stops.length ? stops.length-1 : 100);
      slider.step="1";
      const readout=add(row,"div","ctrl-meta");
      slider.oninput=()=>{
        const v=stops.length ? stops[+slider.value] : +slider.value/100;
        if (e.ocs_release_catch && v>c[id]) command(e.ocs_release_catch,1,c);
        if (e.ocs_lift_id && !e.ocs_seat_id && v<e.ocs_idle_stop) command(e.ocs_lift_id,1,c);
        select(v);
      };
      slider.onchange=()=>{
        if (e.ocs_release_catch) { command(e.ocs_release_catch,0,c); select(c[id]); }
        if (e.ocs_lift_id && !e.ocs_seat_id) { command(e.ocs_lift_id,0,c); select(c[id]); }
        if (e.ocs_spring_rest!=null && (e.ocs_spring_from==null || c[id]===e.ocs_spring_from))
          select(e.ocs_spring_rest);
      };
      row.refresh=()=>{
        const i=stops.length ? stops.indexOf(nearest(stops,c[id])) : -1;
        slider.value=String(i>=0 ? i : Math.round(100*c[id]));
        readout.textContent=i>=0 ? "Stop "+(i+1)+" / "+stops.length+(labels[i]?" · "+labels[i]:"")
          : "Position "+slider.value+"%";
        if (r.key.startsWith("ejection_handgrip_") && c[id]===1)
          readout.textContent="Locked · reset controls to stow";
        if (r.key==="stby_adi_cage_knob" && cages.get(e.ocs_coaxial)?.locked)
          readout.textContent="Caged · pull and turn back to free";
        if (e.ocs_lift_id && e.ocs_seat_id && c[id]===e.ocs_idle_stop)
          readout.textContent="IDLE · use pilot lift to pass stop";
      };
    } else {
      const box=add(row,"div","ctrl-pills");
      const values=stops.length ? stops : [0,1];
      const captions=stage===1 ? ["Stow","Pull to deploy"] : stage===2 ? ["Return","Turn for jettison"] :
        kind==="guard" ? ["Closed","Open"] : kind==="indicator_lamp" ? ["Off","Lit"] :
        labels.length===values.length ? labels : values.map((_,i)=>"POS "+i);
      const buttons=values.map((v,i)=>{
        const b=add(box,"button","pill",captions[i]);
        b.onclick=()=>{
          cancel(id);
          if (e.ocs_unlock_mm) command(e.ocs_coaxial,1,c);
          select(v);
          if (e.ocs_unlock_mm) {
            cancel(e.ocs_coaxial);
            timers.set(e.ocs_coaxial,setTimeout(()=>{
              timers.delete(e.ocs_coaxial);
              command(e.ocs_coaxial,0,c);
              for (const item of document.querySelectorAll(".ctrl-row")) item.refresh?.();
              updateSceneWorldMatrices(activeScene());
              state.dirty=true;
            },200));
          }
          if (e.ocs_spring_rest!=null && (e.ocs_spring_from==null || v===e.ocs_spring_from))
            soon(e.ocs_spring_rest,400);
        };
        return b;
      });
      const hint=(stage===2 || r.key==="oxygen_diluter_lever") && add(row,"div","ctrl-meta");
      row.refresh=()=>{
        const stop=blocked(id,c);
        buttons.forEach((b,i)=>{
          b.disabled=stop;
          b.classList.toggle("active",values[i]===c[id]);
        });
        if (stage===2) hint.textContent=stop?"Requires a deployed handle and released grip":"Return cam to stow";
        else if (hint) hint.textContent=stop?"Turn oxygen supply on first":"";
      };
    }
    row.refresh();
  }
  return {byId,pose,initial,blocked,command,reset,description,bind};
}
