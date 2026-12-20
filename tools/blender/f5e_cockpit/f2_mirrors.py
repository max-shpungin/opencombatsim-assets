"""F-2 mirrors and overhead grip. Figs 1-7 and 1-8, 13, 14 and owner 04.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The curvature is inferred. Match the long F arrangement outlines and
keep a single short swivel seated on the inboard mounting land of
the moving frame. The dimensions of the shroud and fixing are estimates.
"""
from math import pi, tau, cos, sin, radians, ceil

from mathutils import Vector

from .tub_canopy_pedals import BLACK, STEEL, TRIM, SHADOW, ALLOY


def mirror_blank(w,h):
    """Rounded sector of the arch in the tangent plane of the glass.
    The F-1/F-2 overview drawings show parallel long arcs with short
    radial returns. The rolled lip and the silver share their seam.
    """
    r=7.40+(w-22.56)*.65
    inset=h-r
    half=w-r
    def project(u,z):
        a=z/367
        u*=1-0.063*z/78
        return ((367+u)*cos(a)-367,(367+u)*sin(a))
    def row(u,z):
        return [project(u*(.5*j-1),z) for j in range(5)]
    corners=[(half+r*cos(a),inset+r*sin(a)) for a in (pi/6,pi/3,pi/2)]
    rows=[row(u,-z) for u,z in reversed(corners)]
    rows.extend(row(w,inset*(i/7-1)) for i in range(15))
    rows.extend(row(u,z) for u,z in corners)
    return rows


def perimeter(rows):
    return [*rows[0],*[r[-1] for r in rows[1:-1]],*reversed(rows[-1]),
            *[r[0] for r in reversed(rows[1:-1])]]


def silver_points():
    rows=mirror_blank(22.56,78)
    points=[p for row in rows for p in row]
    faces=[]
    for j in range(len(rows)-1):
        for i in range(4):
            k=j*5+i
            faces.extend(((k,k+1,k+6),(k,k+6,k+5)))
    return points,faces


def spun(b,c,axis,r0,r1,n):
    # Countersunk cap with a shallow dished crown on the sloping foot.
    a=Vector((0,1,0))
    u=a.cross(axis)
    rim=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
    edge=b.ring(c+(a*x+u*y)*r0 for x,y in rim)
    top,=b.ring([c+axis*r1])
    for i in range(n):
        uv=[(.5+.492*x,.5+.492*y) for x,y in (rim[i-1],rim[i])]
        b.face([edge[i-1],edge[i],top],'screw',uv+[(.5,.5)])


