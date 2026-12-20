"""Installed radar hand controller. Dimensions in its own Blender mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The operator controls and their relative arrangement follow the F-2
inventory and owner view 20. The buried shoulder, sleeve clearances and
axle diameter are a fit to the established envelope.
"""
from math import tau,cos,sin
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from . import hardware_finish as finish
from .switch_hardware import turned


def housing(g,ctrl,sections,stations,start,end,paint):
    """Loft through the same wheel recess and palm profile. On the flat
    lands either side of the recess, run the straight part of each rail
    as one section with its midpoint. The two edges bordering the well
    still match the individual lip and floor samples exactly.
    """
    points=[]
    poses=[]
    faces=[]
    for j,shape in enumerate(sections):
        row={}
        keep=any(q[-1] for q in stations[max(0,j-1):j+2])
        for k,p in enumerate(shape):
            if start<k<end and not keep and 2*k!=start+end:
                continue
            row[k]=len(points)
            points.append(p*1000)
        if poses:
            prev=poses[-1]
            index=-1
            for k in sorted(prev.keys()&row.keys()):
                if index!=-1:
                    ids=[i for i in range(index,k+1) if i in prev]
                    aft=[i for i in range(index,k+1) if i in row]
                    if len(ids)==len(aft):
                        faces.append([prev[index],prev[k],row[k],row[index]])
                    else:
                        # Fan into the shorter rail from the *interior*
                        # of the longer edge. No zero-area end caps.
                        rail,other,cuts=(prev,row,ids) if len(ids)>2 else (row,prev,aft)
                        mid=cuts[len(cuts)//2]
                        faces.append([other[index],rail[mid],other[k]])
                        faces.extend([rail[a],rail[b],other[index if a<mid else k]]
                                     for a,b in zip(cuts,cuts[1:]))
                index=k
            faces.append([row[index],row[0],prev[0],prev[index]])
        poses.append(row)
    end_faces=len(faces)
    faces.append(list(poses[0].values()))
    # An inlaid ACQ legend on the starboard side. Its position is
    # inferred from the red pushbutton in owner_20. Original glyphs.
    rim=list(poses[-1].values())
    x=26.2
    y,z=18.35,24.6
    width,height=10.5,4.5
    label=len(points)
    points.extend(Vector((x,y+i*width,z+j*height)) for i,j in
                  ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)))
    line=rim+list(range(label,label+4))
    outer=list(range(len(rim)))
    square=list(range(len(rim),len(line)))
    _,_,tris,src,_,area=delaunay_2d_cdt([points[k].yz for k in line],[],
                                       [outer[::-1],square],0,1.e-6)
    for tri,banks in zip(tris,area,strict=True):
        if 0 in banks:
            faces.append([line[src[q][0]] for q in tri])
    obj=g.mesh_part(ctrl,'Palm housing',g.ZERO,points,faces,paint)
    mesh=obj.data
    mesh.materials.append(g.HARDWARE)
    layer=mesh.uv_layers.active.data
    letters=0
    for f in mesh.polygons:
        f.use_smooth=f.index<end_faces
        if min(f.vertices)>=label:
            f.material_index=1
            letters+=1
            for i in f.loop_indices:
                p=points[mesh.loops[i].vertex_index]
                layer[i].uv=finish.uv('acq',.5+(p.y-y)/width,.5+(p.z-z)/height)
    assert letters==2
    return obj

def turn(g,parent,name,base,axis,rings,paint,closed=False,finish_top=False):
    """A turned part with one true hollow set of journals."""
    points,faces,bands=turned(rings)
    n=rings[0][0]
    k=rings[-1][0]
    end=len(points)-k
    if closed:
        assert n==k
        for i in range(n):
            j=(i+1)%n
            faces.append((end+i,end+j,j,i))
    elif finish_top:
        faces.append(list(range(end,end+k)))
    body=g.mesh_part(parent,name,base,[axis@p for p in points],faces,paint)
    mesh=body.data
    # Winding follows the radial normal of the leading land.
    if mesh.polygons[0].normal.dot(axis.col[0])<0:mesh.flip_normals()
    return body,points,faces,bands


