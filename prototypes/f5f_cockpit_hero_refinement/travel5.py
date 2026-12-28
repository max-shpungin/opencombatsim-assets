# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 3, exported two-seat mechanical checks, glTF right/up/aft mm.

blender -b --factory-startup --python-exit-code 1 -P travel5.py -- f5f_2seat.glb

Use P11's signed strokes, journals and analytical F-2 canopy mechanism.
Tests sampled surface intersections, with surrounding equipment at rest
unless paired below. This does not drive a renderer, simulate a crew,
test picking, or establish continuous clearance between samples.
"""
from copy import copy
from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path
import sys
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / 'p11_f5f_rear_station_assembled_2seat'))
from hood_audit import AFT, PILOT, CHAINS, LIMIT, PIVOTS, partition, rigid, touch_only
from hotas_checks import Flight, socket_joint
from instrument_audit import Export
from motion_audit import guarded
from trim_checks import bvh, clearance, handle, lamp, pin


class Installed(Flight):
    """Retain P11 trajectories so independent controls can be tested together."""

    def __init__(self, model):
        super().__init__(model, None)
        self.paths = {}
        self.low = model.tri.min(1)
        self.high = model.tri.max(1)

    def sweep(self, key, *args, **kwargs):
        self.paths[key] = super().sweep(key, *args, **kwargs)
        return self.paths[key]

    def stationary(self, key, poses, *others):
        """All fixed triangles within the actual motion bounds, including mounts."""
        part = self.xyz(key)
        motion = [self.move(part, q) for q in poses]
        lo = np.minimum.reduce([t.min((0, 1)) for t in motion])
        hi = np.maximum.reduce([t.max((0, 1)) for t in motion])
        # Include complete wall sections outside the stroke for radial rays.
        take = ((self.low <= hi+2.) & (self.high >= lo-2.)).all(1)
        for other in (key, *others):
            take &= self.tags != self.name[other]
        ids = np.flatnonzero(take)
        assert len(ids), (key, 'no mounting geometry')
        fixed = bvh(self.m.tri[ids])
        samples = [bvh(t) for t in motion]
        n = 0
        for j, tree in enumerate(samples):
            contacts = tree.overlap(fixed)
            if contacts:
                a, b = contacts[0]
                if not n:
                    first = dict(sample=j, moving_triangle=a, stationary_triangle=int(ids[b]),
                                 obstacle=str(self.tags[ids[b]]))
                n += len(contacts)
        self.notes[key].update(fixed_poses=len(samples), fixed_hits=n)
        if n:
            raise AssertionError((key, n, first))
        return fixed, samples

    def chaff(self, key, cast):
        # R4 and P11 had two separate 16-sided sleeves. quadrants.shoulder
        # replaces both with a single continuous 22-sided machined bore.
        # Keep the original joint check on the older layout.
        t = self.m.transforms[self.name[key]][:3, :3]
        body = (cast-self.center(key)) @ t
        radius = np.linalg.norm(body[:, :, 1:], axis=2)
        wall = body[(abs(radius-6.72) < .001).all(1) & (np.ptp(body[:, :, 0], axis=1) > 1.)]
        if len(wall) != 44:
            self.notes[key]['bore_seat_error_mm'] = socket_joint(body)
            return
        angle = np.arange(22)*np.pi/11
        for end in (-2.36, 1.94):
            ring = wall[abs(wall[:, :, 0]-end) < .001]
            expected = np.column_stack([angle*0+end, np.cos(angle)*6.72, np.sin(angle)*6.72])
            dist = np.linalg.norm(expected[:, None]-ring, axis=2)
            assert len(ring) == 66 and max(dist.min(0).max(), dist.min(1).max()) < .001, key
        cap = (self.xyz(key)-self.center(key)) @ t
        gap = 6.72*np.cos(np.pi/22)-np.linalg.norm(cap[:, :, 1:], axis=2).max()
        stopped = cap[:, :, 0].min()+self.extras[key]['ocs_travel_mm']+2.36
        assert gap > .26 and stopped > .30, (key, gap, stopped)
        self.notes[key].update(bore_sides=22, lower_bound_mm=gap, stop_gap_mm=stopped)

    def power_pair(self, pre, prefix):
        # P11 checks the lever, every child at every lever position, and
        # the socket cuts. Verify each hand stays in the P11 obstacle box
        # and that independent left and right strokes have disjoint X spans.
        extents = []
        for side in 'lr':
            lever = pre + 'throttle_' + side
            controls = ['missile_uncage_switch'] if side == 'l' else [
                'microphone_button', 'speed_brake_switch', 'flap_thumb_switch',
                'sight_cage_button', 'chaff_flare_release_button']
            children = [prefix+k for k in controls]
            if not prefix:
                children.append(pre+'finger_lift_'+side)
            cast = self.xyz(lever)
            origin = self.center(lever)
            fixed = self.surroundings(origin, [100, 135, 143], lever, *children)
            assembly = np.concatenate([cast, *[self.xyz(k) for k in children]])
            path = self.sweep(lever, 59, 0, -58., 29.)
            self.clear(lever, assembly, fixed, path,
                       [origin+[x, 0., 0.] for x in (-4.48, -1., 1., 4.48)], 0, False)
            world = bvh(fixed)
            for key in children:
                role = key.removeprefix(prefix)
                parent = self.parent[self.name[key]]
                if parent != self.name[lever]:
                    alias = 'rear_finger_lift_'+side
                    assert parent == self.name[alias] and self.extras[alias]['ocs_alias_of'] == key
                    assert self.parent[parent] == self.name[lever]
                if 'finger_lift' in key:
                    motion = self.sweep(key, 21, 0, 20.)
                    self.clear(key, self.xyz(key), cast, motion,
                               [self.center(key)+[x, 0, 0] for x in (-3.6, -1., 1., 3.6)], 0, False)
                elif role in ('speed_brake_switch', 'flap_thumb_switch', 'sight_cage_button'):
                    motion = self.press(key, cast, role)
                else:
                    missile = role == 'missile_uncage_switch'
                    cuts = (-1.35, 2.45) if missile else (
                        (1.98, 2.42) if role == 'microphone_button' else (-.19, 1.91))
                    motion = self.sweep(key, 19, stroke=(1.8 if missile else -1.8, 0., 0.))
                    if role == 'chaff_flare_release_button':
                        self.chaff(key, cast)
                    center = self.center(key)
                    rotation = self.m.transforms[self.name[key]][:3, :3]
                    sleeve = bvh((cast-center) @ rotation)
                    gaps = []
                    for q in motion:
                        button = bvh((self.move(self.xyz(key), q)-center) @ rotation)
                        assert not button.overlap(sleeve), key
                        gaps.extend(clearance(button, sleeve, [np.array([x, 0., 0.]) for x in cuts], 0, 0.))
                    assert .09 < min(gaps) <= max(gaps) < .68, (key, min(gaps), max(gaps))
                    self.notes[key].update(min_gap_mm=min(gaps), max_gap_mm=max(gaps))
                cloud = np.stack([self.move(self.xyz(key), q) for q in motion])
                vertices = cloud.reshape(-1, 3)
                c = (vertices.max(0)+vertices.min(0))/2
                reach = np.linalg.norm(vertices-c, axis=1).max() + .002
                for i, q in enumerate(path):
                    if world.find_nearest(self.move(c, q), reach)[0] is None:
                        continue
                    for j, mesh in enumerate(self.move(cloud, q)):
                        assert not bvh(mesh).overlap(world), (lever, i, key, j)
                self.notes[key].update(parent=lever, combinations=len(path)*len(motion))
            assert self.extras[lever]['ocs_axis'] == 'x'
            for key in children:
                if 'finger_lift' in key or key.endswith('speed_brake_switch'):
                    continue
                depth = 8.4 if 'flap_thumb' in key else 1.8 if 'missile_uncage' in key else -1.8
                assert self.extras[key]['ocs_travel_mm'] == depth, key
            siblings = {k: [self.move(self.xyz(k), t) for t in self.paths[k]] for k in children}
            pairs = 0
            for a, b in combinations(children, 2):
                hits = [bvh(t) for t in siblings[b]]
                for part in siblings[a]:
                    tree = bvh(part)
                    assert not any(tree.overlap(other) for other in hits), (a, b)
                    pairs += len(hits)
            union = np.concatenate([self.xyz(lever), *(p for v in siblings.values() for p in v)])
            xyz = (union - self.center(lever)).reshape(-1, 3)
            assert np.max(abs(xyz[:, 0])) < 100 and np.linalg.norm(xyz[:, 1:], axis=1).max() < 135
            extents.append((union[:, :, 0].min(), union[:, :, 0].max()))
            self.notes[lever]['sibling_pairs'] = pairs
        gap = extents[1][0] - extents[0][1]
        assert gap > 0, (pre, gap)
        return dict(left_right_min_axial_mm=gap)

    def cover(self, key, switch):
        assert self.extras[key]['ocs_axis'] == 'x' and self.extras[key]['ocs_range_deg'] == -105
        cap = self.sweep(key, 106, 0, -105.)
        chart = key.endswith('preset_chart_guard')
        if chart:
            assert self.extras[switch]['ocs_travel_mm'] == -1.8 and self.extras[switch]['ocs_axis'] == 'z'
            bat = self.sweep(switch, 19, stroke=(0., -1.8, 0.))
        else:
            e = self.extras[switch]
            assert e['ocs_axis'] == 'x' and e['ocs_range_deg'] == 34.
            sign = e.get('ocs_direction', -1 if e['ocs_control_kind'] == 'toggle_2pos' else 1)
            bat = self.sweep(switch, 35, 0, 34.*sign, -17.*sign)
        # First exercise the complete pair even if the independent check
        # against the mounting hardware subsequently fails.
        _, toggles = self.stationary(switch, bat, key)
        for i, q in enumerate(cap):
            tree = bvh(self.move(self.xyz(key), q))
            for j, lever in enumerate(toggles):
                assert not tree.overlap(lever), (key, i, switch, j)
        self.notes[key].update(operator=switch, combinations=len(cap)*len(bat))
        fixed, covers = self.stationary(key, cap, switch)
        # A decimated bore can keep every nominal radius and still cut
        # into its pin between retained vertices. Probe the actual walls.
        cuts = (-25.5, -1., 1., 25.5) if chart else (-8.57, -7.24, 7.24, 8.57)
        probes = [self.center(key) + [x, 0, 0] for x in cuts]
        gaps = np.array([clearance(fixed, tree, probes, 0, 0.) for tree in covers])
        assert gaps.min() > 0, (key, gaps.min())
        self.notes[key].update(min_gap_mm=gaps.min(), max_gap_mm=gaps.max())

    def hook(self, prefix):
        key = prefix + 'arresting_hook_btn'
        assert self.extras[key]['ocs_axis'] == 'y' and self.extras[key]['ocs_travel_mm'] == 4.
        stroke = self.sweep(key, 41, stroke=(0., 0., -4.))
        fixed, caps = self.stationary(key, stroke)
        points = [self.center(key) + [0, 0, z] for z in np.linspace(.29, 1.09, 5)]
        gaps = np.array([clearance(tree, fixed, points, 2, 0.) for tree in caps])
        assert gaps.min() > 0, (key, gaps.min())
        self.notes[key].update(min_gap_mm=gaps.min(), max_gap_mm=gaps.max())

    def lock(self, key):
        e = self.extras[key]
        pull = e['ocs_coaxial']
        assert e['ocs_unlock_mm'] == 2.4 and self.extras[pull]['ocs_travel_mm'] == 2.5
        assert self.parent[self.name[key]] == self.name[pull]
        sign = e['ocs_direction']
        swings = self.sweep(key, 35, 0, 34.*sign, -17.*sign)
        pulls = self.sweep(pull, 26, stroke=(0., 2.5, 0.))
        self.stationary(pull, pulls, key)
        # Also exercise the forbidden locked positions as a geometric
        # stress test. This makes no assertion about runtime interlocks.
        body = bvh(self.xyz(pull))
        for q in swings:
            assert not body.overlap(bvh(self.move(self.xyz(key), q))), key
        self.stationary(key, [p @ q for p in pulls for q in swings], pull)
        self.notes[key].update(combinations=len(pulls)*len(swings))


def canopy(r):
    """The six links do not rotate as a single rigid body."""
    tags = partition(r.m.nodes)
    bodies = {}
    for name, (x, y, z) in PIVOTS.items():
        pivot = 1000*r.m.transforms[name][:3, 3]
        assert np.linalg.norm(pivot - [x, z, -y]) < .001, name
        bodies[name] = r.m.tri[np.isin(r.tags, [k for k, v in tags.items() if v == name])]
        assert len(bodies[name]), name
    mask = ~np.isin(r.tags, list(tags))
    world, names = r.m.tri[mask], r.tags[mask]
    fixed = bvh(world)
    handles = [bvh(r.move(r.xyz(k), q)) for k in ('canopy_lever', 'rear_canopy_lever')
               for q in r.matrices(k, 46, 0, 45.)]
    angles = [0., .02, .1, .5, *range(1, LIMIT+1)]
    assemblies = []
    seals = {}
    for chain in CHAINS:
        group = []
        for a in angles:
            trees = {}
            for n in chain:
                tri = r.move(bodies[n], rigid(n, a, True))
                tree = bvh(tri)
                hits = tree.overlap(fixed)
                if hits:
                    parts = set(names[np.asarray(hits)[:, 1]])
                    assert a == 0 and n in (PILOT, AFT) and parts <= {
                        'Pilot_Panels', 'WindscreenBow_Front'}, (n, a, parts)
                    touch_only(tri, world, hits)
                    seals[n] = len(hits)
                for other, t in trees.items():
                    assert not tree.overlap(t), (a, n, other)
                for j, t in enumerate(handles):
                    assert not tree.overlap(t), (n, a, j)
                trees[n] = tree
            group.append(trees)
        assemblies.append(group)
    for i, front in enumerate(assemblies[0]):
        for j, rear in enumerate(assemblies[1]):
            for n, t in front.items():
                for m, s in rear.items():
                    hits = t.overlap(s)
                    if hits:
                        assert (i, j, n, m) == (0, 0, PILOT, AFT), (i, j, n, m)
                        touch_only(bodies[n], bodies[m], hits)
                        seals['between_lids'] = len(hits)
    return dict(angles_deg=angles, links=list(bodies), closure_contacts=seals,
                handle_link_pairs=len(angles)*len(handles)*len(bodies),
                independent_lid_pairs=len(angles)**2)


def controls_with_boot(model, raw):
    """Read the original MS25451 source label for the P11 stick test.

    P11 identifies boot contact by material name. This export batches the
    single source run under B8_Albedo_PBR. Verify the entire primitive
    maps to that material before restoring its name on a read-only view.
    """
    doc = json.loads(raw[20:20+int.from_bytes(raw[12:16], 'little')])
    probe = copy(model)
    probe.parts = model.parts.copy()
    for name in ('Pilot_Panels', 'Instructor_Panels'):
        mesh = next(n['mesh'] for n in model.nodes if n['name'] == name)
        mat = 'B8_Albedo_PBR'
        prim, = [p for p in doc['meshes'][mesh]['primitives'] if doc['materials'][p['material']]['name'] == mat]
        i, = [i for i, p in enumerate(model.parts) if p.node == name and p.material == mat]
        old, = prim['extras']['source_runs']
        assert old == ['MS25451 | Phenolic and cotton duck', len(model.parts[i].faces)]
        probe.parts[i] = replace(model.parts[i], material=old[0])
    return Installed(probe)


def main(path):
    raw = path.read_bytes()
    model = Export(raw, read_art=False)
    r = controls_with_boot(model, raw)
    tests, errors = {}, {}
    def check(label, fn, *args):
        try:
            tests[label] = fn(*args) or {}
            print('clear', label, flush=True)
        except AssertionError as exc:
            errors[label] = str(exc) or traceback.format_exc().splitlines()[-2].strip()
            print('conflict', label, errors[label], flush=True)

    guards = guarded(r.extras)
    assert len(guards) == 11
    for key, switch in guards.items():
        check(key, r.cover, key, switch[0])
    for key in ('fuel_auto_balance_sw', 'select_jett_sw'):
        check(key, r.lock, key)
    for seat, (pre, panel) in enumerate((('front_', ''), ('rear_', 'rear_'))):
        check(pre+'hook', r.hook, panel)
        check(pre+'power', r.power_pair, pre, panel)
        for side in 'lr':
            check(pre+'pedals_'+side, r.pedals, pre, side)
        check(pre+'stick', r.stick, pre)
        check(pre+'lamp', lamp, r, seat)
        check(pre+'breaker_pin', pin, r, seat)
    check('canopy', canopy, r)
    for seat in (0, 1):
        check(('front_', 'rear_')[seat]+'canopy_handle', handle, r, seat)
    report = dict(sha256=model.hash, triangles=len(model.tri), controls=r.notes,
                  checks=tests, conflicts=errors,
                  method='Sampled P11 GLB geometry in mm. No measured runtime transforms.',
                  scope='Surroundings at rest unless paired. P11 stick bearings and boot, closed canopy touch only.')
    out = HERE / '_renders' / 'pass2' / 'travel5.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(model.hash, len(tests), 'clear checks,', len(errors), 'conflicts', out, flush=True)
    if errors:
        raise RuntimeError('Travel checks require investigation: ' + ', '.join(errors))


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
