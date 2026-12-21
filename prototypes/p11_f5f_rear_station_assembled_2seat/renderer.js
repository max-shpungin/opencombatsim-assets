/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Cockpit-specific extensions to the shared offline review shell. All position
// and culling calculations use the current glTF world frame in metres.
const GLASS = {w:.146,h:.110,k:Math.tan(40*Math.PI/180)};
const fields = new Map();
// A finish is an optical interface or a class of surface relief. Preserve
// each original glTF material, texture and factor, including lamp addresses.
function finish(name){
  if(/SATIN_BLACK_PHENOLIC|MOLDED_PHENOLIC|Ivory tip|Satin red cap/.test(name))return 1;
  if(/rubber/i.test(name))return 2;
  if(/CADMIUM|nickel|Knurled/i.test(name))return 3;
  if(/^FS_|Palm casting/.test(name))return 4;
  if(/anodized|oxide steel|parkerized|graphite/i.test(name))return 5;
  if(name.includes("WRINKLE"))return 6;
  if(name.includes("crystal"))return 7;
  if(name==="Blown acrylic")return 8;
  if(name==="Laminated glass edge")return 9;
  if(name==="OCS_HUD")return 10;
  if(name==="Silvered mirror")return 11;
  if(name==="Smoked sapphire")return 12;
  if(name.includes("AOA dome")||name==="Amber acrylic")return 13;
  if(name.includes("Improved seat"))return 14;
  if(name.includes("MS25451"))return 15;
  if(name.includes("Gull gray"))return 16;
  if(name.includes("Quadrant"))return 17;
  if(name==="F-2 hardware")return 18;
  if(name==="KB-26A optical cell")return 19;
  return 0;
}
function uniform(name) {
  if (!fields.has(name)) fields.set(name,gl.getUniformLocation(pbrProg,name));
  return fields.get(name);
}

function sightCanvas(marked,focus) {
  // Transparent, straight-alpha RGBA8. Texture top is V=0 in the exported GLB.
  const c=document.createElement("canvas");
  c.width=584; c.height=440;
  const ctx=c.getContext("2d");
  ctx.translate(292,220);
  ctx.strokeStyle=ctx.fillStyle="#69ffab";
  ctx.lineWidth=marked?7:5;
  ctx.lineCap="round";
  function line(x,y,a,b) {
    ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(a,b); ctx.stroke();
  }
  if(marked) {
    ctx.beginPath();ctx.arc(0,0,35,0,2*Math.PI);ctx.stroke();
    line(-12,0,12,0);line(0,-12,0,12);
    ctx.font="bold 57px monospace"; ctx.textAlign="center";ctx.textBaseline="middle";
    ctx.fillText("L",-161,0); ctx.fillText("R",161,0);
    ctx.fillText("7",0,140);
    line(0,-154,0,-85);line(-19,-135,0,-154);line(0,-154,19,-135);
    line(-217,-125,-217,-77);line(-217,-125,-170,-125);
    ctx.beginPath();ctx.arc(209,113,14,0,Math.PI*2);ctx.fill();
  } else {
    // Static visual sample, T.O. 1F-5E-34-1-1 Fig 1-19. The two
    // angular diameters are independent of the canvas resolution.
    // Construct the two circles perpendicular to the line of sight and
    // intersect each ray with the tilted combiner at the design eye.
    const plane=focus[2]-GLASS.k*focus[1];
    const range=Math.hypot(...focus);
    const up=focus[1]/range,forward=-focus[2]/range;
    function arc(mils) {
      const slope=Math.tan(.0005*mils);
      ctx.beginPath();
      for(let j=0;j<192;j++){
        const phi=j*Math.PI/96,h=slope*Math.sin(phi);
        const x=slope*Math.cos(phi),y=up+forward*h,z=-forward+up*h;
        const d=plane/(z-GLASS.k*y);
        const u=(d*x-focus[0])*c.width/GLASS.w;
        const v=(focus[1]-d*y)*c.height/GLASS.h;
        if(j)ctx.lineTo(u,v);else ctx.moveTo(u,v);
      }
      ctx.closePath();
    }
    ctx.lineWidth=3.2; // fitted stroke only
    arc(50);ctx.stroke();
    arc(2);ctx.fill();
  }
  return c;
}
function makeDisplayTexture(gl,name) {
  if(name!=="OCS_HUD") throw Error("Unexpected viewport "+name);
  const texture=gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D,texture);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
  let current,custom;
  // The same interface also accepts an externally supplied RGBA8 buffer.
  function upload(source,width,height) {
    gl.bindTexture(gl.TEXTURE_2D,texture);
    if(source instanceof Uint8Array) {
      if(source.byteLength!==width*height*4) throw Error("Sight RGBA8 length");
      custom=[source.slice(),width,height];
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,width,height,0,gl.RGBA,gl.UNSIGNED_BYTE,source);
    } else {
      custom=null;
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,gl.RGBA,gl.UNSIGNED_BYTE,source);
    }
    gl.generateMipmap(gl.TEXTURE_2D);
  }
  return {texture,upload,backup:()=>custom,update(marked,focus) {
    if(current!==marked) {upload(sightCanvas(marked,focus));current=marked;}
  }};
}