def acquisition(g,ctrl,bind):
    """One clinched socket with an annular bore and a rounded lip.
    Both the hex flats and retaining rim are physically part of the nut.
    The inboard wall of the housing bears against its unbroken rear foot.
    """
    socket=(25.2,6.,27.)
    ring,_,_,limits=turn(g,ctrl,'ACQ housing',socket,g.SIDE,
        ((6,6.97,.45),(6,6.97,2.18),(20,5.8,2.58),(20,5.8,3.36),
         (20,5.43,3.89),(20,4.38,3.89),(20,4.26,.62)),g.NICKEL)
    m=ring.data
    m.materials.append(g.STEEL)
    m.materials.append(g.DARK)
    for f in m.polygons:
        if f.index<limits[1]:f.material_index=1
        if f.index>=limits[-2]:f.material_index=2
        f.use_smooth=f.index>=limits[1] and abs(f.normal.x)<.95
    red=g.plain('Satin red cap',(.54,.014,.009),.32,.04)
    part,points,_,limits=turn(g,ctrl,'ACQ cap',(27.6,6.,27.),g.SIDE,
        ((20,3.92,.62),(20,3.92,4.01),(20,3.59,4.53),(12,2.33,4.84)),
        red,finish_top=True)
    normals=[]
    for f in part.data.polygons:
        f.use_smooth=True
        for i in f.vertices:
            u,v,h=points[i]
            a=.0 if h<3 else .9 if h<4.1 else 6.2 if h<4.6 else 27.
            normals.append(Vector((a,u,v)).normalized())
    part.data.normals_split_custom_set(normals)
    part['ocs_travel_mm']=-1.8
    bind(part,'radar_acq_btn','momentary','x',0,'0.0,1.0','pushbutton_momentary')


def elevation(g,ctrl,pivot,gray,bind,r):
    """A fixed pin connects both inner walls of the actual wheel well.
    The tooth flanks have sharp edges and roll into a dish at each end.
    """
    turn(g,ctrl,'Elevation shaft',pivot,g.SIDE,
         ((10,1.91,-5.22),(10,1.91,5.22)),g.STEEL)
    n=24
    body,p,_,limits=turn(g,ctrl,'Elevation thumbwheel',pivot,g.SIDE,
        ((12,2.29,-3.6),(n,8.94,-3.6),(n*2,r,-3.),
         (n*2,r,3.),(n,8.94,3.6),(12,2.29,3.6)),gray,closed=True)
    mesh=body.data
    for i in range(12+n,12+5*n):
        if (i-12-n)%2:
            v=mesh.vertices[i]
            v.co.y*=(r-.28)/r
            v.co.z*=(r-.28)/r
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth=(limits[0]<=f.index<limits[1] or limits[2]<=f.index<limits[3])
    bind(body,'radar_elev_wheel','rotary','x',180.,'0.0,1.0','rotary_smooth')


def cursor(g,ctrl,seat,bevel,gray,bind):
    """The two existing lateral and longitudinal pivots carry a nested
    cup and post, respectively. Neither can protrude through the inclined
    bed. The two sleeves keep separate clearances with both axes displaced.
    """
    outer,_,_,bands=turn(g,ctrl,'Slew bush',seat,bevel,
        ((16,7.55,-.23),(16,7.55,1.08),(16,5.92,1.34),(16,5.92,-.23)),g.DARK)
    for f in outer.data.polygons:f.use_smooth=f.index<bands[0] or f.index>=bands[1]
    collar,_,_,bands=turn(g,ctrl,'Slew collar',seat,bevel,
        ((16,5.38,.67),(16,5.38,1.61),(12,3.51,1.91),(12,2.23,1.91),(12,2.23,.67)),
        g.DARK)
    for f in collar.data.polygons:f.use_smooth=f.index<bands[0] or f.index>=bands[-2]
    bind(collar,'radar_tdc_slew_az','axis_lever','y',14.,'0.0,0.5,1.0','axis_mechanical')
    cap,p,_,bands=turn(g,collar,'Slew puck',bevel.col[2]*1.28,bevel,
        ((12,1.78,-.69),(12,1.78,1.3),(20,7.25,1.3),(40,8.,1.96),
         (40,8.,7.06),(20,7.29,7.8),(12,2.9,7.26)),gray,finish_top=True)
    mesh=cap.data
    for i in range(44,124):
        if i%2:
            q=p[i]
            q.x*=.93875
            q.y*=.93875
            mesh.vertices[i].co=(bevel@q)*.001
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth=(bands[1]<=f.index<bands[2] or bands[3]<=f.index<bands[4])
    bind(cap,'radar_tdc_slew_cap','axis_lever','x',14.,'0.0,0.5,1.0','axis_mechanical')


def install(g,ctrl,bind,rings,stations,start,length,paint,centre,bevel,wheel,r):
    housing(g,ctrl,rings,stations,start,start+length-1,paint)
    acquisition(g,ctrl,bind)
    gray=g.plain('Knurled gray aluminum',(.165,.181,.197),.35,.44)
    elevation(g,ctrl,wheel,gray,bind,r)
    cursor(g,ctrl,centre+Vector((12,0,0)),bevel,gray,bind)
