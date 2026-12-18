"""Rebuild the P-09 viewer with the shared offline packet generator.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Run python build_p09_review.py [--browser-shot _renders/hero.png].
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "p02_f5e_gear_flap_panel"))
import build_p02_review as base


# Positions in glTF metres. Crop in world space so material batching
# cannot hide parts shared between different inspection views.
CAMERA = """
    const radioBounds = [-.074,-.75,-.71,.074,-.39,-.42];
    const leftBounds = [-.46,-.605,-.61,-.26,-.32,.25];
    const rightBounds = [.26,-.605,-.61,.46,-.32,.25];
    const gearBounds = [-.40,-.397,-.735,-.29,-.244,-.615];
    const cameras = {
      hero:    [[0,-.498,-.257],.14,.71,1.27],
      left:    [[-.355,-.49,-.200],1.57,1.28,.72,leftBounds],
      right:   [[ .355,-.49,-.200],-1.57,1.28,.72,rightBounds],
      upperL:  [[-.240,-.493,-.676],.08,.12,.295,[-.44,-.64,-.73,-.074,-.398,-.615]],
      upperR:  [[ .240,-.493,-.676],-.08,.12,.295,[.074,-.64,-.73,.44,-.398,-.615]],
      fuel:    [[-.351,-.551,-.673],.28,.16,.165,[-.44,-.64,-.73,-.26,-.504,-.615]],
      cabin:   [[.148,-.446,-.673],.25,.27,.178,[.074,-.51,-.73,.202,-.398,-.615]],
      radar:   [[-.355,-.492,-.166],.14,1.48,.245,leftBounds],
      lamps:   [[.355,-.508,-.486],0,1.43,.131,rightBounds],
      air:     [[.355,-.507,-.564],0,1.31,.151,rightBounds],
      trim:    [[-.355,-.505,.027],0,1.32,.249,leftBounds],
      lights:  [[.355,-.507,-.196],0,1.39,.261,rightBounds],
      comm:    [[.355,-.507,-.346],0,1.40,.253,rightBounds],
      stack:   [[0,-.55,-.541],.16,.28,.414,radioBounds],
      radio:   [[0,-.48,-.554],-.045,.28,.211,radioBounds],
      power:   [[-.355,-.443,-.376],.86,.69,.391,leftBounds],
      grip:    [[-.302,-.390,-.386],1.22,.24,.109,leftBounds],
      gate:    [[-.409,-.454,-.303],.62,.61,.130,leftBounds],
      gear:    [[-.345,-.323,-.708],.055,.04,.192,gearBounds],
      groove:  [[-.345,-.297,-.7125],0,0,.054,gearBounds],
      flaps:   [[-.299,-.157,-.684],.07,.06,.065,[-.33,-.19,-.72,-.266,-.13,-.61]]
    };
    const [target, yaw, pitch, distance, crop] = cameras[preset];
    state.detail = null;
    state.crop = crop || [-2,-2,-2,2,2,2];
    state.target = [...target];
    state.orbitYaw = yaw;
    state.orbitPitch = pitch;
    const aspect = canvas.clientWidth / Math.max(1,canvas.clientHeight);
    const span = ["left","right","upperL","upperR","lamps","fuel","radar"].includes(preset) ? 1.39 : 1.10;
    state.orbitDist = distance * Math.max(1,span/aspect);
"""


MOTION = """
          // Translate a local stroke in the exported part frame, including
          // a parent rotation baked into a node during static batching.
          const axisIndex = {x:0, y:2, z:1}[axis];
          const sign = axis === "y" ? -1 : 1;
          if (kind === "momentary") {
            const frame = mat4FromTRS([0,0,0],q,[1,1,1]);
            const travel = sign * val * nd.extras.ocs_travel_mm * .001;
            for (let i=0; i<3; ++i) t[i] += frame[axisIndex*4+i] * travel;
          } else if (cid === "flap_thumb_switch") {
            t[2] -= (val-1) * .0042;
            t[1] -= (val-1) * .00122;
          } else if (kind !== "indicator_lamp") {
            // A guard starts closed. All other symmetric ranges are specified
            // end-to-end, with the neutral position halfway between the stops.
            let fraction = kind === "toggle_3pos" ? (val-1)*.5 : val-.5;
            if (kind === "guard") fraction = val;
            else if (cid === "gear_handle") fraction = -val;
            else if (cid === "flap_lever" || cid === "radar_tdc_slew_cap" || cid.startsWith("front_throttle_") ||
                     (kind === "toggle_2pos" && axis === "x") ||
                     ["uhf_function_knob","uhf_freq_mode_knob","tacan_mode_knob","radar_range_knob",
                      "radar_mode_knob","ale40_chaff_knob","ale40_flare_knob","external_stores_knob"].includes(cid))
              fraction *= -1;
            const degrees = fraction * rangeDeg;
            const rotation = quatFromAxisAngle("xyz"[axisIndex], sign * degrees * Math.PI / 180);
            q = quatMul(q, rotation);
          }
        }
