# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Register v10 decal projectors to actual exported triangles on each side.

Only the four safety markings on each side are printed. The serial is
removed from the canopy placard before any resampling. Individual wear
follows the relief of the receiving surface, 0.43 mm normal lift.
"""
from scan49 import *
from bc49 import Image,image
sys.path.insert(0,str(src))
import paths10
from pigment import ART,print_area,raster,interp
from functools import lru_cache
@lru_cache(3)
def finish(name):
    xy=scratch/'stock'
    ao=np.asarray(Image.open(xy/(name+'_M.png')).getchannel('R'),dtype='f')
    paint=np.asarray(Image.open(xy/(name+'_C.png')).getchannel('G'),dtype='f')
    return np.clip(1+(ao-249)*.0025+(paint-165)*.00358,.54,1.055)
def clip(points,axis,cut,sign):
    q=[]
    for a,b in zip(points[-1:]+points[:-1],points):
        u=sign*(a[axis]-cut);v=sign*(b[axis]-cut)
        if (u<0 and v>0) or (u>0 and v<0):
            p=a+(b-a)*(u/(u-v))
            p[axis]=cut;q.append(p)
        if v>=0:q.append(b)
    return q
def carrier(rows,frame,axes,size,lift=.00043):
    a,b,k,sign=axes
    p=rows[:,:,:3];norm=rows[:,:,3:6]
    uv=p[:,:,[a,b]]@frame[:2]+frame[2]
    scores=sign*norm[:,:,k].mean(1)
    select=(scores>.04)&(uv.max(1)>.00001).all(1)&(uv.min(1)<np.array(size)-.00001).all(1)
    pos=rows[select,:,:8].copy()
    f=np.cross(pos[:,1,:3]-pos[:,0,:3],pos[:,2,:3]-pos[:,0,:3])
    assert np.all(np.isfinite(f))
    valid=f[:,k]*sign>0
    tiles=np.concatenate([pos,uv[select]],axis=2)[valid]
    result=[]
    for t in tiles:
        p=list(t)
        for j,limit in enumerate(size):
            p=clip(p,8+j,0,1)
            p=clip(p,8+j,limit,-1)
        if len(p)<3:continue
        for j in range(1,len(p)-1):
            result.append([p[0],p[j],p[j+1]])
    tri=np.asarray(result)
    q=tri[:,:,:3]
    f=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    ok=np.linalg.norm(f,axis=1)>4.e-10
    tri=tri[ok]
    # Keep the film within the face plane for micron-sized edge cuts.
    dest=np.zeros((len(tri),3,12))
    dest[:,:,:6]=tri[:,:,:6]
    dest[:,:,3:6]=normalize(dest[:,:,3:6])
    dest[:,:,:3]+=lift*dest[:,:,3:6]
    return dest,tri
def register(ob,folder):
    log=[]
    out=Image.new('RGBA',(2048,2048))
    originals=Image.open(scratch/'blank/Transfers.png').convert('RGBA')
    name='Markings'
    r,m=get(ob,name)
    batches=[]
    # Non-overlapping islands with a minimum 38 px gutter between them.
    layout={'E':(60,40,904,792),'PULL':(289,871,446,477),
            'data':(110,1387,804,326),'RESCUE':(48,1763,928,218)}
    f=np.load(folder/'Airframe.npz')
    for side in (-1,1):
        for label,(left,top,width,height) in layout.items():
            if side==1:left+=1024
            l,t,w,h=print_area(label,side,False)
            a,b,W,H=ART[label]
            uv=r[:,:,6:8]*[4096,2048]-[l,t]
            mask=(m==62)&(side*r[:,:,0].mean(1)>0)&(uv.min((1,2))>-.002)&((uv-[w,h]).max((1,2))<.002)
            xyz=r[mask,:,:3].reshape(-1,3)
            x=uv[mask].reshape(-1,2)
            axes=(1,2,0,side)
            k,sheet=(9,'Port') if side<0 else (77,'Starboard')
            ab=np.c_[xyz[:,axes[:2]],np.ones(len(xyz))]
            frame=np.linalg.lstsq(ab,x,rcond=None)[0]
            err=float(abs(ab@frame-x).max())
            assert err<.01,(name,label,err)
            rows=f['r'][f['m']==k]
            dest,projected=carrier(rows,frame,axes,[w,h])
            dest[:,:,6:8]=(projected[:,:,8:10]*[width/w,height/h]+[left,top])/2048.
            batches.append(dest)
            ref=projected.reshape(-1,10)
            pos=np.c_[ref[:,8:10],axes[3]*ref[:,axes[2]]]
            z,chart=raster(pos,np.arange(len(ref)).reshape(-1,3),ref[:,6:8],w,h)
            raw=originals.crop((a,b,a+W,b+H))
            if label=='data':
                raw.paste(raw.getpixel((180,30)),(169,0,W,82))
            tile=np.array(raw)
            alpha=tile[:,:,3]
            valid=np.isfinite(z)
            share=(alpha[valid]>127).sum()/max((alpha>127).sum(),1)
            assert share>.999
            if label=='data':
                # Put the black paint on the actual skin. The film is
                # transparent between the letter strokes. Stop the
                # strokes within the existing break on that same chart.
                np.save(scratch/('release_'+sheet+'.npy'),projected[:,:,6:8]*4096)
                cover=np.clip((tile[:,:,0].astype('f')-24.)/190.,0.,1.)
                v=np.abs(chart[:,:,1]*4096-555.)
                gap=np.exp(-(v/.55)**4)
                cover*=1.-.82*gap
                tile[:,:,:3]=[214,212,198]
                tile[:,:,3]=np.round(255*cover).astype('B')
                assert (cover>.5).sum()>22000
            fac=interp(finish(sheet),chart[valid])
            fac=1.+(.66 if label!='E' else .88)*(fac-1.)
            tile[:,:,:3][valid]=np.rint(tile[:,:,:3][valid]*fac[:,None]).clip(0,255).astype('B')
            out.paste(Image.fromarray(tile).resize((width,height),Image.Resampling.LANCZOS),(left,top))
            log.append(dict(node=name,hand=side,label=label,faces=len(dest),chart=sheet,
                printed_coverage=float(share),projector_error=err,rect=[left,top,width,height]))
    vals=np.vstack(batches)
    np.savez(folder/(name+'.npz'),r=vals,m=np.full(len(vals),62,dtype=np.int32))
    for side in 'LR':
        np.savez(folder/('WingTransfers_'+side+'.npz'),r=vals[:0],m=np.empty(0,dtype=np.int32))
    dump(scratch/'registration.json',log)
    out.save(scratch/'technical.png',compress_level=2)
    print('technical marking triangles',len(vals))
if __name__=='__main__':register(Read(),scratch/'formed')
