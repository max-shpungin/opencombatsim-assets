/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
import {DualFrustumCockpitCompositor, makeCockpitViewMat4} from "../browser_harness/dual_frustum_cockpit_pass.js";

// The geometry is authored in metres in runway-local axes. The ETAR_08 dimensions
// come from the project's fulda_gap TheaterManifest. All scenery is synthetic.
const radians = Math.PI / 180;
const shared = `#version 300 es
precision highp float;
uniform mat4 view, proj;
`;
const surface = shared + `
out vec4 pixel;
float hash(vec2 p) {
  vec3 q = fract(p.xyx * vec3(.1031,.1030,.0973));
  q += dot(q, q.yzx + 33.33);
  return fract((q.x+q.y)*q.z);
}
float noise(vec2 p) {
  vec2 q = floor(p), f = fract(p);
  f = f*f*(3.-2.*f);
  return mix(mix(hash(q),hash(q+vec2(1,0)),f.x),
             mix(hash(q+vec2(0,1)),hash(q+1.),f.x),f.y);
}
float fbm(vec2 p) {
  float s = 0.;
  for(int i=0; i<5; i++) {
    s += noise(p)*exp2(-float(i+1));
    p = mat2(1.62,1.21,-1.21,1.62)*p + 9.;
  }
  return s;
}
const vec3 mist = vec3(.82,.853,.848);
`;
const skyVS = shared + `
out vec3 ray;
void main() {
  vec2 p = vec2(gl_VertexID == 1 ? 3. : -1., gl_VertexID == 2 ? 3. : -1.);
  gl_Position = vec4(p,0.,1.);
  ray = vec3(p.x/proj[0][0],p.y/proj[1][1],-1.) * mat3(view);
}`;
const skyFS = surface + `
in vec3 ray;
void main() {
  vec3 dir = normalize(ray);
  float h = dir.y;
  float sun = max(dot(dir,normalize(vec3(-.72,.41,-1.))),0.);
  vec3 col = mix(mist,vec3(.18,.43,.68),pow(clamp(h*1.56,0.,1.),.62));
  vec2 p = dir.xz / max(.055,h+.035);
  float vapor = fbm(p*vec2(.54,.76)+9.);
  float cloud = smoothstep(.46,.69,vapor) * smoothstep(.01,.14,h);
  col = mix(col,mix(vec3(.78,.813,.85),vec3(1.,.978,.92),
            smoothstep(.52,.73,vapor+dir.y*.2)),cloud*.86);
  col += vec3(1.,.81,.49)*(.14*pow(sun,11.)+.23*pow(sun,260.));
  // Successive mist-softened ridge lines remain fixed when the head turns.
  if(h<.16) {
    float az = atan(dir.x,-dir.z);
    for(int i=0;i<4;++i) {
      float layer=float(i);
      float hills=fbm(vec2(az*(5.+layer*2.),layer*14.2));
      float crest=.012 + (.154-.024*layer)*hills - layer*.011;
      vec3 forest=mix(vec3(.595,.68,.722),vec3(.245,.35,.31),layer*.30);
      forest += .047*noise(vec2(az*74.,h*100.));
      col=mix(col, forest, 1.-smoothstep(crest-.001,crest+.001,h));
    }
  }
  pixel = vec4(col + .006*(hash(gl_FragCoord.xy)-.5),1);
}`;

