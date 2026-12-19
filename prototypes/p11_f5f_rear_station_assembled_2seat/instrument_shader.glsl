/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// The phosphor plane is calibrated in unit radii about each tube's centre.
in vec4 v_instrument;
uniform vec4 u_apq0, u_apq1, u_alr;
uniform vec4 u_horizon0, u_horizon1, u_gain0, u_gain1;
uniform float u_reticle_gain;
float trace(vec2 p, vec2 a, vec2 b) {
    vec2 dir = b-a;
    float t = clamp(dot(p-a,dir)/dot(dir,dir),0.,1.);
    return length(p-a-dir*t);
}
float energy(float d, float pixelSize, float halo) {
    return 1.1*(1.-smoothstep(.004,.007+pixelSize,d))+.31*halo*exp(-d*43.);
}
vec3 phosphor(vec2 p, float role, float etching) {
    float pixelSize = max(0.0025,0.7*fwidth(p.x)+0.7*fwidth(p.y));
    float light;
    if (role < 1.5) {
        // The ALR azimuth, radial offset and stroke shape are independent inputs.
        vec2 q = p-u_alr.xy;
        float d;
        float symbol = round(u_alr.w);
        if(symbol < .5) d = length(q);
        else if(symbol < 1.5) d = abs(length(q)-.067);
        else if(symbol < 2.5) {
            d = min(trace(vec2(abs(q.x),q.y),vec2(.078,-.062),vec2(0.,.083)),
                    trace(q,vec2(-.078,-.062),vec2(.078,-.062)));
        } else d = abs(abs(q.x)+abs(q.y)-.088)*.71;
        light = u_alr.z*energy(d,pixelSize,1.);
    } else {
        vec4 signal = role < 2.5 ? u_apq0 : u_apq1;
        vec4 horizon = role < 2.5 ? u_horizon0 : u_horizon1;
        vec4 gain = role < 2.5 ? u_gain0 : u_gain1;
        vec2 q = p-.8*signal.xy;
        vec2 bank = vec2(dot(p,horizon.xy),dot(p,vec2(-horizon.y,horizon.x)));
        float datum = trace(vec2(abs(bank.x),bank.y),vec2(.19,.59*horizon.z),vec2(.50,.59*horizon.z));
        float cursor = trace(vec2(abs(p.x-.75*signal.w),p.y),vec2(.058,-.09),vec2(.058,.09));
        float echo = trace(q,vec2(-.061,0.),vec2(.061,0.));
        vec3 levels = gain.xyz*vec3(energy(datum,pixelSize,horizon.w),
                                   energy(cursor,pixelSize,horizon.w),
                                   energy(echo,pixelSize,horizon.w));
        float beam = max(max(levels.x,levels.y),levels.z);
        if(max(abs(p.x),abs(p.y))>.817||abs(p.x)+abs(p.y)>1.373)beam=0.;
        light = signal.z*(beam + .19*gain.w*max(0.,etching-.02));
    }
    return vec3(.16,1.,.46)*light;
}
