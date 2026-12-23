# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5E curved returns and J85 first-stage inspection. RFU, metres."""
from math import cos,sin,pi,tau
from mathutils import Vector
from f5e_exterior.fuselage_empennage import (Surface,aft_side,LOW,SKIN,skin,duct_uv,
    mix,ease,sealed,navigation)
from shop import paint,turn,Y,X,Z


def compressor(m,side):
    # Estimated installed station of the first stage. Keep the rotating
    # blade roots on a drum inside a clear, stationary set of guides.
    s=m.trim
    for k,c,rough,metal in (
        ('Rotor_Foil',(.038,.042,.046),.565,.67),
        ('Rotor_Edge',(.067,.072,.075),.51,.62),
        ('Rotor_Witness',(.106,.097,.073),.54,.56),
        ('Duct_Shade',(.011,.012,.014),.71,.46),
        ('Diffuser',(.018,.021,.023),.645,.59)):
        m.mats[k]=paint(k,c,rough,metal)
    c=Vector(m.frame.point(side*.222,11.49,1.66))
    label='L' if side<0 else 'R'
    rotor=Surface(m,'Compressor_'+label)
    dark,mid,face,edge='Duct_Shade','Diffuser','Rotor_Foil','Rotor_Edge'
    def polar(a,r,q):
        return c+Vector((r*cos(a),q,r*sin(a)))
    turn(s,c,Y,[(-.008,.192),(.078,.192),(.09,.19),(.091,.175),(.085,.171),
         (.063,.171),(.058,.178),(.001,.178),(-.004,.173),(-.004,0)],64,
         [dark,mid,mid,face,mid,dark,mid,dark,dark])
    for j in range(16):
        turn(s,polar(tau*j/16,.182,.091),Y,[(0,.0038),(.002,.0032),(.002,0)],8,face)
    turn(rotor,c,Y,[(.004,.053),(.007,.0545),(.041,.0545),(.045,.053)],40,mid,dark)
    for j in range(28):
        a=tau*j/28
        rows=[]
        for r,sw,pitch in ((.053,0,.215),(.079,.023,.187),(.105,.055,.16),
                           (.146,.122,.125),(.176,.199,.105)):
            rows.append([rotor.vertex(polar(a+sw+k*pitch,r,d)) for k,d in
                      ((-.47,.008),(-.24,.026),(.04,.037),(.404,.042),
                       (.47,.041),(.414,.038),(.075,.033),(-.212,.022))])
        rotor.strips(rows,lambda i:(mid,face,face,'Rotor_Witness' if j==0 else edge,
                            face,mid,dark,mid)[i],loop=True,caps=mid)
    move=rotor.emit(c)
    move['inspection_axis_rfu']=[0,-1,0]
    move['inspection_index']='Blade 0 carries a warm leading edge'
    for j in range(13):
        a=tau*j/13
        rows=[[s.vertex(polar(a+offset+ang,r,q)) for ang,q in
               ((-.034,.052),(-.008,.084),(.016,.087),(.039,.054))]
              for r,offset in ((.048,0),(.173,-.043))]
        s.strips(rows,lambda i:(mid,face,mid,dark)[i],loop=True)
    turn(s,c,Y,[(.048,.055),(.089,.055),(.097,.052),(.134,.046),(.162,.033),
         (.164,.031),(.166,.032),(.181,.020),(.19,.008),(.191,0)],40,
         [mid,face,mid,face,dark,mid,face,mid,face],dark)
    for j in range(8):
        turn(s,polar(tau*j/8,.025,.176),Y,[(0,.0024),(.003,.0021),(.003,0)],8,mid)


