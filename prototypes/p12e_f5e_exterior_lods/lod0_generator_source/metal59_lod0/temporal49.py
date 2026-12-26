# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Image-domain cross-check of the commanded single rotation and reflected light continuity."""
from data49 import *
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from scipy.ndimage import map_coordinates
import math
def phase(ob,n):
    a=ob.d['animations'][0]
    for c in a['channels']:
        if ob.d['nodes'][c['target']['node']]['name']==n and c['target']['path']=='rotation':
            b=a['samplers'][c['sampler']]
            v=ob.arr(b['output']).astype(float)
            assert b['interpolation']=='LINEAR' and not v[:,:2].any()
            return ob.arr(b['input']).ravel(),2.*np.unwrap(np.arctan2(v[:,2],v[:,3]))
    raise ValueError(n)
def rootpose(ob):
    a=ob.d['animations'][0]
    positions={}
    for c in a['channels']:
        if ob.d['nodes'][c['target']['node']]['name']=='F5E_1986':
            b=a['samplers'][c['sampler']]
            t=ob.arr(b['input']).ravel()
            v=ob.arr(b['output']).astype(float)
            if c['target']['path']=='rotation':
                assert not v[t<13.05,1:3].any()
                positions['pitch']=(t,2.*np.unwrap(np.arctan2(v[:,0],v[:,3])))
            if c['target']['path']=='translation':
                assert not v[t<13.05][:,[0,2]].any()
                positions['rise']=(t,v[:,1])
    return positions
def ring(view,center,pose):
    x,y,d=center
    eye=np.array(view['eye_rfu_mm'])*1e-3
    p,q=np.deg2rad([view['pitch'],view['yaw']])
    u,w=math.sin(p),math.cos(p)
    m,h=math.sin(q),math.cos(q)
    mat=np.array([[h,-m,0],[-u*m,-u*h,w],[w*m,w*h,u]])
    px=960./math.tan(math.radians(view['hfov'])*.5)
    phi=np.arange(448)*math.tau/448.
    r=np.linspace(.061,.165,28)[:,None]
    pitch,rise=(np.interp(view['t'],*pose[k]) for k in ('pitch','rise'))
    Y=y+r*np.sin(phi)
    points=np.array([x+r*np.cos(phi),-d*math.cos(pitch)-Y*math.sin(pitch),Y*math.cos(pitch)-d*math.sin(pitch)+rise])
    coords=np.einsum('ij,jhw->ihw',mat,points-eye[:,None,None])
    return np.stack((539.5-px*coords[1]/coords[2],959.5+px*coords[0]/coords[2])),np.exp(28j*phi)
def analyze(ob,path,frames,shot):
    n='Compressor_'+('R' if shot%2 else 'L')
    t,angle=phase(ob,n)
    key='rotorholds_%02d_'%shot
    data=sorted((k,v) for k,v in frames.items()if k.startswith(key))
    q=np.interp([v['t'] for k,v in data],t,angle)
    pose=rootpose(ob)
    p,fac=ring(data[0][1],ob.tr(n),pose)
    def read(k):
        p,_=ring(frames[k],ob.tr(n),pose)
        with Image.open(path/(k+'.png')) as im:
            a=np.asarray(im.convert('L'))
        return map_coordinates(a,p,order=1,output=np.float32)
    with ThreadPoolExecutor(5)as pool:
        a=np.stack(list(pool.map(read,[k for k,v in data])))
    # Subtract static guides and duct shadow, then estimate wrapped angular shift
    # of the 28-blade harmonic. Choose the phase at each radius by correlation.
    vals=(a-a.mean(axis=0))*fac[None,None,:]
    z=vals.mean(axis=2)
    template=(z*np.exp(-28j*q[:,None])).mean(axis=0)
    score=(z*template.conj()).sum(axis=1)
    ph=np.unwrap(np.angle(score))/28
    ph=ph-ph[0]
    # Ignore the nearly stationary tail of each ease-in and ease-out for the direction check.
    moving=np.diff(q)>.007
    residual=np.angle(np.exp(28j*(ph-q)))/28
    allsteps=np.diff(ph)
    delta=np.mean(np.abs(a[1:]-a[:-1]),axis=(1,2))
    rms=lambda v:round(float(np.sqrt(np.mean(np.square(v)))),5)
    test=dict(name=data[0][1]['chapter'],center_px=p.mean(axis=(1,2))[::-1].tolist(),estimated_turn_deg=round(math.degrees(ph[-1]),3),
              reference_turn_deg=round(math.degrees(q[-1]),3),active_steps=int(moving.sum()),active_step_min_deg=round(math.degrees(allsteps[moving].min()),3),
              active_step_max_deg=round(math.degrees(allsteps[moving].max()),3),apparent_reverse_steps=int((allsteps[moving]<0).sum()),
              correlation=round(float(np.linalg.norm(template)/np.sqrt(np.mean(np.linalg.norm(z,axis=1)**2))),5),
              wrapped_rms_deg=rms(np.degrees(residual)),median_change_8bit=float(np.median(delta[moving])),max_change_8bit=float(delta.max()),
              median_angular_amplitude=float(np.median(abs(score))))
    print(test['name'],test['estimated_turn_deg'],test['correlation'],test['wrapped_rms_deg'],test['apparent_reverse_steps'],round(test['median_change_8bit'],3),flush=True)
    return test
def allholds(tag,steps):
    check()
    ob=Read(files[1])
    path=work/tag/'detail'
    spec=load(path/'run.json')
    assert spec['sha256'] in (hashes[0],load(scratch/'export-check.json')['identities']['conversion'])
    assert sum(1 for k in spec['frames'] if k.startswith('rotorholds_'))==1164
    summary=dict(run=tag,geometry=spec['source']if 'source' in spec else spec['sha256'],
                description='Angular phase of the 28-blade harmonic at 28 projected radii through the duct. Subtract the fixed component and register the harmonic to the approved drive angle per radius. This is a consistency test. It does not resolve the absolute index of identical blades or establish high-speed engine behavior.',
                tests=[analyze(ob,path,spec['frames'],j) for j in steps])
    dump(scratch/('vision-'+tag+'.json'),summary)
if __name__=='__main__':
    allholds(sys.argv[1],range(int(sys.argv[2])))




