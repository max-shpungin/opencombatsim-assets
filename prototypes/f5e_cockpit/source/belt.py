# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5E E-3 R13. Adapted from F-2 R8 pilot restraints. All coordinates RFU millimetres from the station eye."""
from belt_surface import Surface, woven, X,Y,Z,V,steel,bronze,grey,dark
import numpy as np
from belt_surface import unit

HANDS=((-1,'left'),(1,'right'))
CX=-3.11


def tray(m,source):
    """Two shallow receiving channels where the lower tray and kit formerly
    overlapped. Keep the four-triangle opening boundary and its UV plane."""
    q=np.unique(source.reshape(-1,3),axis=0)
    assert len(q)==6
    h=q[0,2]
    # Counterclockwise outline starts at left rear.
    a,b,c,d,e,f=q[[1,4,5,3,2,0]]
    def flat(points):
        p=V(points)
        m.patch('pan_top',p,[[0,i,i+1] for i in range(1,len(p)-1)],
                [1280,610.9]+1.15*p[:,:2]*[1,-1],np.tile(Z,(len(p),1)))
    holes=[]
    for s,label in HANDS:
        x=38*s
        rim=V([[x-13,-109,h],[x+13,-109,h],[x+13,162,h],[x-13,162,h]])
        holes.append(rim)
        toe=rim.copy()
        toe[:2,2]=-826.96
        toe[2:,2]=-824.84
        name=label+'_pan_channel'
        m.flat(name,toe,[0,-2.12,271],dark,0)
        m.flat(name,[rim[0],rim[1],toe[1],toe[0]],Y,dark,0)
        # R12's kit buries 8--16 mm of the pan across its full width.
        # Return the groove to the rear face of the kit, then under its
        # base. Do not extend the walls up through the overlapping faces.
        lip=V([[x-13,162.,-816.05],[x+13,162.,-816.05]])
        m.flat(name,[lip[0],lip[1],toe[2],toe[3]],-Y,dark,0)
        for i,side in enumerate([-1,1]):
            top=V([x+13*side,-57.5,h])
            bottom=V([x+13*side,-57.5,-824.61])
            m.flat(name,[rim[i],top,bottom,toe[i]],-side*X,dark,0)
            m.flat(name,[bottom,lip[i],toe[3-i],toe[i]],-side*X,dark,0)
    l,r=holes
    flat([a,b,r[1],r[0]])
    flat([a,r[0],l[1]])
    flat([a,l[1],l[0]])
    flat([l[1],r[0],r[3],l[2]])
    flat([d,e,l[3],l[2]])
    flat([d,l[2],r[3]])
    flat([d,r[3],r[2]])
    flat([a,l[0],l[3],e,f])
    flat([b,c,d,r[2],r[1]])


def separator(m):
    # Keep the independent separator behind both shoulder feeds. Bracket
    # cheeks seat on the back plate, just under the back of the head pad.
    reel=V([0.,-179.,-176.])
    m.cylinder('separator_reel',reel,Y,Z,35,7.,steel,8)
    for s,label in HANDS:
        m.block(label+'_reel_mount',reel+16*s*X-13*Y,reel+16*s*X+5*Y,2.45*X,8.2,grey)
    # The tail enters the reel on its near tangent. The fork is sewn to
    # two courses in a doubled hem, a short section above the open split.
    woven(m,'separator_feed',[(0,-172.8,-173),(0,-170.6,-178),(0,-171,-185),
           (0,-179,-205),(0,-181.6,-219),(0,-179.0,-249),(0,-176.6,-269)],X,28,1,gauge=2.,box=(5,))
    for s,label in HANDS:
        def row(x,y,z):
            return (s*x,y,z)
        # Approximate a loaded strip along the inclined backing. Settle in
        # the channel under the hard kit, with a slight lead around its heel.
        x=38.
        rows=[row(8.9,-177.5,-248),row(9.3,-175.2,-269),row(24.4,-165.2,-352),
              row(36.2,-147.,-503),
              row(x,-114.3,-776),row(x,-110,-796),row(x,-97,-814.5),
              row(x,-83,-823),row(x,-54,-825.32),
              row(x,140,-817.76),row(x,156,-817.18)]
        woven(m,label+'_separator',rows,X,17.,1,gauge=1.86,box=(0,9))
        # The exposed edge of the front clamp is recessed one fabric
        # thickness below the compressed tape in the terminal.
        m.block(label+'_forward_clamp',V([s*x,152,-820.83]),V([s*x,163,-820.8]),11.45*X,3.94,steel)


