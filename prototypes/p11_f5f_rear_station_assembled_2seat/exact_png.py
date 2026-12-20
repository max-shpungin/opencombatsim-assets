"""Repack original untagged cockpit PNGs without changing the decoded channels.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from io import BytesIO

from PIL import Image


def compact_png(payload, *, opaque=False):
    """Use smaller filters only for ordinary 8-bit images with no extra chunks.

    Never discard color-space, gamma or profile tags. Preserve the original
    channel layout for reviewer captures, including any constant alpha plane.
    """
    if not payload.startswith(b'\x89PNG\r\n\x1a\n') or payload[24] != 8:
        return payload
    pos = 8
    while pos < len(payload):
        n = int.from_bytes(payload[pos:pos+4], 'big')
        if payload[pos+4:pos+8] not in (b'IHDR', b'IDAT', b'IEND', b'PLTE'):
            return payload
        pos += 12+n
    assert pos == len(payload)
    image = Image.open(BytesIO(payload))
    if image.mode not in ('RGB', 'RGBA', 'P') or image.info:
        return payload
    trial = image
    if opaque and image.mode == 'RGBA' and image.getextrema()[-1] == (255,255):
        trial = image.convert('RGB')
    output = BytesIO()
    trial.save(output, format='PNG', optimize=True)
    if output.tell() >= len(payload):
        return payload
    check = Image.open(output)
    assert image.size == check.size and trial.mode == check.mode
    assert image.convert('RGBA').tobytes() == check.convert('RGBA').tobytes()
    return output.getvalue()
