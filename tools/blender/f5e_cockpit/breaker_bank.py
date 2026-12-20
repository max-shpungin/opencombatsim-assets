"""F-2 console, pedestal and fixed shelf breakers, T.O. figs 1-43, 44, 48.

Station offsets follow the installed views in figs 1-25 and 26.
Local printed chart X runs forward at port, aft at starboard. The
three-phase boards face opposite ways when seen from the aisle.
The cap is seated against its locknut per the p. 2-3 checks.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import atan2, cos, radians, sin, tau

import numpy as np
from mathutils import Vector

from ocs_mil_std.panels import ms25212_panel_dimensions_mm
from ocs_mil_std.typography import MS33558_GLYPHS, draw_ms33558_text, draw_rounded_segment_mm
from . import hardware_finish as finish
from . import fasteners

PITCH=9.525
# Rotation sign of the printed chart, rail pitches and chart centre
# along its own X axis. All dimensions below in mm.
BOARDS={
    'port_dc': (1,24,14.0),
    'star_ac': (-1,19,-26.0),
    'aft_port': (1,31,25.0),
    'aft_star': (-1,28,-13.5),
}
# Use unambiguous whole/fraction identifiers on the drawings and UVs.
RATINGS=('1/2','1','1-1/2','3','5','7-1/2','10','15')
RIM=7.72
SHOULDER=2.42
CROWN=7.55


class Plan:
    """Common dimensional inventory for brasswork, print and drilling."""
    # Measure above the centre of the drilled hole to the centreline
    # of the bottom line of text. Leading is in letter heights.
    def __init__(self,above=9.87,leading=1.48):
        self.above=above
        self.leading=leading
        self.rows=[]
        self.lines=[]
        self.caps=[]
        self.blanks=[]

    def label(self,text,x,z,h=2.62,pitch=.954):
        words=text.split('|') if text else []
        for i,s in enumerate(words):
            self.rows.append((s,x,z+((len(words)-1)*.5-i)*h*self.leading,h,pitch))

    def stroke(self,*points,w=.65):
        for a,b in zip(points,points[1:]):
            self.lines.append((a,b,w))

    def fit(self,x,z,rating,text='',dx=0,dz=None,h=2.58,pitch=.954,above=None):
        if rating:
            assert rating in RATINGS
            self.caps.append((x,z,rating))
        else:
            self.blanks.append((x,z))
        if dz is None:
            if above is None:
                above=self.above if rating else 11.8
            dz=above+text.count('|')*h*self.leading*.5
        self.label(text,x+dx,z+dz,h,pitch)


def pedestal():
    a=Plan()
    for i,row in enumerate((
            ('WPN|PWR|LEFT|INBD','WPN|PWR|CENTER|LINE','WPN|PWR|RIGHT|INBD'),
            ('WPN|PWR|LEFT|OUTBD','WPN|PWR|ARMING','WPN|PWR|RIGHT|OUTBD'),
            ('JETTISON|CONTROL','WPN|RELEASE','WPN|MODE|SEL AND|AIM-9 INTLK'),
            ('EMERGENCY|ALL|JETTISON','LEFT|AIM-9|CONT','RIGHT|AIM-9|CONT'))):
        for j,txt in enumerate(row):
            rating='5' if i==2 and not j else '15' if i==3 and not j else '7-1/2'
            a.fit(-34.8+j*40.6,27.1-i*19,rating,txt,
                  -18.11 if i==3 and not j else -19.55,0,2.47,.94)
    a.label('28 VOLT DC',0,41.8,3.61)
    a.label('ARMAMENT',0,36.5,2.89)
    a.stroke((-53,36.5),(-12,36.5),w=1.42)
    a.stroke((12,36.5),(53,36.5),w=1.42)
    # The rule between rows must clear the upper button at the highest
    # eye and the locknut below at the nearest eye. See breaker_audit.py.
    a.label('BAT BUS',-50.35,-3.69,2.83)
    a.stroke((-65.25,-3.69),(-60.89,-3.69),w=.53)
    a.stroke((-39.81,-3.69),(-26,-3.69),(-26,-43.56),(-35,-43.56),w=.53)
    return a


def port():
    # Allow for perspective from the design eyes across the console.
    a=Plan(13.83,1.32)
    for i,row in enumerate((
            ('LEFT|AIM-9|POWER','ENG IGN|L ENG INST|& HYD IND','CENTRAL|AIR DATA|COMPUTER','ATTD &|HDG REF|SYS'),
            ('RIGHT|AIM-9|POWER','GUN|FIRING','TRIM|CONTROL','ATTD &|HDG REF|SYS'),
            ('FUEL|QTY|PRIMARY','TOTAL|TEMP|PROBE HTR','TACAN','ATTD &|HDG REF|SYS'))):
        z=34.2-i*36.2
        for j,txt in enumerate(row):
            a.fit(-81+j*22.78,z,'5',txt,dx=1.27 if i==0 and j==1 else 0,
                  h=2.53,pitch=.93)
        a.label('PHASE '+'ABC'[i],-24.5,z-11.72,3.12)
    a.stroke((-92.3,-13.54),(-92.3,57.21),(-69.6,57.21),(-69.6,21),
             (-46.8,21),(-46.8,-13.54),(-54.5,-13.54),w=.93)
    a.stroke((-92.3,-13.54),(-81,-13.54),w=.93)
    a.label('ARMAMENT',-67.7,-13.54,2.83)
    a.label('115/200 VOLT AC',-69.5,-52.5,3.06)
    a.stroke((2,-55),(2,55),w=1.13)
    for i,(left,right) in enumerate((
            ('PYLON|TANK|FUEL|CONT','UHF|COMMAND|RADIO'),
            ('L BOOST|CL & TIP|TANK|FUEL CONT','LEFT LE|FLAP|CONT'),
            ('IGNITION|INVERTER|POWER','RIGHT LE|FLAP|CONT'),
            ('L ENG|START|& AB|CONT','LEFT TE|FLAP|CONT'),
            ('R ENG|START|& AB|CONT','RIGHT TE|FLAP|CONT|& IND'))):
        z=45.2-22.8*i
        a.fit(16.3,z,'10' if i==2 else '5',left,20.35,0,2.46,.93)
        a.fit(62.1,z,'5',right,20.24,0,2.55)
    a.label('28 VOLT DC',46,-56,2.94)
    return a


def starboard():
    a=Plan(leading=1.295)
    for i,row in enumerate((
            ('PITOT|HEATER','FRONT|SEAT POSITION|ELEC TEST','R OIL &|HYD IND|FUEL QTY-SEC','CABIN|AIR|VALVES',''),
            ('','INST|LIGHTS','','BLANKING|ELECTRONIC|UNIT',''),
            ('','CAUTION|& WARN|LIGHTS-DIM','OXY QTY|& CANOPY|SEAL','LDG-TAXI|LAMP|PWR',''))):
        z=34.2-i*35
        for j,txt in enumerate(row):
            rat='7-1/2' if i==j==0 else '1' if (i,j) in ((0,2),(1,3)) else '5'
            a.fit(j*21.25-42.5,z,rat if txt else '',txt,
                  dx=({1:-2.2,2:1.5}.get(j,0) if i==0 else 0),
                  h=2.46,pitch=.91,above=(15.23,13.48,12.46)[i])
        a.label('PHASE '+'ABC'[i],0,z-(11.25 if not i else 12.23),3.04)
    a.label('115/200 VOLT AC',0,-52.89,3.38)
    a.stroke((-55,-55.95),(-56.48,-54.47),(-56.48,56.41),(-55,57.89),
             (55,57.89),(56.48,56.41),(56.48,-54.47),(55,-55.95),(-55,-55.95),w=.76)
    return a


def aft(port):
    a=Plan(13.83,1.32)
    common=('LEAD CMPTR|OPTICAL|SIGHT','RADAR','L FUEL|BOOST|PUMP','XFMR RECT|NO 1 AND|TEST RECP')
    for i,phase in enumerate('ABC'):
        z=34-i*35.1
        if port:
            labels=(
                ('FLOOD LT|PRI','ANGLE OF|ATTACK','26 VOLT|AC PWR','CONSOLE|LIGHTS'),
                ('NAV-FORM|LIGHTS','L ENG|AUX|DOOR','CAMERA|DEFOG|NOSE EQUIP|COOL FWD','MODE 4|COMPUTER'),
                ('FLT DIR|COMPUTER','UHF/DF','STABILITY|AUGMENTER','CABIN|COND'))[i]+common+('LEFT','RIGHT')
            ratings=['5','5','1-1/2' if i==0 else '5','5','5','7-1/2','7-1/2','5','7-1/2','7-1/2']
            if i==1: ratings[3]=''
            if i==2: ratings[0]=''
            ab,idx='LEADING',8
        else:
            labels=('RIGHT','LEFT','XFMR RECT|NO 2 AND|TEST RECP','XFMR RECT|NO 3',
                    'R FUEL|BOOST|PUMP','SIGHT|CAMERA|POWER','LASER|DESIGNATOR')+(
                    ('','RIGHT|FUEL|FLOW|IND','RIGHT|EGT|IND'),
                    ('RIGHT|AUX|DOOR','BEACON|LIGHTS','REAR|SEAT|POSITION'),
                    ('AERIAL|REFUEL LT|NOSE EQUIP|COOL-AFT|LG RLY NO3','RADAR|WARNING',''))[i]
            ratings=['7-1/2','7-1/2','5','','7-1/2','5','','5','5','5']
            if i==0: ratings[7:]=['','1','1/2']
            if i==2: ratings[9]=''
            ab,idx='TRAILING',0
        for j,(txt,rating) in enumerate(zip(labels,ratings,strict=True)):
            h=2.19 if i==2 and not port and j==7 else 2.36 if txt.count('|')>=3 else 2.57
            a.fit((j-4.5)*22,z,rating,txt,h=h,pitch=.91)
        x=(idx-4)*22
        a.label(ab+' EDGE|FLAP ACTUATOR',x,z+21.12,2.58)
        a.stroke((x-20.3,z+21.74),(x-20.3,z+16.49),(x+20.3,z+16.49),(x+20.3,z+21.74))
        a.stroke((x,z+16.49),(x,z+12.92))
        a.label('PHASE '+phase,0,z-10.56,3.1)
    a.label('115/200 VOLT AC',0,-54.32,3.14)
    return a


def shelf():
    a=Plan()
    for i in range(7):
        x=(i-3)*21.36
        a.fit(x,29.5,'10' if i in (3,4) else '7-1/2')
        a.label('LTS' if i==0 else 'R' if i%2 else 'L',x,17.56,2.69)
    a.label('TIP TANK',-64.08,40.53,2.35)
    for i,t in enumerate(('TAIL LT','PRIM POS LTS','LWR FUS LTS')):
        x=(i*2-1.5)*21.36
        a.label(t,x,40.57,2.58)
        a.stroke((x-16,14.3),(x-21.36,14.3),(x-21.36,44.16),(x+21.36,44.16))
        a.stroke((x+21.36,14.3),(x+16,14.3))
    a.stroke((74.76,44.16),(74.76,14.3))
    for i,(txt,rating) in enumerate(zip((
            'AHRS/INS','HSI','ADF','L OIL AND|HYD IND','LEFT EGT|IND','LEFT FUEL|FLOW IND',
            'ANGLE OF|ATTACK','TRIM POS|IND','','','L FUEL QTY|ISOLATION','R FUEL QTY|ISOLATION'),
            ('3','1','1','1','1/2','1','5','1-1/2','','','1/2','1/2'),strict=True)):
        a.fit((i%6-2.5)*23.64,-8.1-26.35*(i//6),rating,txt,h=2.38)
    a.stroke((0,7),(0,-17.77),(-23.64,-17.77),(-23.64,-46),(-29,-46),w=.92)
    a.label('26 VOLT AC',-46,-46,2.66)
    a.stroke((-62,-46),(-68,-46),w=.92)
    a.label('3A70',0,-45.77,3.15)
    return a


def chart(key):
    return {'port_dc':port,'star_ac':starboard,'aft_port':lambda:aft(True),
            'aft_star':lambda:aft(False),'service_bus':shelf}[key]()


def legend(mask,p,text,x,z,h,pitch):
    """Screen print on the dark breaker charts, including condensed legends.

    Keep the stroke at the actual cap height on the long single-line captions.
    Compress the letter skeleton and tracking together in the narrow columns.
    """
    pitch=min(pitch,9.3/len(text)) if len(text)>=11 and h<2.5 else pitch
    advance=h*pitch
    width=h*min(.75,.765*pitch)
    for i,ch in enumerate(text):
        cx=x+(i-(len(text)-1)*.5)*advance
        for path in MS33558_GLYPHS[ch]:
            coords=[(cx+(u-3)*width/6,z+(v-4)*h/8) for u,v in path]
            for a,b in zip(coords,coords[1:]):
                draw_rounded_segment_mm(mask,p.x,p.z,a,b,.181*h,p.px,p.w/p.px,p.h/p.px)


def board_finish(p,key):
    p.coat((25,27,27),.54,.027)
    a=chart(key)
    # One continuous raster for text and phase outlines. Use the full
    # numbered/empty map on the board both for panel paint and fittings.
    mask=np.zeros_like(p.ao)
    scale=(p.px,p.w/p.px,p.h/p.px)
    for text,x,z,height,spacing in a.rows:
        legend(mask,p,text,x,z,height,spacing)
    for u,v,w in a.lines:
        draw_rounded_segment_mm(mask,p.x,p.z,u,v,w,*scale)
    # The line drawing specifies positions without ratings. These are
    # closed dark lands with a shallow rim, no invented live switches or
    # white silk-screen targets. The height is below the size of a texel.
    for x,z in a.blanks:
        local=(abs(p.x-x)<10.76)&(abs(p.z-z)<10.76)
        r=np.hypot(p.x[local]-x,p.z[local]-z)
        inset=np.clip((9.2-r)*1.6,0,1)
        lip=np.clip((.63-abs(r-9.21))*2.4,0,1)
        groove=np.clip((.46-abs(r-9.75))*2.8,0,1)
        p.color[local]+=((6*inset+29*lip-14*groove)[:,None])
        p.ao[local]-=.07*inset+.31*groove
        p.rough[local]+=.061*inset-.12*lip
        p.metal[local]+=.24*lip
        p.relief[local]+=-.15*inset+.074*lip-.12*groove
    for x,z,_ in a.caps:
        local=(abs(p.x-x)<10)&(abs(p.z-z)<10)
        r=np.hypot(p.x[local]-x,p.z[local]-z)
        p.ao[local]-=.59*np.clip((9.28-r)*.37,0,1)
        p.relief[local]-=.17*np.clip((.45-abs(r-7.3))*2.4,0,1)
    if key=='service_bus':
        # Break at the lower edge of the tip and position light plate.
        g=np.clip((1.57-abs(p.z-10))*1.7,0,1)
        p.mix(g,(13,14,15),.45,.16,-.55)
    p.mix(np.round(mask*8)/8,(227,227,211),.58,.015,-.123)


def cap_finish(p,key):
    x,z=p.x,p.z
    if key=='breaker':
        # A polished plated retainer against a dark, fully seated,
        # slightly tapered thermal button. No exposed reset band.
        p.coat((36,36,33),.43,.057)
        h=CROWN*p.v
        p.mix((SHOULDER-h)*10,(131,127,114),.38,.64)
        p.mix((.35-abs(h-.41))*6,(79,79,76),.45,.49,-.09)
        p.mix((.29-abs(h-1.68))*5,(151,151,140),.33,.7,.093)
        p.mix((.36-abs(h-2.19))*5,(32,31,27),.51,.25,-.135)
        p.mix((.29-abs(h-2.95))*4,(22,23,22),.54,.04,-.13)
        p.mix((h-CROWN+.56)*3,(50,49,46),.39,.1,.025)
        p.ao-=.28*np.clip((.46-abs(h-2.34))*4,0,1)
        return
    r=np.hypot(x,z)
    p.coat((31,32,31),.46,.046)
    p.mix(np.clip((r-3.61)*2,0,1),(56,54,48),.39,.061,.086)
    p.mix(np.clip((r-4.15)*2.74,0,1),(38,38,35),.41,.053,-.143)
    rating=RATINGS[int(key[4:])]
    if '/' in rating:
        whole=len(rating)>3
        if whole: p.label(rating[0],-1.56,0,3.9)
        s=1.36 if whole else 0
        p.label('1',s-.75,1.22,1.95 if whole else 2.57)
        p.label('2',s+1.07,-.93,1.95 if whole else 2.58)
        p.mix((.34-abs(z-(x-s)*1.3))*6*np.clip((2.14-abs(z))*5,0,1),
              (227,224,214),.57,.014,-.105)
    else:
        p.label(rating,0,0,4.52 if len(rating)==1 else 3.6)


def button(g,root,x,z,rating,turn=0):
    # The locknut remains a true hexagon. Triangulate its shoulder into
    # the circular moulding without an internal back cap or duplicate disc.
    n=10
    contours=((6,RIM,-.048),(n,5.19,SHOULDER),(n,4.65,CROWN))
    pts=[(r*cos(tau*i/k),r*sin(tau*i/k),d) for k,r,d in contours for i in range(k)]
    faces=[]
    i=j=0
    while i+j<n+6:
        if (i+1)*n < (j+1)*6:
            faces.append((i%6,(i+1)%6,6+j%n))
            i+=1
        else:
            faces.append((i%6,6+(j+1)%n,6+j%n))
            j+=1
    faces.extend((6+i,6+(i+1)%n,6+n+(i+1)%n,6+n+i) for i in range(n))
    faces.append(tuple(range(6+n,6+2*n)))
    key='amp_'+str(RATINGS.index(rating))
    angle=radians(turn)
    def tex(face,v):
        if v.z>CROWN-.5 and face.center.z>.007:
            u=v.x*cos(angle)-v.y*sin(angle)
            w=v.x*sin(angle)+v.y*cos(angle)
            return finish.uv(key,.5+u/10.4,.5+w/10.4)
        t=(atan2(v.y,v.x)/tau)%1
        if t<.01 and face.center.y<0:
            t=1
        return finish.uv('breaker',t,max(v.z/CROWN,0))
    o=g.mesh_part(root,'Thermal breaker',(x,z,0),pts,faces,g.HARDWARE,uv=tex)
    m=o.data
    if m.polygons[-1].normal.z<0:
        m.flip_normals()
    normals=[]
    for f in m.polygons:
        f.use_smooth=True
        for vertex in f.vertices:
            u,v,h=pts[vertex]
            if f.index==len(faces)-1:
                normal=Vector((u*.052,v*.052,1))
            elif f.index>=6+n:
                normal=Vector((u,v,.72 if h<5 else 1.63))
            else:
                sector=round(atan2(v,u)*6/tau-.5)
                phi=(sector+.5)*tau/6
                delta=((atan2(f.center.y,f.center.x)-phi+tau/2)%tau)-tau/2
                phi+=round(delta*6/tau)*tau/6
                normal=Vector((cos(phi),sin(phi),.61 if h<1 else 1.38))
            normals.append(normal.normalized())
    m.normals_split_custom_set(normals)
    return o


def fitted_pedestal(p):
    a=pedestal()
    for t,x,z,h,d in a.rows:
        p.t.legend(t,x,z,h,d)
    for q,r,w in a.lines:
        p.line(*q,*r,w)
    for x,z,rat in a.caps:
        p.seat(x,z,7.24)
        button(p.g,p.root,x,z,rat,-90)
    p.finish()


def faceplate(g,root,key,x=0,z=0):
    _,_,w,h,d=finish.TILES[key]
    width,height=(w-1)/d,(h-1)/d
    q=g.plate(root,'Breaker placard',(x,z,-.23),g.rect(width,height),.46,g.SATIN)
    m=q.data
    m.materials.append(g.HARDWARE)
    uv=m.uv_layers.active.data
    for f in m.polygons:
        if f.normal.z<.99:
            continue
        f.material_index=1
        for i in f.loop_indices:
            v=m.vertices[m.loops[i].vertex_index].co*1000
            uv[i].uv=finish.uv(key,.5+v.x/width,.5+v.y/height)
    for a,b,rating in chart(key).caps:
        button(g,root,x+a,z+b,rating,-90 if key=='port_dc' and a>0 else 0)


def console(g,key,side,forward):
    """MS25212 rail, with cast cable cut-outs by station and side."""
    from .front_consoles_pedestal import twist
    direction,units,dx=BOARDS[key]
    w,h,studs=ms25212_panel_dimensions_mm(units)
    a,b=h*.5-.19,w*.5
    assert side*direction<0
    name=('Rear_' if key.startswith('aft') else '')+('Left' if side<0 else 'Right')+' breakers'
    root=g.pivot(name,None,(side,forward-units*PITCH*.5,-510.4))
    root.rotation_euler.z=radians(90*direction)
    if key=='star_ac':
        edge=[(-a,-b),(a,-b),(a,-25),(a-25.7,-25),(a-30.5,-23),
              (a-33.8,-19),(a-34.8,-14),(a-34.8,-6),(a-33.4,-1),
              (a-30,3.1),(a-25.7,4.5),(a-11,4.5),(a-11,b-12),
              (a-9.5,b-10),(a,b-10),(a,b),(-a,b)]
    elif key=='aft_port':
        edge=[(-a,-b),(a,-b),(a,b),(-a,b),(-a,b-15),(-a+33,b-15),
              (-a+39.5,b-16.5),(-a+44,b-20),(-a+46,b-27),(-a+46,12),
              (-a,-31)]
    elif key=='aft_star':
        edge=[(-a,-b),(a-18,-b),(a-18,-b+2.8),(a-16,-b+5),(a,-b+5),
              (a,-15),(a-13,-15),(a-17,-13),(a-18.2,-10),
              (a-17,-6.5),(a-13,-4.8),(a,-4.8),(a,b),(-a,b)]
    else:
        edge=g.rect(a*2,b*2)
    g.plate(root,'Insulating backboard',(0,0,-3.73),edge,6.65,g.DARK)
    faceplate(g,root,key,dx)
    for x,y in fasteners.occupied(g,units,studs):
        s,t=direction*y,-direction*x
        if key=='aft_star' and s>90:
            s-=2*PITCH
        if key=='aft_port' and s<-115 and t<0:
            s+=4*PITCH
        g.turn(root,'Dzus',(s,t,0),[(4.75,0),(4.72,1.15)],g.STEEL,twist(90))
        # The solid strip ends just below the countersunk head lip.
        ring=[(r*cos(tau*i/10),r*sin(tau*i/10),h)
              for r,h in ((5.26,-.44),(4.75,0)) for i in range(10)]
        g.mesh_part(root,'Ferrule',(s,t,0),ring,g.strip_faces(10,2)[:-2],g.GRAPHITE)
    if key=='star_ac':
        # The diagonal fitting in Fig 1-43 has a round heel and a fold
        # across the free end. Its use and finish are not specified.
        # The foot bears on the insulating board, outside the placard.
        basis=twist(45)
        foot=(53.6,33.4,-.405)
        rim=[(6.1*cos(tau*j/20),6.1*sin(tau*j/20)) for j in range(10,21)]
        points=[basis@Vector((u,v,h)) for u,v in rim for h in (0.,.85)]
        for d,h in ((8.55,0.),(9.45,.095),(17.25,1.83)):
            points.extend(basis@Vector((u,d,b)) for u in (6.1,-6.1) for b in (h,h+.85))
        arc=list(range(0,22,2))+[22,24]
        faces=[list(reversed(arc)),[i+1 for i in arc]]
        for a,b in zip(arc,arc[1:]+arc[:1]):
            if a!=22:
                faces.append([a,b,b+1,a+1])
        for s in (22,26):
            faces.extend(([s+1,s+5,s+7,s+3],[s+2,s+6,s+4,s],
                          [s,s+4,s+5,s+1],[s+3,s+7,s+6,s+2]))
        faces.append([30,32,33,31])
        g.mesh_part(root,'Right board folded tab',foot,points,faces,g.GRAPHITE)
        g.screw(root,(*foot[:2],foot[2]+.85),angle=13,r=3.78)
    return forward-units*PITCH


def map_case(p):
    """Pressed stiffener, small inboard slot and snap, owner_30."""
    g,h,t=p.g,p.h,p.t
    stock=p.stock*.5-28.
    a=h*.5-28.
    center=-9.2
    def curve(r):
        return [(center+r*cos(tau*j/20),a*sign+r*sin(tau*j/20))
                for sign,start in ((1,0),(-1,10)) for j in range(start,start+11)]
    q=np.maximum(abs(t.x-center)-3.36,abs(t.z)-10.75)
    t.color[q<.6]=(18,19,19)
    t.ao[q<.6]=.54
    # Actual sheet bears against the lid, with a narrow rolled edge.
    d=np.hypot(t.x-center,np.maximum(abs(t.z)-stock,0))
    t.relief_cut(abs(d-19.12)-.44,.25,.6)
    t.ao*=1-.49*np.clip((21.3-d)*.27,0,1)
    lid=np.maximum(abs(t.x)-53,abs(t.z)-p.stock*.5+4)
    t.relief_cut(abs(lid)-.42,.39,.56)
    t.ao*=np.where(abs(lid)<1.56,.81,1.)
    n=len(curve(1))
    points=[(x,y,z) for r,z in ((18.83,-.06),(18.2,1.83),(13.1,5.16),(5.,6.7))
            for x,y in curve(r)]
    faces=g.strip_faces(n,4)[:-2]
    k=3*n
    # The flat top spans both radiused ends. Cut the little access slot
    # through the crown and return its walls to the dark box beneath it.
    for j in (0,11):
        faces.append([k+j+i for i in range(11)])
    q=len(points)
    points.extend((x+center,y,z) for z in (6.7,.03)
                  for x,y in ((2.76,10.55),(-2.76,10.55),(-2.76,-10.55),(2.76,-10.55)))
    corners=[k,k+10,k+11,k+21]
    for i in range(4):
        j=(i+1)%4
        faces.extend([(corners[i],corners[j],q+j,q+i),(q+i,q+j,q+4+j,q+4+i)])
    rib=g.mesh_part(p.root,'Map case pressing',(0,0,0),points,faces,g.TUB,smooth=True)
    mesh=rib.data
    if mesh.polygons[3*n].normal.z<0:
        mesh.flip_normals()
    mesh.materials.append(g.DARK)
    for i in range(3*n+3,len(mesh.polygons),2):
        mesh.polygons[i].material_index=1
        mesh.polygons[i].use_smooth=False
    for xr in (-49.5,49.5):
        for sign in (-1,1):
            g.screw(p.root,(xr,sign*(h*.5-9.7),0),angle=xr+sign,r=2.58)
    g.block(p.root,'Case hinge',(55.22,0,.52),(3.6,h-12,2.76),g.GRAPHITE,.7)
    for j in range(1,8):
        g.block(p.root,'Hinge knuckle',(55.22,(h-12)*(j/8-.5),1.02),
                (3.79,(h-12)/12,2.2),g.TUB)
    y=a-5.6
    band=[(-52,0),(-32,0),(-29.36,.39),(-26.68,2.71),(-22.3,5.47),
          (-14.3,6.84),(-4.4,6.84)]
    coords=[(x,b,z+r) for r in (0.,1.47) for x,z in band for b in (-6.15,6.15)]
    d=2*len(band)
    parts=[[0,d,d+1,1],[d-1,d-2,2*d-2,2*d-1]]
    for i in range(0,d-2,2):
        parts.extend([(i,i+2,i+3,i+1),(i+d,i+d+1,i+d+3,i+d+2),
                      (i,i+d,i+d+2,i+2),(i+1,i+3,i+d+3,i+d+1)])
    g.mesh_part(p.root,'Retention strap',(0,y,-.13),coords,parts,g.RUBBER,smooth=True)
    g.screw(p.root,(-9.68,y,8.13),angle=31,r=3.32)
    g.turn(p.root,'Snap',(-42.66,y,1.29),[(4.19,0),(4.19,.8),(3.19,1.66)],g.NICKEL,n=10)
    # At starboard when seated the words read from front to back.
    draw_ms33558_text(np.rot90(t.mask),-np.rot90(t.z),np.rot90(t.x),
                      'MAP CASE - NO STEP',0,26,7.36,t.density,t.height,t.width,.94)
    # The stencil must be wholly inside the continuous centre island.
    assert np.max(abs(t.z[t.mask>.001])) < p.extend[0]-.2
    p.finish()


def shelf_equipment(atlas):
    # The backs of the turned trays land on the forward face of the
    # fixed pressure deck at y=-1730.70. Their component positions are
    # estimated from the plan and the headbox envelope, not stations
    # or dimensions called out on the maintenance sketch.
    from .front_consoles_pedestal import Panel
    g=atlas.g
    s=g.pivot('Rear shelf',None,(0,0,0))
    for x,w,y,d in ((-284,172,-251,78),(284,172,-239,102)):
        g.block(s,'Fixed shelf',(x,y,-224),(w,d,10),g.TUB,1.2)
        g.block(s,'Rear service rail',(x,-296,-247),(w,13,39.6),g.DARK,.73)
        for sign in (-1,1):
            g.plate(s,'Cantilever web',(x+sign*(w*.5-6),0,0),[(-290,-228),
                    (-290,-269),(y+d*.5-3,-237),(y+d*.5-3,-228)],4,g.TUB,0,g.SIDE)
    bed=g.pivot('Behind rear headrest',None,(284,-239,-212))
    g.block(bed,'Shelf bus',(0,0,-4.03),(166.4,101.3,7.21),g.DARK,.84)
    faceplate(g,bed,'service_bus')
    for x in (-76.5,76.5):
        for z in (-45.7,4.4):
            g.screw(bed,(x,z,0),angle=x+z,r=2.88)
    p=Panel(atlas,'upper','Rear service',(-284,-254,-212),0,size=(170,54),
            light=True,fasteners=[(-79,20.4),(79,-21.)])
    for j,(title,key,names) in enumerate((
            ('MISSILE|SELECT','missile_select','AIM-9B,AIM-9J,AIM-9E'),
            ('IFF ANT|TEST','iff_ant_test','AFT,BOTH,FWD'),
            ('AUX INLET|DOOR TEST','aux_inlet_test','GND TEST,FLIGHT'),
            ('ATT & HDG|POWER','att_hdg_power','OFF,ON'))):
        x=-47.7+38.1*j
        for i,txt in enumerate(title.split('|')):
            p.label(txt,x-8,21.43-i*4.23,2.64)
        toggle=p.toggle(x,-6,key=key+'_sw',three=j<2)
        # +X in the cast face sweeps a +Z bat towards the aft label.
        toggle['ocs_direction']=1
        toggle['ocs_rest']=.5 if j<2 else 1.
        toggle['ocs_legend']=names
        choices=names.split(',')
        for i,txt in enumerate(choices):
            p.t.legend(txt,x-19,-6+10.8*(1-2*i/(len(choices)-1)),2.5,.93)
    p.line(-73,12.62,73,12.62)
    p.finish()
