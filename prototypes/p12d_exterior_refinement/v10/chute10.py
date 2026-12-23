# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Single-seat chute housing, two guides, attachment and a rigid extraction gauge."""
from math import sin,cos,tau,sqrt,pi
from mathutils import Vector
from f5e_exterior import F5E
from f5e_exterior import fuselage_empennage as hull
from f5e_exterior.fuselage_empennage import SKIN,arch_dims,ease,mix
from shop import X,Y,Z,SIDES,kit,split_sleeve,turn,bolt,paint,cable,block,motion,eye_plate


standard_arch=hull.arch
SEAM=13.964
H=1.986
CENTRE=2.008
from events import LINE_STOWED,LINE_RFU
CENTRELINE=Vector(LINE_RFU)


def arch(m,side,d,glass,aft,lift=0,rail_v=None):
    if d<=13.18 or d>=14.29999 or glass:
        return standard_arch(m,side,d,glass,aft,lift,rail_v)
    # Lower just the old, buried ridge into a continuous shallow crown.
    # The nozzle web uses the original last section unmodified.
    width,z,crest=arch_dims(d)
    row=[]
    for j in range(hull.HIGH+1):
        a=pi*j/(2*hull.HIGH)
        old=z+(crest-z)*mix(sin(a),sin(a)**2,ease(13.48,14.30,d))
        height=1.933-.0016*ease(13.57,14.14,d)+.012*ease(14.18,14.3,d)
        top=mix(old,z+(height-z)*sin(a)**2,ease(13.18,13.6,d))
        row.append(m.hull.pt(side*width*cos(a),d,top,hull.skin(d,.77+.23*j/hull.HIGH,aft)))
    return row


def position(d,x=0,z=H):
    return Vector(F5E.point(x,d,z))


def hoop(s,d,r=1.,inside=0):
    row=[]
    for i in range(65):
        a=tau*i/64
        # The pocket fits a flattened underside above the two turbine
        # jackets. Roll the lower corners into a shallow floor.
        b=sin(a)
        h=(.098 if b>=0 else .0425-.012*ease(14.07,14.277,d))*r-inside
        w=.098*r-inside
        row.append(s.vertex(position(d,w*cos(a),H+h*b),
                      ((2060+400*(d-13.10))/4096,1-(880+274*i/64)/4096)))
    return row


