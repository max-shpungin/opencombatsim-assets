"""Installed Northrop seat hardware. Eye-relative Blender millimetres.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The angular lost motion and mechanical lock are documented in Fig. 1-70.
The linkage behind the fixed elbow guard is not illustrated. Its pin
centres, final brace sweep and the travel of the HBU catch are estimates.
"""
from math import cos, sin, tau, sqrt

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import numpy as np

from .ejection_seat import Batch, BAT, X, Y, Z, rounded, inset


def journal(group,point,axis,profile,finishes,n=12):
    """Turn a ring through the complete axial section, including the bore."""
    basis=Z.rotation_difference(axis)
    radial=[basis@Vector((cos(i*tau/n),sin(i*tau/n),0)) for i in range(n)]
    rings=[[point+axis*z+r*d for d in radial] for z,r in profile]
    group.loft(rings,finishes[0],sides=finishes,loop=True)


def through(group,pivot,radius,slices,rows,edge,cap,coords=None):
    """Cut a circular bore through the actual rounded YZ section.
    A polar projection from the pivot would leave an oversized gap
    between sectors on the heel of a long, narrow moulding.
    """
    outer=len(rows[0])
    def add(row):
        base=len(group.points)
        group.points.extend(row)
        return list(range(base,base+len(row)))
    def join(rings,materials):
        for j,(a,c) in enumerate(zip(rings,rings[1:])):
            m=materials[j]
            for i in range(len(a)):
                k=(i+1)%len(a)
                face=[a[i],a[k],c[k],c[i]]
                u=coords(face) if m=='stripe' else group.paint(face,m)
                group.face(face,m,u)
    v=np.asarray(rows).reshape(-1,3)
    group.chart=((v.max(0)+v.min(0))*.5,np.ptp(v,axis=0))
    flank=[add(row) for row in rows]
    join(flank,edge)
    wall=[]
    for side in (0,-1):
        center=Vector((rows[side][0].x,pivot.y,pivot.z))
        wall.append(add([center+radius*(Y*cos(a)+Z*sin(a))
                         for a in (i*tau/slices for i in range(slices))]))
        indices=flank[side]+wall[-1]
        xy=[Vector(group.points[j].yz) for j in indices]
        loops=[(j,(j+1)%outer) for j in range(outer)]+[
            (outer+j,outer+(j+1)%slices) for j in range(slices)]
        _,_,tris,lookup,_,_=delaunay_2d_cdt(xy,loops,[],1,.00001)
        faces=0
        for triangle in tris:
            f=[lookup[i][0] for i in triangle]
            if min(f)>=outer:continue
            ids=[indices[i] for i in f]
            group.face(ids,cap,coords(ids) if cap=='stripe' else group.paint(ids,cap),False)
            faces+=1
        assert faces==outer+slices,(group.name,faces,outer,slices)
    join(wall,['steel'])
    group.chart=None


def cheek(group,pivot,s):
    """Rolled cheek and nose of the legbrace. One closed shell from the
    pivot bore out to the turned-over forward edge. The fixed casting
    behind the handgrip carries the pivot, independently of the switch."""
    u=s*X
    flank=pivot+u*252.8
    # Side view. Sample the two radii more closely at their tangencies.
    outline=[(-16,-21),(-7,-31),(24,-36),(137,-44),(158,-42),(177,-32),
             (191,-15),(195,3),(195,35),(190,54),(178,67),(163,73),
             (143,75),(98,75),(63,71),(36,63),(5,43),(-14,25),(-21,9),(-21,-10)]
    rim=[list(inset(outline,d)) for d in (.68,0,2.)]
    def row(z,pts):return [flank+y*Y+h*Z+z*u for y,h in pts]
    rows=[row(0,rim[0]),row(1.16,rim[1]),row(5.81,rim[1]),row(7.8,rim[2])]
    through(group,pivot,8.62,14,rows,['gull','black','gull'],'gull')
    # Broad return folds inboard ahead of the seat switches. Retain
    # full contact to the cheek at each end of the rolled lip.
    profile=[(189,-11),(193,0),(193,38),(188,53),(180,62),(177,64),
             (176,60),(180,56),(184,49),(187,36),(187,2),(186,-9)]
    group.panel(pivot+u*255,s*Y,Z,[(s*y,h) for y,h in profile[::s]],42,'gull',1.16)
    grip=flank+u*7.8
    for y,h in ((34,49),(112,62),(171,47),(181,18)):
        group.stud(grip+Y*y+Z*h,u,3.28,'screw')
    # The dark narrow slot and polished leading land are visible
    # in the side view of Fig 1-70. The calf guard remains folded.
    profile=[(93,-25),(165,-20),(170,-17),(169,-12),(164,-10),
             (93,-15),(89,-18),(89,-22)]
    group.panel(grip+u*.81,s*Y,Z,[(s*y,h) for y,h in profile[::s]],1.07,'black')
    group.stud(grip+u*.81+Y*96-Z*20,u,3.64)
    group.stud(grip+u*.81+Y*163-Z*15,u,3.64)
    # A separate, stationary shouldered pin captures the entire bore.
    b=group.parent
    b.tag='Legbrace spindle'
    p=pivot+u*250
    b.lathe(p,u,[(13.1,-1.4),(13.1,2.35),(8.03,2.35),(8.03,11.16),
                  (11.2,11.16),(11.2,13.2),(10.16,14.31)],'steel',12,
            sides=['gull','black','steel','black','steel','steel'],top='black')
    b.stud(p+u*14.31,u,6.,'screw')


