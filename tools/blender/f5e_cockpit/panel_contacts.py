"""Finite contact around the fixed mounts on the two P-11 main castings.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Coordinates on a casting are local millimetres, X right and Z up. Reuse
the vacant strip between the two grip and gaiter charts. Plate texels never
overlap those parts. Keep AO in the red channel only. No directional light,
reflection or image of a needle, actuator, moving globe or guard is baked.
"""
import json
from collections import Counter

import bpy
import numpy as np

from . import b8_stick

# The nearest occupied columns in the installed atlas are 1102 and 1304.
# The 160 x 800 strips are rotated so the *long* dimension is X.
FIRST = 1123
WIDTH = 160
LENGTH = 800
# Preserve the narrow upper arcs in both UE half-float charts.
U = .473
SHIFT = .388
V = .94
MATERIAL = 'FS_36231 panel enamel'
FIXED = ('Gauge_', 'E3_Fasteners', 'RadarScope_APQ159', 'E3_AncillaryHardware',
         'E3_UpperHousing', 'E3_LowerStrip', 'AuxIntakeDoors', 'VideoTrimPlate',
         'E3_Annunciators', 'E3_LampCarrier', 'FireBar_', 'F2_Fire_')


def contacts(parent):
    """Take contact edges only from opaque fixed parts seated on this plane."""
    for obj in parent.children:
        if obj.type != 'MESH' or not obj.name.removeprefix('Rear_').startswith(FIXED):
            continue
        if 'ocs_control_id' in obj and obj.get('ocs_control_kind') != 'indicator_lamp':
            continue
        assert 'ocs_instrument' not in obj and not obj.animation_data
        mesh = obj.data
        points = [obj.matrix_local @ v.co * 1000 for v in mesh.vertices]
        for face in mesh.polygons:
            p = [points[i] for i in face.vertices]
            rise = max(-v.y for v in p)
            if rise < .2 or min(v.z for v in p) < -400:
                continue
            for a,b in zip(p[-1:]+p[:-1],p):
                if abs(a.y) <= .075 and abs(b.y) <= .075:
                    # AJ5 heads settle .06 mm into their seats. Ignore
                    # faces inside the casting, even on a stationary part.
                    yield (a.x,a.z,b.x,b.z,rise,obj.name)


def field(edges):
    """Irradiance lost to a local wall of height h at distance d.

    The integral over the receiving hemisphere gives (1-d/hypot(d,h))/2.
    Limit it to the near field, take the strongest contact at a corner
    and integrate the pixel footprint before encoding. This keeps narrow
    lands legible even where two flanges nearly meet.
    """
    samples = 3
    x = ((np.arange(LENGTH*samples)+.5)/samples-LENGTH/2)/V
    z = ((np.arange(WIDTH*samples)+.5)/samples-WIDTH/2-SHIFT)/U-246
    blocked = np.zeros((len(x),len(z)), dtype=np.float32)
    for ax,az,bx,bz,h,_ in edges:
        i,j = np.searchsorted(x,[min(ax,bx)-9,max(ax,bx)+9])
        k,l = np.searchsorted(z,[min(az,bz)-9,max(az,bz)+9])
        dx,dz = bx-ax,bz-az
        span = dx*dx+dz*dz
        if span < 1.e-8:
            continue
        a,b = x[i:j,None]-ax,z[None,k:l]-az
        t = np.clip((a*dx+b*dz)/span,0.,1.)
        d = np.hypot(a-t*dx,b-t*dz)
        shadow = .5*(1.-d/np.hypot(d,min(h,4.2)))*np.maximum(1.-(d/9.)**2,0.)**2
        patch = blocked[i:j,k:l]
        np.maximum(patch,shadow,out=patch)
    loss = blocked.reshape(LENGTH,samples,WIDTH,samples).mean((1,3))
    return (255-4*np.rint(loss*255/4)).astype(np.uint8)


def bake(out):
    """Reserve two separate charts on the existing installed PBR sheet."""
    bpy.context.view_layer.update()
    report = []
    gray = bpy.data.materials['FS_36231_DARK_GULL_GRAY']
    sockets = gray.node_tree.nodes['Principled BSDF'].inputs
    linear = np.array(sockets['Base Color'].default_value[:3])
    srgb = np.rint((1.055*linear**(1/2.4)-.055)*255)
    gm = [round(sockets[k].default_value*255) for k in ('Roughness','Metallic')]

    def paint(sheets):
        for seat,name in enumerate(('F5E_FrontMainPanel','F2_RearMainPanel')):
            edges = list(contacts(bpy.data.objects[name]))
            sources = Counter(edge[-1] for edge in edges)
            assert any('Gauge_RPM' in k for k in sources)
            assert any('Gauge_Airspeed' in k for k in sources)
            assert any('RadarScope_APQ159' in k for k in sources)
            ao = field(edges)
            assert ao.min() < 195 and ao.max() == 255
            patch = np.s_[seat*LENGTH:(seat+1)*LENGTH,FIRST:FIRST+WIDTH]
            sheets[0][patch] = srgb
            sheets[1][patch][:,:,0] = ao
            sheets[1][patch][:,:,1:] = gm
            sheets[2][patch] = (128,128,255)
            report.append(dict(seat=seat, edges=sources, contact_texels=int((ao<255).sum()),
                               minimum=int(ao.min()), enamel_rgb=srgb.tolist(), gm=gm))

    mat = b8_stick.atlas(installed=True, panel_charts=paint).copy()
    mat.name = MATERIAL
    assert len(report)==2
    (out/'panel_contacts.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n','utf8')


def assign():
    """Project onto flat forward-facing enamel only, never the hidden back."""
    for seat,name in enumerate(('Pilot_Fittings','Instructor_Fittings')):
        mesh = bpy.data.objects[name].data
        assert not mesh.uv_layers
        plain = mesh.materials.find('FS_36231_DARK_GULL_GRAY')
        assert plain >= 0
        painted = len(mesh.materials)
        mesh.materials.append(bpy.data.materials[MATERIAL])
        uv = mesh.uv_layers.new(name='UVMap',do_init=False)
        count = 0
        for f in mesh.polygons:
            if f.material_index != plain:
                continue
            pts = [mesh.vertices[i].co*1000 for i in f.vertices]
            if any(abs(p.y-700.)>.001 for p in pts):
                continue
            if f.normal.y > .999:
                # Before buried-face removal the pilot lamp carrier
                # has a coplanar rear face. It is never a receiver.
                assert seat==0 and len(pts)==4 and abs(f.area-.006076)<1.e-7
                continue
            assert f.normal.y<-.999
            f.material_index = painted
            for j,p in zip(f.loop_indices,pts):
                u,v = WIDTH/2+SHIFT+(p.z+246)*U, LENGTH/2+p.x*V
                assert 3<u<WIDTH-3 and 20<v<LENGTH-20
                uv.data[j].uv = ((FIRST+u)/2048, 1-(seat*LENGTH+v)/2048)
            count += 1
        assert count == (99,89)[seat], (name,count)
        mesh.update()
