"""Remove only the buried end caps of proven opaque instrument pointers.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

glTF millimetres, +Z toward the pilot. The chart and rolled retainer
make a continuous cup, open only above the *highest* blade vertex.
Any straight ray into the cup that reaches a pointer's underside through
this opening first passes through the pointer itself. A ray from behind
or the side would first hit the opaque floor or wall. Check the *entire*
swept cylinder of each rotating pointer, independent of its indication.
This applies to the assembled instruments viewed from outside their
housings. The original solid export remains available for motion tests.
"""
from collections import Counter
from hashlib import sha256
import json
import struct

import numpy as np

from mesh_contract import closed_outward
from views import VIEWS


# The projection test is stricter than geometric enclosure. Even a hidden
# face can change the depth tie at the edge of a narrow hand. Keep the
# clocks, flight and engine needles solid. Only the two pitch trim hands
# passed the full comparison of scene, contact and lighting buffers.
PAIRS = ('Trim_0',)
ART = {'F-2 flight backlit artwork', 'F-2 engine backlit artwork'}
WALL = 'SATIN_BLACK_PHENOLIC'


def boundary(tri):
    """Directed edges of the surface, after exact positional welding."""
    edges = Counter((tuple(a),tuple(b)) for t in tri for a,b in zip(t,t[[1,2,0]]))
    assert all(a!=b and n==1 for (a,b),n in edges.items())
    return {(a,b) for a,b in edges if (b,a) not in edges}


def ring(points,origin):
    """Require an ordered, convex, regular ring around the sweep axis."""
    d = points[:,:2]-origin[:2]
    r = np.linalg.norm(d,axis=1)
    theta = np.arctan2(d[:,1],d[:,0]) % (2*np.pi)
    order = theta.argsort()
    angle = theta[order]
    step = 2*np.pi/len(d)
    assert np.max(abs(np.diff(np.r_[angle,angle[0]+2*np.pi])-step))<.0001
    assert np.ptp(r)<.001 and len(points) in (24,32) and np.ptp(points[:,2])==0
    front = points[order]
    return {(tuple(a),tuple(b)) for a,b in zip(front,np.roll(front,-1,axis=0))}


def shield(floor,rim,origin,radius,height):
    """Check the actual chart triangles and the entire adjoining inner wall."""
    z = origin[2]
    r = np.linalg.norm(floor[:,:,:2]-origin[:2],axis=2)
    chart = floor[(np.ptp(r,axis=1)<.002)&(np.ptp(floor[:,:,2],axis=1)==0)&
                  (r.min(1)>radius)&(r.max(1)<radius+16)&
                  (floor[:,0,2]<z-.1)&(floor[:,0,2]>z-2)]
    lower = np.unique(chart.reshape(-1,3),axis=0)
    n = len(lower)
    assert len(chart)==n-2
    normals = np.cross(chart[:,1]-chart[:,0],chart[:,2]-chart[:,0])
    base = ring(lower,origin)
    assert (normals[:,2]>0).all() and boundary(chart)==base
    depth = lower[0,2]
    size = np.linalg.norm(lower[0,:2]-origin[:2])
    r = np.linalg.norm(rim[:,:,:2]-origin[:2],axis=2)
    join = (rim[:,:,2]==depth)&(abs(r-size)<.002)
    wall = rim[join.any(1)&(r.max(1)<size+5)]
    assert len(wall)==2*n
    xyz = np.unique(wall.reshape(-1,3),axis=0)
    upper = xyz[xyz[:,2]>depth]
    assert len(xyz)==2*n and len(upper)==n
    # Every shared edge has reversed winding. The only remaining opening
    # is the regular polygon at the rim far above the tip.
    assert boundary(wall)=={(b,a) for a,b in base}|ring(upper,origin)
    assert boundary(np.concatenate((chart,wall)))==ring(upper,origin)
    # Each triangle lies strictly beyond a separating plane tangent to
    # the swept cylinder. Use the bisector of its extreme azimuths.
    xy = wall[:,:,:2]-origin[:2]
    a = np.unwrap(np.arctan2(xy[:,:,1],xy[:,:,0]),axis=1)
    assert np.ptp(a,axis=1).max()<=2*np.pi/n+.0001
    mid = (a.min(1)+a.max(1))/2
    support = np.einsum('ijk,ik->ij',xy,np.stack((np.cos(mid),np.sin(mid)),axis=1))
    high = upper[0,2]
    outer = np.linalg.norm(xyz[:,:2]-origin[:2],axis=1).max()
    # No authored camera or near-plane corner within the enclosure.
    eyes = np.array([v[1] for v in VIEWS.values()])[:,[0,2,1]]*[1,1,-1]
    fov = np.radians([v[3] for v in VIEWS.values()])
    plane = 3*np.sqrt(1+np.tan(fov/2)**2*(1+1.5**2))
    distance = np.linalg.norm(eyes-origin,axis=1)-plane-np.hypot(outer,high-depth)
    gaps = dict(below=z-depth, above=high-z-height, radial=support.min()-radius,
                camera=distance.min())
    assert min(gaps.values())>.1, gaps
    return dict(segments=n, mm={k:round(float(v),5) for k,v in gaps.items()})


