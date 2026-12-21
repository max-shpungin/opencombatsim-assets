"""Tandem analogue instruments in main-panel millimetres, positive depth aft.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Control inputs keep their own pivots. Other moving pieces consume caller-supplied
measurements. The GLB contains their reference position and piecewise scales,
including the secondary needles, individual digit sleeves and mechanical flags.
"""
from __future__ import annotations
import json
from math import ceil, cos, pi, radians, sin, sqrt, tau
import numpy as np

from .front_main_panel import ATI, SIZE, BLACK, INK, Tile, Part, radial, rotate
from .f2_gauges import PROFILES
from .instrument_art import (Scale, SCALES, DIAL, RED, GOLD, NEEDLE, angle, dial,
                             ball_chart, mach_card, mach_mask)


def signal(key, lo, hi, rest):
    assert lo<=rest<=hi and hi>lo
    return key, (lo, hi, rest)


def scaled(key, scale, value):
    return signal(key, scale[0][0], scale[-1][0], value)


def linear(s, rate=1):
    a, b, _ = s[1]
    return (s, ((a, a*rate), (b, b*rate)))


def driven(p, *, rotation=(), scroll=None, shift=None, trim=None, group='flight'):
    """Describe the neutral transform of the exported mesh and every input.

    Rotation angles add, clockwise from twelve. Shift is a local X slider in mm,
    after rotation. Scroll is (signal, deltaV, divisor, modulus) in glTF UV space.
    A zero divisor selects continuous travel. One dimensional inputs are clamped
    by the consumer. No aircraft or sensor equations are encoded here.
    """
    record = dict(group=group, inputs={})
    for (key, values), knots in rotation:
        record['inputs'][key] = values
        record.setdefault('angle', []).append([key, knots])
    for name, entry in [('slide',shift), ('v',scroll)]:
        if entry:
            (key, values), *params = entry
            record['inputs'][key] = values
            record[name] = [key, *params]
    if trim:
        # Main attitude indicator. Apply pitch trim in the pitch channel's
        # units before limiting to the printed sphere's mechanical span.
        assert scroll and not scroll[2]
        key,values = trim
        record['inputs'][key] = values
        record['v_trim'] = key
    assert record['inputs']
    p.extras['ocs_instrument'] = json.dumps(record, separators=(',',':'))
    return sum(angle(k, s[1][2]) for s, k in rotation)


def shared(tiles, key, callback, *args):
    if key not in tiles:
        tiles[key] = callback(*args)
    return tiles[key]


def flag_sheet(words, colors, width, height):
    w, h = width, height
    # Keep eight extra rows on each side of every indication. Diagonal
    # dark windows can otherwise pick up the white edge of the next cell
    # during minification, even when their centre is completely dark.
    pitch = (ceil(6*h)+16)/6 if len(words)>1 else h
    t = Scale(w, pitch*len(words), 6, DIAL)
    t.window_v = .936*h/pitch
    for i, (word, (bg,fg)) in enumerate(zip(words, colors)):
        z = (len(words)/2-.5-i)*pitch
        t.box(0,z,w,pitch,bg)
        if word=='' and words==('','OFF'):
            # Dark slot visible below the 30 mark when the flag is parked.
            # The bevel and opening sit inside the existing indicator window.
            dx, dz = abs(t.x)-w*.5+.68, abs(t.z-z)-h*.5+.6
            rim = np.maximum(dx,dz)
            t.rgb[rim<.4] = (10,11,13)
            t.rgb[rim<.17] = (19,20,22)
            t.engrave[rim<.38] = -.075
        elif word == '#':
            t.rgb[(np.abs(t.z-z)<h*.49) & (((t.x-t.z)%(h*.65))<h*.325)] = fg
        elif word in ('^','V'):
            for j in range(17):
                y = (j/16-.5)*h*.65
                y = y if word=='V' else -y
                r = w*.36*(j+.15)/16
                t.line((-r,z+y),(r,z+y),h/15)
            t.ink(fg)
        elif word:
            t.lettering(word, 0, z, min(h*.69,w/(len(word)*.94)), width=.82)
            t.ink(fg)
    return t


def digit_sheet(inverse=False):
    # Eleven intervals. The last repeats zero so that a rolling nine is seamless.
    bg,fg = ((213,207,183),BLACK) if inverse else ((14,15,17),NEEDLE)
    t = Scale(7,110,6,bg)
    for i in range(11):
        z = 50-10*i
        t.lettering(i%10,0,z,7.1,width=.89,stroke=.165)
        t.ink(fg,.037)
        t.box(0,z+4.79,7,.28,(9,11,14) if not inverse else (131,126,117))
    t.ao = np.clip((3.58-np.abs(t.x))/.95,.37,1)
    return t


def sleeve(p, tile, x, z, w, h, depth, source, count, *, divisor=0,
           modulus=0, group='flight', rotation=0, bow=0):
    """A recessed window onto a cylindrical printed strip anchored to a pivot."""
    val = source[1][2]
    i = val if divisor==0 else int((val+1e-7)/divisor)%modulus
    assert 0<=i<count
    step = tile.h/count/SIZE
    driven(p, scroll=(source, step, divisor, modulus), group=group)
    # V on exported glTF PNG increases downward. Blender V increases upward.
    rows = [(-.5,0), (0,bow), (.5,0)] if bow else [(-.5,0),(.5,0)]
    span = getattr(tile,'window_v',.936)
    for (a,b),(c,d) in zip(rows,rows[1:]):
        pts = [(-.5,a,b),(.5,a,b),(.5,c,d),(-.5,c,d)]
        pos = [(x+j,z+k,depth+r) for u,v,r in pts for j,k in (rotate(u*w,v*h,rotation),)]
        p.face(p.points(pos),'print',False,
               (tile,[(.5+u*.985,1-(i+.5-v*span)/count) for u,v,_ in pts]))


def counter(panel, name, source, x, z, d, w, h, divisors, *, inverse=(), separation=0, group='flight'):
    for i, div in enumerate(divisors):
        dx = (i-(len(divisors)-1)/2)*w
        if separation:
            dx += separation*(-.5 if i<len(divisors)/2 else .5)
        tile = shared(panel.tiles,('digit',i in inverse),digit_sheet,i in inverse)
        p = panel.part(f'Dial_{name}_{i}',(x+dx,z,d))
        sleeve(p,tile,x+dx,z,w*.995,h,d,source,11,divisor=div,modulus=10,bow=.17,group=group)


