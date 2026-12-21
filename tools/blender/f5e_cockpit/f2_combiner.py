"""F-2 front combiner clamps, indexer clamp and optical window.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Dimensions are fitted in mm to Payerne 6147/6148, owner 02/03/26,
the Parra oblique and T.O. 1F-5E-1 Figs 1-7 and 1-13. Panel depth
increases towards the seat. The optical surface retains its own datum.
"""
from math import cos, sin, tau

from .front_main_panel import rounded


def side_plate(p,lo,hi,profile,mat):
    """Extrusion across X. Draw the side as (aft depth, height)."""
    # +depth crosses +height towards the left side of the cockpit.
    if sum(u*w-v*t for (u,v),(t,w) in zip(profile,profile[1:]+profile[:1]))>0:
        profile=profile[::-1]
    a,b=[p.points((x,z,d) for d,z in profile) for x in sorted((lo,hi))]
    p.face(a[::-1],mat)
    foot=min(z for d,z in profile)
    for i,(_,z) in enumerate(profile):
        if z!=foot or profile[i-1][1]!=foot:
            p.face([a[i-1],a[i],b[i],b[i-1]],mat)
    p.face(b,mat)


def horizontal(p,x,d,profile,mat,n=16,cap=None):
    last=None
    for z,r in profile:
        loop=p.points((x+r*cos(i*tau/n),z,d-r*sin(i*tau/n)) for i in range(n))
        if last is not None:
            p.bridge(last,loop,mat,True)
        last=loop
    if cap:
        p.face(last,cap)
    return last


def pin(p,x,d,z,sign,profile,mat,cap=None,n=12):
    """Axial land with a small, recessed centre."""
    a=None
    for u,r in profile:
        b=p.points((x+sign*u,z+r*sin(j*tau/n),d-sign*r*cos(j*tau/n))
                   for j in range(n))
        if a is not None:
            p.bridge(a,b,mat,True)
        a=b
    if cap:
        p.face(a,cap)