def lever_ball(arm,centre):
    """Frequency-three geodesic phenolic moulding with analytic normals.

    The old nine parallel sections put as many facets around a 1.27 mm
    radius flat at each pole as around the equator. Distribute the same
    chord tolerance over a closed sphere and remove both flat spots.
    """
    radius = 9.91
    z = 1/sqrt(5)
    base = [Z,-Z]+[Vector((2*z*cos(t),2*z*sin(t),s*z))
                   for s in (1,-1) for i in range(5)
                   for t in (tau*(i+(.5 if s<0 else 0))/5,)]
    patches = []
    for i in range(5):
        a,b = 2+i,2+(i+1)%5
        patches.extend(((0,a,b),(a,a+5,b),(b,a+5,b+5),(1,b+5,a+5)))

    mapped = {}
    start = len(arm.faces)

    def triangle(ids):
        a,b,c = [arm.radial[k] for k in ids]
        normal = (b-a).cross(c-a).normalized()
        assert normal.dot(a)>.971
        x,y,z = [arm.points[i]-centre for i in ids]
        assert 0<radius-x.dot((y-x).cross(z-x).normalized())<.23
        axis = max(range(3),key=lambda i:abs(normal[i]))
        u,v = ((1,2),(0,2),(0,1))[axis]
        arm.face(ids,'phenolic',[(.5+.495*q[u],.5+.495*q[v]) for q in (a,b,c)])

    for ia,ib,ic in patches:
        def vertex(u,v):
            coord = tuple(sorted((i,n) for i,n in ((ia,3-u-v),(ib,u),(ic,v)) if n))
            if coord not in mapped:
                q = sum((n*base[i] for i,n in coord),Vector()).normalized()
                k = mapped[coord] = len(arm.points)
                arm.radial[k] = q
                # Balance the error above and below the ideal mould.
                # Leave both poles exact and stay inside the design box.
                p = (radius+(.112 if abs(q.z)<.999 else 0))*q
                assert max(map(abs,p))<=radius+.0001 and p.length-radius<.113
                arm.points.append(centre+p)
            return mapped[coord]
        for u in range(3):
            for v in range(3-u):
                a,b,c = vertex(u,v),vertex(u+1,v),vertex(u,v+1)
                triangle((a,b,c))
                if u+v<2:
                    triangle((c,b,vertex(u+1,v+1)))
    assert len(mapped)==92 and len(arm.faces)-start==180


