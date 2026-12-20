"""F-2 installed MS25041 press-to-test and MS25165 illuminated wheel.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Dimensions and strokes use the local military hardware sheet. The photo
with dark indicators and the lamp-check view distinguish fixed mounting
hardware from the moulded lenses. Knurl, retainer and optical sections
are original construction estimates.
"""
from math import sin, cos, pi, tau, radians
import bpy
import numpy as np
from mathutils import Matrix, Vector

from ocs_mil_std.controls import stamp_ocs_control_extras


def finish(g):
    # Keep the full 24 samples/mm and the original engraved P-02 legend.
    # The installed dark anodized ring carries a pale reverse fill.
    base = g.BEZEL.dest[0]
    key = np.clip((180.-base[...,0])/117,0,1)
    base[...] = np.array([44.,47.,48.])+key[...,None]*np.array([195.,190.,182.])
    # Unused strip alongside the throttle face. Diamond cuts give two
    # independent families of milled grooves on the cylindrical surface.
    t = g.KNURL = g.Tile(1984,0,64,592,7.4,(71,74,73),.376,.69)
    for sign in (-1,1):
        u = (t.z+.74*t.x*sign)*56/(tau*11.1)
        d = np.abs(u-np.round(u))*tau*11.1/56
        t.relief_cut(d-.132,.183,.27)
    t.color += 85*np.exp(-((t.x-2.57)/.34)**2)[...,None]
    t.bake()


def pierced(points,outline,apertures,axis=1):
    """Triangulate a planar land with one or more enclosed openings.
    The supplied perimeter and holes are ordered by their own contours.
    Retain each source index. Project along the normal, in millimetres.
    """
    from mathutils.geometry import delaunay_2d_cdt
    indices=list(outline)
    for contour in apertures:indices.extend(contour)
    rings=[[indices.index(i) for i in loop] for loop in [outline,*apertures]]
    xy=[Vector((points[i][(axis+2)%3],points[i][(axis+1)%3])) for i in indices]
    for loop in rings:
        if sum(xy[i].cross(xy[j]) for i,j in zip(loop,loop[1:]+loop[:1]))<0:
            loop.reverse()
    _,_,faces,src,_,areas=delaunay_2d_cdt(xy,[],rings,0,1.e-6)
    made=[[indices[src[i][0]] for i in tri] for tri,regions in zip(faces,areas,strict=True)
          if regions==[0]]
    assert len(made)==len(indices)+2*len(apertures)-2,(indices,len(made))
    return made


