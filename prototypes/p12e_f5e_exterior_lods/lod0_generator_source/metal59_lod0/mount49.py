# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare datums with P-12c and mount only its seven removable test envelopes.
Run against exported triangles. Never emit a gauge into the production asset.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
p12=task.parent/'p12c_f5e_hero_exterior'
p06=task.parent/'p06_exterior_lod_terrain_patch'/'fighter_proxy_lod0.glb'
def frames(o):
    return {k:v['extras'] for k,v in o.nodes.items() if 'ocs_part' in v.get('extras',{})}
def rfu(t):return (t[:3,3][[0,2,1]]*[1,-1,1]).round(8).tolist()
def equip(a):
    base=p12/'_renders/F5E.glb'
    identity=digest(base)
    assert identity==load(p12/'exterior_assembly.json')['inputs']['working_export_sha256']
    assert digest(p06)=='f03e7d3598d9bc98ccdb2c85a874cf1c0a21a96e076457be6467cb5a358f8e3d'
    q=Read(base);ref=to_world(q)
    proto=frames(Read(p06))
    out=frames(a.ob)
    assert set(proto)<=set(out) and len(proto)==14 and len(out)==16
    meta=dict(file=a.file.name,sha256=a.sha,gauges_from=identity,
              controls_from=digest(p06),controls={},frames={})
    for n,x in out.items():
        law=json.loads(x['ocs_motion'])
        assert n==x['ocs_part'] and law['travel']==x['ocs_limits_deg'] and law['axis']==x['ocs_hinge']
        p=proto.get(n)
        meta['controls'][n]=dict(proxy_limits_deg=p['ocs_limits_deg'] if p else None,
            proxy_axis=p['ocs_hinge'] if p else None,axis=x['ocs_hinge'],limits_deg=x['ocs_limits_deg'],
            group=law['group'],driver=a.driver[n],hinge_rfu_m=rfu(a.rest[n]))
    print('controls',len(proto),len(out))
    for k in ['PilotSocket_0','DesignEye_0',*['Station_'+str(i) for i in range(1,8)]]:
        nm=a.ob.parents[k];tr=a.rest[k]
        err=float(abs(tr-ref[k]).max())
        assert err<.000001 and q.parents[k]==nm,(k,err)
        info=meta['frames'][k]=dict(parent=nm,origin_rfu_m=rfu(tr),max_delta=err)
        if k.startswith('Station_'):
            n='Gauge_'+k[-1]
            assert q.parents[n]==k and n not in a.ob.nodes
            e=a.ob.nodes[k]['extras']
            assert q.nodes[k]['extras']==e and nm==e['attachment']
            xyz=[];faces=[];offset=0
            for p in q.mesh[n]['primitives']:
                x=q.arr(p['attributes']['POSITION'])
                xyz.append(x)
                faces.append(q.arr(p['indices']).astype(int).reshape(-1,3)+offset)
                offset+=len(x)
            x=np.vstack(xyz).astype('d')
            tri=np.vstack(faces)
            a.geo[n]=(x,np.zeros_like(x),tri.tolist())
            a.mat[n]=np.zeros(len(tri),int)
            a.driver[n]=k
            info.update(triangles=len(tri),ground_m=float(apply(x,tr)[:,1].min()),
                        fixture_m=[e['fixture_length_m'],e['fixture_radius_m']])
            assert info['ground_m']>0
    return meta
def poses(a,quick):
    gauges=['Gauge_'+str(i) for i in range(1,8)]
    body=[k for k in a.geo if k not in gauges]
    yield 'installed',{},join(gauges,body)+among(gauges)
    dims={}
    for k in a.geo:
        p,d,f=a.geo[k]
        allv=np.vstack([p,p+d])
        dims[k]=((allv.max(0)+allv.min(0))*.5,np.ptp(allv,axis=0)*.5)
    def box(n,moves):
        t=moves.get(a.driver[n],a.rest[a.driver[n]])
        return apply(dims[n][0],t),abs(t[:3,:3])@dims[n][1]
    fg={k:box(k,{}) for k in gauges}
    def near(moves,names):
        result=[]
        for n in names:
            c,r=box(n,moves)
            for g,(p,b) in fg.items():
                if np.all(abs(c-p)<r+b+1.e-6):result.append((g,n))
        return result
    for n in body:
        if not n.startswith(('Aileron_','TrailingEdgeFlap_','LeadingEdgeFlap_','SpeedBrake_','Light_Landing_')):continue
        low,high=a.law[n]['travel']
        for angle in grid(low,high,4. if quick else .25):
            change={n:a.turn(n,angle)}
            yield [n,angle],change,near(change,[n])
    mov=[n for n in body if n.startswith(('Carcass_','Wheel_','Stroke_','Scissor','Flex_','LandingGear_','MainDoor_',
        'NoseDoor_','NoseRam','NoseStage','TrunnionDoor_','NoseSlider','SideBrace','LowerSide','UpperSide',
        'Fittings_Hook','Hook_','Starter_leaf','BrakeJack','BrakeRod','Purge_','J85_Feather_','PetalJack_','PetalRod_'))]
    for i in (0,1):
        for t in (grid(15,22,.25 if quick else 1/60)+grid(41,46,.25 if quick else .025)+
                  grid(88,97,.25 if quick else 1/60) if i==0 else grid(0,16,.33 if quick else 1/60)):
            changes=a.pose(t,mov,i)
            yield [i,t],changes,near(changes,mov)
def run(a,quick):
    meta=equip(a)
    a.compare('mount',poses(a,quick))
    dest=scratch/'checks'/a.sha[:12];dest.mkdir(exist_ok=True,parents=True)
    dump(dest/('mount_brief.json' if quick else 'mount.json'),dict(quick=quick,**meta,**a.logs['mount']))
if __name__=='__main__':run(Ship('master' in sys.argv),'brief' in sys.argv)
