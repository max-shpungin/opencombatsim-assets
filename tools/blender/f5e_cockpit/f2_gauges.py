"""F-2 clamp-mounted indicators. Local millimetres, +X right, +Z up, depth aft.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

T.O. 1F-5E-1 figs 1-13, 1-14 and 1-20. The 2-inch tachometer and
exhaust-temperature cases are catalogue sizes. Rim diameters, other
instruments, fastener depths and the silhouettes of the two pressure
nameplates are visual estimates. Use these only on the tandem installation.
"""
from math import cos, radians, sin, sqrt, tau


def cases(seat):
    """(kind, side, x, z, seating depth, visible rim diameter)."""
    assert seat in (0, 1)
    result = []
    if seat:
        result.append(('Trim', '', -89., -132., 0., 26.5))
        pair, upper, pitch = (266., 322.), -244., 57.
        lower, offset, low_step = -434., 253., 57.
        hydraulic, labels = (130., -468.), ('-1', '1')
    else:
        result.append(('Trim', '', -151., -133., 0., 26.5))
        pair, upper, pitch = (242., 297.), -195., 56.
        lower, offset, low_step = -363., 297., 55.
        hydraulic, labels = (267., -142.5), ('_L', '_R')
    for x, side in zip(pair, ('_L', '_R')):
        for row, kind in enumerate(('RPM', 'EGT', 'Nozzle')):
            result.append((kind, side, x, upper-row*pitch, 0., 50.8))
    step = 13. if seat else 0.
    result.extend([('FuelFlow', '', offset-low_step, lower, step, 50.8),
                   ('FuelQty', '', offset, lower, step, 50.8),
                   ('Oil', '', offset+low_step, lower if seat else lower+pitch, step, 50.8)])
    if not seat:
        result.append(('Cabin', '', offset+low_step, lower, step, 50.8))
    for sign, side in zip((-1, 1), labels):
        result.append(('Hydraulic', side, hydraulic[0]+21*sign, hydraulic[1], step, 28.5))
    return tuple(result)


def pressure_plate(seat):
    """Centre, seating depth and relative x/z outline of the saddle between cases."""
    left, right = cases(seat)[-2:]
    side = [(9.3,-16.55), (10.7,-15.15), (10.7,-11.1), (7.6,-6.5), (6.3,-2.2),
            (6.3,2.2), (7.6,6.5), (10.7,11.1), (12.6,13.), (12.6,15.45), (11.,17.05)]
    return (left[2]+right[2])/2, left[3], left[4], side+[(-a,b) for a,b in reversed(side)]


def mounts(seat):
    """(x, z, seating depth, head radius, exposed rise) of each visible fastener."""
    heads = []
    # Two-inch MS28042-1A family. 1.250 / 1.203 in from the case centre.
    adjust, fixed = (v*25.4/sqrt(2) for v in (1.250, 1.203))
    for kind, side, x, z, depth, _ in cases(seat):
        if kind == 'Hydraulic':
            sign = -1 if side in ('_L','-1') else 1
            heads.append((x+sign*14.5, z-13.7, depth, 3.6, .48))
        elif kind == 'Trim':
            dx, dz = (16.7, 11.) if seat else (14.25, 13.25)
            heads.extend([(x-dx, z+dz, depth, 3.75, 2.5),
                          (x+dx, z-dz, depth, 3.45, .48)])
        else:
            heads.extend([(x-adjust, z+adjust, depth, 4.6, 3.2),
                          (x+fixed, z-fixed, depth, 3.9, .48)])
    x, z, depth, _ = pressure_plate(seat)
    heads.append((x,z+12.2,depth+4.6,2.45,1.05))
    return tuple(heads)