const groundVS = shared + `
out vec3 ground;
void main() {
  ground=vec3((gl_VertexID & 1)==0 ? -20000. : 20000.,0.,
              gl_VertexID<2 ? 800. : -20000.);
  gl_Position=proj*view*vec4(ground,1);
}`;
const groundFS = surface + `
in vec3 ground;
uniform vec3 eye;
float band(float x, float halfWidth, float foot) {
  return 1.-smoothstep(halfWidth-foot,halfWidth+foot,abs(x));
}
float rect(vec2 p, vec2 center, vec2 radius, vec2 foot) {
  return band(p.x-center.x,radius.x,foot.x)*band(p.y-center.y,radius.y,foot.y);
}
float number08(vec2 p, vec2 foot) {
  // Fold about the centreline for the paired outlines. Only the 8 has a waist.
  vec2 q = vec2(abs(p.x)-3.7,p.y-53.);
  float outer = rect(q,vec2(0),vec2(2.85,9.),foot);
  float hole = rect(q,vec2(0),vec2(1.41,6.8),foot);
  if (p.x>0.) hole *= 1.-band(q.y,1.1,foot.y);
  return outer*(1.-hole);
}
void main() {
  vec2 p = vec2(ground.x,-ground.z);
  vec2 foot = max(vec2(.0001),.57*fwidth(p));
  float d = length(ground-eye), x = abs(p.x), z = p.y;
  float grain = hash(gl_FragCoord.xy)-.5;
  float turf = fbm(p*vec2(.056,.014));
  vec3 col = mix(vec3(.255,.331,.165),vec3(.786,.728,.432),turf);
  col += .028*sin(p.x*.73) + .065*grain + .09*(noise(p*vec2(.8,1.64))-.5);
  col *= .81+.26*smoothstep(-60.,60.,-p.x+z*.3);
  if(x>110.) col *= .88+.15*noise(floor(p/vec2(74,96)));
  col *= 1.-.42*smoothstep(143.,196.,x+noise(p*.25)*25.);
  // Paint and pavement occupy the same fragment. No floating decal quads.
  float apron=band(x-121.,10.,foot.x)*step(92.,z);
  float turn=band(z-136.,9.,foot.y)*step(20.,p.x)*step(p.x,127.);
  col=mix(col,vec3(.316,.331,.326)+grain*.038,max(apron,turn));
  // Soft contact shadows on the field below the tower and hangars.
  float shadow = rect(p,vec2(-94.,216.),vec2(13.,12.),vec2(3.));
  float bay = mod(z+sign(p.x)*55.+57.5,115.)-57.5;
  shadow += step(125.,z)*step(z,1010.)*rect(vec2(x,bay),vec2(151.,-6.),vec2(29.,35.),vec2(3.));
  col *= 1.-.38*shadow;
  float strip = band(z-1507.5,1507.5,foot.y);
  float across = band(x,22.5,foot.x);
  float runoff = band(z-1507.5,1542.5,foot.y)*band(x,24.6,foot.x);
  float arrows = band(mod(z+.54*x+10.,14.)-7.,.74,foot.y+.54*foot.x)
               *step(x,20.)*step(z,-1.);
  vec3 shoulder = vec3(.292,.307,.312)+grain*.061+.045*noise(p*vec2(.72,.1));
  col = mix(col,mix(shoulder,vec3(.93,.68,.21),.86*arrows),runoff);
  float slabs = noise(floor(p/vec2(4.5,7.5)));
  float seams = band(mod(z+.019,7.5)-.019,.035,foot.y)*min(1.,.025/foot.y);
  float tire = exp(-.35*pow(abs(x-2.15),2.))*smoothstep(70.,240.,z)
             *(.42+.58*noise(p*vec2(4.,.038)));
  vec3 road = vec3(.268,.287,.307) + .037*(slabs-.5) + .056*grain
            + .044*(noise(p*vec2(.93,.084))-.5) - .07*seams - .138*tire;
  float bars = band(z-18.,13.,foot.y)*step(1.4,x)*step(x,20.5)
             *band(mod(x-1.4,3.2)-.91,.91,foot.x);
  float edges = band(x-21.7,.34,foot.x);
  float centre = band(x,.52,foot.x)*step(71.,z)
               *band(mod(z-71.,50.)-15.,15.,foot.y);
  float blocks = rect(vec2(x,z),vec2(10.,310.),vec2(3.,23.),foot);
  float touch = band(mod(z+11.,150.)-11.,11.,foot.y)
              *band(x-10.,1.15,foot.x)*step(100.,z)*step(z,860.);
  float paint = max(max(edges,centre),max(max(bars,number08(p,foot)),max(blocks,touch)));
  paint *= 1.-.48*tire-.045*noise(p*2.);
  road = mix(road,vec3(.974,.958,.888)+grain*.046,paint);
  col = mix(col,road,across*strip);
  float bulb = length(vec2(x-23.4,mod(z+30.,60.)-30.)/max(foot,vec2(.12)));
  col += vec3(1.,.87,.56)*strip*exp(-bulb*bulb*.27);
  pixel = vec4(mix(col,mist,1.-exp(-.00029*d)),1);
}`;
const meshVS = shared + `
layout(location=0) in vec3 position;
layout(location=1) in vec3 attribute1;
out vec3 world,attr;
void main() {
  attr=attribute1;
  world=position;
  gl_Position=proj*view*vec4(position,1.);
}`;
const fieldFS = surface + `
in vec3 world,attr;
uniform vec3 eye;
void main() {
  float fog = 1.-exp(-.00042*length(world-eye));
  pixel = vec4(mix(attr,mist,fog),1.);
}`;
const cockpitFS = surface + `
in vec3 world,attr;
uniform vec3 eye, albedo;
uniform float rough, metal;
void main() {
  vec3 N=normalize(attr), V=normalize(eye-world);
  vec3 L=normalize(vec3(-.72,.8,-.38));
  float ndl=max(0.,dot(N,L));
  float rim=pow(1.-clamp(dot(N,V),0.,1.),4.);
  float spec=pow(max(0.,dot(N,normalize(V+L))),mix(140.,10.,rough));
  float shade=.42+.58*smoothstep(-.32,-.125,world.y-eye.y);
  vec3 light=vec3(.31,.39,.46)*(.87+.48*N.y)+vec3(1.,.87,.65)*ndl*1.23;
  vec3 c=albedo*light*shade + vec3(.76,.84,.91)*rim*(.019+.10*metal)
        + vec3(1.,.9,.72)*spec*(.06+.41*metal)*(1.-rough);
  c = pow(max(c,vec3(0)),vec3(.45455));
  c += (hash(gl_FragCoord.xy)-.5)*.019;
  pixel=vec4(c,1);
}`;

