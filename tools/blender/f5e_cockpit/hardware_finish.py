"""Shared 2048-pixel maps for F-2 hardware, all generated in memory.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

TILES values are atlas X, Y, SAMPLE width and height, then pixels/mm.
Supply UVs in [0,1] with V increasing up. Each outer rectangle includes
an additional 8 texels of padding on every side. Registration checks
catch an overlap before writing any image. At a turned seam the end
texel samples one whole period past the start. UVs remain float32.
"""
from math import tau

import bpy
import numpy as np

from ocs_mil_std.pbr_bake import heightfield_to_opengl_normal_rgb8, pack_orm_rgb8
from ocs_mil_std.typography import draw_ms33558_text

SIZE = 2048
PAD = 8
NAME = 'F-2 hardware'
TILES = {
    'diamond':  (0,   0, 225,225,10),
    'bronze':   (248, 0, 157,111,8),
    'grip_rib': (424, 0, 225,137,11),
    'lamp':     (672, 0, 225,217,8),
    'shell':    (920, 0, 193,137,8),
    'optic':    (1136,0, 281,281,10),
    'aj5':      (1440,0, 193,193,16),
    'cross':    (1656,0, 169,169,14),
    'tether':   (1440,214,173,72,8),
    'acq':      (1640,214,169,73,16),
    'flute_knob': (1843, 0, 85,126,8),
    'flute_oxide':(1945, 0, 85,126,8),
    'flute_ivory':(1843,145,85,126,8),
    'flute_gray': (1945,145,85,126,8),
    'crown_ivory':(248,159,121,121,7),
    'crown_oxide':(389,159,121,121,7),
    'crown_knob': (530,159,121,121,7),
    'crown_index':(920,159,121,121,7),
    'port_dc':  (0,308,817,499,4.25),
    'star_ac':  (840,308,495,499,4.25),
    'service_bus':(1358,308,673,421,4.2),
    'aft_port': (0,829,975,515,4.35),
    'aft_star': (995,829,975,515,4.35),
    'breaker':  (1012,1368,337,113,7),
    **{f'amp_{i}':(126*i,1368,105,105,10) for i in range(8)},
    'pocket':   (1544,1740,197,269,1.6),
    'pocket_edge':(1763,1740,257,81,1.6),
    'boot_drive':(1763,1843,185,185,32),
    'pin_cap':  (1967,1843,65,99,11.6),
    'windblast':(1358,750,649,57,4.35),
    'socket':    (0,1740,353,193,6.16),
    'ball':      (375,1740,337,207,6.34),
    'mouth':     (735,1740,305,245,7.8),
    'brushed':   (1060,1740,223,157,7.1),
    'shutter':   (1306,1740,129,129,2.94),
    'honeycomb': (1455,1740,63,93,14.0),
    'collar':   (1374,1368,331,63,9),
    'gasket':   (1374,1448,331,63,9),
    'turret':   (1726,1368,289,143,9.4),
    'vermilion':(0,1536,433,181,9),
    'arrow':    (450,1536,433,181,9),
    'inside':   (900,1536,337,176,7),
    'safety':   (1255,1536,568,183,7),
    'mould_black':(1843,1536,85,175,7),
    'mould_gray': (1945,1536,85,175,7),
}


def uv(tile,u,v):
    x,y,w,h,_=TILES[tile]
    return ((x+PAD+.5+(w-1)*u)/SIZE,1-(y+PAD+.5+(h-1)*(1-v))/SIZE)


def band(n,repeat=1,v0=0,v1=1):
    assert n%repeat==0
    count=n//repeat
    for i in range(n):
        a,b=(i%count)/count,(i%count+1)/count
        yield [(a,v0),(b,v0),(b,v1),(a,v1)]


class Paint:
    def __init__(self,key):
        _,_,w,h,px=TILES[key]
        self.w,self.h,self.px=w,h,px
        y,x=np.mgrid[:h,:w].astype('f')
        self.u,self.v=x/(w-1),1-y/(h-1)
        self.x,self.z=(x-(w-1)/2)/px,((h-1)/2-y)/px
        self.color=np.empty((h,w,3),'f')
        self.ao,self.rough,self.metal,self.relief=[
            np.full((h,w),a,'f') for a in (1,.5,0,0)]

    def coat(self,color,rough,metal):
        self.color[:]=color
        self.rough[:]=rough
        self.metal[:]=metal

    def mix(self,mask,color,rough,metal,depth=0):
        a=np.clip(mask,0,1)
        self.color+=(np.asarray(color,'f')-self.color)*a[:,:,None]
        self.rough+=(rough-self.rough)*a
        self.metal+=(metal-self.metal)*a
        self.relief+=a*depth

    def label(self,text,x,z,height,color=(230,228,211),depth=-.08):
        layer=np.zeros_like(self.ao)
        draw_ms33558_text(layer,self.x,self.z,text,x,z,height,
                         self.px,self.w/self.px,self.h/self.px)
        self.mix(np.round(layer*8)/8,color,.57,.04,depth)

    def rgb8(self):
        return (np.clip(np.rint(self.color),0,255).astype('B'),
                pack_orm_rgb8(self.ao,self.rough,self.metal),
                heightfield_to_opengl_normal_rgb8(self.relief,self.px))


