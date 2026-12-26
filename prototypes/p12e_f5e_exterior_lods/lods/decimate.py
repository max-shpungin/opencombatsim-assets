# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Endpoint quadrics for the P-12e kit, ported from our LOD0 collapse49.

Use ordinary binary64 operations in a fixed order. The heap operates on
welded positions, but each triangle corner can move to a different normal
and UV wedge at the surviving endpoint. No native module is required.
"""
from heapq import heappush, heappop
from math import sqrt

CHARTS = frozenset((9, 77, 22, 78, 79, 21, 62))


def sub(a,b):
    return a[0]-b[0], a[1]-b[1], a[2]-b[2]


def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]


def cross(a,b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def length(v):
    return sqrt(dot(v,v))


def direction(v):
    scale = 1./max(length(v),1.e-30)
    return v[0]*scale, v[1]*scale, v[2]*scale


def plane(n, origin, weight):
    x,y,z = n
    w = -dot(origin,n)
    return (x*x*weight, y*x*weight*2., y*y*weight, z*x*weight*2., z*y*weight*2.,
            z*z*weight, w*x*weight*2., w*y*weight*2., w*z*weight*2., w*w*weight)


def add(q, delta):
    for i in range(10):
        q[i] += delta[i]


def value(q, point):
    x,y,z = point
    return (x*(x*q[0]+y*q[1]+z*q[3]+q[6]) + y*(y*q[2]+z*q[4]+q[7])
            + z*(z*q[5]+q[8]) + q[9])


class Reducer:
    def __init__(self, points, faces, corners, finish, locked, seam, quality, strict):
        nv,nf = len(points),len(faces)
        scale = 1./nv
        raw = points.tolist()
        # Normal summation, independent of Python's version-specific sum().
        center = [0.,0.,0.]
        for p in raw:
            for j in range(3):
                center[j] += p[j]*scale
        self.p = [sub(p,center) for p in raw]
        self.faces = faces.tolist()
        self.fn = []
        self.incident = [[] for _ in range(nv)]
        self.quad = [[0.]*10 for _ in range(nv)]
        self.corner = [[j,j+1,j+2] for j in range(0,3*nf,3)]
        self.normals = corners[:,:,3:6].reshape(-1,3).tolist()
        self.uv = corners[:,:,6:8].reshape(-1,2).tolist()
        self.mat = finish.tolist()
        self.locks = locked.tolist()
        self.boundary = [False]*nv
        self.version = [0]*nv
        self.strict = strict
        self.quality = quality
        self.pending = {}
        self.queue = []
        self.count = nf
        for fi,face in enumerate(self.faces):
            a,b,c = (self.p[v] for v in face)
            raw = cross(sub(b,a),sub(c,a))
            n = direction(raw)
            self.fn.append(n)
            delta = plane(n,a,sqrt(length(raw)))
            for v in face:
                self.incident[v].append(fi)
                add(self.quad[v],delta)
        self.adj = [self.neighbors(i) for i in range(nv)]
        self.boundaries(seam)

    def neighbors(self, a):
        return {j for f in self.incident[a] for j in self.faces[f] if j != a}

    def boundaries(self, seam):
        # A border cannot collapse into the interior. Add a side plane at
        # each genuine edge, crease, finish transition, and UV island cut.
        for a,ring in enumerate(self.incident):
            for k in ring:
                i = self.faces[k].index(a)
                b = self.faces[k][(i+1)%3]
                other = next((j for j in ring if j!=k and b in self.faces[j]),None)
                weight = 0.
                if other is None:
                    self.boundary[a] = self.boundary[b] = True
                    weight = 1.+4.*seam
                elif self.mat[other] != self.mat[k]:
                    weight = seam
                elif dot(self.fn[k],self.fn[other]) < .63:
                    weight = .56*seam
                else:
                    u = self.uv[self.corner[k][i]]
                    v = self.uv[self.corner[other][self.faces[other].index(a)]]
                    if abs(u[0]-v[0])+abs(u[1]-v[1]) > .003:
                        weight = .18*seam
                if weight:
                    edge = sub(self.p[b],self.p[a])
                    n = direction(cross(self.fn[k],edge))
                    delta = plane(n,self.p[a],weight*length(edge))
                    add(self.quad[a],delta)
                    add(self.quad[b],delta)

    def offer(self,a,b):
        if self.locks[a] or a==b or self.boundary[a] and not self.boundary[b]:
            return
        # Queue each live directed edge only once per endpoint version.
        # A popped but rejected edge may be proposed again by its neighbors.
        ver = self.version[a],self.version[b]
        if self.pending.get((a,b)) == ver:
            return
        self.pending[a,b] = ver
        p = self.p[b]
        cost = max(0.,value(self.quad[a],p)+value(self.quad[b],p))
        span = length(sub(self.p[a],p))
        variation = 0.
        for k in self.incident[a]:
            face = self.faces[k]
            if b in face:
                ns = self.normals
                cv = self.corner[k]
                variation = max(variation,1.-dot(ns[cv[face.index(b)]],ns[cv[face.index(a)]]))
        cost += span*span*span*(self.quality+variation*.001)
        heappush(self.queue,(cost,a,b,ver))

    def wedge(self,fi,i,b):
        a = self.faces[fi][i]
        u = self.corner[fi][i]
        x,y = self.uv[u]
        best,hit = -1.e30,-1
        for k in self.incident[b]:
            if self.mat[fi] != self.mat[k]:
                continue
            face = self.faces[k]
            target = self.corner[k][face.index(b)]
            r,s = self.uv[target]
            du,dv = x-r,y-s
            score = dot(self.normals[target],self.normals[u])-(du*du+dv*dv)*(8. if self.strict else 2.)
            if a in face:
                score += .005
                if self.corner[k][face.index(a)] == u:
                    score += .1
            if score > best:
                best,hit = score,target
        return -1 if best < -.25 else hit

    def valid(self,a,b):
        src,dst = self.incident[a],self.incident[b]
        if self.locks[a] or min(len(src),len(dst))<2 or len(src)+len(dst)<=6:
            return None
        common = [self.faces[k] for k in src if b in self.faces[k]]
        if not common or len(common)>2 or (self.boundary[a] and len(common)!=1):
            return None
        na,nb = self.adj[a],self.adj[b]
        if (len(na)==len(nb)==3 and len(common)==2) or len(na)+len(nb)>85:
            return None
        if (na & nb).difference(*common):
            return None
        moves = []
        strict = self.strict
        p,q = self.p[a],self.p[b]
        for k in src:
            face,cv = self.faces[k],self.corner[k]
            if b in face:
                moves.append(-1)
                continue
            i = face.index(a)
            j,h = (i+1)%3,(i+2)%3
            u,v = self.p[face[j]],self.p[face[h]]
            uq,vq = sub(u,q),sub(v,q)
            w = cross(uq,vq)
            area = length(w)
            span = max(length(sub(u,v)),length(uq),length(vq))
            # Keep ten microns of altitude through static import.
            if area < 1.e-5*span or dot(w,self.fn[k]) < (.22+strict*.19)*area:
                return None
            prev = cross(sub(u,p),sub(v,p))
            if dot(w,prev) < (.11+strict*.15)*area*length(prev):
                return None
            hit = self.wedge(k,i,b)
            chart = self.mat[k] in CHARTS
            if hit >= 0:
                if chart or (strict==2 and self.mat[k] in (34,16)):
                    r,s = self.uv[cv[j]],self.uv[cv[h]]
                    def determinant(idx):
                        x,y = self.uv[idx]
                        return (r[0]-x)*(s[1]-y)-(r[1]-y)*(s[0]-x)
                    before,after = determinant(cv[i]),determinant(hit)
                    ratio = (after/before)*(length(prev)/area) if before else 0.
                    limit = (10.,5.,2.5)[strict]
                    if not 1./limit <= ratio <= limit or abs(after)<1.e-13:
                        if strict:
                            return None
                        hit = -1
                if self.mat[k]==42 and strict==2:
                    # Rolled lip. Never span the turn with a face whose
                    # shading normal points into the opposite hemisphere.
                    n,r,s = self.normals[hit],self.normals[cv[j]],self.normals[cv[h]]
                    if min(dot(n,w),dot(r,w),dot(s,w))<.53*area or min(dot(n,r),dot(n,s))<.42:
                        return None
                if hit>=0 and dot(self.normals[hit],self.normals[cv[i]]) < (.38 if strict else .05):
                    hit = -1
            if strict and chart and hit<0:
                return None
            moves.append(hit)
        return moves

    def contract(self,a,b,moves):
        affected = self.adj[a]
        for k,hit in zip(self.incident[a],moves,strict=True):
            face = self.faces[k]
            if b in face:
                for v in face:
                    if v!=a:
                        self.incident[v].remove(k)
                self.faces[k] = None
                self.count -= 1
            else:
                j = face.index(a)
                face[j] = b
                if hit>=0:
                    self.corner[k][j] = hit
                self.incident[b].append(k)
        self.incident[a].clear()
        self.adj[a] = set()
        self.version[a] += 1
        self.version[b] += 1
        self.locks[a] = True
        add(self.quad[b],self.quad[a])
        for j in affected:
            self.adj[j] = self.neighbors(j)
        for j in self.adj[b]:
            self.offer(b,j)
            self.offer(j,b)
        for j in affected:
            if j!=b:
                for k in self.adj[j]:
                    if k!=b:
                        self.offer(j,k)

    def run(self,target):
        for a,ring in enumerate(self.adj):
            for b in ring:
                self.offer(a,b)
        while self.count>target and self.queue:
            _,a,b,ver = heappop(self.queue)
            if ver!=(self.version[a],self.version[b]):
                continue
            del self.pending[a,b]
            moves = self.valid(a,b)
            if moves is not None:
                self.contract(a,b,moves)
        return [i for i,f in enumerate(self.faces) if f is not None]