"""


# The pick pass shares depth testing and clipping with the visible model.
# The colour buffer exists for one synchronous read and is never captured.
PICKING = """
  let clickStart = null;
  canvas.addEventListener("pointerdown", e => {
    clickStart = e.button === 0 && !e.shiftKey ? [e.clientX,e.clientY] : null;
  });
  canvas.addEventListener("pointercancel", () => { clickStart = null; });
  canvas.addEventListener("pointerup", e => {
    if (!clickStart || Math.hypot(e.clientX-clickStart[0],e.clientY-clickStart[1])>4) return;
    clickStart = null;
    const box = canvas.getBoundingClientRect();
    const x = Math.floor((e.clientX-box.left)*canvas.width/box.width);
    const y = canvas.height-1-Math.floor((e.clientY-box.top)*canvas.height/box.height);
    const pixel = new Uint8Array(4);
    try {
      drawFrame(true);
      gl.readPixels(x,y,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
    } finally { drawFrame(); }
    if (pixel[2] !== 255 || pixel[1] !== 0) return;
    const node = activeScene().nodes[pixel[0]-1];
    const key = node?.extras?.ocs_control_id;
    const ctrl = controlIndex.get(key);
    if (!ctrl) return;
    const row = rows.get(key);
    if (row.hidden) {
      document.getElementById("part-search").value = "";
      setCategory("All");
    }
    if (!document.querySelector('[data-tab="controls"]').classList.contains("active"))
        document.querySelector('[data-tab="controls"]').click();
    row.scrollIntoView({block:"nearest"});
    const old = state.controlValues[key];
    const stops = choices(ctrl);
    if (ctrl.control_kind === "momentary") pulse(ctrl, false);
    else if (stops) {
      const index = stops.findIndex(item => item[0] === old);
      const next = (index + (e.ctrlKey ? stops.length-1 : 1)) % stops.length;
      activate(ctrl,stops[next][0],false);
    } else {
      const next = Math.round(old*10) + (e.ctrlKey ? -1 : 1);
      activate(ctrl,((next+11)%11)/10,false);
    }
  });
"""
CONTROLS = """
  const controlIndex = new Map(PAYLOAD.controls.map(c=>[c.control_id,c]));
  const panels = {
    Lamps:["indicator_lamp"], Switches:["toggle_2pos","toggle_3pos","momentary"],
    Knobs:["rotary"], Guards:["guard"], Levers:["axis_lever"]
  };
  const rows = new Map();
  const timers = new Map();
  const search = document.getElementById("part-search");
  const categories = document.querySelectorAll("[data-category]");
  let currentCategory = "All";

  function setCategory(category) {
    currentCategory = category;
    for (const b of categories) {
      const active = b.dataset.category === category;
      b.setAttribute("aria-pressed", String(active));
      b.classList.toggle("active",active);
    }
    const words = search.value.toLowerCase().trim().split(/[^a-z0-9]+/);
    let count = 0;
    for (const [key,row] of rows) {
      const ctrl = controlIndex.get(key);
      const haystack = key+" "+ctrl.control_kind+" "+row.dataset.label.toLowerCase();
      row.hidden = !(category==="All" || panels[category].includes(ctrl.control_kind))
          || !words.every(word => haystack.includes(word));
      if (!row.hidden) ++count;
    }
    document.getElementById("matches").textContent = count
      ? count+" of "+rows.size+" controls" : "No matches. Try a shorter search.";
  }
  search.addEventListener("input",()=>setCategory(currentCategory));
  categories.forEach(b=>b.addEventListener("click",()=>setCategory(b.dataset.category)));
  document.getElementById("clear-filter").onclick = () => {
    search.value = ""; setCategory("All"); search.focus();
  };

  function focusFor(key) {
    if (key.startsWith("gear_")) return "gear";
    if (key.startsWith("caution_")) return "lamps";
    if (key.startsWith("oxygen_")) return "air";
    if (key.startsWith("lighting_")) return "lights";
    if (/^(iff_|compass_|fuel_oxygen)/.test(key)) return "comm";
    if (/^(pitch_|yaw_|rudder_trim|anti_g)/.test(key)) return "trim";
    if (key==="chaff_flare_release_button" || key==="sight_cage_button") return "grip";
    if (key.startsWith("front_") || key==="nose_strut_sw" || key==="missile_uncage_switch") return "power";
    // The palm and its child controls share this inspection angle.
    if (key.startsWith("radar_") || /^(ale40_|flare_jettison_)/.test(key)) return "radar";
    if (/^(engine_start|fuel_shutoff|landing_taxi|armt_light)/.test(key)) return "fuel";
    if (/^(cabin_|canopy_defog|engine_heat|pitot_)/.test(key)) return "cabin";
    if (/^(batt_|generator_|ext_fuel|fuel_|crossfeed|canopy_jettison)/.test(key)) return "upperR";
    if (/^(uhf_|tacan_)/.test(key)) return "radio";
    if (key==="rudder_pedal_adjust") return "stack";
    if (key==="flap_position_indicator") return "flaps";
    if (key==="flap_lever") return "gate";
    if (/^(master_arm_|alternate_gear|armt_|bombs_arm|external_stores|emer_all_jett|select_jett|missile_volume)/.test(key)) return "upperL";
    return "grip";
  }

  function choices(ctrl) {
    const key = ctrl.control_id;
    switch (ctrl.control_kind) {
      case "guard": return [[0,"CLOSED"],[1,"OPEN"]];
      case "indicator_lamp": return [[0,"OFF"],[1,"LIT"]];
      case "toggle_2pos":
        if (key==="oxygen_diluter_lever") return [[1,"100% OXY"],[0,"NORMAL OXY"]];
        if (key==="oxygen_supply_lever") return [[1,"ON"],[0,"OFF"]];
        if (key==="gear_handle") return [[0,"Down"],[1,"Up"]];
        if (key==="tacan_band_sw") return [[0,"Y"],[1,"X"]];
        if (key==="nose_strut_sw") return [[0,"Retract"],[1,"Extend"]];
        return [[0,"Off"],[1,"On"]];
      case "toggle_3pos": {
        const labels = key==="flap_thumb_switch" ? ["AUTO","FXD","UP"] :
          key==="oxygen_emergency_lever" ? ["EMERGENCY","NORMAL","TEST MASK"] :
          key==="master_arm_sw" ? ["GUNS MSL","OFF","CAMR ONLY"] :
          key==="armt_interval_sw" ? [".06",".10",".14"] :
          key==="bombs_arm_sw" ? ["NOSE","SAFE","TAIL"] :
          key==="select_jett_sw" ? ["SEL POS","OFF","ALL PYL"] :
          key==="cabin_press_ram_dump_sw" ? ["Ram dump","Normal","Defog"] :
          key==="cabin_temp_sw" ? ["Auto","Center","Man"] :
          key==="flap_lever" ? ["Full","Thumb","Emer up"] : ["1","Center","3"];
        return labels.map((label,index)=>[index,label]);
      }
      case "axis_lever":
        if (key==="radar_tdc_slew_az") return [[0,"Left"],[.5,"Center"],[1,"Right"]];
        if (key==="radar_tdc_slew_cap") return [[0,"Aft"],[.5,"Center"],[1,"Fwd"]];
        return null;
      case "rotary":
        if (key==="uhf_function_knob") return [[0,"OFF"],[.33,"MAIN"],[.67,"BOTH"],[1,"ADF"]];
        if (key==="uhf_freq_mode_knob") return [[0,"Manual"],[.5,"Preset"],[1,"Guard"]];
        if (key==="tacan_mode_knob") return [[0,"OFF"],[.33,"REC"],[.67,"T/R"],[1,"A/A"]];
        if (key==="radar_range_knob") return [[0,"5"],[.3333,"10"],[.6667,"20"],[1,"40"]];
        if (key==="radar_mode_knob") return [[0,"OFF"],[.3333,"STBY"],[.6667,"OPER"],[1,"TEST"]];
        if (key==="ale40_chaff_knob") return [[0,"OFF"],[.3333,"SGL"],[.6667,"PRGM"],[1,"MULT"]];
        if (key==="ale40_flare_knob") return [[0,"OFF"],[.5,"SGL"],[1,"PRGM"]];
        if (key==="external_stores_knob") return [[0,"RIPL"],[.3333,"BOMB"],[.6667,"SAFE"],[1,"RKT"]];
        if (key==="flap_position_indicator") return [[0,"UP"],[.25,"FXD"],[.5,"AUTO"],[.75,"FULL"],[1,"///"]];
        if (ctrl.detents.split(",").length>2)
          return ctrl.detents.split(",").map((v,i)=>[Number(v),String(i)]);
    }
    return null;
  }
  function initial(ctrl) {
    if (ctrl.control_kind==="toggle_3pos") return 1;
    if (ctrl.control_id==="uhf_function_knob") return .33;
    if (ctrl.control_kind==="axis_lever" || ctrl.control_kind==="rotary") {
      const list = choices(ctrl);
      return list ? list[Math.floor(list.length/2)][0] : .5;
    }
    return 0;
  }

  function syncRow(ctrl) {
    const key = ctrl.control_id, row = rows.get(key), val = state.controlValues[key];
    const slider = row.querySelector("input");
    if (slider) {
      const list = choices(ctrl);
      slider.value = list ? list.findIndex(item => item[0]===val) : Math.round(val*100);
      row.querySelector("output").textContent = list
        ? "Stop "+(Number(slider.value)+1)+" of "+list.length
        : slider.value+"%"+(ctrl.detents==="0.78" ? " · Detent at 78%" : "");
    }
    for (const b of row.querySelectorAll("button[data-val]")) {
      const active = val===Number(b.dataset.val);
      b.classList.toggle("active",active);
      b.setAttribute("aria-pressed",String(active));
    }
  }

  // The end and front faces are hidden from the standard grip view.
  // Keep both slew axes in the same close-up when combining their poses.
  const slew = {target:[-.383,-.471,-.232], yaw:.12, pitch:1.48, distance:.090};
  const details = {
    missile_uncage_switch:{yaw:-1.29, pitch:.23, distance:.107},
    sight_cage_button:{yaw:2.52, pitch:.19, distance:.097},
    radar_tdc_slew_az:slew, radar_tdc_slew_cap:slew
  };
  function activate(ctrl,val,focus=true) {
    const key = ctrl.control_id, view = focusFor(key);
    const detail = details[key] || null;
    if (focus && (view!==state.camPreset || state.detail!==detail) &&
        !(view==="gear" && state.camPreset==="groove")) {
      applyCameraPreset(view);
      if (detail) {
        state.detail = detail;
        const node = activeScene().nodes.find(n=>n.extras?.ocs_control_id===key);
        state.target = detail.target ? [...detail.target] : Array.from(node.worldMat.slice(12,15));
        state.orbitYaw = detail.yaw;
        state.orbitPitch = detail.pitch;
        state.orbitDist = detail.distance;
      }
    }
    rows.get(state.selectedControlId)?.classList.remove("selected");
    state.selectedControlId = key;
    rows.get(key).classList.add("selected");
    state.controlValues[key]=val;
    syncRow(ctrl);
    updateSceneWorldMatrices(activeScene());
    document.getElementById("hud-active-ctrl").textContent = key+" · "+val.toFixed(2);
    state.dirty=true;
  }
  function release(ctrl) {
    const key=ctrl.control_id;
    clearTimeout(timers.get(key));
    timers.delete(key);
    state.controlValues[key]=0;
    syncRow(ctrl);
    updateSceneWorldMatrices(activeScene());
    if (key===state.selectedControlId) document.getElementById("hud-active-ctrl").textContent=key+" · released";
    state.dirty=true;
  }
  function pulse(ctrl,focus=true) {
    const key=ctrl.control_id;
    clearTimeout(timers.get(key));
    activate(ctrl,1,focus);
    timers.set(key,setTimeout(()=>release(ctrl),key==="caution_lamp_test_btn" ? 1400 : 450));
  }

  function renderControlsPanel() {
    const host=document.getElementById("controls-list");
    const first=["master_arm_guard","master_arm_sw","radar_tdc_slew_az","radar_tdc_slew_cap",
                 "radar_acq_btn","radar_elev_wheel",
                 "radar_range_knob","radar_mode_knob","flare_jettison_guard","flare_jettison_sw",
                 "caution_lamp_test_btn","cabin_press_guard","cabin_press_ram_dump_sw","fuel_shutoff_l_guard",
                 "fuel_shutoff_l_sw","fuel_shutoff_r_guard","fuel_shutoff_r_sw","canopy_jettison_handle",
                 "batt_master_sw","uhf_function_knob","front_throttle_l","front_throttle_r","gear_handle"];
    const rank=c=>first.includes(c.control_id) ? first.indexOf(c.control_id) : first.length;
    for (const ctrl of [...PAYLOAD.controls].sort((a,b)=>rank(a)-rank(b))) {
      const key=ctrl.control_id, kind=ctrl.control_kind;
      const label=key.replace(/^caution_lamp_(?!test)/,"").replace(/_/g," ").toUpperCase();
      state.controlValues[key]=initial(ctrl);
      const row=document.createElement("div");
      row.className="ctrl-row"; row.dataset.cid=key; row.dataset.label=label;
      rows.set(key,row);
      const title=document.createElement("button");
      title.type="button"; title.className="ctrl-id";
      title.textContent=label;
      title.title=key+" · Show in viewport";
      title.onclick=()=>activate(ctrl,state.controlValues[key]);
      row.appendChild(title);
      const meta=document.createElement("div");
      meta.className="ctrl-meta";
      meta.textContent=key+"  ·  "+(ctrl.range_deg ? Math.abs(ctrl.range_deg)+"°" : kind.replace(/_/g," "));
      row.appendChild(meta);
      const options=choices(ctrl);
      if (kind==="momentary" || options && options.length<=5) {
        const bar=document.createElement("div"); bar.className="ctrl-pills";
        for (const [value,caption] of options || [[1,"PRESS"]]) {
          const button=document.createElement("button");
          button.textContent=kind==="momentary" && key.endsWith("_handle") ? "PULL" : caption;
          button.type="button"; button.className="pill";
          button.dataset.val=String(value);
          if (kind==="momentary") {
            button.onpointerdown=e=>{
              button.setPointerCapture(e.pointerId);
              clearTimeout(timers.get(key)); activate(ctrl,1);
            };
            button.onpointerup=()=>pulse(ctrl,false);
            button.onpointercancel=()=>release(ctrl);
            button.onclick=e=>{ if (!e.detail) pulse(ctrl); };
          } else button.onclick=()=>activate(ctrl,value);
          bar.appendChild(button);
        }
        row.appendChild(bar);
      } else {
        const slider=document.createElement("input");
        slider.type="range"; slider.className="ctrl-slider"; slider.min=0;
        slider.max=options ? options.length-1 : 100; slider.step=1;
        slider.setAttribute("aria-label",key);
        slider.oninput=()=>activate(ctrl,options ? options[Number(slider.value)][0] : Number(slider.value)/100);
        row.appendChild(slider);
        row.appendChild(document.createElement("output"));
      }
      host.appendChild(row);
      syncRow(ctrl);
    }
    setCategory("All");
  }
  document.getElementById("btn-reset-controls").onclick=()=>{
    for (const timer of timers.values()) clearTimeout(timer);
    timers.clear();
    for (const [key,ctrl] of controlIndex) {
      state.controlValues[key]=initial(ctrl);
      rows.get(key).classList.remove("selected");
      syncRow(ctrl);
    }
    state.selectedControlId=null;
    document.getElementById("hud-active-ctrl").textContent="Controls reset";
    updateSceneWorldMatrices(activeScene());
    state.dirty=true;
  };

"""

STYLE = """
  #grp-camera {display:grid;width:100%;grid-template-columns:repeat(7,minmax(0,1fr));border:0;gap:4px;padding:0}
  #grp-camera .tool-label {display:none}
  .toolbar {padding:9px 12px;flex-wrap:wrap;gap:8px}
  .toolbar button.pill {padding:6px 4px;font-size:11px;white-space:nowrap}
  .ctrl-id {font-size:12px;cursor:pointer;background:none;border:0;padding:0;text-align:left}
  .ctrl-id:hover {color:var(--emerald-bright)}
  .ctrl-row {padding:10px 11px;scroll-margin-block:8px}
  .ctrl-row .ctrl-meta {margin:2px 0 7px;color:var(--text-1);font-size:10px}
  .ctrl-row.selected {border-color:var(--amber)}
  .ctrl-row .ctrl-pills {gap:4px}
  .ctrl-row button {flex:1}
  .ctrl-row output,#matches {font:11px var(--font-mono);color:var(--text-1)}
  #tab-controls.active {display:flex;flex-direction:column;overflow:hidden}
  #controls-list {overflow-y:auto;min-height:0;flex:1;padding-right:3px}
  .search-line {display:flex;gap:5px}
  #part-search {min-width:0;flex:1;color:var(--text-0);background:var(--bg-0);border:1px solid var(--border);
               border-radius:5px;padding:8px;font:12px var(--font-mono)}
  #part-search:focus {outline:1px solid var(--emerald)}
  #categories {display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin:8px 0}
  #matches {display:block;margin-bottom:8px}
  .viewport-help {opacity:.85}
  .viewport-hud {pointer-events:none}
  .compare-stage {min-height:0}
  #hdr-class {display:none}
  .compare-box {background:var(--bg-1)}
  @media(max-width:1180px) {
    #grp-camera {grid-template-columns:repeat(5,minmax(0,1fr))}
  }
  @media(max-width:960px) {
    #grp-camera {grid-template-columns:repeat(10,minmax(0,1fr))}
    .viewport-pane {min-height:54vh}
    .workspace {grid-template-rows:54vh minmax(0,1fr);overflow:auto}
    .inspector {min-height:300px}
    .toolbar button.pill {font-size:10px;padding:4px 2px}
  }
  @media(max-width:740px) {
    #grp-camera {grid-template-columns:repeat(5,minmax(0,1fr))}
    .toolbar {padding:5px}
  }
