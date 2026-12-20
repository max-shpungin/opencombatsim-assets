"""F-5F crew services. Station-relative Blender mm, empty cockpit.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

T.O. 1-70, 1-131, 1-140 and 2-4 establish the stowage, the valve to
seat disconnect, the dust lid and the front dual coupling. The hidden
terminations, hose lengths and hinge dimensions are assembly fits.
"""
from math import cos, sin, tau

from mathutils import Vector

from .ejection_seat import Batch, X, Y, Z, UP, FWD, back
from .f2_headbox import route, hose
from .f2_seat_controls import journal


def dust_lid(b, tip):
    """Downward-facing quick disconnect, spring lid and captive barrel.
    Both ends of the pin engage the fixed cheeks. The moving
    journal and lid turn together around the roller, clear of the hose."""
    b.tag='suit barrel'
    b.lathe(tip,Z,[(8.62,6.5),(8.62,.6),(9.,0),(14.1,0),(14.11,5.2),
             (13.24,6.2),(13.24,16.8),(11.78,20.71)],
             'black',14,sides=['gull','steel','steel','black','black','knurl','gull'])
    pin=tip-17.55*Y-1.9*Z
    b.tag='suit hinge'
    for side in (-1,1):
        b.panel(pin+(6.7*side+2.39)*X,Y,Z,[(-2.71,-1.4),(-1.5,-2.77),
                (1.,-2.77),(2.45,.19),(2.7,2.32),(10.,4.78),(10.,8.39),
                (.44,7.42),(-2.71,5.04)],4.78,'gull')
    b.peg(pin-9.32*X,X,1.34,18.64,'steel',10)
    lid=Batch(b.rig,'anti_g_dust_cap',pin,b,('axis_lever',-107.,'axis_mechanical',None))
    lid.home=lid.rest=lid.spring=0.
    lid.legend='CLOSED,OPEN'
    lid.tag='suit hinge barrel'
    journal(lid,pin,X,[(-3.99,3.21),(3.99,3.21),(3.99,1.71),(-3.99,1.71)],
            ['black','steel','black','steel'],10)
    lid.tag='suit lid'
    lid.lathe(tip,Z,[(13.45,-3.94),(15.12,-3.24),(15.12,-.25)],'black',18,
              sides=['gull','black'])
    lid.panel(tip-1.4*Z,X,Y,[(-5.,11.6),(5.,11.6),(5.,18.9),(3.52,20.75),
                        (-3.52,20.75),(-5.,18.9)],2.21,'steel',.59)


def feed(rig,port):
    """The suit valve is under the ANTI-G TEST plate. The elbow
    attaches to the console's inboard return. The lower bend climbs
    parallel to the cushion edge, inboard of the external crank."""
    # This end and the supply hose stay with the console. The installed
    # seat carries the female half of the disconnect.
    b=Batch(rig,'SuitLead')
    y=-16.57 if b.rig.seat else -83.25
    b.tag='suit valve'
    # Seat the top shelf beneath the horizontal rail return at Z -525.
    # The locknut is entirely inboard of that return on both decks.
    b.panel((-254.9,y,-533),Y,Z,[(-17,-7.7),(-11,-13.5),(11,-13.5),
            (17,-7.7),(17,3.4),(11,7.72),(-11,7.72),(-17,3.4)],27.21,'gull',2.04)
    root=Vector((-268.,y,-525.28))
    b.peg(root-Z*.85,Z,11.3,6.8,'steel',6)
    b.lathe(root,Z,[(10.,5.1),(10.,12.25),(9.8,16.74)],'black',10,
            sides=['bronze','gull'])
    start=root+15.5*Z
    b.tag='suit line'
    if b.rig.seat:
        guide=[(-268,y-3.,-480),(-264,-39,-450),(-249,-108,-394)]
    else:
        guide=[(-268,y-2.,-484),(-259,-97,-462),(-245,-127,-420)]
    port=port-34*Z
    route(b,[start,*guide,(-228,-157,-370),(-210,-170,-309),port-18*Z,port],
          16,8.8,'hose',10,Z,Z,4)
    b.tag='suit supply plug'
    b.lathe(port,Z,[(10.1,-4.),(11.,2.1),(11.,5.48),(9.13,5.48),(9.13,16.9)],
            'steel',12,sides=['black','bronze','steel','steel'])