function buildStreams(doc,bin,materials,closed) {
  const buffers=new Map(), states=new Map(), shapes=new Map();
  const memory={attributeBytes:0,indexBytes:0,wireBytes:0,instanceBytes:0,rgbaMipBytes:0};
  const closedKeys=new Set(closed.map(pair=>pair.join("/")));
  for(const image of doc.images) {
    const v=doc.bufferViews[image.bufferView];
    const png=new DataView(bin.buffer,bin.byteOffset+(v.byteOffset||0),v.byteLength);
    if(png.getUint32(0)!==0x89504e47) throw Error("Expected embedded PNG");
    let w=png.getUint32(16),h=png.getUint32(20);
    for(;;) {
      memory.rgbaMipBytes+=4*w*h;
      if(w===1&&h===1)break;
      w=Math.max(1,w>>1);h=Math.max(1,h>>1);
    }
  }
  function array(i) {
    const acc=doc.accessors[i],v=doc.bufferViews[acc.bufferView];
    const Type=({5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array})[acc.componentType];
    const count=TYPE_COUNTS[acc.type];
    if(!Type || (v.byteStride && v.byteStride!==count*Type.BYTES_PER_ELEMENT)) throw Error("Unexpected accessor");
    return new Type(bin.buffer,bin.byteOffset+(v.byteOffset||0)+(acc.byteOffset||0),acc.count*count);
  }
  function buffer(i,target) {
    if(!buffers.has(i)) {
      const data=array(i), b=gl.createBuffer();
      gl.bindBuffer(target,b);
      gl.bufferData(target,data,gl.STATIC_DRAW);
      memory[target===gl.ARRAY_BUFFER?"attributeBytes":"indexBytes"]+=data.byteLength;
      buffers.set(i,{b,type:doc.accessors[i].componentType,
                     indices:target===gl.ELEMENT_ARRAY_BUFFER?data:null});
    }
    return buffers.get(i);
  }
  function material(i) {
    const m=materials[i], source=doc.materials[i], p=source.pbrMetallicRoughness;
    // Lens name and emission remain on the individual control. Only the
    // other, immutable uniforms and texture bindings are shared.
    m.finish=finish(m.name);
    const key=JSON.stringify([m.finish,m.baseColor,m.metallic,m.roughness,!!m.alphaBlend,
          p.baseColorTexture?.index,source.normalTexture?.index,p.metallicRoughnessTexture?.index,!!m.dispTex]);
    if(!states.has(key))states.set(key,states.size);
    return states.get(key);
  }
  const meshes=doc.meshes.map((mesh,mi)=>mesh.primitives.map((p,pi)=>{
    const a=p.attributes,m=materials[p.material];
    const textured=m.baseTex||m.normTex||m.ormTex||m.dispTex;
    const attrs=[a.POSITION,a.NORMAL,textured?a.TEXCOORD_0:null,m.normTex?a.TANGENT:null];
    const key=[...attrs,p.indices].join(",");
    if(!shapes.has(key)) {
      const indices=buffer(p.indices,gl.ELEMENT_ARRAY_BUFFER);
      const verts=attrs.map(i=>i==null?null:buffer(i,gl.ARRAY_BUFFER));
      const {min:minP,max:maxP}=doc.accessors[a.POSITION];
      const half=maxP.map((x,i)=>(x-minP[i])/2),center=minP.map((x,i)=>x+half[i]);
      shapes.set(key,{shape:shapes.size,indices,verts,half,center,minP,maxP,
        triCount:indices.indices.length/3,hasTangent:!!verts[3],positions:a.POSITION});
    }
    return {...shapes.get(key),material:m,state:material(p.material),
            lensRGB:doc.materials[p.material].extras?.ocs_lens_rgb,
            lightGroup:doc.materials[p.material].extras?.ocs_light_group,
            passive:!!doc.materials[p.material].extras?.ocs_passive,
            closed:closedKeys.has(mi+"/"+pi),alpha:!!m.alphaBlend};
  }));
  return {meshes,array,memory,materials:materials.length,states:states.size,
          shapes:shapes.size,buffers:buffers.size};
}

