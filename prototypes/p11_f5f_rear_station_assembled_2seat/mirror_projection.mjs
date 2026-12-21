/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
export function hoodAngle(law,t) {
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

export const SUN_RAYS={
  noon:[.46,.84,.32],overcast:[.25,.95,.18],glint:[.88,.24,-.42],
  dusk:[-.82,.064,.41],night:[.32,.95,-.16]
};
export function sunProjection(direction,lookAt){
  const center=[0,-.12,.45],length=Math.hypot(...direction);
  const eye=center.map((v,i)=>v+4.2*(direction[i]/length));
  const view=lookAt(eye,center,[0,0,1]);
  // The eye is 4.2 m from the centre. Map eye-space [0,-8.4]
  // to clip [-1,+1], including both halves of the aircraft.
  const proj=new Float32Array([1/1.792,0,0,0, 0,1/2.56,0,0, 0,0,-1/4.2,0, 0,0,-1,1]);
  return {eye,view,proj,w:1792,h:2560};
}

export function beamProjection(source,slot,lookAt,perspective){
  const {foot,axis,offset,inner,outer}=source;
  const eye=foot.map((x,j)=>x+offset*axis[j]);
  // The brow lights look down each instrument panel. Put aircraft X
  // on the texel rows and shift the depth frustum to include the full cone.
  // This leaves the physical source, direction and cone unchanged.
  const brow=slot%7<2;
  const aim=brow?[0,axis[1],axis[2]]:axis;
  const view=lookAt(eye,eye.map((x,j)=>x+aim[j]),[0,1,0]);
  const d=Math.PI/180;
  const yaw=brow?Math.asin(axis[0]):0;
  const angle=(outer+.6)*d;
  const proj=perspective(2*angle,1,.003,.69);
  if(brow){
    const left=Math.tan(yaw-angle),right=Math.tan(yaw+angle);
    proj[0]=proj[5]=2/(right-left);
    proj[8]=(right+left)/(right-left);
  }
  // Store light axes, position, focal distance and cone in 4 vec4s.
  const basis=Array.from(view);
  for(let j=0;j<3;j++){
    basis[4*j+2]*=-1;
    basis[12+j]=eye[j];
  }
  basis[3]=proj[0];basis[7]=Math.cos(inner*d);basis[11]=Math.cos(outer*d);
  if(brow){basis[1]=proj[8];basis[2]=axis[0];}
  basis[15]=source.throw;
  const seat=slot>=7?1:0,id=slot%7,tile=slot-2*(seat+1);
  const rect=brow?[id*512,seat*512,512,512]:[1024+tile%3*256,Math.floor(tile/3)*256,256,256];
  return {eye,view,proj,basis,rect};
}
export function utilityCone(foot,axis,flood){
  return {foot,axis,offset:.006,inner:flood?24.5:5.7,outer:flood?67.7:14.3,throw:.031};
}
// Same virtual pupil for the display and the exporter's conservative
// coverage check. Physical positions in glTF metres. The silver is fitted
// to a shallow convex paraboloid in the two independent moving frames.
export function mirrorProjection(view,proj,eye,w,h,frame,points,seat,side){
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const unit=v=>{const n=Math.hypot(...v)||1;return v.map(x=>x/n)};
  const extend=(a,b,k)=>a.map((x,i)=>x+k*b[i]);
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  function transform(m,v,k=1){
    return [0,1,2].map(i=>m[i]*v[0]+m[i+4]*v[1]+m[i+8]*v[2]+m[i+12]*k);
  }
  const local=[side*.351*Math.cos(40.5*Math.PI/180),seat?.218373437:.029720064,seat?-1.209:-1.276];
  const angle=(seat?10:8)*Math.PI/180;
  const c=transform(frame,local),a=unit(transform(frame,[-side*Math.sin(angle),0,Math.cos(angle)],0));
  const up=unit(transform(frame,[0,1,0],0));
  const reflect=(v,n)=>extend(v,n,-2*dot(v,n));
  const ray=extend(c,eye,-1),r=unit(reflect(ray,a));
  if(Math.hypot(...ray)<.001)return;
  // First-order pupil distance for the measured 720 mm radius. Keep
  // the actual reflected directions when fitting the off-axis frustum.
  const pupil=extend(c,r,-1/(1/Math.hypot(...ray)+2/.720));
  const u=unit(cross(r,up)),v=cross(u,r),z=r.map(x=>-x);
  const capture=new Float32Array([u[0],v[0],z[0],0,u[1],v[1],z[1],0,u[2],v[2],z[2],0,
                                  -dot(u,pupil),-dot(v,pupil),-dot(z,pupil),1]);
  let lo=Infinity,hi=-Infinity,b=Infinity,t=-Infinity;
  let left=Infinity,right=-Infinity,low=Infinity,high=-Infinity,mask=63,reflects=false;
  function include(d){
    const clip=Math.max(.02*Math.hypot(...d),dot(d,r),.00001);
    const x=dot(d,u)/clip,y=dot(d,v)/clip;
    lo=Math.min(lo,x);hi=Math.max(hi,x);b=Math.min(b,y);t=Math.max(t,y);
  }
  for(const p of points){
    const q=transform(frame,p),d=extend(q,c,-1);
    const rel=transform(view,q),clip=transform(proj,rel),f=-rel[2];
    mask&=(clip[0]<-f?1:0)|(clip[0]>f?2:0)|(clip[1]<-f?4:0)|(clip[1]>f?8:0)|
          (clip[2]<-f?16:0)|(clip[2]>f?32:0);
    const x=clip[0]/Math.max(f,.0001),y=clip[1]/Math.max(f,.0001);
    left=Math.min(x,left);right=Math.max(x,right);low=Math.min(y,low);high=Math.max(y,high);
    const n=unit(extend(a,extend(d,a,-dot(d,a)),1/.720));
    const incident=extend(q,eye,-1);
    if(dot(incident,n)<0)reflects=true;
    include(extend(q,pupil,-1));include(reflect(incident,n));
  }
  if(mask||!reflects)return;
  const xMargin=.04*(hi-lo)+.003,yMargin=.04*(t-b)+.003;
  lo-=xMargin;hi+=xMargin;b-=yMargin;t+=yMargin;
  const near=.001,far=20;
  const projection=new Float32Array([
    2/(hi-lo),0,0,0,0,2/(t-b),0,0,
    (hi+lo)/(hi-lo),(t+b)/(t-b),-(far+near)/(far-near),-1,
    0,0,-2*far*near/(far-near),0
  ]);
  const size=n=>Math.max(96,Math.min(512,16*Math.ceil(n/16)));
  const width=size(1.65*w*(right-left)*.5),height=size(1.65*h*(high-low)*.5);
  const slot=(side>0?1:0)+2*seat;
  return {slot,view:capture,proj:projection,eye:pupil,center:c,axis:a,
          // Start beyond the housing's own rolled 1.13 mm lip. The main
          // pass renders the real gasket. Capturing it again from the
          // virtual pupil projects its silhouette deep onto the silver.
          clip:[...a,-dot(c,a)-.00115],rect:[(slot%2)*512,seat*512,width,height]};
}