def hbu(m,node,report):
    # Both ends of the seated cross-link engage a stanchion continuing
    # into the manual latch casting. Three loops share the same bore axis.
    centre=V([CX,75.,-739.9])
    length=44.
    m.cylinder('belt_link',centre,Y,Z,length,3.98,bronze,10)
    for s,label in HANDS:
        m.block(label+'_link_socket',centre+20.3*s*X-5*Y,centre+20.3*s*X+23*Y,
                3.42*X,5.92,steel)
    # Recess the middle of the static bed to carry the kit tape under the
    # fixed latch. The squeeze and release cover retain their original axes.
    m.block('belt_bed',V([CX,91,-742.34]),V([CX,125.2,-742.34]),25.4*X,1.65,grey)
    eyes={}
    for label,dx in [('left',-10.4),('right',0),('kit',10.4)]:
        o=centre+X*dx
        m.eye(label+'_eye',o,8.4,8.52,4.64,bronze if label=='kit' else steel,12)
        eyes[label]=dict(centre=o.tolist(),width=8.4,offset=dx,inner_radius=4.64,outer_radius=8.52)
    report['links'][node]=dict(centre=centre.tolist(),axis=X.tolist(),span=length,
                                 radius=3.98,eyes=eyes)
    for s,label in HANDS:
        # A wide clevis reduces to a narrow heel where the eye projects.
        # Keep both shoulders separate all the way around the common pin.
        x=CX+s*24.
        for sign,part in [(-1,'inner'),(1,'outer')]:
            a=V([x+20.6*sign*s,45.,-744.])
            m.die(label+'_shoulder_'+part,a,X*sign*s,Y,
                  [(-2.97,-4.39),(.36,-4.39),(2.97,-2.1),(2.97,11.55),(-2.97,12.8)],4.12)
        m.die(label+'_shoulder_base',V([x,55.4,-744.]),s*X,Y,
              [(-23.35,0.),(23.45,0.),(22.94,3.3),(20.9,5.1),
               (-17.45,8.5),(-22.87,5.5)],3.96)
        a=V([CX+(-10.4 if s<0 else 0.),59.,-744.])
        # The right lug is set inboard of its clevis, so the first
        # shoulder eye has room to slide next to it on the left.
        m.block(label+'_shoulder_heel',a+[7.1*s,0.,0.],a+[0.,10.1,2.6],3.35*X,2.5)
    # Down-going third eye and a crimp at the stitched end of the webbing.
    # The tape continues around the leading edge into the existing doubled
    # tab with its two retained fasteners.
    m.block('kit_neck',centre+[10.4,5.,-4.95],V([5.9,94.,-747.16]),3.7*X,1.52)
    m.block('kit_clamp',V([4.,89.,-747.16]),V([4.,98.,-747.16]),9.3*X,1.77,bronze)
    rows=[(4.,96,-747.1,X,17),(3.,124,-745.34,X,19.5),
          (2.,129,-744.54,X,20),(0,139,-741.24,X,21),(0,147,-740.7,X,22),
          (0,164,-741.6),(0,173,-743.6),(0,179.5,-747.8),(0,182.2,-753.4),
          (0,183.3,-760),(0,183.1,-775),(0,182.45,-785.)]
    woven(m,'kit_retention',rows,X,22.,0,gauge=1.88,box=(0,))


