"""Index procedural atlas samples at full resolution and measure per-channel error.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
from PIL import Image, ImageChops, ImageStat
from zopfli.zlib import compress

import zlib
import numpy as np
import normal_palette


def paint_palette(image,exponent,bound=None):
    """Fit the authored seat and hardware paint at the resolution of the source map.

    Seed from well-separated actual colors. Sublinear weights prevent
    large expanses of grey from monopolizing the palette at the expense
    of small markings. Measure the result against the original in RGB.
    """
    hist = image.getcolors(image.width*image.height)
    colors = np.array([c for w,c in hist],dtype=np.float64)
    order = np.lexsort(colors.T[::-1])
    x = colors[order]
    counts = np.asarray([w for w,c in hist],dtype='f8')[order]
    weight = counts**exponent
    chosen = []
    closest = np.full(len(x),1.e8)
    for _ in range(min(256,len(x))):
        c = x[(closest*weight).argmax()]
        chosen.append(c)
        closest = np.minimum(closest,((x-c)**2).sum(1))
    y = np.array(chosen)
    for j in range(24):
        # Avoid a full height by width by palette distance array.
        d = (x[:,None,0]-y[None,:,0])**2
        for k in (1,2):
            d += (x[:,None,k]-y[None,:,k])**2
        if bound is not None:
            # A hard channel limit prevents a tiny fitting or stencil
            # occupying few texels from being sacrificed to the substrate.
            for k in range(3):
                delta = np.abs(x[:,None,k]-y[None,:,k])
                d += 1.e6*np.maximum(0.,delta-bound)
        ids = d.argmin(1)
        measure = weight if bound is None else counts
        mass = np.bincount(ids,measure,minlength=len(y))
        centroid = np.array([np.bincount(ids,t*measure,minlength=len(y)) for t in x.T]).T
        a = np.rint(centroid/np.maximum(1,mass[:,None]))
        a[mass==0] = y[mass==0]
        if bound is not None:
            low,high = np.zeros_like(y),np.full_like(y,255.)
            np.maximum.at(low,ids,x-bound)
            np.minimum.at(high,ids,x+bound)
            a = np.clip(a,low,high)
            cost = d[np.arange(len(x)),ids]
            if cost.max()>=1.e6:
                # Move the representative with the least squared error
                # penalty on removal to the farthest unrepresented point.
                d[np.arange(len(x)),ids] = np.inf
                penalty = np.bincount(ids,(d.min(1)-cost)*counts,minlength=len(y))
                a[low>high] = y[low>high]
                a[penalty.argmin()] = x[cost.argmax()]
        if np.array_equal(y,a) or j==23:
            break
        y = a
    count = np.ravel_multi_index(tuple(x.astype(int).T),(256,256,256))
    grid = np.zeros(2**24,'u1')
    grid[count] = ids
    source = np.asarray(image)
    key = source[:,:,0].astype('i4')*65536+source[:,:,1].astype('i4')*256+source[:,:,2]
    result = Image.frombytes('P',image.size,grid[key].tobytes())
    result.putpalette(y.astype('u1').tobytes())
    return result


def scanlines(a, stride):
    """Four predictors. Preserve exactly the same indices, channels and palette."""
    plain = np.empty((len(a),1+a.shape[1]),'u1')
    plain[:,0],plain[:,1:] = 0,a
    left = plain.copy()
    left[:,0] = 1
    left[:,stride+1:] -= a[:,:-stride]
    above = plain.copy()
    above[:,0] = 2
    above[1:,1:] -= a[:-1]
    paeth = np.empty_like(plain)
    paeth[:,0] = 4
    for i in range(0,len(a),128):
        part = a[i:i+128].astype(np.int16)
        prev = np.zeros_like(part)
        prev[:,stride:] = part[:,:-stride]
        up = np.empty_like(part)
        up[0] = a[i-1] if i else 0
        up[1:] = part[:-1]
        corner = np.zeros_like(part)
        corner[:,stride:] = up[:,:-stride]
        dl,du,dc = np.abs(up-corner),np.abs(prev-corner),np.abs(up+prev-2*corner)
        pred = np.where((dl<=du)&(dl<=dc),prev,np.where(du<=dc,up,corner))
        paeth[i:i+128,1:] = part-pred
    return plain,left,above,paeth


def adaptive(choices, rows=128):
    """Choose the shortest deflate block from copies of the same dictionary."""
    z = zlib.compressobj(level=9,memLevel=9)
    payload = bytearray()
    for j in range(0,len(choices[0]),rows):
        best = None
        for block in choices:
            trial = z.copy()
            buf = trial.compress(block[j:j+rows])+trial.flush(zlib.Z_BLOCK)
            if best is None or len(buf)<len(best):
                saved,best = trial,buf
        payload += best
        z = saved
    return bytes(payload)+z.flush()


def deflate(block, memory=9):
    z = zlib.compressobj(level=9,memLevel=memory)
    return z.compress(block)+z.flush()


def candidates(a, stride, source):
    choices = scanlines(a,stride)
    yield adaptive(choices)
    for block in choices:
        yield deflate(block)
    yield deflate(source,6)
    # Short independent predictor runs help dense, full-colour normal
    # maps. Keep the existing whole-image and indexed alternatives.
    if stride==3 and len(source)>1024*1024:
        rows = np.asarray(choices)
        columns = np.arange(len(a))
        absolute = np.abs(rows.view('i1').astype('i2')).sum(2)
        nonzero = np.count_nonzero(rows,axis=2)
        by_row = [rows[cost.argmin(0),columns] for cost in (absolute,nonzero)]
        yield adaptive([*choices,*by_row],16)



def lossless_filters(source):
    """Choose PNG predictors without changing the palette or a decoded sample."""
    d = bytes(source)
    if (not d.startswith(b'\x89PNG\r\n\x1a\n') or d[24]!=8 or d[25] not in (2,3)
            or d[26:29]!=b'\0\0\0'):
        return d
    cursor = 8
    first = end = None
    compressed = bytearray()
    while cursor+12<=len(d):
        length = struct.unpack_from('>I',d,cursor)[0]
        tail = cursor+length+12
        if d[cursor+4:cursor+8]==b'IDAT':
            compressed.extend(d[cursor+8:cursor+8+length])
            if first is None:
                first = cursor
            else:
                assert end==cursor
            end = tail
        cursor = tail
    assert first is not None and cursor==len(d)
    before = Image.open(BytesIO(d))
    a = np.asarray(before).reshape(before.height,-1)
    stride = 3 if before.mode=='RGB' else 1
    # Match the chosen predictor rows exactly. Only the DEFLATE stream
    # changes here. The browser and UE still receive ordinary PNGs.
    rows = zlib.decompress(compressed)
    encoded = min((bytes(compressed),*candidates(a,stride,rows)), key=len)
    selected = zlib.decompress(encoded)
    tight = compress(selected, numiterations=2)
    assert zlib.decompress(tight)==selected
    payload = min(encoded,tight,key=len)
    if len(payload)+12>=end-first:
        return d
    chunk = b'IDAT'+payload
    best = d[:first]+struct.pack('>I',len(payload))+chunk+struct.pack('>I',zlib.crc32(chunk))+d[end:]
    after = Image.open(BytesIO(best))
    assert before.mode==after.mode and before.size==after.size
    assert before.tobytes()==after.tobytes() and before.getpalette()==after.getpalette()
    print('DEFLATE saving',len(encoded)-len(payload),flush=True)
    return best


path = Path(__file__).with_name('f5f_2seat.glb')
src = path.read_bytes()
end = 20+struct.unpack_from('<I',src,12)[0]
doc = json.loads(src[20:end])
images = {im['bufferView']:im['name'] for im in doc['images']}
power = {'Console_Normal':.70, 'Instructor_Normal':.70, 'Quadrant_Normal':.60,
         'Northrop_Normal':.70, 'E3_Recesses':.70, 'E3_shell_Normal':.70}
kept_rgb = {'F2_hardware_Normal', 'F2_hardware_ORM', 'B8_Normal'}
normal_report = {}
channel_report = {}
data = bytearray()
seen = set()
parts = []
for i,view in enumerate(doc['bufferViews']):
    start = end+8+view.get('byteOffset',0)
    part = src[start:start+view['byteLength']]
    if i in images:
        frame = Image.open(BytesIO(part)).convert('RGB')
        assert max(frame.size)<=2048
        indexed = frame.quantize(256, dither=Image.Dither.NONE)
        name = images[i]
        if name in power:
            baseline = normal_palette.measure(frame, indexed)
            indexed = normal_palette.fit(frame, power[name])
        fit = {'F2_hardware_Paint':(.52,.65,14),'Northrop_Albedo':(.53,.5,8),
               'B8_ORM':(.69,.70,8),'E3_shell_ORM':(.48,.74,12),
               'Console_ORM':(.46,.32,10),'Instructor_ORM':(.46,.26,10),
               'E3_ORM':(.49,.44,10),'Quadrant_ORM':(.57,.29,10),
               'E3_shell_Paint':(.46,.23,10),'E3_Legends':(.49,.38,10),
               'Console_Color':(.46,.09,10),'Instructor_Color':(.46,.11,10),
               'Quadrant_Color':(.46,.08,10),'B8_Albedo':(.49,.08,8)}
        if images[i] in fit:
            exponent,average,peak = fit[images[i]]
            candidate = paint_palette(frame,exponent, None if name=='F2_hardware_Paint' else peak)
            delta = ImageChops.difference(frame,candidate.convert('RGB'))
            error = ImageStat.Stat(delta)
            print(images[i],'palette RMS',error.rms,'max',error.extrema)
            assert max(error.rms)<average and max(hi for lo,hi in error.extrema)<=peak,name
            indexed = candidate
        error = ImageStat.Stat(ImageChops.difference(frame,indexed.convert('RGB'))).rms
        encoded = BytesIO()
        indexed.save(encoded,'PNG',optimize=True)
        print(images[i],len(part),encoded.tell(),[round(e,3) for e in error])
        if name not in kept_rgb and max(error)<1.25 and encoded.tell()<len(part):
            part = encoded.getvalue()
        decoded = Image.open(BytesIO(part)).convert('RGB')
        assert decoded.size==frame.size
        delta = ImageStat.Stat(ImageChops.difference(frame,decoded))
        channel_report[name] = dict(size=frame.size,source=sha256(frame.tobytes()).hexdigest(),
                                    packed=sha256(decoded.tobytes()).hexdigest(),rms=delta.rms,
                                    peak=[hi for lo,hi in delta.extrema])
        if name.endswith('_Normal') or name == 'E3_Recesses':
            packed = Image.open(BytesIO(part))
            current = normal_palette.measure(frame, packed)
            report = normal_report[name] = dict(final=current)
            if name in kept_rgb:
                assert current['exact'] and packed.mode == 'RGB'
            if name in power:
                report.update(previous_method=baseline, exponent=power[name])
                assert all(x <= y for x, y in zip(current['rgb_rms'], baseline['rgb_rms'])), name
                for key in ('direction', 'reconstruct_z'):
                    assert current[key]['rms_deg'] < baseline[key]['rms_deg'], name
                    assert current[key]['max_deg'] < baseline[key]['max_deg'], name
                    assert current[key]['over8'] == 0, name
                print(name, 'angular error', current['direction'], flush=True)
    parts.append(part)

# Limit transient predictor storage even on large workstations. Preserve
# export order irrespective of worker completion order.
slots = list(images)
with ThreadPoolExecutor(max_workers=2) as workers:
    for i,part in zip(slots,workers.map(lossless_filters,[parts[i] for i in slots]),strict=True):
        assert part not in seen
        seen.add(part)
        parts[i] = part
        if images[i] in normal_report:
            normal_report[images[i]]['png_bytes'] = len(part)
assert len(normal_report) == 8, normal_report.keys()
assert len(channel_report)==24
(path.parent/'_renders'/'channel_packing.json').write_text(
    json.dumps(channel_report, indent=2) + '\n', encoding='utf-8')
(path.parent/'_renders'/'normal_packing.json').write_text(
    json.dumps(normal_report, indent=2) + '\n', encoding='utf-8')
for view,part in zip(doc['bufferViews'],parts,strict=True):
    view.update(byteOffset=len(data),byteLength=len(part))
    data.extend(part)
    data.extend(bytes(-len(data)%4))
doc['buffers'][0]['byteLength'] = len(data)
header = json.dumps(doc,separators=(',',':')).encode()
header += b' '*(-len(header)%4)
result = struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(data),len(header),b'JSON')
path.write_bytes(result+header+struct.pack('<I4s',len(data),b'BIN\0')+data)
print(path.stat().st_size)