# (painted face radius, lip width, face-to-lip rise, hub height)
# Distinct axial stacks for the subdial and the paired hands.
PROFILES = {
    'Trim':      (11.20, .65, 1.58, .94),
    'Hydraulic': (12.03, .63, 1.47, .89),
    'RPM':       (22.72, .80, 2.12, 1.51),
    'EGT':       (23.22, .70, 1.54, .96),
    'Nozzle':    (22.96, .77, 1.67, 1.04),
    'FuelFlow':  (22.22, .83, 2.13, 1.49),
    'FuelQty':   (22.22, .83, 2.13, 1.49),
    'Oil':       (22.22, .83, 2.13, 1.49),
    'Cabin':     (22.86, .78, 1.67, 1.04),
}


def clamp_head(panel, x, z, depth, radius, rise):
    """The adjusting head has a tapering skirt. The other head sits nearly flush."""
    part = panel.hardware
    n = 10 if radius > 2.8 else 8
    # Keep drive rotation independent of silhouette tessellation.
    phase = radians(4. + (round(37*x+47*z+23*depth) % 82))
    points = [(cos(i*tau/n), sin(i*tau/n)) for i in range(n)]

    def ring(scale, h):
        return part.points((x+scale*radius*u, z+scale*radius*v, depth+h) for u,v in points)

    def uv(scale):
        return [(.5+.5*scale*(u*cos(phase)-v*sin(phase)),
                 .5+.5*scale*(u*sin(phase)+v*cos(phase))) for u,v in points]

    brim = ring(1., 0.)
    chart = panel.tiles['stud']
    mapping = uv(1.)
    if rise > 2:
        shoulder = ring(.84, .70*rise)
        top = uv(.84)
        for i in range(n):
            part.face([brim[i-1], brim[i], shoulder[i], shoulder[i-1]], 'print', True,
                      (chart, [mapping[i-1], mapping[i], top[i], top[i-1]]))
        brim, mapping = shoulder, top
    peak, = part.points([(x,z,depth+rise)])
    for i in range(n):
        part.face([brim[i-1], brim[i], peak], 'print', True,
                  (chart, [mapping[i-1], mapping[i], (.5,.5)]))


def pressure_labels(panel, seat):
    """One fixed saddle with lettering that follows both circular cutaways."""
    x,z,d,outline = pressure_plate(seat)
    part = panel.part('E3_AncillaryHardware_Hydraulic')
    back, front = (part.points((x+a,z+b,depth) for a,b in outline)
                   for depth in (d,d+4.6))
    part.bridge(back, front, 'flat')
    part.face(front, 'flat')
    # Reuse the two seven-letter charts at full density. The middle
    # letters tuck inwards, leaving the retaining screw between U and F.
    for sign,word in ((-1,'UTILITY'), (1,'FLTCONT')):
        tile = panel.label_tile('|'.join(word), 7, 38, 3.6)
        for i,offset in enumerate((7.45,4.92,3.38,3.16,3.38,4.92,6.95)):
            sx,sz = x+sign*offset,z+(3-i)*4.34
            mid = .5+(3-i)*3.6*1.45/38
            quad = [(-1,-1),(1,-1),(1,1),(-1,1)]
            corners = part.points((sx+u*2.31,sz+v*2.08,d+4.70) for u,v in quad)
            coords = [(.5+u*2.67/7,mid+v*2.45/38) for u,v in quad]
            part.face(corners, 'print', uv=(tile,coords))


def install(panel, seat):
    """Mount the engine group. Trim is installed with the flight instruments."""
    layout = cases(seat)[1:]
    # Keep atlas insertion order on equal-sized sheets. The rear pressure
    # and fuel instruments bear directly on the stepped carrier at 13 mm.
    if not seat:
        layout = layout[-2:]+layout[:-2]
    for kind,side,x,z,depth,diameter in layout:
        first = len(panel.parts)
        panel.gauge(kind, x, z, side=side, od=diameter)
        if depth:
            for part in panel.parts[first:]:
                a,b,c = part.pivot
                part.pivot = a,b,c+depth
    pressure_labels(panel, seat)
    for head in mounts(seat):
        clamp_head(panel, *head)
