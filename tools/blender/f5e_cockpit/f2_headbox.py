"""Installed improved seat, F variant of Fig 1-70.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, tau

from mathutils import Vector
from .ejection_seat import X, Y, Z, spline, tangents, uv


def hose(b,path,dirs,radius,key,sides,breaks):
    """Transport the hoop frame around the centre line of a formed tube.

    The swages constrain the two end tangents. Each corrugation is a
    complete turn of the chart so the ridge remains concentric on bends.
    """
    across=dirs[0].orthogonal().normalized()
    rings=[]
    previous=dirs[0]
    for p,t in zip(path,dirs):
        across=previous.rotation_difference(t)@across
        across=(across-t*across.dot(t)).normalized()
        up=t.cross(across)
        rings.append([p+radius*(across*cos(k*tau/sides)+up*sin(k*tau/sides))
                      for k in range(sides)])
        previous=t

    # Every rib has a constant pitch even when a bend needs many short
    # chords and the straight run between clamp lands needs only one.
    pitch=[]
    for a,d in zip(breaks,breaks[1:]):
        chord=[(p-q).length for p,q in zip(path[a:d],path[a+1:d+1])]
        total=sum(chord)
        value=0.
        for run in chord:
            pitch.append((value,min(1.,value+run/total)))
            value+=run/total
    def ribs(i,j):
        a,c=i/sides,(i+1)/sides
        h,d=pitch[j]
        return [(a,h),(c,h),(c,d),(a,d)]
    mesh=b.loft(rings,key,coords=ribs if breaks else None)
    # Fit each smooth radial normal to its own centreline. End caps
    # keep the separate plane normal on the far side of the joint.
    for centre,row in zip(path,mesh,strict=True):
        for j in row:
            b.radial[j]=(b.points[j]-centre).normalized()
    return path,dirs


def route(b, knots, count, radius, key, sides=8, start=None, end=None, repeats=0):
    path=spline(knots,count)
    dirs=tangents(path)
    if start is not None:dirs[0]=start
    if end is not None:dirs[-1]=end
    if repeats:assert count%repeats==0
    breaks=list(range(0,count+1,count//repeats)) if repeats else []
    return hose(b,path,dirs,radius,key,sides,breaks)


def piercers(b, foot):
    """The forward cheek rises nearly upright to the rounded chisel.
    Retain the existing crown and blade datums and seat the entire sole
    inside the flat. The aft station has the shorter, fuller heel."""
    b.tag='breaker feet'
    outline=[(-14,-30),(14,-30),(17,-27),(17,20),
             (14,23),(-14,23),(-17,20),(-17,-27)]
    b.panel(foot,X,Y,outline,3.2,'black',.9)
    b.tag='breaker blades'
    if b.rig.seat:
        profile=[(-.6,-26,19.8,4.5),(3,-24,19.4,3.8),
                 (20,-17,19,3.2),(28,-14,18,3.1),
                 (31.8,-10,16,2.95),(33,-5,13,2.7)]
    else:
        profile=[(-.6,-26,19.8,4.5),(3,-23,19.4,4),
                 (22,-4,18.4,3.3),(28,2,18,3.1),
                 (31.8,7.6,16,2.95),(33,11,13.2,2.7)]
    # Two ground facets share a narrow land. Give each facet its own
    # shading normal, with a turned roundover along the leading corner.
    rows=[]
    for z,lo,hi,w in profile:
        edge=min(3.7,.38*(hi-lo))
        rows.append([foot+x*X+y*Y+z*Z for x,y in
                    [(-.55,lo),(.55,lo),(w,lo+edge),(w,hi-.48*edge),
                     (w-.65,hi),(-w+.65,hi),(-w,hi-.48*edge),(-w,lo+edge)]])
    first=len(b.info)
    b.loft(rows,'black',top='steel')
    b.chart=(foot+15*Z,(12,56,38))
    for i in range(first,len(b.info)-2):
        if (i-first)%8 in (0,1,7):
            b.info[i]=(b.tag,True,[uv('steel',*p) for p in b.paint(b.faces[i],'steel')])
            b.ground_edges.update(b.faces[i])
    b.chart=None
    b.tag='breaker screws'
    for x in (-10,10):
        for y in (-23,16):b.stud(foot+x*X+y*Y,Z,3.5,'screw')


def cover(b, side):
    """Fold a narrow cover around the changing widths of the box.
    The fasteners bear on the two wide lands rather than on a corner."""
    b.tag='cheek pressing'
    rows=[]
    for z,x,a,c in [(-42,144.77,-237,-211),(-37,144,-241,-206),
            (-22,136,-244,-206),(8,114,-242,-212),(43,97,-242,-213),
            (84,90.32,-245,-210),(87.5,89.62,-242,-213)]:
        rows.append([Vector((side*(x+dx),y,z)) for dx,y in
                     [(-1,a),(.97,a),(1.94,a+1.12),(1.94,c-1.12),
                      (.97,c),(-1,c)]])
    b.loft(rows,'gull')
    for y in (-236,-218):
        b.stud((side*93.57,y,76),(.987*side*X+.16*Z).normalized(),3.2,'screw')
    b.stud((side*101.37,-227,38),(.9*side*X+.44*Z).normalized(),4.1,'screw')


def harness_ports(b):
    """Backplate, clinched fairlead and formed line. The port photo
    establishes the hardware families. The covered side is a fit to the
    available rear land, not a claim for exact hidden plumbing."""
    b.tag='service casting'
    b.panel((0,-268.6,0),X,Z,[(5,-74),(11,-84),(67,-84),(72,-79),
            (72,-22),(58,-12),(34,-12),(25,-20),(5,-31)],3.65,'gull',1.15)
    for x,z in ((16,-73),(63,-23)):
        b.stud((x,-268.6,z),-Y,3.6,'screw')
    b.tag='fairlead'
    b.lathe((50,-268.6,-42),-Y,[(12,-1),(12,1.4),(10,2.6),(6,3.5)],
            'gull',12,top='black',sides=['black','gull','steel'])
    b.lathe((27,-268.6,-53),-Y,[(9,-.6),(9,3.3),(7.4,4.37)],'black',10)
    b.peg((27,-272,-53),-Y,6.22,3.2,'bronze',6)
    # A short strain-relief bridge above the existing catapult cap.
    b.tag='rear yoke'
    b.panel((0,-269.7,-137),X,Z,[(-46,-7),(-37,-14),(51,-14),(56,-9),
            (56,6),(47,12),(-38,12),(-46,6)],5.2,'gull',1.45)
    for x in (-37,47):b.stud((x,-269.7,-137),-Y,3.6,'screw')
    b.tag='line sockets'
    for x in (-20,22):
        b.peg((x,-269.1,-137),-Y,8.8,4,'steel',6)
    b.tag='braided line'
    route(b,[(50,-270,-42),(50,-274,-43),(48,-275,-53),(38,-275,-78),
             (27,-275,-105),(22,-275,-128),(22,-274,-135),(22,-270,-137)],
          12,4.2,'bronze',8,-Y,Y)
    b.tag='rear elbow'
    route(b,[(27,-273,-53),(27,-276,-55),(25,-276,-67)],
          4,3.35,'bronze',8,-Y,-Z)
    b.peg((24,-276,-65.6),-Z,4.71,8.5,'steel',6)
    b.tag='rear lead'
    route(b,[(24,-276,-69),(22,-276,-79),(-4,-275,-101),(-21,-275,-125),
             (-20,-274,-134),(-20,-270,-137)],10,2.48,'steel',7,start=-Z,end=Y)


def headbox(b):
    b.ground_edges=set()
    for side in (-1,1):
        piercers(b,Vector((side*50,-221,105.5)))
        cover(b,side)
    harness_ports(b)