def flush_stud(panel,x,d,z,rise,radius,side=0):
    """Cross drive with a shallow crowned head on the deck or side wall."""
    p = panel.hardware
    n = 10 if radius<2.8 else 12
    uv = [(cos(j*tau/n),sin(j*tau/n)) for j in range(n)]
    phase = round(d*11+x*7+z) % (n//2)
    def point(u,v,h):
        if side:
            return (x+side*h,z+v*radius,d-side*u*radius)
        return (x+u*radius,z+h,d-v*radius)
    rim = p.points(point(u,v,-.04) for u,v in uv)
    peak, = p.points([point(0.,0.,rise)])
    coord = [(.5+.5*u,.5+.5*v) for u,v in uv[phase:]+uv[:phase]]
    for j in range(n):
        p.face([rim[j-1],rim[j],peak],'print',True,
               (panel.tiles['stud'],[coord[j-1],coord[j],(.5,.5)]))



def supports(panel,base,x,z,d,slope):
    # Each pair of thin rubber pads contacts the glass. The heel
    # straddles the glass. A second leg terminates 30 mm further aft.
    for sign,side in ((-1,'L'),(1,'R')):
        bracket=panel.part('CombinerClip_'+side,(x+sign*77,z,d))
        def sidepiece(a,b,outline,key):
            side_plate(bracket,x+a*sign,x+b*sign,[(v,z+h) for v,h in outline],key)
        for t in (-1,1):
            lo=min(t*2,t*4.1)
            hi=max(t*2,t*4.1)
            # Lift the top edge in line with the spring shoe. No
            # coplanar face over the active UV island of the glass.
            edge=[(d+v+slope*h,h) for v,h in
                  ((lo,.05),(hi,.05),(hi,43.),(hi-.51,44.9),(lo,45.9))]
            a,b=sorted((x+69.91*sign,x+73.68*sign))
            near,far=[bracket.points((u,z+h,v) for v,h in edge) for u in (a,b)]
            bracket.face(near,'rubber')
            bracket.face(far[::-1],'rubber')
            for j in range(5):
                if j!=(0 if t>0 else 2):
                    bracket.face([near[j],near[j-1],far[j-1],far[j]],'rubber')
        shoe=[(13.64,0.),(13.64+slope*58.,58.),(19.5+slope*58.,58.),
              (25.57+slope*46.5,46.5),(25.57,0.)]
        sidepiece(73.38,74.83,shoe,'knob')
        # The support has a hooked projection and an open area under the
        # projecting boss. Its two legs are seated on the common base.
        outline=[(12.44,0.),(12.96+slope*67.,67.),(75.16,67.),
                 (83.63,54.13),(85.58,49.69),(86.76,29.3),
                 (86.26,25.21),(84.22,22.84),(81.69,21.86),
                 (79.1,22.12),(76.89,23.85),(68.7,34.4),
                 (66.13,35.76),(63.47,35.22),(61.52,33.75),
                 (55.64,25.91),(55.64,0.),(45.26,0.),
                 (45.26,20.61),(44.21,22.2),(42.18,21.77),(25.42,0.)]
        sidepiece(74.46,81.4,outline,'flat')
        for depth,h,r in ((70.98,56.2,1.72),(52.25,36.12,1.64),(50.46,10.7,3.01)):
            flush_stud(panel,x+81.4*sign,depth,z+h,.43,r,sign)
        pin(bracket,x+81.4*sign,77.22,z+42.95,sign,
            [(0,4.49),(2.86,4.49),(3.4,4.02),(3.4,2.64),(2.79,2.35)],
            'oxide','shadow',14)
    # Shallow optical window on the optical display unit, offset from
    # the camera objective and the magazine slot (Parra, owner 02).
    key=None
    for w,h,c,level in ((33,31,6,z-2),(29,24,5,z+6.8),(25,21,4,z+8.5),
                        (22,18,3,z+8.5),(21,17,3,z+7.69)):
        ring=base.points((x-37+u,level,73.6-v) for u,v in rounded(w,h,c))
        if key is not None:
            base.bridge(key,ring,'knob' if level<z+7.5 else 'rim')
        key=ring
    base.face(key,'lens')
    # A round post and a side coupling support the pilot's AOA indexer.
    # The instructor has a separate frame and retains its own seating.
    ix,iz=x-102.7,z+36.5
    horizontal(base,ix,64.,[(z-2,8.15),(z-.62,8.15),(z-.2,5.87),
                   (iz-27.84,5.87)],'oxide')
    pin(base,x-84.58,77.22,z+42.95,-1,
        [(0,3.92),(1.3,3.92),(1.81,3.56),(8.12,3.56)],'knob')
    from .annunciators import indexer
    indexer(panel,ix,iz,pilot=True)


def pilot_box(p,x,z):
    """One projecting visor around three cells, with two shared webs."""
    # The indexer is the small body over the post. The projection
    # towards the pilot is a thin hood (owner 02, 03, 32, Parra and
    # Dom's file f-5f_39). Keep the upper and lower fasteners exposed.
    p.block(x,z,20.8,56.,57.52,78.49,'grip',3.32,.80)
    p.block(x,z,18.82,66.,78.23,81.16,'oxide',2.64,.54)
    previous=None
    # A single shade for all three filters, splayed towards the eye
    # line. At the mouth the folded edge is 1.1 mm thick. The depths
    # and taper are visual fits, checked from both eyes in the export.
    # Keep the mouth level. A rise toward the eye clips the yellow
    # chevron during the 145 mm low reach (verify_eyes.indexer_rays).
    for w,h,c,d,mat in ((18.2,50.22,1.46,80.76,'flat'),
                        (20.7,51.1,2.12,82.27,'oxide'),
                        (27.84,54.82,2.38,108.33,'flat'),
                        (27.39,54.37,2.15,108.72,'knob'),
                        (25.24,52.22,1.55,108.72,'rim'),
                        (25.04,52.02,1.45,107.91,'flat'),
                        # Allow 0.60 mm behind the chevrons. The
                        # shallower pocket loses mask fragments in D24
                        # from the instructor's left-hand sightline.
                        (16.37,47.83,1.31,81.76,'flat')):
        t=max(0.,(d-82.28)/26.44)
        ring=p.points((x+u+4.37*t,z+v,d) for u,v in rounded(w,h,c))
        if previous is not None:
            p.bridge(previous,ring,mat)
        previous=ring
    p.face(previous,'shadow')
    for side in (-1,1):
        h=z+side*8.24
        # Recess the partitions well behind the external sunshade.
        ends=[p.points((x+a,h+b,d) for a,b in
                       ((lo,-.76),(hi,-.76),(hi,.76),(lo,.76)))
              for d,lo,hi in ((81.72,-8.29,8.29),(86.37,-8.16,9.52))]
        p.bridge(*ends,'flat')
        p.face(ends[-1],'knob')
