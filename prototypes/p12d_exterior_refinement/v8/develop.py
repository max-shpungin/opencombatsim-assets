# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Close collapsed mapping on edge returns before glTF export, in the source mesh."""
import bmesh
import json
import numpy as np
from collections import Counter


def read(prop,attr,n=1,dtype=np.float32):
    dst=np.empty(len(prop)*n,dtype=dtype)
    prop.foreach_get(attr,dst)
    return dst.reshape((-1,n)) if n>1 else dst


def projection(points,axis):
    """Per-face box projection with a consistent positive Jacobian."""
    rows=np.arange(len(points))
    ab=points[rows,(axis+1)%3]
    cd=points[rows,(axis+2)%3]
    return np.column_stack((ab,cd))


def muzzle_edges(mesh):
    # The bisected rings under the two deflector journals contain tiny
    # offcuts. Collapse short edges within this local sheet, retaining
    # its materials. The motion itself is tested after the operation.
    bm=bmesh.new()
    bm.from_mesh(mesh)
    count=0
    for _ in range(6):
        tiny=[]
        for e in bm.edges:
            a,b=e.verts
            if not 4.34<a.co.y<5.18:continue
            if not (.284<abs(a.co.x)<.36 or .148<abs(a.co.x)<.16):continue
            if e.calc_length()<.000111:tiny.append(e)
        if not tiny:break
        used=set()
        target={}
        for e in sorted(tiny,key=lambda e:e.calc_length()):
            a,b=e.verts
            if a in used or b in used:continue
            if a.is_boundary and not b.is_boundary:a,b=b,a
            used.update([a,b])
            target[a]=b
        count+=len(target)
        bmesh.ops.weld_verts(bm,targetmap=target)
    # Edge flip in a coplanar pair when an angle is effectively straight.
    for f in list(bm.faces):
        if not f.is_valid or len(f.verts)!=3 or f.calc_area()>6e-9:continue
        longest=max(f.edges,key=lambda e:e.calc_length())
        if longest.calc_length()<.02 or len(longest.link_faces)!=2:continue
        if not all(len(g.verts)==3 and f.material_index==g.material_index for g in longest.link_faces):continue
        if longest.calc_face_angle(0)>.005:continue
        bmesh.ops.beautify_fill(bm,faces=list(longest.link_faces),edges=[longest],method='AREA')
    # Two boolean quads have a straight-through vertex on the muzzle
    # return. Pick the diagonal through it explicitly to avoid exporting
    # a third point nearly on the same line in the engine's Mikk pass.
    for f in list(bm.faces):
        if len(f.verts)!=4 or not 5.08<f.calc_center_median().y<5.15:continue
        if not .313<abs(f.calc_center_median().x)<.339:continue
        vs=list(f.verts)
        for i,v in enumerate(vs):
            d=(v.co-vs[i-1].co).normalized()
            e=(vs[(i+1)%4].co-v.co).normalized()
            if (d-e).length<.0004:
                bmesh.utils.face_split(f,v,vs[(i+2)%4])
                count+=1
                break
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return count