def restraints(m,node,report):
    hand=-1  # fastened pilot drape
    for s,label in HANDS:
        v=unit(-Z+(.214-.048*s)*Y)
        n=np.cross(X,v)
        adjuster=V([s*88.32+3.7,-121.65+s*6.7,-452.8+s*13.8])
        hip=V([s*168.,112.,-721.])
        lap=V([CX+48*s,105.,-737.64])
        eye=V([CX+24*s,45.,-744.])
        incline=unit(s*X+.262*Z)
        def roll(suffix,o,run,side,half,span,tape):
            key=label+'_'+suffix
            m.cylinder(key,o,run,side,span,3.52,steel,8)
            report['rolls'].append(dict(node=node,bar=key,tape=label+'_'+tape,
                 centre=o.tolist(),run=run.tolist(),face=side.tolist(),half=half,span=span))
            return o,run,side
        a=roll('adjuster_in',adjuster-39*v,v,-n,17.5,44.,'upper')
        b=roll('adjuster_out',adjuster+39*v,-v,-n,17.,44.,'lower')
        c=roll('shoulder_eye',eye,Y,-Z,17.,42.,'lower')
        d=roll('buckle',lap,-s*X,-Z,18.,44.,'lap')
        e=roll('hip',hip,incline,s*np.cross(Y,incline),18.,42.5,'lap')
        for k in (-1,1):
            edge='inner' if k<0 else 'outer'
            for bar,direction,key in [(a,-1,'in'),(b,1,'out')]:
                tip=bar[0]+21.55*k*X
                m.die(label+'_adjuster_'+key+'_'+edge,tip,k*X,direction*v,
                      [(-3.38,-23),(3.38,-23),(3.38,2.),(.65,4.8),(-3.38,4.8)],4.7)
            anchor=hip+21*k*Y
            m.block(label+'_hip_'+edge,anchor-4.38*s*X,anchor+19*s*X,2.*Y,6.)
            catch=lap+21.78*k*Y
            m.die(label+'_buckle_'+edge,catch,k*Y,s*X,
                  [(-2.92,-21.9),(2.92,-21.9),(2.92,2.1),(.55,4.67),(-2.92,4.67)],4.94)
        # Gentle lay under gravity. Longer reaches have one change of bias.
        # The two adjusters are at different heights, each eye has its own
        # turn onto the cushion. No repeated waveform in the centreline.
        u=a[0]-v*24-5.04*n
        rows=[(58*s,-135,-171),(58*s,-129,-171.1),(58*s,-124.3,-173.4),
              (58*s,-120.7,-178.1),(58*s,-119.5,-185.4)]
        start=V(rows[-1])
        # Follow both end tangents without a sideways change of direction.
        # Roll the unloaded edge once according to the seat and arm.
        b1=start+[1.25*s,-2.,-.35*abs(start[2]-u[2])]
        b2=u-v*(.335*abs(start[2]-u[2]))
        for t in (.16,.39,.62,.835):
            w=1.-t
            pos=w**3*start+3*w*w*t*b1+3*t*t*w*b2+t**3*u
            bias=16*w*w*t*t
            pos+=bias*(X*(1.8*hand-.8*s)+Y*(-2.7+1.7*hand*s))
            rows.append((*pos,X+bias*((.147*hand+.063*s)*Y+.084*s*Z)))
        woven(m,label+'_upper',rows,X,35.,0,(None,a))
        def lower(x,y,z,w=0.,k=0.):
            return (s*x,y,z,X+Y*w+Z*k)
        o=b[0]+24*v-5.04*n
        rows=[]
        touch=V([s*(80.3+2.2*s),-46.6,-608.])
        b1=o+v*np.linalg.norm(touch-o)*.42
        b2=touch+V([4.8*s,-20.,31.])
        for t in (.265,.575,.828):
            w=1.-t
            pos=w**3*o+3*w*w*t*b1+3*t*t*w*b2+t**3*touch
            bias=16*w*w*t*t
            pos+=bias*(X*hand*1.9+Y*(s*1.3+.4))
            rows.append((*pos,X+(.17*bias*hand+.09*t*s)*Y+.064*t*s*Z))
        root=abs(eye[0])
        rows.extend([lower(abs(touch[0]),-46.6,-608,.09*s,.064*s),
              lower(76.6+2*s,-37.8,-628,.08*s,.095*s),
              lower(72.4+s,-32.4,-649,.07*s,.11*s),lower(66.2,-29.,-674,.055*s,.10*s),
              lower(55.7+hand*.67-s,-22.3,-701,.051*s,.102*s),
              lower(45.7-2*s,-15.1,-721,.069*s,.123*s),
              lower(root+13.1,-7.8,-735,.087*s,.105*s),lower(root+7.5,0.,-743,.073*s,.071*s),
              lower(root+2.65,10.,-747.73,.032*s,.036*s)])
        woven(m,label+'_lower',rows,X,34.,1,(b,c))
        rows=[]
        for t in (.19,.44,.695,.88):
            aa=d[0]-24*d[1]+5.04*d[2]
            bb=e[0]-24*e[1]+5.04*e[2]
            o=aa+(bb-aa)*t
            load=4*t*(1-t)
            o+=load*((-2.1*s+1.34*hand)*Y-(2.85+1.2*s)*Z)
            rows.append((*o,Y+Z*load*(.05*s+.035*hand)))
        woven(m,label+'_lap',rows,Y,36.,0,(d,e))


def install(node,source,report):
    m=Surface()
    tray(m,source)
    separator(m)
    hbu(m,node,report)
    restraints(m,node,report)
    yield from m.emit()