def cartridge(b,q,side):
    """Hollow seat adjust bushing or the forward/aft reel lever slot."""
    if side<0:
        b.tag='lever bearing'
        b.panel(q+.85*Z,X,Y,rounded(8.58,37.86,4.,3),1.25,'black',.23)
        # Long narrow slot and recessed socket. The crown follows the
        # lever rather than an exposed hex fastening as on the right.
        rim=[]
        for h,x,y in [(.54,4.,15.75),(1.39,3.95,15.43),
                      (3.77,3.88,5.64),(3.77,3.31,3.31),(.61,3.31,3.31)]:
            rim.append([q+h*Z+x*X*cos(tau*i/12)+y*Y*sin(tau*i/12) for i in range(12)])
        b.loft(rim,'black',sides=['black','black','black','black','black'],loop=True)
        arm=Batch(b.rig,'shoulder_harness_lock',q+2*Z,b,
                  ('toggle_2pos',48,'locking_toggle_pull','0.0,1.0'))
        arm.peg(q+Z*1.72,Z,1.86,30,'steel',10)
        body=q+Z*34.78
        lever_ball(arm,body)
        arm.legend='AUTO,LOCK'
    else:
        from .switch_hardware import turned
        b.tag='toggle bearing'
        af=BAT['hex_nut_across_flats_mm']/sqrt(3)
        r=BAT['bushing_outer_diameter_mm']/2
        # The casting top is 0.1 mm below the switch datum. Form the
        # throat as a single piece all the way through the hex and into
        # the shoulder so the moving stem bears deep inside the mount.
        points,faces,ends=turned(((6,af,-.47),(6,af,1.9),(12,r,1.9),
                                  (12,r,3.87),(12,r-.31,4.2),
                                  (12,2.64,4.2),(12,2.64,-.47),(6,af,-.47)))
        base=len(b.points)
        b.points.extend(q+v for v in points[:-6])
        b.chart=(q,(17.,17.,10.))
        for j,face in enumerate(faces):
            ids=[base+i%(len(points)-6) for i in face]
            key='steel' if j<ends[3] else 'black'
            b.face(ids,key,b.paint(ids,key),j>=ends[1])
        b.chart=None
        arm=Batch(b.rig,'seat_adjust',q+Z*3,b,
                  ('toggle_3pos',2*BAT['throw_half_angle_deg'],'bat_toggle_snap','0.0,0.5,1.0'))
        arm.lathe(q,Z,[(1.51,.77),(1.74,6.74),(3.03,18.81),(2.85,19.73),
                       (2.01,20.58),(.98,21.)],'steel',12)
        arm.legend='DOWN,CENTER,UP'
        arm.spring=.5


def striped(group,at,outline,stations,r):
    """Closed casting with a through pivot and continuous diagonal paint.
    A common paint plane cuts through both rolled edges and the cheeks.
    A tangent projection supplies the second coordinate at full pitch.
    Offset individual charts by whole bands to keep the phasing across
    edges, including the chamfer at the end of the trigger."""
    rows=[]
    for x,bevel in stations:
        rows.append([at+x*X+y*Y+z*Z for y,z in inset(outline,bevel)])
    gradient=Vector((4.61,4.89,-4.26)) if r>4 else Vector((4.31,5.55,-4.47))
    def coords(face):
        from mathutils.geometry import normal
        p=[group.points[k]-at for k in face]
        side=normal(p).cross(gradient).normalized()
        offset=sum(p,Vector())/len(p)
        values=[((v-offset).dot(side),v.dot(gradient)) for v in p]
        # The stripe equation in Northrop Albedo is 607*u + 384*v
        # modulo a 96-texel repeat. Pick the sign with the smaller range.
        def project(scale):
            dv=[d*scale for d,_ in values]
            x=[q-384*y for (_,q),y in zip(values,dv)]
            u=96*round((303-(min(x)+max(x))*.5)/96)
            return max(abs(d+u-303) for d in x),[((d+u)/607,.5+y) for d,y in zip(x,dv)]
        width=max(abs(d) for d,_ in values)
        f=min(.024,.42/max(.01,width))
        return min(project(f),project(-f),key=lambda r:r[0])[1]
    through(group,at,r,16 if r>4 else 12,rows,['stripe']*(len(rows)-1),'stripe',coords)


