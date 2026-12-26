# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Independent measurement on the final position/UV accessors and decoded sheets."""
from sections50 import *
from PIL import Image
import io
def plane(bound,sheet,part):
    buf=next(f for f in bound.d['images'] if f['name']=='F5E_'+sheet+'_'+part)
    return np.array(Image.open(io.BytesIO(bound.bytes(buf['bufferView']))).convert('RGB'))

class Develop:
    def __init__(self,s,label,mat):
        self.p,self.u=surface(s,label,[mat])
        self.p*=1000.
        self.bin={}
        for i,(lo,hi) in enumerate(zip(self.u.min(1),self.u.max(1))):
            x,y=np.floor((lo-.01)/64).astype(int)
            a,b=np.floor((hi+.01)/64).astype(int)
            for k in range(x,a+1):
                for l in range(y,b+1):self.bin.setdefault((k,l),[]).append(i)
    def __call__(self,xy):
        a=np.array(xy)
        if a.ndim==1:a=a[None]
        points=np.zeros((len(a),3))
        grid=np.floor(a/64).astype(int)
        for key in np.unique(grid,axis=0):
            j=(grid==key).all(1)
            sel=self.bin[tuple(key)]
            points[j]=project_uv(self.p[sel],self.u[sel],a[j])
        return points

def profiles(sheet,old,here,name):
    data={}
    for layer,channels in [('Color',[0]),('Normal',[0]),('ORM',[0,1])]:
        parent=plane(old,sheet,layer)
        now=plane(here,sheet,layer)
        rect=np.s_[:1312,:1920]
        diff=np.abs(parent[rect].astype(int)-now[rect])
        data['nose_'+layer]=dict(different=int((diff>0).any(2).sum()),peak=int(diff.max()))
        assert not diff.any(),(sheet,layer,diff.max())
        # inspect both transverse legs. Test the two channels that locate
        # the bottom of the groove and normal X at the opposed shoulders.
        for ch in channels:
            values=[]
            for im in (parent,now):
                centres=[]
                for y in (1603,1681):
                    f=np.median(im[y:y+26,2702:2723,ch],axis=0)
                    if layer=='Normal':
                        v=(f.argmax()+f.argmin()+1)/2.
                    elif ch==0:v=f.argsort()[:2].mean()+.5
                    else:
                        # Roughness response on the two polished lips.
                        score=f[1:-2]+f[2:-1]-f[:-3]-f[3:]
                        v=2.+score.argmax()
                    centres.append(float(2702+v))
                values.append(centres)
            data[layer+str(ch)]=values
            if ch==0:assert abs(values[0][0]-values[0][1])>=5.
            assert max(abs(np.array(values[1])-2715))<1.1
        a=now[44:98,2083:2093]
        data['anti_glare_'+layer]=np.median(a,axis=0).round(2).tolist()
        if layer=='Normal':assert a[:,:,0].min()<112 and a[:,:,0].max()>142
        if layer=='Color':assert a[:,:,0].mean()<55
        if layer=='ORM':assert a[:,:,1].mean()>148
    return data

