# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Round both phenolic pedal pulls on the existing shaft and printed face."""

import numpy as np
from PIL import Image

from pedal_ink import BOX, KEYS
from patina import vacant
from relief_backs import family
from tread import bell, field, smooth


ROLL = (392, 616, 84, 192)


def polish(a, sheet):
    # Estimated burnish on each finger rest, strongest underneath the waist.
    # Fade back to the original stock before the printed island, the
    # UV seam on the back, and the small end flats.
    u, v, w, h = ROLL
    vacant(a, KEYS[0][1], u, v, w, h)
    row, col = np.indices((h, w))
    x = (row + .5 - 96) / 2.5
    k = (col + .5 - 12) / 5 - 4
    margin = (smooth((abs(k-3)-1.5)/.95) * smooth((32-abs(x))/3.5)
              * smooth((k+3.4)/1.8) * smooth((7.6-k)/.85))
    grain = field(x, 3*k, 1.35, 905)
    fleck = field(x, 5*k, .48, 923)
    top = bell((k-.13)/1.46) * bell((abs(x-1.3)-20.2)/9.5)
    under = bell((k-6.1)/1.58) * bell((abs(x+.84)-16.8)/8.5)
    rub = margin * (.73*top+under) * np.clip(.96+.095*grain, .62, 1.16)
    value = rub * (3.9+.77*grain+.7*fleck)
    for layer, stock, delta in (
            (29, [30,31,35], value[...,None]*[1,.94,.84]),
            (28, [255,102,15], (rub*(-18+1.45*fleck))[...,None]*[0,1,0]),
            (30, [128,128,255], np.zeros((h,w,3)))):
        im = sheet(a, layer)
        assert tuple(im.getpixel((1104,14))) == tuple(stock)
        im.paste(Image.fromarray(np.rint(stock+delta).astype('uint8')), (u,v))


def section(x, k):
    # x in local mm, k in 30 degree steps around the elliptical section.
    # Ease into the waist. Through the end grip, a superellipse passing
    # through (26,7), (30,6), (31,3) turns tangent to the flat end.
    s = abs(x)
    if s < 26:
        if s < 14:
            u, span, r, dr, y, dy = s/14, 14, 8.2, -2.4, 15, 3
        else:
            u, span, r, dr, y, dy = (s-14)/12, 12, 5.8, 1.2, 18, -1
        r += dr*u*u*(3-2*u)
        y += dy*u*u*(3-2*u)
        dr *= 6*u*(1-u)/span
        dy *= 6*u*(1-u)/span
    else:
        y, dy = 17, 0
        p = 2.729
        u = (s-26)/5
        q = (1-u**p)**(1/p)
        r = 3+4*q
        dr = -.8*(u/q)**(p-1) if q else 0
    # The wider, unsplit side panels follow the adjacent secants.
    if k % 6 and s == 14:
        dr, dy = (-2.4/14+1.2/12)/2, (3/14-1/12)/2
    if k % 6 and s == 26:
        dr, dy = (1.2/12-1/4)/2, -1/24
    t = (k % 12)*np.pi/6
    sn, cs = np.sin(t), np.cos(t)
    pt = np.array([x, y+.77*r*sn, -r*cs])
    norm = np.array([-np.sign(x)*(.77*dr+sn*dy), sn, -.77*cs])
    if s == 31:
        norm = np.array([np.sign(x), 0., 0.])
    return pt, norm / np.linalg.norm(norm)


def shell(a, key, repack):
    v,n,t,f = a.unpack(key)
    shaft, grip = a.parts[key]['extras']['source_runs']
    assert shaft[0] == 'CADMIUM_CHROMATE_STEEL' and grip == ['SATIN_BLACK_PHENOLIC | Shell',176]
    u,z,w,h = BOX
    label = ((t >= [u,z]) & (t <= [u+w,z+h])).all(1)
    printed = label[f].all(1)
    assert printed.sum() == 16 and len(np.unique(f[printed])) == 15
    keep = (np.arange(len(f)) < shaft[1]) | printed

    # Keep every old diameter and use the original vertices at the
    # printed boundary. Each coincident UV split shares the same normal.
    rows = v[np.unique(f[shaft[1]:])]
    verts, norms, uv, faces, lookup = [], [], [], [], {}

    def corner(x, k, end=False):
        ref = (x,k,end)
        if ref in lookup:
            return lookup[ref]
        pt, normal = section(x,k)
        if abs(x) in (0,14,26,30):
            hit = np.max(abs(rows-pt),axis=1)<.0001
            assert hit.any()
            pt = rows[hit][0]
            ink = label & (np.max(abs(v-pt),axis=1)<.0001)
            if ink.any():
                normal = n[ink][0]
        if abs(x) == 31:
            pt[0] = np.sign(x)*np.max(abs(rows[:,0]))
        if end:
            coord = [1104+.65*pt[2], 14+.9*(pt[1]-17)]
        else:
            # Extra chart length where the shoulders turn onto the ends.
            length = {30.76:31.6,31:33.2}.get(abs(x),abs(x))
            coord = [ROLL[0]+12+5*(k+4), ROLL[1]+96+np.sign(x)*length*2.5]
        index = lookup[ref] = len(v)+len(verts)
        verts.append(pt)
        norms.append(normal)
        uv.append(coord)
        return index

    for sign in (-1,1):
        def add(*tri):
            faces.append(tri[::sign])

        # Give the two long crests their own extra stations and leave the
        # marked strips between 60 and 120 degrees completely intact.
        for lo,hi,knots in ((0,14,(2.6,11.4)), (14,26,(16.25,23.75)), (26,30,(28.58,))):
            for k in range(-4,8):
                if hi <= 26 and k in (2,3):
                    continue
                b,c = corner(sign*lo,k), corner(sign*lo,k+1)
                d,e = corner(sign*hi,k), corner(sign*hi,k+1)
                if k in (0,6):
                    p,q = (corner(sign*x,k) for x in (knots[0],knots[-1]))
                    add(b,c,p)
                    add(p,c,e)
                    if p != q:
                        add(p,e,q)
                    add(q,e,d)
                elif k+1 in (0,6):
                    p,q = (corner(sign*x,k+1) for x in (knots[0],knots[-1]))
                    add(b,c,p)
                    add(b,p,d)
                    if p != q:
                        add(d,p,q)
                    add(d,q,e)
                elif k in (-4,1,2,7):
                    add(b,c,e)
                    add(b,e,d)
                else:
                    add(b,c,d)
                    add(d,c,e)

        for k in range(-4,8,2):
            b,c,d = (corner(sign*30,k+j) for j in range(3))
            p,q = (corner(sign*31,k+j) for j in (0,2))
            if k in (0,6):
                mid = corner(sign*30.76,k)
                add(b,c,mid)
                add(mid,c,p)
            else:
                add(b,c,p)
            add(c,q,p)
            if k+2 in (0,6):
                mid = corner(sign*30.76,k+2)
                add(c,d,mid)
                add(c,mid,q)
            else:
                add(c,d,q)
        cap = [corner(sign*31,k,True) for k in range(-4,8,2)]
        for i in range(1,len(cap)-1):
            add(cap[0],cap[i],cap[i+1])

    assert len(faces)+printed.sum() == 236
    repack(a,key,np.vstack((v,verts)),np.vstack((n,norms)),np.vstack((t,uv)),
           f,keep,(grip[0],np.asarray(faces)))


def apply(a, sheet, repack):
    family(a,[key[0] for key in KEYS],KEYS[0][1])
    polish(a,sheet)
    for key in KEYS:
        shell(a,key,repack)
