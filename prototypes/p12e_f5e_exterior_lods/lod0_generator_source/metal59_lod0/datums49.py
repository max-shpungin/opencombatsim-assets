# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare parked aircraft using exported vertices, joints and surface group counts."""
from metric49 import *
def measure(o):
    s=triangles(o)
    cloud=np.vstack([p.reshape(-1,3)for n in s for k,p,u in s[n]])
    node=globals_at(o)
    def pos(n):return node[n][:3,3]+[0.,0.,origin]
    u=pos('Wheel_Main_L');v=pos('Wheel_Main_R');w=pos('Wheel_Nose')
    rotor={}
    for key in ('Compressor_L','Compressor_R','Fittings'):
        n=sum(len(p) for k,p,uv in s[key] if k in [29,30,31,32,33])
        rotor[key]=n
    rotor['total']=sum(rotor.values())
    a,b,c=np.ptp(cloud,axis=0)
    return dict(triangles=len(cloud)//3,span_m=round(a,7),height_m=round(b,7),sampled_length_m=round(c,8),
        wheelbase_m=round((u[2]+v[2])*.5-w[2],6),track_m=round(v[0]-u[0],6),
        wheels=[p.round(6).tolist()for p in (u,v,w)],bounds_m=[cloud.min(0).tolist(),cloud.max(0).tolist()],
        compressor_groups=rotor,service=sum(len(p)for n in ('Starter_leaf','Fittings_StarterDoor')for k,p,uv in s[n]))
def report():
    a,b=measure(Read()),measure(Read(runtime))
    for k in ('span_m','height_m','wheelbase_m','track_m','wheels'):assert a[k]==b[k]
    assert a['compressor_groups']['total']==9860
    assert a['service']==8840
    assert abs(b['sampled_length_m']-569*.0254)<.000002
    assert abs(a['bounds_m'][0][2]+.2286-b['bounds_m'][0][2])<.000002
    doc=dict(sha256=digest(runtime),reference=hashes[0],v10=a,model=b,
             pitot_delta_mm=round((b['bounds_m'][0][2]-a['bounds_m'][0][2])*1000,4),
             exit_sampling_delta_mm=round((b['bounds_m'][1][2]-a['bounds_m'][1][2])*1000,4))
    dump(scratch/'datums.json',doc)
    print(b)
if __name__=='__main__':report()
