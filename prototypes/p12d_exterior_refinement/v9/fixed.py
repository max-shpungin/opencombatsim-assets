# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pilot's standby compass and the opening bow mirrors. Metres, right forward up."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import radians,cos,sin,tau,pi
from shop import kit,paint,turn,pad,bolt,X,Y,Z

def arch_tree(name):
    ob=bpy.data.objects[name]
    vs=[ob.matrix_world@v.co for v in ob.data.vertices]
    return BVHTree.FromPolygons(vs,[p.vertices[:] for p in ob.data.polygons])

def case(s,p,w,h,r,depth,mat,wall=None):
    pts=[]
    for i in range(4):
        u=i*pi/2
        for j in range(6):
            a=u+j*pi/10
            pts.append(p+X*((w*.5-r)*(1 if i in (0,3) else -1)+r*cos(a))
                        +Z*((h*.5-r)*(1 if i<2 else -1)+r*sin(a)))
    s.slab(pts,depth*Y,mat,wall or mat)

def compass():
    # Dimensions and sight picture are taken from P-10a's single-seat installation.
    # The bow's inner mould line here is fitted directly to the exported exterior.
    s=kit('StandbyCompass')
    c=Vector((.253,2.2495,2.136))
    shell,cap,rim='Parkerizing','Bakelite','Anodized'
    tree=arch_tree('Fittings')
    land=[]
    for z in (2.181,2.163,2.142,2.117,2.096):
        hit=tree.ray_cast(Vector((.24,2.266,z)),X)[0]
        assert hit and .287<hit.x<.41,hit
        land.append((hit.x,z))
    s.slab([Vector((x,2.2605,z)) for x,z in [(.284,2.181),*land,(.284,2.096)]],Y*.006,rim,shell)
    side=[Vector((x,2.263,z)) for x,z in land+[(x-.005,z) for x,z in reversed(land)]]
    s.slab(side,.012*Y,shell,rim)
    for x,z in (land[1],land[-2]):bolt(s,Vector((x-.012,2.2605,z)),-Y,.0039)
    case(s,Vector((.309,2.2585,2.13)),.029,.044,.002,.0027,shell)
    turn(s,Vector((.309,2.259,2.13)),-Y,[(0,.007),(.003,.007),(.005,.0055)],16,'Steel',rim)
    turn(s,Vector((.309,2.254,2.13)),(.0,-1,.43),[(0,.0018),(.009,.0024),(.010,.0015)],10,'Steel','Steel')
    for z in (2.117,2.143):
        for a in range(3):pad(s,(.305+.004*a,2.258,z),(.002,.0009,.0028),'Ivory',.00012)
    turn(s,c,Y,[(.009,.032),(.021,.032),(.024,.0328),(.05,.0328),(.052,.032),
        (.070,.032),(.079,.029),(.082,.023)],40,[cap,shell,rim,rim,shell,cap,shell],cap)
    case(s,c,.071,.075,.007,.0112,cap,shell)
    for sign in (-1,1):
        for u in (-1,1):bolt(s,c+X*(u*.028)+Z*(sign*.030),-Y,.00355,shell)
    turn(s,c,-Y,[(-.0001,.033),(.004,.034),(.007,.0334),(.0083,.0316)],48,[shell,cap,shell],cap)
    case(s,c-.0094*Y,.054,.036,.005,.0013,cap)
    case(s,c-.00962*Y,.048,.030,.005,.0005,'CardWindow')
    # A curved heading strip with a fixed lubber line, a passive exterior reading.
    def ink(x,z,w,h,colour='CardInk'):
        def pixel(a,b):
            return c+X*(a*.001)+Z*(b*.001)-Y*(.0114-.0000028*a*a+(.00046 if colour=='Ochre' else 0))
        s.slab([pixel(x+i*w,z+j*h) for i,j in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],
               .00016*Y,colour)
    for i in range(-9,10):
        ink(i*2.26,-4.2,.44,4.4 if i%3==0 else 2.)
    ink(0.,0.,.53,24.,'Ochre')
    for x,word in [(-16,'1'),(-12,'5'),(-4,'1'),(0,'2'),(12,'E')]:
        for k,(dx,dz,w,h) in enumerate([(0,3,3,.64),(1.5,1.5,.63,2.78),(1.5,-1.5,.63,2.78),
                (0,-3,3,.64),(-1.5,-1.5,.63,2.78),(-1.5,1.5,.63,2.78),(0,0,3,.64)]):
            if str(k) in {'1':'12','5':'02536','2':'01346','E':'03456'}[word]:ink(x+dx,dz+5,w,h)
    return s.emit()