def mechanism(b,p):
    """Pilot-only sequenced disconnect on the left shoulder rail.
    The two return bends run from the block into its port cover heel."""
    b.tag='gas coupling'
    b.panel(p-8*X,-Y,Z,[(-27,-14),(26,-14),(29,-11),(29,11),
                         (26,14),(-27,14),(-29,11),(-29,-11)],34.5,'gull',1.42)
    b.panel(p-7.84*X-17.39*Z,-Y,Z,[(-29,-4),(29,-4),(29,4),(-29,4)],34.,
            'steel',.65)
    for s in (-1,1):
        b.stud(p-8*X+9.*s*Y,X*-1.,4.2)
    b.tag='gas line'
    for a in (-20.,0.,20.):
        b.peg(p+a*Y+Z*11.28,Z,5.84,8.,'steel',6)
    route(b,[p-20*Y+18*Z,p-20*Y+31*Z,p-17*Y+36*Z,
             p-10*Y+39*Z,p-3*Y+36*Z,p+31*Z,p+18*Z],10,3.25,'steel',7,Z,-Z)
    route(b,[p+20*Y+18*Z,p+20*Y+35*Z,(-201,-214,-146),
             (-194,-220,-135),(-177,-220,-132),(-162,-220,-132)],9,3.51,'black',7,Z,X)
    b.peg((-171.,-220.,-132.),X,5.32,8.5,'steel',6)
    b.tag='gas spigot'
    b.lathe(p,-Z,[(11.,19.),(11.,29.),(6.,32.),(6.,43.)],
            'steel',10,sides=['black','steel','bronze'])
    route(b,[p-40*Z,p-53*Z,p+5*X-65*Z,(-171,-223,-277),
             (-154,-219,-279)],7,4.21,'black',7,-Z,X)


def suit(b):
    # Keep both the spring and the disconnect on the shoulder structure.
    # The spring retains the upper hose in a relaxed forward loop.
    land=back(-180,-232)+FWD*9
    b.tag='suit clamp'
    b.panel(land,-X,UP,[(-21,-31),(8,-31),(11,-27),(11,26),
             (7,31),(-20,31),(-25,26),(-25,-28)],15.,'gull',1.43)
    for z in (-23.,23.):b.stud(land+UP*z,FWD,3.52,'screw')
    outlet=Vector((-205,-168,-234))
    b.panel(outlet+16*Z,X,Y,[(-15.,-14.5),(16,-14.5),(20,-10.5),(20,10.5),
                    (16,14.5),(-15,14.5)],32.,'gull',2.)
    b.tag='suit end'
    journal(b,outlet,-Z,[(14.5,11.54),(20.,11.54),(21.,13.4),(28.,13.4),
                        (28.,9.87),(14.5,9.87)],['black','steel','steel','steel','black','gull'])
    b.peg(outlet+Z*15.,Z,13.3,6.,'steel',6)
    b.lathe(outlet,Z,[(12.3,20.4),(12.22,26),(11.47,30.)],'black',10,
            sides=['knurl','gull'])
    feed(b.rig,outlet)
    if not b.rig.seat:mechanism(b,Vector((-203.,-221.,-210.)))
    tip=Vector((-181.,-56.,-314.))
    b.tag='suit hose'
    route(b,[outlet+Z*27.,(-205,-167,-179),(-204,-151,-156),(-200,-122,-152),
             (-189,-82,-171),(-182,-58,-218),(-181,-55,-262),tip+19.7*Z],
           18,10.7,'hose',11,Z,-Z,3)
    b.tag='suit spring'
    # The spring meets the ferrule above the dust lid, leaving space
    # at the underside for a suit lead. It is not a second live hose.
    route(b,[(-189,-171,-240),(-193,-156,-242),(-193,-119,-255),
             (-188,-87,-282),(-179,-70,-301),tip-8*Y+10*Z],
          9,3.13,'knurl',7,Y,Y)
    b.peg(tip-17.*Y+10*Z,Y,4.76,7.72,'bronze',7)
    dust_lid(b,tip)


def retention(b,p):
    """The hose continues forward inside the elbow pad and under the
    woven retention strap, Fig 1-70. Wrap both ears onto a bolted shoe."""
    b.tag='hose bracket'
    b.panel(p+Y*8.4,X,-Z,[(-14,14),(18,14),(24,28),(26,28),(26,45),
             (17,45),(11,33),(-14,33)],16.8,'gull',1.1)
    b.tag='retention strap'
    rows=[]
    path=[(-15.,-31.),(-15.,-20.)]
    path.extend((-15.*cos(tau*k/20),15.*sin(tau*k/20)) for k in range(11))
    path.extend(((15.,-20.),(15.,-31.)))
    for x,z in path:
        normal=(x*X+max(z,0)*Z).normalized()
        at=p+x*X+z*Z
        rows.append([at+r*normal+y*Y for r,y in
                     ((-.98,-7.82),(.98,-7.82),(.98,7.82),(-.98,7.82))])
    def coords(i,j):
        h=j/(len(rows)-1)
        v=(j+1)/(len(rows)-1)
        a,d=((.1,.23),(0.,1.),(.07,.18),(1.,0.))[i]
        return [(a,h),(d,h),(d,v),(a,v)]
    b.loft(rows,'web',coords=coords)
    b.tag='strap pin'
    b.peg(p-16.24*X-23.4*Z,X,3.21,32.48,'steel',8)
    b.stud(p-16.24*X-23.4*Z,-X,5.62,'screw')


