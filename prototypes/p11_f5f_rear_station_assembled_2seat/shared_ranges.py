"""Share byte-exact vertex attributes on paired rigid seat assemblies.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

An index permutation places common attribute records at the end of one
stream and the start of its partner. Each accessor keeps its own tightly
packed bufferView. The matching interval of bytes belongs to both views.
No draw, transform, material, vertex or triangle is combined.
"""
from collections import Counter, defaultdict, deque
from itertools import combinations
import numpy as np


PAIRS = (('CockpitTub_Front','CockpitTub_Rear'),
         ('EjectionSeat_Front','EjectionSeat_Rear'),
         ('Pilot_Panels','Instructor_Panels'),('Pilot_Fittings','Instructor_Fittings'),
         ('PilotCanopy_Frame','InstructorCanopy_Frame'),
         ('PilotCanopy_Balance','InstructorCanopy_Balance'),
         ('CanopyHandle_Front','CanopyHandle_Rear'),
         ('ThrottleLever_L','Rear_ThrottleLever_L'),('ThrottleLever_R','Rear_ThrottleLever_R'))


def ids(pr):
    return [pr['indices'],*pr['attributes'].values()]


def matching(left,right):
    """Choose a common set of whole attributes, comparing every bit."""
    def rows(attrs,keys):
        data = np.column_stack([attrs[k] for k in keys])
        return np.ascontiguousarray(data).view('V'+str(data.shape[1])).ravel()

    keys = sorted(k for k in left.keys() & right.keys()
                  if left[k].shape[1]==right[k].shape[1])
    best = (0,())
    for n in range(1,len(keys)+1):
        for subset in combinations(keys,n):
            x,y = rows(left,subset),rows(right,subset)
            _,ii = np.unique(np.concatenate((x,y)),return_inverse=True)
            size = int(ii.max())+1
            a,b = np.bincount(ii[:len(x)],minlength=size),np.bincount(ii[len(x):],minlength=size)
            best = max(best,(int(np.minimum(a,b).sum())*x.itemsize,subset))
    saved,keys = best
    if saved<256:
        return
    # Preserve the relative order of matching front records, including
    # duplicates. All other vertices retain their order within each side.
    x,y = rows(left,keys),rows(right,keys)
    slots = defaultdict(deque)
    for j,v in enumerate(y.tolist()):
        slots[v].append(j)
    pairs = [(i,slots[v].popleft()) for i,v in enumerate(x.tolist()) if slots.get(v)]
    assert len(pairs)*x.itemsize==saved
    a,b = np.array(pairs).T
    return keys,len(a),np.r_[np.delete(np.arange(len(x)),a),a],np.r_[b,np.delete(np.arange(len(y)),b)]