def paint(key):
    p=Paint(key)
    u,v,x,z=p.u,p.v,p.x,p.z
    if key=='boot_drive':
        # Four mirrored quarters across the head. At 32 texels/mm
        # this includes the tapered cross, its dark floor, a narrow
        # annular cut and the raised lip of the plated washer.
        a=(u-.07)*(p.w-1)/p.px
        b=(v-.07)*(p.h-1)/p.px
        r=np.hypot(a,b)
        p.coat((104,108,112),.40,.735)
        p.mix((r-3.62)*15,(94,98,101),.44,.71,-.053)
        p.mix((.175-abs(r-3.62))*8,(46,48,48),.52,.47,-.175)
        p.mix((.168-abs(r-4.43))*8,(169,170,168),.37,.72,.073)
        p.mix((r-4.62)*8,(72,74,76),.45,.69,-.061)
        x0=np.maximum(abs(a),abs(b))
        y0=np.minimum(abs(a),abs(b))
        recess=np.minimum(2.77-x0,.766-.12*x0-y0)
        p.mix((recess+.12)*9,(65,67,65),.46,.74,-.136)
        p.mix((recess-.03)*6,(31,32,32),.49,.58,-.267)
        p.ao-=.55*np.clip(recess*6,0,1)
    elif key=='pin_cap':
        # End of a flush, peened steel pin in a blackened stamping.
        r=np.hypot(x,z-1.)
        p.coat((48,52,57),.39,.63)
        p.mix((.197-abs(r-1.04))*8,(29,31,31),.47,.44,-.086)
        p.mix((1.03-r)*11,(139,143,145),.28,.72,.072)
        p.mix((.73-r)*4,(117,120,121),.35,.74,-.041)
        p.mix((.26-r)*7,(73,76,80),.42,.51,-.058)
    elif key=='acq':
        p.coat((29,31,34),.44,.17)
        p.label('ACQ',0,0,2.5,(184,184,169),-.094)
    elif key=='diamond':
        p.coat((29,27,29),.46,.04)
        # Raised diamonds between two sets of crossed cuts. Periodic at
        # both seams so individual latitude rings share one continuous pitch.
        land=np.minimum(abs((u+v)*10%1-.5),abs((u-v)*10%1-.5))
        p.mix((.275-land)*4.4,(11,13,16),.62,.07,-.23)
        p.ao-=np.clip(.3-land,0,.3)
        p.mix((land-.3)*8,(42,39,37),.385,.08,.027)
    elif key=='bronze':
        p.coat((166,122,78),.39,.61)
        p.mix(.38+.19*np.cos(v*tau*18), (184,151,108),.32,.79)
        p.mix(abs(v-.5)*4-1.22,(130,93,64),.52,.54)
    elif key=='grip_rib':
        p.coat((39,41,40),.42,.06)
        grooves=np.clip((.24-abs(14*u%1-.5))*6.4,0,1)
        p.mix(grooves,(19,21,22),.62,.03,-.225)
        p.ao-=grooves*.24
        p.mix(np.clip((abs(v-.5)-.484)*59,0,1),(68,71,74),.37,.21,.03)
    elif key=='lamp':
        p.coat((179,179,173),.41,.27)
        p.mix(.45+.12*np.sin(tau*u*12)*np.sin(tau*v*10),(165,168,166),.45,.26)
        border=abs(v-.5)
        p.mix(np.clip((border-.464)*28,0,1),(143,144,137),.49,.36)
        p.mix((abs(border-.452)<.008),(92,97,98),.54,.35,-.067)
    elif key=='shell':
        p.coat((46,46,43),.45,.08)
        p.mix(np.cos(tau*8*u)*.18+.26,(40,43,43),.52,.09)
    elif key=='optic':
        radius=np.hypot(x,z)
        p.coat((69,67,62),.19,.17)
        p.mix(np.maximum(0,1-(radius/6.2)**2),(185,174,145),.12,.44,.27)
        p.mix(np.clip((radius-5.8)*8,0,1)*(.28+.2*np.cos(radius*3.2)),
              (169,164,152),.21,.55,.032)
        for a in (4.94,6.18,11.92,12.57,13.35):
            p.mix(np.clip((.34-abs(radius-a))*4.53,0,1),(32,32,29),.32,.21,-.097)
        p.mix(np.clip((1.17-radius)*11,0,1),(201,198,170),.14,.6,.084)
    elif key in ('aj5','cross'):
        # Tangent-space detail on the actual shallow pressed crown.
        p.coat((97,99,102),.4,.69)
        r=np.hypot(x,z)
        p.mix(np.clip((r-3.76)*2.65,0,1),(138,137,130),.33,.81,.06)
        p.mix(np.clip((r-4.12)*2.96,0,1),(43,42,39),.55,.56,-.11)
        p.mix(np.clip((r-4.48)*5.5,0,1),(112,114,115),.42,.62,.017)
        if key=='aj5':
            recess=np.maximum(abs(x)-3.69,abs(z)-.7)
        else:
            a,b=np.maximum(abs(x),abs(z)),np.minimum(abs(x),abs(z))
            recess=np.maximum(a-3.36,b-(.91-.127*a))
        edge=np.clip(.5-4.*recess,0,1)
        p.mix(edge,(16,18,17),.57,.39,-.95 if key=='aj5' else -.67)
        p.ao-=.54*edge
    elif key.startswith(('flute_','crown_')):
        from .rotary_hardware import dial_art
        dial_art(p,key)
    elif key=='tether':
        from .f2_regulator import retainer
        retainer(p)
    elif key.startswith('mould_'):
        from .rotary_hardware import grip_finish
        grip_finish(p,key)
    elif key=='pocket':
        # Dark grey back of the console light bay. The old black stripe
        # and raised band duplicated the actual folded lower edge.
        p.coat((66,69,71),.64,.072)
        u,v=p.u,p.v
        side=np.minimum(u,1-u)
        p.ao-=.25*np.exp(-side*22)+.24*v**4
        p.mix(.38*np.exp(-((v-.32)/.28)**2),(79,80,78),.53,.14)
    elif key=='pocket_edge':
        p.coat((91,96,100),.54,.18)
        p.ao-=.25*np.maximum(0,2*p.v-1)**2
    elif key=='windblast':
        # Dull oxide-coloured elastomer, a gathered lip on both sides.
        # Make the moulding periodic in the long direction. The narrow
        # joint has its own surface, distinct from the threaded bushes.
        p.coat((129,46,42),.60,.016)
        edge=np.abs(v-.5)
        seam=.373+.002*np.cos(tau*4*u)
        p.mix((edge-.42)*11,(89,33,34),.68,.015,-.115)
        p.mix(np.exp(-((edge-seam)/.039)**2),(145,54,48),.51,.012,.093)
        p.mix(np.clip((edge-.475)*40,0,1),(54,29,29),.67,.01,-.09)
        p.ao -= .14*np.maximum(0,edge-.41)*11
    elif key in ('socket','ball','mouth','shutter','honeycomb','brushed'):
        from .f2_air import finish_air
        finish_air(p,key)
    elif key in ('collar','gasket','turret'):
        from .switch_hardware import fastener_art
        fastener_art(p,key)
    elif key in ('vermilion','arrow','inside','safety'):
        from .switch_hardware import enamel
        enamel(p,key)
    elif key.startswith('amp_') or key=='breaker':
        from .breaker_bank import cap_finish
        cap_finish(p,key)
    elif key in ('port_dc','star_ac','aft_port','aft_star','service_bus'):
        from .breaker_bank import board_finish
        board_finish(p,key)
    else:
        raise KeyError(key)
    return p.rgb8()


def bake():
    dst=[]
    for color in ((53,55,53),(255,140,5),(128,128,255)):
        image=np.empty((SIZE,SIZE,3),'B')
        image[:]=color
        dst.append(image)
    used=np.zeros((SIZE,SIZE),bool)
    for key,(x,y,w,h,_) in TILES.items():
        rx,ry=x+w+2*PAD,y+h+2*PAD
        assert min(x,y)>=0 and max(rx,ry)<=SIZE and not used[y:ry,x:rx].any(),key
        used[y:ry,x:rx]=True
        for image,layer in zip(dst,paint(key),strict=True):
            image[y:ry,x:rx]=np.pad(layer,((PAD,PAD),(PAD,PAD),(0,0)),mode='edge')
    return dst


def get(scratch=None):
    material=bpy.data.materials.get(NAME)
    if material is None:
        from .tub_canopy_pedals import map_triplet
        material=map_triplet(NAME,scratch,'F2_hardware_',bake())
    return material
