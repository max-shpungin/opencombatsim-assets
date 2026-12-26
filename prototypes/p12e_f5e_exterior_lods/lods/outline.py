# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Protect silhouettes, apertures and functional joints before interior reduction."""
from collections import defaultdict
import numpy as np

from geometry import components, face_cross, unique
from simplify import collapse


def borders(pc):
    """Return welded edge chains, also across normal / UV splits."""
    pos, ix = unique(np.rint(pc.xyz*1e6).astype(np.int32))
    e, n = np.unique(np.sort(np.column_stack([ix.ravel(), np.roll(ix, -1, 1).ravel()]), axis=1),
                     axis=0, return_counts=True)
    graph = defaultdict(set)
    for i, j in e[n != 2]:
        graph[i].add(j)
        graph[j].add(i)
    while graph:
        i = next((q for q, neigh in graph.items() if len(neigh) != 2), next(iter(graph)))
        chain = [i]
        while True:
            j = min(graph[i])
            graph[i].remove(j)
            graph[j].remove(i)
            if not graph[i]:
                del graph[i]
            if not graph[j]:
                del graph[j]
            chain.append(j)
            if j == chain[0] or j not in graph or len(graph[j]) != 1:
                break
            i = j
        yield pos[chain]/1.e6


def characteristic(points, tolerance):
    if len(points) < 3:
        return points
    a, b = points[0], points[-1]
    direction = b-a
    t = ((points-a) @ direction / max(direction @ direction, 1.e-16)).clip(0., 1.)
    errors = np.linalg.norm((points-a)-np.outer(t, direction), axis=1)
    k = errors.argmax()
    if errors[k] > tolerance:
        return np.concatenate((characteristic(points[:k+1], tolerance)[:-1],
                               characteristic(points[k:], tolerance)))
    return points[[0, -1]]


def border_pins(pc, tolerance):
    controls = set()
    for path in borders(pc):
        err = tolerance(path) if callable(tolerance) else tolerance
        if err is None:
            continue
        controls.update(map(tuple, np.rint(characteristic(path, err)*1e6).astype(int)))
    xyz = np.rint(pc.xyz.reshape(-1, 3)*1e6).astype(int)
    return np.array([tuple(v) in controls for v in xyz], bool).reshape(len(pc), 3)


def rings(pc, level, pins):
    """Retain corners of the doors, cockpit sill, fast turns and nose shape."""
    x, y, z = pc.xyz.transpose(2, 0, 1)
    def tol(path):
        px, py, pz = path.mean(0)
        if pz < -4.7 and py > 1.39:
            return (.00025, .0005, .002)[level-1]
        if pz > 6.4:
            return (.002, .007, .023)[level-1]
        if py > 1.90:
            return (.001, .003, .01)[level-1]
        if abs(pz+.14) < .01:
            return (.001, .004, .024)[level-1]
        if 3.2 < pz < 4.1:
            return (.0005, .0006, .002)[level-1]
        return (.0005, .0015, .004)[level-1]
    pins |= border_pins(pc, tol)
    if level == 3:
        # Protect a section either side of the dielectric cut. At the small
        # end even an error of 15 mm is an appreciable change in thickness.
        for station, sides in ((-6.75, 4), (-6.36, 6), (-5.54, 10), (-4.29, 8), (-.14, 8), (5.85, 8)):
            near = abs(z-station)
            group = np.where(near < near.min()+.013)
            for a in np.arange(sides)*(2*np.pi/sides):
                k = (np.cos(a)*x[group] + np.sin(a)*y[group]).argmax()
                pins[group[0][k], group[1][k]] = True
    return pins


def fuselage(pc, lod, count, pins):
    if lod == 1:
        # Keep the metal lips around the gun openings. Remove the concentric
        # doubler deep inside each recess before spending faces on the skin.
        a, b, c = pc.xyz.mean(1).T
        bore = (c < -4.8) & (c > -5.15) & (b > 1.36) & (abs(a) > .135) & (abs(a) < .365)
        skin = ~(bore & np.isin(pc.finish, [3, 10]))
        q = pc.select(skin)
        hull = max(components(q), key=len)
        pc, pins = q.select(hull), pins[skin][hull]
        x, y, z = pc.xyz.transpose(2, 0, 1)
        pins |= (z < -4.85) & (z > -5.09) & (pc.finish == 7)[:, None]
        pins |= (z > 4.38) & (z < 5.20) & (abs(x) > .645)
        pins |= (z > 6.5) & (y > 1.90)
        pins |= (z > 3.34) & (z < 3.77) & (abs(x) > .73)
        pins |= (z > -1.28) & (z < -1.03) & (y > 2.) & (abs(x) > .42)
    else:
        # At distance the doors and the first paint return remain. The
        # narrow recesses under them must not collapse across their sweep.
        keep = np.isin(pc.finish, [9, 77, 14])
        cropped = pc.select(keep)
        primary = max(components(cropped), key=len)
        pc = cropped.select(primary)
        pins = pins[keep][primary]
    pins = rings(pc, lod, pins)
    if lod == 3:
        x, y, z = pc.xyz.transpose(2, 0, 1)
        pins |= (z < -.94) & (z > -1.) & (y > 2.43)
    return collapse(pc, count, pins, strict=2 if lod == 1 else 1,
                    seam=(.18, .072, .052)[lod-1], quality=(.00002, .00008, .00029)[lod-1])