function makeBatches(sc,streams) {
  if(!sc.panel)prepareInstruments(sc);
  const {array,memory}=streams;
  const groups=new Map(), blockers=[], indicators=[], selection=new Map();
  let count=0;
  for(const node of sc.nodes) {
    if(node.mesh<0)continue;
    const parts=sc.meshes[node.mesh];
    const e=node.owner.extras;
    const lamp=e.ocs_control_kind==="indicator_lamp";
    if(e.ocs_control_id) {
      // A parent pivot without its own mesh operates the closest attached
      // control surface. Do not highlight neighbouring parts of an assembly
      // once a mesh-bearing parent is reached.
      for(let pivot=node.owner;pivot;pivot=pivot.parent) {
        if(pivot!==node.owner&&pivot.mesh>=0)break;
        const id=pivot.extras.ocs_control_id;
        if(!id)continue;
        if(!selection.has(id))selection.set(id,new Set());
        selection.get(id).add(e.ocs_control_id);
      }
    }
    // Material extras identify the flow shutters and grouped legends. The
    // instrument pack also names individual lenses. Legacy gear telltales
    // are the only emitting subpart of their switch.
    const lens=e.ocs_lens_material?parts.filter(p=>p.material.name===e.ocs_lens_material):
      lamp?parts.filter(p=>p.lensRGB||parts.length===1||p.material.emissive.some(x=>x>0)):[];
    if(lens.length>1)throw Error("Ambiguous indicator "+node.name);
    if(e.ocs_reflector)for(const key of [e.ocs_reflector,e.ocs_diffuser]) {
      if(parts.filter(p=>p.material.name===key).length!==1)throw Error('Utility lens '+node.name);
    }
    for(const p of parts) {
      const m=p.material,control=e.ocs_control_id;
      const moving=!!control||!!node.instrument||node.name.includes("Needle_");
      // Blend each transparent part independently in camera-depth order.
      const key=p.alpha?"layer"+count:[p.state,p.shape,p.closed].join("/");
      if(!groups.has(key))groups.set(key,{p,entries:[]});
      const isLens=p===lens[0];
      const off=isLens?[0,0,0]:m.emissive;
      let on=off;
      if(isLens) {
        // Negative response encodes a change of shutter reflectance. This
        // physical white flag cannot emit light and its rim stays black.
        if(/oxygen_flow_indicator$/.test(control))on=p.lensRGB.map(v=>-v);
        else if(/gear_warning_lamp$/.test(control))on=[5.7,.053,.015];
        else {
          const color=p.lensRGB||(Math.max(...m.emissive)>0?m.emissive:m.baseColor.slice(0,3));
          const power=Math.max(...color);
          if(!(power>0))throw Error("Missing indicator hue "+control);
          on=color.map(v=>v*1.35/power);
        }
      }
      const tube=node.instrument?.tube;
      const etched=!!m.baseTex&&/engraved|legend|quadrant|instructor/i.test(m.name);
      const role=tube?(tube==="ALR"?1:2+node.station):
        m.finish===19?-12:
        m.finish===18&&node.name.startsWith("CockpitTub_")?-10:
        m.finish===16&&/^(Pilot|Instructor)_Panels$/.test(node.name)?-11:
        m.finish===11?(node.name==="PilotCanopy_Frame"?-7:-8):
        m.name==="Amber acrylic"&&/^(rear_)?gear_handle$/.test(control)?-13:
        !isLens?0:control.endsWith("gear_warning_lamp")?-4:
        m.name.startsWith("Gear lens")?-5:m.name.startsWith("Hook warning")?-6:
        /^iff_(reply|test)_lamp$/.test(control)?-14:
        /^(rear_)?tacan_test_lamp$/.test(control)?-15:
        /^(rear_)?fcr_lamp$/.test(control)?-16:
        m.baseTex?-1:-9;
      // A lighted chart on a setting knob does not make its metal shaft
      // or surround luminous. Untextured moving needles and bugs do carry
      // index paint. Restrict the latter to the actual instrument drives.
      const external=!!control&&!node.instrument||m.finish===18||p.passive||node.name==="Dial_CameraMotor";
      const paint=!external&&(m.baseTex||p.lightGroup||
        node.instrument&&/IVORY|WHITE|ORANGE_YELLOW|INSIGNIA_RED/.test(m.name));
      const group=role===-10||role===-11?"flood":
        paint?(node.lighting||node.parent?.instrument?.group||p.lightGroup||(etched?"console":null)):null;
      const entry={node,control,p,moving,on,off,isLens,role,group,id:count+1,selectable:!lamp||isLens,
                   bounds:new Float64Array(6)};
      if(e.ocs_reflector&&e.ocs_reflector===m.name)entry.beam='core';
      if(e.ocs_diffuser&&e.ocs_diffuser===m.name)entry.beam='rim';
      if(isLens)indicators.push(entry);
      groups.get(key).entries.push(entry);
      count++;
      if(m.dispTex) {
        sc.screen=m.dispTex;
        sc.focus=transformPoint(node.worldMat,[0,GLASS.h/2,.002+GLASS.k*GLASS.h/2]);
      }
      // Use real opaque, two-sided, rigid triangles only. They never belong
      // to an occlusion candidate, moving lid, screen, seat or mirror.
      if(!moving && !p.closed && !p.alpha && /^(CockpitTub_|Intercockpit_Bulkhead|Pilot_(Panels|Fittings)|Instructor_(Panels|Fittings))/.test(node.name)) {
        const xyz=array(p.positions),idx=p.indices.indices;
        const vertex=i=>transformPoint(node.worldMat,xyz.subarray(i*3,i*3+3));
        for(let j=0;j<idx.length;j+=3) {
          const a=vertex(idx[j]),b=vertex(idx[j+1]),c=vertex(idx[j+2]);
          const area=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))*.5;
          if(area>.012)blockers.push({a,b,c,area});
        }
      }
    }
  }
  const found=new Set(indicators.map(x=>x.control));
  if(found.size!==indicators.length)throw Error("Duplicate emitting lens");
  for(const id of sc.panel.indicators)if(!found.has(id))throw Error("Missing emitting lens "+id);
  for(const id of sc.panel.nodes.keys())if(!selection.has(id))throw Error("No control surface "+id);
  // A draw, twist or unlock may otherwise tint only the concealed rod.
  // Keep each original selection and also identify the part it operates.
  // Selecting a single lid or returning a handle never selects its parent.
  for(const [id,{extras:e}] of sc.panel.nodes) {
    if(e.ocs_unlock_mm)selection.get(e.ocs_coaxial).add(id);
    if(e.ocs_chute_stage>1) {
      const stem=(e.ocs_seat_id?'rear_':'')+'drag_chute_';
      selection.get(stem+'handle').add(id);
      if(e.ocs_chute_stage===3)selection.get(stem+'twist').add(id);
    }
  }
  for(const lid of hatchKeys)selection.get(pairedCover).add(lid);
  const rows=new Float32Array(count*20), instances=gl.createBuffer();
  memory.instanceBytes=rows.byteLength;
  gl.bindBuffer(gl.ARRAY_BUFFER,instances);
  gl.bufferData(gl.ARRAY_BUFFER,rows.byteLength,gl.DYNAMIC_DRAW);
  gl.vertexAttrib2f(2,0,0);
  gl.vertexAttrib4f(3,1,0,0,1);
  let first=0;
  for(const group of groups.values()) {
    group.first=first;
    first+=20*group.entries.length;
    group.vao=gl.createVertexArray();
    gl.bindVertexArray(group.vao);
    group.p.verts.forEach((attr,j)=>{
      if(attr) {
        gl.bindBuffer(gl.ARRAY_BUFFER,attr.b);
        gl.enableVertexAttribArray(j);
        gl.vertexAttribPointer(j,[3,3,2,4][j],gl.FLOAT,false,0,0);
      }
    });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,group.p.indices.b);
    gl.bindBuffer(gl.ARRAY_BUFFER,instances);
    for(let i=0;i<5;i++) {
      gl.enableVertexAttribArray(4+i);
      gl.vertexAttribPointer(4+i,4,gl.FLOAT,false,80,group.first*4+i*16);
      gl.vertexAttribDivisor(4+i,1);
    }
  }
  gl.bindVertexArray(null);
  const ordered=Array.from(groups.values()).sort((a,b)=>a.p.state-b.p.state);
  blockers.sort((a,b)=>b.area-a.area);
  return {read:array,ordered,rows,instances,blockers,indicators,selection,memory,shapes:streams.shapes,buffers:streams.buffers,
          materials:streams.materials,states:streams.states};
}