def perforate(obj,face,loops,axis=1):
    """Open a rectangular or circular seat in a planar face.
    Carry its material and its original affine UV chart without moving
    any of the surrounding surfaces or changing texel density.
    """
    import bmesh
    mesh=obj.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    land=bm.faces[face]
    direction=land.normal.copy()
    material=land.material_index
    layer=bm.loops.layers.uv.active
    pts=[v.co*1000 for v in land.verts]
    vertices=list(land.verts)
    def coords(p):
        return [p[(axis+1)%3],p[(axis+2)%3],1.]
    samples=np.array([coords(it.vert.co*1000) for it in land.loops])
    chart=np.array([tuple(it[layer].uv) for it in land.loops])
    transform=np.linalg.lstsq(samples,chart,rcond=None)[0]
    assert np.max(abs(samples@transform-chart))<1.e-6
    edge=list(range(len(pts)))
    holes=[]
    for loop in loops:
        holes.append(list(range(len(pts),len(pts)+len(loop))))
        for p in loop:
            pts.append(Vector(p))
            vertices.append(bm.verts.new(Vector(p)*.001))
    tris=pierced(pts,edge,holes,axis)
    bm.faces.remove(land)
    for tri in tris:
        f=bm.faces.new([vertices[i] for i in tri])
        f.normal_update()
        if f.normal.dot(direction)<0:f.normal_flip()
        f.material_index=material
        for it in f.loops:
            it[layer].uv=coords(it.vert.co*1000)@transform
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def mortise(g,face,obj):
    """The rotating drum runs in the blind mortise of the F-2 casting.
    Ream both cheeks of the sleeve and physically pierce the lightplate.
    The two steel journals rotate with the lever. The black wiper and
    window share an edge rather than intersecting each other or the arm.
    """
    arm=next(o for o in face.children if o.get('ocs_control_id')=='gear_handle')
    for o in list(face.children):
        if o.name.split('.')[0] in ('Recess liner','Lever gate'):
            bpy.data.objects.remove(o,do_unlink=True)
    radius=4.81
    height=8.13
    origin=(0,0,-4)
    lip=g.rect(2*radius,2*height)
    surface,=[f for f in obj.data.polygons if f.normal.y<-.999 and len(f.vertices)>5]
    perforate(obj,surface.index,[[(x,-2.75,z-4) for x,z in lip]])
    # One continuous gasket on the forward opening. The shoulders
    # remain under the pair of plated guide returns.
    outer=[(cos(t),v+sin(t)*8) for v,start in ((22,0),(-8,pi))
           for t in np.linspace(start,start+pi,15)]
    contour=[(x*8,z) for x,z in outer]
    lower=[(x*7.77,v+sin(t)*7.77) for v,start in ((22,0),(-8,pi))
           for t in np.linspace(start,start+pi,15) for x in [cos(t)]]
    n=len(outer)
    upper=[(x,0,z) for x,z in contour]+[(x,-.42,z) for x,z in lower]
    faces=g.strip_faces(n,2)[:-2]
    foot=[(x,-.42,z+7) for x,z in g.rect(9.76,38)]
    rim=list(range(len(upper),len(upper)+4))
    upper.extend(foot)
    faces.extend(pierced(upper,list(range(n,2*n)),[rim]))
    rubber=g.mesh_part(face,'Gate wiper',origin,upper,faces,g.RUBBER)
    if rubber.data.polygons[-1].normal.y>0:rubber.data.flip_normals()
    # Make both short ends and two bored long returns in one mesh.
    frame=foot+[(x,-.78,z) for x,_,z in foot]+[(x,-.78,z) for x,z in lip]+[(x,5.5,z) for x,z in lip]
    index=g.strip_faces(4,3)[:-2]
    index.extend(((8,9,13,12),(10,11,15,14)))
    for s,line in [(-1,[8,11,15,12]),(1,[9,10,14,13])]:
        n=10
        hole=list(range(len(frame),len(frame)+n))
        frame.extend((s*x,2+1.94*cos(tau*i/n),1.94*sin(tau*i/n))
                     for x in (radius,6.47) for i in range(n))
        index.extend(pierced(frame,line,[hole],axis=0))
        index.extend((a,b,b+n,a+n) for a,b in zip(hole,hole[1:]+hole[:1]))
        index.append([a+n for a in hole])
        verts=[(s*x,1.53*cos(tau*i/n),1.53*sin(tau*i/n))
               for x in (4.5,6.14) for i in range(n)]
        cap=list(range(n,2*n))
        pin=g.mesh_part(arm,'Gear axle',g.ZERO,verts,g.strip_faces(n,2)[:-2]+[cap],g.STEEL)
        if pin.data.polygons[-1].normal.x*s<0:pin.data.flip_normals()
    pocket=g.mesh_part(face,'Lever gate',origin,frame,index,g.VOID)
    if pocket.data.polygons[8].normal.z<0:pocket.data.flip_normals()