def one(s,h,mat,name,b0,b):
    a=Develop(s,'Airframe',mat)
    duct=Develop(s,'Duct_'+h,77)
    art={q['part']:q for q in load(scratch/('stock/'+name+'.json'))}
    deck=art['deck and rail registration']
    arch,dorsal=art['dorsal registration']['charts']
    def mismatch(one,two):return float(np.linalg.norm(one-two))
    ends=[mismatch(a(arch['curve'][-1]),a(dorsal['curve'][0]))]
    for r in deck['breaks']:
        u,v,w=map(r.get,('u','v0','v1'))
        ends.append(mismatch(a([u,v]),a([u,w])))
    for v in [697.,1020.]:
        ends.append(mismatch(a([18.,v+1350]),duct([1180.,2824.+(v-462.832)*1.828])))
    scribe=art['registered joints']['paths']
    seams={x['part']:x['line'] for x in scribe}
    base=seams['deck break'][0][0]
    assert seams['deck stringer'][-1][0]==base and seams['deck outside'][0][0]==base
    deck_station=a([[base,y]for y in np.linspace(22.,350.,72)])[:,2]
    glass=surface(s,'Glazing',[21])[0]
    guard=glass[:,:,2].min()*1000-deck_station.mean()
    expected=(base+290.)/.56
    assert np.max(abs(deck_station-expected))<.002
    assert 50.<guard<90.
    runs=[]
    for rec in (arch,dorsal):
        v=rec['datum_v']
        path=np.array(rec['curve'])
        pts=a(path)
        bend=a(np.c_[path[:,0],np.full(len(path),v)])
        seam=np.linalg.norm(pts-bend,axis=1)
        prior=path[:,0]<=3366. if v>1000 else np.ones(len(path),bool)
        assert np.max(abs(seam[prior]-27.))<.25
        rows=[]
        for which in ('top','lower'):
            book=rec[which]
            uv=np.array(book['centres'])
            root=a(np.c_[uv[:,0],np.full(len(uv),v)])
            xyz=a(uv)
            centre=np.linalg.norm(xyz-root,axis=1)
            # Include both the varying longitudinal scale and the shear
            # by evaluating the rim at the same azimuth as the countersink.
            vx,vy=[(a(uv+vec)-a(uv-vec))*50 for vec in ([.01,0],[0,.01])]
            ax=np.linalg.norm(vx,axis=1)/np.linalg.norm(vy,axis=1)
            skew=(vx*vy).sum(1)/(vy*vy).sum(1)
            ratio=np.sqrt(ax**2-skew**2)
            use=(ax>.6)&(ax<5.)
            ratio=np.where(use,ratio,.88)
            skew=np.where(use,skew,0.)
            theta=2.*np.pi*np.arange(32)/32.
            x=uv[:,0,None]+book['r']*np.cos(theta)
            y=uv[:,1,None]+book['r']*(ratio[:,None]*np.sin(theta)-skew[:,None]*np.cos(theta))
            xy=np.stack([x,y],axis=2).reshape(-1,2)
            tangent=a(xy)
            anchor=a(np.c_[xy[:,0],np.full(len(xy),v)])
            rim=np.linalg.norm(tangent-anchor,axis=1)
            assert np.max(abs(centre-book['clearance']))<.25
            assert rim.min()>8.,(h,rec['part'],which,rim.min())
            rows.append(dict(label=which,count=len(uv),centre_mm=[centre.min(),centre.max()],
                         minimum_rim_mm=rim.min(),min_pixels_to_crease=v-y.max()))
        runs.append(dict(name=rec['part'],length=len(pts),offset_mm=[seam[prior].min(),seam[prior].max()],rows=rows))
    cross=[]
    for x in (120,748,2715):
        f=np.array(seams['frame '+str(x)])
        assert f[:,0].min()==f[:,0].max()==x
        v=np.interp(x,*np.array(dorsal['curve']).T)
        sides=a([[x,v-2.],[x,v],[x,v+2.]])
        error=float(np.ptp(sides[:,2]))
        assert error<.002
        cross.append(dict(u=x,where_mm=sides[1].round(5).tolist(),step_mm=error))
    assert max(ends)<.012,ends
    print(h,'Crosses',cross[-1],'seams',np.round(ends,6),'to glass',guard,runs[-1]['rows'][-1])
    # Retest the complete aft diagonal after the face and edge checks.
    uv=np.array(art['tail diagonal']['centres'])
    assert len(uv)==35
    end=np.array(seams['lower shell'][-2:])
    assert end[0,1]==1666.4 and end[0,0]==end[1,0]
    step=float(np.ptp(a(end)[:,2]))
    distance=np.linalg.norm(a(uv)-a(np.c_[uv[:,0],np.full(len(uv),1666.4)]),axis=1)
    image=plane(b,name,'Normal')
    span=[int(np.ptp(image[int(y)-3:int(y)+4,int(x)-3:int(x)+4,:2],axis=(0,1)).max())for x,y in uv]
    assert step<.002 and distance.min()>20. and min(span)>=18
    closeout=dict(crossing_mm=step,centres=len(uv),min_centre_mm=distance.min(),normal_range=span)
    paint=profiles(name,b0,b,h)
    return dict(seam_mismatch_mm=ends,crossings=cross,deck_station_mm=expected,to_glass_mm=guard,spine=runs,closeout=closeout,decoded=paint)
if __name__=='__main__':
    s=triangles(Read(runtime))
    result=dict(parent=digest(previous),revision=digest(runtime))
    b0,b=Read(prior/'Bound.glb'),Read(scratch/'Bound.glb')
    for side,mat,name in [('L',9,'Port'),('R',77,'Starboard')]:
        result[side]=one(s,side,mat,name,b0,b)
    dump(scratch/'skin-check.json',result)
