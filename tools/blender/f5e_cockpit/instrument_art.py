"""Clean-room glass scales for tandem F-2 instruments, in local hundredths of a dial.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Visual anchors are USAF TO 1F-5E-1 figs 1-12, 1-14, 1-32, 1-57, 1-58
and 5-1. Numeric limits are those printed on the faces. Intermediate tick
positions are graphic interpolations, not aircraft performance functions.
Angles run clockwise from twelve. Each pointer uses the same knots as its art.
"""
import numpy as np

from ocs_mil_std.typography import MS33558_GLYPHS
from .front_main_panel import Tile, radial, rotate, BLACK, INK

NEEDLE = (244, 242, 227)
DIAL = (23, 24, 28)
RED = (243, 58, 31)
ARC = (19, 171, 101)
GOLD = (245, 195, 55)
FROST = (178, 183, 174)

# Unwrapped clockwise degrees. The EGT dial crosses north between 800 and 900.
SCALES = dict(
    RPM=[(0, 0), (110, 293.7)],
    EGT=[(0, 82), (100, 92), (200, 108), (300, 124), (400, 142), (500, 164),
         (600, 227), (700, 289), (800, 351), (900, 368), (1200, 423)],
    Nozzle=[(0, 52), (100, 308)],
    Hydraulic=[(0, 134), (1000, 180), (2000, 267), (3000, 351), (4000, 433)],
    Oil=[(0, 180), (100, 487)],
    FuelFlow=[(0, 28), (3000, 180), (4000, 231), (7000, 262), (10000, 283), (15000, 332)],
    FuelQty=[(0, 204), (2600, 516)],
    Cabin=[(0, 58), (50000, 302)],
    Accel=[(-5, -225), (10, 112.5)],
    Airspeed=[(80, 25), (100, 41), (150, 89), (200, 139), (260, 171), (300, 190),
              (400, 229), (500, 260), (600, 284), (700, 307), (800, 332), (850, 346)],
    Altimeter=[(0, 0), (80000, 28800)],
    AOA=[(0, 225), (15.8, 90), (30, -45)],
    Trim=[(-1, -186), (10, 0)],
)
VVI = [(0, -90), (1000, -49), (2000, -13), (3000, 6), (4000, 21),
       (6000, 39), (8000, 57), (10000, 80)]
SCALES['VSI'] = [(-v, -180-a) for v, a in VVI[:0:-1]] + VVI


def angle(knots, x):
    for (u, a), (v, b) in zip(knots, knots[1:]):
        if u <= x <= v:
            return a + (x-u)/(v-u)*(b-a)
    raise ValueError((knots, x))


class Scale(Tile):
    """MS33558 strokes. Rotate glyph paths before rasterization for radial cards."""

    def lettering(self, text, x, z, cap, width=.83, stroke=.145, rotation=0, track=.99):
        text = str(text)
        for j, letter in enumerate(text):
            left = (j-(len(text)-1)/2)*track
            for path in MS33558_GLYPHS[letter]:
                pts = [rotate((left+(u-3)/8)*cap*width, (v-4)*cap/8, rotation)
                       for u, v in path]
                for (a, b), (c, d) in zip(pts, pts[1:]):
                    self.line((x+a, z+b), (x+c, z+d), cap*stroke)

    def mark(self, value, inner=40.5, outer=47.3, width=1.15):
        a = angle(self.knots, value)
        self.line(radial(a, inner), radial(a, outer), width)

    def tapered_mark(self, value, inner, outer, start, end):
        """A square-cut graduation, slightly narrower at the inner tip."""
        u,v = radial(angle(self.knots,value),1)
        along, across = u*self.x+v*self.z, abs(v*self.x-u*self.z)
        width = start+(end-start)*(along-inner)/(outer-inner)
        margin = np.minimum(np.minimum(along-inner,outer-along),.5*width-across)
        np.maximum(self.mask,np.clip(.5+margin*self.pp,0,1),out=self.mask)

    def numeral(self, value, label, cap=6, radius=33.4, **kw):
        self.lettering(label, *radial(angle(self.knots, value), radius), cap, **kw)

    def limit(self, v0, v1=None, color=RED, width=3.15):
        if v1 is None:
            self.mark(v0, 39.4, 47.8, width)
        else:
            a, b = [angle(self.knots, v) for v in (v0, v1)]
            self.arc(47.6, min(a,b), max(a,b), width)
        self.ink(color, 0)

    def well(self, x, z, w, h):
        # The polished lower reveal catches a little light through the crystal.
        self.box(x, z-.6, w+1.5, h+1.35, (63, 66, 68))
        self.box(x, z, w+1.4, h+1.15, (11, 12, 14))
        self.box(x, z, w, h, (5, 6, 7))


