"""Right trim fittings in the two F-2 cockpits. Dimensions are local mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, radians, tau

import numpy as np
from mathutils import Vector

from .tub_canopy_pedals import Batch, GRAY, ALLOY, BLACK, STEEL, SHADOW, RUBBER, GRIP, TRIM


def print_trim(key,x,z,ink,label):
    """Owner 27/30 color breaks and order, original lettering. No aircraft
    calibration inferred. Both correction tables deliberately lack readings.
    """
    dark=(22,24,25)
    if key=='placard':
        ink(x==x,(167,168,159))
        warning=(112,28,20)
        for j,line in enumerate(('CAUTION','UNLOCK WITH PALM DOWN',
                                 'AND THUMB ON TOP','HANDLE CAN SNAP AFT')):
            label(line,0,(150,110,74,38)[j],27 if j else 33,warning)
        for sign,word in [(-1,'CLOSED'),(1,'OPEN')]:
            u=sign*129
            edge=np.minimum(119-abs(x-u),84-abs(z+82))
            ink((edge>=0)&(edge<10),dark)
            for j,s in enumerate(('CANOPY',word,'AND','LOCKED')):
                label(s,u,-29-j*34,26,dark)
            ink((x*sign>=246)&(x*sign<345)&(abs(z+4+.32*(x*sign-247))<8.5),dark)
    elif key=='latch':
        ink(x==x,(213,164,76))
        ink((abs(x)>94)|(abs(z)>100),dark)
        for i,s in enumerate(('CANOPY','LOCK','CHECK')):
            label(s,0,59-i*59,29,dark)
    else:
        # Two independently held inserts, in decimal degrees. Leave a
        # full-height gutter between the FOR/STEER forms on the same tile.
        ink(x==x,(221,218,199))
        for half in range(2):
            u=(1-2*half)*108
            label('COMPASS CORRECTION',0,u+61,24,dark)
            h=z-u+21
            line=(np.abs(h)<66)&(np.abs(x)<340)
            ink(line&((abs(h)>62)|(abs(h)<1.4)|(abs(x)>336)|
                     ((x>-205)&((x+205)%90<3))),(59,66,64))
            label('FOR',-273,u+11,22,dark)
            label('STEER',-273,u-54,22,dark)
            for i in range(6):
                label(f'{30*(i+6*half):03d}',-160+90*i,u+11,24,dark)


def holders(shell):
    """Stamped returns grip the card, without covering a printed heading."""
    shell.group='correction card'
    for i,(yc,zc) in enumerate(((256,-334),(85,-324))):
        # The outboard shoe stands on the liner. Both the black lip and
        # the side rails wrap the edge and return inboard of the card.
        shell.block((434.0,yc,zc),(2.,116,35),SHADOW,axis=0)
        for sgn in (-1,1):
            shell.plate(2,zc-17.4,zc+17.4,[(u,yc+sgn*v) for u,v in
                ((434.9,58),(434.9,60.8),(431.7,60.8),(431.7,53.9),
                 (432.5,53.9),(432.5,58))],BLACK)
            shell.flush_screw((431.7,yc+sgn*57.2,zc+9),0,-1,2.44)
        shell.face(shell.ring([(432.82,yc+y,zc+z) for y,z in
                    ((56.2,-16.2),(-56.2,-16.2),(-56.2,16.2),(56.2,16.2))]),
                   'service',[(u,.5*(1-i+v)) for u,v in
                    ((0,.03),(1,.03),(1,.97),(0,.97))])
        # The side rails capture the inserts. A shallow rolled sill seats
        # the bottom edge. Leave the top open to replace the card.
        shell.plate(1,yc-53.8,yc+53.8,[(a,zc+b) for a,b in
              ((433.16,-17.33),(432.03,-17.33),(432.03,-15.68),(432.59,-15.68),
               (432.59,-16.21),(433.16,-16.21))],ALLOY)
    shell.group='position plates'
    rear=shell.s.seat
    shell.block((434.63,407 if rear else 432,-308 if rear else -313),
                (.74,145 if rear else 161,65 if rear else 78),GRAY,2,0,'placard')
    shell.block((434.63,382 if rear else 354,-423 if rear else -445),
                (.74,43,44),SHADOW,2,0,'latch')
    shell.group='fixed'


def lever(s,mount):
    """T.O. Fig 1-68. The fore/aft stops straddle upright at both seats.
    Keep the existing stations and angular throw. The shorter aft casting,
    bearing diameters and hand contour are inferences, not factory data.
    """
    y,z,length=(496,-398,67) if s.seat else (433,-444,80)
    pivot=(406,y,z)
    ny,nz=cos(radians(22.5)),-sin(radians(22.5))
    gy,gz=y-length*nz,z+length*ny
    mount.group='lever bearing'
    mount.turn((0,y,z),0,[(433.1,20),(426,19.8),(420.9,14.64),
               (418.4,14.11),(418.4,9.86),(414.38,9.86),(414.38,6.13),(404.1,6.13)],
               SHADOW,16,caps=(False,True),bands={4:STEEL,6:STEEL})
    mount.group='fixed'
    handle=Batch(s,'CanopyHandle_'+s.suffix,pivot)
    handle.group='hub'
    facets,q=16,2
    def radial(x,along,across):
        return x,y-nz*along+ny*across,z+ny*along+nz*across
    def journal(x,r):
        return [radial(x,r*cos(tau*i/facets),r*sin(tau*i/facets)) for i in range(facets)]
    # Blind bore over the fixed journal. The end face of the stationary
    # shaft stands clear of the screw pad inside the rotating casting.
    # The centre ring is needed only at the two roots of the lever.
    # Keep both knots in the shell, without an axial seam around the hub.
    left=handle.ring(journal(399.7,14))
    central=journal(406,14)
    near,far=handle.ring((central[q],central[-q]))
    right=handle.ring(journal(412.3,14))
    for i in range(q,facets-q):
        j=i+1
        a,b,c,d=left[i],left[j],right[j],right[i]
        if i==q:
            handle.face([a,b,near],ALLOY)
            handle.face([near,b,c,d],ALLOY)
        elif j==facets-q:
            handle.face([a,b,far],ALLOY)
            handle.face([a,far,c,d],ALLOY)
        else:
            handle.face([a,b,c,d],ALLOY)
    for start,profile in ((left,[(398,12.7)]),
                          (right,[(414,12.7),(414,6.57),(403.53,6.57)])):
        for x,r in profile:
            end=handle.ring(journal(x,r))
            handle.bridge(start,end,ALLOY)
            start=end
        handle.face(end,ALLOY)
    handle.turn((0,y,z),0,[(398,7.2),(396,6.45)],SHADOW,12,caps=(False,True))
    handle.screw((396,y,z),0,-1,5)
    # Share vertices along the opened quadrant with a broad, two-flat
    # flattened section, pressed concave in the slim part of the shank.
    handle.group='shoulder'
    root=right[:q+1]+[near]+[left[i] for i in range(q,-q-1,-1)]+[far]+right[-q:]
    def flat_section(t,w,h):
        return handle.ring(radial(406+u*w,t,v*h) for u,v in
                ((1,0),(.98,.65),(.78,.93),(0,1),(-.78,.93),(-.98,.65),
                 (-1,0),(-.98,-.65),(-.78,-.93),(0,-1),(.78,-.93),(.98,-.65)))
    for t,w,h in ((16.44,6.02,10.03),(21.3,4.23,8.12),(length-17,3.71,7.25),
                  (length-7.3,4.44,8.74)):
        end=flat_section(t,w,h)
        handle.bridge(root,end,ALLOY)
        root=end
    # A rounded blade tip and trapped black ferrule on the inboard face.
    tip=handle.ring(radial(406+u*4.44,length+v*8.74,a*8.74) for u,v,a in
             ((1,.995,0),(.98,.77,.65),(.78,.37,.93),(0,0,1),(-.78,.37,.93),(-.98,.77,.65),
              (-1,.995,0),(-.98,.77,-.65),(-.78,.37,-.93),(0,0,-1),(.78,.37,-.93),(.98,.77,-.65)))
    handle.bridge(root,tip,ALLOY)
    handle.face(tip[:7],ALLOY)
    handle.face(tip[6:]+[tip[0]],ALLOY)
    handle.group='grip'
    handle.turn((0,gy,gz),0,[(403,10.2),(400,11.1),(395,11.1)],SHADOW,16,
                caps=(True,False),bands={1:STEEL})
    # Mild upsweep towards the free end and a thumb flare at the heel.
    rings=[[(x,gy+dy+a*cos(i*tau/16),gz+dz+b*sin(i*tau/16)) for i in range(16)]
           for x,dy,dz,a,b in ((396,0,0,12.3,11.8),(391,0,.5,16.8,15.1),
                  (380,0,1.7,16.4,14.3),(356,-1.8,5.5,14.6,12.6),
                  (341,-3.1,8.6,16.1,14.2),(334,-4.3,10,17.8,15.4),
                  (329,-5,10.6,16.2,14.1),(325,-5.5,11.1,11.4,9.8),
                  (324,-5.6,11.2,7.8,6.7))]
    handle.loft(rings,GRIP)
    handle.turn((324,gy-5.6,gz+11.2),0,[(0,4.43),(-.45,3.76)],
                ALLOY,10,'screw',caps=(False,True))
    obj=handle.emit(('canopy_lever','toggle_2pos',45.,'canopy_latch_heavy','0.0,1.0'))
    obj['ocs_legend']='Locked,Pull aft'
    return obj


def turned(body,axis,center,profile,n=16,last=None):
    """Contoured surface of revolution. Repeat strips at whole facets."""
    from .hardware_finish import band
    before=len(body.faces)
    rings=body.turn(center,axis,[(v,r) for v,r,*_ in profile],
                    ALLOY,n,caps=(False,False))
    for i,(v,r,key,*repeat) in enumerate(profile[:-1]):
        for j,uv in enumerate(band(n,*repeat)):
            body.props[before+i*n+j]=(key,uv,body.group)
    if last is not None:
        body.face(rings[-1],last)
    return rings


def actuator(body,key,kind,axis,extent,sound,stops='0.0,1.0',**details):
    from ocs_mil_std.controls import stamp_ocs_control_extras
    obj=body.emit()
    stamp_ocs_control_extras(obj,body.s.id(key),kind,body.s.seat,axis,extent,stops,sound)
    for k,v in details.items():
        obj['ocs_'+k]=v
    return obj


def breaker(lid,s,offset,sill):
    """Stowed on the moving right rail. Section III Fig 3-1, 01, 02, o04.
    The point is retained in its C bracket. The captive, aft-pulling pin
    has a short inspection stroke. Removal is outside the rigid cockpit.
    """
    x,z=383,sill+14
    from .enclosure import stamped
    lid.group='breaker bracket'
    # Two lands bear on the inner flat, clear of the moving seal lips.
    for y,length in ((318,44),(451,42)):
        stamped(lid,0,413,405,[(offset+y+u*length,z+v) for u,v in
               ((-.5,-4),(.5,-4),(.5,4),(-.5,4))],ALLOY)
        for d in (-1,1):
            lid.flush_screw((405,offset+y+d*(length/2-5),z),0,-1,3.2)
    lid.plate(2,z-7.64,z+7.64,[(u,offset+v) for u,v in
        ((399,440),(405.25,441.5),(405.25,462),(401,459),(402,450))],ALLOY)
    cy=offset+456
    # The channel opens aft between the two returns. Its rounded front
    # end covers the point and the extended back flange meets the pad.
    outline=[(u,cy+v) for u,v in
             ((364,3.9),(367,3.9),(367,4),(368,9),(372,13),(377,15),
              (391,15),(396,12),(399,7),(399,-9),(402,-9),(402,8),
              (400,12),(396,16),(391,18),(377,18),(371,16),(366,12),(364,5))]
    lid.plate(2,z-11,z+11,outline,TRIM)
    # Returned lips above and below the window expose the heel of
    # the shank, as on the right rail in the owner close-up.
    for sign in (-1,1):
        lid.plate(0,364.18,366.82,[(cy+a,z+sign*b) for a,b in
            ((4.1,10.76),(-8.4,10.76),(-11,9.9),(-11,5.3),(-9.4,3.94),
             (.8,3.94),(2.9,3.1),(4.1,.13))],TRIM)
    # Parked shank, polished cheek and old bronze-colored finger flange.
    lid.group='breaker tool'
    lid.plate(0,x-5.25,x+5.25,[(offset+v,z+h) for v,h in
              ((441,-6.22),(451,-5.6),(463,-3.6),(471,0),(463,3.6),
               (451,5.6),(441,6.22))],ALLOY)
    turned(lid,1,(x,offset,z),[(444,8,'bronze'),(443,16.82,'bronze'),
           (441,18,'bronze'),(438,18,'bronze'),(435.4,13.35,'bronze'),
           (435.4,11.12,'diamond',4),(412,11.12,'diamond',4),(388,11.12,'diamond',4),
           (364,11.12,'diamond',4),(340,11.12,'diamond',4),(318.6,11.12,GRIP),
           (316,12.18,GRIP),(314,11.33,SHADOW),(314,4.5,SHADOW),
           (330.2,4.5)],last=BLACK)
    # Drilled tab and sliding pin. The socket continues into the butt,
    # and both the ring and the sloping shoulder remain clear of the tab.
    lid.group='breaker retainer'
    lid.block((397,offset+307,z),(17.3,4,12),TRIM,axis=1)
    turned(lid,1,(x,offset,z),[(304,4.39,ALLOY),(304,8.45,ALLOY),
        (310,8.45,ALLOY),(310,4.39,SHADOW),(304,4.39)],12)
    anchor=(x,offset+301,z)
    pin=Batch(s,'BreakerPin_'+s.suffix,anchor,lid)
    # The knurled pull leads into a captive split ring.
    turned(pin,1,anchor,[(27.6,3.78,STEEL),(.3,3.78,STEEL),
        (.3,6.29,'grip_rib',3),(-6.26,6.29,STEEL),(-7.22,5.17)],12,last=STEEL)
    rows=[]
    for j in range(17):
        t=j*tau/16
        rows.append([(x+u,offset+285.5+r*cos(t),z+r*sin(t))
                     for u,r in ((-.86,9.68),(.86,9.68),(1.36,8.13),(0,7.11),(-1.36,8.13))])
    pin.loft(rows,STEEL,cap=False)
    lid.group='fixed'
    return pin


def release_pin(pin):
    obj=actuator(pin,'canopy_breaker_pin','momentary','y',0.,'locking_toggle_pull',
                 travel_mm=-12.,legend='Stowed,Pull pin')
    return obj


def vacant_mount(frame,y,height,width,crown):
    """Fig 1-65 item 4, spare socket seated on the actual frame chord.
    Both indicated locations are modeled empty. Dimensions are inferred.
    """
    from .tub_canopy_pedals import landing
    frame.group='spare light socket'
    a,b=[landing(width,crown,i,40,0) for i in (2,3)]
    face=min(a[0],b[0])-6.5
    h=height+(a[1]+b[1])/2
    pad=[(u,height+v) for u,v in [(a[0]+.16,a[1]),(b[0]+.16,b[1])]]
    pad.extend(((face,h+11.7),(face,h-11.7)))
    frame.plate(1,y-5.83,y+5.83,pad,TRIM)
    for sgn in (-1,1):
        frame.flush_screw((face,y,h+sgn*9.1),0,-1,2.24)
    frame.turn((face,y,h),0,[(0,7.46),(-4.93,7.46),(-7.4,6.84),(-7.4,5.28),(-.7,5.28)],
               ALLOY,12,SHADOW,caps=(False,True),bands={2:STEEL,3:SHADOW})
    frame.group='fixed'


def stow(shell):
    """The supply coil is anchored at two fixed fittings. The swivel
    bearing accepts a radial feed. No cord end follows a free hand.
    """
    from .enclosure import conduit,stamped
    y,z=-109,-347
    s=shell.s
    shell.group='utility bracket'
    pad=[(y+d,h) for d,h in ((-40,-320),(-40,-382),(-33,-391),
            (34,-391),(39,-385),(39,-321))]
    stamped(shell,0,435,430,pad,TRIM)
    for d,h in ((-32,-330),(31,-331),(-32,-382),(31,-382)):
        shell.flush_screw((430,y+d,h),0,-1,3)
    # Silver socket, pin, and dark boot below the stationary trunnion.
    turned(shell,0,(0,y,z),[(430,17,SHADOW),(426,17,ALLOY),(421,10,'lamp'),
           (408.2,10,STEEL),(408.2,4.81,STEEL),(402,4.81)],last=STEEL)
    shell.turn((415,y,z),2,[(-8.4,4.9),(-12.55,4.4),(-15.66,3.68)],
               RUBBER,8,caps=(False,True))
    # Fig. 1-65 and owner 32. Both ends are by the lamp, with the coil
    # hanging in a U below it. The rear fitting is on the liner, clear
    # of the tilt arc and of the console shelf.
    shell.turn((435,y-63,-356),0,[(0,9.8),(-9.4,9.1),(-13.9,5.2),(-16,4.33)],
               SHADOW,12,caps=(False,True),bands={1:STEEL})
    shell.group='extension cord'
    path=[(415,y,-361),(415,y,-365.76)]
    # Carry the helix along vertical legs joined by a tangent semicircle.
    # Ease its radius into the two straight strain reliefs.
    radius=31.5
    lead=41.
    half=lead+tau*radius/4
    count=15*7
    for j in range(count+1):
        arc=2*half*j/count
        t=max(0.,min(tau/2,(arc-lead)/radius))
        u=y+radius*(cos(t)-1)
        z0=-369-min(arc,lead,2*half-arc)-radius*sin(t)
        a=tau*j/7
        r=5.55*min(1.,j/3.6,(count-j)/3.6)
        path.append((415+r*cos(a),u+r*sin(a)*cos(t),z0-r*sin(a)*sin(t)))
    path.extend(((415,y-63,-364),(415.45,y-63,-359.55),
                 (416.36,y-63,-357.31),(417.88,y-63,-356),(421,y-63,-356)))
    conduit(shell,path,2.06,RUBBER,4,round_wire=True)
    shell.group='fixed'

    # Cast head, sleeve and blind socket run through a common X pivot.
    # The lamp remains stowed throughout the inferred +/-23 degree arc.
    x=385
    origin=(x,y,z)
    body=Batch(s,'UtilityLight_'+s.suffix,origin)
    turned(body,1,origin,[(-26.6,5.9,SHADOW),(-32.42,5.9,STEEL),
          (-32.42,10.22,SHADOW),(-26.32,10.22,'lamp'),
          (-26.32,14.41,'lamp',4),(-24.1,15.32,'lamp',4),(21.88,15.32,'lamp',4),
          (23.46,14.83,TRIM),(23.46,10.57,SHADOW),(29,10.57)],last=SHADOW)
    turned(body,0,(0,y,z),[(397,8,'lamp'),(405,8.57,ALLOY),(407.7,8.57,STEEL),
           (407.7,5.36,STEEL),(401.36,5.36)],12,SHADOW)
    obj=actuator(body,'utility_light_tilt','axis_lever','x',46.,'axis_mechanical',
                 legend='Down,Up',rest=.5)
    # Ring at the rear carries the dimmer. The centre pushbutton is
    # independent and passes all the way into the stationary barrel.
    tail=Batch(s,'UtilityDimmer_'+s.suffix,(x,y-29,z),body)
    turned(tail,1,origin,[(-26.73,10.7,ALLOY),(-26.73,12.37,'grip_rib',4),
           (-33.52,12.37,BLACK),(-34.68,11.16,SHADOW),(-34.68,5.98,ALLOY),
           (-32.86,5.98,ALLOY),(-32.86,10.7,SHADOW),(-26.73,10.7)])
    tail.turn((x,y-34.68,z+8.48),1,[(0,1.22),(-.21,1.22)],'lamp',8,caps=(False,True))
    actuator(tail,'utility_light_intensity','rotary','y',250.,'rotary_smooth',
             rest=0.,shape_rest=0.,direction=1)
    key=Batch(s,'UtilityPress_'+s.suffix,(x,y-34.68,z),body)
    turned(key,1,origin,[(-29,5.45,STEEL),(-36.51,5.45,'lamp'),
           (-38,4.48)],16,'lamp')
    actuator(key,'utility_light_btn','momentary','y',0.,'pushbutton_momentary',
             travel_mm=1.87)
    # Forward lens cap. A contrasting index moves across four distinct
    # beam samples. The order, angles and beam profiles are inferences.
    cap=Batch(s,'UtilityLens_'+s.suffix,(x,y+30,z),body)
    turned(cap,1,origin,[(29.52,11.12,BLACK),(24.08,11.12,ALLOY),(24.08,16.98,'grip_rib',4),
           (33.21,16.98,SHADOW),(34.74,15.92,'lamp'),(34.74,13.79,SHADOW),
           (32.43,13.79,'diffuser'),(33.07,6.23)],24,last='reflector')
    for i,face in enumerate(cap.faces):
        k,_,group=cap.props[i]
        if k in ('reflector','diffuser'):
            cap.props[i]=(k,[(.5+(cap.points[j].x-x)/28,.5+(cap.points[j].z-z)/28)
                             for j in face],group)
    cap.turn((x,y+34.74,z+14.85),1,[(0,.95),(.26,.95)],BLACK,8,caps=(False,True))
    actuator(cap,'utility_light_lens','rotary','y',270.,'rotary_detent',
             '0.0,0.3333333333,0.6666666667,1.0',rest=0.,shape_rest=0.,
             legend='Red spot,Red flood,White spot,White flood',
             reflector='Utility reflector',diffuser='Utility diffuser')
    return obj