def chute():
    from undercarriage import finish
    finish()
    paint('ChuteWeb',(.216,.191,.102),.87,0.)
    paint('Bundle',(.107,.118,.072),.825,.02)
    fixed=kit('Chute_Bay')
    lid=kit('Chute_Lid')
    # Fair forward body directly into the rudder shoe. Concealed forward
    # portion penetrates the spine, immediately behind the fin root.
    rings=[hoop(fixed,d,.47+.53*ease(13.046,13.241,d)) for d in
           (13.11,13.18,13.23,13.29,13.34,13.39,13.44,13.48,13.53,13.64,13.71,13.78,
            13.85,13.919,13.948,13.954)]
    rings.extend([hoop(fixed,d,1,k) for d,k in
            ((13.957,.0006),(13.959,.002),(13.959,.0065),(13.957,.0085),
             (13.942,.0085),(13.94,.011),(13.921,.011),(13.919,.009),
             (13.77,.009),(13.655,.009),(13.648,.014))])
    fixed.strips(rings,[SKIN]*15+['Frame','Steel','Gunmetal','steel','rim','Seal',
                   'Gunmetal','rim','Graphite','Primer','Gunmetal'])
    fixed.face(rings[-1][:-1],'Depth')
    # Fixed elastomer stop just inside the closed bevel. Round down its
    # leading corner beside the moving return. It clears the extraction gauge.
    seat=[hoop(fixed,d,1,k) for d,k in [(13.954,.0076),(13.959,.0052),(13.966,.0052),
                                        (13.967,.0064),(13.967,.010),(13.955,.010)]]
    fixed.strips(seat,'Seal')
    # A shallow circular lip and two steel hoops inside the painted cap.
    profile=[(13.970,.0085),(13.968,.0065),(13.968,.0025),(13.970,.0005)]
    rows=[hoop(lid,d,1,r) for d,r in profile]
    # E side studies put the stowed end near the reheat collar. Keep
    # the catch seam and a flat aft land with a small rolled rim.
    rings=[(13.974,1.),(13.990,1.),(14.018,.999),(14.047,.996),
           (14.080,.989),(14.113,.976),(14.153,.958),(14.185,.941),
           (14.210,.926),(14.236,.911),(14.258,.896),(14.275,.883),
           (14.282,.873),(14.285,.862),(14.288,.843),(14.290,.813),
           (14.291,.766),(14.292,.715)]
    rows.extend(hoop(lid,d,r) for d,r in rings)
    lid.strips(rows,['Gunmetal','steel','rim','Frame']+[SKIN]*(len(rows)-5))
    lid.face(rows[-1][:-1],'rim')
    liner=[rows[0]]+[hoop(lid,d,r,.0085) for d,r in rings[:-5]]
    lid.strips(liner,lambda i:'steel' if i in (1,6,11) else 'Primer',True)
    lid.face(liner[-1][:-1],'Gunmetal',True)
    # Two outboard bushes and a lid boss. Positive offset keeps the lip
    # clear on the first few degrees of travel, just aft of the rudder.
    pivot=position(SEAM,0,2.092)
    split_sleeve(lid,pivot,X,(.0044,.009),(-.015,.015),22,
               ['brass','steel','rim','aluminium','steel','dark'])
    lid.slab([pivot-X*.012+Y*y+Z*z for y,z in ((-.005,.004),(-.008,-.003),
          (-.025,-.012),(-.047,-.012),(-.045,-.007),(-.024,-.005))],
          X*.024,'rim','aluminium')
    for sign,key in SIDES:
        axis=sign*X
        split_sleeve(fixed,pivot,axis,(.0045,.008),(.017,.027),20,
                  ['steel','rim','aluminium','rim','dark','Cadmium'])
        fixed.slab([pivot+axis*.018+Y*y+Z*z for y,z in
                  ((.004,.003),(.006,-.003),(.014,-.014),(.035,-.016),
                   (.033,-.011),(.019,-.007))],axis*.008,'rim','steel')
        bolt(fixed,pivot+axis*.022+Y*.024-Z*.008,Z,.004,'steel')
        # Positive lock pin passes through fore and aft sockets. Pull
        # forward to unlock. Guides and cast feet remain on their skins.
        anchor=position(SEAM,sign*.109,1.989)
        for part,k in ((fixed,1),(lid,-1)):
            p=anchor+Y*k*.020
            split_sleeve(part,p,Y,(.00475,.009),(-.013,.013),20,
                     ['dark','steel','Gunmetal','rim','Cadmium','steel'])
            block(part,p-axis*.0105,(.007,.032,.018),'steel',.0014)
            for n in (-1,1):
                bolt(part,p-axis*.0058+Y*.012*n+Z*.007,axis,.003,'steel')
        shaft=kit('Chute_Latch_'+key)
        turn(shaft,anchor,Y,[(-.031,.003),(-.029,.0042),(.035,.0042),(.037,.0062),
              (.046,.0062),(.048,.005)],16,['steel','Cylinder','Cadmium','rim','steel'],'Gunmetal')
        turn(shaft,anchor+Y*.042,axis,[(.003,.004),(.007,.0045)],12,'Cadmium','steel')
        obj=shaft.emit(anchor)
        obj['inspection_slide_rfu_m']=[0,.036,0]
        # A rod end behind the fixed sleeve takes the cable pull.
        split_sleeve(fixed,anchor,Y,(.0066,.009),(.087,.118),16,'Gunmetal')
        fixed.rod(anchor+Y*.107,anchor+Y*.113-axis*.018,.007,'steel',12)
        # Pressed lower land runs up to the transverse separation only.
        # It is absent underneath the moving nose of the cap.
        land=[]
        for d in (13.43,13.49,13.56,13.64,13.76,13.85,13.92,13.95,13.957):
            width,z,_=arch_dims(d)
            land.append([fixed.vertex(position(d,sign*x,alt),((2060+400*(d-13.10))/4096,
                        1-(1093+j*8)/4096)) for j,(x,alt) in enumerate((
                        (.093,1.981),(.097,1.976),(.098,1.969),(.099,1.955),
                        (.101,1.941),(width-.006,z+.004),(width+.001,z-.004)))])
        fixed.strips(land,SKIN,sign>0)
    turn(fixed,pivot,X,[(-.033,.0055),(-.029,.006),(-.029,.004),(.029,.004),
          (.029,.006),(.033,.0055)],18,['rim','steel','Cylinder','steel','rim'],'steel')
    # Aircraft end is caught before the door latch is released. Slide the
    # anchor through the eye in a separate, earlier part of the command.
    pin=position(13.697,0,CENTRE)
    for side,key in SIDES:
        split_sleeve(fixed,pin,side*X,(.0064,.014),(.026,.043),20,'rim')
        block(fixed,pin+side*X*.034+Y*.032,(.016,.046,.018),'Primer',.003)
    anchor=kit('Chute_Anchor')
    turn(anchor,pin,X,[(-.082,.0057),(-.077,.0058),(-.076,.0056),(-.018,.0056),
                       (-.016,.004)],16,['steel','rim','Cylinder','steel'],'steel')
    obj=anchor.emit(pin)
    obj['inspection_slide_rfu_m']=[.061,0,0]
    split_sleeve(fixed,pin,X,(.0064,.012),(-.012,.012),20,'Cadmium')
    fixed.rod(pin-Y*.009,pin-Y*.034,.009,'ChuteWeb',14,caps=True)
    split_sleeve(fixed,pin,CENTRELINE,(.00695,.0115),(.029,.051),18,'ChuteWeb')
    fixed.emit()
    # The old rubbing strip had hidden solid webs down to the centre
    # of the compartment. Relieve the inside edge, retaining the top.
    import bpy
    from shop import groups
    import bmesh
    f=bpy.data.objects['Fittings']
    bm=bmesh.new()
    bm.from_mesh(f.data)
    for vs,a,b in groups(bm):
        if -.022<a.x<b.x<.022 and -6.6<a.y<-6.55 and b.z>2.086:
            for v in vs:
                v.co.z=max(2.077,v.co.z)
    bm.to_mesh(f.data)
    bm.free()
    f.data.update()
    obj=lid.emit(pivot)
    motion(obj,'DragChute',X,0,-81.,inspection='latch before lid, lid before extraction')
    bundle(pin)


