# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5F canopy inner brows in RFU mm. Leave the glass and seal joints as fitted.

The lands follow tub_canopy_pedals.arch and f2_canopy. Brackets and the
overhead grip in f2_mirrors bear on straight chords. The small tool radii
and crown heights are estimates. Retain the installed fastener pitches.
"""
import numpy as np

from quadrants import Batch
from sill_fit import surface
from structure import SHELL, gltf, rfu, unit


# Fore/aft station, ellipse breadth and rise, from one seal to the next.
PILOT = ((530,415,375),(531,403,361),(536,399,358),(548,399,358),(548,401,360))
REAR = ((-875,405,391.7219),(-871,399,386.7219),
        (-857,399,386.7219),(-855,405,391.7219))
FIXED = ((559,401,360),(566,392,349),(582,392,349),(585,398,354))
STEP = np.pi/40
SUB = 4
U = np.arange(4*SUB,36*SUB+1)/SUB
MIRROR = (8,9,30,31)


def ring(v,sill,profile,flats):
    """Locate each original vertex by station. Preserve its exact float."""
    y,w,h = profile
    k = np.rint(np.arctan2((v[:,2]-sill)/h,v[:,0]/w)/STEP)

    def points(t):
        return np.c_[w*np.cos(t*STEP),np.full(len(t),y),sill+h*np.sin(t*STEP)]

    select = (k>=4)&(k<=36)&(abs(v-points(k)).max(1)<.001)
    knots,ids = np.unique(k[select],return_index=True)
    assert np.array_equal(knots,U[::SUB])
    old = v[select][ids]
    p = points(U)
    p[::SUB] = old
    for i in flats:
        start = (i-4)*SUB
        p[start:start+SUB+1] = np.linspace(old[i-4],old[i-3],SUB+1)
    angle = U*STEP
    tangent = unit(np.c_[-w*np.sin(angle),np.zeros_like(U),h*np.cos(angle)])
    return select,p,tangent


def ribbon(p,q,n,m,left,right,land):
    # Single coarse metal edge on the glazing side of each joint. Fan
    # to four segments per bay without adding vertices to the seal seam.
    i = np.arange(len(U))
    if left or right:
        if right:
            p,q,n,m = q,p,m,n
        j = i[::SUB][:-1]
        faces = []
        for k in j:
            a = k+len(U)
            faces.extend([[k,a,a+1],[k,a+1,a+2],[k,a+2,k+4],
                          [k+4,a+2,a+3],[k+4,a+3,a+4]])
    else:
        j = i[:-1]
        faces = np.vstack((np.c_[j,j+1,j+1+len(U)],np.c_[j,j+1+len(U),j+len(U)]))
    v = np.vstack((p,q))
    nrm = np.vstack((n,m))
    tri = np.array(faces)
    # The tiny rolled edges die out at the unchanged lower side mouldings.
    a,b,c = v[tri].transpose(1,0,2)
    tri = tri[np.linalg.norm(np.cross(b-a,c-a),axis=1)>.0001]
    if land in ('clamp','grip'):
        # Reuse bare enamel between two old painted heads, with a new
        # island every fourth bay to keep half precision UVs well apart.
        x,y,w = (1074,1140,5) if land=='clamp' else (544,1356,20)
        g = tri%len(U)
        near = g.min(1)//16
        rows,back = np.unique(np.c_[tri.ravel(),np.repeat(near,3)],axis=0,return_inverse=True)
        idx,island = rows.T
        t = np.c_[x+w*np.where(idx>=len(U),1,-1),y+4*(idx%len(U)-16*island-8)]
        return surface(v[idx],nrm[idx],t,back.reshape(-1,3))
    x = 128 if land=='gray' else 384
    t = np.vstack([np.c_[np.full(len(U),x+d),248-6*U] for d in (-20,20)])
    ids,back = np.unique(tri,return_inverse=True)
    return surface(v[ids],nrm[ids],t[ids],back.reshape(-1,3))


def sweep(b,v,profile,sill,flats):
    sel,p,d = zip(*(ring(v,sill,row,flats) for row in profile))
    for i,(x,y) in enumerate(zip(sel,sel[1:])):
        mask = (x|y)[b.f].all(1)
        # The old hidden-face pass omitted some of the forward return.
        assert mask.sum()==64 or (profile==FIXED and i==2 and 58<=mask.sum()<64)
        assert b.keep[mask].all()
        b.keep[mask] = False

    # Local tangents and longitudinal chamfers. Keep the two paint
    # transitions tangent through each roll without softening the flats.
    dark = 'gray' if profile==REAR else 'black'
    rows = [(p[0],unit(np.cross(d[0],p[1]-p[0])),dark)]
    band = len(profile)-3
    for i in range(1,len(p)-1):
        u,w = unit(p[i]-p[i-1]),unit(p[i+1]-p[i])
        incoming,outgoing = unit(np.cross(d[i],u)),unit(np.cross(d[i],w))
        coating = dark
        if i==band+1 and profile!=FIXED:
            coating = 'grip' if profile==REAR else 'clamp'
        r = np.minimum(1,np.minimum(U-4,36-U))[:,None]*.65
        if flats:
            # Clamps bear almost to the edge of the strip.
            distance = np.min([np.maximum(0,abs(U-(j+.5))-.5) for j in flats],axis=0)
            r *= np.minimum(1,distance[:,None]*2)
        rows.extend([(p[i]-r*u,incoming,coating),
                     (p[i]+.25*r*(w-u),unit(incoming+outgoing),dark),
                     (p[i]+r*w,outgoing,dark)])
    rows.append((p[-1],unit(np.cross(d[-1],p[-1]-p[-2])),dark))
    for i,((x,n,_),(y,m,coat)) in enumerate(zip(rows,rows[1:])):
        yield ribbon(x,y,n,m,i==0,i==len(rows)-2,coat)


def fastener(profile,sill,land,k,phase):
    """Shallow cross-drive head. Its skirt enters the painted land 0.12 mm."""
    (y,w,h),(end,_,_) = profile[-3:-1]
    a = STEP*k
    c,s = np.cos(a),np.sin(a)
    centre = np.array([w*c,(y+end)/2,sill+h*s])
    along = unit(np.array([-w*s,0,h*c]))
    axis = np.cross(along,[0,1,0])
    count = 24
    j = np.arange(count)
    angle = j*2*np.pi/count
    radial = np.cos(angle[:,None])*along+np.sin(angle[:,None])*[0,1,0]
    xy = np.c_[np.cos(angle+phase),np.sin(angle+phase)]
    local = land[abs(U-k)<=1]-centre
    points,normals,uv = [[centre+.41*axis]],[[axis]],[[[1928,696]]]
    k = (j+1)%count
    faces = [np.c_[j*0,j+1,k+1]]
    # Central face, turned edge, narrow retaining shoulder, buried skirt.
    for i,(r,z,dr,t) in enumerate(((2.95,.31,.075,76),(3.39,.205,.47,88),
                                   (3.57,.065,.83,98),(3.83,-.12,1.25,111))):
        # Work the shoulder to the local surface, including the two
        # fasteners which straddle the ends of mirror bracket flats.
        fit = np.interp(r*radial@along,local@along,local@axis)
        height = z+fit*(0,.5,1,1)[i]
        points.append(centre+height[:,None]*axis+r*radial)
        normals.append(unit(axis+dr*radial))
        uv.append([1928,696]+xy*t)
        if i:
            u,v = j+1+(i-1)*count,k+1+(i-1)*count
            faces += [np.c_[u,v,v+count],np.c_[u,v+count,u+count]]
    return surface(np.vstack(points),np.vstack(normals),np.vstack(uv),np.vstack(faces))


def apply(a,sheet,repack):
    # Keep the bearing chords of the compass, both pairs of mirrors and
    # the rear handhold. Do not place drives under the attached fittings.
    for name,base,profile,sill,flats,heads in (
        ('PilotCanopy_Frame',[0,-776,-36],PILOT,-218,MIRROR,np.arange(5,36,2.5)),
        ('InstructorCanopy_Frame',[0,-2114,-76],REAR,-88,MIRROR+(17,18,21,22),
         (4.51,6.67,10.95,13.07,15.18,19.39,23.72,25.83,27.95,32.21,34.36)),
        ('WindscreenBow_Front',[0,0,0],FIXED,-218,tuple(range(13,18)),()),
    ):
        b = Batch(a,(name,SHELL))
        assert len(b.runs)==1
        v = rfu(b.v)+base
        parts = list(sweep(b,v,profile,sill,flats))
        land = ring(v,sill,profile[-3],flats)[1]
        parts.extend(fastener(profile,sill,land,k,.18+.77*(i%2)) for i,k in enumerate(heads))
        for p,n,t,f in parts:
            b.add(0,(gltf(p-base),gltf(n),t,f))
        b.end()
