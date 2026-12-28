# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Engine start pushbuttons and flap indication windows, both stations.

Owner 16 informs the turned black pushbutton and owner 07 the satin
edge around the flap barrel. Visible radii and the finish inferred.
Retain the P-11 attachment, swept pentagon, legends and bearing seats.
Millimetres in the axis frame of each part.
"""
import numpy as np
from PIL import Image
from generate import unit
from land_stock import zip_sectors
from patina import vacant
from quadrants import Batch,join,F
from tread import bell,smooth
import turning


def coat(a,sheet):
    vacant(a,F,832,224,96,128)
    y,x=np.indices((128,96))+.5
    r=np.hypot(x-48,y-85)
    face=y>43
    # Circumferential break between bezel and button, slight handling
    # sheen at the centre. No directional scratches on a shared chart.
    along=[5,10,15,19,21,23,25,28,30,31,33,35,42]
    def paint(stops):
        return np.interp(y,along,stops)
    gloss=1-smooth((r-11)/15)
    groove=bell((r-23)/1.4)
    turn=bell((r-26.2)/2.3)
    land=bell((r-32)/2.2)
    base=np.where(face,22+3*gloss-7*groove+6*turn+2*land,
                  paint([18,24,28,27,31,28,16,13,22,25,27,26,26]))
    rough=np.where(face,122-26*gloss-20*turn+28*groove,
                   paint([137,109,93,111,113,115,148,152,102,96,88,103,104]))
    ao=np.where(face,255-50*groove,paint([144,221,249,255,255,219,146,122,241,255,255,255,255]))
    orm=np.stack([ao,rough,0*x+4],axis=2)
    rgb=base[:,:,None]+[0,1,4]
    dy,dx=np.gradient(np.where(face,.16*turn-.24*groove,0.))
    normal=128+127*unit(np.stack([-dx,dy,np.ones_like(dx)],axis=2))
    for i,p in ((29,rgb),(28,orm),(30,normal)):
        sheet(a,i).paste(Image.fromarray(np.rint(p).clip(0,255).astype('uint8')),(832,224))


def starter(radius):
    # The seat and enclosed toe retain the reach of the old part.
    # Move from the sliding land to a sloping flange, then a small
    # raised plunger. The highest point stays at 6 mm over the pivot.
    rings=[(14,1.,0,4.,6),(24,1.,2.18,30.,17),
           (18,.651,3.94,30.,27),(18,.584,5.83,56.,35)]
    points=[]
    faces=[]
    start=0
    for i,(count,r,z,beta,row) in enumerate(rings):
        a=np.linspace(0,2*np.pi,count+1)
        direction=np.c_[np.cos(a),0*a,-np.sin(a)]
        direction[-1]=direction[0]
        phi=np.deg2rad(beta)
        p=direction*(r*radius)+[0,z,0]
        n=direction*np.cos(phi)+[0,np.sin(phi),0]
        t=[840,224]+np.c_[np.linspace(0,80,len(p)),0*a+row]
        points.append(np.c_[p,n,t])
        if i:
            before=rings[i-1][0]
            for tri in zip_sectors(before,count):
                faces.append([start+j-(0 if side else before+1) for side,j in tri])
        start+=count+1
    wall=np.vstack(points)
    contour=wall[-count-1:-1,:3]
    cap=np.vstack([contour,[0,6.,0]])
    touch=unit(cap*[.055,0,.055]+[0,1,0])
    die=[880,309]+cap[:,[0,2]]*(32/(radius*r))
    k=np.arange(count)
    cover=cap,touch,die,np.c_[k,(k+1)%count,count+0*k]
    root=wall[:14,:3]
    k=np.arange(1,13)
    back=root,np.tile([0.,-1,0],(14,1)),[880,232]+root[:,[0,2]]*[3.6,.58],np.c_[0*k,k+1,k]
    return join((*np.split(wall,[3,6],axis=1),np.asarray(faces)),cover,back)


def starters(a):
    from wheel_backs import separate
    for suffix,radius in (('',8.15),('_001',9.)):
        keys=[('engine_start_'+s+'_btn'+suffix,F) for s in 'lr']
        if suffix:
            # Anti-G has its own paint but shared the instructor starter
            # body. It must keep all of its original vertex streams.
            separate(a,keys,[('anti_g_test_btn',F),('Rear_anti_g_test_btn',F)])
        batch=Batch(a,keys[0])
        assert len(batch.f)==68
        assert abs(np.linalg.norm(batch.v[:,[0,2]],axis=1).max()-radius)<.001
        piece=starter(radius)
        batch.replace(batch.keep.copy(),piece,0)
        batch.end()


def window_mouth():
    # The 18 x 9.36 mm face is slightly larger than the sight opening.
    # A short angled throat exposes the selected face from the eye box
    # while clearing the drum even between detents. Both molded lands
    # have five chords round each corner with tangent ends.
    c=turning.circle(32)
    def contour(west,east,lower,upper,radius,z):
        pts=[[east,0]]
        for j,(x,y) in enumerate(((east,upper),(-west,upper),(-west,-lower),(east,-lower))):
            corner=np.array([x,y])-radius*np.sign([x,y])
            phi=np.linspace(j,j+1,6)*np.pi/2
            pts.extend(corner+radius*np.c_[np.cos(phi),np.sin(phi)])
            if j in (0,2):
                for u in (.5,0,-.5):
                    pts.append([(east-west)*.5+(1 if j==0 else -1)*u*((east+west)*.5-radius),y])
            elif j==1:
                pts.append([-west,0])
        return np.c_[pts,np.full(32,z)]
    a=contour(7.86,9.22,4.02,5.16,2.24,9.39)
    b=contour(7.67,8.69,3.60,4.51,1.81,8.22)
    assert np.linalg.norm(a[:,:2],axis=1).max()<9.84
    return c*10.05+[0,0,9.39],a,b


def rim_strip(outer,inner):
    # Connect by meridian and use genuine edges at each of the four
    # curved corners. The hem is closed exactly at positive X.
    phase=[np.unwrap(np.arctan2(x[:,1],x[:,0])) for x in (outer,inner)]
    i=j=0
    for k in range(64):
        a,b=i%32,32+j%32
        if j==32 or (i<32 and phase[0][i]+phase[0][(i+1)%32]+(2*np.pi if i==31 else 0)
                     <=phase[1][j]+phase[1][(j+1)%32]+(2*np.pi if j==31 else 0)):
            i+=1
            yield [a,i%32,b]
        else:
            j+=1
            yield [a,32+j%32,b]


def window(a,seat,centre):
    k=seat+'_Panels',F
    v,n,t,f=a.unpack(k)
    q=v-centre
    r=np.hypot(q[:,0],q[:,1])
    z=q[:,2]
    inside=(r<13.01)&(z>1.948)&(z<9.56)
    oxide=(abs(t[:,0]-1112)<3)&(abs(t[:,1]-186)<6)
    rim=(inside&oxide)[f].all(1)&(z[f].max(1)>3.)
    assert 155<=rim.sum()<=260,(seat,rim.sum())
    # Restore the complete tapered outside. Do not let a long lower
    # chord close over the corners of the pentagonal indication drum.
    # The fixed back opens out early, leaving room for an 18 x 15.92
    # mm wheel at any indication. Both plate faces retain their depth.
    profile=[(13,1.95,4),(12.2,8.65,23),(11.5,9.55,68),
             (10.05,9.55,116),(10.05,8.65,182),(12.37,6.15,202),(12.37,1.95,180)]
    lip=turning.solid([32,36,36,32,32,24,24],profile,centre,[1110,182])
    # Re-cut the stepped rectangular opening and retain the edges that
    # limit the sightline to the adjacent detent. Match the 32 land
    # positions on the surrounding seat. The inner return is asymmetric.
    mask=(inside&(t[:,0]>1069)&(t[:,0]<1075)&(r<10.06)&(z>=8.56))[f].all(1)
    assert 72<=mask.sum()<=128,(seat,mask.sum())
    rim32,top,bottom=window_mouth()
    raw=np.vstack([rim32,top,bottom])
    tangent=np.roll(top+bottom,-1,axis=0)-np.roll(top+bottom,1,axis=0)
    inward=unit(np.cross(top-bottom,tangent))
    normal=np.vstack([unit(rim32*[.005,.005,0]+[0,0,1]),
                      unit(.19*inward+[0,0,1]),unit(inward)])
    uv=[1070,10]+np.c_[3*(np.arange(96)%2),4*(np.arange(96)//32)]
    shape=np.vstack([list(rim_strip(rim32,top)),32+turning.band(32,32)])
    aperture=raw+centre,normal,uv,shape
    turning.insert(a,k,[('Black oxide steel',rim,lip),('SATIN_BLACK_PHENOLIC',mask,aperture)])


def apply(a,sheet,repack):
    coat(a,sheet)
    starters(a)
    window(a,'Pilot',[-288,-166,-701.95])
    window(a,'Instructor',[-244,-284,-701.95])