function worldBounds(entry) {
  const m=entry.node.worldMat,box=entry.bounds;
  if(entry.transform===m)return box;
  entry.transform=m;
  return boundsAt(entry,m,box);
}
function boundsAt(entry,m,box) {
  const c=entry.p.center,r=entry.p.half;
  for(let j=0;j<3;j++) {
    box[j]=m[12+j]+m[j]*c[0]+m[4+j]*c[1]+m[8+j]*c[2];
    box[3+j]=Math.abs(m[j])*r[0]+Math.abs(m[4+j])*r[1]+Math.abs(m[8+j])*r[2];
  }
  return box;
}
const delta=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
function plane(normal,d) {
  const [x,y,z]=normal;
  return [x,y,z,d,Math.abs(x),Math.abs(y),Math.abs(z),.0005*Math.hypot(x,y,z)];
}
function distance(p,b,sign) {
  return p[0]*b[0]+p[1]*b[1]+p[2]*b[2]+p[3]+sign*(p[4]*b[3]+p[5]*b[4]+p[6]*b[5]+p[7]);
}
function frustum(view,proj) {
  const m=mat4Mul(proj,view),planes=[];
  for(let i=0;i<3;i++)for(const s of [-1,1]) {
    planes.push(plane([m[3]+s*m[i],m[7]+s*m[i+4],m[11]+s*m[i+8]],m[15]+s*m[i+12]));
  }
  return planes;
}
function shadowVolumes(blockers,eye,near) {
  const volumes=[];
  for(const {a,b,c} of blockers) {
    // A clipped triangle cannot guarantee coverage. Test all three
    // vertices against the active eye's near plane, including a guard.
    if(dot(near,a)+near[3]<.003||dot(near,b)+near[3]<.003||dot(near,c)+near[3]<.003)continue;
    const A=delta(a,eye),B=delta(b,eye),C=delta(c,eye);
    const n=cross(delta(b,a),delta(c,a));
    const side=Math.sign(dot(n,A));
    if(!side)continue;
    const boundary=(p,x)=>{
      const normal=p.map(v=>v*side);
      return plane(normal,-dot(normal,x));
    };
    volumes.push([boundary(n,a),boundary(cross(A,B),eye),
                  boundary(cross(B,C),eye),boundary(cross(C,A),eye)]);
  }
  return volumes;
}
function hidden(volumes,b) {
  // Strictly behind one opaque triangle and wholly inside its three side
  // planes. The whole current AABB, never its centre alone, must pass.
  for(const q of volumes) {
    if(distance(q[0],b,-1)>0 && distance(q[1],b,-1)>0 &&
       distance(q[2],b,-1)>0 && distance(q[3],b,-1)>0)return true;
  }
  return false;
}