def bundle(pin):
    pack=kit('Chute_Pilot')
    c=pin+CENTRELINE*.131
    axis=CENTRELINE.normalized()
    turn(pack,c,axis,[(-.066,.011),(-.045,.031),(-.037,.037),(-.027,.040),
          (-.015,.042),(.014,.044),(.027,.040),(.033,.041),(.051,.039),
          (.056,.032),(.064,.020),(.068,.006)],32,
          ['ChuteWeb','Bundle','ChuteWeb','Bundle','Bundle','Bundle','ChuteWeb',
           'Bundle','Bundle','Bundle','ChuteWeb'],'ChuteWeb')
    for index in range(8):
        ang=tau*index/8
        rad=cos(ang)*X+sin(ang)*axis.cross(X)
        cable(pack,[c+axis*d+rad*r for d,r in ((-.054,.022),(-.035,.04),(.012,.045),
           (.046,.042),(.057,.033),(.068,.007))],.0022,'ChuteWeb',6,.017)
    obj=pack.emit(c)
    obj['inspection_proxy']='Rigid packed pilot, travel only'
    line=kit('Chute_Link')
    a=pin+CENTRELINE*.042
    line.rod(a,a+CENTRELINE*LINE_STOWED,.0064,'ChuteWeb',14,caps=True)
    obj=line.emit(a)
    obj['inspection_proxy']='Straight payout envelope to packed pilot'
