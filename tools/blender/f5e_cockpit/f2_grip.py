"""Handed cut panels in the two-seat installation's evaluated B-8 moulding.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The 11 degree cant, 36 by 44 barrel and 171.5 height follow MS25451.
The two differently raked dies, thumb swell and heel are visual fits to
the local B-8 close-ups. All dimensions in this file are millimetres.
"""
from math import cos, sin, pi
from mathutils import Vector
from .b8_stick import BASE, SLOPE


def _paint(grip, face):
    """Project over the best pair of axes on the crown and the heel.

    Returning the two upper bosses to a single top projection makes the
    upright outside of each boss vanish in a half-precision tangent chart.
    A common mm pitch keeps the finish even across changes of direction.
    """
    pts = [grip.points[i] - BASE for i in face]
    normal = sum(((p-pts[0]).cross(q-pts[0]) for p,q in zip(pts[1:],pts[2:])), Vector())
    axis = max(range(3),key=lambda k: abs(normal[k]))
    a,b = (axis+1)%3,(axis+2)%3
    # Break only at the edges of a 14 mm repeat. The sampled region
    # remains inside the plain phenolic tile, including the corner seam.
    centre = sum(pts,Vector())/len(pts)
    x,y = (round(centre[k]/14)*14 for k in (a,b))
    grip.face(face,'bakelite',[(.5+(p[a]-x)/33,.5+(p[b]-y)/33) for p in pts])


def checkering(grip,mesh,mapping,uv,points,sides,courses):
    """Replace two complete patches with fitted inserts and stepped reveals.

    Locate the rectangular part of the subdivided cage by its unwrapped
    control coordinates. Retain the exact outer loops including at the
    rounded corners. No decal or second surface over the centre.
    """
    assert (sides,courses)==(24,26)
    grid = {p:(round(u*sides)%sides,round(attr.vector.z*courses))
            for (u,_),attr,p in zip(uv,mapping,points)}
    index = {ij:p for p,ij in grid.items() if ij[1]<=21}
    # Visible checks start behind the shelf on the port face. The broader
    # opposite insert comes right around under the ball of the thumb.
    fields = ((4,10,11,19),(14,21,11,19))
    panel,body = [],[]
    for poly in mesh.polygons:
        f = [points[i] for i in poly.vertices]
        if any(all(a<=grid[i][0]<=b and low<=grid[i][1]<=high for i in f)
               for a,b,low,high in fields):
            panel.append(f)
        else:
            body.append(f)
    assert len(panel)==104
    # Make the upper margin run up toward the palm. Ease the two outer
    # columns into the neighbouring knuckles instead of shearing the rim.
    for (i,j),p in index.items():
        if j<10:
            # The support under the little finger is a flat flange with
            # a rolled edge (6147 and owner 02). Control points alone
            # round it back into the palm as the cage is subdivided.
            q=grip.points[p]
            x,y,z=q-BASE
            if 16<z<35 and x>18.:
                t=min(1.,(x-18.)/5.1)
                t=t*t*(3.-2.*t)
                shelf=min(1.,max(0.,(x-18.)/11.))
                q.x+=2.41*shelf
                q.y+=t*(.21*(y+.53)-1.12)
                q.z+=t*(.61*(24.88-z)-.85*shelf+.043*y)
            continue
        s = min(i,24-i)
        # Two finger saddles below the trigger. Work only on the smooth
        # forward strip, leaving the stamped perimeter and checkering
        # untouched. The seven stations follow the -1 side elevation.
        if s<4 and 10<=j<=16:
            amount=(1.11,-3.17,2.46,-3.84,2.1,-1.55,-.35)[j-10]
            weight=(1.,.9,.53,.19)[s]
            grip.points[p].y+=amount*weight
        if s<3 or s>11:
            continue
        a = max(-1,min(1,(s-6.6)/3.4))
        dz = (7*a-3.1)*max(0,1-abs(j-19)/5)
        dz += (1.1*a+.85)*max(0,1-abs(j-11)/3)
        if s in (3,11):
            dz *= .32
        grip.points[p] += dz*Vector((0,SLOPE,1))
    inner, paint = {},{}
    for start,end,bottom,top in fields:
        corners = ((start,bottom),(end,bottom),(end,top),(start,top))
        loop = []
        for (u,v),(m,n) in zip(corners,corners[1:]+corners[:1]):
            size = abs(m-u)+abs(n-v)
            loop.extend(index[u+i*(m-u)//size,v+i*(n-v)//size] for i in range(size))
        for i in loop:
            u,v = grid[i]
            if (u,v) in corners:
                du,dv = 1 if u==start else -1,1 if v==bottom else -1
                grip.points[i] = grip.points[i].lerp(grip.points[index[u+du,v]],.39)
                grip.points[i] = grip.points[i].lerp(grip.points[index[u,v+dv]],.28)
        mid = (start+end)*.5
        for v in range(bottom,top+1):
            for u in range(start,end+1):
                i = index[u,v]
                p = grip.points[i]
                outward = Vector((-sin(pi*u/12),cos(pi*u/12),-SLOPE*cos(pi*u/12))).normalized()
                q = p-.52*outward
                if i in loop:
                    if u in (start,end):
                        q += .6*(grip.points[index[u+(1 if u==start else -1),v]]-p).normalized()
                    if v in (bottom,top):
                        q += .6*(grip.points[index[u,v+(1 if v==bottom else -1)]]-p).normalized()
                    # Rim is an extension of the shell and turns down into
                    # a distinct black line around the stamped panel.
                    grip.points[i] += .17*outward
                    inner[i], = grip.ring([q])
                else:
                    grip.points[i] = q
                    inner[i] = i
                x = (20 + (u-mid)*4.95)/128
                paint[i] = (x,(q.z-BASE.z)/160)
        for i,j in zip(loop,loop[1:]+loop[:1]):
            grip.face([i,j,inner[j],inner[i]],'race',[(0,0),(1,0),(1,.15),(0,.15)],False)
    for f in panel:
        grip.face([inner[i] for i in f],'shell',[paint[i] for i in f])
    for f in body:
        # Two 64 mm half-wraps in the bare portion of the sheet. Keep the
        # raised mould line at the join down the centre of the backstrap.
        s = [grid[i][0] for i in f]
        if max(grid[i][1] for i in f)<=24:
            angles = [u if min(s)<12 and max(s)<=12 else 24-u if u else 0 for u in s]
            grip.face(f,'shell',[(.375+u/24,(grip.points[i].z-BASE.z)/160) for u,i in zip(angles,f)])
        else:
            _paint(grip,f)