def broadest(pc, n):
    area = np.linalg.norm(face_cross(pc.tri), axis=1)
    return pc.select(np.sort(np.argsort(-area, kind="stable")[:n]))


def apertures(pc, key, air, lod, locks):
    """Use the actual return loops or the back of a well, never a sealed fan."""
    from mechanisms import join
    k = lod-1
    if key == "Airframe":
        return fuselage(pc, lod, (5120, 2390, 1020)[k], locks)
    if key == "AuxBearing":
        fixed = pc.select(pc.finish == 9)
        if lod != 3:
            posts = pc.select(pc.finish == 3)
            return join(pc, [fixed, broadest(posts, 20 if lod == 1 else 10)])
        return broadest(fixed, 8)
    if key == "Aux":
        panels = []
        for sel in components(pc):
            q = pc.select(sel)
            if 9 not in q.finish:
                continue
            if lod == 1:
                panels.append(q.select(np.isin(q.finish, [9, 10, 7, 6])))
            elif lod == 2:
                # Smooth outer paint, paired inner faces and top shadow.
                for m, count in [(9, 14), (10, 2)]:
                    z = q.select(q.finish == m)
                    panels.append(broadest(z, count))
            else:
                panels.append(broadest(q.select(q.finish == 9), 2))
        return join(pc, panels)
    if key == "Chute_Bay":
        q = pc.select(components(pc)[0])
        outer = q.select(q.finish == 9)
        # No spoke through the pilot chute. Keep the inside of the housing
        # at close range and the dark end plate behind it at mid range.
        kept = [collapse(outer, (130, 62, 24)[k])]
        if lod == 1:
            kept.append(q.select(np.isin(q.finish, [3, 13, 25])))
        if lod == 2:
            kept.append(q.select(q.finish == 13))
        return join(pc, kept)
    if key in ("Light_Bay", "PurgeBox_Intake", "PurgeBox_Exhaust", "Fittings_StarterDoor"):
        q = pc.select(components(pc)[0])
        roof = 3 if key == "Fittings_StarterDoor" else 13
        panels = [q.select(q.finish == roof)]
        if lod == 1:
            if key == "Light_Bay":
                edge = q.select((q.finish == 52) | (q.finish == 3))
                panels.append(collapse(edge, 125))
            elif key == "Fittings_StarterDoor":
                panels.append(collapse(q.select(q.finish == 16), 82))
                panels.append(q.select(q.finish == 25))
            else:
                panels.append(q.select(np.isin(q.finish, [52, 3, 4])))
        if lod == 3:
            return broadest(panels[0], 3 if key == "Light_Bay" else 2)
        return join(pc, panels)
    if key == "MainWell":
        shell = pc.select(components(pc)[0])
        tunnel = shell.select(shell.finish == 16)
        paint = shell.select(shell.finish != 16)
        if lod == 3:
            from distance import well_skirt
            return join(pc, [well_skirt(pc), tunnel])
        skirt = collapse(paint, (312, 144, 80)[k],
                         border_pins(paint, (.001, .003, .01)[k]), strict=int(lod == 1))
        pieces = [skirt, tunnel]
        if lod == 1:
            pieces += [collapse(pc.select(components(pc)[i]), 15) for i in [5, 6, 7, 8, 13, 14, 17, 18]]
        return join(pc, pieces)
    if key == "NoseWell":
        shaft = pc.select(components(pc)[16])
        walls = collapse(shaft, (100, 56, 30)[k], border_pins(shaft, (.0005, .001, .003)[k]))
        pieces = [walls]
        if lod == 1:
            # Keep paired ribs and headers around the opening. A closed
            # hollow rib has a high topological minimum if all faces survive.
            pieces += [broadest(pc.select(components(pc)[i]), 8) for i in range(16)]
        return join(pc, pieces)
    if key == "BrakeWell":
        body = pc.select(components(pc)[0])
        if lod == 3:
            return collapse(body.select(body.xyz[:, :, 1].min(1) > 1.23), 4)
        return collapse(body, (92, 58, 26)[k], border_pins(body, .003))
    if key == "TrunnionCuff":
        return collapse(pc, (36, 23, 18)[k], border_pins(pc, .002))
    if key == "PressureBay":
        q = pc.select(components(pc)[0])
        if lod == 1:
            a, b, c = q.xyz.transpose(2, 0, 1)
            pieces = [collapse(q, 435, locks[components(pc)[0]] | (b > 1.915) |
                               ((abs(a) > .31) & (c > -1.77) & (c < -1.13)))]
            pieces += [pc.select(components(pc)[j]) for j in (9, 14, 15)]
            return join(pc, pieces)
        if lod == 2:
            return collapse(q.select(np.isin(q.finish, [0, 10])), 155)
        return join(pc, [broadest(q.select(q.finish == 10), 8),
                         broadest(q.select(q.finish == 0), 12)])
    return None
