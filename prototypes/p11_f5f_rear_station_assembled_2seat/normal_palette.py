"""Pack native RGB normals by direction, keeping the neutral sample exact.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from hashlib import sha256
import numpy as np
from PIL import Image


def _unit(rgb, xy=False):
    n = (rgb.astype(np.float64) - 127.5) / 127.5
    if xy:
        n[..., 2] = np.sqrt(np.maximum(0., 1.-n[..., 0]**2-n[..., 1]**2))
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1.e-12)


def _labels(directions, palette):
    # Use the same reduction order on systems with different BLAS libraries.
    # Bound the temporary array to 2048 x 256 similarities.
    return np.concatenate([
        np.einsum('ij,kj->ik', directions[i:i+2048], palette, optimize=False).argmax(1)
        for i in range(0, len(directions), 2048)])


def fit(image, exponent):
    rgb = np.asarray(image)
    code = (rgb[:, :, 0].astype('u4') << 16) | (rgb[:, :, 1].astype('u4') << 8) | rgb[:, :, 2]
    codes, reverse, count = np.unique(code, return_inverse=True, return_counts=True)
    values = (codes[:, None] >> [16, 8, 0]) & 255
    if len(values) <= 256:
        return image.quantize(256, dither=Image.Dither.NONE)
    flat = count.argmax()
    assert tuple(values[flat]) == (128, 128, 255)
    mass = count.astype('f8')**exponent
    weight = mass**.45
    direction = _unit(values)
    closest = np.full(len(values), np.inf)
    seeds = []
    k = flat
    for _ in range(256):
        seeds.append(k)
        d = direction - direction[k]
        closest = np.minimum(closest, np.einsum('ij,ij->i', d, d))
        k = np.argmax(closest * weight)
    axes = direction[seeds]
    for _ in range(15):
        labels = _labels(direction, axes)
        centroid = np.column_stack([np.bincount(labels, weights=v*mass, minlength=256)
                                    for v in direction.T])
        lengths = np.linalg.norm(centroid, axis=1)
        centroid /= np.maximum(lengths[:, None], 1.e-12)
        centroid[lengths == 0] = axes[lengths == 0]
        centroid[0] = direction[flat]
        if np.max(np.abs(axes - centroid)) < 1.e-10:
            break
        axes = centroid
    palette = np.rint((axes+1.)*127.5).clip(0, 255).astype('u1')
    palette[0] = values[flat]
    labels = _labels(direction, _unit(palette)).astype('u1')
    assert labels[flat] == 0
    out = Image.frombytes('P', image.size, labels[reverse].tobytes())
    out.putpalette(palette.tobytes())
    return out


def _level(raw, packed, xy=False):
    total, maximum, over4, over8 = 0., 0., 0, 0
    for i in range(0, len(raw), 64):
        a, b = _unit(raw[i:i+64], xy), _unit(packed[i:i+64], xy)
        cos = np.einsum('ijk,ijk->ij', a, b)
        angle = np.degrees(np.arccos(cos.clip(-1., 1.)))
        total += np.sum(angle**2)
        maximum = max(maximum, float(angle.max()))
        over4 += int(np.count_nonzero(angle > 4.))
        over8 += int(np.count_nonzero(angle > 8.))
    return dict(rms_deg=round(float((total/(raw.shape[0]*raw.shape[1]))**.5), 6),
                max_deg=round(maximum, 6), over4=over4, over8=over8)


def _half(x):
    h, w = x.shape[:2]
    return x.reshape(max(1, h//2), min(2, h), max(1, w//2), min(2, w), 3).mean(
        axis=(1, 3), dtype=np.float32)


def measure(source, candidate):
    """Compare RGB, unit directions and linear box mips before GPU compression."""
    x = np.asarray(source)
    y = np.asarray(candidate.convert('RGB'))
    assert y.shape == x.shape
    diff = np.abs(x.astype('i2') - y)
    peak = diff.max(axis=(0, 1)).tolist()
    out = dict(rgb_max=peak, rgb_rms=np.sqrt((diff.astype('i4')**2).mean(axis=(0, 1))).tolist(),
               source_sha256=sha256(x.tobytes()).hexdigest(), packed_sha256=sha256(y.tobytes()).hexdigest(),
               size=source.size, storage=candidate.mode)
    if max(peak) == 0:
        out['exact'] = True
        return out
    out['direction'] = _level(x, y)
    out['reconstruct_z'] = _level(x, y, True)
    out['mips'] = []
    while max(x.shape[:2]) > 1:
        x, y = _half(x), _half(y)
        out['mips'].append(_level(x, y))
    return out
