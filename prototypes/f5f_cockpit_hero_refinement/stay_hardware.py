# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 canopy stays, bearing seats and captive pins.

Study 11 and owner 33 show radiused grey links with bright rims, dark
bearing lands and distinct head finishes. The easing, plating, machining
and rear pin tail are estimates. Keep the F-2 mechanism's local pin
centres, stagger, 7 mm web and working clearance. Local right/forward/up mm.
"""
import numpy as np
from structure import Form, X, Y, Z, SHELL, SHADOW, unit, cell, run
from patina import vacant
from tread import indexed, bell, smooth

# x, forward and up to the other pin, half-width, neck and tip radius.
LINKS = {
    'PilotCanopy_Balance': (388, -279, -69, 19, 15, 13.4),
    'PilotCanopy_Stay': (398.6, -313, -78, 8.5, 9.5, 11.5),
    'InstructorCanopy_Balance': (388, -372, -101, 12, 11, 12.5),
}


def finish_metal(a, sheet):
    # Two unused strips between the pedal charts and to the left of the
    # spring jacket. Do not recolour a palette entry in use elsewhere.
    def patch(x, y, rgb, rough, metal, ao, height):
        dv, du = np.gradient(height)
        normal = 128 + 127*unit(np.stack([-du, -dv, np.ones_like(du)], axis=-1))
        orm = np.stack(np.broadcast_arrays(ao, rough, metal), axis=-1)
        for k, values in enumerate((normal, orm, rgb), 21):
            indexed(sheet(a, k), np.rint(np.clip(values, 0, 255)).astype('uint8'), x, y)

    def grain(w, h, seed):
        rng = np.random.default_rng(seed)
        lines = rng.standard_normal((h//8+2, w))
        k = np.arange(h)[:, None]/8
        j = k.astype(int)
        return np.clip((1-k+j)*lines[j[:, 0]]+(k-j)*lines[j[:, 0]+1], -2, 2)

    vacant(a, SHELL, 315, 1088, 44, 541)
    vacant(a, SHELL, 730, 1632, 39, 386)
    # The end charts use a physical projection through both cheeks. Fit
    # the cut and the rubbing track in mm around the 5.45 mm bearing bore.
    y, x = np.indices((530, 40))
    x, y = x-19.5, y+1092.5
    d = np.hypot(x/1.1, (y-1134)/1.95)
    cut = bell((d-9.30)/.55)
    land = smooth((9.1-d)/.97)
    seat = smooth((7.25-d)/.95)
    ridge = bell((d-8.35)/.49)
    brush = grain(40, 530, 712)
    # A fine longitudinal draw on the web. Suppress the grain at the
    # UV joins with the end lands, keeping the finish continuous.
    weight = smooth((y-1190)/15)*smooth((1575-y)/15)
    shade = 110 + 2.1*brush*weight - 52*cut + 37*land - 69*seat + 29*ridge
    rgb = shade[:, :, None]+[0, 4, 6]
    patch(317, 1092, rgb, 129+6*brush*weight-22*land+24*seat-15*ridge,
          100+65*land+24*ridge, 255-85*cut-72*seat,
          .009*brush*weight-.26*cut+.24*land-.15*seat+.14*ridge)

    # The captive tail on the inboard rocker has a turned ring, a narrow
    # relief cut and a burnished centre. Keep the bolt crowns clean.
    y, x = np.indices((360, 34))
    x, y = x-16.5, y+1640.5
    d = np.hypot(x, y-1670)/1.65
    inside = smooth((5.3-d)/.86)
    groove = bell((d-5.05)/.43)
    lip = bell((d-6.15)/.51)
    cold = smooth((d-6.6)/.80)*smooth((1700-y)/7)
    brush = grain(34, 360, 1742)
    crown = smooth((y-1702)/7)*smooth((1744-y)/7)
    flat = smooth((y-1752)/6)*smooth((1795-y)/6)
    bead = smooth((y-1803)/7)
    shade = (162 + 2.8*brush - 26*inside - 111*groove + 26*lip - 102*cold
             + 14*crown - 30*flat - 32*bead)
    rgb = shade[:, :, None]+[4, 3, -3]
    patch(733, 1640, rgb, 102+6*brush+32*cold-16*lip+20*bead,
          181-44*bead+20*crown, 255-82*groove-60*cold,
          .011*brush-.34*groove+.21*lip+.24*inside-.18*cold)


def return_uv(curve, width):
    # Length follows the perimeter, through both tangent points.
    s = run(curve)
    return np.array([np.c_[np.full_like(s, 750+u), 1816+168*s/s[-1]] for u in (-width, width)])


def cheek_faces(count):
    # The two end plates share the straight edge with the trapezoidal
    # web. Triangulate from the actual journal, never across its opening.
    eye = count+3
    edge = np.r_[0, 0, 0, 1+np.rint(np.arange(7)*count/6).astype(int),
                 count+2, count+2, count+2]
    faces = [(0, eye-1, eye)]
    for k in range(12):
        b = eye+(k+1)%12
        faces.append((edge[k], eye+k, b))
        for j in range(edge[k], edge[k+1]):
            faces.append((j, j+1, b))
    return faces


def web(part, x, dy, dz, span, neck, radius):
    assert len(part.f) == 432
    part.keep[:] = False
    end = dy*Y+dz*Z
    reach = np.linalg.norm(end)/2
    d = np.arange(13)*np.pi/6
    circle = np.c_[np.cos(d), np.sin(d)]
    circle[-1] = circle[0]
    assert 5.45*np.cos(np.pi/12)-4.75 > .51
    for side in (-1, 1):
        axis = X*side
        for top in (0, 1):
            along = unit(end)*(1-2*top)
            across = np.cross(X, along)
            basis = np.stack((along, across))
            pin = x*axis+top*end
            count = 13 if top else 10
            t = np.linspace(.5*np.pi, 1.5*np.pi, count+1)
            arc = np.c_[np.cos(t), np.sin(t)]
            rim = np.vstack(([reach, span], [19, neck], radius*arc,
                             [19, -neck], [reach, -span]))
            radial = np.vstack(([0, 1], [0, 1], arc, [0, -1], [0, -1])) @ basis
            # A formed inner lip runs around the visible tip and both
            # long edges, dying out at the lower bearing shoulder.
            lip = np.full((len(rim), 1), .78 if top else 0.)
            lip[[0, -1]] = .78
            outer = pin+rim@basis
            face, turn, back = outer-lip*radial, outer+lip*axis, outer+7*axis
            hole = circle@basis
            bores = pin+5.45*hole
            for level, normal, seats in ((face, -axis, bores), (back, axis, bores+7*axis)):
                cap = np.vstack([level[1:-1], seats[:-1]])
                xy = (cap-pin)@basis.T
                uv = [337, 1134]+xy[:, ::-1]*[1.1, 1.95]
                part.piece(cap, normal, uv, cheek_faces(count))
                bridge = level[[0, 1, -2, -1]]
                xy = (bridge-x*axis-end/2)@np.stack((np.cross(X, unit(end)), unit(end))).T
                part.piece(bridge, normal, [337, 1382]+xy*[.82, 1.02], [[0, 1, 2], [0, 2, 3]])
            part.grid([bores, bores+7*axis], -hole,
                      [cell(SHADOW, np.c_[np.linspace(-103, 103, 13), np.full(13, v)])
                       for v in (-20, 20)])
            part.grid([turn, back], [unit(radial-.14*axis), unit(radial+.18*axis)],
                      return_uv(outer, 6))
            if top:
                part.grid([face, turn], [unit(.15*radial-axis), unit(radial-.14*axis)],
                          return_uv(outer, 2))
            else:
                for i, j in ((0, 1), (-1, -2)):
                    part.piece([face[i], turn[i], face[j]],
                               [unit(.15*radial[i]-axis), unit(radial[i]-.14*axis),
                                unit(radial[j]-axis)],
                               [[748, 1816], [752, 1816], [750, 1984]], [[0, 1, 2]])


def cap_screw(part, side, x, dy, dz):
    # Retain the existing through shaft, 0.5 mm axial running gap and
    # opposed flats. The hex now ends in a cut chamfer before the crown.
    axis = -side*X
    ref = side*x*X+dy*Y+dz*Z
    local = part.p-ref
    r = np.linalg.norm(local[:, 1:], axis=1)
    along = local@axis
    selected = (abs(r-7)<.002)&(along>.49)&(along<2.81)
    mask = part.drop(selected, 16, 20)
    assert mask.sum() in (16, 20)
    assert not (selected[part.f].any(1)&~mask).any()
    t = np.arange(7)*np.pi/3
    flat = np.outer(np.cos(t), Y)+np.outer(np.sin(t), Z)
    flat[-1] = flat[0]
    bottom, bevel, top = [ref+axis*d+rad*flat for d, rad in ((.5, 7), (2.35, 7), (2.8, 6.42))]
    original = part.p[selected & (along < .51)]
    assert np.linalg.norm(bottom[:, None]-original, axis=2).min(1).max() < .001
    for k in range(6):
        rows = slice(k, k+2)
        n = unit(flat[k]+flat[k+1])
        part.grid([bottom[rows], bevel[rows]], n, [[[742, 1763], [758, 1763]], [[742, 1784], [758, 1784]]])
        part.grid([bevel[rows], top[rows]], [[unit(n+.13*axis)]*2, [unit(axis+.20*n)]*2],
                  [[[739, 1717], [761, 1717]], [[739, 1724], [761, 1724]]])
    for ring, normal, y in ((top, axis, 1723), (bottom, -axis, 1772)):
        part.cap(ring[:-1], normal, [750, y]+flat[:-1, 1:]*12)


def rocker(part, side):
    # Reuse the actual swept outline. Distinguish the core and return
    # by their existing developed seam, leaving the foot and slot intact.
    axis = side*X
    x, y, z = part.p.T
    zone = (x*side>=373.99)&(x*side<=387.41)&(y>-1842)&(z>=-149.01)&(z<=36.01)
    u = part.uv[:, 0]
    inside = abs(x*side-374)<.001
    def contour(a, b):
        j = np.flatnonzero(zone&inside&(u>a)&(u<b))
        assert len(j) == 18
        j = j[np.argsort(u[j])]
        assert np.array_equal(part.p[j[0]], part.p[j[-1]])
        return j

    j = contour(1792, 2048)
    outer = part.p[j]
    slot = part.p[contour(1536, 1792)]
    radial = unit(part.n[j]*[0, 1, 1])
    part.drop(zone&((u>1792)|((u<256)&inside)), 68)
    # A small machined shoulder at the outer perimeter. The opening keeps
    # its actual size and its existing bore wall right through the web.
    face = outer-.83*radial
    turn = outer+.83*axis
    along = unit(.58*Y+Z)
    across = np.cross(X, along)
    pin = 374*axis-1742*Y+25*Z
    panel = np.stack((face, slot))
    xy = (panel-pin)@np.stack((across, along)).T
    part.grid(panel, -axis, [337, 1510]+xy*[.71, 1.34])
    part.grid([face, turn], [unit(.14*radial-axis), unit(radial-.16*axis)],
              return_uv(outer, 2))
    part.grid([turn, outer+13.4*axis], [unit(radial-.16*axis), unit(radial+.18*axis)],
              return_uv(outer, 9))
    # The rear driver carries the hidden forward end of the through pin
    # at the same centre. Give its inboard end a proud, seated retainer.
    t = np.arange(25)*np.pi/12
    n = np.outer(np.cos(t), Y)+np.outer(np.sin(t), Z)
    n[-1] = n[0]
    root = pin+8.80*n+.18*axis
    crown = pin+7.98*n-1.56*axis
    # Use distinct integral rows throughout the 24 intervals at half precision.
    part.grid([root, crown], [unit(n+.08*axis), unit(n-.89*axis)],
              [np.c_[np.full(25, u), np.arange(1762, 1787)] for u in (741, 759)])
    part.cap(crown[:-1], -axis, [750, 1670]+n[:-1, 1:]*(7.98*1.65))


def apply(a, sheet, repack):
    finish_metal(a, sheet)
    for name, dims in LINKS.items():
        arm = Form(a, name)
        web(arm, *dims)
        arm.finish(a, repack)
    for name, spots in (('PilotCanopy_Frame', [(388, 0, 0), (398.6, 64, 18)]),
                        ('InstructorCanopy_Frame', [(388, 0, 0)])):
        frame = Form(a, name)
        for side in (-1, 1):
            for spot in spots:
                cap_screw(frame, side, *spot)
        frame.finish(a, repack)
    crank = Form(a, 'TandemCanopy_Clamshell', origin=(0, -1833, -218))
    for side in (-1, 1):
        rocker(crank, side)
    crank.finish(a, repack)
