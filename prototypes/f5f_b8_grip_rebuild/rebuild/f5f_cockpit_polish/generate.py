# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Resculpt the evaluated tandem B-8 pair. Blender 5.3, metric export."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BATCH = HERE.parent / 'p11b_f5f_cockpit_vr_coalesce'
GLB = HERE / 'f5f_2seat.glb'
SOURCE_SHA = '745778a042cd499c6b3907e1a1d8a427522d08ed7c9f98393ed23b01f9b671c2'
RELEASE = np.array([-4.6, -4.3, .65])
SEARCH = np.array([-1.6, -3.8, -4.0])
# Right, forward, up relative to the ferrule. Original stock and both pivots stay fixed.
BASE = np.array([0., -30., 113.])
RFU = np.array([[1,0,0],[0,0,1],[0,-1,0]])


def ease(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def body(points):
    # Vertex spans are the evaluated islands of the pinned P-11b assembly.
    # Carry split normals, checkering, UV seams and contact faces along with their die.
    q = points - BASE
    x,y,z = q[:1519].T.copy()  # shell and both backstrap fasteners
    aft = ease(13, -2, y-.19*z)
    # Roll the lower palm aft and tuck the neck hard under the crown.
    spine = -3.1*np.exp(-((z-54)/30)**2) + 3.6*np.exp(-((z-112)/16)**2)
    side = ease(2, 16, abs(x))
    q[:1519,1] += spine*ease(17,50,z)*(aft + .27*side*(1-aft))
    q[:1519,0] *= 1.-.105*np.exp(-((z-98)/22)**2)*ease(5,14,abs(x))
    # Three finger pads with unequal pitches, fading out before the insert rims.
    knuckles = np.interp(z, [28,33,43,56.6,71.1,83.5,92], [0,.6,-.45,-.6,-.4,-.7,0])
    q[:1519,1] += knuckles*ease(11,18,y-.19*z)*ease(15,5,abs(x))
    # Flatten the outboard palm shelf into a rolled tongue, rounding its plan corners.
    flange = ease(17,28,x)*ease(12,22,z)*ease(34,26,z)
    q[:1519,0] -= flange*1.3
    q[:1519,1] += flange*5.
    q[:1519,2] += flange*(-.54*(z-24.)-.07*(x-23.)+.035*y)
    # Carry the entire release socket out onto its own overhanging shoulder.
    # Keep the trim race untouched. Pull the left wall in below the ledge.
    port = ease(-5.8,-12.7,x)*ease(119,139,z)
    q[:1519] += port[:,None]*RELEASE
    lobes = ease(-16,-25,x)*ease(114,130,z)*ease(147,134,z)
    q[:1519,0] += 4.9*lobes
    q[:1519,1] += 2.4*lobes
    q[:1519,2] += 1.2*lobes
    q[1925:2167] += RELEASE  # bezel and well
    # Broaden the lower transverse moulding behind the steering plunger.
    tail = ease(19,-10,q[2708:2872,1])
    q[2708:2872,1] -= tail*2.4
    q[2708:2872,0] -= tail*1.2
    # A straighter rising pedestal blending into the thumb cheek. Keep the
    # final land, gland and pivot together so the boot bears at both stops.
    x,y,z = q[3171:3365].T.copy()
    ramp = ease(49,78,z)
    q[3171:3365] += ramp[:,None]*SEARCH
    q[3171:3365,0] -= 2.7*np.sin(np.pi*ramp)*ease(-6,-16,x)
    q[3171:3365,0] += 1.65*ease(76,53,z)
    q[3171:3365,1] -= 2.3*np.sin(np.pi*ramp)
    q[3365:3421] += SEARCH
    return q + BASE


def tool(part, p):
    x,y,z = p.T
    q = p.copy()
    if part == 'stick_roll':
        return body(p)
    if part == 'weapon_release':
        q[:,2] += 1.48*ease(0,6,z)
        q[:,:2] *= (1.+.033*ease(2,6,z))[:,None]
    if part == 'nosewheel_steering':
        normal = np.array([.54,.84,-.05])
        q += 1.24*ease(.1,3.,p@normal)[:,None]*normal
    if part == 'trim_roll':
        normal = np.array([0,-.468,.88372])
        h = p@normal
        radial = p-h[:,None]*normal
        q += (.085*np.sin(np.pi*ease(2.7,10.25,h)))[:,None]*radial
    if part == 'radar_search':
        # Compress the fluted crown without displacing the spherical bearing.
        q[:,2] -= 1.06*ease(.8,3.6,z)+1.85*ease(4.5,12.7,z)
        q[:,0] *= 1.+.16*ease(3,9,z)
    if part == 'stick_trigger':
        # Leave pin, guides and backside intact. The shoe curls out below the finger.
        curl = ease(-18,-34,z)
        q[:,1] += 3.8*curl*ease(-12,0,y)
        q[:,0] *= 1.+.085*curl*ease(-8,0,y)
    return q


def sculpt(doc, binary):
    def stream(i):
        a = doc['accessors'][i]
        view = doc['bufferViews'][a['bufferView']]
        assert a['componentType']==5126 and a['type']=='VEC3' and not view.get('byteStride')
        return np.frombuffer(binary,'<f4',3*a['count'],view['byteOffset']+a.get('byteOffset',0)).reshape(-1,3)

    nodes = {n['extras']['ocs_control_id']:n for n in doc['nodes'] if 'ocs_control_id' in n.get('extras',{})}
    assert len(nodes)==456
    switch = nodes['compass_light_sw']['extras']
    assert switch['ocs_axis']=='x' and switch['ocs_range_deg']==-34.
    switch['ocs_range_deg'] = 34.
    for part in ('stick_roll','radar_search','stick_trigger','weapon_release','nosewheel_steering','trim_roll'):
        pair = [nodes[prefix+part] for prefix in ('front_','rear_')]
        for n in pair:
            if part in ('weapon_release','radar_search'):
                shift = RELEASE if part=='weapon_release' else SEARCH
                n['translation'] = (n['translation'] + shift@RFU.T/1000).tolist()
        a,b = [doc['meshes'][n['mesh']]['primitives'][0]['attributes'] for n in pair]
        assert a==b  # shared position, normal and UV streams
        xyz, normals = stream(a['POSITION']), stream(a['NORMAL'])
        p = xyz@RFU*1000.
        q = tool(part,p)
        changed = np.max(abs(q-p),axis=1)>1e-7
        if part=='stick_roll':
            assert len(p)==4155 and not changed[3421:].any()
        # Inverse transpose of the local deformation gradient at each vertex.
        delta = np.eye(3)*.001
        J = np.stack([(tool(part,p+d)-tool(part,p-d))/.002 for d in delta],axis=1)[changed]
        assert np.linalg.det(J).min()>.05, (part, np.linalg.det(J).min())
        v = np.linalg.solve(J,(normals[changed]@RFU)[...,None])[...,0]
        normals[changed] = (v/np.linalg.norm(v,axis=1)[:,None])@RFU.T
        xyz[changed] = q[changed]@RFU.T/1000.
        doc['accessors'][a['POSITION']].update(min=xyz.min(0).tolist(),max=xyz.max(0).tolist())
        print(part, changed.sum(), 'of', len(xyz), flush=True)


def build():
    raw = (BATCH/GLB.name).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==SOURCE_SHA
    end = 20+int.from_bytes(raw[12:16],'little')
    doc, binary = json.loads(raw[20:end]), bytearray(raw[end+8:])
    sculpt(doc,binary)
    from mould import extend
    mesh = next(n['mesh'] for n in doc['nodes'] if n['name']=='stick_roll_Front')
    part, = doc['meshes'][mesh]['primitives']
    binary = extend(doc,binary,part['attributes'],part['indices'],BASE,RFU)
    doc['asset']['generator'] = 'OpenCombatSim F-2 / P-11c B-8 dies over P-11b'
    head = json.dumps(doc,separators=(',',':')).encode()
    head += b' '*(-len(head)%4)
    GLB.write_bytes(struct.pack('<4sIII4s', b'glTF',2,28+len(head)+len(binary),len(head),b'JSON')
                    +head+struct.pack('<I4s',len(binary),b'BIN\0')+binary)


if __name__=='__main__':
    sys.path.insert(0,str(HERE))
    build()
    from verify import check
    check(GLB, '--full' in sys.argv)
