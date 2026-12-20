"""Installed MIL-DTL-3950 controls, bearings and rolled MS25224 covers.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import atan2, cos, sin, tau

from mathutils import Vector
import numpy as np

from . import hardware_finish as finish


RETURN = .56


def fastener_art(p,key):
    """Machine turning, 15/32-32 bush and lock-button knurl."""
    x,y=p.u,p.v
    if key=='turret':
        p.coat((104,106,104),.35,.63)
        z=15.2*y
        flank=np.clip((z-2.4)*2,0,1)*np.clip((13.73-z)*2,0,1)
        braid=abs(np.sin(24*tau*x+z*3.1)*np.sin(24*tau*x-z*3.1))
        p.mix(braid*flank,(47,51,54),.49,.49,-.142)
        p.mix(np.clip((.34-abs(abs(z-7.6)-5.29))*4.9,0,1),
              (36,39,40),.54,.44,-.14)
        return
    p.coat((104,104,98),.37,.66)
    z=y*7.1
    edge=1-np.clip(abs(z-1.85)*3.,0,1)
    p.mix(edge,(139,137,127),.28,.72,.073)
    p.mix(np.clip((z-1.85)*7,0,1),(132,131,126),.32,.74)
    p.mix(np.clip((.15-abs(z-2.025))*7.5,0,1),(47,48,47),.48,.52,-.125)
    flank=np.clip((z-2.15)*5,0,1)*np.clip((4.25-z)*5,0,1)
    screw=abs((z/(25.4/32)-x)%1.-.5)*2.
    p.mix(flank*screw,(70,72,74),.43,.62,-.156)
    p.mix(np.clip((.28-abs(z-4.2))*4.5,0,1),(178,178,167),.32,.85,.066)
    p.mix(np.clip((z-4.41)*5.,0,1),(98,98,92),.39,.54,-.073)
    p.mix(np.clip((.3-abs(z-5.14))*4.7,0,1),(54,56,57),.45,.43,-.09)
    color=(142,52,39) if key=='gasket' else (43,45,46)
    p.mix(np.clip((z-5.46)*4.,0,1),color,.54,.14,.084)
    p.mix(np.clip((z-6.63)*5.,0,1),(24,26,27),.53,.07,-.21)


def turned(sections):
    """One manifold strip between successively indexed unequal rings.
    A shared sector crossing creates a quadrilateral, never a T seam.
    """
    points,faces,seams=[],[],[]
    for j,(n,r,z) in enumerate(sections):
        offset=len(points)
        points.extend(Vector((r*cos(tau*i/n),r*sin(tau*i/n),z)) for i in range(n))
        if j==0:
            continue
        last=sections[j-1][0]
        start=offset-last
        i=k=0
        while i<last or k<n:
            a=(i+1)*n
            b=(k+1)*last
            indices=[start+i%last]
            if a<=b:
                i+=1
                indices.append(start+i%last)
            if a>=b:
                indices.append(offset+(k+1)%n)
            indices.append(offset+k%n)
            if a>=b:
                k+=1
            faces.append(indices)
        seams.append(len(faces))
    return points,faces,seams


def bat_dome(points,faces,d,h):
    """Cap a tapered chrome bat with staggered geodesic courses.

    The ten-sector equator has the full 6.10 diameter. Offsetting the
    intermediate course half a sector makes the curved end more nearly
    spherical than parallel meridians, especially near the pole.
    """
    root=len(points)-10
    a=len(points)
    for count,phase,latitude in ((10,.5,32),(5,0.,60)):
        t=tau*latitude/360
        r=(d+.052)*cos(t)
        z=h-d+(d+.052)*sin(t)
        for j in range(count):
            q=tau*(j+phase)/count
            points.append(Vector((r*cos(q),r*sin(q),z)))
    start=len(faces)
    for k in range(10):
        j=(k+1)%10
        faces.extend(((root+k,root+j,a+k),(a+k,root+j,a+j)))
    for i in range(5):
        x,y=2*i,a+10+i
        w=a+10+(i+1)%5
        faces.extend(((a+x,a+x+1,w),(a+x,w,y),(y,a+(x-1)%10,a+x)))
    points.append(Vector((0,0,h)))
    faces.extend((a+10+i,a+10+(i+1)%5,a+15) for i in range(5))
    # Bound actual chord and pole error in millimetres at every face.
    origin=Vector((0,0,h-d))
    for face in faces[start:]:
        x,y,z=(points[i]-origin for i in face)
        n=(y-x).cross(z-x).normalized()
        assert 0<d-n.dot(x)<.189 and max(x.length,y.length,z.length)-d<.053


def collar(p,x,y,key):
    g=p.g
    sw=g.STD['switches_mil_s_3950']
    spec=sw['ms24523_bat_toggle']
    r=spec['hex_nut_across_flats_mm']/3**.5
    a=spec['bushing_outer_diameter_mm']*.5
    lock=key in ('select_jett_sw','fuel_auto_balance_sw')
    # Slope the lip down into the socket. The cam pin and 3.6 mm
    # spindle emerge through a real opening at the foot of the lip.
    if lock:
        size=sw['ms24659_pull_to_unlock_toggle']
        d=size['locking_turret_diameter_mm']/2
        h=size['locking_turret_height_mm']
        # The cam lever rocks in the turret. The small captive lifting
        # rod slides through a second bore at the base of the same casting.
        rings=((6,r,0),(6,r,2),(12,a,2),(12,a,4.2),
               (12,d,4.58),(12,d,h-.6),(12,4.94,h),(12,4.03,h),(12,3.85,2.39),
               (10,1.41,3.34),(10,1.41,.021))
        tex=[0,1.86,2.05,4.24,4.62,4.86,5.23,6.27,6.59,6.81,7.1]
    else:
        rings=((6,r,0),(6,r,2),(12,a,2),(12,a,4.2),(8,2.68,3.92))
        tex=[0,1.86,2.05,4.24,7.1]
    points,faces,seams=turned(rings)
    # UVs refer to the unwound bushing. The separate upper ring
    # remains twelve-sided even on the small panel-mounted locks.
    tile='gasket' if key in ('pitot_heat_sw','lighting_beacon_sw','comm_antenna_sw',
                             'bombs_arm_sw') else 'collar'
    def uv(face,v):
        u=(atan2(v.y,v.x)/tau)%1.
        if u<.01 and face.center.y<0: u=1.
        r=v.xy.length
        band=min(range(len(rings)),key=lambda i:abs(r-rings[i][1])+abs(v.z-rings[i][2]))
        return finish.uv(tile,u,tex[band]/7.1)
    piece=g.mesh_part(p.root,'Switch bearing',(x,y,0),points,faces,g.HARDWARE,uv=uv)
    m=piece.data
    if m.polygons[0].normal.x<0: m.flip_normals()
    normals=[]
    for f in m.polygons:
        i=f.index
        f.use_smooth=i>=seams[0]
        for v in f.vertices:
            u,t,z=points[v]
            if i<seams[0]:
                n=f.normal
            elif i<seams[1]:
                n=Vector((u*.015,t*.015,1.))
            elif i<seams[2]:
                n=Vector((u,t,1.62 if z>4 else -.34))
            elif not lock:
                n=Vector((u*(.056 if z>4 else -.071),t*(.056 if z>4 else -.071),1.))
            else:
                n=f.normal
            normals.append(n.normalized())
    m.normals_split_custom_set(normals)
    if getattr(p,'wells',{}).get((x,y)):
        # Thin, dark keyed seat under the hex. The visible nut is still
        # exactly 2 mm. Both its base and pivot are on the original datum.
        pts=[(u,v,h) for h in (-RETURN,0) for u,v,_ in points[:6]]
        g.mesh_part(p.root,'Toggle key',(x,y,0),pts,
                    g.strip_faces(6,2)[:-2],g.DARK)


def bat(p,x,y,key,tip):
    """Low swivel centre, spherical rolled chrome end or push-on cap."""
    g=p.g
    spec=g.STD['switches_mil_s_3950']
    sw=spec['ms24523_bat_toggle']
    r=sw['bat_root_diameter_mm']*.5
    d=sw['bat_tip_diameter_mm']*.5
    h=sw['bat_length_from_bushing_mm']
    lock=key in ('select_jett_sw','fuel_auto_balance_sw')
    if lock:
        # Keep the inherited 2.5 mm carriage. 2.40 mm of travel clears
        # the detent, with a tenth of a millimetre of free travel.
        s=spec['ms24659_pull_to_unlock_toggle']
        z0=7.62
        c=s['cap_outer_diameter_mm']/2
        length=s['cap_length_mm']
        h=z0+length
        rings=[(10,1.78,-.23),(10,1.78,z0),(16,c-.37,z0),
               (16,c,z0+.68),(16,c,h-.66),(16,c-.65,h),
               (10,1.76,h),(10,1.32,h+.43)]
    elif key=='landing_taxi_light_sw':
        rings=[(8,r,-1.4),(10,2.1,7.31),(10,2.26,8.38)]
    elif tip:
        b=4.37 if key=='bombs_arm_sw' else 3.53
        z0=7.14 if key=='bombs_arm_sw' else 6.45
        rings=[(8,r,-1.4),(8,r,z0),(10,b-.42,z0),
               (10,b,z0+.73),(10,b,h-2.85),(10,b*.76,h-.91)]
    else:
        rings=[(8,r,-1.4),(10,d,h-d)]
    points,faces,seams=turned(rings)
    n=rings[-1][0]
    ring=len(points)-n
    if key=='landing_taxi_light_sw':
        faces.append(list(range(ring,len(points))))
    elif not lock and not tip:
        bat_dome(points,faces,d,h)
    else:
        points.append(Vector((0,0,h+.76 if lock else h)))
        faces.extend((ring+i,ring+(i+1)%n,len(points)-1) for i in range(n))
    def tex(f,v):
        if not lock or f.index<seams[1] or f.index>=seams[4]:
            return
        u=(atan2(v.y,v.x)/tau)%1.
        if u<.01 and f.center.y<0: u=1.
        return finish.uv('turret',u,(v.z-z0)/length)
    o=g.mesh_part(p.root,'Bat',(x,y,4.2),points,faces,g.STEEL,uv=tex)
    m=o.data
    if m.polygons[0].normal.x<0: m.flip_normals()
    if tip or lock: m.materials.append(tip or g.HARDWARE)
    if lock: m.materials.append(g.CAP)
    normals=[]
    for f in m.polygons:
        f.use_smooth=True
        if tip:
            f.material_index=int(f.index>=seams[0])
        if lock:
            f.material_index=2 if seams[4]<=f.index<seams[5] else int(seams[1]<=f.index<seams[4])
        for i in f.vertices:
            u,v,z=points[i]
            if f.index<seams[0]: n=Vector((u,v,-.21 if not lock and not tip else 0.))
            elif lock or tip:
                if lock and f.index>=seams[5]:
                    n=Vector((u,v,z-h+1.31))
                elif f.index<seams[1] or (lock and f.index>=seams[4]):
                    n=f.normal
                elif z>=h-3:
                    n=Vector((u,v,max(0,z-h+3.2)))
                else:
                    n=Vector((u,v,-.92 if z<z0+.66 else -.15))
            elif key=='landing_taxi_light_sw':
                n=f.normal
            else:
                n=Vector((u,v,z-h+d))
            normals.append(n.normalized())
    m.normals_split_custom_set(normals)
    return o


def enamel(p,key):
    a,b=p.x,p.z
    if key=='safety':
        p.coat((213,153,39),.44,.09)
        edge=np.clip((2.42-abs((a+6.35)%12.7-6.35))*p.px+.5,0,1)
        p.mix(edge,(29,30,27),.5,.057,.021)
        return
    p.coat((148,45,38),.423,.091)
    if key=='inside':
        p.mix(.25+.12*np.cos(a*.149),(116,28,27),.51,.109)
        return
    # Flat paint on the moulded upper spine, offset reference origin
    # below the hinge. Mark the small witness puncture and its rubbed lip.
    x=-b
    y=a-20.
    d=np.hypot(x,y+36.28)
    p.mix((1.17-d)*5.2,(174,92,77),.45,.24,.114)
    p.mix((.88-d)*6.3,(38,25,24),.61,.073,-.41)
    p.ao-=np.clip((.73-d)*3.21,0,.8)
    if key=='arrow':
        g=np.maximum(abs(x)-3.62,abs(y+23.35)-9.6)
        p.mix((.27-g)*4.21,(102,28,24),.48,.13,-.073)
        p.mix((-g)*3.72,(172,78,72),.38,.12,.082)
        shaft=np.maximum(abs(x)-1.16,abs(y+25.1)-6.7)
        head=np.maximum(-19.37-y,abs(x)-(-15.26-y)*.68)
        p.mix((.11-np.minimum(head,shaft))*5.6,(233,226,208),.43,.045,.045)


def seated_hinge(g,root,hinge,w):
    """One 2 mm pin through both journals, with a raised, peened
    impression on each fixed ear. Keep the stock pressed up against
    the supporting lightplate. The floor itself closes the bottom.
    """
    h=hinge[2]+RETURN
    seat=w/2+.18
    end=w/2+2.4
    n=9
    vertices=[g.SIDE@Vector((cos(tau*i/n),sin(tau*i/n),ax))
              for ax in (-seat,seat) for i in range(n)]
    pin=g.mesh_part(root,'Hinge shaft',hinge,vertices,
                    g.strip_faces(n,2)[:-2],g.STEEL,smooth=True)
    if pin.data.polygons[0].normal.dot(pin.data.polygons[0].center)<0:
        pin.data.flip_normals()
    arc=[(2.65*cos(a),2.65*sin(a)) for a in np.linspace(0,tau/2,n-2)]
    shoulder=[(2.65,-h),*arc,(-2.65,-h)]
    def uv(f,v):
        if abs(v.x)>=end-.001:
            return finish.uv('pin_cap',.5+11.6*v.y/64,.5+11.6*(v.z+1.)/98)
    for side in (-1,1):
        points=[(side*x,y,z) for x in (seat,end) for y,z in shoulder]
        points.append((side*(end+.082),0.,0.))
        skin=g.strip_faces(n,2)[:n-1]+[list(range(n))]
        skin.extend((n+(i-1)%n,n+i,2*n) for i in range(n))
        ear=g.mesh_part(root,'Hinge ear',hinge,points,skin,g.DARK,uv=uv)
        m=ear.data
        m.materials.append(g.HARDWARE)
        if m.polygons[-1].normal.x*side<0:
            m.flip_normals()
        for f in m.polygons:
            f.use_smooth=f.index<n-1
            f.material_index=int(f.index>=n)


def channel(g,part,w,wall,length,height,pin,arrow,hazard):
    """One bent sheet, rolled outside and inside corners and two real
    through journals. The section follows the rising folded crown.
    """
    from mathutils.geometry import delaunay_2d_cdt
    from math import pi
    from collections import Counter
    r=2.51
    inner=r-wall
    a=w/2-r
    end=3-length
    top=height-pin
    path=np.array([(end,top-3.11),(end+.81,top-1.1),(end+2.86,top),
                  (-11.1,top),(-8.72,top-.9),(-7.26,top-2.43),(1.74,4.25)])
    actual=np.diff(path,axis=0)
    dy,dz=(actual/np.linalg.norm(actual,axis=1)[:,None]).T
    normals=np.array([dz,-dy]).T
    # Offset the sheet along both incident normals at a station.
    joins=normals[:-1]+normals[1:]
    joins/=np.sum(joins*normals[:-1],axis=1)[:,None]
    normals=np.vstack((normals[0],joins,normals[-1]))
    verts=[]
    faces=[]
    # At the two sides the last two columns share coordinates in the
    # YZ plane but retain the full wall thickness in X.
    sections=[]
    outer_faces=[]
    def point(x,q):
        verts.append(Vector((x,*q)))
        return len(verts)-1
    def strip(A,B,exposed=False):
        for i in range(1,len(A)):
            if exposed:
                outer_faces.append(len(faces))
            faces.append([A[i-1],A[i],B[i],B[i-1]])
    for q,t in zip(path,normals,strict=True):
        row=[]
        for size in (r,inner):
            arc=[]
            for j in (-3,-2,-1,1,2,3):
                u=(abs(j)-1)*pi/4
                x=(1 if j>0 else -1)*(a+size*sin(u))
                arc.append(point(x,q+t*(r-size*cos(u))))
            if sections:
                strip(sections[-1][len(row)],arc,not row)
            row.append(arc)
        sections.append(row)
    strip(*sections[0])
    strip(*sections[-1])
    # Cheeks on the long sides. One rigid pin crosses both 2.5 mm
    # diameter apertures. All returns are part of the same closed skin.
    n=10
    for side in (1,-1):
        col=0 if side<0 else 5
        loops=[]
        for layer,rad in enumerate((w/2,w/2-wall)):
            edge=[row[layer][col] for row in sections]
            edge.extend(point(side*rad,q) for q in (
                    (1.69,2.27),(2.58,.94),(2.58,-.25),(1.57,-1.74),
                    (-1.96,-1.74),(-6.7,-1.43),(-34.4,-1.43),(-38.71,-.93),
                    (-40.3,.6),(end,2.85)))
            hole=[point(side*rad,(1.27*cos(tau*i/n),1.27*sin(tau*i/n))) for i in range(n)]
            v=edge+hole
            outside=list(range(len(edge)))
            bore=list(range(len(edge),len(v)))
            _,_,triangles,src,_,areas=delaunay_2d_cdt(
                [Vector(tuple(verts[i].yz)) for i in v],[],[outside[::-1],bore],0,1e-6)
            for tri,area in zip(triangles,areas):
                if area==[0]:
                    faces.append([v[src[j][0]] for j in tri])
            loops.append((edge[len(sections)-1:]+[edge[0]],hole+[hole[0]]))
        for outer,inner in zip(*loops,strict=True):
            strip(outer,inner)
    # The bridge end planes, rolled corners and two annuli meet only
    # on shared edges. Prove the folded sheet is a connected manifold.
    edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
    assert set(edges.values())=={2},part.name
    def tex(f,v):
        x,y,z=v
        if hazard:
            # Mask follows the return and both bearing cheeks.
            u=.84*x-y+.63*z-31
            # Preserve stripe phase but project the other coordinate
            # along whichever transverse axis spans this face best.
            # In particular, a hinge return lies almost at 1 : .63.
            i,j,k=f.normal
            q=x if abs(.63*j+k)>abs(i+.84*j) else z-10
            return finish.uv('safety',.5+u/81,.5+q/26)
        if f.index in outer_faces:
            return finish.uv('arrow' if arrow else 'vermilion',.5+(y+20)/48,.5-x/20)
        # Independent projection of the underside and side walls.
        if abs(f.normal.x)>.55:
            a,b=y+19.6,z-9.64
        elif abs(f.normal.z)>.57:
            a,b=y+19.6,-x
        else:
            a,b=z-9.64,x
        return finish.uv('inside',.5+a/48,.5+b/25)
    o=g.mesh_part(part,'Safety cover',(0,0,0),verts,faces,g.HARDWARE,uv=tex)
    mesh=o.data
    for f in mesh.polygons:
        f.use_smooth=f.index<10*(len(sections)-1)
    mesh.set_sharp_from_angle(angle=.98)
    return o


def fitted_plate(p):
    """Machine the guard recesses into the MIL-DTL-7788 acrylic plate.

    Preserve the dimensions, datum and material slots from the standard
    builder. Vertical assemblies have a distinct carrier, including
    the diagonal break between armament and selective jettison.
    """
    from mathutils.geometry import delaunay_2d_cdt
    g=p.g
    t=p.t
    w,h=p.w/2,p.h/2
    spec=g.STD['panels_dzus_ms25212']['mil_dtl_7788_type_iii_lightplate']
    bezel=spec['backplate_edge_reveal_mm']
    bevel=spec['outer_chamfer_mm']
    face=spec['acrylic_faceplate_thickness_mm']
    back=spec['aluminum_backplate_thickness_mm']
    keys=set(p.wells.values())
    fuel='fuel_shutoff_l_guard' in keys
    from .f2_vertical import inset, within
    pts=[]
    faces=[]
    paint=[]
    def poly(ids,m=0):
        faces.append(tuple(ids))
        paint.append(m)
    def contour(q,z):
        base=len(pts)
        pts.extend((x*.001,y*.001,z*.001) for x,y in q)
        return list(range(base,len(pts)))
    def join(lo,hi,m):
        for j in range(len(lo)):
            poly([lo[j-1],lo[j],hi[j],hi[j-1]],m)
    rect=[(-w,-h),(w,-h),(w,h),(-w,h)]
    # Leave room for the upper corner of the instructor start panel.
    if p.section_name=='Override':
        rect=[(-87.16,-h),(w,-h),(w,h),(-87.16,h)]
    base=contour(rect,-back)
    mount=contour(rect,0)
    poly(base[::-1],1)
    poly(mount,1)
    join(base,mount,1)
    if p.section:
        outlines=p.section
    else:
        outlines=[inset(rect,bezel)]
    apertures=[]
    for index,shape in enumerate(outlines):
        slab=contour(shape,0)
        shoulder=contour(shape,face-bevel)
        summit=inset(shape,bevel)
        upper=contour(summit,face)
        apertures.append(upper)
        # Match exposed plate edge paint on the two oxygen surrounds.
        rim=int(p.section_name=='Rear oxygen' or
                (index==1 and p.section_name=='Generators and oxygen'))
        poly(slab[::-1],rim)
        join(slab,shoulder,rim)
        join(shoulder,upper,rim)
    islands=len(apertures)
    if p.section:
        # A measured three-dimensional fastener must have a complete
        # bed. Check the full grommet circle, including the rolled edge.
        from .f2_vertical import STUDS
        radii=g.STD['panels_dzus_ms25212']['dzus_stud_aj5']['grommet_outer_diameter_mm']/2
        angle=np.arange(36)*tau/36
        for u,v in STUDS[p.section_name]:
            x,y=u+radii*np.cos(angle),v+radii*np.sin(angle)
            assert any(within(x,y,inset(q,bevel)).all() for q in outlines), (p.section_name,u,v)
    groups=[[pt] for pt in p.wells]
    if fuel:
        groups=[list(p.wells)]
    for group in groups:
        spans,y=zip(*group)
        assert len(set(y))==1
        left=max(min(spans)-12.87,-w+bevel+bezel+.22)
        right=max(spans)+12.87
        bottom=y[0]-23.67
        top=y[0]+24.45
        assert (left+11.4<min(spans) and right<w-bevel-bezel and
                bottom>-h+bevel+bezel and top<h-bevel-bezel),(keys,group,w,h)
        r=3.27
        corners=[(right-r,top-r),(left+r,top-r),(left+r,bottom+r),(right-r,bottom+r)]
        def opening(rad,z):
            ring=[]
            for j,(u,v) in enumerate(corners):
                for i in (0,.5,1):
                    a=tau*.25*(i+j)
                    ring.append((u+rad*cos(a),v+rad*sin(a)))
            return contour(ring,z)
        hole=opening(r,face)
        floor=opening(r-.41,face-RETURN)
        apertures.append(hole)
        join(hole,floor,0)
        poly(floor,3)
        # Brushed retainer, pressed perimeter and witness indentation
        # just below the hinge. Finish and inset depth are estimates.
        x=t.x-(right+left)*.5
        z=t.z-(top+bottom)*.5
        a=abs(x)-(right-left)*.5+r
        b=abs(z)-(top-bottom)*.5+r
        d=np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-r
        floor=d<-.24
        t.color[floor]=(127,132,135) if fuel else (78,82,87)
        t.ao[floor]*=.94
        t.relief_cut(abs(d+1.09)-.23,.16,.36)
        for u,v in group:
            dx,dz=t.x-u,t.z-v
            r0=np.hypot(dx,dz)
            t.relief_cut(abs(r0-8.43)-.17,.14,.34)
            t.color[r0<8.31]=(49,53,56)
            t.ao*=np.clip(.49+.11*(r0-7.1),.53,1.)
            r1=np.hypot(dx,dz-21.71)
            t.relief_cut(r1-.68,.28,.32)
            t.color[r1<.68]=(42,47,49)
    # Triangulate only the common outer face and retain the original
    # boundary vertices on every edge of every aperture.
    refs=[i for row in apertures for i in row]
    loops=[[refs.index(i) for i in row] for row in apertures]
    _,_,triangles,source,_,ids=delaunay_2d_cdt(
        [Vector(pts[i][:2])*1000 for i in refs],[],loops,0,1.e-6)
    for tri,area in zip(triangles,ids,strict=True):
        if len(area)==1 and area[0]<islands:
            assert all(len(source[j])==1 for j in tri),p.section_name
            poly([refs[source[j][0]] for j in tri],3)
    from collections import Counter
    edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
    assert set(edges.values())=={2},keys
    mesh=p.face.data
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    mesh.clear_geometry()
    mesh.from_pydata(pts,[],faces)
    mesh.update()
    for poly,m in zip(mesh.polygons,paint,strict=True):
        poly.material_index=m
        if m==3:
            assert poly.normal.z>.999
    g.project(p.face,lambda f,v:t.uv(v.x,v.y) if f.material_index==3 else None)