// Seeded, low-poly windbreaks, hangars and a control tower give the pilot
// motion and scale references independent of the markings.
function airfield() {
  const vertices = [];
  let seed = 808;
  const random = () => ((seed = (1664525*seed+1013904223) >>> 0) / 4294967296);
  function tri(a,b,c,color,light) {
    const tint = color.map(v => v*light);
    for (const p of [a,b,c]) vertices.push(...p,...tint);
  }
  function block(x,y,z,w,h,d,col,roof=0) {
    const base=[[x-w,y,z+d],[x+w,y,z+d],[x+w,y,z-d],[x-w,y,z-d]];
    const top=base.map(([a,b,c])=>[a,b+h,c]);
    for (let i=0;i<4;i++) {
      const j=(i+1)%4, lum=[.78,.6,.67,1.08][i];
      tri(base[i],base[j],top[i],col,lum);
      tri(base[j],top[j],top[i],col,lum);
      if (roof) {
        const ridge=[x,y+h+roof,top[i][2]];
        if(i%2===0) tri(top[i],top[j],ridge,col,.83);
        else {
          const end=[x,y+h+roof,top[j][2]];
          tri(top[i],top[j],ridge,col,1.3);
          tri(top[j],end,ridge,col,1.3);
        }
      }
    }
    if(!roof) {
      tri(top[0],top[1],top[2],col,1.2);
      tri(top[0],top[2],top[3],col,1.2);
    }
  }
  for(let i=0;i<1450;i++) {
    const x=(random()<.5 ? -1 : 1)*(175+random()*480);
    const z=120-random()*2090, h=8+random()*17, radius=h*(.18+.17*random());
    const color=[.125+.13*random(),.21+.13*random(),.112+.07*random()];
    for(let j=0;j<6;j++) {
      const edge=a=>[x+radius*Math.cos(a),-.15,z+radius*Math.sin(a)];
      tri(edge((j+1)*Math.PI/3),edge(j*Math.PI/3),[x,h,z],color,.61+.42*random());
    }
  }
  for(const side of [-1,1]) {
    for(let i=0;i<7;i++) {
      const x=side*(144+random()*13), z=-230-i*115+side*55;
      block(x,0,z,22,10,31,[.59,.61,.6],5);
      block(x,0,z+31.2,18,8,.3,[.24,.29,.31]);
      block(x,8.4,z+31.1,19,.65,.23,[.24,.34,.38]);
      block(x-side*22,5,z,.23,2.6,27,[.24,.32,.33]);
      for (let j=-2;j<=2;j++) block(x+6*j,0,z+31.5,.17,8,.12,[.53,.58,.59]);
    }
  }
  block(-101,0,-223,5,22,5,[.72,.73,.68]);
  block(-101,22,-223,8,1.4,8,[.74,.75,.74]);
  block(-101,23.4,-223,7.1,4.7,7.1,[.089,.178,.22]);
  for(let i=-2;i<=2;i++) block(-101+3.25*i,23.4,-215.9,.15,4.7,.12,[.72,.76,.78]);
  for(let i=0;i<5;i++) block(-101,2+i*4,-218,3.8,1.6,.14,[.18,.26,.3]);
  block(-101,28.1,-223,8,1,8,[.77,.76,.72]);
  block(-101,29.1,-223,.21,6,.21,[.28,.28,.25]);
  for(let i=0;i<36;i++) {
    for(const side of [-1,1]) {
      block(side*23.4,0,-60*i,.115,.48,.115,[.95,.67,.19]);
      block(side*23.4,.48,-60*i,.19,.17,.19,[1.25,1.25,1.1]);
    }
  }
  return new Float32Array(vertices);
}