def sweep_lead(b,start,direction,spans,radius,key,sides):
    """Hermite bends pinned at the roots of the swages and at each
    strap or clamp. A new pitch section ends at each repeated chart.
    """
    points=[Vector(start)]
    dirs=[direction.normalized()]
    breaks=[0]
    for route_end,axis,count,length,end_repeat in spans:
        q=Vector(route_end)
        p=points[-1]
        scale=(q-p).length*length
        a=dirs[-1]*scale
        d=Vector(axis).normalized()*scale
        for step in range(1,count+1):
            t=step/count
            v=p+(q-p)*t*t*(3-2*t)+t*(1-t)*((1-t)*a-t*d)
            slope=(q-p)*(6*t*(1-t))+a*(1-4*t+3*t*t)+d*t*(3*t-2)
            points.append(v)
            dirs.append(slope.normalized())
        if end_repeat:breaks.append(len(points)-1)
    if len(breaks)==1:breaks=[]
    else:assert breaks[-1]==len(points)-1
    return hose(b,points,dirs,radius,key,sides,breaks)


def breathing(b):
    """Right oxygen lead and adjacent interphone cable. The mask, suit
    and emergency bottle in the personal-equipment drawing are omitted."""
    from .ejection_seat import flange, socket, clamp
    b.tag='oxygen'
    mount=flange(b,1,-252,0)
    b.lathe(mount,FWD,[(21.6,-.5),(21.6,4),(18.,12)],'gull',n=12)
    origin=socket(b,mount+11.74*FWD,FWD,13.)
    guide=Vector((167.,68.,-611.))
    hand=Vector((136.,151.,-634.))
    axis=(-X+.54*Y-.3*Z).normalized()
    b.tag='breathing hose'
    path,dirs=sweep_lead(b,origin,FWD,[
        ((173,-85,-279),-Z,5,1.34,False),
        ((173,-93,-313),(0,-.34,-.94),2,1.,True),
        ((173,-104.38,-347.7),(0,-.173,-.985),1,1.,False),
        ((173,-107,-407),-Z,1,1.,True),
        ((172.97,-102.32,-446.12),(-.005,.172,-.985),1,1.,False),
        ((172,-83,-500),(-.02,.52,-.85),2,1.,True),
        ((167,-18,-573),(0,.74,-.676),2,1.,True),
        ((167,48,-611),Y,4,1.07,False),
        (guide,Y,1,1.,True),
        ((167,97,-612),(0,.987,-.163),1,1.,False),
        (hand,axis,5,1.18,True)],13.,'hose',12)
    for i in (8,10):clamp(b,path[i],dirs[i])
    retention(b,guide)
    b.tag='oxygen socket'
    b.lathe(hand,axis,[(14.12,-3.),(15.21,2.1),(15.21,11.5),(13.98,12.6),
                (13.9,18.84),(13.1,20.),(8.31,20.),(8.31,11.5)],
            'black',14,sides=['gull','knurl','steel','black','steel','steel','gull'])
    # The strain relief takes the thinner communication cord outboard
    # of the oxygen clips. It enters a socket under the same connector.
    b.tag='headset cord'
    end=hand-20*Z
    root=back(148,-297)+2*FWD
    b.peg(root-1.84*FWD,FWD,5.34,11.84,'steel',6)
    b.peg(root+9*FWD,FWD,4.91,8.,'black',8)
    route(b,[root+15*FWD,(151,-122,-301),(152,-102,-328),
             (152,-105,-366),(152,-100,-446),(152,-78,-505),(149,-21,-577),
             (145,31,-614),(142,70,-630),(144,106,-637),
             (144,128,-646),end-11*axis,end],21,3.13,'black',7,FWD,axis)
    b.tag='headset jack'
    b.lathe(end,axis,[(4.84,-4.3),(7.11,1.),(7.11,9.46),(6.31,11.16),
                 (3.19,11.16),(3.19,7.35)],'black',10,
                 sides=['black','gull','black','steel','black'])