def reuse(doc,blob):
    """Pack after every UV is final. Check all indexed streams after repacking."""
    acc = doc['accessors']
    views = doc['bufferViews']
    meshes = {m['name']:m['primitives'] for m in doc['meshes']}
    uses = Counter(i for m in doc['meshes'] for p in m['primitives'] for i in ids(p))
    refs = Counter(a['bufferView'] for a in acc)
    refs.update(im['bufferView'] for im in doc.get('images',[]))
    def part(i):
        v = acc[i]['bufferView']
        assert not acc[i].get('byteOffset') and 'byteStride' not in views[v]
        return v
    def view(data,v):
        start = views[v].get('byteOffset',0)
        return memoryview(data)[start:start+views[v]['byteLength']]
    chunks = [view(blob,v) for v in range(len(views))]

    def read(source,p):
        a = p['indices']
        dtype = {5121:'u1',5123:'<u2',5125:'<u4'}[acc[a]['componentType']]
        idx = np.frombuffer(source[part(a)],dtype=dtype)
        attrs = {k:np.frombuffer(source[part(i)],dtype='u1').reshape(acc[i]['count'],-1)
                 for k,i in p['attributes'].items()}
        return idx,attrs

    def reorder(p,idx,attr,order):
        assert np.array_equal(np.sort(order),np.arange(len(order)))
        inv = np.argsort(order)
        remapped = inv[idx].astype(idx.dtype)
        assert np.array_equal(order[remapped],idx)
        chunks[part(p['indices'])] = remapped.tobytes()
        for k,i in p['attributes'].items():
            chunks[part(i)] = attr[k][order].tobytes()

    original = chunks.copy()
    links,followers,checks = {},set(),[]
    index_cost = 0
    def partners():
        # Give the large homologous structures first choice. Leave their
        # unmatched slots eligible for the small rigid hardware search.
        for l,r in PAIRS:
            def slots(name):
                return {p['material']:p for p in meshes.get('SM_'+name,())}
            a,b = slots(l),slots(r)
            for mat in sorted(a.keys() & b.keys()):
                yield a[mat],b[mat]

        # The same draw can share several streams with one partner.
        # Exclude every previously permuted draw as a unit. This also
        # covers draws that received a private copy of a shared index.
        taken = {id(p) for p in checks}
        by_material = defaultdict(list)
        draws = {}
        for key,prims in meshes.items():
            for j,p in enumerate(prims):
                if id(p) in taken or any(uses[i]!=1 or refs[part(i)]!=1 for i in ids(p)):
                    continue
                count = acc[p['attributes']['POSITION']]['count']
                if count>=28:
                    draws[key,j]=p
                    by_material[p['material']].append(((key,j),read(chunks,p)[1]))
        best = []
        for group in by_material.values():
            for (a,u),(b,v) in combinations(group,2):
                option = matching(u,v)
                if option:
                    fields,n,_,_ = option
                    best.append((n*sum(u[k].shape[1] for k in fields),a,b))
        used = set()
        for size,left,right in sorted(best,reverse=True):
            if left in used or right in used:
                continue
            used.update((left,right))
            yield draws[left],draws[right]

    for p,q in partners():
        # The two Northrop seats can have identical topology even
        # with very different upholstery and belt drape. In that case
        # Blender has already shared the triangle order. Only give
        # the second seat its own indices if the exact vertex match
        # pays for the additional view, accessor and index bytes.
        shared = p['indices']==q['indices']
        if any(refs[part(i)]!=1 or uses[i]!=(2 if shared and i==p['indices'] else 1)
               for i in ids(p)+ids(q)):
            continue
        ix,x = read(chunks,p)
        iy,y = read(chunks,q)
        match = matching(x,y)
        if match is None:
            continue
        keys,count,m,n = match
        if shared:
            old=part(q['indices'])
            cost=(len(chunks[old])+3)&~3
            if sum(x[k].shape[1] for k in keys)*count<=cost+512:
                continue
            index_cost+=cost
            acc.append(dict(acc[q['indices']],bufferView=len(views)))
            views.append(dict(views[old]))
            chunks.append(chunks[old])
            original.append(original[old])
            q['indices']=len(acc)-1
            assert read(original,q)[0].tobytes()==iy.tobytes()
        reorder(p,ix,x,m)
        reorder(q,iy,y,n)
        for k in keys:
            head = part(p['attributes'][k])
            tail = part(q['attributes'][k])
            length = x[k].shape[1]*count
            assert length%4==0 and chunks[head][-length:]==chunks[tail][:length]
            assert views[head].get('target')==views[tail].get('target')==34962
            links[head] = tail,length
            followers.add(tail)
        checks.extend((p,q))
    assert len(checks)==len({id(p) for p in checks})
    result = bytearray()
    for i,chunk in enumerate(chunks):
        if i in followers:
            continue
        views[i]['byteOffset'] = len(result)
        result.extend(chunk)
        if i in links:
            j,size = links[i]
            views[j]['byteOffset'] = len(result)-size
            result.extend(chunks[j][size:])
        result.extend(bytes(-len(result)%4))
    packed = [view(result,v) for v in range(len(views))]
    assert all(views[v]['byteOffset']%4==0 and chunk==packed[v] for v,chunk in enumerate(chunks))
    corners = 0
    for p in checks:
        i,old = read(original,p)
        j,new = read(packed,p)
        assert all(np.array_equal(old[k][i],new[k][j]) for k in old)
        corners += len(i)
    saved = sum(n for _,n in links.values())-index_cost
    assert len(blob)==len(result)+saved
    print('Shared spans',len(links),'saved',saved,'bytes. Exact corners',corners,flush=True)
    return result


