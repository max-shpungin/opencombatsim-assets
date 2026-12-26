# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E05. End fairings for the existing LAU-100/A and LAU-101/A.
The 18-point section at each end of the working channel, the shoe,
adapter and all its installed parts are retained from the E/F kit.
Distances are mm in the assembly frame.
"""
from cabin50 import *
from shape49 import plain
front=8040.
rear=10840.
shift=.340
# Counter-clockwise starboard working section from the bottom inboard chine.
points=np.array([(3945.,-38),(3966,-59),(4036,-59),(4056,-47),(4056,-25),
    (4064,-21),(4064,-15),(4039,-25),(4033,-20),(4033,20),(4039,25),
    (4064,15),(4064,21),(4056,25),(4056,47),(4036,59),(3966,59),(3945,38)])
def section(xa,xb,h,d):
    bevel=(xb-xa)*.169
    q=np.array([[xa,-h*.67],[xa+bevel,-h],[xb-bevel,-h],[xb,-h*.74],
                [xb,h*.74],[xb-bevel,h],[xa+bevel,h],[xa,h*.67]])
    return np.column_stack([q[:,0],1330.+q[:,1],np.full(8,d)])
def carve(t,m,origin,sign):
    ix,=[k for k in pieces(t) if len(k)==194]
    assert np.all(m[ix]==16)
    p=(t[ix,:,:3]*1000.+origin)*[sign,1,1]
    belt=(p[:,:,2].min(1)>8692.9)&(p[:,:,2].max(1)<10380.1)
    assert sum(belt)==36
    use=np.ones(len(m),bool)
    use[ix[~belt]]=False
    additions=[]
    for aft in (False,True):
        side=1 if aft else -1
        root=10380. if aft else 8693.
        table=p[belt].reshape(-1,3)
        tab=np.unique(table[abs(table[:,2]-root)<.1],axis=0)
        assert len(tab)==18
        ids=np.linalg.norm((tab[:,:2]-[0.,1330.])[None]-points[:,None],axis=2)
        assert ids.min(1).max()<.001
        a=tab[ids.argmin(1)]
        # Carry the C groove past both snubbers. The closure across the
        # slot is a wall of its own, not a flat plank over the rail.
        cross=a.copy()
        cross[:,2]=root+side*26.
        cross[[4,13],0]=4061.
        if aft:
            middle=section(3951.,4061.,45.5,10605.)
            end=section(3965.,4055.,28.,rear)
        else:
            middle=section(3952.,4062.,46.,8390.)
            # Six facets at the shallow nose, eight at the lamp end.
            end=section(3980.,4058.,19.,front)[[0,1,2,3,5,6]]
            end[[0,3],1]=1330.
        groups=[]
        def bridge(a,b,ids):
            for j,v in enumerate(ids):
                k=(j+1)%len(a);l=ids[k]
                groups.append([a[j],a[k],b[l]])
                if l!=v:groups.append([b[l],b[v],a[j]])
        bridge(a,cross,list(range(18)))
        for i,j,k in [(6,7,8),(6,8,9),(6,9,11),(11,9,10)]:
            groups.append([cross[i],cross[j],cross[k]])
        outer=cross[[0,1,2,3,4,5,6,11,12,13,14,15,16,17]]
        bridge(outer,middle,[0,1,2,3,3,3,3,4,4,4,4,5,6,7])
        bridge(middle,end,list(range(8)) if aft else [0,1,2,3,3,4,5,0])
        groups.extend([[end[0],end[i],end[i+1]] for i in range(1,len(end)-1)])
        p0=np.array(groups)[:,::side*sign]
        # Match the two ring planes bit-for-bit after conversion.
        coords=(p0*[sign,1,1]-origin)*.001
        for j,v in enumerate(a):
            match=(p0==v).all(2)
            i,k=np.argwhere((p==v).all(2))[0]
            coords[match]=t[ix[i],k,:3]
        r=plain(coords)
        # Round only the two long pressed cheeks at the intermediate
        # section. Preserve the narrow chines, slot wall and lamp plate.
        for q in ([42,43,64,65], [56,57,72,73] if aft else [56,57,71,72],
                  [60,61,76,77] if aft else [60,61,75]):
            r[q]=smooth(r[q])
        # Developed fairing strip in the unused Gear gutter. Each side
        # owns its principal face and a continuous longitudinal scale.
        x,y,d=np.moveaxis(p0,-1,0)
        u=(1785.+(d-10380.)*.437) if aft else (1471.+(d-front)*.437)
        z=np.where((abs(r[:,0,4])>.65)[:,None],x-4004.5,y-1330.)
        v=1856.+z*.55
        temp=np.stack((u,v),axis=-1)
        # The termination wall and final closing plates get rectangular
        # local coordinates inside the plain parts of each island.
        for ids in (slice(36,40),slice(2-len(end),None)):
            temp[ids,:,0]=(1875. if aft else 1511.)+(x[ids]-4005.)*.48
            temp[ids,:,1]=1856.+(y[ids]-1330.)*.54
        r[:,:,6:8]=temp/2048.
        assert len(r)==(84 if aft else 80)
        additions.append((r,np.full(len(r),16,m.dtype)))
    return join(t[use],m[use],*additions)

def paint(im,k):
    """New tapered shells only. Preserve the inherited central channels.
    There is at least fourteen pixels between the paint rectangle and
    other islands. The fairings themselves have another 19 px of bleed.
    """
    from PIL import Image
    from coat49 import byte
    from scipy.ndimage import gaussian_filter
    box=(1452,1804,2012,1908)
    y,x=np.mgrid[box[1]:box[3],box[0]:box[2]].astype(float)+.5
    # Hard boundary below the edge of each fixed strip, two end joints.
    aft=x>1770.
    u=np.where(aft,x-1785.,1756.361-x)/.437
    v=(y-1856.)/.55
    gen=np.random.default_rng(528504)
    grain=gen.normal(0.,1.,size=u.shape)
    mottle=gaussian_filter(grain,(3.,12.))*22.
    gasket=np.exp(-((u-32.)/1.85)**2)
    close=np.exp(-((u-373.)/1.9)**2)*aft
    closing=gasket+close
    head=np.zeros_like(x);sink=head.copy()
    for a,b in [(59.,-17.),(59.,17.),(347.,-17.),(347.,17.)]:
        dist=np.hypot(u-a,v-b)
        valid=(aft|(a<300.))
        head+=valid*ease((4.4-dist)/2.3)
        sink+=valid*np.exp(-((dist-3.7)/1.1)**2)
    rem=np.clip(u/64.,0.,1.)
    tip=ease((u-np.where(aft,310.,445.))/180.)
    bruise=(1.-rem)*.5+tip*(.42+.15*mottle)
    wear=.87*grain+1.56*mottle+bruise*4.5
    if k=='C':
        field=wear-53.*closing-38.*sink-15.*head
        t=np.array([170.,180.,190.])+field[:,:,None]
    elif k=='M':
        t=np.stack([246.-31.*closing-24.*sink,
            135.+mottle*2.+6.*closing-19.*head-12.*bruise+1.3*grain,
            49.+11.*head+5.*bruise],axis=-1)
    else:
        dy,dx=np.gradient(gaussian_filter(.13*head-.37*sink-.39*closing+.016*grain,.51))
        t=127.5*(1.+normalize(np.stack([-1.05*dx,1.29*dy,np.ones_like(dx)],axis=-1)))
    im.paste(Image.fromarray(byte(t)),box[:2])
    return im

def fit(folder):
    ob=Read()
    for h,s in [('L',-1),('R',1)]:
        path=folder/('Station_Tip_'+h+'.npz')
        with np.load(path) as raw:
            t,m=carve(raw['r'],raw['m'],base+ob.tr(path.stem)*1000.,s)
        np.savez(path,r=t,m=m)
        path=folder/('Light_Form_'+h+'.npz')
        with np.load(path) as raw:t,m=raw['r'],raw['m']
        tip=(abs(t[:,:,0]).min(1)>3.96)
        assert tip.sum()==230 and set(m[tip])=={7,16,59 if h=='L' else 60}
        t[tip,:,2]+=shift
        np.savez(path,r=t,m=m)
