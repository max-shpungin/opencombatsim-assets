# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Flush cross drives in the two instructor canopy flanges and aft doubler.

Photos 13 and 14 and owner 33 guide the finish. These are small, nearly
flush fittings. Pitch, thickness and diameter come from the installation.
The tool angle and polished shoulder are estimates. Reuse the shell's own
drive and the old strip, after the intervening bulkhead has its own heads.
"""
import numpy as np
from generate import unit
from rail_support import DRIVE
from structure import SHELL
from tread import bell, indexed, smooth

KEY = 'InstructorCanopy_Frame', SHELL
CENTRES = np.array([1256., 1456., 1656., 1856.])
WIDTH = np.array([2.125, 1.50, 1.50, 2.125])
ALONG = 2.375


def chart(a, repack):
    # The two adjacent pressure-floor charts stop at x 506.55 and
    # resume at x 581.45. Check a nine-pixel safety band on each side.
    for key in a.parts:
        if not isinstance(key, tuple) or key[1] != SHELL:
            continue
        _, _, t, f = a.unpack(key)
        q = t[f]
        near = ((q.min(1)<[581,2048]) & (q.max(1)>[507,1072])).all(1)
        if not near.any():
            continue
        assert key == KEY, key
        assert ((q[near]>[524,1080]) & (q[near]<[564,2040])).all()

    v, n, t, f = a.unpack(KEY)
    # A trimmed study may omit two covered flange triangles.
    take = ((t[:, 0]>523) & (t[:, 0]<565) & (t[:, 1]>1079) & (t[:, 1]<2040))
    mask = take[f].all(1)
    assert mask.sum() == take[f].any(1).sum() and 214 <= mask.sum() <= 216
    tri = f[mask]
    uv = t[tri]
    across, along = uv[:, :, 0]-544, uv[:, :, 1]-1128
    wide = abs(across).max(1)>12
    assert wide.sum() == 56
    # Every face is shorter than the 96 texel pitch. Use the nearest
    # station at the middle of its span. Seams fall in blank enamel.
    j = np.rint((along.min(1)+along.max(1))/192).astype(int)
    assert j.min() == 0 and j.max() == 9
    strip = np.where(wide, 1+j%2, 3*(j%2))
    pos = along-96*j[:, None]
    assert abs(pos).max()<80
    mapped = np.stack((544+across*WIDTH[strip,None], CENTRES[strip,None]+ALONG*pos), axis=2)
    assert ((mapped>[521,1086]) & (mapped<[567,2034])).all()
    # No overlap with an adjacent stamp, even after the half-UV build.
    # Each shoulder ends within 5.66 * ALONG texels of its centre.
    half = mapped.astype('f2').astype(float)
    assert abs(half[:, :, 1]-CENTRES[strip,None]).max() < 184
    assert (np.linalg.det(np.diff(uv,axis=1))*np.linalg.det(np.diff(half,axis=1))>0).all()
    rows, back = np.unique(np.c_[tri.ravel(),mapped.reshape(-1,2)], axis=0, return_inverse=True)
    ids = rows[:,0].astype(int)
    assert np.array_equal(ids[back.ravel()].reshape(-1,3), tri)
    f[mask] = len(v)+back.reshape(-1,3)
    repack(a, KEY, np.vstack((v,v[ids])), np.vstack((n,n[ids])),
           np.vstack((t,rows[:,1:])), f, np.ones(len(f), bool))


def dies(a, sheet):
    layers = (21,22,23)
    cx, cy = DRIVE.astype(int)
    # Area-filter the existing metal, driver and ORM in its original
    # shoulder, and turn the relief vector with the tool. Keep the
    # enamel continuous outside each short countersink.
    tile = np.stack([np.asarray(sheet(a,k).crop((cx-111,cy-111,cx+111,cy+111)).convert('RGB'))
                     for k in layers])
    assert tuple(tile[2,111,111]) == (62,66,69)
    field = np.empty((3,958,56,3), dtype='uint8')
    field[:] = np.array([(128,128,255),(255,146,36),(91,99,105)])[:,None,None,:]
    # The old alternating cross angles differed by a few degrees
    # between stations. Use the middle angle of each group.
    y, x = np.indices((32,40))
    for i, cy in enumerate(CENTRES):
        dx, dy = WIDTH[i], ALONG
        u, v = (x-19.5)/dx, (y-15.5)/dy
        theta = np.deg2rad((10.,10.,57.5,55.)[i])
        c, s = np.cos(theta), np.sin(theta)
        samples = np.zeros((3,*x.shape,3))
        grid = (np.arange(8)-3.5)/8
        for du in grid:
            for dv in grid:
                p, q = (u+du/dx)*(94/4.96), (v+dv/dy)*(94/4.96)
                col = np.floor(111+c*p-s*q).clip(0,221).astype(int)
                row = np.floor(111+s*p+c*q).clip(0,221).astype(int)
                samples += tile[:,row,col]
        normal, orm, color = samples/64
        nx, ny, nz = ((normal-128)/127).transpose(2,0,1)
        r = np.hypot(u,v)
        shoulder = bell((r-4.14)/.42)
        cut = bell((r-4.96)/.37)
        seat = smooth((5.66-r)/.68)
        flat = smooth((4.91-r)/.64)
        # The narrow polished annulus catches light. Keep the recess
        # dark, and leave the mounting sheet undisturbed at the join.
        polish = smooth((color[:,:,0]-62)/37)
        color += (17*polish*flat+12*shoulder-18*cut)[:,:,None]
        orm += np.stack((-41*cut,12*cut-17*shoulder,-17*cut), axis=2)
        sy, sx = np.gradient(.18*flat+.09*shoulder-.23*cut, .64/dy, .64/dx)
        normal = unit(np.stack((c*nx-s*ny-sx,s*nx+c*ny+sy,nz), axis=2))
        top = int(cy)-1081-16
        rect = field[:,top:top+32,8:48]
        mix = seat[None,:,:,None]
        art = np.stack((128+127*normal,orm,color))
        rect[:] = np.rint(rect*(1-mix)+art*mix).clip(0,255).astype('uint8')
    for layer, data in zip(layers,field,strict=True):
        indexed(sheet(a,layer),data,516,1081)


def apply(a, sheet, repack):
    chart(a,repack)
    dies(a,sheet)