def bracket(b,sign,land,sill):
    b.group='arch clamp'
    a,mid,c=[Vector((sign*land[0]*cos(i*pi/40),540.96,sill+land[1]*sin(i*pi/40)))
             for i in (8,9,10)]
    tangent=(c-a).normalized()
    normal=Vector((-sign*tangent.z,0,sign*tangent.x))
    axial=Vector((0,1,0))
    # Bend the base plate at station 9 on the actual polygonal land.
    # Chamfer both edges. Each bolt head rests on one flat facet.
    def section(center,width):
        plane=center-normal*(center-mid).dot(normal)
        return [center-axial*width,
                plane+normal*3.62-axial*width,
                plane+normal*4.58-axial*(width-.93),
                plane+normal*4.58+axial*(width-.93),
                plane+normal*3.62+axial*width,
                center+axial*width]
    wings=[]
    for p,sgn in ((a,-1),(c,1)):
        side=(p-mid).normalized()
        wings.append([section(mid+20.5*side,2.76),section(mid+18.1*side,4.67)])
        spun(b,mid+tangent*(sgn*14.61)+normal*4.58,normal,3.46,.36,10)
    b.loft(wings[0]+[section(mid,4.67)]+wings[1][::-1],ALLOY,buried=(0,))

    # Mill a flat across the bottom of the housing. Its two ends and
    # both long edges seat directly on the central bridge.
    b.group='swivel'
    reach=7.94*cos(pi/8)
    ball=mid+normal*(4.58+reach)-axial*17.7
    def section_at(d,r):
        for i in range(16):
            a=tau*i/16
            h=max(-reach,r*sin(a))
            yield ball+axial*d+tangent*(r*cos(a))+normal*h
    profiles=[(-5.04,4.04),(-3.14,5.63),(-.19,6.44),(2.34,6.02),
              (2.32,7.12),(3.25,7.94),(13.96,7.94),(19.54,7.94),(20.8,6.52)]
    # Only the three points bounding the milled flat need a knot at
    # d=13.96. Carry every other generatrix straight between shoulders.
    cup=[]
    for step,(d,r) in enumerate(profiles):
        keep=(11,12,13) if step==6 else range(16)
        section=list(section_at(d,r))
        ids=b.ring(section[i] for i in keep)
        cup.append(dict(zip(keep,ids)))
    for step,(one,two) in enumerate(zip(cup,cup[1:])):
        if step==6:
            continue
        for i in range(16):
            j=(i-1)%16
            u,p=i/16,(i+1)/16
            v,w=step/8,(step+1)/8
            a,c=one[j],one[i]
            if step==5 and i not in (12,13):
                # Keep a conforming edge at both ends of the flat.
                # The chart runs linearly in physical shaft length.
                w=7/8
                mid=v+(w-v)*(13.96-3.25)/(19.54-3.25)
                d,e=cup[7][i],cup[7][j]
                if i==11:
                    b.face([a,c,two[i]],ALLOY,[(u,v),(p,v),(p,mid)])
                    b.face([a,two[i],d,e],ALLOY,[(u,v),(p,mid),(p,w),(u,w)])
                    continue
                if i==14:
                    b.face([a,c,two[j]],ALLOY,[(u,v),(p,v),(u,mid)])
                    b.face([two[j],c,d,e],ALLOY,[(u,mid),(p,v),(p,w),(u,w)])
                    continue
            else:
                d,e=two[i],two[j]
            b.face([a,c,d,e],STEEL if step<3 else ALLOY,[(u,v),(p,v),(p,w),(u,w)])
    b.face(list(cup[-1].values()),ALLOY)
    return ball,list(cup[0].values())


