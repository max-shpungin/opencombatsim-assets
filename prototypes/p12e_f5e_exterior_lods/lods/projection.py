# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Numerical projection tests for the frozen editor captures.

The area metric is a subpixel union of projected, front-facing GLB triangles.
It measures the geometric footprint of the airframe alone. No depth, lighting
or material simulation is used. Appearance comes only from the UE PNG files.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image
from geometry import TASK, product, unit
from scipy import ndimage
from inspection import inputs, rfu, world_vertices


@lru_cache(maxsize=4)
def aircraft(i):
    return inputs(product(i, TASK))


def projection(frame, points):
    w,h = frame["size"]
    eye = np.array(frame["eye_rfu_mm"])*.001
    forward = unit(np.array(frame["aim_rfu_m"])-eye)
    right = unit(np.cross(forward,[0.,0.,1.]))
    up = np.cross(right,forward)
    assert abs(math.degrees(math.asin(forward[2]))-frame["pitch"]) < .02
    yaw = math.degrees(math.atan2(forward[0],forward[1]))
    assert abs((yaw-frame["yaw"]+180)%360-180) < .001
    f = w*.5/math.tan(math.radians(frame["hfov"]*.5))
    q = (points-eye) @ np.stack([right*f,-up*f,forward],axis=1)
    assert q[...,2].min() > 0.
    return q[...,:2]/q[...,2:] + [w*.5,h*.5]


def projected(frame, i=None, offset=(0.,0.,0.)):
    air,laws,parts = aircraft(frame["lod"] if i is None else i)
    triangles = np.concatenate([p for n,p in world_vertices(air,laws,parts,frame)])
    return projection(frame, rfu(triangles)+offset)


def bounds(t):
    xy = t.reshape(-1,2)
    return np.array([xy.min(0),xy.max(0)])


def size(t):
    lo,hi = bounds(t)
    return (hi-lo).round(3).tolist()


def coverage(tri, origin, extent, scale):
    # Integrate horizontal intersections on a common grid. Difference arrays
    # count each sample only once, including folds and coincident layers.
    w,h = extent*scale
    t = (tri-origin)*scale
    u,v = (t[:,1:]-t[:,:1]).transpose(1,0,2)
    t = t[u[:,0]*v[:,1]-u[:,1]*v[:,0] < 0]
    t = t[np.arange(len(t))[:,None], t[:,:,1].argsort(axis=1)]
    start = np.ceil(t[:,0,1]-.5).astype(int)
    stop = np.ceil(t[:,2,1]-.5).astype(int)
    lengths = stop-start
    ids = np.repeat(np.arange(len(t)), lengths)
    y = np.arange(len(ids)) + (stop-np.cumsum(lengths))[ids]
    a,b,c = t[ids].transpose(1,0,2)
    top = y+.5 < b[:,1]
    def intersect(p,q):
        return p[:,0]+(y+.5-p[:,1])*(q[:,0]-p[:,0])/(q[:,1]-p[:,1])
    mid = np.where(top[:,None],a,c)
    ix = np.ceil(np.stack([intersect(a,c),intersect(mid,b)])-.5).astype(int)
    assert ix.min() >= 0 and ix.max() <= w and y.min() >= 0 and y.max() < h
    a = np.bincount(y*(w+1)+ix.min(0), minlength=(w+1)*h)
    b = np.bincount(y*(w+1)+ix.max(0), minlength=(w+1)*h)
    return np.cumsum((a-b).reshape(h,w+1)[:,:w],axis=1,dtype=np.int32) > 0


def compare(folder, names, frames):
    a,b = [frames[k] for k in names]
    assert a["source"] != b["source"]
    assert all(a[k] == b[k] for k in a.keys() | b.keys() if k not in ("force","lod","source","sha256","span_px"))
    ta,tb = projected(a),projected(b)
    ba,bb = bounds(ta),bounds(tb)
    left,top = lo = np.floor(np.minimum(ba[0],bb[0])).astype(int)-4
    right,bottom = hi = np.ceil(np.maximum(ba[1],bb[1])).astype(int)+4
    assert lo.min()>=0 and (hi < a["size"]).all()
    # At least four samples per axis. Increase resolution for distant aircraft.
    factor = (4,8,16)[a["pair"]-1]
    x,y = [coverage(t,lo,hi-lo,factor) for t in (ta,tb)]
    overlap = np.count_nonzero(x & y) / np.count_nonzero(x | y)
    # Two-sided distance *to the other footprint*, sampled on each contour.
    # A single tiny missing spoke or vent should count by its width, not by
    # the distance to the next hole in the other silhouette.
    def distance(first, second):
        edge = first ^ ndimage.binary_erosion(first)
        return ndimage.distance_transform_edt(~second)[edge]
    delta = np.concatenate([distance(x,y),distance(y,x)])/factor
    # Report *actual* UE output deltas independently of the area calculation.
    # A wheel or gauge may occlude the surface. No lighting correction.
    def pixels(name):
        with Image.open(folder/(name+".png")) as im:
            return np.asarray(im.convert("RGB"), dtype=np.uint8)[top:bottom,left:right].astype(np.float32)
    all_px = (x|y).reshape(bottom-top,factor,right-left,factor).any(axis=(1,3))
    rgb = np.abs(pixels(names[0])-pixels(names[1]))
    assert rgb[all_px].mean() > 0
    interior = ndimage.binary_erosion(all_px)
    return dict(pair=a["pair"], view=a["view"], frames=names, meters=a["range_m"], screen=a["screen"],
                sample_grid=factor, size_px=[size(ta),size(tb)], rect=[int(v) for v in (*lo,*hi)],
                max_edge_of_box_px=float(np.abs(ba-bb).max()), iou_pct=round(overlap*100,4),
                contour_p95_px=float(np.percentile(delta,95)), contour_max_px=float(delta.max()),
                mean_abs_rgb_8bit=round(float(rgb[all_px].mean()),4),
                interior_mean_abs_rgb_8bit=round(float(rgb[interior].mean()),4),
                p95_abs_rgb_8bit=float(np.percentile(rgb[all_px],95)),
                pixels_changed_32=int(np.count_nonzero(rgb[all_px].max(1)>32)),
                area_pixels=int(all_px.sum()))