"""


def adapt(raw):
    # Reuse P-02's PBR corrections and style hoisting. Reseal both blocks
    # after substituting the subassembly's inspector and WebGL pick pass.
    html = base.adapt(raw)
    old_script = base.digest(html.split("<script>")[1].split("</script>")[0])
    old_style = base.digest(html.split("<style>")[1].split("</style>")[0])

    def change(old, new):
        nonlocal html
        if html.count(old) != 1:
            raise ValueError(f"Unexpected shared template near {old[:60]}")
        html = html.replace(old, new)

    def replace_section(start, end, new):
        first = html.index(start)
        change(html[first:html.index(end, first)], new)

    tabs = dict(hero="Assembly", left="Left rail", right="Right rail", upperL="Left panel",
                upperR="Right panel", radar="Radar/ALE", stack="Pedestal", radio="UHF", lamps="Caution",
                air="Oxygen", comm="IFF", fuel="Fuel", cabin="Cabin", lights="Lighting", trim="Trim",
                power="Throttles", grip="Grip", gate="Gate", gear="Gear", groove="Recess", flaps="Flaps")
    replace_section('<button type="button" class="pill" data-cam=', '</div>', "".join(
        f'<button type="button" class="pill" data-cam="{key}">{title}</button>'
        for key, title in tabs.items()))
    change(base.CAMERA, CAMERA)
    replace_section('          if (kind === "momentary") {', '        local = mat4FromTRS', MOTION)
    replace_section("  // Interactive ocs_control_id panel", "  // ---------- Browser vs UE5", CONTROLS+PICKING)
    categories = "".join(f'<button type="button" class="pill" data-category="{c}">{c}</button>'
                         for c in ("All", "Switches", "Knobs", "Guards", "Levers", "Lamps"))
    replace_section('<div class="card hint">', '<div id="controls-list">', f"""
        <div class="search-line">
          <input type="search" id="part-search" placeholder="Find a control or lamp" aria-label="Filter controls" />
          <button type="button" id="clear-filter" class="pill">Clear</button>
        </div>
        <div id="categories" role="group" aria-label="Control category">{categories}</div>
        <output id="matches" aria-live="polite"></output>
        """)
    replace_section('<div class="viewport-help">','</div>',
                    '<div class="viewport-help">Click a part to preview · Drag to orbit · Shift-drag to pan · Scroll to zoom')
    change('  function drawFrame() {','  function drawFrame(picking = false) {')
    change('  uniform vec3 u_cam_pos;', '''  uniform vec3 u_crop_min;
  uniform vec3 u_crop_max;
  uniform int u_pick;
  uniform vec3 u_cam_pos;''')
    change('    if (u_shade_mode == 3) {', '''    if (any(lessThan(v_world_pos,u_crop_min)) ||
        any(greaterThan(v_world_pos,u_crop_max))) discard;
    if (u_pick > 0) {
      out_color=vec4(float(u_pick)/255.0,0.0,1.0,1.0);
      return;
    }
    if (u_shade_mode == 3) {''')
    change("    gl.useProgram(pbrProg);", """    gl.useProgram(pbrProg);
    gl.uniform3fv(gl.getUniformLocation(pbrProg,"u_crop_min"),state.crop.slice(0,3));
    const cropMax = gl.getUniformLocation(pbrProg,"u_crop_max");
    const pickLocation = gl.getUniformLocation(pbrProg,"u_pick");""")
    change('        gl.uniformMatrix4fv(locModel, false, nd.worldMat);',
           '''        // A raised hood crosses the top of a vertical panel
        // and the aft edge of a rail. Keep the same limits for picking.
        const reach = nd.extras?.ocs_control_kind === "guard" ? .040 : 0;
        gl.uniform3f(cropMax,state.crop[3],state.crop[4]+reach,state.crop[5]+reach);
        gl.uniform1i(pickLocation,picking ? nd.index+1 : 0);
        gl.uniformMatrix4fv(locModel, false, nd.worldMat);''')
    change('        emissive: m.emissiveFactor || [0, 0, 0],',
           '''        lensRGB: m.extras?.ocs_lens_rgb,
        emissive: m.emissiveFactor || [0, 0, 0],''')
    change('&& state.controlValues[cid] > 0.5;', '''&&
          (state.controlValues[cid] > .5 ||
           (cid.startsWith("caution_lamp_") && state.controlValues.caution_lamp_test_btn > .5));''')
    replace_section("          const emis = !isLampLit ?", "          gl.uniform3fv(locEmis", """
          const emis = !isLampLit ? m.emissive :
            m.lensRGB ? m.lensRGB :
            m.name === "Ruby lamp" ? [5,.015,.005] :
            m.name.endsWith("_LensMat") ? [.09,2.45,.54] : m.emissive;