def flag(panel, name, source, x, z, d, w, h, words, colors, rotation=0,group='flight'):
    tile = shared(panel.tiles, ('flag',tuple(words),tuple(colors),w,h),flag_sheet,
                  words,colors,w,h)
    p = panel.part('Dial_'+name,(x,z,d))
    sleeve(p,tile,x,z,w,h,d,source,len(words),rotation=rotation,group=group)


def planar(p, x, z, d, vertices, mat='white', direction=0, thickness=0):
    pts = [(x+u,z+v) for a,b in vertices for u,v in (rotate(a,b,direction),)]
    if thickness:
        p.solid(pts,d,d+thickness,mat)
    else:
        p.face(p.points((u,v,d) for u,v in pts),mat)


def hub(p, x, z, d, radius, height, n=10, *, crowned=False):
    if crowned:
        # On a through-spindle the hands lie wholly below the shoulder.
        # Keep its entire ten-sector bearing and form just the last .30 mm
        # as a shallow spun cap. The central peak retains the stack height.
        rise=.30
        assert height > rise and n==10
        start=len(p.faces)
        rim=p.wheel(x,z,[(radius*.82,d),(radius,d+height-rise)],'rim',n,False)
        peak,=p.points([(x,z,d+height)])
        def radial(u,v):
            length=sqrt(u*u+v*v)
            return [(u*cos(tau*i/n)/length,-v/length,u*sin(tau*i/n)/length)
                    for i in range(n)]
        flank=radial(height-rise,-.18*radius)
        top=radial(2*radius*rise,radius*radius-rise*rise)
        for i in range(n):
            a,b=flank[i-1],flank[i]
            p.smooth[start+i]=True
            p.corner_normals[start+i]=(a,b,b,a)
            p.corner_normals[len(p.faces)]=(top[i-1],top[i],(0,-1,0))
            p.face([rim[i-1],rim[i],peak],'rim',True)
        return
    cap = p.wheel(x,z,[(radius*.82,d),(radius,height+d-.3),(radius*.78,d+height)],
                  'rim',n,False)
    p.face(cap,'knob')


def glazing(p, x, z, r, d, n, rise=.6):
    # A circular rolled retaining edge seats a very shallow crowned crystal.
    base = p.points((x+r*cos(i*tau/n), z+r*sin(i*tau/n), d) for i in range(n))
    apex, = p.points([(x,z,d+rise)])
    for i in range(n):
        p.face([base[i-1],base[i],apex],'crystal',True)


def flagged_rim(panel, p, x, z, profile, name, source, az, d, width, height, color):
    """Machined radial slot for a captive OFF flag behind the retaining lip.

    Split both sloping and cylindrical walls at the guide. Stow the shutter
    wholly under a black keeper, away from moving artwork and scale strokes.
    """
    wall = profile[0][0]
    at = wall-1.48
    n = 32
    track = d-.24,d+.24
    for (r0,f0),(r1,f1) in zip(profile,profile[1:]):
        for i in range(n):
            a,b = i*360/n,(i+1)*360/n
            pieces = [(r0,f0,r1,f1)]
            if min(f0,f1)<d<max(f0,f1) and abs(((a+b)/2-az+180)%360-180)<20:
                lo,hi = track if f0<f1 else track[::-1]
                pieces = [(r0,f0,r0+(lo-f0)*(r1-r0)/(f1-f0),lo),
                          (r0+(hi-f0)*(r1-r0)/(f1-f0),hi,r1,f1)]
            for r,u,s,v in pieces:
                p.face(p.points((x+j,z+k,f) for phase,radius,f in
                    ((b,r,u),(a,r,u),(a,s,v),(b,s,v))
                    for j,k in (radial(phase,radius),)),'knob',True)
    u,v = radial(az,at)
    # A folded lip bridges the guide immediately in front of the shutter.
    p.block(x+u,z+v,width+2.3,height+1.9,d+.29,d+.58,'knob',.54,.18,az)
    tile = shared(panel.tiles,('off',width,height,color),flag_sheet,
                  ('OFF',),((color,BLACK),),width,height)
    flag = panel.part('Dial_'+name,(x+u,z+v,d))
    # Rolled ends of the thin diagonal shutter. The tapered corners keep
    # the full legend and the outer bearing rides under the cover.
    angle=az if cos(radians(az))>0 else az-180
    shape=[(-.5,-.5),(.43,-.5),(.5,-.39),(.5,.02),
           (.382,.5),(-.429,.5),(-.5,.32)]
    pts=flag.points((x+u+du,z+v+dv,d) for s,t in shape
                    for du,dv in [rotate(width*s,height*t,angle)])
    flag.face(pts,'print',uv=(tile,[(.5+s,.5+t) for s,t in shape]))
    driven(flag,shift=(source,-(height+2.9),az-90))


