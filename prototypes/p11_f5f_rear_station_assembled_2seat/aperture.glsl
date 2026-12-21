/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Same arithmetic in both preview materials. The sloping face and the
// complete axial bore are real mesh surfaces. This approximates the
// apparent pupil behind each curved end glass. Lengths below use the
// existing cell radii. No internal prescription or coating data are known.
vec3 cameraCell(vec3 Base,vec3 AtMM,vec3 ViewMM,float Opening){
  bool forwardWindow=AtMM.z< -625.;
  vec2 q=(AtMM.xy+vec2(0.,forwardWindow?37.55:41.90))/(forwardWindow?10.83:3.77);
  // Tangential component of the transmitted viewing ray, n ~= 1.52.
  vec2 t=normalize(ViewMM-AtMM).xy/1.52;
  float d=length(q-.48*t/sqrt(1.-dot(t,t)));
  float r=length(q);
  float pupil=.707*2.8/Opening;
  float w=max(.006,.55*fwidth(d));
  float h=max(.006,.55*fwidth(r));
  float support=1.-smoothstep(.812-h,.812+h,r);
  float inner=smoothstep(pupil-w,pupil+w,d);
  float edge=1.-smoothstep(w,2.4*w+.018,abs(d-pupil));
  vec3 iris=vec3(.024,.029,.030)*(1.-.42*min(r,1.));
  vec3 cell=mix(vec3(.0008,.0013,.0021),iris,inner);
  cell+=vec3(.009,.011,.013)*edge*inner;
  return mix(Base,cell,support);
}