def mirror(hand,sgn,hood):
    # The P-10a cheeks, toric sag, cant and tilt. The exterior arch has
    # its own section and must carry both pivots through the compound lift.
    s=kit('Mirror_'+hand)
    cant,tilt=map(radians,(16.5,33.5))
    lateral=Vector((sgn*cos(cant),-sin(cant),0))
    back=Vector((sgn*sin(cant),cos(cant),0))
    u=lateral*cos(tilt)+Z*sin(tilt)
    v=-lateral*sin(tilt)+Z*cos(tilt)
    centre=Vector((sgn*.337,2.152,2.157))
    def contour(w,h,depth):
        row=[]
        for j in range(40):
            t=j*tau/40
            b=sin(t)
            x=w*cos(t)*(1+.45*b*b)*(1-.12*b)-7.5*(h*b/77)**2
            z=h*b
            q=depth+(x*x+z*z)/1440
            row.append(s.vertex(centre+.001*(x*u+z*v+q*back)))
        return row
    shell='Bakelite'
    rows=[contour(26.8*k,74.3*k,0) for k in (.22,.5,.76,1)]
    rows.extend(contour(*vals) for vals in [(26.8,74.3,-1),(28.3,76,-1),(29,77,.5),
                    (29,77,5),(27.5,75,9),(24,69,12.5),(18,56,15.5),(10,32,18)])
    s.strips(rows,['MirrorSilver']*3+[shell,'Parkerizing',shell,shell,'Parkerizing',shell,shell,shell],
             flip=sgn>0,loop=True)
    for row,p,material,flag in ((rows[0],centre,'MirrorSilver',sgn<0),
            (rows[-1],centre+back*.019,shell,sgn>0)):
        j=s.vertex(p)
        for i in range(40):s.face([j,row[i-1],row[i]],material,flag)
    arch=arch_tree('Canopy')
    for d in (-.044,.044):
        ball=centre+v*d+back*.013
        z=ball.z
        pt=arch.ray_cast(Vector((.14*sgn,2.193,z)),sgn*X)[0]
        assert pt and abs(pt.x)<.45,pt
        a=pt-X*(sgn*.010)
        n=(pt-a).normalized()
        tangent=Vector((sgn*.9,0,(z-1.96)*2.3)).normalized()
        p=pt-.004*tangent
        turn(s,p,tangent,[(-.004,.010),(-.001,.012),(.004,.012)],16,'Parkerizing','Parkerizing')
        s.rod(a,p,.005,'Anodized',12,caps=True)
        s.rod(ball,a,.004,'Gunmetal',12,caps=True)
        turn(s,ball,back,[(-.004,.005),(.003,.0065),(.006,.005)],12,'Anodized','Gunmetal')
        bolt(s,a,-Y,.006,'Steel')
    ob=s.emit(pivot=hood.location,parent=hood)
    ob.location=Vector((0.,0.,0.))
    return ob

def equipment(objects):
    paint('MirrorSilver',(.475,.57,.63),.157,.79)
    paint('CardWindow',(.005,.009,.013),.22,.13)
    paint('CardInk',(.71,.69,.51),.63,.05)
    compass()
    for h,k in [('L',-1),('R',1)]:mirror(h,k,objects['Canopy'])
    bpy.context.view_layer.update()