# Refined local version of the project inlet. The last station meets
# the same loft. The leading roll has a continuous return.
def inlet(m,side):
    """The external D lip ends on the barrel ring. The return skin stays
    outside the throat all the way back to the circular compressor case.
    """
    s = Surface(m,"Duct_"+("L" if side<0 else "R"))
    flip = side<0
    count = 78

    def section(fwd,scale,wall,shade=None,run=0):
        row = []
        for j in range(count+1):
            u = j/count
            a = u*pi
            sn = max(0.,sin(a))**.557
            cs = cos(a)
            # Adjust the leading turn independently of the shoulder and throat.
            power = getattr(getattr(m, "assembly", None), "lip_power", 2.55)
            station = 6.046+.043*cs+.292*sn**2.38+fwd
            x = wall+(.88-wall)*scale*sn
            z = 1.391-.268*scale*mix(cs,1.5*cs-.5*cs**3,.846)
            # Match the exact facets of the receiving body at the splice.
            q = 5+13*j/count
            lo = int(q)
            p,r = [aft_side(7.2,k/LOW) for k in (lo,lo+1)]
            d = mix(station,7.2,run)
            k = ease(.065,.995,run)
            x = mix(x,mix(p[0],r[0],q-lo),k)
            z = mix(z,mix(p[1],r[1],q-lo),k)
            uv = skin(d,.77*q/LOW) if shade is None else duct_uv(shade,u)
            z+=.037*ease(.06,.383,fwd)
            row.append(s.pt(side*x,d,z,uv))
        return row

    def throat(d,cx,w,h,angle,shade):
        # Expand the inboard return as the waist clears the cockpit.
        row = []
        for j in range(count+1):
            u = j/count
            a = (2*u-1)*pi*angle
            row.append(s.pt(side*(cx+w*cos(a)),d,1.495+h*sin(a),duct_uv(shade,u)))
        return row

    m.mats['Inlet_Roll']=paint('Inlet_Roll',(.364,.374,.38),.363,.41)
    # Centre, half width and half height. Follow the root above the wheel
    # pocket, then round out and descend onto the corresponding nozzle axis.
    # Shell thickness runs behind the receiving shoulder and outside the turn.
    crown=[
        (11.50,.222,1.660,.196,.196,.984,.989),
        (11.36,.224,1.661,.199,.199,.977,.972),
        (11.15,.238,1.665,.205,.202,.966,.945),
        (10.86,.261,1.675,.219,.198,.958,.915),
        (10.46,.293,1.69,.233,.188,.951,.87),
        (10.05,.320,1.700,.241,.180,.944,.83),
        (9.70,.345,1.708,.245,.174,.939,.80),
        (9.32,.371,1.710,.245,.171,.932,.77),
        (9.02,.398,1.704,.242,.174,.925,.745),
        (8.79,.432,1.683,.236,.181,.915,.72),
        (8.54,.464,1.656,.233,.202,.905,.69),
        (8.25,.493,1.602,.225,.214,.886,.66),
        (7.99,.52,1.561,.218,.221,.864,.634),
        (7.78,.543,1.538,.21,.224,.838,.613),
        (7.59,.568,1.522,.201,.221,.804,.591)]
    def path(spec,back=False):
        d,cx,z,w,h,angle,t=spec
        extra=.005 if back else 0.
        if back and d==11.50:
            d,w,h=11.545,.202,.202
        row=throat(d,cx,w+extra,h+extra,angle,1 if back else t+.078*(.99-t)/.42)
        for i,uv in row:s.verts[i].z+=z-1.495
        return row
    inner = [path(x) for x in crown]+[
             throat(7.44,.582,.205,.216,.79,.648),
             throat(7.335,.565,.230,.244,.627,.608),
             throat(7.26,.553,.239,.264,.532,.57),
             throat(7.16,.539,.259,.290,.50,.539),
             throat(6.94,.531,.281,.304,.50,.495)]
    wall_end = len(inner)
    inner += [section(f,k,w,v) for f,k,w,v in
              [(.383,.938,.529,.43),(.034,.94,.523,.09),(.018,.964,.521,.05),
               (.008,.974,.519,.027),(.0028,.980,.517,.018),
               (.0008,.984,.515,.011),(.0001,.987,.513,.005),(.0004,.99,.5115,0),
               (.0016,.993,.5097,0),(.0034,.996,.5082,0),(.0062,.998,.507,0),
               (.0096,.9994,.5064,0)]]
    outer = [section(.015,1,.506,run=i/7) for i in range(8)]
    outer += [throat(7.31,.368,.441,.372,.50,1),
              throat(7.44,.555,.262,.245,.73,1)]+[path(k,True) for k in reversed(crown)]
    # Ease the flat splitter into both returns. A tangent quadratic at
    # each corner shrinks to zero on the round compressor and rolled lip.
    rows = []
    radii = [.004+.018*i/(len(crown)-1) for i in range(len(crown))]+[.036,.064,.078,.078,.067,.041,.022,.018,.014,.012,
             .011,.01,.009,.008,.007,.006,.005,.004,.002]
    for i,row in enumerate(inner+outer):
        radius = radii[i] if i<len(radii) else 0
        def fillet(k,neighbour,opposite):
            idx,tex = row[k]
            p = s.verts[idx]
            v = s.verts[row[neighbour][0]]-p
            w = s.verts[row[opposite][0]]-p
            a = v.normalized()*min(.94*v.length,radius)
            b = w.normalized()*min(.45*w.length,radius)
            return [s.vertex(p+a*t*t+b*(1-t)**2,(tex[0],tex[1]+(.008 if k else -.008)*t))
                    for t in (0,.25,.5,.75,1)]
        rows.append(fillet(0,1,-1)+row[1:-1]+fillet(-1,-2,0)[::-1])
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        material = SKIN if i<wall_end+4 or len(inner)<=i<len(inner)+7 else (
            "Inlet_Roll" if i<len(inner) else "Depth")
        s.bridge(a,b,material,flip)
        if i==wall_end:
            m.assembly.bleed(s,side,a,b)
        elif i<wall_end+4:
            # Keep the long closing quad off the return's panel lines.
            # The unbroken gutter carries the same axial falloff.
            def wall(row,j):
                idx,tex = row[j]
                return idx,(tex[0],1-(3468 if j else 3480)/4096)
            s.face([wall(a,-1),wall(a,0),wall(b,0),wall(b,-1)],SKIN,flip)
        else:
            s.face([a[-1],a[0],b[0],b[-1]],"Frame",flip)
    s.face(rows[0],"Depth",not flip)
    s.face(rows[-1],"Depth",flip)
    sealed(s)
    compressor(m,side)
    diverter(m,side)
    first=len(m.trim.verts)
    slot=len(m.trim.shaders)
    if 'Fairing_Alclad' not in m.mats:
        m.mats['Fairing_Alclad']=paint('Fairing_Alclad',(.531,.548,.562),.328,.64)
    navigation(m,side)
    for i in range(slot,len(m.trim.shaders)):
        if m.trim.shaders[i]=='Steel':m.trim.shaders[i]='Fairing_Alclad'
    for v in m.trim.verts[first:]:
        v.z-=.023
        # Clip the hidden half of the cup at its mounting flange. Keep
        # the coloured dome round outside the contact line.
        d=7.3405-v.y
        offset=side*v.x-(.873-.042*(d-6.58))
        v.y-=.257
        v.x=side*(.868-.035*(d-6.58)+max(offset,offset*.29))



