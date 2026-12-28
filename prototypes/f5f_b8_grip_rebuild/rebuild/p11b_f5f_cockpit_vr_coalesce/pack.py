# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Repack only the audited repository export. Never open the study images."""
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'p11_f5f_rear_station_assembled_2seat/f5f_2seat.glb'
TARGET = HERE / SOURCE.name
PROTECTED = HERE.parent / 'p11a_cockpit_audit/protected.json'
LAMP = 'F2_Annunciators'
HOOD = 'E3_RubberHood'
DISPLAYS = {'Dial_APQ159': 'OCS_RADAR_SCOPE', 'Rear_Dial_APQ159': 'OCS_RADAR_REPEATER',
            'OpticalSight_CombinerGlass': 'OCS_HUD'}


class Input:
    def __init__(self, path):
        raw = path.read_bytes()
        self.hash = sha256(raw).hexdigest()
        assert struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw))
        end = 20 + int.from_bytes(raw[12:16], 'little')
        self.doc = json.loads(raw[20:end])
        self.data = memoryview(raw)[end+8:]
        self.nodes = self.doc['nodes']
        self.parents = {i: k for k, n in enumerate(self.nodes) for i in n.get('children', [])}

    def sections(self, i):
        n = self.nodes[i]
        return self.doc['meshes'][n['mesh']]['primitives'] if 'mesh' in n else []

    def view(self, index):
        v = self.doc['bufferViews'][index]
        assert not v.get('byteStride')
        start = v.get('byteOffset', 0)
        return self.data[start:start+v['byteLength']]

    @lru_cache(None)
    def array(self, index):
        a = self.doc['accessors'][index]
        dim = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        dtype = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
        raw = np.frombuffer(self.view(a['bufferView']), dtype, a['count']*dim, a.get('byteOffset', 0))
        raw = raw.reshape(-1, dim)
        return raw.astype('f')/65535 if a.get('normalized') else raw

    @lru_cache(None)
    def chart(self, index):
        img = self.doc['images'][self.doc['textures'][index]['source']]
        return Image.open(io.BytesIO(self.view(img['bufferView']))).convert('RGB')

    def owner(self, i):
        while i is not None:
            e = self.nodes[i].get('extras', {})
            if 'ocs_control_id' in e:
                return e
            i = self.parents.get(i)
        return {}

    def installed(self, i, vertices):
        while i is not None:
            assert 'rotation' not in self.nodes[i] and 'scale' not in self.nodes[i]
            vertices = vertices + self.nodes[i].get('translation', [0]*3)
            i = self.parents.get(i)
        return vertices


class Output:
    def __init__(self, src):
        self.data, self.cache, self.slots = bytearray(), {}, {}
        self.doc = {key: deepcopy(src.doc[key]) for key in ('asset','nodes','scenes','scene','samplers')}
        self.doc['asset']['generator'] = 'OpenCombatSim P-11b / Blender 5.3 P-11 + rigid repack'
        for key in ('accessors', 'bufferViews', 'images', 'textures', 'materials', 'meshes'):
            self.doc[key] = []
        assert all(t == dict(sampler=0, source=i) for i,t in enumerate(src.doc['textures']))
        for img in src.doc['images']:
            self.texture(img['name'], src.view(img['bufferView']))

    def append(self, key, value):
        arr = self.doc[key]
        arr.append(value)
        return len(arr)-1

    def view(self, payload, **fields):
        idx = self.append('bufferViews', dict(buffer=0, byteOffset=len(self.data),
                          byteLength=len(payload), **fields))
        self.data.extend(payload)
        self.data.extend(bytes(-len(payload) % 4))
        return idx

    def texture(self, name, payload):
        if isinstance(payload, Image.Image):
            f = io.BytesIO()
            payload.save(f, format='PNG', compress_level=9)
            payload = f.getvalue()
        image = self.append('images', dict(name=name, mimeType='image/png', bufferView=self.view(payload)))
        return dict(index=self.append('textures', dict(sampler=0, source=image)))

    def accessor(self, key, array):
        attrs = {}
        if key == 'indices':
            kind = 5121 if array.max() < 255 else 5123
            assert array.max() < 65535
            array = array.astype('u1' if kind == 5121 else '<u2')
        else:
            kind, array = 5126, array.astype('<f4')
        if key == 'POSITION':
            attrs.update(min=array.min(axis=0).tolist(), max=array.max(axis=0).tolist())
        raw = array.tobytes()
        token = (key, kind, raw)
        if token not in self.cache:
            v = self.view(raw, target=34963 if key == 'indices' else 34962)
            self.cache[token] = self.append('accessors', dict(bufferView=v, componentType=kind,
                count=len(array), type=('SCALAR','VEC2','VEC3')[array.shape[1]-1], **attrs))
        return self.cache[token]

    def material(self, obj):
        if obj['name'] not in self.slots:
            self.slots[obj['name']] = self.append('materials', obj)
        return self.slots[obj['name']]

    def save(self):
        self.doc['buffers'] = [dict(byteLength=len(self.data))]
        header = json.dumps(self.doc, separators=(',', ':')).encode()
        header += b' ' * (-len(header) % 4)
        TARGET.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(self.data), len(header), b'JSON')
                           + header + struct.pack('<I4s', len(self.data), b'BIN\0') + self.data)


