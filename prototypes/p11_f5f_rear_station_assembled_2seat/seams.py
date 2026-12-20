"""Detect positive-area coplanar contacts on the closed canopy, bows and sill lands.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import numpy as np

SEAM_PARTS = ('TandemCanopy_Clamshell','WindscreenBow_Front','Intercockpit_Bulkhead',
              'PilotCanopy_Frame','InstructorCanopy_Frame',
              'PilotCanopy_Balance','PilotCanopy_Stay','InstructorCanopy_Balance',
              'Intercockpit_Windblast_Screen','Weatherstrip','HingePins',
              'CockpitTub_Front','CockpitTub_Rear')


def check_closures():
    """Check sight lines through the installed joints after the buried-face pass."""
    import bpy
    from mathutils.bvhtree import BVHTree
    names = SEAM_PARTS + ('Glareshield_Front','Glareshield_Rear','PressureReturn_Front','PressureReturn_Rear')
    xyz,faces = [],[]
    for obj in bpy.context.scene.objects:
        if obj.name not in names and not any(k in obj.name for k in ('MainPanelCasting','Vertical carrier')):
            continue
        offset = len(xyz)
        xyz.extend((obj.matrix_world @ v.co)*1000 for v in obj.data.vertices)
        for t in obj.data.loop_triangles:
            if 'acrylic' not in obj.material_slots[t.material_index].name.lower():
                faces.append(tuple(offset+i for i in t.vertices))
    return trace_closures(BVHTree.FromPolygons(xyz,faces,all_triangles=True))


def trace_closures(tree):
    """Use the same local ray lattice before cleanup, after it and on disk."""
    checks = {}
    def grid(name,y,depth,xs,zs):
        misses = []
        for x in xs:
            for z in zs:
                if tree.ray_cast((x,y,z),(0,1,0),depth)[0] is None:
                    misses.append((float(x),float(z)))
        checks[name] = len(xs)*len(zs)
        print('Closure',name,checks[name],'misses',len(misses),misses[:3],flush=True)
        assert not misses,(name,misses[:3])
    for sign in (-1,1):
        grid('tail_'+str(sign),-1744,18,sign*np.arange(414,425.01,.25),np.arange(-92,-85.99,.25))
        # Trace across the entire seal, including the pitch breaks. At low
        # eye height the nearest opaque face must be inside the rail width.
        ys = np.arange(-1729.75,551.99,1.)
        hs = np.interp(ys,[-1730,-390,-310,-110,0,552],[-88,-88,-112,-183,-218,-218])
        count = 0
        for y,h in zip(ys,hs):
            for dz in range(-9,6):
                hit = tree.ray_cast((sign*409,y,h+dz),(sign,0,0),51)[0]
                assert hit is not None,('sill',sign,y,h+dz)
                count += 1
        checks[f'sill_{sign}'] = count
        grid('return_'+str(sign),-2184,18,sign*np.arange(414,425.01,.25),np.arange(-92,-85.99,.25))
        count = 0
        for y in np.arange(-2174.75,-1729.75,.5):
            for dz in range(-9,6):
                hit = tree.ray_cast((sign*409,y,-88+dz),(sign,0,0),51)[0]
                assert hit is not None,('rear rail',sign,y,-88+dz)
                count += 1
        checks[f'rear_rail_{sign}'] = count
        # Sample on and beside the oblique land. Use half-step heights
        # as well as both long straight portions of the inboard lip.
        count = 0
        for z in np.arange(-90,-59,.125):
            centre = -815-.177*(z+59)
            for plane in (centre,centre+18+.068*(105-z)):
                for dy in np.arange(-1,1.01,.025):
                    hit = tree.ray_cast((sign*405,plane+dy,z),(sign,0,0),53)[0]
                    assert hit is not None,('upper lip',sign,plane,dy,z)
                    count += 1
        checks[f'pair_{sign}'] = count
        for seat in (0,1):
            grid(f'trim_{seat}_{sign}',638-seat*1430,89,
                 sign*np.arange(407,425,.5),np.arange(-270,-236,.5)+seat*130)
            grid(f'wall_{seat}_{sign}',651-seat*1430,90,
                 sign*np.arange(400,435,.5),np.arange(-596.5,-270,1)+seat*130)
            # The 2.2 mm corner break reaches under the end of the
            # pressure flange. Require backing across its entire lip
            # up to the liner, not just one sample at 434.5 mm.
            grid(f'carrier_{seat}_{sign}',651-seat*1430,65,
                 sign*np.linspace(433.87,434.99,15),
                 np.linspace(-401.04,-398.01,32)+seat*130)
    grid('diaphragm',-1736,8,np.arange(-414,414.1,1),np.arange(-94,-87.99,.25))
    grid('intercockpit',-693,344,np.arange(-376,377,2),np.arange(-102,-72,.5))
    grid('stern',-2184,19,np.arange(-414,414.1,1),np.arange(-94,-87.99,.25))
    return checks


def check_seams(triangles):
    # Work in mm. Disregard contacts along a single vertex or shared edge.
    # Compare the two lower bow lands independently. The fixed node
    # also carries the compass and dial fasteners, well above the shoe.
    split_mm = []
    for side in (-1,1):
        def land(name):
            p = triangles[name].reshape(-1,3)
            return p[(side*p[:,0]>.375) & (p[:,2]<-.115),1]
        front = land('PilotCanopy_Frame').max()
        fixed = land('WindscreenBow_Front').min()
        gap = 1000*(fixed-front)
        assert abs(gap)<.001,('bow split',side,gap)
        split_mm.append(round(float(gap),3))
    names, arrays = [],[]
    for name in SEAM_PARTS:
        t = np.array(triangles[name],dtype=float)*1000
        if name.startswith('CockpitTub'):
            # Retain the upper sidewalls and every face reaching a sill land.
            t = t[(abs(t[:,:,0]).max(axis=1)>410) &
                  (t[:,:,2].max(axis=1)>(-237 if name.endswith('Front') else -107))]
        arrays.append(t)
        names.extend([name]*len(t))
    tri = np.concatenate(arrays)
    normal = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    norm = np.linalg.norm(normal,axis=1)
    normal /= np.maximum(norm[:,None],1e-15)
    lo,hi = tri.min(axis=1),tri.max(axis=1)
    order = np.argsort(lo[:,1])
    starts = lo[order,1]
    counts = Counter()
    samples = {}
    for k,i in enumerate(order):
        if norm[i]<1e-6:
            continue
        end = np.searchsorted(starts,hi[i,1]+.0005,'right')
        js = order[k+1:end]
        js = js[((hi[js]+.0005>=lo[i]) & (lo[js]<=hi[i]+.0005)).all(axis=1)]
        if not len(js):
            continue
        js = js[(norm[js]>1e-6) & (np.abs(normal[js]@normal[i])>1-1e-8)]
        js = js[(np.abs((tri[js]-tri[i,0])@normal[i])<.0005).all(axis=1)]
        for j in js:
            # Both triangles contribute their three in-plane separating axes.
            edges = tri[[i,j]]-tri[[i,j]][:,[1,2,0]]
            axes = np.cross(edges.reshape(6,3),normal[i])
            axes /= np.linalg.norm(axes,axis=1,keepdims=True)
            a,b = tri[[i,j]]@axes.T
            depth = np.minimum(a.max(axis=0),b.max(axis=0))-np.maximum(a.min(axis=0),b.min(axis=0))
            if depth.min()>.001:
                pair = ' / '.join(sorted((names[i],names[j])))
                counts[pair] += 1
                samples.setdefault(pair,np.round(tri[i].mean(axis=0),2).tolist())
    print('Coplanar triangles',len(tri),dict(counts),samples,flush=True)
    return dict(triangles=len(tri),overlaps=dict(counts),first_mm=samples,
                bow_split_mm=split_mm)
