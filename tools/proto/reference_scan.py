"""Confirm horizontal hash candidates against two-dimensional image structure.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

from __future__ import annotations

from collections import deque
from concurrent.futures import ProcessPoolExecutor
import hashlib
import math
import os

# Use more than the 9 x 8 horizontal hash. The same fixed grid compares the
# entire image and cropped sheet panels, including nonuniform rescaling.
SIDE = 32


def sample(image) -> bytes:
    from PIL import Image

    return image.convert("L").resize((SIDE, SIDE), Image.Resampling.LANCZOS).tobytes()


def _edges(pixels):
    dx = [v - pixels[i - 1] for i, v in enumerate(pixels) if i % SIDE]
    dy = [v - u for u, v in zip(pixels, pixels[SIDE:])]
    return dx + dy


def _correlation(a, b):
    # Centering and normalizing also catches global brightness/contrast edits.
    n = len(a)
    sa, sb = sum(a), sum(b)
    ab = n * sum(x * y for x, y in zip(a, b)) - sa * sb
    aa = n * sum(x * x for x in a) - sa * sa
    bb = n * sum(y * y for y in b) - sb * sb
    if not aa or not bb:
        return None
    return abs(ab) / math.sqrt(aa * bb)


def _vertical_detail(pixels):
    # Remove the shared horizontal profile already measured by dHash. Scale
    # by SIDE so roundoff cannot create structure in a constant column.
    totals = [sum(pixels[i::SIDE]) for i in range(SIDE)]
    return [v * SIDE - totals[i % SIDE] for i, v in enumerate(pixels)]


def confirm(probe: bytes, source: bytes | None, *, near_hash: bool) -> bool:
    """Keep ambiguous near hits. Require independent evidence for broad gradients.

    The wider search outside the old radius requires strong corroboration.
    An unavailable or flat secondary sample cannot clear a near hit.
    """
    if source is None:
        return near_hash
    if len(probe) != SIDE**2 or len(source) != SIDE**2:
        raise ValueError("Invalid reference sample size")
    luma = _correlation(probe, source)
    edges = _correlation(_edges(probe), _edges(source))
    if luma is None or edges is None:
        return near_hash
    if luma >= 0.97 or edges >= 0.90:
        return True
    if not near_hash:
        return False
    if edges >= 0.50 or sum(abs(x - y) for x, y in zip(probe, source)) <= 12 * len(probe):
        return True
    if luma < 0.85:
        return False
    vertical = _correlation(_vertical_detail(probe), _vertical_detail(source))
    return vertical is None or vertical >= 0.50


def scan_unique(blobs, inspect, references, *, workers=None):
    """Scan all labels with bounded memory, reusing results only for identical bytes.

    Never reuse a conclusion across invocations or across different reference
    inventories. The parent and workers propagate failures to the caller.
    """
    if workers is None:
        workers = min(8, os.cpu_count() or 1)
    labels = []
    results = {}
    pending = deque()
    pool = None

    def collect():
        digest, future = pending.popleft()
        results[digest] = future.result()

    try:
        for label, blob in blobs:
            digest = hashlib.sha256(blob).hexdigest()
            labels.append((label, digest))
            if digest in results:
                continue
            # Small checks avoid process startup, e.g. a single icon.
            if workers <= 1 or len(results) < 16:
                results[digest] = inspect(digest, blob, references)
                continue
            if pool is None:
                pool = ProcessPoolExecutor(max_workers=workers, initializer=_init,
                                           initargs=(inspect, references))
            results[digest] = None
            pending.append((digest, pool.submit(_run, digest, blob)))
            if len(pending) >= 2 * workers:
                collect()
        while pending:
            collect()
    finally:
        if pool is not None:
            pool.shutdown(cancel_futures=True)
    for label, digest in labels:
        if results[digest]:
            yield label, results[digest]


def _init(inspect, references):
    global _inspect, _refs
    _inspect, _refs = inspect, references


def _run(digest, blob):
    return _inspect(digest, blob, _refs)