def handgrip(b,pivot,s,letter):
    name='ejection_handgrip_'+letter
    handle=Batch(b.rig,name,pivot,b,
                 ('axis_lever',63,'canopy_latch_heavy','0.0,1.0'))
    handle.peer=b.rig.suffix.lower()+'_ejection_handgrip_'+('l' if letter=='r' else 'r')
    profile=[(-10.94,-2.5),(-9.33,-6.21),(-6.11,-8.91),(-.5,-9.61),
             (13.,-7.21),(27.,-6.9),(67.,-6.7),(91.,-7.16),(102.,-6.86),
             (105.1,-5.42),(106.,-3.3),(106.,2.3),(104.6,5.51),(99.2,7.72),
             (89.,8.09),(67.,7.83),(38.,7.77),(14.,8.),(4.5,9.62),
             (-4.,9.48),(-8.46,7.06),(-10.63,3.57)]
    # The raised trunnion carries the pivot through the handgrip.
    striped(handle,pivot,profile,[(-15.45,1.46),(-14.39,.24),(-12.02,0),
                                  (12.02,0),(14.39,.24),(15.45,1.46)],6.98)
    pin=Vector((pivot.x,143,-662))
    handle.tag='trigger pin'
    handle.peg(pin-X*13.51,X,3.06,27.02,'steel',10)
    for k in (-1,1):
        handle.panel(pin+X*(10.23*k+2.42),Y,Z,
            [(-5.33,-1.75),(-2.82,-4.52),(2.82,-4.52),(5.33,-1.75),(5.87,5.84),(-5.87,5.84)],
            4.84,'black')
    trigger=Batch(b.rig,'firing_trigger_'+letter,pin,handle,
                  ('momentary',3.8,'pushbutton_momentary',None))
    # Leave a relief under the hand at full squeeze. The bronze release
    # remains inside the mechanism. The exposed blade is striped too.
    profile=[(-4.84,-1.86),(-2.98,-4.2),(.54,-4.8),(9.74,-4.12),
             (33.8,-3.92),(57.78,-5.62),(62.35,-5.54),(64.,-4.42),
             (64.,-2.63),(62.,-1.63),(56.,-1.12),(35.,.34),(14.,1.36),
             (7.81,2.68),(3.18,4.13),(-1.12,4.21),(-4.23,2.95)]
    striped(trigger,pin,profile,[(-7.12,.48),(-6.33,0),(6.33,0),(7.12,.48)],3.44)
    trigger.requires=b.rig.suffix.lower()+'_'+name


def rail(b,pivot,s):
    """One cast bed with a recessed grip and rolled forward crown.
    The pocket reaches down to the exposed gasket behind the trigger."""
    x=pivot.x
    b.tag='grip cradle'
    side=[(104,-666.5),(111,-673.8),(240,-675.1),(241,-653.1),(234,-645),
          (218,-643.96),(170,-643.5),(151,-641.97),(135,-637.88),
          (121,-637.74),(113,-641.5),(107,-649.)]
    for k in (-1,1):
        b.panel((x+22.44*k+5.52,0,0),Y,Z,side,11.04,'gull',1.87)
    # Fixed shaft seats into both ears. The dark washer is a recess
    # under the raised head on each side of the casting.
    b.tag='grip spindle '+('l' if s<0 else 'r')
    b.peg(pivot-26.9*X,X,6.45,53.8,'steel',14)
    for k in (-1,1):
        u=k*X
        p=pivot+27.81*u
        b.lathe(p,u,[(9.34,-.38),(9.34,.81),(7.29,1.86)],'steel',12,top='black')
        b.stud(p+1.87*u,u,5.93,'screw')
    b.tag='grip cradle'
    b.panel((x+17.94,0,0),Y,Z,[(104,-671),(242,-672.78),(242,-670.48),
            (115,-669.52),(114.,-646.27),(111.,-646.),(105.,-652.56)],35.88,'black')
    b.tag='control housing'
    b.panel((x+29.5,0,0),Y,Z,[(236.,-674.45),(288.06,-680.),(295.2,-679.87),
            (297.31,-675.35),(297.1,-667.1),(294.86,-657.15),(290.5,-651.72),
            (285.48,-649.1),(241.52,-649.1),(236.,-651.66)],59.,'gull',1.94)
    # The sloped paint surround follows the folded shoulder. Put the
    # legend just clear of the metal, retaining the original switch axes.
    a=x-s*10.
    b.pad((a,266.8,-648.35),X,Y,34.42,42.66,2.45,1.22,'black',.47,'lock' if s<0 else 'adjust')
    cartridge(b,Vector((x+s*19,267,-649)),s)
    if s>0:
        b.tag='Safety lug'
        c=Vector((x+23.12,230.61,-645.69))
        journal(b,c,Z,[(-3.,6.33),(3.5,6.33),(4.37,5.53),(4.37,3.7),(-3.,3.7)],
                ['gull','steel','bronze','black','gull'])


def controls(b):
    station=b.rig.suffix.lower()+'_'
    braces=Batch(b.rig,'EjectionSeat_braces',Vector((0.,157.,-739.)),b)
    braces.driver=station+'ejection_handgrip_l'
    braces.unlock=12.
    braces.rise=41.
    for s,letter in ((-1,'l'),(1,'r')):
        pivot=Vector((s*220.,127.,-650.))
        rail(b,pivot,s)
        handgrip(b,pivot,s,letter)
        cheek(braces,braces.pivot,s)
