# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Deterministic vertex reuse within opaque rigid ranges.

The FIFO count is an offline proxy for post-transform reuse, not a GPU timing.
Protect translucent order. Never reorder across materials, joints or ranges.
"""
import numpy as np


def misses(tris, size):
    last = {}
    clock = size
    for face in tris:
        for i in face:
            if clock-last.get(i, -1) > size:
                last[i] = clock
                clock += 1
    return clock-size


def schedule(faces, capacity=16):
    """Prefer touching the working set and completing a vertex's one-ring."""
    incident = {}
    for i, tri in enumerate(faces):
        for j in tri:
            incident.setdefault(j, set()).add(i)
    remain = [True]*len(faces)
    start = 0
    fifo = []
    result = []
    while len(result) < len(faces):
        active = set(fifo)
        choices = set()
        for v in fifo:
            choices.update(incident[v])
        if choices:
            def score(f):
                cost = 0
                for j in faces[f]:
                    cost += (24 if j in active else 0) + 12//len(incident[j])
                return cost, -f
            f = max(choices, key=score)
        else:
            while not remain[start]:
                start += 1
            f = start
        for j in faces[f]:
            incident[j].remove(f)
            if j not in fifo:
                fifo.append(j)
                if len(fifo) > capacity:
                    fifo.pop(0)
        remain[f] = False
        result.append(f)
    return result


def optimize(verts, ids, tangents, bones, ranges, counts):
    order = []
    for _, _, n, _ in ranges:
        start = len(order)
        before = ids[start:start+n].tolist()
        trial = schedule(before) if n >= 24 else list(range(n))
        after = [before[i] for i in trial]
        a = [misses(before, k) for k in (12, 16, 32)]
        b = [misses(after, k) for k in (12, 16, 32)]
        if b[1] < a[1] and sum(b) < sum(a):
            order.extend(start+i for i in trial)
        else:
            order.extend(range(start, start+n))
    ix = ids[order]
    for j, size in enumerate((12, 16, 32)):
        counts[j][0] += misses(ids.tolist(), size)
        counts[j][1] += misses(ix.tolist(), size)
    # Order attributes for streaming fetch by first use in the final index buffer.
    _, index = np.unique(ix, return_index=True)
    forward = index.argsort()
    assert len(verts) == len(forward)
    remapped = forward.argsort()[ix]
    assert np.array_equal(forward[remapped], ix)
    return verts[forward], remapped, tangents[forward], bones[forward]