function program(gl, vertex, fragment) {
  const p = gl.createProgram();
  for(const [type, source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s,source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
    gl.attachShader(p,s);
    gl.deleteShader(s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
  const loc = name => gl.getUniformLocation(p,name);
  const view = loc("view"), proj = loc("proj"), eye = loc("eye");
  return {
    use(matrix,projection,origin) {
      gl.useProgram(p);
      gl.uniformMatrix4fv(view,false,matrix);
      gl.uniformMatrix4fv(proj,false,projection);
      gl.uniform3fv(eye,origin);
    },
    albedo: loc("albedo"), rough: loc("rough"), metal: loc("metal")
  };
}

function buffer(gl,target,data) {
  const buf=gl.createBuffer();
  gl.bindBuffer(target,buf);
  gl.bufferData(target,data,gl.STATIC_DRAW);
}
function attribute(gl,id,stride,offset) {
  gl.enableVertexAttribArray(id);
  gl.vertexAttribPointer(id,3,gl.FLOAT,false,stride,offset);
}

// Deliberately narrow reader for the generator's baked, tightly packed static
// meshes (float32 vec3 attributes, unsigned short triangle indices).
function loadCockpit(gl,bytes) {
  const length = new DataView(bytes).getUint32(12,true);
  const doc = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,length)));
  const eye = doc.nodes.find(n=>n.name==="PilotEye").translation;
  function read(index,Type,size) {
    const a=doc.accessors[index], v=doc.bufferViews[a.bufferView];
    if(v.byteStride || a.componentType!==(Type===Uint16Array ? 5123 : 5126))
      throw Error("Unexpected P-01 vertex layout");
    return new Type(bytes,28+length+v.byteOffset+(a.byteOffset||0),a.count*size);
  }
  const batches=[];
  for(const mesh of doc.meshes) {
    for(const prim of mesh.primitives) {
      const vao=gl.createVertexArray();
      gl.bindVertexArray(vao);
      for(const [id,key] of ["POSITION","NORMAL"].entries()) {
        buffer(gl,gl.ARRAY_BUFFER,read(prim.attributes[key],Float32Array,3));
        attribute(gl,id,0,0);
      }
      const idx=read(prim.indices,Uint16Array,1);
      buffer(gl,gl.ELEMENT_ARRAY_BUFFER,idx);
      const m=doc.materials[prim.material].pbrMetallicRoughness;
      batches.push({vao,count:idx.length,m});
    }
  }
  gl.bindVertexArray(null);
  return {eye,batches};
}

