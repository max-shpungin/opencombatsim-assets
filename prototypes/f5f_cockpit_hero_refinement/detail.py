# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Contact and fitted control caps on the installed subassemblies."""
import numpy as np
from PIL import Image
from tread import smooth, field, bell, indexed


def pedals(a,sheet):
    # 138 mm cast toe plate. Maintain the embossed emblem underneath.
    y,x=np.indices((816,752))
    u=(x-376)/5.32
    v=(807-y)/5.39
    edge=(68.9-abs(u))
    rub=bell((v-8.3)/5.8)*smooth((67-abs(u))/17)
    roll=bell((v-7.3)/1.35)
    side=bell((edge-2.2)/2.2)*smooth((v-16)/16)
    nick=field(u,v,1.35,418)
    touch=field(u,v,12,19)
    toe=bell((v-49)/54)*bell((u+6)/49)
    band=bell((v-22)/3.9)
    # The raised NORTHROP casting is shared across the four toe webs.
    # Keep a broad burnished field. Individual boot scuffs live on the
    # four heel charts and must never be stamped through the same letters.
    shine=8*toe+rub*(32+9*touch)+26*roll-19*band+side*(25+8*touch)
    tint=shine+np.maximum(0,side+rub)*nick*5
    tint-=17*bell(edge/4)+11*bell((v-149)/16)+10
    # One shared rolled edge serves all four shoes. Do not repeat a
    # distinctive chip on all four. Carry narrow brushed metal along the
    # actual bend, with a satin return beneath and a dark seam at the root.
    blend=smooth((18-v)/3.5)
    land=smooth((67-abs(u))/6)
    grazing=field(u*.13,v,1.2,903)
    sheen=bell((v-7.4)/4.8)*land
    rim=bell((v-7.4)/.74)*land
    rubbed=bell((u-5)/48)*bell((v-7.4)/7.1)
    grade=smooth((touch+1.1)/2.6)
    # The boot polishes the centre of the bead to silver. Leave a
    # darker painted shoulder and carry a narrow satin edge round its turn.
    track=bell((v-7.8+.42*touch)/2.35)*bell((u-1)/44)
    shade=76+17*land+34*sheen+22*rubbed+42*track+6*rim+3*grazing+5*grade-32*bell((v-14.4)/1.25)
    shade=np.minimum(181,shade)
    height=.25*rim-.19*bell((v-14)/1.4)+.01*grazing
    dv,du=np.gradient(height)
    normal=128+127*np.stack([-du,-dv,np.ones_like(du)],axis=-1)/np.sqrt(1+du*du+dv*dv)[:,:,None]
    for layer in (21,22,23):
        pic=sheet(a,layer)
        q=np.array(pic.crop((0,256,752,1072)).convert('RGB')).astype(float)
        if layer==23:
            top=shade[:,:,None]+[0,5,8]
            q+=np.rint(tint/4)[:,:,None]*4
        elif layer==22:
            top=np.stack([205+50*land,162-52*sheen-16*track+7*grade,43+57*sheen+9*grade],axis=-1)
            q[:,:,1]-=np.rint((.85*shine+7*toe)/6)*6
            q[:,:,2]+=np.rint(shine/7)*7
        else:
            top=normal
        q=np.rint(q+(top-q)*blend[:,:,None])
        indexed(pic,np.clip(q,0,255).astype('uint8'),0,256)

    # Continuous alloy across the toe hinge. Resolve the machined end
    # grooves and the polished contact band separately from the toe plate.
    # The previous uniform swatch is still needed by the fixed brackets.
    y,x=np.indices((280,128))
    u=(y-139.5)*148.9/254
    theta=(x-11.5)*np.pi/52
    c,s=np.cos(theta),np.sin(theta)
    grain=field(u*.4,c*16,2.3,163)
    land=smooth((70-abs(u))/8)
    wear=(.58+.42*bell(u/47))*land
    rim=bell((abs(u)-71.5)/1.5)
    groove=bell((abs(u)-68.6)/.72)
    tone=85+31*wear+12*c+26*rim-48*groove+grain*1.6
    slope=16*(abs(u)-68.6)*groove*np.sign(u)
    for layer in (21,22,23):
        pic=sheet(a,layer)
        if layer==23:
            band=tone[:,:,None]+[0,5,8]
        elif layer==22:
            band=np.stack([254-41*groove,152-30*wear+3*grain+27*groove,84+46*wear+33*rim],axis=-1)
        else:
            band=np.stack([128+0*c,128+slope,255-.004*slope**2],axis=-1)
        indexed(pic,np.clip(np.rint(band),0,255).astype('uint8'),192,1088)
    for prefix in ('Front','Rear'):
        for side in ('l','r'):
            key='Brake_'+prefix+'_'+side,'E3_shell_Paint_PBR'
            v,n,t,f=a.unpack(key)
            wall=(abs(abs(v[:,0])-74.45)<.001)&(abs(np.hypot(v[:,1],v[:,2])-11)<.001)
            wall&=abs(abs(t[:,1]-128)-119)<.01
            assert wall.sum()==42 and wall[f].all(1).sum()==40 and wall[f].sum()==120
            t[wall]=(t[wall]-[1033,9])*[104/238,254/238]+[204,1101]
            a.put(key,v,n,t,f)


