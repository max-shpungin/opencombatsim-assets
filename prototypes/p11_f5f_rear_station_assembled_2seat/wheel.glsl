/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Approximate the heated filament, ruby annulus and light scattered in
// the clear tread. AtMM is in the local frame of the lamp or its carrier.
// Radiometric coefficients are estimates. No sprite, bloom or spill.
vec3 wheelSignal(vec3 AtMM,float Duty,float Facing,bool Tread){
  if(Duty<=0.)return vec3(0.,0.,0.);
  vec2 q=AtMM.yz;
  if(Tread)q-=vec2(-17.560,45.74543);
  float radius=max(length(q),.01);
  // Both axes point through the free side of the wheel, away from the
  // radial shank. The lamp is pitched inside its socket on the handle.
  vec2 axis=Tread?vec2(.358368,.933580):vec2(.669133,.743142);
  float sector=max(0.,dot(q,axis)/radius);
  float s2=sector*sector;
  float s4=s2*s2;
  float beam=.21+.79*s4*s4;
  if(Tread){
    float x=abs(AtMM.x);
    float clear=smoothstep(10.03,14.67,radius);
    // A finite patch of light reaches the flutes from either side of
    // the narrow metal band. Keep the band visible through the glazing.
    float band=.48+.52*smoothstep(.18,1.85,x);
    float path=max(radius-14.67,0.)+.47*max(x-1.75,0.);
    float scatter=exp(-.27*path)*(.45+.55*Facing);
    float crown=exp(-.12*x*x)*s4;
    return Duty*clear*band*scatter*beam*(vec3(.43,.003,.001)+crown*vec3(.75,.015,.003));
  }
  // The visible annulus occupies radii 10.03–14.67 mm. Feed the inner
  // edge and let more green through along the shortest optical paths.
  float radial=(radius-10.55)/1.86;
  float core=(.23+.77*exp(-.5*radial*radial))*beam;
  float hot=core*core;
  hot=hot*hot;
  vec3 ruby=vec3(.165,.001,.0005)+core*vec3(2.55,.012,.005)
           +hot*hot*vec3(.18,.385,.04);
  return Duty*(.71+.29*Facing)*ruby;
}
