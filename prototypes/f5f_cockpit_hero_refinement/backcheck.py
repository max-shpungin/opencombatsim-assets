# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Independent test of hidden stock against the fitted opaque triangles.

This is an additional sample of the head volume, not a tracked headset or
a proof of invisibility for every possible camera. Mirror samples are taken
on both reflector surfaces so the ray to the actual part starts at the glass.
"""
from pathlib import Path
import sys, json
import numpy as np
from mathutils import Vector
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
sys.dont_write_bytecode=True
import backs, layout
from travel5 import Export
from backs import OUT,tree,points,normals,blocker


def origins(a,m):
    samples=[]
    # Test a different sequence from the original fit. Use the surface
    # of the ellipsoid and a substantial share of its interior too.
    rng=np.random.default_rng(51361)
    radii=np.r_[np.ones(316),rng.random(417)**(1/3)]
    v=backs.sphere(len(radii))[:,[2,0,1]]*radii[:,None]*[302,246,355]+[0,-42,-97]
    for seat in backs.STATIONS:
        samples.extend(v+seat)
        # Staggered physical pupils around the design point. These
        # checking positions are independent of the fit.
        for x in (-96,-40,0,40,96):
            for y in (-75,-20,0,40):
                for z in (-130,-60,0,50):
                    samples.extend([seat+[x+ipd,y,z] for ipd in (-32,32)])
        # Independent oblique pupil sequence and low maintenance angles.
        other=np.random.default_rng(14911)
        grid=backs.sphere(691)[:,[1,2,0]]*other.uniform(.64,1,(691,1))
        samples.extend(seat+grid*[294,246,353]+[0,-42,-99])
        samples.extend([seat+[x,y,z] for x in (-116,-52,52,116)
                        for y in (-691,-494,-365) for z in (-907,-880)])
    for key in a.parts:
        if key[1]!='Silvered mirror':
            continue
        p=a.unpack(key)[0]
        t=m.transforms[key[0]]
        loc=p@t[:3,:3].T+t[:3,3]*1000
        for flank in (-1,1):
            group=loc[loc[:,0]*flank>0]
            samples.extend(np.unique(group,axis=0))
            samples.append(group.mean(0))
    for name in ('datum',):
        frames=json.loads((OUT/(name+'_run.json')).read_bytes())['frames']
        samples.extend(np.array([q['eye_rfu_mm'] for q in frames.values()])[:,[0,2,1]]*[1,1,-1])
    return np.unique(np.array(samples),axis=0)


def run(file):
    raw=file.read_bytes()
    a=layout.decode(raw)
    m=Export(raw,read_art=False)
    r=json.loads(backs.REPORT.read_bytes())
    src=np.load(backs.GEOMETRY)
    assert str(src['digest'])==r['digest']
    env=origins(a,m)
    info=dict(sha256=m.hash,contact_source=r['digest'],origins=len(env),parts={},failures=[])
    print('Retest',m.hash,len(env),'origins',flush=True)
    for nodes,group in zip(backs.GROUPS,r['groups'],strict=True):
        sample=env
        if nodes[0] in backs.HOODS:
            from travel5 import rigid,LIMIT
            full=[env]
            for j in range(1,21):
                m=rigid(nodes[0],LIMIT*(j-.5)/20,True)
                locs=env if j in (1,10,20) else np.vstack((backs.interior(),env[j%12::12]))
                full.append((locs-m[:3,3])@m[:3,:3])
            sample=np.unique(np.vstack(full),axis=0)
        info.setdefault('body_samples',{})[nodes[0]]=len(sample)
        eye=[Vector(e) for e in sample]
        final=backs.shell(a,nodes)
        solid=tree(np.vstack([t for t,_ in final.values()]))
        for k,row in group['accepted'].items():
            tri=src[k]
            after=final[k][0]
            # Identify the actual missing faces of this export, without
            # trusting the solver's proposed ordering.
            proposed={i for i,v in row}
            live=np.ones(len(tri),bool)
            j=0
            for i,t in enumerate(tri):
                if j<len(after) and np.allclose(t,after[j],rtol=0,atol=.00015):
                    j+=1
                else:
                    assert i in proposed,(k,i,j,t)
                    live[i]=False
            assert j==len(after)
            info['parts'][k]=int((~live).sum())
            normal=normals(tri)
            for i in np.flatnonzero(~live):
                face=tri[i]
                c=face.mean(0)
                ids=np.flatnonzero((sample-c)@normal[i]>0.)
                if not len(ids):
                    continue
                for t in points(face):
                    s=Vector(t)
                    for j in ids:
                        d=eye[j]-s
                        if blocker(solid,s,d.normalized(),d.length)>=d.length-.008:
                            info['failures'].append([k,int(i),sample[j].round(4).tolist(),t.round(4).tolist()])
                            break
                    else:
                        continue
                    break
        print(nodes[0],sum(info['parts'].values()),len(info['failures']),flush=True)
    (OUT/'recheck.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
    assert not info['failures'],info['failures'][:1]


if __name__=='__main__':
    run(Path(sys.argv[sys.argv.index('--')+1]))