def ribbons(a):
    # One gentle garment twist per shoulder. Taper at the buckle, adjuster
    # and roller so neither the anchorage nor the ends of the tape move.
    for rear,seat in enumerate(['EjectionSeat_Front','EjectionSeat_Rear']):
        key=seat,'Northrop_Albedo_PBR'
        v,n,t,f=a.unpack(key)
        x,y,z=v.T
        tape=(t[:,0]>640)&(t[:,0]<1024)&(t[:,1]>1024)
        use=tape&(y>410)&(y<570)&(abs(x)<140)
        factor=np.sin(np.pi*np.clip((y-410)/160,0,1))**2
        side=np.sign(x)
        amt=np.where(use,factor,0)
        # A slight longitudinal roll breaks the even highlight on the tape.
        angle=side*amt*(.16+.05*side*(-1)**rear)
        dx=x-side*(74-10*(y-410)/160.)
        v[:,2]+=np.sin(angle)*dx+amt*(4.2+2.9*side*(-1)**rear)
        v[:,0]+=amt*np.sin((y-410)/35+.8*rear)*2.3
        v[:,0]+=side*amt*(2.6+side*1.4)
        sn,cs=np.sin(angle),np.cos(angle)
        n[:,0],n[:,2]=cs*n[:,0]-sn*n[:,2],sn*n[:,0]+cs*n[:,2]
        a.put(key,v,n,t,f)

def ramp(a,sheet,i,colors,response):
    # Use the small F2 chart swatches as coordinates along the contact
    # gradient. The quadratic residue disambiguates equal-level triangles
    # after UE half conversion. Each facet keeps three distinct corners.
    u=1590+46*i
    y=np.arange(252)
    alpha=np.clip((y-14)/210,0,1)
    for layer,knots in ((29,colors),(28,response)):
        lines=np.stack([np.interp(alpha,np.linspace(0,1,len(k)),k) for k in zip(*knots)],axis=1)
        patch=np.repeat(np.rint(lines)[:,None,:],44,axis=1)
        sheet(a,layer).paste(Image.fromarray(patch.astype('uint8')),(u-10,334))
    sheet(a,30).paste((128,128,255),(u-10,334,u+34,586))
    def assign(t,use,level):
        _,index=np.unique(t[use],axis=0,return_inverse=True)
        index=index.ravel()
        assert index.max()<7
        t[use,0]=u+index*4
        t[use,1]=342+2*((index*index)%7)+14*np.rint(np.clip(level[use],0,1)*15)
    return assign


def levers(a,sheet):
    alloy=ramp(a,sheet,0,[(62,62,58),(133,131,121),(167,164,153),(205,201,189)],
               [(168,179,27),(241,130,18),(255,93,44),(255,79,92)])
    oxide=ramp(a,sheet,1,[(10,11,12),(35,34,34),(74,73,71)],
               [(143,162,7),(242,122,9),(255,78,17)])
    for prefix in ('','Rear_'):
        for side in ('L','R'):
            key=prefix+'ThrottleLever_'+side,'F2_Finishes'
            v,n,t,f=a.unpack(key)
            x,y,z=v.T
            casting=(t[:,0]>=1765)&(t[:,0]<1773)
            root=smooth((y-35)/31)
            grip=bell((y-83)/20)*bell((z+1)/24)
            crown=smooth((y-79)/22)
            seam=bell((z-19)/2.8)*smooth((y-46)/15)
            polish=.27+.25*root+.16*grip+.14*crown-.24*seam
            polish+=.095*np.sin(.25*x+.086*y)*np.sin(z*.21)-.14*bell((y-51)/3.7)
            alloy(t,casting,polish)
            a.put(key,v,n,t,f)
        for name in ('speed_brake_switch','microphone_button'):
            key=prefix+name,'F2_Finishes'
            v,n,t,f=a.unpack(key)
            x,y,z=v.T
            level=smooth((x-x.min())/np.ptp(x))
            use=(t[:,0]>1100)&(t[:,0]<1108)
            oxide(t,use,.11+.45*level+.30*level**4+.11*n[:,1])
            a.put(key,v,n,t,f)
    # Localized wear on the throttle escutcheon. Preserve the printed ink.
    pic=sheet(a,17)
    tile=pic.crop((1080,24,1832,1000)).convert('RGB')
    p=np.asarray(tile).astype(float)
    y,x=np.indices(p.shape[:2])
    flat=(p[:,:,0]>54)&(p[:,:,0]<111)
    border=np.minimum.reduce([x-10,724-x,956-y])
    top=bell((np.hypot(x-323,y-306)-279)/15)*smooth((313-y)/40)
    cloud=field(x,y,48,600)
    n=field(x,y,7,70)
    polished=(bell((border-13)/11)+top)*(.75+.26*cloud)
    hollow=bell((y-316)/88)*bell((x-320)/302)+bell((y-602)/82)*bell((x-292)/292)
    rub=34*polished-37*hollow+4*cloud+3*n
    p[flat]+=np.rint(rub[flat]/5)[:,None]*5
    indexed(pic,np.clip(p,0,255).astype('uint8'),1080,24)
