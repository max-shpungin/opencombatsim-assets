# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""R6. ARC-164 crowns, release buttons and KB-26A nose. Local glTF mm."""
import numpy as np
from generate import unit


def circle(count):
    a=2*np.pi*np.arange(count)/count
    return np.c_[np.cos(a),np.sin(a),np.zeros(count)]


def band(m,n):
    # Walk both courses in the same direction. The denser course can
    # land midway along the other, including at the seam of the bore.
    i=j=0
    rows=[]
    while i<m or j<n:
        a,b=i%m,m+j%n
        if (2*i+1)*n <= (2*j+1)*m:
            i+=1
            rows.append((a,i%m,b))
        else:
            j+=1
            rows.append((a,m+j%n,b))
    return np.array(rows)


def solid(count,profile,origin,cell):
    # Keep the alternating UVs inside the original solid finish or lamp
    # cell. Never run an interpolated strip across other lamp addresses.
    count=np.broadcast_to(count,len(profile))
    points=[]
    normals=[]
    coords=[]
    pieces=[]
    offset=0
    for j,(r,z,angle) in enumerate(profile):
        radial=circle(count[j])
        points.append(origin+radial*r+[0,0,z])
        angle=np.deg2rad(angle)
        normals.append(np.cos(angle)*radial+[0,0,np.sin(angle)])
        assert count[j]%2==0
        coords.append(cell+np.c_[3*(np.arange(count[j])%2),
                       np.full(count[j],np.rint(9*j/(len(profile)-1)))])
        if j+1<len(profile):
            pieces.append(band(count[j],count[j+1])+offset)
        offset+=count[j]
    return np.vstack(points),np.vstack(normals),np.vstack(coords),np.vstack(pieces)


def endcap(piece,count,cell,back=False):
    v,n,t,f=piece
    rim=v[:count] if back else v[-count:]
    plane=np.tile([0,0,-1 if back else 1],(count+1,1))
    i=np.arange(count)
    uv=np.vstack([cell+np.c_[3*(i%2),np.zeros(count)],np.add(cell,[1,9])])
    faces=np.c_[i,(i+1)%count,np.full(count,count)]
    if back:
        # A closed, flat underside. Use one of its rim points as the
        # fan pole, keeping the repeated solid tile corners noncollinear.
        faces=faces[1:-1,::-1]
        faces[:,0]=0
        uv[0]=uv[-1]
        uv,plane=uv[:-1],plane[:-1]
    else:
        rim=np.vstack([rim,rim.mean(0)])
    return (np.vstack([v,rim]),np.vstack([n,plane]),
            np.vstack([t,uv]),np.vstack([f,faces+len(v)]))


def wheels(a,prefix):
    # channel_wheel in rotary_hardware.py. Restore the missing twelve
    # valleys right up to the slot and leave the captured underside intact.
    for i in (1,3,5):
        key=(prefix+f'uhf_tuning_{i}_knob','F2_Finishes')
        v,n,t,f=a.unpack(key)
        runs=a.parts[key]['extras']['source_runs']
        assert [r[1] for r in runs]==[36,12,78]
        ids,lower=np.unique(f[48:],return_inverse=True)
        radial=circle(24)[:,[0,2,1]]*[1,1,-1]
        valley=np.arange(24)%2
        rim=radial*(1-.065*valley[:,None])
        bottom=rim*5.6+[0,1.22,0]
        top=bottom.copy()
        top[:,1]=9.94-.092*valley
        assert max(np.linalg.norm(bottom[:,None]-v[ids],axis=2).min(1))<.001
        # Three repeats of the original flute chart. Split at its seams.
        p=np.arange(3)[:,None]*8+np.arange(9)
        j=(p%24).ravel()
        b=np.flatnonzero(np.arange(27)%9!=8)
        quads=np.c_[b,b+1,b+28,b+27]
        side=np.vstack([quads[:,[0,1,2]],quads[:,[0,2,3]]])
        u=1829.5+10.5*(p%8).ravel()
        u[8::9]=1913.5
        crown=np.vstack([top,[0,10.28,0]])
        k=np.arange(24)
        cap=54+np.c_[k,(k+1)%24,np.full(24,24)]
        points=np.vstack([bottom[j],top[j],crown,v[ids]])
        normals=np.vstack([unit(rim[j]-[0,.36,0]),unit(rim[j]+[0,.51,0]),
                           unit(np.vstack([.61*rim,[0,0,0]])+[0,1,0]),n[ids]])
        uv=np.vstack([np.c_[u,0*u+284.125],np.c_[u,0*u+181.5],
                      [1973,221]+crown[:,[0,2]]*(40/5.6),t[ids]])
        faces=np.vstack([side,cap,79+lower.reshape(-1,3)])
        runs[0][1]=len(side)
        runs[1][1]=len(cap)
        a.put(key,points,normals,uv,faces)