def cowl_normals(mesh,frame):
    """The six new spans share the exact linear normal field on the receiving edge."""
    samples=[]
    for side in (-1,1):
        def vector(d,j):
            x,z=aft_side(d,j/LOW)
            return Vector(frame.point(side*x,d,z))
        for j in range(5,19):
            p=vector(7.2,j)
            tangent=vector(7.2,j+.25)-vector(7.2,j-.25)
            n=side*tangent.cross(vector(7.25,j)-p).normalized()
            samples.append((p,n))
            if j>5:
                for step in range(1,6):
                    f=step/6
                    samples.append((p.lerp(old,f),n.lerp(normal,f).normalized()))
            old,normal=p,n
    lookup={}
    for v in mesh.vertices:
        if abs(v.co.y-frame.y(7.2))>1e-5:continue
        delta,candidate=min((((p-v.co).length,n) for p,n in samples),key=lambda hit:hit[0])
        if delta<.000003:lookup[v.index]=candidate
    assert len(lookup)>= (77 if mesh.name.startswith('Duct') else 26), (mesh.name,len(lookup))
    mesh.normals_split_custom_set([lookup.get(k.vertex_index,(0.,0.,0.)) for k in mesh.loops])

def diverter(m,side):
    """Roll the upper stand-off edge round the taper without a reverse fold.

    Retain the P-12 splitter lands and the two original stand-offs. The
    wall is 17 mm across at the front before broadening into the fuselage.
    Carry the upper radius as fractions of the width at this station.
    """
    s=Surface(m,'Diverter_'+('L' if side<0 else 'R'))
    rows=[]
    for i in range(9):
        f=i/8.
        low=1.128-.053*ease(0,1,f)
        high=1.636+.236*ease(0,1,f)
        q=ease(.11,.66,f)
        inner=.498-.135*q
        width=.515-inner
        radius=min(.007,width*.31)
        profile=[(.158,low+.020),(.313,low-.006),(.395,low-.005),(.470,low-.002),
                 (.515,low),(.515,high-radius),(.515-radius*.32,high-radius*.25),
                 (.515-radius,high),(inner+radius,high-.006),(inner+radius*.28,high-.008),
                 (inner,high-.012),(.495-.12*q,1.390),(.369-.047*q,1.397)]
        row=[]
        for x,z in profile:
            backset=.026+.016*ease(.42,.51,x)
            d=mix(6.0705-.043*(z-1.391)/.268+backset,7.198,f)
            x+=.008*ease(6.52,7.2,d)*ease(.47,.515,x)
            row.append(s.pt(side*x,d,z,skin(d,.18+.42*(z-1.1)/.8)))
        rows.append(row)
    s.strips(rows,SKIN,side<0,True,SKIN)
    sealed(s)
    for z in (1.312,1.511):
        d=6.17-.043*(z-1.391)/.268
        turn(m.trim,m.frame.point(side*.431,d,z),(side,0,0),
             [(0,.017),(.042,.016),(.049,.009),(.058,.009),(.062,.015),(.079,.015)],12,
             ['Gunmetal','Steel','Titanium','Steel','Gunmetal'])
    wedge=[[m.trim.pt(side*x,d,z) for x,z in
             [(.422,1.399-h),(.502,1.399-h),(.502,1.399+h),(.422,1.399+h)]]
           for d,h in ((6.166,.002),(6.235,.019),(6.377,.048))]
    m.trim.strips(wedge,'Gunmetal',side<0,True,'Steel')
