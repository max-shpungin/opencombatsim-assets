"""Prove fully enclosed triangles in rigid, opaque primitives and static batches.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import defaultdict
import numpy as np


GAP = .03  # Millimetres between the removed triangles and every shielding surface.


def shells(ids):
    """Group by exact welded edges and require one reverse for every directed edge."""
    edges = {}
    groups = defaultdict(list)
    roots = list(range(len(ids)))

    def root(i):
        while roots[i] != i:
            roots[i] = roots[roots[i]]
            i = roots[i]
        return i

    for i, (a,b,c) in enumerate(ids.tolist()):
        for u,v in ((a,b),(b,c),(c,a)):
            e = (min(u,v),max(u,v))
            if e in edges:
                roots[root(i)] = root(edges[e])
            else:
                edges[e] = i
    for i in range(len(ids)):
        groups[root(i)].append(i)

    length = int(ids.max())+1
    for faces in groups.values():
        if len(faces)<4:
            continue
        h = ids[faces]
        a,b = h.ravel(), np.roll(h,-1,axis=1).ravel()
        forward = np.sort(a*length+b)
        if np.any(np.diff(forward)==0) or not np.array_equal(forward,np.sort(b*length+a)):
            continue
        yield np.asarray(faces)


def disjoint(a,b):
    """Plane or edge pair separating each triangle pair with at least GAP to spare."""
    x,y = np.roll(a,-1,axis=1)-a, np.roll(b,-1,axis=1)-b
    normals = np.column_stack((np.cross(x[:,0],x[:,1])[:,None],
                               np.cross(y[:,0],y[:,1])[:,None],
                               np.cross(x[:,:,None],y[:,None,:]).reshape(-1,9,3)))
    norm = np.linalg.norm(normals,axis=2,keepdims=True)
    normals /= np.maximum(norm,1.e-12)
    A = normals @ a.transpose(0,2,1)
    B = normals @ b.transpose(0,2,1)
    return ((A.max(2)+GAP<B.min(2)) | (B.max(2)+GAP<A.min(2))).any(1)


def clear_of_surface(candidate, shell, triangles, low, high):
    """Disjoint boxes remove most shell tests. Prove separation of the remaining pairs."""
    for start in range(0,len(candidate),128):
        ids = candidate[start:start+128]
        close = ((low[ids,None] <= high[shell]+GAP) & (high[ids,None]+GAP >= low[shell])).all(2)
        j,k = np.nonzero(close)
        good = np.ones(len(ids),bool)
        for i in range(0,len(j),4096):
            x,y = j[i:i+4096],k[i:i+4096]
            good[x[~disjoint(triangles[ids[x]],triangles[shell[y]])]] = False
        yield from ids[good]


def inside(centres, triangles):
    """Nonzero winding of a closed oriented surface at the triangle centroid.

    With a positive separation proof the entire connected triangle lies in this
    same region. Every route out of this union crosses its kept boundary.
    """
    step = max(1,50000//len(triangles))
    for start in range(0,len(centres),step):
        pos = triangles[None] - centres[start:start+step,None,None,:]
        pos /= np.maximum(np.linalg.norm(pos,axis=3,keepdims=True),1.e-15)
        a,b,c = (pos[:,:,k] for k in range(3))
        sin = (a*np.cross(b,c)).sum(2)
        cos = 1 + (a*b+b*c+c*a).sum(2)
        winding = np.arctan2(sin,cos).sum(1)/(2*np.pi)
        yield from abs(winding-1)<1.e-7


def enclosed(points, indices):
    """Return indices of the shielding and buried triangles in this rigid set."""
    if len(indices)<20:
        return [],[]
    xyz, welded = np.unique(points,axis=0,return_inverse=True)
    ids = welded.reshape(-1)[indices]
    tri = xyz[ids].astype('d')*1000
    lo,hi = tri.min(1),tri.max(1)
    hits = []
    for shell in shells(ids):
        local = tri[shell] - tri[shell].mean(axis=(0,1))
        a,b,c = local.transpose(1,0,2)
        if (a*np.cross(b,c)).sum()<=1.e-6:
            # Only positive, outward facing components can act as shields.
            continue
        bound = (lo[shell].min(0)+GAP,hi[shell].max(0)-GAP)
        possible = ((lo>bound[0]) & (hi<bound[1])).all(1)
        possible[shell] = False
        if not possible.any():
            continue
        clear = list(clear_of_surface(np.flatnonzero(possible),shell,tri,lo,hi))
        if clear:
            mask = list(inside(tri[clear].mean(1),tri[shell]))
            hidden = set(np.array(clear)[mask].tolist())
            if hidden:
                hits.append((set(shell.tolist()),hidden))
    # Every hidden triangle lies strictly inside a DIFFERENT intact solid
    # in the original set. It therefore cannot meet the boundary of
    # their union. A ray from outside hits the retained boundary before any
    # such triangle, even when overlapping solids conceal parts of each other.
    # No iterative test against a shell with an opening is allowed.
    remove = set().union(*(hidden for _,hidden in hits))
    protect = set().union(*(shell for shell,_ in hits)) - remove
    assert bool(remove)==bool(protect)
    assert all(shell.isdisjoint(hidden) for shell,hidden in hits)
    assert not remove & protect
    return sorted(protect),sorted(remove)


def reduce_inside(values, idx, proof=None):
    """Filter the index stream only. Drop orphan vertices preserving all surviving bytes."""
    guard, drop = proof if proof is not None else enclosed(values['POSITION'],idx.reshape(-1,3))
    if not drop:
        return {},values,idx
    target = np.delete(idx.reshape(-1,3),drop,axis=0).reshape(-1)
    keep, remap = np.unique(target,return_inverse=True)
    new = {attr:raw[keep] for attr,raw in values.items()}
    output = remap.astype(idx.dtype).reshape(-1,1)
    assert all(np.array_equal(raw[target],new[attr][output[:,0]]) for attr,raw in values.items())
    assert len(keep)>0 and len(output)>0
    summary = dict(saved=len(drop), removed_vertices=len(values['POSITION'])-len(keep),
                   shielding=len(guard), gap_mm=GAP)
    return summary,new,output