def srgb(rgb):
    x = np.clip(rgb, 0, 1)
    return np.rint(255*np.where(x < .0031308, 12.92*x, 1.055*x**(1/2.4)-.055)).astype('uint8')


def swatch(indices, count):
    # A flat finish needs no directional chart. Color the vertex graph onto
    # a mod-13 parabola. No three of these texel centers are collinear, even
    # in half precision. This also keeps MikkTSpace defined on every facet.
    neighbors = [set() for _ in range(count)]
    for a,b,c in indices.reshape(-1,3).tolist():
        neighbors[a].update((b,c))
        neighbors[b].update((c,a))
        neighbors[c].update((a,b))
    value = np.full(count,-1,dtype=int)
    for v in sorted(range(count),key=lambda j: -len(neighbors[j])):
        used = {value[i] for i in neighbors[v]}
        value[v] = next(j for j in range(13) if j not in used)
    return np.column_stack((value, (value*value)%13)) + 2


class Board:
    """Block-aligned cells. Preserve the legend pixels at exactly their original texel density."""
    def __init__(self, src, side, name):
        self.src, self.side = src, side
        self.lamps = name == LAMP
        self.images = [Image.new('RGB', (side,side), fill) for fill in
                       [(0,0,0), (255,128,0), (128,128,255), (0,0,0)]]
        self.material = dict(name=name, doubleSided=False)
        self.cache = {}
        self.x = self.y = self.row = 0

    def put(self, mat, uv, indices, cid=None, light=None):
        pbr = mat['pbrMetallicRoughness']
        textured = 'baseColorTexture' in pbr
        if textured:
            index = pbr['baseColorTexture']['index']
            size = np.array(self.src.chart(index).size)
            st = uv.astype('d')*size
            low = np.floor(st.min(0)).astype(int)-1
            wh = np.ceil(st.max(0)).astype(int)+1-low
            key = (cid, index, *low, *wh)
        else:
            key = (cid, mat['name'])
            wh = np.array([16,16])
        if key not in self.cache:
            if textured:
                box = tuple((*low, *(low+wh)))
                maps = [np.asarray(self.src.chart(j).crop(box)) for j in
                        (index, pbr['metallicRoughnessTexture']['index'], mat['normalTexture']['index'])]
            else:
                color = srgb(pbr['baseColorFactor'][:3])
                orm = np.rint([255, 255*pbr['roughnessFactor'], 255*pbr['metallicFactor']])
                maps = [np.full((*wh[::-1],3), v, dtype='uint8') for v in (color, orm, (128,128,255))]
            if self.lamps:
                # Dark surround, one mask per control, mechanical shutters have zero radiance.
                mask = np.max(maps[0], axis=2).astype(float) if textured else np.ones(wh[::-1])
                mask = np.clip((mask-mask.min())/max(1, np.ptp(mask)),0,1) if textured else mask
                maps.append(srgb(mask[...,None] * np.array(light if light else [0]*3)))
            gap = 8
            w,h = map(int, (wh+2*gap+3)//4*4)
            if self.x+w > self.side:
                self.x, self.y, self.row = 0, self.y+self.row, 0
            assert self.y+h <= self.side
            origin = self.x+gap, self.y+gap
            for dest, pixels in zip(self.images, maps):
                dest.paste(Image.fromarray(np.pad(pixels, ((gap,h-wh[1]-gap),(gap,w-wh[0]-gap),(0,0)),
                                                  mode='edge')), (self.x,self.y))
            self.cache[key] = origin
            self.x += w
            self.row = max(self.row, h)
        origin = self.cache[key]
        chart = st-low if textured else swatch(indices, len(uv))
        return (chart+origin)/self.side

    def bind(self, out):
        name = self.material['name']
        color,orm,normal,emission = self.images
        orm_index = out.texture(name+'_ORM', orm)
        self.material.update(pbrMetallicRoughness=dict(baseColorTexture=out.texture(name+'_Color', color),
                             metallicRoughnessTexture=orm_index), occlusionTexture=orm_index)
        self.material.update(normalTexture=out.texture(name+'_Normal', normal))
        if self.lamps:
            self.material.update(emissiveTexture=out.texture(name+'_Emission', emission), emissiveFactor=[0,0,0])


def emission(cid, mat):
    label = cid.removeprefix('rear_')
    if label == 'oxygen_flow_indicator':
        return None
    if label in ('gear_warning_lamp',):
        return [1, .026, .006]
    if label in ('fcr_lamp','radar_ex_g_lamp','radar_fail_lamp'):
        return [1,.71,.013]
    if label.startswith('radar_'):
        return [1,.97,.84]
    if label.startswith('gear_down_lamp'):
        return [.033,1,.19]
    return mat['extras']['ocs_lens_rgb']


def orient(parts, edit):
    # Do not move vertices. Split the normal at a boundary between differently
    # oriented sheets. Retain a return face only for measured two-way visibility.
    tri = parts['indices'].reshape(-1,3)
    flip = np.zeros(len(tri),bool)
    flip[edit['flip']] = True
    ix = np.vstack((tri[~flip],tri[flip,::-1],tri[edit['both'],::-1]))
    count = len(parts['POSITION'])
    ix[(~flip).sum():] += count
    vertices, remap = np.unique(ix, return_inverse=True)
    for key in ('POSITION','NORMAL','TEXCOORD_0'):
        parts[key] = parts[key][vertices % count]
    parts['NORMAL'][vertices>=count] *= -1
    parts['indices'] = remap.reshape(-1,1)


def subset(parts, mask):
    tri = parts['indices'].reshape(-1,3)
    vertices, ix = np.unique(tri[mask], return_inverse=True)
    return {k:v[vertices] if k!='indices' else ix.reshape(-1,1) for k,v in parts.items()}


def separate_hood(parts):
    # P-11 joins the APQ-159 cup and 44 faces of upper sight trim under
    # one rubber finish. Isolate the ten 36-point rings from annunciators.radar
    # in the pilot's untransformed frame. Keep the common finish UVs intact.
    xyz = parts['POSITION'] * 1000
    radius = np.linalg.norm(xyz[:,:2] - [16, -320], axis=1)
    cup = (radius > 50) & (radius < 55.01) & (xyz[:,2] >= -658.01) & (xyz[:,2] <= -611.99)
    assert np.all(xyz[~cup,1] > -51)
    corners = cup[parts['indices'].reshape(-1,3)]
    mask = corners.all(axis=1)
    assert np.array_equal(mask,corners.any(axis=1)) and mask.sum() == 9*36*2
    return subset(parts,mask), subset(parts,~mask)


def generate():
    src = Input(SOURCE)
    winding = json.loads((HERE/'_renders/orientation.json').read_bytes())
    assert winding['sha256'] == src.hash
    assert src.hash == json.loads(PROTECTED.read_bytes())['files']['P-11']['sha256']
    out = Output(src)
    lamps, palette = Board(src,2048,LAMP), Board(src,2048,'F2_Finishes')
    addresses = {}
    hood = None
    for i,node in enumerate(out.doc['nodes']):
        if 'mesh' not in node:
            continue
        owner, name = src.owner(i), node['name']
        groups = defaultdict(list)
        for p in src.sections(i):
            mat = deepcopy(src.doc['materials'][p['material']])
            original = mat['name']
            if mat.get('alphaMode') != 'BLEND':
                mat['doubleSided'] = False
            parts = {k:src.array(p['attributes'][k]) for k in ('POSITION','NORMAL','TEXCOORD_0')}
            parts['indices'] = src.array(p['indices']).astype('i')
            edit = winding['edits'].get(name,{}).get(original)
            if edit:
                orient(parts, edit)
            uv = parts['TEXCOORD_0']
            cid = owner.get('ocs_control_id')
            lens = owner.get('ocs_lens_material') == original
            indicator = owner.get('ocs_control_kind') == 'indicator_lamp'
            if indicator or lens:
                active = lens or (indicator and 'ocs_lens_material' not in owner and original != 'Black oxide steel')
                rgb = emission(cid, mat) if active else None
                uv = lamps.put(mat, uv, parts['indices'], cid, rgb)
                if active:
                    assert cid not in addresses
                    addresses[cid] = dict(node=name, source=original, rgb=rgb)
                    node.setdefault('extras', {})['ocs_atlas_id'] = cid
                mat = lamps.material
            elif name in DISPLAYS:
                mat['name'] = DISPLAYS[name]
            elif original == 'Oxygen gauge crystal':
                mat['name'] = 'Domed instrument crystal'
            elif original == 'Blown acrylic' and name != 'Intercockpit_Windblast_Screen':
                if name == 'WindscreenBow_Front':
                    # The flat magnetic compass window shares the source slot with
                    # the exterior. Keep its chart separate from weather effects.
                    tri = parts['indices'].reshape(-1,3)
                    window = np.ptp(parts['POSITION'][tri,2],axis=1) == 0
                    assert window.sum() == 46
                    groups[out.material(deepcopy(mat))].append((subset(parts,window),original))
                    parts = subset(parts,~window)
                mat['name'] = 'OCS_CANOPY_GLASS'
                xyz = src.installed(i, parts['POSITION'])
                # One installed flow coordinate (+V aft). Angular scale separates
                # the two narrowest nose corners at half precision.
                uv = np.column_stack((.5+1.0106*np.arctan2(xyz[:,0], xyz[:,1]+.35)/np.pi,
                                      (xyz[:,2]+1.4)/3.8))
                assert uv.min() >= 0 and uv.max() <= 1
            elif mat.get('alphaMode') != 'BLEND' and original not in (
                    'Silvered mirror','Utility reflector','Utility diffuser'):
                color = mat['pbrMetallicRoughness'].get('baseColorTexture')
                # Place small engraved insets on the same page as the moving hardware.
                # Do not resample the mixed-resolution quadrant, large casts or panel sheets.
                inset = (color and color['index'] in (2,5,8,14) and cid and len(src.sections(i))>1
                         and np.ptp(uv, axis=0).max()*2048 < 400)
                if color and not inset:
                    mat['name'] = src.doc['images'][color['index']]['name'] + '_PBR'
                    mat.pop('extras', None)
                else:
                    uv = palette.put(mat, uv, parts['indices'])
                    mat = palette.material
            parts['TEXCOORD_0'] = uv
            if name=='Pilot_Fittings' and original=='Folded rubber':
                assert node == {'name':name, 'mesh':node['mesh']} and i not in src.parents
                assert hood is None and mat is palette.material
                hood, parts = separate_hood(parts)
            groups[out.material(mat)].append((parts, original))
        merged = []
        for slot, group in groups.items():
            # Same rigid frame only. No attachments move across pivots or pick boundaries.
            streams, ranges = defaultdict(list), []
            offset = 0
            for parts, old in group:
                for k, v in parts.items():
                    streams[k].append(v+offset if k=='indices' else v)
                offset += len(parts['POSITION'])
                ranges.append((old,len(parts['indices'])//3))
            accessors = {k:out.accessor(k, np.concatenate(seq)) for k,seq in streams.items()}
            indices = accessors.pop('indices')
            merged.append(dict(attributes=accessors, indices=indices, material=slot,
                               extras=dict(source_runs=ranges)))
        node['mesh'] = out.append('meshes', dict(name=name, primitives=merged))
    # An additional scene root keeps every prior mesh index, pivot and parent.
    attributes = {k:out.accessor(k,v) for k,v in hood.items()}
    cup = dict(indices=attributes.pop('indices'), attributes=attributes,
               material=out.material(palette.material), extras=dict(source_runs=[('Folded rubber',648)]))
    mesh = out.append('meshes', dict(name=HOOD, primitives=[cup]))
    root = out.append('nodes', dict(name=HOOD, mesh=mesh))
    out.doc['scenes'][out.doc['scene']]['nodes'].append(root)
    for node in out.doc['nodes']:
        extra = node.get('extras', {})
        if extra.get('ocs_control_id') in addresses:
            extra['ocs_lens_material'] = LAMP
    assert len(addresses) == 110
    lamps.bind(out)
    palette.bind(out)
    # Keep the per-range lighting and aperture roles when several sections share an atlas.
    out.doc['extras'] = dict(lens_channels=addresses, source_roles={m['name']:m['extras']
        for m in src.doc['materials'] if 'extras' in m and 'ocs_lens_rgb' not in m['extras']})
    out.save()
    print('bytes', TARGET.stat().st_size, 'primitives', sum(len(m['primitives']) for m in out.doc['meshes']),
          'materials', len(out.slots), 'images', len(out.doc['images']), 'channels', len(addresses))


if __name__ == '__main__':
    generate()