def indicators(g,gear):
    face = next(o for o in gear.children if o.name=='Gear lightplate')
    std = g.STD['lamps_knobs_grips']['ms25041_press_to_test_lamp']
    r = std['lens_dome_diameter_mm']/2
    h = std['collar_height_mm']
    collar = std['knurled_collar_outer_diameter_mm']/2
    tip = h+std['lens_protrusion_from_collar_mm']
    for key,(x,z,_) in zip('nlr',g.SEATS):
        # Replace the intersecting full-diameter dummy sleeve and three
        # nested collars. The engraved annulus stays fixed to its socket.
        items = [o for o in face.children if abs(o.location.x*1000-x)<.001
                 and abs(o.location.z*1000-z)<.001]
        old = [o for o in items if o.name.startswith(('Diamond ferrule','Rolled lip'))]
        assert len(old)==3, (key,[o.name for o in items])
        for o in old:
            bpy.data.objects.remove(o,do_unlink=True)
        ring = next(o for o in face.children if o.name.startswith('Press ring') and
                    abs(o.location.x*1000-x)<.001 and abs(o.location.z*1000-z)<.001)
        # One common 32-sector seat across the milled wall, engraved
        # ring and socket. The original mismatched edges left a train of
        # small daylight crescents at the bottom edge of the legend.
        bore,edge=8.55,10.55
        steps=32
        surface=ring.data
        surface.clear_geometry()
        row=[(r*sin(a),-.001*h,r*cos(a))
             for i in range(steps) for a in (tau*i/steps,)
             for r in (bore*.001,edge*.001)]
        sector=[(i,i+1,(i+3)%(steps*2),(i+2)%(steps*2))
                for i in range(0,2*steps,2)]
        surface.from_pydata(row,[],sector)
        if surface.polygons[0].normal.y>0:
            surface.flip_normals()
        layer=surface.uv_layers.active or surface.uv_layers.new(name='UVMap')
        layer.name='UVMap'
        for f in surface.polygons:
            for k in f.loop_indices:
                i=surface.loops[k].vertex_index
                a=(i//2-(steps if f.index>=steps//2 and i//2 else 0))*tau/steps
                span=9.55*a
                if abs(span)>10:span=(1 if span>0 else -1)*(10+(abs(span)-10)*.22)
                layer.data[k].uv=g.BEZEL.uv(9.55-(bore,edge)[i%2],span)
        # The returned cylindrical seat ends underneath the engraved rim.
        centre=(x,0,z)
        def band(title,profile,mat,knurl=False):
            n = steps
            points = [(radius*sin(i*tau/n),-depth,radius*cos(i*tau/n)) for radius,depth in profile
                      for i in range(n)]
            body = g.mesh_part(face,title,centre,points,g.strip_faces(n,len(profile))[:-2],mat,smooth=True)
            if knurl:
                layer = body.data.uv_layers.active
                for f in body.data.polygons:
                    for index in f.loop_indices:
                        k=body.data.loops[index].vertex_index
                        _,depth=profile[k//n]
                        j=k%n or (n if f.index%n==n-1 else 0)
                        layer.data[index].uv=g.KNURL.uv(depth-3.4,(j/n-.5)*tau*collar)
        band('Cut knurl',[(collar,0),(collar,6.51)],g.INK,True)
        band('Ferrule return',[(collar,6.51),(edge,h)],g.GRAPHITE)
        band('Pushlight bore',[(bore,h),(8.46,0)],g.DARK)
        lamp=next(o for o in face.children if o.get('ocs_control_id')=='gear_down_lamp_'+key)
        cap=lamp.data.materials[1]
        # The lens stays dark when unpowered. Retain a separate measured
        # warning colour response and original silent lamp binding.
        cap['ocs_lens_rgb']=(.006,.115,.052)
        bs = g.shader(cap).inputs
        bs['Base Color'].default_value=(.003,.020,.012,1)
        bs['Emission Strength'].default_value=0
        bs['Roughness'].default_value=.138
        from .switch_hardware import turned
        # Keep the full bearing diameter and all 28 sectors at the lip.
        # The contracting parallels need fewer knots. The last circle is
        # only 4.81 mm across. Fit the highlight by the meridian slope so
        # unequal-length diagonal edges never pull it towards a vertex.
        rings=((28,r,2.72),(28,r,h),(24,r-.54,h+2.97),
               (20,.697*r,tip-.61),(12,.293*r,tip-.106))
        assert max(d*(1-cos(pi/n)) for n,d,z in rings)<.083
        domed,faces,seams=turned(rings)
        points=[(x,-depth,z) for x,z,depth in domed]
        tip_id=len(points)
        points.append((0.,-tip,0.))
        start=tip_id-rings[-1][0]
        faces.extend((j-1 if j>start else tip_id-1,j,tip_id)
                     for j in range(start,tip_id))
        fresh=g.mesh_part(face,'Sliding lens',centre,points,faces,cap,smooth=True)
        lamp.data=fresh.data
        bpy.data.objects.remove(fresh,do_unlink=True)
        lamp.data.materials.append(g.DARK)
        slope=[Vector((z1-z0,r0-r1)).normalized()
               for (_,r0,z0),(_,r1,z1) in zip(rings,(*rings[1:],(1,0,tip)))]
        normals=[]
        for i,(n,radius,z) in enumerate(rings):
            radial,axial=(slope[max(0,i-1)]+slope[i]).normalized()
            normals.extend(Vector((radial*cos(j*tau/n),-axial,radial*sin(j*tau/n)))
                           for j in range(n))
        normals.append(Vector((0,-1,0)))
        split=[]
        for f in lamp.data.polygons:
            wall=f.index<seams[0]
            f.use_smooth=not wall
            f.material_index=int(wall)
            split.extend(f.normal.copy() if wall else normals[k] for k in f.vertices)
        lamp.data.normals_split_custom_set(split)
        assert all(loop.vector.dot(normals[i.vertex_index])>.9999
                   for i,loop in zip(lamp.data.loops,lamp.data.corner_normals)
                   if i.vertex_index>=56)
        cid='gear_down_test_'+key
        test = g.pivot('Gear test '+key,face,centre)
        stamp_ocs_control_extras(test,cid,'momentary',0,'y',0.,'0.0,1.0','pushbutton_momentary')
        test['ocs_travel_mm']=std['press_travel_mm']
        lamp['ocs_press_id']=cid
        lamp.parent=test
        lamp.location=g.ZERO


def shift_arm(g,arm,center,flat):
    """Open the old solid shank at both ends. Seat the chamfered
    forging on two real flats, through the socket in the MS25165.
    No opaque arm inside the warning light. All dimensions are mm
    relative to the wheel centre. Both parts turn together.
    """
    for key in ('Forged lever','Lever root'):
        o,=[o for o in arm.children if o.name.split('.')[0]==key]
        bpy.data.objects.remove(o,do_unlink=True)
    # Front face of the trunnion. Keep the 9 mm bearing shoulders.
    assert abs(center.y+49.)<.001
    a=np.linspace(-3*pi/4,3*pi/4,19)
    pts=[(x,49+7*cos(t),7*sin(t)) for x in (-4.5,4.5) for t in a]
    root=g.mesh_part(arm,'Lever trunnion',center,pts,g.strip_faces(len(a),2),g.DARK)
    for f in list(root.data.polygons)[:len(a)-1]:
        f.use_smooth=True
    pts=[]
    for y,x,z,c in ((flat,3.05,1.81,.39),(17.92,3.05,4.46,.97),
                    (19.45,3.5,4.75,1.4),(49-7*cos(pi/4),3.5,4.75,1.4)):
        pts.extend((u,y,v) for u,v in [(x,z-c),(x-c,z),(-x+c,z),(-x,z-c),
                                      (-x,-z+c),(-x+c,-z),(x-c,-z),(x,-z+c)])
    bar=g.mesh_part(arm,'Forged lever',center,pts,g.strip_faces(8,4)[:-2],g.CAP)
    if bar.data.polygons[0].normal.x<0:bar.data.flip_normals()


def radial_arc(g,parent,name,center,section,mat):
    """Close each end of the lamp and its reflector on either side
    of the angular entrance for the forged arm."""
    count=21
    a=np.linspace(radians(18),radians(342),count+1)
    q=len(section)
    points=[(x,r*cos(t),r*sin(t)) for t in a for r,x in section]
    arc=g.mesh_part(parent,name,center,points,g.strip_faces(q,count+1),mat,smooth=True)
    for f in list(arc.data.polygons)[-2:]:
        f.use_smooth=False
    return arc


def moulding(g,arm,center,radius,half,hub,ribs):
    """Closed acrylic casting with a four-sided radial socket. The 18
    crests retain their pitch. The shoulder at 5.54 mm has a nearly
    circular runout with a 0.09 mm residual flute. Model its high and
    low stations and retain every land on the raised tread.
    """
    assert ribs==18
    points,rows,faces=[],[],[]
    for x,r,d in [(-half,hub,0),(-half,14.2,0),(-5.54,17.09,.09),
                  (-3.19,radius,.48),(3.19,radius,.48),(5.54,17.09,.09),
                  (half,14.2,0),(half,hub,0)]:
        row=[]
        if d>.1:
            angles=[((i+f)*tau/ribs,gap) for i in range(ribs)
                    for f,gap in ((-.218,0),(.218,0),(.5,d))]
        else:
            steps=24 if r==hub else 2*ribs
            angles=[(i*tau/steps,i%2*d) for i in range(steps)]
        for a,cut in angles:
            row.append(len(points))
            points.append((x,(r-cut)*cos(a),(r-cut)*sin(a)))
        rows.append(row)
    def join(a,b):
        faces.extend((l,m,n,k) for l,m,n,k in zip(a,a[1:],b[1:],b))
    def blend(inner,outer):
        # Two to three spans per sector. No slivers at the transition.
        for i in range(len(inner)//2):
            u,v,w=inner[2*i-1],inner[2*i],inner[2*i+1]
            s,t,l,m=outer[3*i-1],outer[3*i],outer[3*i+1],outer[3*i+2]
            faces.extend([(u,v,t,s),(v,l,t),(v,w,m,l)])
    def cheek(inner,outer):
        for i in range(len(inner)//2):
            u,v,w=inner[2*i],inner[2*i+1],inner[(2*i+2)%len(inner)]
            s,t,l,m=outer[3*i],outer[3*i+1],outer[3*i+2],outer[(3*i+3)%len(outer)]
            faces.extend([(u,v,t,s),(v,l,t),(v,w,m,l)])
    for a,b,c,d in (rows[:4],rows[:3:-1]):
        cheek(a,b)
        join(b+b[:1],c+c[:1])
        blend(c,d)
    join(rows[3][3:-1],rows[4][3:-1])
    # The entrance lies between -15.64 and +15.64 deg of the tread.
    # Each lip begins at the first shoulder of a full-height crest.
    first=len(faces)
    a,b=rows[0],rows[7]
    join(a[2:-1],b[2:-1])
    slots=[]
    for row,rim,x in ((a,rows[3],-3.19),(b,rows[4],3.19)):
        throat=list(range(len(points),len(points)+3))
        points.extend((x,points[row[j]][1],points[row[j]][2]) for j in (-1,0,1))
        slots.append(throat)
        join([row[-1],row[0],row[1]],throat)
        s,t,l=throat
        u,v,w,o,p,q=[rim[j] for j in (-2,-1,0,1,2,3)]
        faces.extend(((s,u,v),(s,v,w,t),(t,w,o),(t,o,p,l),(l,p,q)))
    for j,k in ((-1,-2),(1,3)):
        m,n=(throat[0 if j<0 else 2] for throat in slots)
        h=2*j
        faces.extend(((a[h],a[j],m),(a[h],m,n,b[h]),(b[h],n,b[j]),
                      (m,rows[3][k],rows[4][k],n)))
    shell=g.mesh_part(arm,'Tread and cheeks',center,points,faces,g.AMBER)
    bore=set(rows[0]+rows[7]+slots[0]+slots[1])
    for f in shell.data.polygons:
        f.use_smooth=((f.index<first and abs(f.normal.x)<.98)
                      or bore.issuperset(f.vertices))
    return shell


def wheel(g,arm,lamp,center):
    std=g.STD['lamps_knobs_grips']['ms25165_landing_gear_wheel_knob']
    radius,half,hub = [std[k]/2 for k in
       ('wheel_outer_diameter_mm','wheel_thickness_mm','hub_recess_diameter_mm')]
    ribs=std['tread_rib_count']
    moulding(g,arm,center,radius,half,hub,ribs)
    acrylic=g.shader(g.AMBER).inputs
    acrylic['Base Color'].default_value=(.163,.17,.175,1)
    acrylic['Roughness'].default_value=.14
    acrylic['Alpha'].default_value=.227
    g.AMBER.use_backface_culling=True
    # Press the dark annular retainers directly into the axle shoulders.
    # The two metals now share a continuous tapered joint, with no extra
    # broad faces 0.02 mm apart. Fit under the innermost lamp-bore chord.
    n=16
    end=[(5.45,7.51),(7.5,7.38),(8.06,6.84),(8.68,7.18),(hub-.18,6.74)]
    assert end[-1][0]<hub*cos(pi/24)
    profile=[(r,-t) for r,t in end]+list(reversed(end))
    collars=[(x,r*cos(tau*(i+.5)/n),r*sin(tau*(i+.5)/n)) for r,x in profile for i in range(n)]
    shift_arm(g,arm,center,end[-1][0]*cos(pi/n))
    axle=g.mesh_part(arm,'Axle and lock washers',center,collars,
                     g.strip_faces(n,len(profile)),g.NICKEL,smooth=True)
    axle.data.materials.append(g.GRAPHITE)
    for f in axle.data.polygons:
        strip=f.index//n
        f.material_index=int(strip in (2,3,5,6))
        f.use_smooth=strip<9
    axle.data.set_sharp_from_angle(angle=.89)
    # Cold-formed reflector with mildly dished sides and a polished bead.
    # Keep the full 34.44 mm outer diameter and 1.22 mm axial thickness.
    rim=radial_arc(g,arm,'Reflector band',center,[(14.92,-.61),(17.22,-.54),(17.22,.54),
                   (14.92,.61)],g.NICKEL)
    normals=[]
    for f in rim.data.polygons:
        for i in f.vertices:
            x,y,z=rim.data.vertices[i].co
            q=Vector((0.,y,z)).normalized()
            if not f.use_smooth:
                q=f.normal.copy()
            elif abs(f.normal.x)>.5:
                q=Vector((1 if x>0 else -1,0,0))+q*(.56 if y*y+z*z>.016**2 else -.41)
            elif q.dot(f.normal)<0:
                q=-q
            else:q.x=.69 if x>0 else -.69
            normals.append(q.normalized())
    rim.data.normals_split_custom_set(normals)
    # The original centre crowns are 7.50 mm off axis. They land on
    # the 7.51 mm hub faces. The two smaller screws per side bear
    # against the flat cheek, with separate cross recesses.
    from .fasteners import crown
    for o in arm.children:
        if o.name.startswith('Recessed screw'):
            assert abs(abs(o.location.x)-.0075)<1.e-6
            o.location.x=.00751 if o.location.x>0 else -.00751
    for sign in (-1,1):
        basis=g.SIDE @ Matrix.Rotation(pi if sign<0 else 0,3,'Y')
        for a in (radians(47),radians(227)):
            offset=Vector((sign*half,12.02*cos(a),12.02*sin(a)))
            crown(g,arm,'Cheek screw',center+offset,2.,.58,
                  basis @ Matrix.Rotation(sign*radians(32),3,'Z'))
    ruby=g.shader(g.RUBY).inputs
    ruby['Base Color'].default_value=(.06,.045,.042,1)
    ruby['Roughness'].default_value=.16
    ruby['Emission Strength'].default_value=0
    radial_arc(g,lamp,'Ruby diffuser',g.ZERO,[(14.67,-1.75),(14.67,1.75),
               (11.37,3.69),(10.03,3.69),(10.03,-3.69),(11.37,-3.69)],g.RUBY)