def prism(v,idx):
    """Both caps, exactly two horizontal levels, all other faces vertical."""
    assert closed_outward(v,idx)
    tri = v[idx].astype('d')
    bottom,top = np.unique(v[:,2])
    assert bottom==0 and top>0
    norm = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    back = (tri[:,:,2]==bottom).all(1)
    front = (tri[:,:,2]==top).all(1)
    assert back.sum()==front.sum()>0
    assert (norm[back,2]<0).all() and (norm[front,2]>0).all()
    assert (norm[~(front|back),2]==0).all()
    xy = [np.unique(tri[mask,:,:2].reshape(-1,2),axis=0) for mask in (front,back)]
    assert np.array_equal(*xy)
    # The complete tip outline, all bevels and the location of every
    # position seam must survive. Only unused attribute splits may go.
    assert np.array_equal(np.unique(v,axis=0),np.unique(tri[~back].reshape(-1,3),axis=0))
    return np.flatnonzero(back).tolist()


class Scene:
    def __init__(self,doc,blob,proof):
        self.doc,self.blob = doc,blob
        nodes = doc['nodes']
        self.nodes = {n['name']:n for n in nodes}
        self.parent = {nodes[i]['name']:n['name'] for n in nodes for i in n.get('children',[])}
        self.users = Counter(n['mesh'] for n in nodes if 'mesh' in n)
        self.fixed = set(map(tuple, proof['closed']+proof['sealed']))
        self.cups = {}
        assert len(self.nodes)==len(nodes) and not doc.get('animations')

    def array(self,k):
        a = self.doc['accessors'][k]
        view = self.doc['bufferViews'][a['bufferView']]
        offset = view.get('byteOffset',0)+a.get('byteOffset',0)
        assert 'byteStride' not in view and 'sparse' not in a
        width = dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4)[a['type']]
        dt = {5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']]
        return np.frombuffer(self.blob,dt,a['count']*width,offset).reshape(-1,width)

    def center(self,name,moving=False):
        total = np.zeros(3)
        while name:
            node = self.nodes[name]
            assert not set(node)&{'rotation','matrix','scale','skin','weights'}
            if not moving:
                assert not set(node.get('extras',{}))&{'ocs_control_id','ocs_instrument','ocs_canopy_law'}
            total += node.get('translation',[0,0,0])
            moving = False
            name = self.parent.get(name)
        return total*1000

    def material(self,p,*,two_sided=True):
        m = self.doc['materials'][p['material']]
        assert m.get('doubleSided') is two_sided and m.get('alphaMode','OPAQUE')=='OPAQUE'
        assert p.get('mode',4)==4 and not p.get('targets')
        return m['name']

    def walls(self,seat):
        if seat not in self.cups:
            groups = ([],[])
            for suffix in ('_Panels','_Fittings'):
                name = ('Pilot','Instructor')[seat]+suffix
                origin = self.center(name)
                mesh = self.nodes[name]['mesh']
                assert self.users[mesh]==1
                for j,p in enumerate(self.doc['meshes'][mesh]['primitives']):
                    label = self.doc['materials'][p['material']]['name']
                    if label not in ART and label!=WALL:
                        continue
                    assert self.material(p)==label and (mesh,j) not in self.fixed
                    v = self.array(p['attributes']['POSITION']).astype('d')*1000+origin
                    groups[label==WALL].append(v[self.array(p['indices']).reshape(-1,3)])
            self.cups[seat] = [np.concatenate(g) for g in groups]
        return self.cups[seat]

    def inspect(self,name,solid):
        seat = int(name.startswith('Rear_'))
        node = self.nodes[name]
        origin = self.center(name,True)
        e = node['extras']
        law = json.loads(e['ocs_instrument'])
        assert set(law)=={'inputs','angle','group'} and law['group'] in ('flight','engine')
        assert e['ocs_instrument_seat']==seat and not node.get('children') and 'ocs_control_id' not in e
        mesh = node['mesh']
        assert self.users[mesh]==1 and (mesh,0) in self.fixed
        p, = self.doc['meshes'][mesh]['primitives']
        material = self.material(p,two_sided=False)
        v = self.array(p['attributes']['POSITION'])
        idx = self.array(p['indices']).reshape(-1,3)
        drop = prism(v,idx) if solid else []
        keep = np.delete(idx,drop,axis=0)
        retained = sha256(json.dumps(node,sort_keys=True).encode())
        assert not (v[keep][:,:,2]==0).all(1).any()
        for attr,k in sorted(p['attributes'].items()):
            retained.update(attr.encode())
            retained.update(self.array(k)[keep].tobytes())
        radius = np.linalg.norm(v[:,:2].astype('d'),axis=1).max()*1000
        height = float(v[:,2].max())*1000
        data = shield(*self.walls(seat),origin,radius,height)
        return drop,dict(name=name,mesh=mesh,material=material,height_mm=height,
                         corners_and_pose=retained.hexdigest(),**data)


def reclaim(doc,blob,proof,out,goal):
    """Run directly before the independent stationary visibility pass."""
    from visibility_trim import recode, serial

    assert goal>0 and 'needle_wells' not in proof
    scene = Scene(doc,blob,proof)
    edits,checks = [],[]
    count = 0
    for suffix in PAIRS:
        for prefix in ('Needle_','Rear_Needle_'):
            removed,data = scene.inspect(prefix+suffix,True)
            mesh = data['mesh']
            assert [mesh,0] in proof['closed'] and [mesh,0] not in proof['sealed']
            edits.append((mesh,0,removed))
            checks.append(data)
            count += len(removed)
        if count>=goal:
            break
    assert count>=goal, (goal,count)
    doc['buffers'][0]['byteLength'] = len(blob)
    src = serial(doc,blob)
    (out/'before_needles.glb').write_bytes(src)
    result,saved = recode(doc,blob,edits)
    for m,j,_ in edits:
        proof['closed'].remove([m,j])
        proof['sealed'].append([m,j])
    proof['needle_wells'] = dict(input_sha256=sha256(src).hexdigest(),triangles=count,
                                 unused_splits=saved,checks=checks,edits=edits)
    print('Enclosed instrument pointers',len(edits),'buried triangles',count)
    return result


def unpack(raw,proof):
    end = 20+struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:end])
    return Scene(doc,memoryview(raw)[end+8:],proof)


def verify(raw,proof,original=None):
    """Repeat the wall and pointer tests on the delivered bytes.
    Supplying the archived original also replays the full topology proof.
    """
    scene = unpack(raw,proof)
    report = proof['needle_wells']
    if original is not None:
        assert sha256(original).hexdigest()==report['input_sha256']
        solid = unpack(original,proof)
    edits = {m:drop for m,i,drop in report['edits'] if i==0}
    assert len(edits)==len(report['edits'])==len(report['checks'])
    assert report['triangles']==sum(map(len,edits.values()))>0
    for row in report['checks']:
        mesh,name = row['mesh'],row['name']
        assert [mesh,0] in proof['sealed'] and [mesh,0] not in proof['closed']
        assert scene.inspect(name,False)[1]==row, name
        removed = edits.pop(mesh)
        if original is not None:
            assert solid.inspect(name,True)==(removed,row), name
    assert not edits
    return report['triangles']