def engineering(t, kind):
    if kind == 'RPM':
        for val in range(0, 111, 2):
            big = not val%10
            t.mark(val, 39.8 if big else 43.2, 46.5, 1.3 if big else .85)
            if big and val <= 100:
                t.numeral(val, val, 5.77, 30.7 if val==100 else 32.2)
        # Unit dial sits on its own pivot above and left of the principal shaft.
        for i in range(10):
            x, y = radial(i*36, 12.6)
            t.lettering(i, x-16.7, y+20, 3.6)
            (a,b), (c,d) = (radial(i*36, r) for r in (7.2, 9.2))
            t.line((a-16.7, b+20), (c-16.7, d+20), .67)
        t.lettering('PERCENT', 0, -13, 5.1, .89)
        t.lettering('RPM', 0, -21, 6.1, .95)
        t.ink()
        t.limit(80, 103, ARC)
        t.limit(49)
        t.limit(107)

    elif kind == 'EGT':
        for v in range(100, 1201, 10):
            if 500 < v < 800 and v%10 == 0 or v%50 == 0 and 300 <= v <= 1000 or v%100 == 0:
                t.mark(v, 39.6 if v%100 == 0 else 43, 46.4, 1.5 if v%100 == 0 else .8)
            if not v%100:
                t.numeral(v, v//100, 6.25, 32.0, width=.77)
        t.lettering('TEMP', 9, -11.1, 4.61)
        t.lettering('C', 9.2, -17.4, 4.6)
        t.line((5.2,-16.1),(5.2,-15.9),1.68)
        t.lettering('X 100', 7.7, -23.3, 4.1)
        t.ink()
        t.limit(325, 650, ARC)
        t.limit(675, 685, GOLD)
        for temp in (140, 685, 925):
            t.limit(temp)

    elif kind == 'Nozzle':
        for v in range(0, 101, 5):
            major = not v%10
            t.mark(v, 39.5 if major else 43.5, 46.5, 1.55 if major else .85)
            if not v%20:
                t.numeral(v, v, 6, 33)
        t.lettering('NOZZLE', 0, 19, 5.4)
        t.lettering('MIN', 16, 35, 4.5)
        t.lettering('MAX', -16, 35, 4.5)
        t.lettering('PERCENT', 0, -14, 4.2)
        t.lettering('OPEN', 0, -21.8, 5.3)
        t.ink()

    elif kind == 'Hydraulic':
        for v in range(0, 4001, 500):
            t.mark(v, 38 if not v%1000 else 42, 46, 1.65 if not v%1000 else 1.1)
            if not v%1000:
                t.numeral(v, v//1000, 7.9, 30)
        t.lettering('HYD', 0, 15.5, 6.1, width=1.12)
        t.lettering('X 1000', 0, -16, 5.2)
        t.ink()
        t.limit(2800, 3200, ARC, 4)
        t.limit(1500, width=4)
        t.limit(3200, width=4)

    elif kind == 'Oil':
        for v in range(0, 101, 10):
            t.mark(v, 39 if not v%20 else 43, 46, 1.6 if not v%20 else .96)
            if not v%20:
                t.numeral(v, v, 6.4, 33)
        t.lettering('OIL', 0, 21, 6.2)
        t.lettering('PRESS', 0, 12.6, 5.8)
        t.lettering('PSI', 0, -18, 5.5)
        t.ink()
        t.limit(20, 55, ARC)
        t.limit(55, 100, GOLD)
        t.limit(5)

    elif kind == 'FuelFlow':
        for v in range(0, 15001, 100):
            spacing = 100 if v<=4000 else 500
            if v%spacing == 0:
                t.mark(v, 38.4 if not v%1000 else 43, 46.5, 1.15 if not v%1000 else .67)
        for v in (0, 1, 2, 3, 4, 7, 10, 15):
            t.numeral(v*1000, v, 6.4, 31.3)
        t.lettering('FUEL', 0, 19.2, 5.3)
        t.lettering('FLOW', 0, 12.3, 5)
        t.lettering('PPH X 1000', 0, -17, 4.3)
        t.ink()
    elif kind == 'FuelQty':
        for v in range(0, 2601, 100):
            major = not v%200
            t.mark(v, 39.5 if major else 42.5, 46.5, 1.7 if major else .95)
            if major:
                t.numeral(v, v//100, 5.8, 32.2)
        t.lettering('FUEL QTY', 0, 17, 5.3)
        t.lettering('LBS X 100', 0, -16.6, 4.15)
        t.ink()
    elif kind == 'Cabin':
        for v in range(0, 50001, 5000):
            major = not v%10000
            t.mark(v, 37 if major else 41, 46, 1.6 if major else 1.14)
            if major:
                t.numeral(v, v//1000, 6.6, 30.5)
        t.lettering('CABIN', 0, 24, 5.6)
        t.lettering('PRESSURE', 0, 15.6, 4.64)
        t.lettering('ALT', 0, -13, 4.7)
        t.lettering('FT X 1000', 0, -20, 4.5)
        t.ink()
    else:
        raise KeyError(kind)


def flight(t, kind):
    if kind == 'Trim':
        for i in range(-1, 11):
            major = not i%5
            t.mark(i, 36 if major else 41, 46, 1.8 if major else 1.4)
            if major or i == -1:
                t.numeral(i, i, 7.1, 29.8)
        t.lettering('UP', 14, 34, 6.1)
        t.lettering('PITCH', 20, 12, 6.3)
        t.lettering('TRIM', 21, 2, 6.3)
        t.lettering('DN', 21.2, -30, 5.9)
    elif kind == 'Clock':
        for i in range(60):
            major = not i%5
            t.line(radial(i*6, 40.7 if major else 44), radial(i*6, 47.1),
                   1.45 if major else .78)
            if major:
                t.lettering(i//5 or 12, *radial(i*6, 32.8), 8.1, width=.89)
        t.arc(47.6, stroke=.51)
    elif kind == 'AOA':
        for v in range(31):
            # The heavier 21-unit witness is separate from 20. Both need
            # room around the second digit on the upper right diagonal.
            if v in (10,20,21,30):
                t.tapered_mark(v,40.55,48.1,1.95,2.43)
            elif not v%5:
                t.tapered_mark(v,38.7,48.1,1.95,2.43)
            else:
                t.tapered_mark(v,41.8,47.9,1.05,1.41)
            if not v%10:
                t.numeral(v, v, 9.4, 30.7)
        t.lettering('AOA', 0, 21, 6.2)
        t.arc(44.1, 81, 98, 7.6)
        t.mark(15.8, 37.7, 47, 1.8)
    elif kind == 'VSI':
        for sign in (-1, 1):
            for v in range(0, 10001, 100):
                n = 100 if v<1000 else 200 if v<3000 else 500 if v<4000 else 1000
                if v%n:
                    continue
                if v in (0, 1000, 2000, 3000, 4000, 6000, 8000, 10000):
                    t.numeral(sign*v, v//1000, 6.45, 32.1)
                    t.mark(sign*v, 39.1, 46.7, 1.5)
                else:
                    t.mark(sign*v, 42.5 if v%500 else 41, 46.7, .91)
        t.lettering('CLIMB', 0, 16, 5.5)
        t.lettering('UP', -19, 10, 4.6)
        t.lettering('DOWN', -18, -10, 4.4)
        t.lettering('1000 FT PER MIN', 0, -15.7, 3.72, width=.75)
    elif kind == 'Accel':
        for i in range(-10, 21):
            big = not i%2
            t.mark(i/2, 36 if big else 41.8, 46, 1.5 if big else .86)
            if not i%4:
                t.numeral(i/2, i//2, 7.1, 29.8)
        t.lettering('ACCEL', 0, 16, 5.2)
        t.lettering('G UNITS', 0, 9.7, 4.6)
        t.ink()
        t.limit(-3)
        t.limit(7.33)
    elif kind == 'Airspeed':
        for v in range(80, 851, 10):
            if v>500 and v%50:
                continue
            major = not v%100 or v == 150
            length = 4.2 if v==150 else 5.2 if major else 4.2 if not v%50 or v<200 else 3
            t.mark(v, 47.3-length, 47.3, 1.1 if major else .73)
            if major:
                s = '1.5' if v == 150 else v//100
                t.numeral(v,s,6.25 if v==150 else 7.82,35.55 if v==150 else 35,
                          stroke=.185,width=.62 if v==150 else .87)
        t.lettering('KNOTS', 0, 40, 3.8)
        t.lettering('X 100', 0, 35, 3.7)
        t.ink()
        t.limit(260, color=GOLD, width=2)
    elif kind == 'Altimeter':
        for i in range(0, 1000, 20):
            major = not i%100
            t.mark(i, 39.5 if major else 43.4, 47.8, 1.3 if major else .68)
            if major:
                t.numeral(i, i//100, 8.37, 33.3, width=.85, stroke=.16)
        t.lettering('ALT', 7, 19, 6.6)
        t.ink()
        t.well(-5.5, 1.8, 42.5, 13)
        t.well(11.2, -13, 23, 8.8)
        t.well(-17.5, 15.6, 15.4, 6.3)
        t.lettering('00', 9.7, 1.8, 7.0)
        t.line((11.2, -15.5), (11.3, -15.5), 1.25)
    elif kind in ('Attitude', 'Standby'):
        for val in (-90, -60, -45, -30, -20, -10, 10, 20, 30, 45, 60, 90):
            big = not val%30
            t.line(radial(180+val, 36.6), radial(180+val, 45.8 if big else 41.8),
                   1.6 if big else 1.1)
        for i in range(13):
            y = -37.1-i*.69
            t.line((-i*.20, y), (i*.20, y), .8)
        t.arc(36, stroke=.56)
    elif kind == 'HSI':
        # Magnetic compass rose on a rotating recessed card.
        for a in range(0, 360, 5):
            major = not a%10
            t.line(radial(a, 43.4 if major else 46), radial(a, 49),
                   1.25 if major else .84)
            if not a%30:
                label = 'NESW'[a//90] if not a%90 else str(a//10)
                t.lettering(label, *radial(a, 37.8), 7.8, rotation=a, width=.82)
        t.arc(32.3, stroke=.64)
    else:
        return engineering(t, kind)
    t.ink()


def dial(kind, primary):
    # The warm white overprint, slightly cooler substrate and soft perimeter
    # falloff are independent layers. No photographic textures or sampled pads.
    t = Scale(100, 100, 3.9 if primary else 2.75, (18, 20, 26) if kind=='HSI' else DIAL)
    t.knots = SCALES.get(kind)
    r = np.hypot(t.x, t.z)
    t.ao = np.clip((51.8-r)/7.5, .37, 1)
    t.rough = .61-.11*np.clip((r-30)/20, 0, 1)
    t.rgb += np.clip((43-r)/9, 0, 3).astype('B')[:, :, None]
    flight(t, kind)
    return t


def ball_chart(standby=False):
    """Uniform latitude spacing with separate ARU and standby engravings."""
    if standby:
        # 1F-5E-1 Fig 1-57, owner 08. Twelve short horizon dashes,
        # a five degree rung, a split CLIMB/DIVE pair and *no* meridian.
        # The short drum only sweeps -78..+92. Centre this print on +7
        # and keep both full 35.5 degree half-fields at the native pitch.
        t=Scale(72,244,3.9,(27,29,32))
        t.rgb[(t.z+7)>=0]=(204,207,199)
        t.rough=.57
        t.ao=np.clip(1.-.34*(t.x/36)**2,.55,1.)
        for y in range(-115,131,5):
            v=y-7
            fg=BLACK if y>0 else NEEDLE
            if not y:
                for x in range(-33,34,6):
                    t.line((x-1.48,v),(x+1.48,v),1.34)
            elif y%10:
                t.line((-3.1,v),(3.1,v),.79)
            elif abs(y)==10:
                t.lettering('CLI' if y>0 else 'DI',-8.8,v,3.36,.83,.163)
                t.lettering('MB' if y>0 else 'VE',8.24,v,3.36,.83,.163)
                t.line((-3.,v),(3.,v),.74)
            else:
                t.line((-20.9,v),(20.9,v),.78)
                if not y%30:
                    for x in (-26.1,26.1):
                        t.lettering(str(abs(y)),x,v,3.68,.81,.162)
            t.ink(fg,.029)
        return t
    # Equator at zero. Allow the pole to pass across the instrument window.
    t = Scale(72, 440, 3.9, (33, 32, 31))
    for a in range(-360, 361, 180):
        flip = -1 if a%360 else 1
        white = ((t.z-a)*flip>=0) & ((t.z-a)*flip<90)
        black = ((t.z-a)*flip<0) & ((t.z-a)*flip>=-90)
        t.rgb[white] = (212, 213, 197)
        t.rgb[black] = (31, 31, 32)
    for n in range(-44, 45):
        y = n*5
        bright = 0 < y%360 <= 180
        fg = BLACK if bright else NEEDLE
        if not n%36:
            t.line((-36, y), (36, y), .93)
        elif not n%2:
            height = min(abs(y)%180, 180-abs(y)%180)
            text = 'CLI MB' if height==10 and bright else 'DI  VE' if height==10 else ''
            if not height%30:
                text = str(height//10)+'   0'
            if text:
                if 'CLI' in text:
                    text = 'CLI  MB'
                t.lettering(text, 0, y, 4.3, .91, .137,
                            rotation=180 if 90<y%360<270 else 0)
            length = 6 if text else 22
            t.line((-length/2 if text else -length, y), (length/2 if text else length, y), .57)
        else:
            t.line((-3.1, y), (3.1, y), .61)
        t.line((0, y-2.5), (0, y+2.5), .52)
        t.ink(fg, .028)
    # The artwork is continuous around pitch, the side falloff rotates in roll.
    t.ao = np.clip(1-.43*(t.x/36)**2, .5, 1)
    return t


def mach_card():
    # A slate-grey drum inside the darker rotating aperture preserves
    # the black index line between graduations (owner 07). Keep the
    # background below the internal lighting cutoff.
    t = Scale(61, 61, 3.9, (42,43,44))
    for n in range(50, 221, 2):
        a = n*1.8
        major = not n%10
        t.line(radial(a, 26.5 if major else 28), radial(a, 29.8), .8 if major else .54)
        if major:
            t.lettering(('%0.1f'%(n*.01)).lstrip('0'), *radial(a, 21.8), 3.74, .76,
                        rotation=a+90)
    t.ink()
    return t


def mach_mask():
    t = Scale(61, 61, 3.9, DIAL)
    t.lettering('MACH', -17, 9, 4.2, rotation=-61)
    t.lettering('NO.', 17, 9, 4.25, rotation=61)
    t.line((-4.7, 14), (-10.5, 28.4), .58)
    t.line((4.7, 14), (10.5, 28.4), .58)
    t.arc(14.5, -20, 20, .61)
    t.ink()
    return t
