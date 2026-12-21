"""Check the delivered instrument sweeps and obstruction of the engraved scales.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import base64
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import io
from itertools import combinations
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
# All positions and relative angles are in the GLB world frame, mm, +Z aft.
EYES = np.array(((0., 0., 0.), (0., 130., 1430.)))
OFFSETS = (-36, -32, -29, 0, 29, 32, 36)
MARGIN = .15


@dataclass
class Part:
    node: str
    material: str
    atlas: str
    uv: np.ndarray
    xyz: np.ndarray
    faces: np.ndarray
    opaque: bool
    drive: str
    normals: np.ndarray | None = None


class Export:
    """Extract the actual position, index and texture streams from the GLB."""

    def __init__(self, data, read_art=True, *, extra_art=()):
        self.hash = sha256(data).hexdigest()
        size = struct.unpack_from('<I', data, 12)[0]
        doc = json.loads(data[20:20+size])
        blob = memoryview(data)[28+size:]
        self.pivots, self.atlases, self.parts = {}, {}, []
        self.spindles, self.slides = {}, {}
        self.nodes = doc['nodes']
        self.transforms = {}

        def view(i):
            header = doc['bufferViews'][i]
            assert not header.get('byteStride')
            offset = header.get('byteOffset', 0)
            return blob[offset:offset+header['byteLength']]

        def read(i):
            a = doc['accessors'][i]
            dtype = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
            width = dict(VEC2=2, VEC3=3, SCALAR=1)[a['type']]
            return np.frombuffer(view(a['bufferView']), dtype, a['count']*width,
                                 a.get('byteOffset', 0)).reshape(-1, width)

        def visit(i, parent, drive=''):
            node = self.nodes[i]
            name = node['name']
            assert 'matrix' not in node and np.allclose(node.get('scale', [1]*3), 1)
            x, y, z, w = node.get('rotation', (0, 0, 0, 1))
            local = np.eye(4)
            local[:3, :3] = ((1-2*y*y-2*z*z, 2*x*y-2*w*z, 2*x*z+2*w*y),
                             (2*x*y+2*w*z, 1-2*x*x-2*z*z, 2*y*z-2*w*x),
                             (2*x*z-2*w*y, 2*y*z+2*w*x, 1-2*x*x-2*y*y))
            local[:3, 3] = node.get('translation', [0]*3)
            world = parent @ local
            self.transforms[name] = world
            cfg = json.loads(node.get('extras', {}).get('ocs_instrument', '{}'))
            if 'Needle_' in name and name.endswith('_0'):
                self.spindles[name] = 1000*world[:3, 3]
            if cfg or 'Needle_' in name:
                drive = name
                if cfg.get('angle') or ('Needle_' in name and name[-1].isdigit()):
                    self.pivots[name] = (1000*world[:3, 3], world[:3, :3], cfg)
                elif cfg.get('slide'):
                    self.slides[name] = (1000*world[:3, 3], parent[:3, :3], cfg)
            if 'mesh' in node:
                for p in doc['meshes'][node['mesh']]['primitives']:
                    mat = doc['materials'][p['material']]
                    tex = mat['pbrMetallicRoughness'].get('baseColorTexture')
                    atlas = ''
                    if tex:
                        source = doc['images'][doc['textures'][tex['index']]['source']]
                        atlas = source['name']
                        if read_art and atlas not in self.atlases and atlas.startswith(
                                ('E3_Legends', 'Console_Color', 'Instructor_Color', *extra_art)):
                            from PIL import Image
                            file = io.BytesIO(view(source['bufferView']))
                            self.atlases[atlas] = np.array(Image.open(file).convert('RGB'))
                    xyz = 1000*(read(p['attributes']['POSITION']) @ world[:3, :3].T + world[:3, 3])
                    chart = p['attributes']['TEXCOORD_0']
                    uv = read(chart).astype('d')
                    if doc['accessors'][chart].get('normalized'):
                        assert not tex and doc['accessors'][chart]['componentType'] == 5123
                        uv /= 65535
                    if atlas in self.atlases:
                        uv *= self.atlases[atlas].shape[1::-1]
                    self.parts.append(Part(name, mat['name'], atlas, uv, xyz,
                                           read(p['indices']).reshape(-1, 3),
                                           mat.get('alphaMode') != 'BLEND', drive,
                                           read(p['attributes']['NORMAL']) @ world[:3, :3].T
                                           if mat['name']=='Silvered mirror' else None))
            for child in node.get('children', []):
                visit(child, world, drive)

        for node in doc['scenes'][doc['scene']]['nodes']:
            visit(node, np.eye(4))
        self.tri = np.concatenate([p.xyz[p.faces] for p in self.parts])
        self.owner = np.repeat(np.arange(len(self.parts)), [len(p.faces) for p in self.parts])


def clip(polygon, plane, sign):
    """Clip a triangle to the depth band occupied by a moving part."""
    distance = sign*(polygon[:, 2]-plane)
    result = []
    for j, p in enumerate(polygon):
        a, b = distance[j-1], distance[j]
        if (a >= 0) != (b >= 0):
            result.append(polygon[j-1] + a/(a-b)*(p-polygon[j-1]))
        if b >= 0:
            result.append(p)
    return np.array(result).reshape(-1, 3)


def radial_extent(polygon):
    """Exact extrema of radius over a convex polygon, including its interior."""
    a = polygon[:, :2]
    b = np.roll(a, -1, axis=0)
    cross = a[:, 0]*b[:, 1] - a[:, 1]*b[:, 0]
    edge = b-a
    t = np.clip(-(a*edge).sum(1)/np.maximum(1.e-20, (edge*edge).sum(1)), 0, 1)
    contains = (cross.max() <= 0 or cross.min() >= 0) and abs(cross.sum()) > 1.e-10
    low = 0. if contains else np.linalg.norm(a+edge*t[:, None], axis=1).min()
    return low, np.linalg.norm(a, axis=1).max()


def flag_sweeps(model):
    """Enclose the warning strips and both standby miniatures across their continuous travel."""
    checks = {}
    for name, (origin, rotation, cfg) in model.slides.items():
        key, scale, angle = cfg['slide']
        a = np.radians(angle)
        s, c = np.sin(a), np.cos(a)
        frame = rotation @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        flags = np.array([p.drive == name for p in model.parts])[model.owner]
        xyz = (model.tri[flags].reshape(-1,3)-origin) @ frame
        lo, hi = xyz.min(0), xyz.max(0)
        lower, upper, rest = cfg['inputs'][key]
        delta = scale*(np.array([lower, upper])-rest)
        lo[0] += delta.min()
        hi[0] += delta.max()
        all_tri = (model.tri-origin) @ frame
        possible = (~flags & (all_tri.min(1) <= hi+MARGIN).all(1) &
                    (all_tri.max(1) >= lo-MARGIN).all(1))
        hits = Counter()
        runner = name.endswith('Dial_Standby_Aircraft')
        guides = Counter()
        footprint = Counter()
        for k in np.flatnonzero(possible):
            poly = all_tri[k]
            for axis in range(3):
                poly = np.roll(poly, -1, axis=1)
                poly = clip(poly, lo[axis]-MARGIN, 1)
                poly = clip(poly, hi[axis]+MARGIN, -1)
                if len(poly) == 0:
                    break
            if len(poly):
                obj = model.parts[model.owner[k]]
                # The miniature wings bear on 1.22 x 6.24 mm slide rails.
                # Check the guide surfaces at the actual 0.04 mm running gap.
                if runner and obj.node in ('Pilot_Fittings','Instructor_Fittings'):
                    face = all_tri[k]
                    y,x,d = face.T
                    sign = 1 if x.mean()>0 else -1
                    if (np.max(abs(x-sign*21.078)) <= .611 and np.max(abs(y+3.957)) <= 3.121 and
                            -.041 <= d.max() <= -.039 and d.min() >= -2.731):
                        guides[sign] += 1
                        if np.ptp(d)<.001:
                            normal = np.cross(face[1]-face[0],face[2]-face[0])
                            footprint[sign] += float(abs(normal[2])*.5)
                        continue
                hits[obj.node] += 1
        checks[name] = dict(bounds_mm=[lo.tolist(), hi.tolist()], intrusions=hits)
        if runner:
            assert np.allclose([lo[2],hi[2]],[0,.37],atol=.001)
            assert np.allclose([lo[1],hi[1]],[-21.56025,21.56025],atol=.001)
            assert np.isclose(delta.max()-delta.min(),3.8)
            assert all(abs(footprint[side]-1.22*6.24)<.006 for side in (-1,1)), (name,footprint)
            checks[name].update(rails=guides, bearing_area_mm2=footprint)
    return checks


def motion(model):
    """Enclose each visible rotor, including its rigid inserts, over all angles."""
    world_bounds=(model.tri.min(1),model.tri.max(1))
    result, envelopes, problems = {}, {}, []
    pressure = None
    for name, (world, rotation, cfg) in model.pivots.items():
        direction = rotation[:, 'xyz'.index(cfg.get('axis', 'z'))]
        frame = np.eye(3)
        triangles = model.tri
        lo,hi = world_bounds
        angled = name.endswith('Needle_oxygen_psi') and abs(direction[2])>.001
        if angled:
            from deck_checks import rake
            frame = rake(8.5)
            if pressure is None:
                t = model.tri@frame
                pressure = (t,t.min(1),t.max(1))
            triangles,lo,hi = pressure
            direction = direction@frame
        origin = world@frame
        principal = int(np.argmax(abs(direction)))
        assert np.allclose(abs(direction),np.eye(3)[:,principal],atol=1.e-5),name
        axis = [(principal+1)%3,(principal+2)%3,principal]
        group = [k for k,p in enumerate(model.parts) if p.drive == name]
        xyz = ((np.concatenate([model.parts[k].xyz for k in group])-world)@frame)[:,axis]
        inner = min(radial_extent(((tri-world)@frame)[:,axis])[0] for k in group
                    for tri in model.parts[k].xyz[model.parts[k].faces])
        outer = np.linalg.norm(xyz[:, :2], axis=1).max()
        if cfg.get('slide'):
            # The CDI translates perpendicular to the selected course.
            key, scale, angle = cfg['slide']
            a = np.radians(angle)
            delta = scale*np.array((np.cos(a), -np.sin(a)))
            left, right, neutral = cfg['inputs'][key]
            outer = max(np.linalg.norm(xyz[:, :2]+delta*(value-neutral), axis=1).max()
                        for value in (left, right))
            inner = 0.
        a, b = xyz[:, 2].min(), xyz[:, 2].max()
        axial = origin[axis[2]]
        envelopes[name] = (axis,origin,inner,outer,axial+a,axial+b,angled,world)
        low, high, radius = a-MARGIN, b+MARGIN, outer+MARGIN
        candidates = (((lo-origin)[:, axis] < (radius, radius, high)).all(1) &
                      ((hi-origin)[:, axis] > (-radius, -radius, low)).all(1))
        bearing = min(5.2, max(1., .226*outer))
        carriers, hits = Counter(), Counter()
        for i in np.flatnonzero(candidates):
            p = model.parts[model.owner[i]]
            if p.drive == name:
                continue
            poly = clip((triangles[i]-origin)[:, axis], low, 1)
            poly = clip(poly, high, -1)
            if len(poly) == 0:
                continue
            near, far = radial_extent(poly)
            if near >= radius or far <= inner-MARGIN:
                continue
            # Only the local hub or the wet compass journal may enter this envelope.
            hub = (p.node in ('Pilot_Fittings', 'Instructor_Fittings')
                   and p.material in ('Blue black anodized edges', 'SATIN_BLACK_PHENOLIC')
                   and far <= bearing)
            oxygen = ('Needle_oxygen_' in name and p.node in ('Pilot_Panels','Instructor_Panels')
                      and p.material=='Graphite' and far <= 1.701)
            post = (name == 'Dial_MagneticCompass' and p.node == 'WindscreenBow_Front'
                    and far <= 1.001)
            (carriers if hub or post or oxygen else hits)[p.node] += 1
        result[name] = dict(radii_mm=[float(inner), float(outer)], bearing_faces=carriers,
                            axial_mm=[float(axial+a), float(axial+b)], intrusions=hits)
        if hits or ('Needle_' in name and not carriers):
            problems.append(name)
    pairs = 0
    for a, b in combinations(envelopes, 2):
        ax, x, r, R, start, end, first, wx = envelopes[a]
        ay, y, s, S, lower, upper, second, wy = envelopes[b]
        if ax!=ay or first!=second:
            # Non-parallel spindles use their actual world-space
            # centres and the enclosing radii in their own frames.
            if np.linalg.norm(wx-wy) <= (np.hypot(R,max(abs(start-x[ax[-1]]),abs(end-x[ax[-1]]))) +
                                         np.hypot(S,max(abs(lower-y[ay[-1]]),abs(upper-y[ay[-1]]))) + MARGIN):
                problems.append([a,b])
            continue
        d = np.linalg.norm((x-y)[ax[:2]])
        if d > R+S+MARGIN or d+R+MARGIN < s or d+S+MARGIN < r:
            continue
        pairs += 1
        if min(end, upper)+MARGIN > max(start, lower):
            problems.append([a,b])
    flags = flag_sweeps(model)
    problems.extend(k for k,v in flags.items() if v['intrusions'])
    return dict(margin_mm=MARGIN, rotors=result, adjacent_pairs=pairs,
                linear_flags=flags, conflicts=problems)


def islands(faces):
    """Keep the exporter's individual dial and stencil islands in their shared mesh."""
    # A union by vertex index retains disjoint coplanar windows and duplicate UVs.
    parent = {}

    def first(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x

    for a, b, c in faces.tolist():
        root = first(a)
        parent[first(b)] = root
        parent[first(c)] = root
    groups = defaultdict(list)
    for v in parent:
        groups[first(v)].append(v)
    return groups.values()


def pixels(part, ids, art):
    """Back-project the atlas pixel centres, validating the affine UV fit."""
    uv, xyz = part.uv[ids], part.xyz[ids]
    transform = np.column_stack((np.ones(len(ids)), uv))
    m = np.linalg.lstsq(transform, xyz, rcond=None)[0]
    assert abs(transform @ m - xyz).max() < .02
    low = np.ceil(uv.min(0)-.5).astype(int)
    high = np.floor(uv.max(0)-.5).astype(int)
    y,x = np.mgrid[low[1]:high[1]+1, low[0]:high[0]+1].reshape(2, -1)
    indices = np.column_stack([x,y])
    points = (indices+.5) @ m[1:] + m[0]
    return indices, points, art[y,x].astype('f').T


def plot_ranges(name, ids, p, art):
    """Split the outer markings into arcs separated by more than 4 degrees."""
    vertices = p.xyz[ids]
    centre = (vertices.min(0) + vertices.max(0))*.5
    radius = np.linalg.norm(vertices-centre, axis=1).max()
    uv, points, (r,g,b) = pixels(p, ids, art)
    local = points-centre
    fraction = np.linalg.norm(local, axis=1)/radius
    band = (fraction >= .59) & (fraction < .99)
    colors = {'red': (r>130) & (g<r*.52) & (b<r*.49),
              'green': (g>79) & (r<g*.57) & (b<g*.81),
              'yellow': (r>112) & (g>r*.58) & (b<g*.48) & (g<r*1.08)}
    for color, tint in colors.items():
        active = np.flatnonzero(band & tint)
        if len(active) < 6:
            continue
        x,y = local[active, :2].T
        deg = np.degrees(np.arctan2(x,y))
        order = np.argsort(deg)
        active = active[order]
        cut = np.flatnonzero(np.diff(np.r_[deg[order], 360+deg[order[0]]]) > 4)
        for k in range(len(cut) or 1):
            a,b = (cut[k-1]+1, cut[k]+1) if len(cut) else (0, len(active))
            ix = active[a:b] if b>a else np.r_[active[a:], active[:b]]
            if len(ix) >= 6:
                yield f'{name}/{color}/{k}', uv[ix], points[ix]


def windows(model, out=None):
    """Inspect each type of digit and flag from the exported atlas, including the end stops."""
    from PIL import Image, ImageDraw
    cfgs = {n['name']: json.loads(n.get('extras', {}).get('ocs_instrument', '{}'))
            for n in model.nodes}
    checks, rows = {}, {}
    for part in model.parts:
        cfg = cfgs.get(part.drive, {})
        if 'v' not in cfg:
            continue
        key, step, divisor, modulus = cfg['v']
        lo, hi, rest = cfg['inputs'][key]
        art = model.atlases[part.atlas]
        h, w = art.shape[:2]
        globe = key in ('pitch_deg','standby_pitch_deg')
        if divisor:
            rest = int((rest+1.e-7)/divisor) % modulus
            first, last = int((lo+1.e-7)/divisor), int((hi+1.e-7)/divisor)
            states = sorted({i % modulus for i in range(first, min(last+1, first+modulus))})
        elif globe:  # continuous latitude, check bounds only
            states = [lo, hi]
        else:
            states = list(range(int(lo), int(hi)+1))
        x, y = part.uv.min(0)
        X, Y = part.uv.max(0)
        cells, hashes = [], set()
        for value in states:
            dy = (value-rest)*step*h
            assert x>=0 and X<=w and y+dy>=0 and Y+dy<=h, part.node
            if globe:
                continue
            cell = art[round(y+dy):round(Y+dy),round(x):round(X)]
            cells.append(cell)
            hashes.add(sha256(cell.tobytes()).digest())
        assert len(hashes) == len(cells), (part.node, key)
        checks[part.node] = dict(atlas=part.atlas, key=key, states=states, cells=len(cells))
        if key=='to_from':
            tests = []
            centre = model.pivots[part.drive][0]
            indices = sorted(part.faces,key=lambda f:-part.xyz[f,1].mean())
            assert len(indices)==2
            for f in indices:
                # Read the middle of each aperture in all three states, using
                # its actual UVs rather than the bounding rectangle of the strip.
                delta = part.xyz[f].mean(0)-centre
                u,v = part.uv[f].mean(0)
                colors = [art[int(v+(value-rest)*step*h),int(u)].tolist() for value in states]
                tests.append(dict(offset_mm=delta.round(3).tolist(), colors=colors))
            assert tests[0]['offset_mm'][1]>2 and tests[1]['offset_mm'][1]<-2
            lit = [[int(min(c)>125) for c in line['colors']] for line in tests]
            assert lit==[[0,1,0],[0,0,1]],(part.node,tests)
            checks[part.node]['apertures'] = tests
        if cells:
            signature = part.atlas, round(x), round(y-rest*step*h), tuple(states)
            rows.setdefault(signature, (part.node, cells))
    if out and rows:
        sheet = Image.new('RGB', (1080, 54*len(rows)), (64,73,77))
        pen = ImageDraw.Draw(sheet)
        for i, (label, cells) in enumerate(rows.values()):
            pen.text((8, i*54+19), label, fill='white')
            for j, cell in enumerate(cells):
                a, b = cell.shape[:2]
                width = min(84/b, 49/a)
                pic = Image.fromarray(cell).resize((round(b*width),round(a*width)),
                                                   resample=Image.Resampling.LANCZOS)
                sheet.paste(pic, (211+86*j-pic.width//2, i*54+27-pic.height//2))
        sheet.save(out / 'ink_windows.png')
    return checks


def indexer_lenses(model):
    """From the actual luminous faces, send 45 interior samples per triangle."""
    bary = np.array([[a,b,11-a-b] for a in range(1,11) for b in range(1,11-a)])/11.
    for j,p in enumerate(model.parts):
        if p.node.removeprefix('Rear_') not in ('AOA_Fast','AOA_Onspeed','AOA_Slow'):
            continue
        f = p.xyz[p.faces]
        if np.ptp(f[:,:,2])>.001:
            # On a solid lens measure the seatside optical surface.
            f = f[f[:,:,2].min(1)>=f[:,:,2].max()-.001]
        assert len(f)>0
        samples = (bary @ f).reshape(-1,3)
        yield j,int(p.node.startswith('Rear_')),'indexers',p.node,None,samples


def oxygen_plates(model):
    """Back-project the upper half of the four semicircular oxygen scales."""
    for node in model.nodes:
        name = node['name']
        if not ('Needle_oxygen_liters' in name or 'Needle_oxygen_psi' in name):
            continue
        volume = name.endswith('_liters')
        rear = int(node['extras']['ocs_instrument_seat'])
        origin = model.transforms[name][:3,3]*1000
        normal = np.array([0.,0.,1.]) if volume else model.transforms[name][:3,1]
        assert abs(normal[0])<1.e-6 and np.isclose(normal@normal,1.)
        axes = np.array(([1.,0.,0.],np.cross(normal,[1.,0.,0.])))
        count = 0
        for j,p in enumerate(model.parts):
            if not p.atlas.startswith(('Instructor_Color','Console_Color')) or p.drive:
                continue
            art = model.atlases[p.atlas]
            for ids in islands(p.faces):
                pos = p.xyz[ids]-origin
                depths = pos @ normal
                if np.ptp(depths)>.015 or min(depths)<-3 or max(depths)>.01:
                    continue
                planar = pos @ axes.T
                if (planar.min(0)>0).any() or (planar.max(0)<0).any():
                    continue
                coords, points, (r,g,b) = pixels(p,ids,art)
                x,y = ((points-origin) @ axes.T).T
                radius = np.hypot(x,y)
                ink = (r>155)&(g>128)&(b>92)
                band = (radius<=(28.2 if volume else 17.95)) & (radius>=(15.5 if volume else 6.5))
                band &= y>=(-2.3 if volume else -1.35)
                active = ink & band
                if active.sum()<50:
                    continue
                count += 1
                yield j,rear,'oxygen',name,coords[active],points[active]
        assert count==1, (name,count)


def samples(model):
    """Isolate limit marks and rectangular stencils for geometric visibility, independent of font legibility."""
    for j,p in enumerate(model.parts):
        if p.atlas not in model.atlases or p.drive:
            continue
        art = model.atlases[p.atlas]
        dial = p.atlas.startswith('E3_Legends')
        for k,ids in enumerate(islands(p.faces)):
            pos = p.xyz[ids]
            centre = (pos.min(0)+pos.max(0))*.5
            rear = int(centre[2] > 450)
            if (dial and len(ids) >= 18 and p.node in ('Pilot_Panels','Instructor_Panels')
                    and np.ptp(pos[:, 2]) < .02):
                spindle = next((name for name,c in model.spindles.items()
                                if np.linalg.norm((centre-c)[:2]) < .1 and abs(centre[2]-c[2]) < 8), None)
                if spindle:
                    for label, uv, points in plot_ranges(spindle, ids, p, art):
                        yield j, rear, 'arcs', label, uv, points
                    centre = (pos.min(0)+pos.max(0))*.5
                    radius = np.linalg.norm(pos-centre, axis=1).max()
                    uv, points, (r,g,b) = pixels(p, ids, art)
                    distance = np.linalg.norm(points-centre, axis=1)
                    white = ((distance <= radius*.99) & (distance >= 3.45)
                             & (r > 153) & (g > 132) & (b > 100))
                    if white.sum() >= 20:
                        yield j, rear, 'ink', spindle, uv[white], points[white]
            if len(ids) != 4 or np.linalg.norm(np.cross(pos[1]-pos[0], pos[2]-pos[0])) < 8:
                continue
            # Only rectangular islands. Wheels and angled inserts need inspection in the viewer.
            u = p.uv[ids]
            if abs(np.linalg.det([u[1]-u[0],u[2]-u[0]])) < .999*np.prod(np.ptp(u,axis=0)):
                continue
            coords, points, (r,g,b) = pixels(p, ids, art)
            if dial:
                lum = r*.25+g*.55+b*.20
                visible = lum > max(52., np.percentile(lum,10)+.42*np.ptp(lum))
            else:
                visible = ((r>155)&(g>128)&(b>92)) | ((r>136)&(g>94)&(g>r*.58)&(b<=92)&(g<r*.90))
            if visible.sum() >= 11 and visible.mean() <= .65:
                location = f'{p.node}/{j}/{k}'
                yield j, rear, 'plates' if dial else 'consoles', location, coords[visible], points[visible]


def trace_worker():
    """Blender mathutils supplies the acceleration structure. No asset import."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector

    def data(count, dtype):
        dt = np.dtype(dtype)
        return np.frombuffer(sys.stdin.buffer.read(count*dt.itemsize), dtype)

    n, m, extra = map(int, data(3, '<i4'))
    xyz = data(9*n, '<f4').reshape(-1, 3)
    owner = data(n, '<i4')
    pts = data(3*m, '<f4').reshape(-1, 3)
    targets = data(m, '<i4')
    seats = data(m, 'u1')
    bvh = BVHTree.FromPolygons(xyz.tolist(), np.arange(3*n).reshape(-1, 3).tolist(),
                               all_triangles=True)
    views = [(x,0,0) for x in OFFSETS]
    if extra:
        views.extend([(-110,0,0),(110,0,0),(0,70,-105),(0,-50,-65)])
    if extra == 2:
        # Straight lateral, forward with lateral displacement, high, low
        # and the actual close camera for each item, in the glTF frame.
        views += [(-110,0,-110),(110,0,-110),(0,145,0),(0,-65,-110)]
        close = [(-260,-212,-545), (-260,-82,885), (65,-6,876)]
    result = np.full((m, len(views) + int(extra == 2)), -1, '<i4')
    for s in range(3 if extra == 2 else 2):
        ids = np.flatnonzero(seats == s)
        rays = [Vector(v) for v in pts[ids].tolist()]
        origins = [EYES[min(s,1)] + delta for delta in views]
        if extra == 2:
            origins.append(np.array(close[s]))
        for k, origin in enumerate(origins):
            eye = Vector(origin.tolist())
            for row,p in zip(ids, rays):
                direction = p-eye
                length = direction.length
                _,_,face,distance = bvh.ray_cast(eye, direction, length+.05)
                if face is None or distance > length+.04:
                    result[row,k] = -2   # atlas point projects outside the delivered surface
                elif distance < length-.04 or owner[face] != targets[row]:
                    result[row,k] = owner[face]
    print('OCCLUSION='+base64.b64encode(result.tobytes()).decode('ascii'))


def trace(model, windows, fixed, close=False):
    # For the colour ranges ignore moving hands, shutters and their inserts.
    # For the lettering use the entire opaque cockpit at the supplied pose.
    mask = np.array([p.opaque and not (fixed and p.drive) for p in model.parts])[model.owner]
    tri = model.tri[mask]
    xyz = np.concatenate([item[-1] for item in windows])
    counts = [len(row[-1]) for row in windows]
    payload = b''.join((np.array([len(tri), len(xyz), 2 if close else not fixed], '<i4').tobytes(),
                        tri.astype('<f4').tobytes(), model.owner[mask].astype('<i4').tobytes(),
                        xyz.astype('<f4').tobytes(),
                        np.repeat([r[0] for r in windows], counts).astype('<i4').tobytes(),
                        np.repeat([r[1] for r in windows], counts).astype('u1').tobytes()))
    process = subprocess.run(['blender', '-b', '--factory-startup', '--python-exit-code', '1',
                              '-t', '1', '-P', str(Path(__file__).resolve()), '--', '--trace'],
                             input=payload, stdout=subprocess.PIPE, check=False)
    if process.returncode or b'OCCLUSION=' not in process.stdout:
        raise RuntimeError(process.stdout[:2000])
    stream = process.stdout.split(b'OCCLUSION=')[1].splitlines()[0]
    blocked = np.frombuffer(base64.b64decode(stream), '<i4').reshape(len(xyz), -1)
    assert blocked.shape[1] == len(OFFSETS)+(9 if close else 0 if fixed else 4)
    yield from np.split(blocked, np.cumsum(counts)[:-1])


def stroke_loss(uv, obs):
    """Maximum hidden area of any connected group of bright centres in any single view."""
    remaining = {tuple(v): i for i,v in enumerate(uv.tolist())}
    peak, whole, groups = 0., 0, 0
    while remaining:
        (u,v), row = remaining.popitem()
        q = [(u,v)]
        rows = [row]
        while q:
            x,y = q.pop()
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    key = (x+dx,y+dy)
                    index = remaining.pop(key, None)
                    if index is not None:
                        rows.append(index)
                        q.append(key)
        # Avoid classifying isolated antialiasing dots as a printed mark.
        if len(rows) >= 3:
            groups += 1
            fraction = float(obs[rows].mean(0).max())
            peak = max(peak, fraction)
            whole += int(fraction == 1)
    return dict(strokes=groups, max_obstructed_fraction=peak, hidden_strokes=whole)


def visibility(model, out=None):
    from PIL import Image
    windows = list(samples(model)) + list(oxygen_plates(model)) + list(indexer_lenses(model))
    panels = {}
    result = {group: {} for group in ('arcs','oxygen','ink','plates','consoles','indexers')}
    for fixed in (True, False):
        selection = [r for r in windows if (r[2] in ('arcs','oxygen','ink')) == fixed]
        if not selection:
            continue
        for record, obs in zip(selection, trace(model, selection, fixed), strict=True):
            j, rear, kind, label, uv, points = record
            assert label not in result[kind]
            part = model.parts[j]
            b = obs != -1
            either = b[:, [0,6]].any(1)
            both = b[:, [0,6]].all(1)
            all_views = b.all(1)
            reasons = Counter()
            for q, n in zip(*np.unique(obs[b], return_counts=True)):
                who = 'Missing face' if q == -2 else model.parts[q].node
                reasons[who] += int(n)
            result[kind][label] = dict(seat=rear, centre=points.mean(0).round(2).tolist(),
                                       atlas=part.atlas, minimum_uv=uv.min(0).tolist() if uv is not None else None,
                                       samples=len(points), blocked=b.sum(0).tolist(),
                                       both72=int(both.sum()), every_pose=int(all_views.sum()),
                                       obstacles=reasons)
            if kind == 'ink':
                result[kind][label].update(stroke_loss(uv, b))
            if out and (not fixed or kind == 'ink') and uv is not None:
                key = f'ink_{rear}_{part.atlas}'
                if key not in panels:
                    panels[key] = np.zeros_like(model.atlases[part.atlas])
                col = np.full((len(uv),3), 213, 'u1')
                col[either] = (120,193,255)
                col[both] = (255,182,17)
                col[all_views] = (255,55,91)
                panels[key][uv[:,1],uv[:,0]] = col
    if out:
        for key, img in panels.items():
            Image.fromarray(img).save(out / (key+'.png'))
    return result


def engraved_plate(model,key):
    """Select the plate containing a particular actuator centre. Include clipped corners."""
    node = next(n for n in model.nodes if n.get('extras',{}).get('ocs_control_id')==key)
    frame = model.transforms[node['name']]
    for j,p in enumerate(model.parts):
        if not p.atlas.startswith(('Instructor_Color','Console_Color')) or p.drive:
            continue
        coords = (p.xyz-frame[:3,3]*1000) @ frame[:3,:3]
        for ix in islands(p.faces):
            t = coords[ix]
            if np.ptp(t[:,1])>.02 or abs(t[:,1].mean())>4.7:
                continue
            face = t[:,(0,2)]
            if not (face.min(0)<0).all() or not (face.max(0)>0).all():
                continue
            uv, xyz, (r,g,b) = pixels(p,ix,model.atlases[p.atlas])
            local = (xyz-frame[:3,3]*1000) @ frame[:3,:3]
            mask = (r>145)&(g>120)&(b>100)
            x,_,z = local.T
            if 'uhf_' in key:
                # Exclude the circular plunger outline and tray itself.
                mask &= (abs(x)<24.6)&(abs(z)<13.49)&(np.hypot(x,z)>8.44)
            else:
                # The instructor plate is cut diagonally. Drop unused atlas
                # space and the arc that naturally passes behind the skirt.
                live = np.zeros(len(xyz),bool)
                for f in p.faces:
                    if all(v in ix for v in f):
                        a,c,d = p.uv[f]
                        st = (uv+.5-a) @ np.linalg.inv(np.vstack((c-a,d-a)))
                        live |= (st.min(1)>=0)&(st.sum(1)<=1.)
                mask &= live & (np.hypot(x,z)>14.5)
            assert mask.sum()>150, (key,mask.sum())
            return j,node['extras']['ocs_seat_id'],'actuated',key,uv[mask],xyz[mask]
    raise ValueError('No plate for '+key)


def close_legends(model):
    """Check the arresting hook and instructor trim from the same installed views."""
    targets = {}
    # The original and first two passes had the instructor hook one row
    # higher and TRIM above the knob on a combined five-label plate.
    legacy = not any(n.get('extras',{}).get('ocs_instrument') for n in model.nodes)
    if legacy:
        targets = {0: (-285.,-308.,-694.92), 1: (-285.,-178.,735.08), 2: (69.,-50.,735.56)}
    else:
        # Follow the installed control datums through the instrument
        # regrouping. Use the face offsets from the hook
        # and video-trim shafts, including the earlier instrumented GLBs.
        for index,name,delta in ((0,'ArrestingHook_Plunger',(0,-26.03,-1.36)),
                                (1,'Rear_ArrestingHook_Plunger',(0,-26.03,1.51)),
                                (2,'Rear_video_trim',(0,-17.36,.10))):
            targets[index] = model.transforms[name][:3,3]*1000+delta
    labels = ('pilot_hook','rear_hook','video')
    plates = {}
    for j, p in enumerate(model.parts):
        if p.node not in ('Pilot_Panels','Instructor_Panels') or not p.atlas.startswith('E3_Legends'):
            continue
        for ix in islands(p.faces):
            if len(ix)!=4:
                continue
            centre = p.xyz[ix].mean(0)
            for seat, location in targets.items():
                if np.linalg.norm(centre-location)>8.:
                    continue
                uv,xyz,(r,g,b) = pixels(p,ix,model.atlases[p.atlas])
                visible = .25*r+.55*g+.20*b>95
                if legacy and seat==2:
                    visible &= (xyz[:,0]<36.) & (xyz[:,1]>-45.)
                    assert visible.sum()>100
                else:
                    assert visible.sum()>1000, (seat,p.node,centre)
                assert seat not in plates, (seat,p.node,centre)
                plates[seat] = j,seat,'legends',labels[seat],uv[visible],xyz[visible]
    assert len(plates)==3
    areas = list(plates.values())
    result = {}
    for item, obs in zip(areas,trace(model,areas,False,close=True),strict=True):
        blocked = obs!=-1
        result[item[3]] = dict(samples=len(blocked), blocked=blocked.sum(0).tolist(),
                               both72=int(blocked[:,[0,6]].all(1).sum()))
    return result


def operated(model, path):
    """Recheck the real stencils behind both open charts and at every sequence stop."""
    snapshot = json.loads(path.read_bytes())
    assert model.hash==snapshot['sha256']
    data = snapshot['shafts']
    targets = [engraved_plate(model,p+'uhf_preset_set_btn') for p in ('','rear_')]
    targets.append(engraved_plate(model,'rear_ejection_sequence'))
    original = model.tri
    model.tri = original.copy()

    def set_pose(key,slot,parent=None):
        node = next(n for n in model.nodes if n.get('extras',{}).get('ocs_control_id')==key)
        name = node['name']
        world = np.asarray(data[key]['frames'][slot]).reshape(4,4).T
        if parent is not None:
            world = parent @ world
        motion = world @ np.linalg.inv(model.transforms[name])
        family = {name}
        def children(n):
            for i in n.get('children',()):
                family.add(model.nodes[i]['name'])
                children(model.nodes[i])
        children(node)
        indices = np.array([p.node in family for p in model.parts])[model.owner]
        assert indices.any(), key
        model.tri[indices] = original[indices] @ motion[:3,:3].T + 1000*motion[:3,3]
        return motion
    result = {}
    for p in ('','rear_'):
        set_pose(p+'uhf_preset_chart_guard',-1)
    for i in range(3):
        turn = set_pose('rear_ejection_sequence',i)
        tests = [targets[-1]] if i else targets
        for t,obs in zip(tests,trace(model,tests,False),strict=True):
            vis = obs!=-1
            result[t[3]+'/'+str(i)] = dict(samples=len(vis),blocked=vis.sum(0).tolist(),
                                          both72=int(vis[:,[0,6]].all(1).sum()))
        # Check the pointer in front of its index in both axial states.
        # Compose the real measured child pull with each parent detent.
        set_pose('rear_ejection_sequence_pull_btn',-1,turn)
        obs, = trace(model,[targets[-1]],False)
        vis = obs!=-1
        result[targets[-1][3]+'/pull/'+str(i)] = dict(
            samples=len(vis),blocked=vis.sum(0).tolist(),
            both72=int(vis[:,[0,6]].all(1).sum()))
    model.tri = original
    return result


def hardware_marks(model):
    """Locate the two pedestal sets, the armament plate and both regulators.

    Start from the installed geometry, without projected rectangles in an
    inspection screenshot. Windows below are plate-local millimetres. Test
    all bright texel centres in each legend using the actual GLB image.
    """
    for j,p in enumerate(model.parts):
        if p.node not in ('Pilot_Panels','Instructor_Panels'):
            continue
        if not p.atlas.startswith(('Console_Color','Instructor_Color')):
            continue
        seat = int(p.node=='Instructor_Panels')
        from deck_checks import rake
        turn=rake(8.5)
        regulator=EYES[seat]+[0.,-515.,0.]+turn@[355.,4.6,-642.4125]
        for ids in islands(p.faces):
            pos = p.xyz[ids]
            centre = (pos.min(0)+pos.max(0))/2
            size = np.ptp(pos,axis=0)
            oxy = np.linalg.norm(centre-regulator)<2.
            vertical = abs(centre[0])<2. and max(size)>140 and centre[1]<-300
            if oxy:
                boxes = dict(title=(-65,26,7,41),flow=(-32,1,-16,7),
                             emergency=(-49,-38,-13,-5),
                             diluter=(-7,-38,21.48,-5),supply=(21.48,-38,48,-5))
            elif vertical and 106<size[1]<109:
                boxes = dict(uhf_vol=(-5,-23,9,-18))
            elif vertical and 59<size[1]<62:
                boxes = dict(tacan_vol=(36,16,49,23),tacan_band=(-4.4,4,13,10.6))
            elif (not seat and abs(centre[2]+682.)<.02 and 99.<size[1]<103.
                  and pos[:,0].max()<-76 and -404.<pos[:,0].min()<-130
                  and -455.<centre[1]<-451):
                # Both parts use one engraving datum. A clipped inner
                # edge moves the bounds of the mesh, never the legend.
                centre = np.array([-239.,-453.,-682.])
                boxes = dict(select_position=(122,-16,154,-8.1),off=(143,-21,155,-16),
                             push=(124,-32.5,130,-19),pylons=(116,-51,139,-40),
                             missile=(-151,-11,-121,-1))
            else:
                continue
            uv,xyz,(r,g,b) = pixels(p,ids,model.atlases[p.atlas])
            ink = (r>155)&(g>128)&(b>92)
            x,y,z = (xyz-(regulator if oxy else centre)).T
            if oxy:
                y = -(xyz-regulator)@turn[:,2]
            if vertical:
                y = y/np.cos(np.radians(14.))
            for label,(a,b,c,d) in boxes.items():
                mask = ink & (x>=a) & (x<c) & (y>=b) & (y<d)
                if mask.sum()>=24:
                    yield j,seat,'hardware',label,uv[mask],xyz[mask]


def operated_marks(model,path):
    """Eleven radio settings, both band positions, all nine legal oxygen
    combinations and all six raised/lowered switch positions. The captured
    toggle child includes its parent's lift. The TACAN unit knob starts
    with the band selector in. Use each measured differential directly.
    """
    state = json.loads(path.read_bytes())
    assert model.hash==state['sha256']
    shafts = state['shafts']
    names = {n['extras']['ocs_control_id']:n['name'] for n in model.nodes
             if 'ocs_control_id' in n.get('extras',{})}
    marks = list(hardware_marks(model))
    assert len(set(item[1:4] for item in marks))==len(marks)==21
    original = model.tri
    model.tri = original.copy()
    bodies = {}
    def move(key,slot,delta=0.):
        name = names[key]
        if name not in bodies:
            bodies[name] = np.array([p.node==name for p in model.parts])[model.owner]
            assert bodies[name].any(),name
        ix = bodies[name]
        world = np.asarray(shafts[key]['frames'][slot]).reshape(4,4).T
        m = world @ np.linalg.inv(model.transforms[name])
        model.tri[ix] = original[ix] @ m[:3,:3].T + 1000*m[:3,3] + delta
    def stroke(key):
        q = np.asarray(shafts[key]['frames'])[:,12:15]
        return 1000*(q[-1]-q[0])
    result = {}
    try:
        for f in range(11):
            for prefix in ('','rear_'):
                for key in ('tacan_volume_knob','uhf_volume_knob'):
                    move(prefix+key,f)
                move(prefix+'tacan_channel_units',f%10,(f%2)*stroke(prefix+'tacan_band_sw'))
                supply,dilute = [(0,1),(1,0),(1,1)][f//3%3]
                move(prefix+'oxygen_supply_lever',supply)
                move(prefix+'oxygen_diluter_lever',dilute)
                move(prefix+'oxygen_emergency_lever',f%3)
            high = (f//3)%2
            move('select_jett_pull_btn',-1 if high else 0)
            move('select_jett_sw',f%3,(high-1)*stroke('select_jett_pull_btn'))
            move('select_jett_btn',f)
            for item,obs in zip(marks,trace(model,marks,False),strict=True):
                cover = obs!=-1
                key = str(item[1])+'/'+item[3]+'/'+str(f)
                result[key] = dict(samples=len(cover),blocked=cover.sum(0).tolist(),
                                   both72=int(cover[:,[0,6]].all(1).sum()))
    finally:
        model.tri = original
    return result


def main():
    sys.dont_write_bytecode = True
    from revision_check import at, MODEL
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', help='Also usable with a recorded pre-instrument revision')
    parser.add_argument('--actuated',action='store_true',
                        help='Read the matching browser transforms for chart and selector checks')
    args = parser.parse_args()
    model = Export(at(args.revision, MODEL))
    out = HERE / '_renders'
    if args.revision:
        out = out / ('ink_before_' + args.revision)
    out.mkdir(parents=True, exist_ok=True)
    checks = motion(model)
    checks['windows'] = windows(model, out)
    coverage = visibility(model, out)
    coverage['legends'] = close_legends(model)
    if args.actuated:
        coverage['actuated'] = operated(model, out/'instruments.json')
        if not args.revision:
            coverage['hardware'] = operated_marks(model,out/'instruments.json')
    report = dict(sha256=model.hash, eye_offsets_mm=OFFSETS, sweep=checks, coverage=coverage)
    (out / 'instrument_audit.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    print(model.hash, len(checks['rotors']), 'rotating assemblies,',
          checks['adjacent_pairs'], 'parallel pairs with overlapping radii,',
          len(checks['linear_flags']), 'slides including standby miniatures')
    for name, group in coverage.items():
        print(name, len(group), 'regions,', sum(r['samples'] for r in group.values()), 'points,',
              sum(sum(r['blocked']) for r in group.values()), 'blocked rays of',
              sum(r['samples']*len(r['blocked']) for r in group.values()),
              'including', sum(r['both72'] for r in group.values()), 'points blocked in both 72 mm eyes')
    assert not checks['conflicts'], checks['conflicts']
    if not args.revision:
        assert len(checks['windows']) >= 80
        assert sum('apertures' in w for w in checks['windows'].values())==2
        assert sum(w['key']=='hsi_df' and w['cells']==3 for w in checks['windows'].values())==2
        assert sum(s.endswith('Dial_HSI_range_flag') for s in checks['linear_flags'])==2
        assert len(checks['windows'])+sum(s.endswith('Dial_HSI_range_flag')
                                              for s in checks['linear_flags'])>=82
        assert len(checks['rotors']) >= 90 and len(model.spindles) >= 37
        assert sum('rails' not in v for v in checks['linear_flags'].values()) >= 8
        assert sum('rails' in v for v in checks['linear_flags'].values()) == 2
        assert len(coverage['ink']) >= 37
        assert not any(row['hidden_strokes'] for row in coverage['ink'].values())
        for prefix in ('','Rear_'):
            for scale in ('Airspeed','Altimeter','AOA','VSI'):
                key=prefix+'Needle_'+scale+'_0'
                row=coverage['ink'][key]
                assert row['samples']>100 and not any(row['blocked']),(key,row)
        hydraulic = [row for key,row in coverage['ink'].items() if 'Hydraulic' in key]
        assert len(hydraulic) == 4 and not any(any(row['blocked']) for row in hydraulic)
        assert len(coverage['arcs']) >= 56 and len(coverage['plates']) >= 80
        assert len(coverage['oxygen']) == 4 and len(coverage['indexers']) == 6
        for key, record in {**coverage['legends'],**coverage['indexers']}.items():
            assert not any(record['blocked'][:len(OFFSETS)]), (key,record)
        # Full text on the two HOOK bridges and the instructor VIDEO/TRIM
        # escutcheon must clear the guard/shank in close inspection too.
        assert set(coverage['legends'])=={'pilot_hook','rear_hook','video'}
        for key, record in coverage['legends'].items():
            assert record['samples']>=1641 and len(record['blocked'])>=16,(key,record)
            assert not any(record['blocked']),(key,record)
        hidden = {k:v for category in ('arcs','oxygen')
                  for k,v in coverage[category].items() if any(v['blocked'])}
        assert not hidden, hidden
        if args.actuated:
            assert len(coverage['actuated'])==8
            for key, record in coverage['actuated'].items():
                assert not any(record['blocked'][:len(OFFSETS)]), (key,record)
            assert len(coverage['hardware'])==231
            for key, record in coverage['hardware'].items():
                word = key.split('/')[1]
                assert not record['both72'], (key,record)
                # The forward face of the UHF housing is visible in
                # front of two stencil edges from the right. Keep all
                # nominal left, centre, and -110 mm rays open throughout.
                if word in ('off','pylons'):
                    assert not any(record['blocked'][:4]+record['blocked'][7:8]), (key,record)
                    assert max(record['blocked'][:7]) <= (24 if word=='off' else 8)
                elif word in ('tacan_band','tacan_vol','uhf_vol','missile','push','title','supply'):
                    assert not any(record['blocked']), (key,record)
                else:
                    assert not any(record['blocked'][:len(OFFSETS)]), (key,record)


if __name__ == '__main__':
    if sys.argv[-2:] == ['--','--trace']:
        trace_worker()
    else:
        main()