def buttons(a,prefix):
    def update(name,material,piece):
        key=prefix+name,material
        run,=a.parts[key]['extras']['source_runs']
        run[1]=len(piece[3])
        a.put(key,*piece)

    # Matched 10 degree pitch at the sliding contact, including the
    # bearing at the end of the four mm stroke. Use matching pitch at
    # the warning lens seat, then decrease the count with radius.
    key='ArrestingHook_Plunger'
    # Keep both measured cylindrical interfaces. Vary only the free roll.
    button=solid([36,36,24,22,20,24,24],[(7.45,.25,0),(7.45,5.21,8),(7.14,6.41,32),(6.36,7.01,76),
                     (4.88,7.01,108),(4.47,6.65,151),(4.47,5.68,180)],
                 [0,0,0],[1386,10])
    update(key,'F2_Finishes',button)
    tile=[466,50] if prefix else [902,182]
    lens=solid([24,20,16,12],[(4.525,5.55,11),(4.41,6.02,40),(3.44,6.32,79),(2.06,6.43,86)],
               [0,0,0],tile)
    update(key,'F2_Annunciators',endcap(lens,12,tile))
    tile=[1450,10]
    down=solid([24,24,20,16],[(6,2.13,0),(6,3.9,25),(5.4,4.3,63),(4.85,4.48,78)],[0,0,0],tile)
    down=endcap(endcap(down,16,tile),24,tile,True)
    update('gear_downlock_override','F2_Finishes',down)