def reuse_ends(doc, source):
    """Extend exact attribute chains across the free ends of paired parts."""
    acc, views = doc['accessors'], doc['bufferViews']
    draws = [p for m in doc['meshes'] for p in m['primitives']]
    def streams(p):
        return dict(INDICES=p['indices'], **p['attributes'])
    def view(p, key):
        a = acc[streams(p)[key]]
        assert not a.get('byteOffset') and not views[a['bufferView']].get('byteStride')
        return a['bufferView']
    def size(p):
        return acc[p['attributes']['POSITION']]['count']
    refs = Counter(view(p,k) for p in draws for k in streams(p))
    offsets = [v.get('byteOffset',0) for v in views]
    chunks = [memoryview(source)[a:a+v['byteLength']] for a,v in zip(offsets,views)]
    outgoing, incoming = {}, {}
    merged = set()
    order = sorted(range(len(views)), key=lambda i: (offsets[i],len(chunks[i])))
    for i,j in zip(order,order[1:]):
        length = offsets[i]+len(chunks[i])-offsets[j]
        if length > 0:
            # reuse() started with disjoint pairs. Call before whole-range reuse.
            assert i not in merged and j not in merged
            assert length<=min(len(chunks[i]),len(chunks[j])) and length%4==0
            assert chunks[i][-length:]==chunks[j][:length]
            merged.update((i,j))
            outgoing[i],incoming[j] = (j,length),length
    def indices(p, buffers):
        component = acc[p['indices']]['componentType']
        return np.frombuffer(buffers[view(p,'INDICES')],dtype={5121:'u1',5123:'<u2',5125:'<u4'}[component])
    def rows(p,k,buffers):
        raw = buffers[view(p,k)]
        return np.frombuffer(raw,dtype='V'+str(len(raw)//size(p)))
    def reorder(p,perm):
        old = indices(p,chunks)
        assert np.array_equal(np.sort(perm),np.arange(size(p)))
        moved = np.argsort(perm)[old]
        assert moved.max()<np.iinfo(old.dtype).max and np.array_equal(perm[moved],old)
        chunks[view(p,'INDICES')] = moved.astype(old.dtype).tobytes()
        for k in p['attributes']:
            chunks[view(p,k)] = rows(p,k,chunks)[perm].tobytes()
    bounds, histogram = {}, {}
    for i,p in enumerate(draws):
        if any(refs[view(p,k)]!=1 for k in streams(p)):
            continue
        start,stop = 0,size(p)
        for k in p['attributes']:
            j = view(p,k)
            step = len(chunks[j])//size(p)
            lo,hi = incoming.get(j,0),outgoing.get(j,(None,0))[1]
            assert lo%step==hi%step==0
            start = max(start,lo//step)
            stop = min(stop,size(p)-hi//step)
        if stop-start<6 or size(p)>np.iinfo(indices(p,chunks).dtype).max:
            continue
        bounds[i] = start,stop
        for k in ('NORMAL','TANGENT','TEXCOORD_0','POSITION'):
            if k in p['attributes'] and acc[p['attributes'][k]]['componentType'] == 5126:
                a = acc[p['attributes'][k]]
                assert a['componentType']==5126 and not a.get('normalized')
                part = rows(p,k,chunks)[start:stop]
                histogram[i,k] = (part.itemsize,Counter(part.tolist()))
    # Require an exposed end of both drawings and compare complete records.
    candidates = []
    for a,b in combinations(bounds,2):
        for i,j in ((a,b),(b,a)):
            if bounds[i][1]!=size(draws[i]) or bounds[j][0]!=0:
                continue
            for k in ('NORMAL','TANGENT','TEXCOORD_0','POSITION'):
                if (i,k) in histogram and (j,k) in histogram:
                    stride,x = histogram[i,k]
                    step,y = histogram[j,k]
                    assert stride==step
                    if len(y)<len(x):
                        x,y = y,x
                    savings = step*sum((x&y).values())
                    if savings>=96:
                        candidates.append((savings,i,j,k))
    original = chunks.copy()
    used = set()
    earned = 0
    for saving,i,j,k in sorted(candidates,reverse=True):
        if i in used or j in used:
            continue
        p,q = draws[i],draws[j]
        left,right = view(p,k),view(q,k)
        end = right
        while end in outgoing:
            end = outgoing[end][0]
        if end==left:  # This would close a loop in this stream.
            continue
        assert left not in outgoing and right not in incoming
        m,n = bounds[i][0],bounds[j][1]
        ix,iy = rows(p,k,chunks),rows(q,k,chunks)
        slots = defaultdict(deque)
        for u,x in enumerate(iy[:n].tolist()):
            slots[x].append(u)
        pairs = [(v,slots[x].popleft()) for v,x in enumerate(ix[m:].tolist(),start=m) if slots.get(x)]
        assert len(pairs)*ix.itemsize==saving
        u,v = np.array(pairs).T
        reorder(p,np.r_[np.delete(np.arange(size(p)),u),u])
        reorder(q,np.r_[v,np.delete(np.arange(size(q)),v)])
        outgoing[left],incoming[right] = (right,saving),saving
        used.update((i,j))
        earned += saving
    result = bytearray()
    stored = set()
    for i in range(len(views)):
        if i in incoming:
            continue
        while True:
            assert i not in stored
            stored.add(i)
            n = incoming.get(i,0)
            if n:
                assert result[-n:]==chunks[i][:n] and n%4==0
            views[i]['byteOffset'] = len(result)-n
            result.extend(chunks[i][n:])
            if i not in outgoing:
                break
            i = outgoing[i][0]
        result.extend(bytes(-len(result)%4))
    assert len(source)-len(result)==earned and len(stored)==len(views)
    readback = [memoryview(result)[v['byteOffset']:v['byteOffset']+v['byteLength']] for v in views]
    assert all(v['byteOffset']%4==0 and x==y for v,x,y in zip(views,chunks,readback))
    for i in sorted(used):
        p = draws[i]
        a,b = indices(p,original),indices(p,readback)
        for k in p['attributes']:
            assert rows(p,k,original)[a].tobytes()==rows(p,k,readback)[b].tobytes()
    print('Extended attribute links',len(used)//2,'payload saving',earned)
    return result


def reuse_contained(doc, source):
    """Reuse whole repeated subranges after permutation and visibility trimming."""
    views = doc['bufferViews']
    accessors = doc['accessors']
    types = {}
    for mesh in doc['meshes']:
        for draw in mesh['primitives']:
            for semantic,index in dict(INDICES=draw['indices'], **draw['attributes']).items():
                a = accessors[index]
                group = (semantic, a['type'], a['componentType'], a.get('normalized',False))
                assert types.setdefault(a['bufferView'],group)==group
    current = {}
    # Treat any overlapping ranges generated by reuse() as one block.
    regions = []
    for i,v in sorted(enumerate(views),key=lambda pair:pair[1].get('byteOffset',0)):
        start = v.get('byteOffset',0)
        stop = start+v['byteLength']
        assert start%4==0 and v['buffer']==0 and stop<=len(source) and 'byteStride' not in v
        current[i] = start
        if regions and start<regions[-1][1]:
            prev = regions[-1]
            assert types.get(i)==types.get(prev[2][0])
            prev[1] = max(prev[1],stop)
            prev[2].append(i)
        else:
            regions.append([start,stop,[i]])
    pool = defaultdict(list)
    shared = {}
    for start,stop,ids in sorted(regions,key=lambda item:item[0]-item[1]):
        spec = types.get(ids[0])
        if not spec:
            continue  # Images.
        dim = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[spec[1]]
        size = {5121:1,5123:2,5125:4,5126:4}[spec[2]]
        data = bytes(source[start:stop])
        for dest,other in pool[spec]:
            offset = other.find(data)
            while offset>=0 and (offset%4 or offset%(size*dim)):
                offset = other.find(data,offset+1)
            if offset>=0:
                shared[start] = dest,offset
                break
        else:
            pool[spec].append((start,data))
    stored = {}
    result = bytearray()
    for start,stop,ids in regions:
        if start not in shared:
            stored[start] = len(result)
            result.extend(source[start:stop])
            result.extend(bytes(-len(result)%4))
    for start,stop,ids in regions:
        ref,step = shared.get(start,(start,0))
        for i in ids:
            old = current[i]
            new = stored[ref]+step+old-start
            n = views[i]['byteLength']
            assert new%4==0 and source[old:old+n]==result[new:new+n]
            views[i]['byteOffset'] = new
    assert len(source)-len(result)==sum((y-x+3)&~3 for x,y,_ in regions if x in shared)
    print('Reused subranges',len(shared),'payload saving',len(source)-len(result))
    return result