def rolled_retainer(p,x,z,n,section,bevel):
    """Continuous outside roll with a crisp inside edge (owner 02, Binder).

    Preserve the full bearing diameter, glass seating cone, height and
    angular phase of the inscribed dial. The small radius on the crown
    uses one sloped strip in place of a separate flat and bevel.
    """
    (r,floor),_,_,(edge,top),(opening,face) = section
    radial = [(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
    rings = [p.points((x+radius*u,z+radius*v,d) for u,v in radial) for radius,d in
             ((r,floor),(r-.04,top-.55*bevel),(edge,top),(opening,face))]
    def normal(a,b):
        length = sqrt(a*a+b*b)
        return [(u*a/length,-b/length,v*a/length) for u,v in radial]
    root = normal(1,.03)
    shoulder = normal(.8,.60)
    crown = normal(.01,1.)
    seat = normal(face-top,edge-opening)
    for k,(lower,upper) in enumerate(((root,shoulder),(shoulder,crown),(seat,seat))):
        start = len(p.faces)
        p.bridge(rings[k],rings[k+1],'knob',True)
        for i in range(n):
            p.corner_normals[start+i] = (lower[i-1],lower[i],upper[i],upper[i-1])


def ferrule(part, x, z, r, d, pull, *, installed=False):
    """Keep the turned outer wall, a flat seat and a full depth bore."""
    crown = d+1.45
    if not installed or pull:
        rim = part.wheel(x,z,[(r,d-.1),(r-.42,crown)],'rim',16,False)
    # Pulling the cage wheel exposes its inner sleeve. The fixed wheels
    # shroud the bore, where twelve flats give the same minimum clearance.
    n = 16 if pull else 12
    radius = .868*r*cos(pi/16)/cos(pi/n)
    phase = 0 if pull else .5
    angles = [tau*(i+phase)/n for i in range(n)]
    bore,foot = (part.points((x+radius*cos(a),z+radius*sin(a),depth)
                            for a in angles) for depth in (crown,d-.04))
    if installed and not pull:
        # Register the two outside courses to the unchanged 12-sided
        # bearing. The bevel and the complete inner wall share a true
        # edge, with separate normals at the shoulder.
        assert r-.42-radius>.14
        base,rim=(part.points((x+u*cos(a),z+u*sin(a),v) for a in angles)
                  for u,v in ((r,d-.1),(r-.42,crown)))
        start=len(part.faces)
        part.bridge(base,rim,'rim',True)
        scale=1/sqrt(1+(.42/1.55)**2)
        normals=[(cos(a)*scale,-.42/1.55*scale,sin(a)*scale) for a in angles]
        for i in range(n):
            u,v=normals[i-1],normals[i]
            part.corner_normals[start+i]=(u,v,v,u)
    if pull or installed:
        part.bridge(rim,bore,'rim')
    else:
        # Join four outside spans to three inside spans per quadrant.
        for k in range(4):
            a,b,c,e,f = (rim[(4*k+j)%16] for j in range(5))
            u,v,w,t = (bore[3*k+j] for j in (-1,0,1,2))
            for face in ((a,v,u),(a,b,v),(b,w,v),(b,c,w),(c,e,w),(e,t,w),(e,f,t)):
                part.face(list(face),'rim')
    part.bridge(bore,foot,'rim',True)


class Instrument:
    def __init__(self, panel, kind, x, z, side, primary, size, od):
        self.panel, self.kind, self.x, self.z = panel, kind, x, z
        self.suffix = kind+side
        self.side = 'left' if side in ('_L','-1') else 'right'
        self.body = panel.part('Gauge_'+self.suffix,(x,z,0))
        p = self.body
        spec = ATI['three_inch_primary_3ati' if primary else 'two_inch_secondary_2ati']
        self.w = w = size*spec['bezel_outer_width_mm']
        self.lip = lip = size*spec['bezel_protrusion_mm']
        self.face = face = lip+.06
        self.top = top = face + spec['glass_recess_depth_mm']*size
        self.group = 'engine' if od and kind!='Trim' else 'flight'
        self.body.extras['ocs_light_group'] = self.group
        if self.group=='engine':
            # The stamped scale lies on the case's internal shoulder. At the
            # steep viewing angle down to the lower pressure pair the front
            # retainer needs a wide flare to expose the colored outer limits.
            self.face = face = lip+1.28
        self.n = n = 24 if od and od<50 else 32
        if od:
            r = od/2
            floor = 0
            # The clamp cases use individual rolled profiles. Keep the
            # face and spindle depths on their original local planes.
            opening, width, rise, _ = PROFILES[kind]
            self.top = top = face+rise
            assert opening < r-width
        else:
            r = size*spec['panel_cutout_diameter_mm']/2
            opening = r-3.4
            floor = lip-.1
            well = None
            if kind in ('Attitude','Standby'):
                # Keep at least 0.20 mm of running clearance to the flats,
                # not just the vertices of the 32-sided stationary bearing.
                self.aperture = opening*.708/cos(pi/n)+.215
                well = (self.aperture,n)
            p.block(x,z,w,w,0,lip,'grip',w*.064,1.15,mounted=True,aperture=well)
            inset = spec['mounting_bolt_circle_diameter_mm']*size/sqrt(8)
            skip = {'HSI':(-1,1),'Altimeter':(-1,1),'Airspeed':(1,),
                    'Clock':(-1,1),'Standby':(1,),'Attitude':(1,),'Accel':(-1,)}
            for a in (-1,1):
                for b in (-1,1):
                    if b==-1 and a in skip.get(kind,()):
                        continue  # The adjuster's mounting collar occupies this corner.
                    if kind=='HSI':
                        # The HSI casting is stepped around the two counters.
                        # Leave full bearing land on its upper chamfers.
                        panel.screw(x+a*36.64,z+b*36.64,lip,2.44)
                    else:
                        panel.screw(x+a*inset,z+b*inset,lip,min(2.65,w*.045))
        self.radius = opening
        if kind=='HSI':
            self.hsi()
            return
        # The chart forms the closed floor. Avoid a duplicate hidden cylinder and
        # unseated face. Its edge and the inner rolled section share a boundary.
        flared = self.group=='engine' or kind=='Accel'
        # At the installed rake an upper tick can be hidden by the
        # annular lip. Preserve the chart, external radius and recess.
        # Taper the *inside* of each rolled retainer to expose all ink
        # centres to both design pupils, including the 72 mm pair.
        crown={'AOA':1.05,'Altimeter':1.29,'Airspeed':2.15,'VSI':1.91}
        if od:
            crown[kind] = width
        edge = r-crown.get(kind,1.18 if flared else 2.35)
        bevel = .48 if flared else .82
        if kind in crown:
            bevel=min(bevel,.43*crown[kind])
        profile = [(r,floor),(r,top-bevel),(r-bevel,top),(edge,top),(opening,face)]
        if kind in ('Attitude','Standby'):
            standby = kind=='Standby'
            sig = signal(('standby_' if standby else '')+'attitude_off',0,1,0)
            flagged_rim(panel,p,x,z,profile,kind+'Power',sig,303 if standby else 240,
                        face+3.31,7.8 if standby else 10,3.3 if standby else 4.2,RED)
        else:
            rolled_retainer(p,x,z,n,profile,bevel)
        chart = shared(panel.tiles, ('dial',kind),dial,kind,primary)
        if kind in ('Attitude','Standby'):
            # A printed annulus. The ball is seated inside the open barrel.
            inner = self.aperture
            coords = [(r*cos(tau*i/n),r*sin(tau*i/n))
                      for r in (opening,inner) for i in range(n)]
            ids = p.points((x+u,z+v,face) for u,v in coords)
            uv = [(.5+u/(2*opening),.5+v/(2*opening)) for u,v in coords]
            for i in range(n):
                k = (i+1)%n
                quad = (i,k,k+n,i+n)
                p.face([ids[j] for j in quad],'print',uv=(chart,[uv[j] for j in quad]))
        else:
            p.graphic(chart,x,z,opening*2,opening*2,face,n)
        # Seat each crystal on the inner cone. The shallow clamped
        # instruments have less glass crown than the deep primary cases.
        recess, sag = (.31, .17) if od else (.83, .6)
        glazing(p,x,z,edge-(edge-opening)*recess/(top-face),top-recess,n,sag)
        if kind in ('Attitude','Standby'):
            self.attitude()
        else:
            self.hands()

    def piece(self, code, x, z, d):
        return self.panel.part(f'Dial_{self.suffix}_{code}',(x,z,d))

    def blade(self, number, drive, d, length, width, color='white', *,
              shape='spear', label=None, origin=None, thickness=.29):
        x,z = origin or (self.x,self.z)
        p = self.panel.part(f'Needle_{self.suffix}_{number}',(x,z,d))
        a = driven(p,rotation=[drive],group=self.group)
        r = width
        if label:
            # Stagger the lettered shanks. A fork through the R pointer
            # leaves the L legend and its long tip visible even in register.
            if label=='L':
                pts = [(-.52,-.08),(.52,-.08),(.52,.43),(1.32,.48),
                       (1.32,.67),(.65,.88),(0,1),(-.65,.88),(-1.32,.67),
                       (-1.32,.48),(-.52,.43)]
                ypos = .565
            else:
                # One stamped pointer with a true opening, avoiding both
                # the lap at each shoulder and duplicate walls at the tip.
                outline = [(-1.3,.08),(1.3,.08),(1.44,.41),(1.44,.70),(0,.866),
                           (-1.44,.70),(-1.44,.41),(-1.11,.41),(1.11,.41),
                           (1.11,.70),(-1.11,.70)]
                patch = [(0,1,8),(0,8,7),(0,7,6),(1,2,8),(2,3,9,8),(3,4,9),
                         (9,4,10),(10,4,5),(6,7,10,5)]
                coords = [rotate(u*r,v*length,a) for u,v in outline]
                back,front = (p.points((x+j,z+k,h) for j,k in coords) for h in (d,d+thickness))
                p.bridge(back[:7],front[:7],color)
                p.bridge(back[7:][::-1],front[7:][::-1],color)
                for face in patch:
                    p.face([front[t] for t in face],color)
                    p.face([back[t] for t in face[::-1]],color)
                pts = None
                ypos = .286
        elif shape == 'slim':
            pts = [(-.45,-.22),(.45,-.22),(.36,.89),(0,1),(-.36,.89)]
        elif shape == 'pointer':
            pts = [(-.37,-.18),(.37,-.18),(.37,.22),(1.32,.24),(.55,.87),
                   (0,1),(-.55,.87),(-1.32,.24),(-.37,.22)]
        elif shape == 'index':
            pts = [(-.61,-.16),(.61,-.16),(.61,.63),(1.6,.63),(0,1),(-1.6,.63),(-.61,.63)]
        elif shape == 'needle':
            pts = [(-.34,-.11),(.34,-.11),(.34,.6),(1.3,.69),(1.3,.9),
                   (0,1),(-1.3,.9),(-1.3,.69),(-.34,.6)]
        else:
            pts = [(-1.1,-.08),(1.1,-.08),(1.1,.51),(.68,.8),(0,1),(-.68,.8),(-1.1,.51)]
        if pts:
            planar(p,x,z,d,[(r*u,length*v) for u,v in pts],color,a,thickness)
        if label:
            u,v = radial(a,length*ypos)
            # The original front/rear engravings both occupy 20 x 22
            # texels. Scale only the printed insert with its stamped hand.
            art = 24.715 if self.panel.root.name.startswith('F2_RearMainPanel') else 24.45
            tile = self.panel.label_tile(label,art*.064*2.1,art*.925*.164,2.55,DIAL,INK)
            assert (tile.w,tile.h)==(20,22)
            p.graphic(tile,x+u,z+v,width*2.1,length*.164,d+thickness+.032,angle=a)
        return p


    def hands(self):
        kind = self.kind
        x,z,f,r = self.x,self.z,self.face,self.radius
        panel = self.panel
        chart = SCALES.get(kind)
        d = f+.30
        span = .925*r
        wide = r*.064
        cap = r*.123
        height = 2.22

        def pointer(i, key, rest, offset=0., **kw):
            s = scaled(key,chart,rest)
            self.blade(i,(s,chart),d+i*.57+offset,span,wide,**kw)

        if kind=='RPM':
            pointer(0,'rpm_'+self.side+'_pct',91.6 if self.side=='left' else 92.1,
                    shape='pointer',offset=.6)
            ox,oz = x-.334*r,z+.40*r
            self.blade('units',linear(scaled('rpm_'+self.side+'_pct',chart,
                                              91.6 if self.side=='left' else 92.1),36),
                       d-.11,r*.177,r*.034,origin=(ox,oz),thickness=.17)
            # The small register stays behind the swept main spindle.
            hub(self.body,ox,oz,f,.77,.59,8)
            cap = r*.14
        elif kind=='EGT':
            pointer(0,'egt_'+self.side+'_c',585 if self.side=='left' else 591)
            cap = r*.14
        elif kind=='Nozzle':
            pointer(0,'nozzle_'+self.side+'_pct',28 if self.side=='left' else 30,
                    shape='pointer')
            cap = r*.167
        elif kind=='Hydraulic':
            key = 'utility_psi' if self.side=='left' else 'flight_psi'
            self.blade(0,(scaled(key,chart,2920 if self.side=='left' else 3040),chart),
                       d,span,wide*1.05,shape='index')
            cap = 2.25
        elif kind in ('FuelFlow','Oil','FuelQty'):
            key, a, b = {'Oil':('oil_{}_psi',39,32),
                         'FuelQty':('fuel_{}_lb',1640,1820),
                         'FuelFlow':('flow_{}_pph',1520,1700)}[kind]
            for i, (side, value) in enumerate((('left',a),('right',b))):
                pointer(i,key.format(side),value,label=side[0].upper())
            cap = 2.78
        elif kind=='Cabin':
            pointer(0,'cabin_ft',7500)
        elif kind=='Trim':
            pointer(0,'pitch_trim',6.8,shape='pointer')
        elif kind=='VSI':
            pointer(0,'vertical_fpm',320)
        elif kind=='AOA':
            pointer(0,'alpha_units',10.5,shape='pointer')
            flag(panel,'AlphaPower',signal('alpha_off',0,1,0),x-.49*r,z+.15*r,
                 f+1.45,10.8,4.4,('','OFF'),((DIAL,INK),(INK,BLACK)),47)
        elif kind=='Clock':
            s = signal('clock_seconds',0,86400,36522)
            self.blade(0,linear(s,.1),d,span*.91,wide*.8,shape='pointer')
            self.blade(1,linear(s,1/120),d+.57,span*.66,wide)
            self.blade(2,linear(s,6),d+1.14,span,.79,'ivory',shape='slim')
            for sign,which in ((-1,'set'),(1,'aux')):
                self.adjuster('clock_'+which+'_knob',sign,stops='0.0,0.25,0.5,0.75,1.0')
        elif kind=='Accel':
            pointer(0,'g_load',1,shape='needle')
            pointer(1,'g_max',4.6,shape='needle')
            pointer(2,'g_min',-.53,shape='needle')
            cx,cz = x-24.2,z-24.2
            self.body.wheel(cx,cz,[(5.15,f-.09),(5.15,f+5),(4.7,f+5.42),
                                  (4.23,f+5.42),(4.23,f+1)],'rim',16,False)
            pb = panel.button('accelerometer_reset',(cx,cz,f+2),2)
            pb.wheel(cx,cz,[(4.05,f+2.17),(4.05,f+7),(3.84,f+7.26)],'knob',16,True)
            panel.label(pb,'PUSH|TO SET',cx,cz,6.24,4.12,f+7.33,1.12)
        elif kind=='Altimeter':
            s = scaled('altitude_ft',chart,12540)
            # AAU-34/A. Only the first three digits tumble. The last two zeros
            # and the decimal in the Kollsman window are on the fixed mask.
            u = r/50
            cap = 2.43
            counter(panel,'Altitude',s,x-15.9*u,z+1.8*u,f+.18,7.02*u,12.85*u,
                    [10000,1000,100],inverse=(2,))
            counter(panel,'Baro',signal('baro_inhg',28.10,31,29.92),x+11.2*u,z-13*u,
                    f+.18,5.16*u,8.53*u,[10,1,.1,.01],separation=u*2)
            flag(panel,'Pneumatic',signal('pneumatic',0,1,0),x-17.5*u,z+15.6*u,
                 f+.18,14.8*u,6.2*u,('','PNEU'),((DIAL,INK),(INK,BLACK)))
            self.blade(0,(s,chart),f+.75,span,wide*.81,shape='needle')
            self.adjuster('altimeter_baro_knob',-1)
            self.altimeter_selector()
        elif kind=='Airspeed':
            self.airspeed()
            # The white counterweight closes over this bearing. Finish
            # the fixed spindle exactly against the back of the hand
            # instead of protruding through its cap.
            height = .90
            cap = 2.6
        else:
            raise ValueError(kind)
        if kind in PROFILES:
            # Through-spindle seated on its printed floor. Leave the
            # shoulder above the highest blade, including the RPM hand.
            height = PROFILES[kind][3]+.02
            highest = 1.19 if kind=='RPM' else 1.16 if kind in ('Oil','FuelFlow','FuelQty') else .59
            assert height-.30 > highest and height+.15 < self.top-f-.31
            hub(self.body,x,z,f,cap,height,crowned=True)
        else:
            hub(self.body,x,z,f+.02,cap,height,crowned=panel.installed and kind!='Airspeed')

    def altimeter_selector(self):
        x,z,d = self.x+35.2,self.z-31.75,self.lip
        p = self.body
        p.wheel(x,z,[(4.4,d-.05),(4.4,d+1.5)],'oxide',6,caps='front')
        p.wheel(x,z,[(3.42,d+1.5),(3.42,d+3.7),(2.54,d+3.7)],'knob',12,False)
        toggle = self.panel.control('altimeter_mode_sw',(x,z,d+3.7),'toggle_3pos',
                                    'bat_toggle_snap',axis='x',span=34,stops='0.0,0.5,1.0')
        toggle.extras.update(ocs_spring_rest=.5,ocs_throw_labels='PNEU,NEUTRAL,ELECT')
        toggle.wheel(x,z,[(1.69,d+2),(1.58,d+10),(2.2,d+14),(1.7,d+15)],'oxide',10)
        # Raised legend lands keep both markings clear of the adjacent
        # rolled rim. The upper one also clears the six flats of the nut.
        p.block(x+4.1,z+10.84,3.14,13.84,d,d+4.41,'grip',.3,.16,mounted=True)
        self.panel.label(p,'P|N|E|U',x+4.1,z+10.84,2.8,13.3,d+4.48,2.15)
        u,v = self.x+22.8,self.z-39.1
        p.block(u,v,11.55,3.25,d,d+2.85,'grip',.44,.18,mounted=True)
        self.panel.label(p,'ELECT',u,v,11.1,2.86,d+2.92,2.2)

    def airspeed(self):
        panel = self.panel
        x,z,f,r = self.x,self.z,self.face,self.radius
        knots = SCALES['Airspeed']
        ias = scaled('airspeed_kt',knots,315)
        mach = signal('mach',.5,2.2,.62)
        disk = self.piece('Mach',x,z,f+.29)
        a = driven(disk,rotation=[(ias,knots),linear(mach,-180)])
        disk.graphic(shared(panel.tiles,'Mach',mach_card),x,z,1.22*r,1.22*r,f+.29,32,a)
        mask = self.piece('Window',x,z,f+.57)
        a = driven(mask,rotation=[(ias,knots)])
        t = shared(panel.tiles,'MachMask',mach_mask)
        # Cut out a 40 degree inspection window in the moving mask.
        path = [radial(-20-i*10,30.5) for i in range(33)]
        path += [radial(i,14.25) for i in (20,10,0,-10,-20)]
        points = [(x+u*r/50,z+v*r/50,f+.57) for j,k in path for u,v in (rotate(j,k,a),)]
        mask.face(mask.points(points),'print',False,(t,[(.5+j/61,.5+k/61) for j,k in path]))
        # AVU-8. The narrow dark index over the Mach scale physically
        # joins the two pointed blades. A bright crown rises above the
        # cream hub, entirely clear of the adjacent disc and two bugs.
        hand=panel.part(f'Needle_{self.suffix}_0',(x,z,f+.92))
        assert abs(driven(hand,rotation=[(ias,knots)])-a)<1e-9
        previous=None
        for length,half,height,mat in (
                (-.145,1.34,.29,'ivory'),(-.077,1.48,.29,'ivory'),
                (-.052,1.55,.345,'white'),(.052,1.55,.345,'white'),
                (.077,1.47,.29,'white'),(.218,1.41,.29,'ivory'),
                (.315,.193,.29,'ivory'),(.616,.193,.29,'flat'),
                (.693,1.39,.29,'white'),(.816,1.3,.29,'white'),
                (.903,.39,.29,'white'),(.956,.32,.29,'white')):
            loop=hand.points((x+u,z+v,f+.92+h) for w,h in
                         ((-half,0),(half,0),(half,height),(-half,height))
                         for u,v in [rotate(w,length*r,a)])
            if previous is None:
                hand.face(loop,mat)
            else:
                hand.bridge(loop,previous,mat)
            previous=loop
        hand.face(loop[::-1],'white')
        for name,key,value,lo,hi,color in [('Max','max_speed_kt',710,.601,.705,'red'),
                                           ('Bug','set_speed_kt',150,.856,.969,'ivory')]:
            p = self.piece(name,x,z,f+1.47)
            b = driven(p,rotation=[(scaled(key,knots,value),knots)])
            planar(p,x,z,f+1.47,[(-2.25,r*lo),(2.25,r*lo),(0,r*hi)],color,b,.24)
        self.adjuster('airspeed_index_knob',1,'SET|INDEX',2)

    def adjuster(self, cid, sign, label=None, rows=1, color='knob', stops=None):
        primary = self.w>80
        delta = 33.1 if primary else 24.25
        x,z = self.x+sign*delta,self.z-delta
        r,d = (5.95 if primary else 4.83),self.lip
        ferrule(self.body,x,z,r,d,cid=='stby_adi_cage_knob',installed=self.panel.installed)
        if cid=='stby_adi_cage_knob':
            label,rows = 'PULL|TO CAGE',2
            self.body.wheel(x,z,[(.58*r,d+1.1),(.58*r,d+4.26)],'steel',12,caps='front')
        p = self.panel.knob(cid,x,z,d+1.55,r,12,color,
                            mark=False,stops=stops,sleeve=True)
        p.extras['ocs_light_group'] = self.group
        # Operating-wheel travel is calibrated to the numeric indication in
        # the packet. A data-driven reading can be supplied independently.
        dials = {'altimeter_baro_knob':('baro_inhg',28.1,31,29.92),
                 'hsi_hdg_knob':('selected_heading_deg',0,360,262),
                 'hsi_crs_knob':('course_deg',0,360,247),
                 'airspeed_index_knob':('set_speed_kt',80,850,150),
                 'adi_pitch_trim_knob':('horizon_trim_deg',-4,4,0),
                 'stby_adi_cage_knob':('standby_aircraft_mm',-1.9,1.9,0)}
        if cid in dials:
            value,low,high,datum = dials[cid]
            rest = (datum-low)/(high-low)
            p.extras.update(ocs_input=value,ocs_rest=rest,ocs_shape_rest=rest)
        if label:
            def badge():
                t = Scale(12,12,8,(23,23,25))
                for i,word in enumerate(label.split('|')):
                    t.lettering(word,0,(rows/2-i-.5)*2.41,
                                min(2.28,8.9/len(word)) if rows>1 else 2.52,.79)
                t.ink()
                return t
            t = shared(self.panel.tiles,('badge',label),badge)
            from .rotary_hardware import lettering
            lettering(p,t,r)
        return p


    def attitude(self):
        x,z,f,r,panel = self.x,self.z,self.face,self.radius,self.panel
        standby = self.kind=='Standby'
        prefix = 'standby_' if standby else ''
        pitch = signal(prefix+'pitch_deg',-78 if standby else -180,92 if standby else 180,2)
        bank = signal(prefix+'bank_deg',-180,180,0)
        s = r*.708
        # A spherical segment, with the polar band rolled around a continuous
        # latitude chart. Both rims sit behind the annular cutout, remaining
        # clear of the mounting plate and the fixed aeroplane at all bank angles.
        sag = 5.2 if standby else 6.3
        apex = f+2.11
        radius = (s*s+sag*sag)/(2*sag)
        assert apex-sag>.63
        t = shared(panel.tiles,'standby globe' if standby else 'pitch globe',ball_chart,standby)
        ball = self.piece('Ball',x,z,f+.24)
        trim = None if standby else signal('horizon_trim_deg',-4,4,0)
        driven(ball,rotation=[linear(bank,-1)],scroll=(pitch,-t.pp/SIZE,0,0),trim=trim)
        n = 32
        previous = None
        for ring in (1., .82, .57, .30, 0.):
            vecs = [(ring*cos(i*tau/n),ring*sin(i*tau/n))
                    for i in (range(n) if ring else range(1))]
            depth = apex-radius+sqrt(radius**2-(ring*s)**2)
            pos = ball.points((x+u*s,z+v*s,depth) for u,v in vecs)
            phase=7. if standby else 0.
            uv = [(.5+u*(.5+.093*v*v),.5+(35.5*v*(1+.198*u*u)+pitch[1][2]-phase)/t.height)
                  for u,v in vecs]
            if previous:
                for i in range(n):
                    strip = [(prev[i-1],tex[i-1]),(prev[i],tex[i])]
                    strip += [(pos[i],uv[i]),(pos[i-1],uv[i-1])] if ring else [(pos[0],uv[0])]
                    ball.face([v[0] for v in strip],'print',True,(t,[v[1] for v in strip]))
            previous = True
            prev,tex = pos,uv
        pointer = self.piece('Bank',x,z,f+2.35)
        driven(pointer,rotation=[linear(bank,-1)])
        planar(pointer,x,z,f+2.35,[(-.061*r,-.571*r),(0,-.712*r),(.061*r,-.571*r)],
               'ivory',thickness=.16)
        # Fig 1-57, items 5 and 26. In the main instrument the horizon
        # scrolls relative to a fixed miniature. In the standby, turning
        # the inner shaft moves the miniature itself along two short rails.
        aircraft = self.piece('Aircraft',x,z,f+2.73) if standby else self.body
        if standby:
            driven(aircraft,shift=(signal('standby_aircraft_mm',-1.9,1.9,0),1.,-90))
        # One continuous bent strip from rail to rail. The light insert and
        # dark border share a seam with no overlapping faces or free ends.
        bead=.033 if standby else .017
        mid = [(.866*bead,0),(.10,-.061 if standby else -.093),
               (.2,0),(.48 if standby else .417,0),(.69,0),(.82,-.156),(.85,-.156)]
        mid = [(-u,v) for u,v in reversed(mid)]+mid
        rows = []
        for u,v in mid:
            def strip(off,d):
                return x+u*r,z+(v+off)*r,f+d
            centre=abs(u)<bead
            edge=max(.0355,bead*1.38) if centre else .0355
            slot=.5*bead if centre else .019
            crest=3.036 if centre else 3.1
            rows.append(aircraft.points([strip(w,h) for w,h in
                ((-edge,2.73),(-edge,2.997),(-slot,crest),(slot,crest),(edge,2.997),(edge,2.73))]))
        aircraft.face(rows[0],'flat')
        for (a,b),((u,_),(v,_)) in zip(zip(rows,rows[1:]),zip(mid,mid[1:])):
            insert = max(abs(u),abs(v))<=.48
            centre=u<0<v
            if centre:
                lo,hi,peak=aircraft.points([(x,z-bead*r,f+3.036),(x,z+bead*r,f+3.036),(x,z,f+3.1)])
                ring=[a[2],lo,b[2],b[3],hi,a[3]]
                for i,k in enumerate(ring):
                    aircraft.face([ring[i-1],k,peak],'miniature',True)
            for j in range(6):
                if centre and j==3:
                    continue
                material = 'miniature' if j==3 and insert else 'flat' if insert else 'rim'
                strip=[a[j-1],b[j-1],b[j],a[j]]
                if centre and j==2:
                    strip.insert(3,lo)
                if centre and j==4:
                    strip.insert(1,hi)
                aircraft.face(strip,material)
        aircraft.face(rows[-1][::-1],'flat')
        for side in (-1,1):
            u,v = x+side*.831*r,z-.156*r
            dy = 3.12 if standby else 1.25
            # Face of the guide is 0.04 mm behind the slider's bearing.
            planar(self.body,u,v,f,[(-.61,-dy),(.61,-dy),(.61,dy),(-.61,dy)],
                   'knob',thickness=2.69 if standby else 2.73)
        self.adjuster('stby_adi_cage_knob' if standby else 'adi_pitch_trim_knob',
                      1, color='oxide')

    def hsi(self):
        panel,x,z,f,top,p = self.panel,self.x,self.z,self.face,self.top,self.body
        # Retain the upper corners supporting the two counter apertures.
        # Mill a separate 3-flat relief around each projecting lower
        # adjuster sleeve, clear of HDG/CRS even beneath the housing lip.
        def flange(c,depth):
            w=38.5-c
            a=w-7.44+c*.6
            b,d=26.46-c,30.41-.42*c
            outline=((-b,-w),(b,-w),(b,-d),(d,-b),(w,-b),(w,a),
                     (a,w),(-a,w),(-w,a),(-w,-b),(-d,-b),(-b,-d))
            return p.points((x+u,z+v,depth) for u,v in outline)
        lower=flange(0,f-.1)
        edge=flange(0,f+.68)
        lid=flange(.32,f+1.)
        p.bridge(lower,edge,'rim')
        p.bridge(edge,lid,'rim')
        p.face(lid,'rim')
        z -= 2
        d = f+1.27
        profile = [(31.4,f+.95),(31.4,top-.7),(30.8,top),(29.6,top),(29.1,d-.03)]
        flagged_rim(panel,p,x,z,profile,'HSI_off',signal('hsi_off',0,1,0),67,f+3.93,10.2,4,RED)
        heading = signal('heading_deg',0,360,244)
        selected = signal('selected_heading_deg',0,360,262)
        course = signal('course_deg',0,360,247)
        bearing = signal('bearing_deg',0,360,215)
        miles = signal('distance_nm',0,999,34)
        dev = signal('course_deviation',-1,1,.18)
        for i,(title,knob,reading) in enumerate((('MILES','HDG',miles),('COURSE','CRS',course))):
            sign = i*2-1
            cx,cz = x+sign*25.28,z+33.22
            p.block(cx,cz,17.56,8.83,f+1,f+1.47,'shadow',.54,.13,mounted=True)
            panel.label(p,title,x+sign*27.21,z+27.05,16.12,3.33,f+1.07,2.61,DIAL)
            counter(panel,title,reading,cx,cz,f+1.53,5.32,7.89,[100,10,1])
            if i==0:
                self.range_warning(cx,cz)
            self.adjuster('hsi_'+knob.lower()+'_knob',sign,knob)
        card = self.piece('Compass',x,z,d)
        a = driven(card,rotation=[linear(heading,-1)])
        card.graphic(shared(panel.tiles,'rose',dial,'HSI',True),x,z,57.44,57.44,d,32,a)
        # Fixed case indices and aircraft miniature float above the mechanisms.
        for A in range(0,360,45):
            planar(p,x,z,f+5.06,[(-.38,27.9),(.38,27.9),(.38,30.55),(-.38,30.55)],
                   'white',A)
        side = [(.43,-6.6),(.43,-5.57),(2,-5.57),(2,-4.98),(.43,-4.98),(.43,-.12),
                (5,-.12),(5,.72),(.43,.72),(.43,5)]
        planar(p,x,z,f+4.56,side+[(-j,k) for j,k in reversed(side)],'white',thickness=.21)
        relative = linear(heading,-1)
        # Solid pointers remain at different heights even when aligned.
        arrow = self.piece('Bearing',x,z,d+.34)
        a = driven(arrow,rotation=[linear(bearing),relative])
        for sign in (-1,1):
            reach = 23.41 if sign==1 else 26.8
            planar(arrow,x,z,d+.34,[(-.53,18.7),(.53,18.7),(.53,reach),(-.53,reach)],
                   'ivory',a if sign==1 else a+180,.16)
        planar(arrow,x,z,d+.32,[(-2.84,23.4),(2.84,23.4),(0,28.43)],'flat',a)
        planar(arrow,x,z,d+.34,[(-1.88,24.1),(1.88,24.1),(0,27.62)],'ivory',a,.16)
        fixed = self.piece('Course',x,z,f+2.05)
        course_turn = [linear(course),relative]
        a = driven(fixed,rotation=course_turn)
        for j in (-1,1):
            quad = [(-.75,9.2),(.75,9.2),(.75,21.7),(-.75,21.7)]
            if j==1:
                quad = quad[:2]+[(.75,19),(2.22,19),(0,23.7),(-2.22,19),(-.75,19)]
            planar(fixed,x,z,f+2.05,quad,'white',a if j==1 else a+180,.21)
        for i in (-2,-1,1,2):
            poly = [(i*6.8+.98*cos(j*tau/8),.98*sin(j*tau/8)) for j in range(8)]
            planar(fixed,x,z,f+2.05,poly,'white',a)
        bar = self.piece('CDI',x,z,f+2.62)
        driven(bar,rotation=course_turn,shift=(dev,13.6,a))
        x0 = dev[1][2]*13.6
        planar(bar,x,z,f+2.62,[(x0-.75,-8.4),(x0+.75,-8.4),(x0+.75,8.4),(x0-.75,8.4)],
               'white',a,.21)
        bug = self.piece('Heading',x,z,f+3.09)
        b = driven(bug,rotation=[linear(selected),relative])
        for sign in (-1,1):
            planar(bug,x,z,f+3.09,[(sign*.47,25.3),(sign*2.05,26.1),
                                   (sign*2.05,28.1),(sign*.47,28.1)],'amber',b,.2)
        # Fig 1-58 items 6 and 15. Two separate triangular apertures
        # straddle the first dot. The warning / DF sleeve is opposite them.
        tf = signal('to_from',0,2,1)
        tile = shared(panel.tiles,'to_from',direction_windows)
        sign = self.piece('ToFrom',x,z,f+3.51)
        for s in (-1,1):
            shape = ((-2.21,-1.69),(2.21,-1.69),(0,2.09))
            pts = [rotate(6.8+s*u,s*(4.91+v),a) for u,v in shape]
            indices = sign.points((x+u,z+v,f+3.51) for u,v in pts)
            uv = [(.5+s*u/6,.5+s*(3+v)/36) for u,v in shape]
            sign.face(indices,'print',uv=(tile,uv))
        driven(sign,rotation=course_turn,scroll=(tf,tile.h/3/SIZE,0,0))
        display = self.piece('df',x,z,f+3.91)
        words = ('','DF','')
        colors = ((DIAL,INK),(INK,BLACK),(RED,BLACK))
        tile = shared(panel.tiles,'df',flag_sheet,words,colors,5.9,4.3)
        u,v = rotate(-8.6,6.4,a)
        source = signal('hsi_df',0,2,0)
        sleeve(display,tile,x+u,z+v,5.9,4.3,f+3.91,source,3,rotation=a)
        driven(display,rotation=course_turn,scroll=(source,tile.h/3/SIZE,0,0))
        glazing(p,x,z,29.52,top-.65,32,.46)

    def range_warning(self,cx,cz):
        """Sliding warning bar across the miles counter, Fig 1-58 item 18."""
        p,f = self.body,self.face
        for side in (-1,1):
            u = cx+side*8.395
            # Let each guide enter the underside of the fixed hood by
            # 0.12 mm. Its front used to lie on the back of the hood.
            planar(p,u,cz,f+1.47,[(-.25,-2.47),(.25,-2.47),(.25,4.38),(-.25,4.38)],
                   'rim',thickness=.98)
        p.block(cx,cz+5.48,17.35,2.8,f+2.33,f+2.85,'flat',.27,.17)
        tile = shared(self.panel.tiles,'range warning',flag_sheet,
                      ('#',),((RED,INK),),15.58,1.55)
        bar = self.piece('range_flag',cx,cz+5.48,f+1.98)
        bar.graphic(tile,cx,cz+5.48,15.58,1.55,f+1.98)
        driven(bar,shift=(signal('hsi_range_flag',0,1,0),5.48,90))


def direction_windows():
    # Both windows live on a common three-state strip. Each engraved outline
    # remains legible when the opposite window is active or neither is active.
    t = Scale(6,36,9,DIAL)
    for i in range(3):
        for sign in (-1,1):
            z = 12*(1-i)+3*sign
            active = (sign==1 and i==1) or (sign==-1 and i==2)
            if active:
                t.rgb[abs(t.z-z)<2.39] = NEEDLE
            else:
                points = [(-1.86,z-sign*1.36),(1.86,z-sign*1.36),(0,z+sign*1.8)]
                for j,q in enumerate(points):
                    t.line(q,points[j-1],.37)
    t.ink((143,145,142))
    return t


def install(panel, kind, x, z, side='', primary=False, size=1., od=None):
    return Instrument(panel,kind,x,z,side,primary,size,od).body