def skirt(v,t,f,cx):
    # Retain the exact existing spindle joint. Its covered rim was reduced
    # independently on each station. Recover it in the pedestal plane.
    s,c=np.sin(np.radians(14)),np.cos(np.radians(14))
    frame=np.array([[1,0,0],[0,c,-s],[0,s,c]])
    center=[cx,-464.75193,-665.07852]
    local=(v-center)@frame.T
    r=np.linalg.norm(local[:,:2],axis=1)
    on=(abs(t[:,0]-296)<3)&(r<7)&(abs(local[:,2])<3)
    inner=on&(abs(r-2.14)<.001)
    ids=np.flatnonzero(inner)
    angles=np.arctan2(local[ids,1],local[ids,0])
    ids=ids[np.argsort((angles+.001)%(2*np.pi))]
    order=np.unique(np.rint(local[ids]*1000),axis=0,return_index=True)[1]
    ids=ids[np.sort(order)]
    # Keep the existing bore edges of the cover, splitting only their
    # outer edges. This also preserves irregularly spaced bearing points.
    assert len(ids) in (7,8)
    radial=circle(24)
    base=radial*6.8-[0,0,2.39]
    top=radial*6.55-[0,0,.35]
    wall=np.vstack([base,top])@frame+center
    points=np.vstack([wall,wall[24:],v[ids]])
    normals=np.vstack([unit(radial-[0,0,.15]),unit(radial+[0,0,.63]),
                       unit(radial+[0,0,1.45]),np.tile([0,0,1],(len(ids),1))])@frame
    u=3*(np.arange(len(points))%2)
    if len(ids)%2:
        u[-1]=1
    uv=[294,182]+np.c_[u,3*(np.arange(len(points))//24)]
    faces=list(band(24,24))
    mask=on[f].all(1)
    assert mask.sum()==36+len(ids) and not on[f[~mask]].any()
    for tri in f[mask&inner[f].any(1)]:
        row=[72+np.argmin(np.linalg.norm(v[ids]-v[k],axis=1)) if inner[k] else
             48+np.argmin(np.linalg.norm(wall[24:]-v[k],axis=1)) for k in tri]
        if sum(j<72 for j in row)==2:
            i,j,k=np.roll(row,2-np.argmax(row))
            assert (j-i)%24==2
            mid=48+(i-47)%24
            faces.extend([(i,mid,k),(mid,j,k)])
        else:
            faces.append(row)
    return mask,(points,normals,uv,np.array(faces))


def insert(a,key,edits,paint=None):
    # Replace several source runs of a single primitive in one operation.
    v,n,t,f=a.unpack(key)
    if paint is not None:
        paint(v,t,f)
    pieces=[]
    start=0
    for run in a.parts[key]['extras']['source_runs']:
        end=start+run[1]
        keep=np.ones(end-start,dtype=bool)
        additions=[]
        for label,mask,part in edits:
            if label!=run[0]:
                continue
            cut=mask[start:end]
            assert cut.sum()==mask.sum() and keep[cut].all()
            keep[cut]=False
            points,normals,uv,faces=part
            additions.append(faces+len(v))
            v,n,t=(np.vstack(arrays) for arrays in ((v,points),(n,normals),(t,uv)))
        chunk=np.vstack([f[start:end][keep],*additions])
        pieces.append(chunk)
        run[1]=len(chunk)
        start=end
    assert all(any(r[0]==label for r in a.parts[key]['extras']['source_runs'])
               for label,_,_ in edits)
    ids,tris=np.unique(np.vstack(pieces),return_inverse=True)
    a.put(key,v[ids],n[ids],t[ids],tris.reshape(-1,3))


def collars(a,rear):
    key=('Instructor' if rear else 'Pilot')+'_Panels','F2_Finishes'
    v,n,t,f=a.unpack(key)
    center=[-278 if rear else -319,-356,-694.5]
    x,y,z=(v-center).T
    inside=(np.hypot(x,y)<10)&(abs(z)<5)
    edits=[]
    for label,tile,profile in (
            ('Black oxide steel',[1110,182],[(9.7,0,6.54),(9.15,4.8,45),(6.4,4.8,131),(6.4,.14,180)]),
            ('CADMIUM_CHROMATE_STEEL',[142,10],[(8.821,4.83,50),(8.3,4.83,131)])):
        mask=(inside&(abs(t[:,0]-tile[0]-2)<3))[f].all(1)
        assert mask.sum()==(32 if len(profile)==2 else 88 if rear else 96)
        count=[22,24,32,32] if label=='Black oxide steel' else 26
        stock=solid(count,profile,center,tile)
        if label=='Black oxide steel':
            # Positive bottom inside the socket. The yellow panel remains
            # continuous underneath with .19 mm clearance at full depression.
            stock=endcap(stock,32,tile)
        edits.append((label,mask,stock))
    for x in (-49,-5,42):
        mask,part=skirt(v,t,f,x)
        edits.append(('Graphite',mask,part))
    insert(a,key,edits)


def nose(a,v,f):
    # Original KB-26A profiles from f2_camera.lens. The face is slashed
    # at 1.27, but the bore, the prism and the opposite shoulder are axial.
    radial=circle(36)
    def ring(r,d,dy=0):
        p=radial*r+[0,dy,0]
        p[:,2]=d-1.27*p[:,1]
        return p+[0,-37.55,-700]
    outside=ring(14.38,110.42)
    lip=ring(13.67,111.5)
    bore=ring(3.77,111.5,-4.35)

    def surface(p,q,n1,n2,tile):
        pos=np.vstack([p,q])
        norm=np.vstack([n1,n2])
        uv=tile+np.c_[3*(np.arange(len(pos))%2),np.repeat([0,9],[len(p),len(q)])]
        return pos,norm,uv,band(len(p),len(q))

    def cut(pos,outer,inner):
        x,y,z=pos.T
        r=np.hypot(x,y+37.55)
        h=z+700+1.27*(y+37.55)
        if outer:
            return (abs(r-14.38)<.001)&(abs(h-110.42)<.001)
        if inner:
            r=np.hypot(x,y+41.90)
        return (abs(r-(3.77 if inner else 13.67))<.001)&(abs(h-111.5)<.001)

    x,y,z=v.T
    ends=(abs(np.hypot(x,y+37.55)-14.38)<.001)&(abs(z+631.43)<.001)
    bases=(abs(np.hypot(x,y+41.9)-3.77)<.001)&(abs(z+593.75)<.001)
    front=cut(v,True,False)
    face=cut(v,False,False)
    mouth=cut(v,False,True)
    edits=[]
    def replace(label,mask,piece):
        select=mask[f].all(1)
        assert select.sum()==40
        edits.append((label,select,piece))
    def existing(mask,center):
        ids=np.unique(v[mask],axis=0)
        angles=np.arctan2(ids[:,1]-center,ids[:,0])
        assert len(ids)==20
        return ids[np.argsort((angles+.001)%(2*np.pi))]
    rear=existing(ends,-37.55)
    cell=existing(bases,-41.90)
    replace('CAST_GRIP_WRINKLE_BLACK',ends|front,
            surface(rear,outside,circle(20),radial,[2002,10]))
    # Analytic normal of the ruled chamfer, continuous around the slash.
    tangent=np.c_[-radial[:,1],radial[:,0],-1.27*radial[:,0]]
    bevel=unit(np.cross(tangent,lip-outside))
    replace('Blue black anodized edges',front|face,
            surface(outside,lip,bevel,bevel,[1970,10]))
    replace('Instrument well',mouth|bases,
            surface(bore,cell,-radial,-circle(20),[230,182]))

    # Reproject the same legend at its original pitch. Leave both glass
    # faces and all the f-stop, index and objective geometry untouched.
    key='Pilot_Panels','E3_Legends_PBR'
    p,n,uv,tri=a.unpack(key)
    sel=(cut(p,False,False)|cut(p,False,True))[tri].all(1)
    assert sel.sum()==40
    def project(pos):
        return [781.5,1905]+(pos[:,:2]+[0,37.55])*[6,-6*np.hypot(1,1.27)]
    ids=np.unique(tri[sel])
    assert abs(project(p[ids])-uv[ids]).max()<.002
    pos=np.vstack([lip,bore])
    part=pos,np.tile(unit(np.array([0,1.27,1])),(len(pos),1)),project(pos),band(36,36)
    insert(a,key,[('F-2 mechanical inscriptions',sel,part)])
    return edits


def camera_edge(a,sheet,v,t,f):
    # Owner 09: the exposed roll loses its coating along the turn. Give
    # those two courses and BOTH corner returns a developed strip at four
    # pixels/mm. Keep the rest of the housing in the original charts.
    from patina import vacant
    from forwardwork import swatch
    from tread import field,bell,smooth
    vacant(a,'F2_Finishes',992,291,1024,34)
    x,y,z=v.T
    u,w=t.T
    on=(u>268)&(u<678)&(w>834)&(w<905)&(z>-570.01)&(y>=-57.01)
    select=on[f].all(1)
    ids=np.unique(f[select])
    assert select.sum()==36 and len(ids)==72 and not np.isin(ids,f[~select]).any()
    width=np.interp(-y[ids],[53,54.1,57],[0,np.hypot(1.1,1.5),4.8])
    t[ids]=np.c_[1504+4*(u[ids]-473)/.73,298+4*width]

    y,x=np.indices((34,1024),dtype=float)
    s=(x-511.5)/4
    h=(y-6.5)/4
    grain=field(x,y,1.44,912)
    drag=field(x/6,y,3.8,650)
    rub=(.82*bell((s+19)/21)+.51*bell((s+95)/14)+.68*bell((s-77)/17)
         +.28*bell((s-13)/62)+.43*bell((s-110)/7))
    # A thin broken line follows the ridge. A few longer scrapes at the
    # catch taper out beneath the intact, less glossy coating.
    offset=h-1.69+.09*drag+.036*grain
    polish=bell(offset/.76)*rub
    bright=smooth((rub-.48+.19*drag+.09*grain)*3)
    edge=bright*smooth((.19+.108*rub-abs(offset)+.049*grain)*6)
    tone=33+2*grain+1.1*drag+11*polish+113*edge
    rgb=tone[:,:,None]+[0,4,4]
    orm=np.dstack([np.full_like(x,252),159+3*grain-31*polish-37*edge,23+171*edge])
    swatch(a,sheet,(992,291),rgb,orm,.009*grain-.043*edge,1.5)

    # The coarse, adjacent lid chart also painted a second row of white
    # dots inside the edge. Retain its grain, bedding, fastener hollows
    # and hand polish. End that wear on the rolled edge itself.
    y,x=np.indices((19,208),dtype=float)
    y+=106
    u,w=(x-103.5)/.8,(y-62)/.75
    opening=np.hypot(np.maximum(0,abs(u)-55.5),np.maximum(0,abs(w-41)-3))-10
    screw=np.hypot(abs(u)-100,w-62)-3.5
    bed=.62*bell((opening-1)/1.7)+.85*bell(screw/1.6)
    touch=bell((w-60)/12)*bell((u+8)/53)
    chip=field(x,y,1.8,103)
    coarse=field(x,y,11.,197)
    tone=33+1.5*coarse+.62*chip+3*touch-12*bed
    rgb=(4*np.rint(tone/4))[:,:,None]+[0,4,4]
    orm=np.dstack([252-88*bed,159+3*coarse-17*touch,np.full_like(x,23)])
    swatch(a,sheet,(1144,612),rgb,orm,.021*chip-.13*bed,1.1)


def keeper(v,t,f,center):
    # The ordered white inlays are an approved datum. Fit two courses
    # of the turned lips to the existing edges, down to the last corner.
    # The engraved strip and its carrier meet along one common line.
    x,y,z=(v-center).T
    area=(abs(x)<10.66)&(abs(y)>8.85)&(abs(y)<19)&(z>4.91)&(z<18.81)
    cut=(area&(t[:,0]>=1970)&(t[:,0]<=1973))[f].all(1)
    paint=(area&(t[:,0]>=1514)&(t[:,0]<=1517))[f].all(1)
    assert cut.sum()==192 and paint.sum()==28
    m=10
    p=[]
    def sheet(points,normals,tri,split=None):
        if split is None:
            split=len(points)//2
        uv=[1970,10]+np.c_[3*(np.arange(len(points))%2),
                          (np.arange(len(points))>=split)*9]
        p.append((np.asarray(points),np.asarray(normals),uv,np.asarray(tri)))

    def seam(m,n):
        # Open, unequal courses. Place each triangle against its nearest
        # neighbour in arc length. Both sides use the same end planes.
        i=j=0
        row=[]
        while i<m or j<n:
            a,b=i,m+1+j
            if (2*i+1)*n<=(2*j+1)*m:
                row.append((a,a+1,b))
                i+=1
            else:
                row.append((a,b+1,b))
                j+=1
        return np.asarray(row)

    up=np.array([0.,0.,1.])
    for sign in (-1,1):
        ids=np.unique(f[paint&(y[f]*sign>0).all(1)])
        strip=np.unique(v[ids],axis=0)
        assert len(strip)==16
        strip=strip[np.lexsort((strip[:,1]*sign,strip[:,0]*sign))].reshape(8,2,3)
        assert np.allclose(sign*np.diff(strip[:,:,1],axis=1),1.06,atol=.0001)
        far=strip[0,0,2]-center[2]
        assert abs(far-(18.8 if sign>0 else 14.45))<.0001
        bands=[]
        for width,inside,outside,depth in ((10.65,11.48,18.72,4.93),
                    (10.51,11.48,16.34,far-.65),(10.17,12.16,15.78,far)):
            theta=np.arcsin(width/23.2)*np.linspace(-1,1,m+1)
            c,s=np.cos(theta),np.sin(theta)
            tang=sign*np.c_[c,-s,0*c]
            bands.append([center+np.c_[sign*23.2*s,sign*(row+23.2*(c-1)),0*c+depth]
                          for row in (inside,outside)]+[tang])
        bands.append([strip[:,0],strip[:,1]])
        for j,flip in enumerate((1,-1)):
            b,c,h,q=[r[j] for r in bands]
            base=flip*unit(np.cross(bands[0][2],c-b))
            side=flip*unit(np.cross(bands[1][2],c-b))
            fold=flip*unit(np.cross(bands[1][2],h-c))
            crown=flip*unit(np.cross(bands[2][2],h-c))
            joint=unit(2.75*side+fold)
            tip=unit(.57*crown+up)
            tri=seam(m,m)[:,::flip]
            sheet(np.vstack([b,c]),np.vstack([base,joint]),tri)
            sheet(np.vstack([c,h]),np.vstack([joint,tip]),tri)
            sheet(np.vstack([h,q]),np.tile(up,(len(h)+len(q),1)),
                  seam(m,len(q)-1)[:,::flip],len(h))
        for j in range(3):
            for end,rev in ((0,-1),(-1,1)):
                lip=np.array([row[end] for layer in bands[j:j+2] for row in layer[:2]])
                faces=np.array([[0,1,2],[1,3,2]])[:,::rev]
                a,b,c=lip[faces[0]]
                d=unit(np.cross(b-a,c-a))
                if j==2:
                    assert d[2]>.999
                sheet(lip,np.tile(d,(4,1)),faces)
    offsets=np.cumsum([0]+[len(a) for a,n,t0,f0 in p[:-1]])
    stock=tuple(np.vstack([q[k] for q in p]) for k in range(3))
    faces=np.vstack([q[3]+b for q,b in zip(p,offsets)])
    return [('Blue black anodized edges',cut,(*stock,faces))]


def fittings(a,rear,sheet):
    key=('Instructor' if rear else 'Pilot')+'_Fittings','F2_Finishes'
    v,n,t,f=a.unpack(key)
    center=[-244,-356,-700] if rear else [-278,-285,-700]
    x,y,z=(v-center).T
    mask=((np.hypot(x,y)<10)&(z>4.99)&(z<10.16))[f].all(1)
    assert mask.sum()==160
    profile=[(9.27,5,1),(9.19,9.37,15),(8.76,10.15,57),(7.94,10.15,132),(7.94,5,180)]
    # The inner bore bears on the hook plunger. The rolled lip and
    # hidden return can share wider intervals than the running wall.
    edits=[('Parkerized steel',mask,solid([24,30,30,36,36],profile,center,[1642,10]))]
    edits.extend(keeper(v,t,f,center))
    if not rear:
        edits.extend(nose(a,v,f))
    insert(a,key,edits,None if rear else lambda v,t,f: camera_edge(a,sheet,v,t,f))


def split_downlock(a):
    # Both warning-silence switches use the original DOWNLOCK topology.
    # Leave their streams intact. Both red caps still share the new ones.
    front,back=[a.parts[p+'gear_downlock_override','F2_Finishes'] for p in ('','Rear_')]
    for attr in ('POSITION','NORMAL','indices'):
        hosts=[part if attr=='indices' else part['attributes'] for part in (front,back)]
        old=hosts[0][attr]
        assert hosts[1][attr]==old
        spec=a.doc['accessors'][old]
        view=a.doc['bufferViews'][spec['bufferView']]
        hosts[0][attr]=hosts[1][attr]=len(a.doc['accessors'])
        a.doc['accessors'].append(dict(spec,bufferView=len(a.doc['bufferViews'])))
        a.doc['bufferViews'].append(dict(view,byteOffset=len(a.blob)))
        stream=a.array(old).tobytes()
        a.blob+=stream+bytes(-len(stream)%4)


def apply(a,sheet,repack):
    split_downlock(a)
    for rear,prefix in enumerate(('', 'Rear_')):
        wheels(a,prefix)
        buttons(a,prefix)
        collars(a,rear)
        fittings(a,rear,sheet)