function drawCockpit(sc,view,proj,eye,options={}) {
  const b=sc.batches, stats={source:sc.primCount,frustum:0,occluded:0,visible:0,closed:0,
      calls:0,instances:0,triangles:0,changes:0,blended:0,wire:0,index8:0,index16:0};
  const depth=options.depth,mirror=!!options.clip;
  const wire=!depth&&!mirror&&state.shadeMode==="wire",full=options.reference;
  const planes=frustum(view,proj);
  const volumes=full||wire||mirror||depth||options.occlusion===false?[]:shadowVolumes(b.blockers,eye,planes[5]);
  const opaque=[],blend=[];
  const levels=lightingLevels(sc);
  const selected=b.selection.get(state.selectedControlId);
  for(const g of b.ordered) {
    if((depth||options.identities===true||options.identities==="parts")&&g.p.alpha||mirror&&g.p.material.finish===11)continue;
    g.count=0;
    g.exterior=g.p.closed&&!wire;
    for(const item of g.entries) {
      const box=worldBounds(item);
      // Resolve sidedness before frustum tests so the full and optimized
      // submissions use identical coverage even in a shared instance group.
      if(!g.p.alpha && Math.abs(box[0]-eye[0])<=box[3]+.08 &&
          Math.abs(box[1]-eye[1])<=box[4]+.08 && Math.abs(box[2]-eye[2])<=box[5]+.08)g.exterior=false;
      if(!full&&options.frustum!==false) {
        if(planes.some(p=>distance(p,box,1)<0)){stats.frustum++;continue;}
        if(item.moving && hidden(volumes,box)){stats.occluded++;continue;}
      }
      const start=g.first+20*g.count++;
      b.rows.set(item.node.worldMat,start);
      // The model's affine bottom row is reconstructed in the shader. Keep
      // scroll and lighting per instance even for wheels sharing a chart.
      const lighting=levels[item.node.station];
      b.rows[start+3]=item.node.scroll||0;
      b.rows[start+7]=item.role;
      b.rows[start+11]=item.role>0?1000/item.node.instrument.radius:
        item.role===-12?fNumber():
        item.role===-13?lampLevel(sc,item.node.station?'rear_gear_warning_lamp':'gear_warning_lamp'):
        item.isLens||!item.group?0:(lighting[item.group]||0);
      if(item.beam) {
        const sample=utilitySample(item.node.station);
        b.rows[start+7]=sample.flood?-3:-2;
        b.rows[start+11]=1000/13.79;
        b.rows.set(sample.core,start+16);
      } else if(item.isLens) {
        const signal=lampLevel(sc,item.control);
        for(let j=0;j<3;j++)b.rows[start+16+j]=item.on[j]*signal;
      } else b.rows.set(item.off,start+16);
      b.rows[start+19]=options.identities?item.id:item.selectable && selected?.has(item.control) ? .08 : 0;
      if(g.p.alpha)g.depth=-(view[2]*box[0]+view[6]*box[1]+view[10]*box[2]+view[14]);
    }
    if(!g.count)continue;
    g.cull=!depth&&g.exterior&&(g.p.alpha||options.backfaces!==false);
    stats.visible+=g.count;
    if(g.cull)stats.closed+=g.count;
    (g.p.alpha?blend:opaque).push(g);
  }
  blend.sort((a,b)=>b.depth-a.depth);
  if(depth){
    gl.useProgram(studio.depthProg);
    gl.uniformMatrix4fv(studio.depthView,false,view);
    gl.uniformMatrix4fv(studio.depthProj,false,proj);
  }else{
  const mode=mirror?0:options.sight??state.sight??1;
  gl.activeTexture(gl.TEXTURE3);
  if(!mirror)sc.screen.update(mode===2||mode===3,sc.focus);
  gl.uniform1i(uniform("u_sight_mode"),mode);
  scopeSignals(sc);
  gl.uniform4f(uniform("u_glass"),...sc.focus,GLASS.k);
  gl.uniform2f(uniform("u_span"),GLASS.w,GLASS.h);
  gl.uniform1i(uniform("u_shade_mode"),!mirror&&state.shadeMode==="normal"?1:0);
  }
  gl.bindBuffer(gl.ARRAY_BUFFER,b.instances);
  gl.bufferSubData(gl.ARRAY_BUFFER,0,b.rows);
  let previous=-1,previousTangent=null,lastCull=false;
  const textures=[];
  gl.disable(gl.CULL_FACE);
  gl.cullFace(gl.BACK);
  function submit(g) {
    const p=g.p,m=p.material,idx=p.indices;
    if(!depth&&options.coverage)gl.uniform1i(uniform("u_shade_mode"),g.exterior?4:5);
    if(lastCull!==g.cull) {
      if(g.cull)gl.enable(gl.CULL_FACE);else gl.disable(gl.CULL_FACE);
      lastCull=g.cull;
    }
    if(!depth&&previous!==p.state) {
      stats.changes++;
      previous=p.state;
      gl.uniform4fv(uniform("u_base_color"),m.baseColor);
      gl.uniform1f(uniform("u_metallic"),m.metallic);
      gl.uniform1f(uniform("u_roughness"),m.roughness);
      gl.uniform1i(uniform("u_finish"),m.finish);
      gl.uniform1i(uniform("u_stencil"),Number(!!m.stencil));
      for(const [i,name,tex] of [[0,"base",m.baseTex],[1,"norm",m.normTex],[2,"orm",m.ormTex],[3,"disp",m.dispTex?.texture]]) {
        gl.uniform1f(uniform("u_has_"+name+"_tex"),tex?1:0);
        if(textures[i]!==tex||!Object.hasOwn(textures,i)) {
          gl.activeTexture(gl.TEXTURE0+i);
          gl.bindTexture(gl.TEXTURE_2D,tex||(i===1?FLAT_NORM_TEX:WHITE_TEX));
          textures[i]=tex;
        }
      }
    }
    if(!depth&&previousTangent!==p.hasTangent) {
      gl.uniform1f(uniform("u_has_tangent"),p.hasTangent?1:0);
      previousTangent=p.hasTangent;
    }
    gl.bindVertexArray(g.vao);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,idx.b);
    if(wire) {
      gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
      gl.uniform1i(uniform("u_shade_mode"),2);
    }
    function draw(mode,length) {
      if(full) {
        // The diagnostic path draws every primitive without instancing.
        // Backfaces are evaluated separately with a coverage mask.
        for(let k=4;k<9;k++)gl.disableVertexAttribArray(k);
        for(let i=0;i<g.count;i++) {
          for(let j=0;j<5;j++)gl.vertexAttrib4fv(4+j,b.rows.subarray(g.first+i*20+j*4,g.first+i*20+j*4+4));
          gl.drawElements(mode,length,idx.type,0);
          stats.calls++;
        }
        for(let k=4;k<9;k++)gl.enableVertexAttribArray(k);
      } else {
        gl.drawElementsInstanced(mode,length,idx.type,0,g.count);
        stats.calls++;
      }
    }
    draw(gl.TRIANGLES,idx.indices.length);
    if(g.count>1&&!full)stats.instances+=g.count;
    if(idx.type===gl.UNSIGNED_BYTE)stats.index8+=g.count;
    if(idx.type===gl.UNSIGNED_SHORT)stats.index16+=g.count;
    if(p.alpha)stats.blended+=g.count*p.triCount;
    stats.triangles+=g.count*p.triCount;
    if(wire) {
      gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.uniform1i(uniform("u_shade_mode"),3);
      if(!idx.wire) {
        idx.wire=gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,idx.wire);
        const lines=buildWireIndices(idx.indices);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,lines,gl.STATIC_DRAW);
        b.memory.wireBytes+=lines.byteLength;
      } else gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,idx.wire);
      draw(gl.LINES,idx.indices.length*2);
      stats.wire++;
    }
  }
  gl.disable(gl.BLEND);gl.depthMask(true);
  for(const g of opaque)submit(g);
  // Both the main view and the mirror atlas start opaque. Transmit
  // the destination colour through the glass, keeping its coverage
  // exactly one even on hardware that rounds each half-float blend.
  gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.ONE,gl.ONE_MINUS_SRC_ALPHA,gl.ZERO,gl.ONE);gl.depthMask(false);
  if(!options.coverage)for(const g of blend)submit(g);
  gl.depthMask(true);gl.disable(gl.CULL_FACE);
  if(!depth&&!mirror){
    b.currentView={view,proj,eye};
    sc.stats=stats;
  }
  return stats;
}

