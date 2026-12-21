"""Machined dial adjusters and moulded MS91528 hand controls.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import atan2,cos,sin,tau

from mathutils import Vector
import numpy as np

from . import hardware_finish as finish
from .switch_hardware import turned


PIGMENT={
    'knob': ((30,32,35),.40,.06),
    'oxide': ((75,79,83),.42,.75),
    'ivory': ((212,204,184),.38,0.),
    'gray': ((123,127,134),.41,.18),
}


def dial_art(p,key):
    pattern,color=key.split('_')
    if color=='index':
        color='knob'
    rgb,rough,metal=PIGMENT[color]
    p.coat(rgb,rough,metal)
    if pattern=='flute':
        # Four repeating milled sections. A second plane on each flank
        # rolls the deep geometric tooth into the turned lacquer rim.
        a,z=p.u*4,p.v
        crease=np.cos(tau*(a-.5))
        body=np.clip((z-.185)*17.,0,1)*np.clip((.98-z)*23.,0,1)
        groove=np.power(.5+.5*crease,2.31)*body
        p.mix(groove,np.asarray(rgb)*.78,rough+.083,metal,-.174)
        p.mix(body*(1.-groove)*.21,np.asarray(rgb)*1.13,rough-.11,metal,.031)
        p.mix((.168-z)*23.,(67,70,74),.45,.67)
        p.mix((.089-z)*21.,(32,34,36),.54,.32,-.078)
        p.mix(1-abs(z-.163)*36.,(136,136,132),.34,.69,.078)
        p.mix((z-.932)*12.,np.asarray(rgb)*1.12,rough-.06,metal,.053)
    elif pattern=='crown':
        # Turned face. Mill the ivory index into the cap, continuous
        # with its top surface, with a front and a rear edge.
        x,y=p.u*2-1,p.v*2-1
        r=np.hypot(x,y)
        p.mix((r-.88)*12.,np.asarray(rgb)*.91,rough-.14,metal,-.175)
        p.mix(1.-abs(r-.783)*22.,np.asarray(rgb)*.86,rough+.08,metal,-.036)
        if key=='crown_index':
            deep=np.maximum(abs(x)-.119,abs(y-.374)-.445)
            p.mix((.04-deep)*34.,(13,14,15),.53,.054,-.18)
            p.mix(-deep*34.,(236,235,228),.48,0.,.123)
    else:
        raise KeyError(key)


def cylinder(r,h,count,sleeve):
    """Stepped root, full-depth ridges and a shallow convex end.
    Keep every physical grip tooth straight from shoulder to face.
    """
    nodes,faces,bands=turned(((count//2,.734*r,-1.04 if sleeve else -.3),(count,r,2.),
                                (count,r,h-.36)))
    offset=bands[-1]
    for i in range(count):
        for row in (1,2):
            j=count//2+(row-1)*count+i
            x,y,z=nodes[j]
            t=1.-.065*(i%2)
            nodes[j]=Vector((x*t,y*t,z-.094*(i%2)))
    start=len(nodes)-count
    centre=len(nodes)
    nodes.append(Vector((0,0,h)))
    faces.extend([start+i,start+(i+1)%count,centre] for i in range(count))
    return nodes,faces,offset


def adjuster(p,cid,x,z,d,r,h,color,index,sleeve):
    """Use the original dial spindle and effective length. Ribs are
    geometry. Root shadow, edge polish and dial key are tightly mapped.
    """
    n=32 if r<7 else 40
    points,faces,start=cylinder(r,h,n,sleeve)
    p.points((x+u,z+v,d+a) for u,v,a in points)
    normals=[]
    for j,face in enumerate(faces):
        uv=[]
        on_top=j>=start
        if not on_top:
            # The root and the two adjacent teeth share a seam only
            # where the unrolled strip is periodic.
            sector=[round(n*atan2(points[k].y,points[k].x)/tau)%8 for k in face]
            high=7 in sector
        for ii,k in enumerate(face):
            u,v,a=points[k]
            if on_top:
                key='crown_index' if index else 'crown_'+color
                uv.append(finish.uv(key,.5+.5*u/r,.5+.5*v/r))
                radial=.58
                normal=Vector((u/r*radial,-1.,v/r*radial))
            else:
                s=sector[ii]
                if high and s==0:
                    s=8
                uv.append(finish.uv('flute_'+color,s/8,
                    0. if a<0. else .183 if a<2.01 else 1.))
                pitch=.37 if a>2.01 else -.26 if j>=n else -.79
                normal=Vector((u/r,-pitch,v/r))
            normals.append(normal.normalized())
        p.face(face,'machined',True,(None,uv))
    p.turned_normals=normals
    p.turned_face=start
    return p


def lettering(p,t,r):
    """Use the actual crown as print support. The added 1 mm outside
    the old 10 mm patch accommodates the ridged rim, at unchanged pitch.
    """
    for i in range(p.turned_face,len(p.faces)):
        uv=[]
        for j in p.faces[i]:
            x,_,z=p.verts[j]
            uv.append((.5+1000*x/(2.016*r),.5+1000*z/(2.016*r)))
        p.maps[i]=t,uv
        p.mats[i]='print'


def grip_finish(p,key):
    # The recess is transverse to the embedded set screw. Opposing
    # side walls can share the very same black-oxide socket.
    tone='knob' if key=='mould_black' else 'gray'
    rgb,rough,metal=PIGMENT[tone]
    p.coat(rgb,rough,metal)
    x=(p.u-.5)*15
    z=(p.v-.353)*20.
    r=np.hypot(x,z)
    p.mix((2.2-r)*6.5,np.array(rgb)*1.17,.34,metal,.12)
    p.mix((2.01-r)*4.9,(30,32,34),.46,.48,-.84)
    p.mix((1.43-r)*4.6,(58,57,55),.42,.66,.25)
    d=np.maximum(abs(x),.5*abs(x)+.866*abs(z))
    p.mix((.84-d)*5,(11,12,13),.54,.44,-.69)
    p.ao-=np.clip((2.24-r)*.29,0,.49)
    p.mix((.028-abs(p.v-.697))*34.,np.asarray(rgb)*1.14,.35,metal,.035)


def inset(outer,project,position,length,points,faces,mark,width=1.):
    """Triangulate a flush paint-filled arrow into the sloping nose
    or crown. Its long centreline occupies the true calibrated radius.
    """
    from mathutils.geometry import delaunay_2d_cdt
    arrow=[(0,.28),(1.23,3.33),(.83,3.33),(.31,2.13),(.31,length-.27),
           (-.31,length-.27),(-.31,2.13),(-.83,3.33),(-1.23,3.33)]
    # Work in millimetres on the pointer plane. The ID insert remains
    # its own contrasting material for the exported angular checks.
    coords=[Vector(project(points[i])) for i in outer]
    coords.extend(Vector((x*width,y)) for x,y in arrow)
    ids=list(outer)+list(range(len(points),len(points)+len(arrow)))
    points.extend(Vector(position(x*width,y)) for x,y in arrow)
    loops=[list(range(len(outer))),list(range(len(outer),len(ids)))]
    for loop in loops:
        if sum(coords[loop[i-1]].cross(coords[j]) for i,j in enumerate(loop))<0:
            loop.reverse()
    _,_,tris,src,_,area=delaunay_2d_cdt(coords,[],loops,0,1.e-6)
    count=0
    for tri,which in zip(tris,area,strict=True):
        if 0 in which:
            faces.append([ids[src[q][0]] for q in tri])
            if 1 in which:
                mark.add(len(faces)-1)
                count+=1
    assert count==len(arrow)-2,(count,length,area)


def moulded(p,parent,offset,basis,r,bar,dark,key):
    """A shallow circular skirt, asymmetric two-point handle and a
    sloping pointer ramp. On pull switches the lower guide surrounds
    the original fixed stem throughout rotation and translation.
    """
    g=p.g
    spec=g.STD['lamps_knobs_grips']['ms91528_rotary_knobs']
    ratio=2*r/spec['pointer_bar_2p_skirt_diameter_mm']
    if bar:
        ratio=1.
        r+=1.55
    floor,h=2.48*ratio,(19.56 if bar else spec['knob_height_mm']*ratio)
    pulled=key in ('iff_selector_1','iff_selector_3','intercom_volume_knob')
    n=20 if r>10.5 else 18
    rings=[(n,r*.989,0),(n,r,floor+.09)]
    if pulled:
        rings=[(10,2.94,0)]+rings+[(10,2.94,floor+.09)]
    points,faces,bands=turned(rings)
    if pulled:
        j=len(points)-10
        for i in range(10):
            a=i-1 if i else 9
            faces.append([j+a,j+i,i,a])
    else:
        faces.append(list(range(n,n*2)))
    skirt=len(faces)
    if bar:
        def rounded(w,b,r):
            q=[]
            for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for j in range(4):
                    a=tau*.25*(i+j/3)
                    x=sx*(w-r)+r*cos(a)
                    y=sy*(b-r)+r*sin(a)
                    q.append((x*(1.-.081*y/b),y))
            return q
        foot=rounded(6.91,9.68,4.5)
        grip=rounded(5.88,9.68,3.75)
        crown=rounded(5.23,9.17,3.28)
    else:
        nose=spec['pointer_bar_2p_nose_radius_mm']
        def mirror(row):
            return row+[(-x,y) for x,y in row[::-1]]
        # Increase the flare of the lower wing and keep a slight
        # hollow for the thumb on both sides of the central boss.
        foot=mirror([(-1.35,nose),(-2.12,5.32),(-4.6,3.75),(-5.77,.23),
                     (-4.79,-3.32),(-3.64,-4.88),(-4.2,-10.08),(-3.54,-10.76)])
        grip=mirror([(-1.95,4.92),(-2.85,4.55),(-3.49,3.21),(-3.78,.18),
                     (-3.42,-2.15),(-3.17,-3.58),(-3.94,-9.61),(-3.43,-10.47)])
        crown=mirror([(-1.79,4.46),(-2.51,4.08),(-3.08,2.74),(-3.35,.22),
                      (-3.,-2.24),(-2.72,-3.62),(-3.48,-9.35),(-2.91,-9.95)])
    total=len(foot)
    base=len(points)
    mark=set()
    sockets=set()
    for row,z in ((foot,floor),(grip,h-.64*ratio),(crown,h)):
        points.extend(Vector((x*ratio,y*ratio,z)) for x,y in row)
    top=base+2*total
    for level in (0,1):
        for i in range(total):
            a,b=base+level*total+(i-1)%total,base+level*total+i
            rings=[a,b,b+total,a+total]
            if not bar and not level and i==0:
                y0,y1=points[a].y,points[a+total].y
                z0,z1=points[a].z,points[a+total].z
                length=((y0-y1)**2+(z0-z1)**2)**.5
                inset(rings,lambda q:(q.x,(q.z-z0)*length/(z1-z0)),
                      lambda x,u:(x,y0+(y1-y0)*u/length,z0+(z1-z0)*u/length),
                      length,points,faces,mark,min(ratio,1.))
            else:
                if not bar and not level and i in (3,4,12,13):
                    sockets.add(len(faces))
                faces.append(rings)
    if not bar:
        # Undersides of the projecting heel and pointer are visible
        # even when the middle of the grip is buried inside the skirt.
        faces.extend([[base,base+1,base+14,base+15],
                      [base+5,base+6,base+7,base+8,base+9,base+10]])
        faces.append(list(range(top,top+total)))
    else:
        inset(list(range(top,top+total)),lambda q:(q.x,8.41-q.y),
              lambda x,u:(x,8.41-u,h),8.13,points,faces,mark)
    texture='mould_black' if dark else 'mould_gray'
    def tex(face,coord):
        x,y,z=basis.transposed()@coord/ratio
        j=face.index
        if j in mark:
            return
        if j in sockets:
            u,v=.5+y/15,z/20
        else:
            # Restrict flat projections to the plain part of the die.
            normal=basis.transposed()@face.normal
            k=max(range(3),key=lambda i:abs(normal[i]))
            xyz=(x,y,z)
            ij=((k+1)%3,(k+2)%3)
            # On small chamfers and the acute inlay mitres, share a
            # local projection over the full unmarked die margin. Avoid
            # losing either corner when importing to half-precision UVs.
            a,b=[xyz[i] for i in ij]
            if j>=skirt and len(face.vertices)<=4:
                xy=np.array([[points[i][q]/ratio for q in ij] for i in face.vertices])
                u,v=.5+((np.array([a,b])-xy.mean(0))/
                    np.maximum(np.max(abs(xy-xy.mean(0)),axis=0),.09))*.46
                v=.757+.239*v
            else:
                u,v=.5+a/42,.833+b/130
        return finish.uv(texture,u,v)
    piece=g.mesh_part(parent,'Selector',offset,[basis@q for q in points],faces,
                      g.HARDWARE,uv=tex)
    m=piece.data
    m.materials.append(g.BONE)
    small=[]
    smooth=[Vector((0,0,0)) for _ in points]
    for f in m.polygons:
        f.use_smooth=True
        if f.index in mark:
            f.material_index=1
        if skirt<=f.index and abs(f.normal.dot(basis.col[2]))<.91:
            for i in f.vertices:
                smooth[i]+=f.normal
    for f in m.polygons:
        normal=f.normal
        for i in f.vertices:
            a,b,z=points[i]
            axis=normal
            if f.index<skirt:
                if abs(normal.z)<.15:
                    axis=Vector((a,b,1.84 if z>0 else -.61))
                    if normal.dot(basis@axis)<0:
                        axis=-axis
                    axis=basis@axis
                elif normal.z>0:
                    axis=basis@Vector((a*.029,b*.029,1.))
            elif smooth[i].length and abs(normal.z)<.91:
                weight=.024 if f.index in mark or i>=top+total else .74
                axis=normal.lerp(smooth[i].normalized(),weight)
                if axis.dot(normal)<.45:
                    axis=axis.lerp(normal,.64)
            small.append(axis.normalized())
    m.normals_split_custom_set(small)
    return parent

def capped(points,faces,n,h):
    root=len(points)-n
    tip=len(points)
    points.append(Vector((0,0,h)))
    faces.extend([root+i,root+(i+1)%n,tip] for i in range(n))


def index_wheel(radius,height,mark,angle,color,sight=False):
    """OEM round wheel. Machine the marker directly into the conical
    skirt, then cut twenty long scallops in the smaller grip above it.
    """
    n=40
    rings=[(16,radius*.708,-.30)] if sight else [(20,.945*radius,0)]
    rings.extend(((n,radius,1.8),(n,.636*radius,4.63),(n,.628*radius,height-.38)))
    points,faces,bands=turned(rings)
    normals=[]
    tex=[]
    axis=Vector((sin(angle),cos(angle),0))
    side=Vector((cos(angle),-sin(angle),0))
    # Put the two sides of the engraved stripe at equal offsets from
    # a radial line. Both rim vertices at the stripe stay unfluted.
    start=rings[0][0]
    idx=set((start+9,start+10,start+n+9,start+n+10))
    for j,(count,r,z) in enumerate(rings):
        base=sum(q[0] for q in rings[:j])
        for i in range(count):
            a=tau*(i+.5)/count
            x,y=r*cos(a),r*sin(a)
            if j>1 and i%2 and (not mark or i!=9):
                x*=.944
                y*=.944
            if mark and base+i in idx:
                x=.505 if i==9 else -.505
                y=(r*r-x*x)**.5
            points[base+i]=x*side+y*axis+Vector((0,0,z))
    capped(points,faces,n,height)
    stripe=-1
    for j,face in enumerate(faces):
        uv=[]
        level=sum(j>=b for b in bands)
        if mark and set(face)==idx:
            stripe=j
        for i in face:
            pos=points[i]
            x,y,z=pos
            if level<2:
                uv.append(finish.uv('mould_black' if color=='knob' else 'mould_gray',
                                     .5+x/26,.876+y/112))
                # The witness mark is linear through the break, and
                # separately measurable without an overlay face.
                normal=Vector((x,y,-1.16 if level==0 else radius*1.26))
            elif level==2:
                k=(i-start)%8
                if k==0 and any((pt-start)%8==7 for pt in face):
                    k=8
                uv.append(finish.uv('flute_'+color,k/8,.203 if z<5 else 1.))
                normal=Vector((x,y,.236 if z<5 else radius*.33))
            else:
                uv.append(finish.uv('crown_knob',.5+x/(1.31*radius),.5+y/(1.31*radius))
                          if color=='knob' else finish.uv('mould_gray',.5+x/15.,.87+y/62.))
                normal=Vector((x/radius,y/radius,1.08))
            normals.append(normal.normalized())
        tex.append(uv)
    assert bool(stripe!=-1)==mark
    return points,faces,normals,tex,stripe


def optical(p,cid,x,z,d,r,h):
    """Small black circular controls below the ASG-31 camera case."""
    mode=cid=='sight_mode_selector'
    marked=mode or cid=='sight_reticle_int_knob'
    pos,faces,normals,tex,mark=index_wheel(r,h,marked,-tau/6 if mode else 0.,'knob',True)
    p.points((x+a,z+b,d+c) for a,b,c in pos)
    for j,face in enumerate(faces):
        p.face(face,'ivory' if j==mark else 'machined',True,(None,tex[j]))
    p.turned_normals=[Vector((a,-c,b)) for a,b,c in normals]
    return p


def missile(p):
    """The rising index is on the flared shoulder, below the flutes."""
    g=p.g
    pos,faces,normals,tex,mark=index_wheel(10.2,14.2,True,0.,'gray')
    knob=g.mesh_part(p.root,'missile_volume_knob',(-136,-29,0),pos,faces,g.HARDWARE)
    mesh=knob.data
    mesh.materials.append(g.BONE)
    layer=mesh.uv_layers.active.data
    if mesh.polygons[0].normal.x<0:
        mesh.flip_normals()
    baked=[]
    at=0
    for j,f in enumerate(mesh.polygons):
        f.use_smooth=True
        if j==mark:
            f.material_index=1
        for i in f.loop_indices:
            k=faces[j].index(mesh.loops[i].vertex_index)
            layer[i].uv=tex[j][k]
            baked.append(normals[at+k])
        at+=len(faces[j])
    mesh.normals_split_custom_set(baked)
    return knob


def channel_wheel(p,x,y,r,cmd,tile,dark):
    """ARC and TACAN slotted crowns, radial grip flutes and a separate
    collar. Keep the band spindle inside the wheel even when pulled out.
    """
    g=p.g
    band=cmd=='tacan_channel_units'
    # Press the skirt over a rolled perimeter. The exposed lip flares
    # from 2.04 at the outside up to the actual post crown at 2.43.
    # The clinch shoulders and both ends of the bore stay at full size.
    outer=12 if g.tandem and r<8 else 16
    base=[(outer,r+1.2,0),(outer,r+.95,2.04)]
    if band:
        # The band selector has its own fixed spindle.
        base.extend(((12,2.84,2.43),(12,2.84,.04)))
    else:
        base.extend(((10,2.14,2.43),(10,2.14,3.68)))
    points,faces,seams=turned(base)
    if not band:
        faces.append(list(range(len(points)-10,len(points))))
    sleeve=g.mesh_part(p.root,'Turned skirt',(x,y,0),points,faces,g.GRAPHITE)
    mesh=sleeve.data
    if mesh.polygons[0].normal.x<0:
        mesh.flip_normals()
    mesh.materials.append(g.STEEL)
    normals=[]
    for f in mesh.polygons:
        f.use_smooth=True
        if not band and f.index>=seams[-2]:
            f.material_index=1
        for i in f.vertices:
            x0,y0,h=points[i]
            radial=Vector((x0,y0,0.)).normalized()
            if i<2*outer:
                # Round the coined edge in both directions. The covered
                # centre retains a flat bearing plane at the spindle.
                b=-.15 if h<1. else (.63 if f.index<seams[0] else 1.45)
                nrm=(radial+Vector((0.,0.,b))).normalized()
            elif f.index<seams[1] or len(f.vertices)>4:
                nrm=Vector((0.,0.,1.))
            else:nrm=-radial if band else radial
            normals.append(nrm)
    mesh.normals_split_custom_set(normals)
    n=32 if r>7. else 24
    bore=2.94 if band else 2.45
    finish_key='flute_knob' if dark else 'flute_ivory'
    rings=((10,bore,2.2),(10,bore,.26),(n//2,r-.82,.26),(n,r,1.22),(n,r,9.94))
    points,faces,seams=turned(rings)
    start=len(points)-2*n
    for i in range(2*n):
        pt=points[start+i]
        if i%2:
            pt.x*=.935
            pt.y*=.935
        if i>=n:
            pt.z-=.092*(i%2)
    capped(points,faces,n,10.28)
    obj=g.mesh_part(p.root,cmd,(x,y,2.39),points,faces,g.HARDWARE)
    mesh=obj.data
    if mesh.polygons[0].normal.x>0:
        mesh.flip_normals()
    mesh.materials.append(g.INK)
    mesh.materials.append(g.CAP if dark else g.BONE)
    normals=[]
    uv=mesh.uv_layers.active.data
    for j,f in enumerate(mesh.polygons):
        f.use_smooth=True
        lower=j<seams[-2]
        top=j>=seams[-1]
        f.material_index=2 if lower else int(top)
        for k in f.loop_indices:
            i=mesh.loops[k].vertex_index
            a,b,c=points[i]
            if lower:
                normal=f.normal
            elif top:
                uv[k].uv=tile.uv(a*10/r,b*10/r)
                normal=Vector((a*.61/r,b*.61/r,1.))
            else:
                u=(i-start)%8
                if not u and any((v-start)%8==7 for v in f.vertices):u=8
                uv[k].uv=finish.uv(finish_key,u/8,.179 if c<2 else 1.)
                normal=Vector((a,b,-r*.36 if c<2 else r*.51))
            normals.append(normal.normalized())
    mesh.normals_split_custom_set(normals)
    return obj
