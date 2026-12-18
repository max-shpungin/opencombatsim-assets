"""Index procedural atlas samples at full resolution and measure per-channel error.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from io import BytesIO
import json
from pathlib import Path
import struct
from PIL import Image, ImageChops, ImageStat

path = Path(__file__).with_name('f5f_2seat.glb')
src = path.read_bytes()
end = 20+struct.unpack_from('<I',src,12)[0]
doc = json.loads(src[20:end])
images = {im['bufferView']:im['name'] for im in doc['images']}
data = bytearray()
seen = set()
for i,view in enumerate(doc['bufferViews']):
    start = end+8+view.get('byteOffset',0)
    part = src[start:start+view['byteLength']]
    if i in images:
        frame = Image.open(BytesIO(part)).convert('RGB')
        assert max(frame.size)<=2048
        indexed = frame.quantize(256, dither=Image.Dither.NONE)
        error = ImageStat.Stat(ImageChops.difference(frame,indexed.convert('RGB'))).rms
        encoded = BytesIO()
        indexed.save(encoded,'PNG',optimize=True)
        print(images[i],len(part),encoded.tell(),[round(e,3) for e in error])
        if max(error)<1.25 and encoded.tell()<len(part):
            part = encoded.getvalue()
        assert part not in seen
        seen.add(part)
    view.update(byteOffset=len(data),byteLength=len(part))
    data.extend(part)
    data.extend(bytes(-len(data)%4))
doc['buffers'][0]['byteLength'] = len(data)
header = json.dumps(doc,separators=(',',':')).encode()
header += b' '*(-len(header)%4)
result = struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(data),len(header),b'JSON')
path.write_bytes(result+header+struct.pack('<I4s',len(data),b'BIN\0')+data)
print(path.stat().st_size)