def mirrors(b, arch_y=530, sill=-218, land=(399,358)):
    begin=len(b.points)
    # Aim outboard past the seat and centre bow from the respective design eye.
    cant,tilt=radians(8 if sill==-218 else 10),radians(44)
    uv,tris=silver_points()
    for sign in (-1,1):
        centre=Vector((sign*(land[0]-48)*cos(radians(40.5)),500,
                       sill+(land[1]-32)*sin(radians(40.5))))
        lateral=Vector((sign*cos(cant),-sin(cant),0))
        back=Vector((sign*sin(cant),cos(cant),0))
        across=lateral*cos(tilt)+Vector((0,0,sin(tilt)))
        along=-lateral*sin(tilt)+Vector((0,0,cos(tilt)))

        def surface(u,z,d=0,flat=False):
            sag=0 if flat else (u*u+z*z)/1440
            return centre+across*u+along*z+back*(d+sag)
        # Set the analytic normals at every knot. Keep the face free of
        # rolled-edge smoothing and the rim sewn to the same perimeter stations.
        b.group='silver'
        chart=[(.5+u/80,.5+z/166) for u,z in uv]
        ids=b.ring(surface(u,z) for u,z in uv)
        for i,(u,z) in zip(ids,uv):
            b.vertex_normals[i]=(-back+(across*u+along*z)/720).normalized()
        for tri in tris:
            b.face([ids[i] for i in tri],'mirror',[chart[i] for i in tri])

        b.group='mirror case'
        def row(w,h,d,flat=False):
            return [surface(*uv,d,flat) for uv in perimeter(mirror_blank(w,h))]
        # The rolled front follows the optical sag. At the flat back
        # the end chords are straight. Keep the centre of each end to
        # support the transition from the curved flange on either side.
        rows=[row(22.56,78,0),row(22.56,78,-1.03),row(24.18,79.88,-1.13),
              row(24.9,80.6,.37),row(24.81,80.52,7.74,True),row(23.2,78.83,9.42,True)]
        before=None
        for j,section in enumerate(rows):
            assert len(section)==48
            knots=[k for k in range(48) if j<4 or k not in (1,3,25,27)]
            ring=dict(zip(knots,b.ring(section[k] for k in knots)))
            if before is not None:
                for step,k in enumerate(knots):
                    a=knots[step-1]
                    u,v=(a+1)%48/48,(j-1)/5
                    w=u+((k-a)%48)/48
                    t=j/5
                    if j==4 and k-a==2:
                        m=before[k-1]
                        x=(u+w)*.5
                        b.face([before[a],m,ring[a]],BLACK,[(u,v),(x,v),(u,t)])
                        b.face([m,ring[k],ring[a]],BLACK,[(x,v),(w,t),(u,t)])
                        b.face([m,before[k],ring[k]],BLACK,[(x,v),(w,v),(w,t)])
                    else:
                        b.face([before[a],before[k],ring[k],ring[a]],BLACK,
                               [(u,v),(w,v),(w,t),(u,t)])
            before=ring
        b.flat_faces.add(len(b.faces))
        back_uv=perimeter(mirror_blank(23.2,78.83))
        b.face(list(ring.values()),BLACK,[(.5+back_uv[k][0]/80,.5+back_uv[k][1]/166)
                                          for k in knots])

        ball,neck=bracket(b,sign,land,sill)
        base=centre+across*10
        # Transport the cup profile into the back plate. The angled
        # shank, ball and crimped base are one contiguous shell.
        side=(b.points[neck[0]]-b.points[neck[8]]).normalized()
        u=(side-back*side.dot(back)).normalized()
        v=u.cross(back)*sign
        def lug(d,r):
            return [base+back*d+r*(u*cos(t)+v*sin(t)) for t in (i*tau/16 for i in range(16))]
        bell=b.loft([lug(9.42,9.31),lug(13.72,8.83),lug(15.58,6.97),
                     lug(15.58,4.53)],BLACK,cap=False)
        b.bridge(bell[-1],neck,SHADOW)
    b.group='frame'
    for point in b.points[begin:]:
        point.y+=arch_y-530


def handhold(b,crown):
    """Rear F-2 bow only. The continuous tube lands on two flats.
    Form the tops of both feet against the two actual chords at the
    second knot each side of the centreline, clear of the glazing.
    """
    b.group='overhead handhold'
    y=-864.
    width=399*sin(pi/20)
    height=crown+88-41
    def z(a):
        return height*cos(pi*a/40)-88
    def x(a):
        return 399*sin(pi*a/40)
    top=z(2)
    outer=z(2)+15.7*(z(3)-z(2))/(x(3)-x(2))
    inner=z(2)-15.7*(z(2)-z(1))/(x(2)-x(1))
    heel=outer-2.8
    for s in (-1,1):
        foot=[(s*(width+u),v) for u,v in (
            (-15.7,inner),(0,top),(15.7,outer),
            (15.7,heel+.9),(14.8,heel),(-14.8,heel),(-15.7,heel+.9))]
        b.loft([[(u,t,v) for u,v in foot] for t in (y-6.62,y+6.62)],
               TRIM,buried=(1,2))
        for d in (-1,1):
            b.flush_screw((s*(width+d*10.94),y,heel),2,-1,2.82)
    # Bring the elbows into exact tangency with both straight runs.
    low=top-40.2
    radius=13.55
    half=width-radius
    path=[(-width,heel,-pi/2)]
    for s in (-1,1):
        for k in range(5):
            t=(k-(4 if s<0 else 0))*pi/8
            path.append((s*half+radius*sin(t),low+radius*(1-cos(t)),t))
    path.append((width,heel,pi/2))
    prev=None
    for u,v,t in path:
        normals=[Vector((-sin(a)*sin(t),cos(a),sin(a)*cos(t))) for a in
                 (tau*j/12 for j in range(12))]
        section=b.ring(Vector((u,y,v))+6.04*q for q in normals)
        for i,q in zip(section,normals):
            b.vertex_normals[i]=q
        if prev is not None:
            b.bridge(prev,section,TRIM)
        prev=section
    b.group='frame'