// On pointer release only. Reuse the existing accessor storage and each
// instance's world bounds. Opaque furniture stops a pick before a concealed
// switch. The HUD and unbound glass transmit the ray.
function pickCockpitPart(sc,x,y) {
  const b=sc.batches;
  if(!b.currentView)return null;
  const {view,proj,eye}=b.currentView;
  const rect=canvas.getBoundingClientRect();
  const u=(2*(x-rect.left)/rect.width-1)/proj[0];
  const v=(1-2*(y-rect.top)/rect.height)/proj[5];
  const ray=[0,4,8].map(i=>u*view[i]+v*view[i+1]-view[i+2]);
  const near=proj[14]/(proj[10]-1);
  let closest=200.,winner=null;
  function boxHit(box){
    let l=near,r=closest;
    for(let i=0;i<3;i++){
      const d=box[i]-eye[i],h=box[3+i]+1e-6;
      if(Math.abs(ray[i])<1.e-12){if(Math.abs(d)>h)return false;continue}
      const a=(d-h)/ray[i],c=(d+h)/ray[i];
      l=Math.max(l,Math.min(a,c));r=Math.min(r,Math.max(a,c));
      if(l>r)return false;
    }
    return true;
  }
  for(const group of b.ordered)for(const item of group.entries){
    const {node,p,control}=item;
    if((p.alpha&&!control)||!boxHit(worldBounds(item)))continue;
    // Scale is baked into every part. Convert the world ray by the
    // transpose of the current rigid transform, including moved children.
    const m=node.worldMat;
    const local=q=>[0,4,8].map(i=>m[i]*q[0]+m[i+1]*q[1]+m[i+2]*q[2]);
    const [ox,oy,oz]=local([eye[0]-m[12],eye[1]-m[13],eye[2]-m[14]]);
    const [dx,dy,dz]=local(ray);
    const a=b.read(p.positions),idx=p.indices.indices;
    for(let j=0;j<idx.length;j+=3){
      const i=idx[j]*3,s=idx[j+1]*3,t=idx[j+2]*3;
      const ex=a[s]-a[i],ey=a[s+1]-a[i+1],ez=a[s+2]-a[i+2];
      const fx=a[t]-a[i],fy=a[t+1]-a[i+1],fz=a[t+2]-a[i+2];
      const px=dy*fz-dz*fy,py=dz*fx-dx*fz,pz=dx*fy-dy*fx;
      const det=ex*px+ey*py+ez*pz;
      if(Math.abs(det)<1e-15)continue;
      const sx=ox-a[i],sy=oy-a[i+1],sz=oz-a[i+2];
      const alpha=(sx*px+sy*py+sz*pz)/det;
      if(alpha<0||alpha>1)continue;
      const qx=sy*ez-sz*ey,qy=sz*ex-sx*ez,qz=sx*ey-sy*ex;
      const beta=(dx*qx+dy*qy+dz*qz)/det;
      if(beta<0||alpha+beta>1)continue;
      const depth=(fx*qx+fy*qy+fz*qz)/det;
      if(depth>near&&depth<closest){closest=depth;winner=control||null}
    }
  }
  return winner;
}