def clean(obj):
    mesh=obj.data
    counts=Counter()
    if obj.name=='Airframe':counts['journal_offcuts']=muzzle_edges(mesh)
    mesh.calc_loop_triangles()
    pts=read(mesh.vertices,'co',3).astype(float)
    tris=read(mesh.loop_triangles,'vertices',3,np.int32)
    p,q,r=pts[tris].transpose(1,0,2)
    bad=np.nonzero(np.linalg.norm(np.cross(q-p,r-p),axis=1)<1.e-12)[0]
    if len(bad):
        # Validate in source space. Split only the affected n-gons, keeping
        # their nonzero pieces, custom corner normals and UVs intact.
        indices={mesh.loop_triangles[i].polygon_index for i in bad}
        bm=bmesh.new()
        bm.from_mesh(mesh)
        ngons=[f for f in bm.faces if f.index in indices and len(f.verts)>3]
        if ngons:bmesh.ops.triangulate(bm,faces=ngons)
        def vanished(f):
            if len(f.verts)!=3:return False
            a,b,c=(v.co for v in f.verts)
            return (b-a).cross(c-a).length<1.e-12
        zero=[f for f in bm.faces if vanished(f)]
        counts['zero_area']+=len(zero)
        bmesh.ops.delete(bm,geom=zero,context='FACES')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.calc_loop_triangles()
        pts=read(mesh.vertices,'co',3).astype(float)
    if not mesh.uv_layers.active:
        mesh.uv_layers.new()
    layer=mesh.uv_layers.active.uv
    uv=read(layer,'vector',2).astype(float)
    index=read(mesh.loops,'vertex_index',dtype=np.int32)
    pos=pts[index]
    tri=read(mesh.loop_triangles,'loops',3,np.int32)
    a,b,c=uv[tri].transpose(1,0,2)
    x,y=(b-a).T
    u,v=(c-a).T
    # Match the actual single precision conversion of V to glTF space.
    mask=abs(x*v-y*u)<2.1e-12
    gl=uv.astype(np.float32)
    gl[:,1]=1.-gl[:,1]
    a,b,c=gl[tri].transpose(1,0,2).astype(float)
    x,y=(b-a).T
    u,v=(c-a).T
    mask|=abs(x*v-y*u)<2.1e-12
    mat=read(mesh.polygons,'material_index',dtype=np.int32)
    total=read(mesh.polygons,'loop_total',dtype=np.int32)
    normals=read(mesh.polygons,'normal',3)
    needs=np.zeros(len(mesh.polygons),dtype=bool)
    needs[read(mesh.loop_triangles,'polygon_index',dtype=np.int32)[mask]]=True
    sel=np.repeat(needs,total)
    axis=np.repeat(np.abs(normals).argmax(axis=1),total)
    xx=projection(pos,axis)
    shaders=np.repeat(mat,total)
    for i,m in enumerate(mesh.materials):
        if not m:continue
        ids=(shaders==i)
        k=m.name
        if k=='OCS_CANOPY_GLASS':
            assert not sel[ids].any()
            continue
        # Keep all non-collapsed painted regions, including intentional
        # chips, and project plain untextured fittings by surface direction.
        mapped=m.use_nodes and any(n.type=='TEX_IMAGE' for n in m.node_tree.nodes)
        if not mapped:
            if sel[ids].any():
                uv[ids]=.5+.26*xx[ids]+.036*axis[ids,None]
                counts['untextured_loops']+=int(ids.sum())
            continue
        ix=sel&ids
        if not ix.any():continue
        counts[k]+=int(ix.sum())
        # The return above the rudder doubles back through the same fin
        # coordinates. Develop the tip into its own plain painted land.
        if k=='Weathered alloy':
            if obj.name=='VerticalFin':
                uv[ix,0]=(1910+670*pos[ix,0])/4096
                uv[ix,1]=1.-(1082+252*(4.-pos[ix,2])+110*(pos[ix,1]+5.4))/4096
            elif obj.name=='Rudder':
                uv[ix,0]+=.154*pos[ix,0]
            elif obj.name.startswith('Diverter'):
                uv[ix]=np.array((1912/4096,1-1044/4096))+.060*(xx[ix]-xx[ix].mean(0))
            else:
                raise ValueError((obj.name,k))
        elif k=='Cold_Quadrant_Color':
            # Rolled edge on a narrow cream-coloured witness strip.
            uv[ix,0]=.961+.24*(pos[ix,0]+.33)
            uv[ix,1]=.041+.24*(pos[ix,2]+.283)
        elif k=='Northrop | Improved seat':
            # Unfold the lower pan in its own four-sided fabric island.
            uv[ix,0]=.25+1.25*pos[ix,0]
            uv[ix,1]=.75+1.43*(pos[ix,1]-.15)
        else:
            # Local tangent frame around the shared equipment chip.
            # Each planar side occupies only a few texels on its parent patch.
            start=read(mesh.polygons,'loop_start',dtype=np.int32)
            for j in np.nonzero(needs&(mat==i))[0]:
                item=slice(start[j],start[j]+total[j])
                centre=uv[item].mean(0)
                chart=xx[item]-xx[item].mean(0)
                uv[item]=centre+chart*min(.21,.006/(np.abs(chart).max()+1e-7))
    layer.foreach_set('vector',np.ascontiguousarray(uv.ravel(),dtype=np.float32))
    mesh.update()
    return counts


def prepare(objs,path):
    record={}
    for obj in objs:
        if obj.type=='MESH':
            counts=clean(obj)
            if counts:record[obj.name]=counts
    (path/'development.json').write_text(json.dumps(record,indent=2))
