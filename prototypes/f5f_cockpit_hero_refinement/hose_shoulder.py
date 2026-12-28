# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Seat service lines, Fig. 1-70 and studies 30, 32 and 35.

Positions in eye-relative right, forward and up millimetres. The mounting
planes, quick disconnects and Adel clips are installed datums. The formed
shoulders, elbow radii and rubber jacket section are fits to those datums.
"""
import numpy as np

from generate import unit
from loadpaths import islands, sweep
from seatwork import FWD, Tools, X, Y, Z
from tread import indexed


def jacket(a, sheet):
    # One rolled rib every 30 rows. Continue the weave through the wrap
    # and into both margins, including the half-texel at each chart edge.
    # The same broad crown crosses the formed bend and both straights.
    # Maximum optical slope is a fit to close views 32 and 35.
    j, i = np.indices((30, 480))
    u = (i+.5-48)*2*np.pi/384
    v = (j+.5)*2*np.pi/30
    grain = .55*np.cos(47*u+4*v)+.45*np.cos(58*u-3*v)
    crown = (.5+.5*np.cos(v))**.58
    slope = -np.sin(v)*(1-.305*np.cos(v))
    normal = np.stack([.017*grain, 0.213*slope, np.ones_like(v)], axis=2)
    rough = 179-42*crown+3.4*grain
    orm = np.stack([174+81*crown, rough, np.zeros_like(v)], axis=2)
    tone = 31+29*crown+1.4*grain
    for k, patch in ((9, 127.5+127.5*unit(normal)), (10, orm),
                     (11, tone[:, :, None]+[0, 14, 8])):
        pic = sheet(a, k)
        indexed(pic, np.tile(np.rint(patch).astype('uint8'), (16, 1, 1)), 1552, 1040)


def bellows(job,start,spans,radius,sides,pitch):
    # The standing ribs show at the hairpin. Below the turn they die
    # into the normal-mapped jacket. Keep both fittings at full gauge.
    # Spacing refers to successive chords of the installed axis in mm.
    control=np.array([start]+[p for part in spans for p in part[:3]])
    def sample(t):
        i=min(int(t),len(spans)-1)
        p,q,r,s=control[3*i:3*i+4]
        x=t-i
        y=1.-x
        return (y**3*p+3*x*y*(q*y+r*x)+x**3*s,
                unit(y*y*(q-p)+2*x*y*(r-q)+x*x*(s-r)))
    periods=np.r_[0.,2.,4.,6.,8.,10.,np.arange(10.5,20.01,.5),22.,24.,26.,28.,30.,32.,34.,36.]
    spine=[sample(0.)]
    cur=0.
    for length in np.diff(periods)*pitch:
        lo=cur
        hi=float(len(spans))
        for _ in range(42):
            t=(lo+hi)*.5
            if np.linalg.norm(sample(t)[0]-spine[-1][0])<length:
                lo=t
            else:
                hi=t
        cur=(hi+lo)*.5
        spine.append(sample(cur))
    p,u=sample(float(len(spans)))
    final=np.linalg.norm(p-spine[-1][0])/pitch
    assert 10.<final<13.
    spine.append((p,u))
    periods=np.r_[periods,periods[-1]+final]
    theta=np.linspace(0.,2*np.pi,sides+1)+.102
    d=spine[0][1]
    across=unit(np.cross(d,X))
    rings=[]
    for (center,axis),w in zip(spine,periods,strict=True):
        across-=((axis+d)*(axis@across)/(1+axis@d))
        d=axis
        n=np.outer(np.cos(theta),across)+np.outer(np.sin(theta),np.cross(d,across))
        n[-1]=n[0]
        # The full outside dimension is maintained at the round crest.
        root=0.82 if w%1==.5 else 0.
        rings.append(np.c_[center+(radius-root)*n,n])
    cuts=[int(np.searchsorted(periods,t)) for t in (0.,10.,20.,32.,36.)]
    cuts.append(len(rings)-1)
    for i,j in zip(cuts,cuts[1:]):
        # Each split is a full turn in the straight jacket or at a crest.
        # Keep a complete guard period on the filtered chart either side.
        phase=periods[i:j+1]-periods[i]
        block=np.vstack(rings[i:j+1])
        u=np.tile(np.linspace(1600.,1984.,sides+1),len(phase))
        v=1070.+np.repeat(30.*phase,sides+1)
        assert v.max()<=1490.
        start=np.arange((j-i)*(sides+1)).reshape(-1,sides+1)[:,:-1].ravel()
        end=start+sides+1
        job.patch(block[:,:3],block[:,3:],np.c_[u,v],
                  np.vstack([np.c_[start,start+1,end+1],np.c_[start,end+1,end]]))


def hose(job, start, spans, radius, sides, pitch):
    # The original transport and accumulated physical pitch also govern
    # every new station. Keep 48 px of the jacket on either side as a guard.
    if radius==10.7:
        bellows(job,start,spans,radius,sides,pitch)
        return
    first = len(job.blocks)
    sweep(job, start, spans, radius, sides, 'hose', pitch)
    for block in job.blocks[first:]:
        block[:, 6] = 1600+384*(block[:, 6]-1552.5)/479


def collar(job, origin, axis, stations, coats, sides, caps=(None, None), roll=()):
    # Preserve the metal, seal and knurl swatches. Project flat ends and
    # exposed annular shoulders in their physical plane, including bores.
    first = len(job.blocks)
    job.turn(origin, axis, stations, coats, sides, caps, roll=roll)
    plane = np.stack((X, np.cross(axis, X)))
    finishes = [*coats, *(c for c in caps if c is not None)]
    for block, coat in zip(job.blocks[first:], finishes, strict=True):
        uv = block[:, 6:]
        if coat == 'knurl':
            # Exactly sixty repeats around the circumference.
            uv[:] = [1040, 1450]+(uv-[1032, 1422])*[480/496, 48/98]
        elif np.ptp(block[:, :3]@axis) < .01:
            centre = [1280, 512 if coat == 2 else 1216]
            uv[:] = centre+((block[:, :3]-origin)@plane.T)*[6, -6]


def gas(job, cut):
    # Pilot only. The outer edge of the shoe is X -210.84, with a .73 mm
    # roundover ending at -210.11. Seat the neck within that flat and
    # start the flare below the foot at Z -231.39. Keep the bore on the
    # central port and the full length of the original brass ferrule.
    cut([-213.46, -232, -253], 70)
    collar(job, np.array([-203., -221., 0.]), -Z,
           [(230.7, 6.62), (232.12, 6.62), (233.42, 8.72), (239, 8.72),
            (242, 6), (253, 6)], [2, 7, 2, 7, 4], 12, (None, 2), roll=(2, 3))
    cut([-207.10, -227.18, -283.19], 112)
    # Straight lands in both the ferrule and the aft rail. A quarter
    # turn with 2 mm of lateral set takes up the difference between them.
    sweep(job, [-203, -221, -250], [
        ([-203, -221, -253], [-203, -221, -255], [-203, -221, -258], 1),
        ([-203, -221, -269.6], [-193.6, -219, -279], [-182, -219, -279], 7),
        ([-175, -219, -279], [-169, -219, -279], [-164, -219, -279], 1)],
        4.21, 8, 5)
    # Rounded black rubber entry bush on the flat rail. Diameter and lip
    # height are fits to the existing straight return, not service data.
    # The inner land enters the eight-sided hose behind its visible edge.
    assert 3.67 < 4.21*np.cos(np.pi/8)
    job.turn(np.array([-165.50, -219., -279.]), -X,
             [(-.18, 6.55), (1.15, 6.55), (2.35, 5.92), (2.72, 3.67)],
             [4, 4, 2], 12, roll=(1, 2))

    # One continuous steel strip follows both legs and the full R10
    # return. The previous UVs restarted the metal at every hoop.
    cut([-206.25, -244.09, -192], 260)
    d = 40*(np.sqrt(2)-1)/3
    sweep(job, [-203, -241, -192], [
        ([-203, -241, -188], [-203, -241, -184], [-203, -241, -181], 1),
        ([-203, -241, -181+d], [-203, -231-d, -171], [-203, -231, -171], 6),
        ([-203, -231+d, -171], [-203, -221, -181+d], [-203, -221, -181], 6),
        ([-203, -221, -184], [-203, -221, -188], [-203, -221, -192], 1)],
        3.25, 11, 1)
    uv = job.blocks[-1][:, 6:]
    uv[:] = [1240, 1104]+(uv-[410, 34])*[80/200, 208/12]


def suit(job, cut):
    # Use more sectors at the exposed turn. Spend the short axial steps
    # on its crown and leave the straight drop to the lid as one course.
    hose(job, [-205, -168, -207], [
        ([-205, -168, -175], [-204, -151, -152], [-201, -124, -152], 8),
        ([-196.5, -83.5, -152], [-181, -56, -194], [-181, -56, -234], 9),
        ([-181, -56, -254], [-181, -56, -275], [-181, -56, -294.3], 1)],
        10.7, 14, 5.5)

    # Preserve the tool flats directly below the knurl. The turned seal
    # below the block still admits the independent console spigot.
    cut([-217.3, -179.70, -213.60], 56)
    collar(job, np.array([-205., -168., 0.]), Z,
           [(-213.60, 12.3), (-208, 12.22), (-204, 11.55)],
           ['knurl', 3], 16, (7, 2), roll=(1,))
    cut([-218.4, -181.4, -262], 120)
    collar(job, np.array([-205., -168., 0.]), -Z,
           [(248.5, 11.54), (254, 11.54), (255, 13.4), (262, 13.4),
            (262, 9.87), (248.5, 9.87)], [2, 1, 1, 7, 2],
           [14, 16, 16, 16, 11, 11], roll=(2,))

    # The wound tether leaves the crimp squarely, then relaxes into a
    # longer middle run. The spring and the dust cover keep both ends.
    cut([-198.75, -155, -307.13], 126)
    start = np.array([-195.7, -155., -240.4])
    end = np.array([-181., -71.5, -304.])
    a, b = start+8.5*Y, end-2.5*Y
    # Pair of equal arcs and the common tangent between them.
    depth = np.linalg.norm((b-a)*[1, 0, 1])
    across = (b-a)@Y
    radius = 23.
    theta = 2*np.arctan(depth/(across+np.sqrt(across**2+depth*(depth-4*radius))))
    side = unit((b-a)-across*Y)
    tangent = Y*np.cos(theta)+side*np.sin(theta)
    step = radius*(Y*np.sin(theta)+side*(1-np.cos(theta)))
    k = 4*radius*np.tan(theta/4)/3
    sweep(job, start, [
        (start+3*Y, a-3*Y, a, 1),
        (a+k*Y, a+step-k*tangent, a+step, 3),
        (a+step+tangent, b-step-tangent, b-step, 1),
        (b-step+k*tangent, b-k*Y, b, 3),
        (b+Y, end-Y, end, 1)],
        3.13, 7, 'spring')


def oxygen(job, cut):
    # One developed socket profile instead of overlapping flared sleeves.
    # The final ring covers the R13 lead even midway along each flat.
    cut([153, -151.85, -267.24], 96)
    cut([156.55, -135.53, -262.67], 96)
    socket = np.array([173., -119-.12*508, -252.])+23.74*FWD
    collar(job, socket, FWD,
           [(6.7, 15.8), (7.75, 20), (15, 20), (16, 17), (22.8, 15.2),
            (23.8, 16.45), (27.5, 16.45), (32, 13.75)],
           [2, 'knurl', 1, 4, 2, 1, 7], [10, 14, 14, 12, 12, 14, 14, 12],
           (None, 2), roll=(1, 5, 6))
    root = np.array([173., -126.60, -245.60])
    upper = np.array([173., -104.38, -347.7])
    lower = np.array([172.97, -102.32, -446.12])
    a = unit(np.array([0., -.173, -.985]))
    b = unit(np.array([-.005, .172, -.985]))
    tip = np.array([136., 151., -634.])
    axis = unit(-X+.54*Y-.3*Z)
    hose(job, root, [
        (root+23*FWD, [173, -85, -259], [173, -85, -282], 8),
        ([173, -85, -305], upper-21*a, upper, 3),
        (upper+32*a, lower-32*b, lower, 2),
        (lower+73*b, [167, -72, -525], [167, -18, -573], 4),
        ([167, 9, -597], [167, 26, -611], [167, 48, -611], 4),
        ([167, 54, -611], [167, 62, -611], [167, 68, -611], 1),
        ([167, 114, -611], tip-34*axis, tip, 6)],
        13., 12, 6.1)


def console(job, cut, rear):
    y = -16.57 if rear else -83.25
    cut([-278, y-9.51, -520.18], 52, 55)
    collar(job, np.array([-268., y, 0.]), Z,
           [(-520.18, 9.58), (-513.03, 10.), (-508.54, 9.8)],
           [4, 3], 12, (None, 2), roll=(1,))
    cut([-216, -179, -272], 116)
    collar(job, np.array([-205., -168., 0.]), Z,
           [(-272, 10.1), (-265.9, 11), (-262.52, 11), (-262.52, 9.13),
            (-251.1, 9.13)], [2, 4, 1, 1], [14, 14, 14, 10, 10],
           (2, 1), roll=(1,))
    mid = np.array([-250, -105, -402] if rear else [-249, -121, -429])
    direction = np.array([12, -42, 35] if rear else [11, -29, 37])
    hose(job, [-268, y, -509.78], [
        ([-268, y, -467], mid-direction, mid, 6),
        (mid+direction, [-205, -168, -339], [-205, -168, -268], 7)],
        8.8, 12, 4.5)


def apply(a, sheet, repack):
    jacket(a, sheet)
    for rear, (chair, panel) in enumerate((('Front', 'Pilot'), ('Rear', 'Instructor'))):
        for seat, name in ((True, 'EjectionSeat_'+chair), (False, panel+'_Panels')):
            key = name, 'Northrop_Albedo_PBR'
            v, n, t, f = a.unpack(key)
            offset = np.array([0, -40, -760]) if seat else np.zeros(3)
            p = v[:, [0, 2, 1]]*[1, -1, 1]+offset
            part = islands(p, f)
            # Only the six service lines use this chart. Include trimmed
            # copies when replaying a previously compacted export.
            old = (((t >= [1552, 1040]) & (t < [2032, 1520])).all(1))[f].all(1)
            if seat:
                left = (p[f, 0] < 0).all(1)
                right = (p[f, 0] > 0).all(1)
                assert (old & left).sum() == 440
                assert (old & right).sum() in (687, 692, 696)
                assert not (old & ~(left | right)).any()
            else:
                assert old.sum() == 320 and (p[f[old], 0] < 0).all()
            keep = ~old

            def cut(lo, *counts):
                g = part(lo)
                assert len(g) in counts and keep[g].all(), (name, lo, len(g))
                keep[g] = False

            job = Tools()
            if seat:
                if not rear:
                    gas(job, cut)
                suit(job, cut)
                oxygen(job, cut)
            else:
                console(job, cut, rear)

            mesh = np.vstack(job.blocks)
            xyz = (mesh[:, :3]-offset)[:, [0, 2, 1]]*[1, 1, -1]
            normals = mesh[:, [3, 5, 4]]*[1, 1, -1]
            run, = a.parts[key]['extras']['source_runs']
            repack(a, key, np.vstack([v, xyz]), np.vstack([n, normals]),
                   np.vstack([t, mesh[:, 6:]]), f, keep, (run[0], len(v)+np.array(job.faces)))
