# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Retain potentially visible surfaces behind fixed equipment and open joints.

Use the surviving stock of each rigid body on its own. In addition to the
distributed sub-face probes in backs and backcheck, cover complete perspective
frusta plus 360-degree grids with one-sided, sub-millimetre clipping. No
shading, exposure, glass, adjacent assembly or moving lever can mask a cut.
"""
from pathlib import Path
import numpy as np
import json, hashlib, subprocess, sys
P=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(P))
sys.path.insert(0,str(P.parent.parent/'tools/blender'))
import backs, witness
from f5e_cockpit.f2_kinematics import motion
OUT=backs.OUT
BASE=P/'visibility_cameras.json'
CODE=P/'opaque_coverage.rs'
EXE=OUT/'opaque_coverage.exe'


def perspectives(group=None):
    frames=json.loads(BASE.read_bytes())
    result={}
    def add(eye,yaw,pitch,fov,w,h,key):
        r=np.array([np.cos(yaw),0,np.sin(yaw)])
        look=np.array([np.sin(yaw)*np.cos(pitch),np.sin(pitch),-np.cos(yaw)*np.cos(pitch)])
        view=tuple(np.r_[eye,r,np.cross(look,r),look,w*.5/np.tan(np.deg2rad(fov)*.5),w,h])
        result.setdefault(tuple(np.round(view,9)),(view,key))
    for k,p in frames.items():
        eye=np.array(p['eye_rfu_mm'])[[0,2,1]]*[1.,1.,-1.]
        add(eye,*np.deg2rad([p['yaw'],p['pitch']]),p['hfov'],*p['size'],k)
    for seat,s in enumerate(backs.STATIONS):
        for tag,names in witness.plan(False).items():
            poses=witness.poses(seat,False,tag)
            for key in names.split():
                e,t,f=poses[key]
                x,y,z=np.subtract(t,e)
                add(s+[e[0],e[2],-e[1]],np.arctan2(x,y),np.arctan2(z,np.hypot(x,y)),
                    round(np.rad2deg(2*np.arctan(.75*np.tan(np.deg2rad(f)*.5))),5),
                    1440,1080,f'seams_{tag}_{key}{seat}')
        # Include the close rail and hatch lenses as well as their full
        # spherical sweeps. The installed and service poses share their
        # optics across control states. Test each rigid body in isolation.
        from handoff.covers import poses as service,omit
        for key,(e,t,f) in service(seat).items():
            # The access-door lens is inside the absent seat pan.
            # Keep the whole sweep on every body present in that pose.
            if group in omit(seat,key):
                continue
            x,y,z=np.subtract(t,e)
            add(s+[e[0],e[2],-e[1]],np.arctan2(x,y),np.arctan2(z,np.hypot(x,y)),
                round(np.rad2deg(2*np.arctan(.75*np.tan(np.deg2rad(f)*.5))),5),
                1440,1080,f'covers_bench_{key}{seat}')
    return list(result.values())


def views(group,size):
    primary=perspectives(group)
    anchor=list(primary)
    for size in ((size,) if isinstance(size,int) else size):
        if not size:
            continue
        origins=np.unique(np.vstack([backs.interior(),np.array([v[:3] for v,_ in anchor])]),axis=0)
        for i,o in enumerate(origins):
            for axis in range(3):
                r=np.eye(3)[(axis+1)%3]
                for side in (-1,1):
                    look=side*np.eye(3)[axis]
                    primary.append((np.r_[o,r,np.cross(look,r),look,size/2,size,size],f'sphere{size}_{i}_{axis}_{side}'))
    poses=[]
    names=[]
    for angle in ((0,19,38) if group in backs.HOODS else (0,)):
        a=np.array([p for p,_ in primary])
        if angle:
            t,y,z=motion((angle,angle))[group]
            c,s=np.cos(t),np.sin(t)
            a[:,:3]-=[0,z,-y]
            a[:,:12]=(a[:,:12].reshape(-1,3)@[[1,0,0],[0,c,-s],[0,s,c]]).reshape(-1,12)
        poses.append(a)
        names.extend(f'{key}@{angle}' for _,key in primary)
    return np.vstack(poses),names


def program():
    if not EXE.exists() or EXE.stat().st_mtime_ns<CODE.stat().st_mtime_ns:
        subprocess.run(['rustc','--edition','2021','-O','-C','debuginfo=0',
                        '--crate-name','opaque_coverage',str(CODE),'-o',str(EXE)],check=True)
    return EXE


def sweep(views,solid,trial):
    # One purpose-owned input per process. Never leave raw depth buffers.
    import tempfile
    with tempfile.NamedTemporaryFile(prefix='veto_',suffix='.bin',dir=OUT,delete=False) as f:
        path=Path(f.name)
        for data in [[len(views),len(solid),len(trial)],views,solid,trial]:
            np.asarray(data,dtype='<f8').tofile(f)
    try:
        lines=subprocess.check_output([str(program()),str(path)],text=True).splitlines()
    finally:
        path.unlink(missing_ok=True)
    return [tuple(map(int,line.split())) for line in lines]


def confirm(data,cut,group,size=(160,257,319),survivor=None):
    views0,names=views(group[0],size)
    retained,ids,proposals=[],[],[]
    for key,(q,_) in data.items():
        if key.split(':')[0] not in group:
            continue
        idx=sorted(cut.get(key,[]))
        mask=np.ones(len(q),bool)
        mask[idx]=False
        retained.append(q[mask] if survivor is None else survivor[key][0])
        ids.extend((key,int(i)) for i in idx)
        proposals.append(q[idx])
    source=np.vstack(proposals)
    solid=np.vstack(retained)
    seen=sweep(views0,solid,source) if ids else []
    rows=[[*ids[i],names[j],views0[j,:3].round(3).tolist()] for i,j in seen]
    result=dict(group=group[0],origins=len(np.unique(views0[:,:3],axis=0)),views=len(names),
                directions=int(np.sum(views0[:,13]*views0[:,14])),tested=len(ids),exposed=rows)
    print('Solid frusta',group[0],len(names),'poses',len(ids),'faces',len(rows),'exposed',flush=True)
    return result


def restore(data,cut):
    reports=[]
    for group in backs.GROUPS:
        row=confirm(data,cut,group)
        for k,i,_,_ in row['exposed']:
            cut[k].remove(i)
        reports.append(row)
    (OUT/'rescued.json').write_text(json.dumps(reports,indent=2)+'\n')
    return sum(len(r['exposed']) for r in reports)


def source():
    r=json.loads(backs.REPORT.read_bytes())
    with np.load(backs.GEOMETRY) as src:
        assert r['digest']==str(src['digest'])
        data={k:(src[k],src['ok_'+k]) for k in src.files if ':' in k and not k.startswith('ok_')}
    return r,data


def inspect(path):
    from layout import decode
    raw=path.read_bytes()
    a=decode(raw)
    report,data=source()
    out=dict(sha256=hashlib.sha256(raw).hexdigest(),source=report['digest'],groups=[])
    for group,part in zip(backs.GROUPS,report['groups'],strict=True):
        final=backs.shell(a,group)
        cut={}
        for key,pairs in part['accepted'].items():
            before=data[key][0]
            after=final[key][0]
            proposed={i for i,_ in pairs}
            j=0
            for i,t in enumerate(before):
                if j<len(after) and np.max(np.abs(t-after[j]))<=.00015:
                    j+=1
                else:
                    assert i in proposed,(key,i,j)
                    cut.setdefault(key,[]).append(i)
            assert j==len(after)
        out['groups'].append(confirm(data,cut,group,319,final))
    (OUT/'visibility.json').write_text(json.dumps(out,indent=2)+'\n')
    assert not any(g['exposed'] for g in out['groups'])


if __name__=='__main__':
    if '--survey' in sys.argv:
        r,data=source()
        cut={k:[i for i,_ in vals] for g in r['groups'] for k,vals in g['accepted'].items()}
        for group in backs.GROUPS:
            row=confirm(data,cut,group,192)
            print(row['exposed'][:3],flush=True)
    else:
        inspect(Path(sys.argv[1]))