export function start(bytes) {
  const el = id => document.getElementById(id);
  const canvas=el("scene08"), range=el("range08"), message=el("message");
  const gl=canvas.getContext("webgl2",{antialias:true,alpha:false,preserveDrawingBuffer:true});
  const layers = document.querySelectorAll("#sightline [data-layer]");
  if (!gl) {
    const still=el("still08");
    if (still.hasAttribute("src")) {
      still.hidden=false;
      canvas.hidden=true;
      message.textContent="WebGL2 unavailable · Pilot Eye capture";
    } else message.textContent="Enable WebGL2 to see the cockpit and runway.";
    for(const b of [...layers,range,el("reset08")]) b.disabled=true;
    return;
  }
  const sky=program(gl,skyVS,skyFS);
  const strip=program(gl,groundVS,groundFS);
  const scenery=program(gl,meshVS,fieldFS);
  const panel=program(gl,meshVS,cockpitFS);
  const cockpit=loadCockpit(gl,bytes);
  const vao=gl.createVertexArray(), field=airfield();
  gl.bindVertexArray(vao);
  buffer(gl,gl.ARRAY_BUFFER,field);
  attribute(gl,0,24,0);
  attribute(gl,1,24,12);
  gl.bindVertexArray(null);
  const compositor=new DualFrustumCockpitCompositor();
  gl.enable(gl.CULL_FACE);
  let yaw=0, pitch=-3, layer="both";
  function draw() {
    if(!canvas.clientWidth || !canvas.clientHeight) return;
    const w=Math.round(canvas.clientWidth*devicePixelRatio);
    const h=Math.round(canvas.clientHeight*devicePixelRatio);
    if(canvas.width!==w || canvas.height!==h) { canvas.width=w; canvas.height=h; }
    const distance=Number(range.value);
    const origin=[0,10+.055*distance,distance];
    const view = eye=>makeCockpitViewMat4(eye,yaw*radians,pitch*radians);
    const aspect=w/h;
    const fovYRad=2*Math.atan(Math.tan(28.5*radians)*Math.max(1,1.34/aspect));
    compositor.composeFrame(gl,{fovYRad,aspect,clearColor:[.27,.33,.37,1]},({proj})=>{
      if (layer==="cockpit") return;
      const matrix=view(origin);
      sky.use(matrix,proj,origin);
      gl.disable(gl.DEPTH_TEST);
      gl.drawArrays(gl.TRIANGLES,0,3);
      gl.enable(gl.DEPTH_TEST);
      strip.use(matrix,proj,origin);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
      scenery.use(matrix,proj,origin);
      gl.bindVertexArray(vao);
      gl.drawArrays(gl.TRIANGLES,0,field.length/6);
      gl.bindVertexArray(null);
    },({proj})=>{
      if (layer==="world") return;
      panel.use(view(cockpit.eye),proj,cockpit.eye);
      for(const {vao,count,m} of cockpit.batches) {
        gl.bindVertexArray(vao);
        gl.uniform3fv(panel.albedo,m.baseColorFactor.slice(0,3));
        gl.uniform1f(panel.rough,m.roughnessFactor);
        gl.uniform1f(panel.metal,m.metallicFactor);
        gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_SHORT,0);
      }
      gl.bindVertexArray(null);
    });
    el("distance08").value=distance+" m";
    el("angles").textContent="Yaw "+yaw.toFixed(1)+"°  ·  Pitch "+pitch.toFixed(1)+"°";
    message.hidden=true;
  }
  function setLayer(next) {
    layer=next;
    for(const b of layers) b.setAttribute("aria-pressed",String(b.dataset.layer===next));
    draw();
  }
  for(const b of layers) b.addEventListener("click",()=>setLayer(b.dataset.layer));
  function reset() {
    yaw=0; pitch=-3; range.value=range.defaultValue;
    setLayer("both");
  }
  el("reset08").addEventListener("click",reset);
  function look(dx,dy) {
    yaw=Math.min(10,Math.max(-10,yaw+dx));
    pitch=Math.min(4,Math.max(-12,pitch+dy));
    draw();
  }
  canvas.addEventListener("pointerdown",e=>canvas.setPointerCapture(e.pointerId));
  canvas.addEventListener("pointermove",e=>{
    if(canvas.hasPointerCapture(e.pointerId)) look(e.movementX*.075,-e.movementY*.075);
  });
  window.addEventListener("keydown",e=>{
    if(el("sightline").hidden || e.target===range) return;
    const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
    if (delta) { e.preventDefault(); look(...delta); }
    if (e.key.toLowerCase()==="r") reset();
  });
  range.addEventListener("input",draw);
  new ResizeObserver(draw).observe(canvas);
  draw();
}