""")
    # The light passes through the engraved lens, leaving its surround dark.
    change("vec3 emis = u_emissive;", """vec3 emis = u_emissive;
    if (u_has_base_tex > 0.5) emis *= .10 + 2.5 * smoothstep(.17,.48,baseSample.r);""")
    change("sunCol: [1.35, 1.30, 1.20]", "sunCol: [2.95, 2.78, 2.48]")
    change("sunDir: [0.88, 0.24, -0.42]", "sunDir: [0.68, 0.69, 0.13]")
    change("sunCol: [1.65, 1.38, 1.05]", "sunCol: [3.15, 2.62, 2.1]")
    change("vec3 col = direct + amb + envSpec", "vec3 col = direct + amb * 0.76 + envSpec * ao * 0.73")
    change("  drawFrame();\n  requestAnimationFrame(loop);",
           "  updateSceneWorldMatrices(activeScene());\n  drawFrame();\n  requestAnimationFrame(loop);")
    change("UE5 comparison is scheduled for P-03.", "P-09 covers the browser preview. No UE5 capture was recorded.")
    change("Pending UE5 Capture (P-03+)", "Outside P-09")
    change("Browser WebGL2 vs UE5 Interchange", "Browser capture")
    change(">Web vs UE5<", ">Capture<")
    change("</style>", STYLE+"</style>")
    html = re.sub(r"[ \t]+$", "", html, flags=re.MULTILINE)
    change(old_script, base.digest(html.split("<script>")[1].split("</script>")[0]))
    change(old_style, base.digest(html.split("<style>")[1].split("</style>")[0]))
    assert not re.search(r"<select\b|(?:href|src)=[\"']https?:|unsafe-inline", html, re.I)
    assert len(html.encode()) <= 20_000_000
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser-shot", type=Path)
    args = parser.parse_args()
    path = HERE / "review_packet.html"
    # Publish only the fully sealed viewer, even if template adaptation fails.
    scratch = HERE / "_renders"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as work:
        raw = Path(work) / "raw.html"
        cmd = [sys.executable, str(base.BUILDER), "--manifest", str(HERE / "asset_manifest.toml"), "--out", str(raw)]
        if args.browser_shot:
            cmd += ["--browser-shot", str(args.browser_shot.resolve(strict=True))]
        subprocess.run(cmd, check=True)
        sealed = Path(work) / path.name
        sealed.write_text(adapt(raw.read_text(encoding="utf8")), encoding="utf8", newline="\n")
        sealed.replace(path)
    print(f"Sealed P-09 packet, {path.stat().st_size:,} bytes")
