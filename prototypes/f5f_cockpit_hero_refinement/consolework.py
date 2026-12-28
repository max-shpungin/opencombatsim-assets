# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 throttle castings, console controls and fitted lightplates.

All positions are mm in the individual glTF part. Forming, finish and
contact are estimates from owner 05, 17-20, 23 and Fig 1-31. Preserve
the hand envelopes, pivots, installed legends and angular inlays.
"""
import numpy as np
from PIL import Image
from generate import unit
from tread import smooth, bell, field


def coat(a,sheet,origin,rgb,rough,metal,occlusion,height):
    # The new islands have their own gutters on all three finish maps.
    dy,dx=np.gradient(height)
    normal=unit(np.stack([-dx,dy,np.ones_like(dx)],axis=-1))
    orm=np.stack(np.broadcast_arrays(occlusion,rough,metal),axis=-1)
    # Limit lacquer relief to coarse enough steps to survive the
    # compressed texture. Leave the original unrelated samples intact.
    orm=np.rint(orm/[16,9,12])*[16,9,12]
    relief=np.rint(normal[:,:,:2]*16)/16
    z=np.sqrt(np.maximum(0,1-np.sum(relief*relief,axis=2)))
    for layer,data in ((29,rgb),(28,orm),(30,128+127*np.dstack([relief,z]))):
        tile=Image.fromarray(np.rint(np.clip(data,0,255)).astype('uint8'))
        sheet(a,layer).paste(tile,origin)


def strip(a,key,repack,remove,xyz,norm,uv,data):
    # A duplicate last column seals the texture seam. Each replacement
    # keeps its provenance and its original outward winding.
    v,n,t,f=data
    ids=np.arange(xyz.size//3).reshape(xyz.shape[:2])+len(v)
    p,q,r,s=ids[:-1,:-1],ids[1:,:-1],ids[1:,1:],ids[:-1,1:]
    patch=np.stack([p,q,r,p,r,s],axis=-1).reshape(-1,3)
    v=np.vstack((v,xyz.reshape(-1,3)))
    n=np.vstack((n,norm.reshape(-1,3)))
    t=np.vstack((t,uv.reshape(-1,2)))
    first=a.parts[key]['extras']['source_runs'][0]
    assert not remove[first[1]:].any()
    repack(a,key,v,n,t,f,~remove,(first[0],patch))


def throttle(a,sheet,repack,right):
    # Unroll each palm by its own transverse contour. The inclined
    # relief ends at the existing switch cheek and missile release cup.
    xs=([-20,-19.4,-17.85,-12,-5.5,4.5,14,20.2,21.68,22] if right
        else [-23,-22,-20.5,-11,.5,11,14.6,15.5])
    count=30 if right else 17
    top=654+83*right
    for prefix in ('','Rear_'):
        key=prefix+'ThrottleLever_'+('R' if right else 'L')
        v,n,t,f=a.unpack(key)
        palm=(t[:,0]>=1590)&(t[:,0]<1620)&(v[:,1]>40)
        palm&=np.isclose(v[:,0,None],xs,atol=.0002).any(1)
        remove=palm[f].all(1)&(np.ptp(v[f,0],axis=1)>.1)
        assert remove.sum()==(len(xs)-1)*count*2
        ids=np.unique(f[remove])
        rows=np.array([ids[np.isclose(v[ids,0],x)] for x in xs])
        if right:
            # One cheek vertex is welded to an earlier part of the casting.
            error=v[rows[-3],None,1:]-v[rows[-2]][None,:,1:]
            rows[-3]=rows[-3,np.linalg.norm(error,axis=2).argmin(0)]
        assert len(np.unique(rows))==len(xs)*count
        rows=np.c_[rows,rows[:,0]]
        p,d=v[rows],n[rows]
        if right:
            # The outboard end of the original shoulder doubles back on
            # itself by 1.4 mm. Dress that edge into the narrow palm,
            # including the matching corner of the flat closing face.
            cap=np.linalg.norm(v-p[0,22],axis=1)<.001
            assert cap.sum()==2
            p[:3,22,2]=p[:3,23,2]-.10
            v[cap,2]=p[0,22,2]
            dh=np.gradient(p,axis=0)
            dw=np.gradient(p,axis=1)
            d[:4,21:25]=unit(np.cross(dh,dw)[:4,21:25])
        # Two additional sections form a shallow parting groove. The turned
        # shoulder is inside the original envelope and the ends are untouched.
        def blend(data,w):
            return data[-3]*(1-w)+data[-2]*w
        land,groove=blend(p,.42),blend(p,.70)
        radial=unit(blend(d,.7)[:,1:])
        groove[:,1:]-=.23*radial
        left,rightward=blend(d,.42),blend(d,.7)
        left[:,0]+=.32
        rightward[:,0]-=.26
        p=np.concatenate([p[:-2],[land,groove],p[-2:]])
        d=unit(np.concatenate([d[:-2],[left,rightward],d[-2:]]))
        # Develop by arc length. Leave a gutter on both sides of the seam.
        lengths=np.linalg.norm(np.diff(p,axis=1),axis=2).mean(0)
        arc=np.r_[0,np.cumsum(lengths)]
        start=47 if right else 45
        offs=np.r_[np.interp(xs[:-2],[xs[0],xs[-3]],[8,start]),53,57,63,73]
        u,y=np.meshgrid(711+305*arc/arc[-1],top+offs)
        strip(a,key,repack,remove,p,d,np.stack([u,y],axis=-1),(v,n,t,f))
    y,x=np.indices((83,330))
    s=(x-11)%305
    seed=100+right
    # Rub is concentrated on the palm ridge. A darker line follows the
    # cast parting cut. The two different castings age independently.
    mist=field(s,y*2.,12,seed)
    grip=bell((s-134)/68)*bell((y-36)/29)
    grit=field(s,y,1.6,190+seed)
    rim=bell((y-63)/2.8)+.64*bell((y-11)/3.2)
    seam=bell((y-57)/1.95)
    nick=rim*smooth(.25+.48*mist+.48*grit)
    shade=8*grip+4*mist+2*grit+21*rim-62*seam-31*nick
    shade-=24*bell((s-264)/37)
    paint=([154,158,160] if right else [173,169,155])+np.rint(shade/3)[:,:,None]*3
    rough=138-32*grip-21*rim+29*seam+np.rint(mist)*5
    coat(a,sheet,(700,top),paint,rough,19+nick*132,255-85*seam,
         .031*np.rint(grit)-.37*seam-.17*nick)


def die(a,sheet,base,gray,seed):
    # Circular land, reduced rim and thin release line in the skirt.
    # Three dielectric pigments, with a rubbed high point on each control.
    y,x=np.indices((92,92))
    r=np.hypot(x-46,y-46)
    tooth=field(x,y,2.2,seed)
    patch=field(x,y,8.1,seed+1)
    contact=bell((r-34)/6)
    roll=bell((r-29.6)/1.6)
    low=smooth((r-34)/4)
    root=bell(r/19)
    chip=roll*smooth(.05+tooth*.5+patch*.43)
    m=(4*patch+1.8*tooth+22*roll-25*low-22*root+36*chip)
    rgb=gray+np.rint(m/3)[:,:,None]*3
    coat(a,sheet,base,rgb,133+6*np.rint(patch)-40*contact+20*low,17+104*chip,
         255-68*low-47*root,.12*roll-.17*chip+.026*np.rint(tooth))


def socket(a,sheet,v,n,t,f):
    # Owner 20. Recess both cheeks in each radar selector, with the
    # screw below a rolled lip. Preserve the bar's moulded outside seam.
    angle=np.deg2rad(20)
    across=np.array([np.cos(angle),0,np.sin(angle)])
    along=np.array([np.sin(angle),0,-np.cos(angle)])
    y,x=np.indices((90,90))
    u=(x-45)/4
    w=(45-y)/4
    r=np.hypot(u,w)
    chip=smooth(.48*field(u,w,.45,90)+.4)*bell((r-2.03)/.27)
    metal=smooth((1.62-r)*9)
    hexagon=np.maximum(abs(u),.5*abs(u)+.866*abs(w))
    drive=smooth((.82-hexagon)*9)
    ruff=bell((r-1.26)/.19)
    light=119+2*np.rint(field(x,y,3,409))-74*metal-33*drive+48*chip+27*ruff
    coat(a,sheet,(1010,210),light[:,:,None]+[0,3,6],120+43*drive-42*chip,
         25+153*metal,255-51*metal-87*drive,.21*chip-.94*drive+.15*ruff)
    remove=np.zeros(len(f),bool)
    patch=[]
    for side in (-1,1):
        project=v@along*side
        select=((v@across*side)[f]>5.5).all(1)&(np.ptp(project[f],axis=1)>10)&(np.ptp(v[f,1],axis=1)>16)
        ids=np.unique(f[select])
        assert len(ids)==4
        remove|=select
        sort=np.argsort(np.arctan2(v[ids,1]-9,project[ids]))
        corners=ids[sort]
        t[corners]=[1055,255]+4*np.c_[project[corners],9-v[corners,1]]
        base=len(v)
        alpha=np.deg2rad(np.arange(-135,225,45))
        spoke=np.cos(alpha)[:,None]*along*side+np.sin(alpha)[:,None]*[0,1,0]
        axis=unit(across*side+.061*np.array([0,1,0])+.052*along)
        for radius,depth,uvradius,roll in ((2.02,0,8.08,.12),(1.48,.96,5.92,.88)):
            p=spoke*radius+[0,9,0]
            u=p@along
            h=(p[:,1]-2.48)/16.44
            edge=(1-h)*6.91*(1-.081*u/9.68)+h*5.88*(1-.081*u/9.68)
            p+=np.outer(edge-depth,across*side)
            v=np.vstack((v,p))
            n=np.vstack((n,unit(axis-roll*spoke)))
            t=np.vstack((t,[1055,255]+uvradius*np.c_[np.cos(alpha),-np.sin(alpha)]))
        for j in range(4):
            low,high=corners[j],corners[(j+1)%4]
            i=base+2*j
            patch.extend([(low,high,i+1),(low,i+1,i),(high,base+(2*j+2)%8,i+1)])
        for j in range(8):
            i,k=base+j,base+(j+1)%8
            patch.extend([(i,k,k+8),(i,k+8,i+8)])
        for j in range(1,7):
            patch.append((base+8,base+8+j,base+9+j))
    return v,n,t,remove,np.array(patch)


def skirt(a,key,base,repack,sheet):
    v,n,t,f=a.unpack(key)
    # The deck and the crown establish the original planes. The old
    # cylindrical wall becomes a stepped profile under the rolled edge.
    wall=(v[f,1]<.01).any(1)
    h=v[f[wall],1].max()
    skirt=wall|(abs(v[f,1]-h)<.001).all(1)
    ring=np.unique(v[f[wall]][np.isclose(v[f[wall],1],h)],axis=0)
    ring=ring[np.argsort(np.arctan2(ring[:,2],ring[:,0]))]
    assert len(ring) in (18,20) and wall.sum()==len(ring)*2
    r=np.linalg.norm(ring[0,[0,2]])
    radial=ring.copy()
    radial[:,1]=0
    radial=unit(radial)
    rings=[(0,.989,-.14,37),(h-.49,1,.36,32),(h,1-.41/r,1.84,29)]
    p=np.array([radial*r*k+[0,y,0] for y,k,_,_ in rings])
    d=unit(np.array([radial+[0,s,0] for _,_,s,_ in rings]))
    uv=np.array([base+np.array([46,46])+radial[:,[0,2]]*u for _,_,_,u in rings])
    # The final row is also the new boundary of the original flat deck.
    idx=np.unique(f[skirt&~wall])
    assert not np.isin(idx,f[~skirt]).any()
    v[np.ix_(idx,[0,2])]*=1-.41/r
    t[idx]=base+np.array([46,46])+unit(v[idx][:,[0,2]])*29
    axis=np.arange(len(ring)+1)%len(ring)
    p,d,uv=p[:,axis],d[:,axis],uv[:,axis]
    ids=np.arange(p.size//3).reshape(p.shape[:2])+len(v)
    a0,b,c,e=ids[:-1,:-1],ids[1:,:-1],ids[1:,1:],ids[:-1,1:]
    patch=np.stack((a0,b,c,a0,c,e),axis=-1).reshape(-1,3)
    if key=='radar_range_knob':
        v,n,t,remove,extra=socket(a,sheet,v,n,t,f)
        wall|=remove
        patch+=len(v)-ids.min()
        patch=np.vstack((patch,extra))
    repack(a,key,np.vstack([v,p.reshape(-1,3)]),np.vstack([n,d.reshape(-1,3)]),
           np.vstack([t,uv.reshape(-1,2)]),f,~wall,('F-2 hardware',patch))
    # Shared accessors serve all four radar selectors and ten rheostats.
    first=a.parts[key]
    for mesh in a.doc['meshes']:
        for prim in mesh['primitives']:
            if prim['indices']==first['indices']:
                assert prim['attributes']==first['attributes']
                prim['extras']['source_runs'][0][1]=first['extras']['source_runs'][0][1]


def palms(a,sheet):
    # Radar hand controller. A separate die holds the ACQ inlay. Preserve
    # its registration and every wheel-pocket shoulder. Project obliquely
    # across the shoulder and palm. Keep the stroke away from all lettering.
    for station in ('Pilot_Panels','Instructor_Panels'):
        v,n,t,f=a.unpack(station)
        use=(t[:,0]>=1142)&(t[:,0]<=1147)&(t[:,1]>=182)&(t[:,1]<=191)
        assert use[f].all(1).sum()==522 and not use[f[~use[f].all(1)]].any()
        x,y,z=(v[use]+[384,480,194]).T
        t[use,0]=88.09276309+1.82772443*x+.09779007*z-.60701400*y
        t[use,1]=732.81960016+1.23261884*z-.73983286*y+.26153161*x
        assert (t[use]>[10,656]).all() and (t[use]<[167,817]).all()
        # Check the actual float32 export followed by UE half precision.
        def area(uv):
            p,q,r=uv[f[use[f].all(1)]].transpose(1,0,2)
            return (q-p)[:,0]*(r-p)[:,1]-(r-p)[:,0]*(q-p)[:,1]
        T=t.astype('float32')
        assert (area(T)*area(T.astype('float16').astype(float))>0).all()
        a.put(station,v,n,t,f)
    y,x=np.indices((169,163))
    pressure=bell((x-87)/61)*bell((y-54)/39)
    edge=bell((abs(x-81)-53)/4)*bell((y-79)/56)
    grain=field(x,y,1.45,210)
    flake=edge*smooth((field(x,y,7.8,182)+grain-.94)*.93)
    light=26+np.rint((4*pressure+2*grain+8*edge+82*flake)/3)*3
    coat(a,sheet,(8,652),light[:,:,None]+[0,2,5],142-42*pressure-38*flake,26+88*flake,
         255-23*bell((y-145)/24),.049*np.rint(grain)-.17*flake)


def switches(a,sheet):
    # All the slender MS24523 bats use a single stream. The two sleeved
    # boost controls retain their dedicated geometry and original finish.
    key='pitch_damper_sw'
    v,n,t,f=a.unpack(key)
    t[:,0]=166+(t[:,0]-142)*11
    t[:,1]=93+v[:,1]*3.24+(t[:,1]-10)*.72
    a.put(key,v,n,t,f)
    y,x=np.indices((89,80))
    y=(y-20)/3.24
    shoulder=bell((y-14.4)/1.6)
    base=smooth((6-y)/6)
    buff=smooth((y-5)/10)
    color=125+34*buff+29*shoulder-62*base+5*np.rint(field(x,y,4,92))
    rough=113-37*buff-13*shoulder+18*base
    coat(a,sheet,(146,76),color[:,:,None]+[1,3,5],rough,201+33*shoulder,
         255-64*base,np.zeros_like(color))


def plates(a,sheet):
    # Individual F-2 lightplates, including the instructor's separate
    # lighting bank. These are the installed face bounds in chart pixels.
    # Restrict each change to untouched paint. Screw impressions, ink,
    # relief, hazards and light emission keep the original samples.
    faces=[(378,457,785,747),(378,765,785,973),(378,990,785,1198),
           (8,213,337,381),(8,397,337,698),(8,713,337,815),
           (8,903,337,1292),(377,1628,706,2017)]
    color,orm=sheet(a,5),sheet(a,4)
    albedo,finish=[np.array(p.getpalette()).reshape(-1,3) for p in (color,orm)]
    def nearest(palette,values):
        diff=palette[:,None,:]-np.array(values)
        return np.argmin(np.sum(diff*diff,axis=2),axis=0).astype('uint8')
    ink=nearest(albedo,[(20,22,24),(25,28,31),(28,30,33),(34,36,39),
                        (42,45,49),(57,60,64),(72,76,80)])
    spec=nearest(finish,[(223,148,6),(255,162,6),(255,148,6),
                         (255,133,6),(255,112,6),(255,105,6)])
    for seed,rect in enumerate(faces):
        u,v,w,h=rect
        c,r=[np.array(pic.crop(rect)) for pic in (color,orm)]
        y,x=np.indices(c.shape)
        px,py=np.minimum(x,w-u-1-x),np.minimum(y,h-v-1-y)
        edge=np.minimum(px,py)
        # The panel corners fasten on two different drilling pitches.
        pitch=(w-u)/146.05
        radius=np.hypot(px/pitch-3.1,py/pitch-12.7)
        land=bell((radius-6.2)/1.18)
        bed=bell((edge-1.45*pitch)/(.79*pitch))
        mottling=field(x,y,19,91+seed)
        rubbed=smooth(.44+.47*mottling+.27*field(x,y,2.4,249+seed))
        roll=bell((edge-.4*pitch)/(.53*pitch))*rubbed
        chip=roll*smooth((field(x,y,1.4,117+seed)-.32)*1.5)
        thumb=bell((px/pitch-24)/12)*smooth(mottling-.3)
        wear=27*roll+30*chip+6*thumb-8*bed-16*land
        mask=(c==ink[2])&(r==spec[2])
        c[mask]=ink[np.digitize(wear[mask],[-5,-2,3,8,20,34])]
        r[mask]=spec[np.digitize(wear[mask],[-6,-2,2,6,15])]
        for pic,tile in ((color,c),(orm,r)):
            pic.paste(Image.frombytes('P',(w-u,h-v),tile.tobytes()),rect)


def apply(a,sheet,repack):
    for hand in (False,True):
        throttle(a,sheet,repack,hand)
    palms(a,sheet)
    switches(a,sheet)
    plates(a,sheet)
    for i,key in enumerate(('radar_range_knob','ale40_chaff_knob','ale40_flare_knob',
                            'rudder_trim_knob','lighting_console_knob','canopy_defog_knob','cabin_temp_knob')):
        base=np.array([8+105*i,526])
        die(a,sheet,tuple(base),[58,61,65] if i in (3,4) else [116,119,123],111+i)
        skirt(a,key,base,repack,sheet)
