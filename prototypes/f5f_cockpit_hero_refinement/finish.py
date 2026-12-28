# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5F pass 3. Form the two intake indicators and refinish the installed cockpit.
Run from Blender. The PNG step uses the same external Python as the P-11 packer.
All positions are local glTF axes, mm. Original embedded procedural art only.
"""
from pathlib import Path
import sys
import subprocess

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'/'pass2'
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(OUT/'deps')]
# Blender also imports this module for read-only measurements. Only the
# explicit script entry point delegates a build to the packing interpreter.
if 'bpy' in sys.modules and __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    subprocess.run(['python','-B',__file__,*args],check=True)
    __name__='blender_launcher'
else:
    from concurrent.futures import ThreadPoolExecutor
    from hashlib import sha256
    import io
    import json
    import struct
    import zlib
    import numpy as np
    import generate as g

APPROVED='818b7b6363780a81dda22a6e2b5f7458e4b451078f269ffb66aa794da2c01133'


def approved():
    a=g.Assembly()
    g.camera(a)
    g.blades(a)
    g.standby(a)
    data=a.encode()
    assert sha256(data).hexdigest()==APPROVED
    a.blob=data[28+int.from_bytes(data[12:16],'little'):]
    a.pending.clear()
    a.sheets={}
    for node in a.doc['nodes']:
        if 'mesh' in node:
            for prim in a.doc['meshes'][node['mesh']]['primitives']:
                mat=a.doc['materials'][prim['material']]['name']
                a.parts[node['name'],mat]=prim
    return a


def sheet(a,i):
    from PIL import Image
    if i not in a.sheets:
        v=a.doc['bufferViews'][a.doc['images'][i]['bufferView']]
        start=v['byteOffset']
        a.sheets[i]=Image.open(io.BytesIO(a.blob[start:start+v['byteLength']])).copy()
    return a.sheets[i]


def pack(pic,trial):
    from PIL import Image
    raw=io.BytesIO()
    pic.save(raw,format='PNG',optimize=True)
    png=raw.getvalue()
    if trial:
        return png
    from zopfli.zlib import compress
    # Cache only lossless scanlines. Decode again even on a cache hit.
    source=pic.info.get('p11')
    dest=OUT/('z_'+sha256(png+(b'315:372'+source if source else
                         b'raw-rows' if pic.info.get('rows') else b'')).hexdigest()+'.png')
    if not dest.exists():
        off=8
        chunks=[]
        while off<len(png):
            size=int.from_bytes(png[off:off+4],'big')
            if png[off+4:off+8]==b'IDAT':
                if not chunks:
                    start=off
                chunks.append(png[off+8:off+8+size])
                end=off+12+size
            off+=size+12
        src=zlib.decompress(b''.join(chunks))
        if pic.info.get('rows'):
            src=b''.join(b'\0'+line.tobytes() for line in np.array(pic))
        if source:
            # Preserve P-11's lossless filters outside the starboard chart.
            # A replacement row can also affect the predictor on the next row.
            rows=bytearray(zlib.decompress(source[source.index(b'IDAT')+4:]))
            assert len(rows)==6145*2048
            values=np.array(pic)
            for y in range(315,372):
                pos=y*6145
                assert rows[pos] in (0,2)
                line=values[y] if not rows[pos] else values[y]-values[y-1]
                rows[pos+1:pos+6145]=line.tobytes()
            src=bytes(rows)
        data=compress(src,numiterations=8)
        assert zlib.decompress(data)==src
        chunk=b'IDAT'+data
        new=png[:start]+struct.pack('>I',len(data))+chunk+struct.pack('>I',zlib.crc32(chunk))+png[end:]
        winner=min([new,png],key=len)
        assert Image.open(io.BytesIO(winner)).convert('RGB').tobytes()==pic.convert('RGB').tobytes()
        dest.write_bytes(winner)
    data=dest.read_bytes()
    assert Image.open(io.BytesIO(data)).convert('RGB').tobytes()==pic.convert('RGB').tobytes()
    return data


def finish(a,trial):
    geom=a.encode()
    raw=bytearray(geom[28+int.from_bytes(geom[12:16],'little'):])
    views=a.doc['bufferViews']
    jobs=[]
    with ThreadPoolExecutor(6) as pool:
        packed=[(i,pool.submit(pack,pic,trial)) for i,pic in a.sheets.items()]
        for i,result in packed:
            v=views[a.doc['images'][i]['bufferView']]
            start=v['byteOffset']
            value=result.result()
            print(i,len(value)-v['byteLength'],flush=True)
            jobs.append((start,start+v['byteLength'],v,value))
    for start,end,v,value in sorted(jobs,reverse=True):
        limit=(end+3)//4*4
        assert all(w is v or w['byteOffset']+w['byteLength']<=start or w['byteOffset']>=limit for w in views)
        padded=value+bytes(-len(value)%4)
        raw[start:limit]=padded
        v['byteLength']=len(value)
        for w in views:
            if w['byteOffset']>=limit:
                w['byteOffset']+=len(padded)-(limit-start)
    a.doc['asset']['generator']='OpenCombatSim / F-5F hero pass 3 with frozen OTTO B-8'
    a.doc['buffers'][0]['byteLength']=len(raw)
    head=json.dumps(a.doc,separators=(',',':'),allow_nan=False).encode()
    head+=b' '*(-len(head)%4)
    return (struct.pack('<4sIII4s',b'glTF',2,len(head)+len(raw)+28,len(head),b'JSON')+
            head+struct.pack('<I4s',len(raw),b'BIN\0')+raw)


def repack(a,key,v,n,t,f,keep,extra=None):
    groups=[]
    start=0
    for row in a.parts[key]['extras']['source_runs']:
        end=start+row[1]
        faces=f[start:end][keep[start:end]]
        if extra and row[0]==extra[0]:
            faces=np.vstack((faces,extra[1]))
        groups.append(faces)
        row[1]=len(faces)
        start=end
    used,indices=np.unique(np.vstack(groups).ravel(),return_inverse=True)
    a.put(key,v[used],n[used],t[used],indices.reshape(-1,3))


def trim(a,seat):
    # Four 0.08 mm reveals. Seat the crowns flush on their existing black
    # lands. Keep the curved normals. Omit the now buried side strips.
    v,n,t,f=a.unpack(seat+'_Panels')
    z=v[f,2]
    lip=(abs(z+689.62)<.001)&(abs(t[f,0]-144)<4)
    assert lip.all(1).sum()==64 and lip.any(1).sum()==192
    v[np.unique(f[lip.all(1)]),2]=-689.67
    repack(a,seat+'_Panels',v,n,t,f,lip.all(1)|~lip.any(1))



def finish_cells(a):
    # Subdued phosphate plate with a narrow rubbed radius. Separate
    # cylindrical wall, turned lip, flat face and blackened window return.
    stops=[(695,(19,21,24),157,6),(718,(26,29,32),144,13),
           (722,(43,46,50),125,58),(729,(68,71,74),108,102),
           (735,(19,21,24),151,12),(741,(15,16,17),167,67),
           (745,(36,38,41),128,80),(756,(53,56,61),116,122),
           (759,(42,45,50),120,112),(761,(71,74,78),104,135),
           (767,(136,139,143),86,199),(773,(73,76,80),102,154),
           (775,(48,51,55),132,110),(778,(85,88,92),104,140),
           (780,(42,45,48),132,110),(788,(35,37,39),138,86),
           (793,(19,20,23),153,60),(798,(48,51,54),115,101),
           (801,(70,73,76),101,128),(809,(15,16,18),155,32),
           (814,(13,14,17),178,17),(842,(10,11,13),180,12)]
    for (start,c,r,m),(end,d,s,k) in zip(stops,stops[1:]):
        for y in range(start,end):
            w=(y-start)/(end-start)
            val=np.rint((1-w)*np.array([*c,r,m])+w*np.array([*d,s,k])).astype(int)
            sheet(a,29).paste(tuple(val[:3]),(198,y,399,y+1))
            sheet(a,28).paste((255,*val[3:]),(198,y,399,y+1))
    sheet(a,29).paste((25,27,30),(456,630,664,828))
    sheet(a,28).paste((255,152,50),(456,630,664,828))


def markings(a):
    import intake_ink
    intake_ink.paint(a,sheet)
    # Keep the approved panel lettering tied to the plate in both stations.
    # Raise the rule instead of pushing the last line under the breaker
    # caps. The text samples stay at their exact approved coordinates.
    for i in (0,1,2):
        pic=sheet(a,i)
        if i in (0,1):
            buf=a.doc['bufferViews'][a.doc['images'][i]['bufferView']]
            off=buf['byteOffset']
            pic.info['p11']=a.blob[off:off+buf['byteLength']]
        src=pic.copy()
        # The top of the live chart is at 316.5. Keep a two-pixel line
        # plus antialiasing inside that bound and the three ink rows intact.
        pic.paste(src.crop((848,317,1343,329)),(848,316))
        pic.paste(src.crop((876,322,1316,330)),(876,322))
        pic.paste(src.crop((864,321,1327,322)),(864,319))
        pic.paste(src.getpixel((888,330)),(876,320,1316,322))


def pointers(a):
    from PIL import Image
    v,n,t,f=a.unpack('lighting_console_knob')
    ink=t[:,0]>100
    assert ink.sum()==9
    # Widen the index across its blade without lengthening the tip.
    direction=np.array([np.cos(np.radians(55)),np.sin(np.radians(55))])
    axial=np.array([-direction[1],direction[0]])
    # Move the matching casting edge too. The blade and stripe share this seam.
    move=(np.linalg.norm(v[:,None]-v[ink],axis=2)<.001).any(1)
    side=v[move][:,[0,2]]@direction
    spread=np.minimum(abs(side)*1.30,.65*np.maximum(0,1.10-abs(side)))
    v[np.ix_(move,[0,2])]+=np.outer(spread*np.sign(side),direction)
    # Broader molded flanks keep the projecting witness, hub and outer
    # pick envelope fixed. The upper shoulder rolls back onto the crown.
    sides=(v[:,1]>2.15)&(abs(v[:,1]-2.30)>.02)&~move
    across=v[sides][:,[0,2]]@direction
    width=np.sign(across)*np.minimum(.94,abs(across)*.24)
    v[np.ix_(sides,[0,2])]+=np.outer(width,direction)
    t[ink]+=[0,872]
    # Dark thermoset lighting-control bodies. Keep the original fine
    # molded relief but separate these UVs from the gray toggle hardware.
    t[~ink]+=[1460,322]
    for layer in (28,29,30):
        pic=sheet(a,layer)
        detail=np.array(pic.crop((0,0,96,169))).astype(float)
        if layer==29:
            detail=(detail-[123,127,133])*.90+[42,44,48]
        elif layer==28:
            detail[:,:,1]+=13
            detail[:,:,2]=6
        pic.paste(Image.fromarray(np.clip(detail,0,255).astype('uint8')),(1460,322))
    sheet(a,29).paste((241,237,218),(91,860,135,907))
    sheet(a,28).paste((255,135,0),(91,860,135,907))
    # Return the witness across the flat crown where it can be read
    # when the sloped end points away from the pilot.
    pts=np.outer([.03,3.82,3.82,.03],axial)+np.outer([-.73,-.73,.73,.73],direction)
    f=np.vstack((f,len(v)+np.array([[0,1,2],[0,2,3]])))
    v=np.vstack((v,np.c_[pts[:,0],np.full(4,14.225),pts[:,1]]))
    t=np.vstack((t,[[103,877],[121,877],[121,889],[103,889]]))
    n=np.vstack((n,np.tile([0,1,0],(4,1))))
    for mesh in a.doc['meshes']:
        for prim in mesh['primitives']:
            if prim['indices']==a.parts['lighting_console_knob']['indices']:
                prim['extras']['source_runs'][-1][1]=9
    a.put('lighting_console_knob',v,n,t,f)




def contact(a,rear):
    # All four heel lands are independent. Preserve studs, lip and
    # flange. Use the same world projection through BOTH original triangle
    # fans so the middle of the pan cannot leave a UV break in the polish.
    seat='Instructor' if rear else 'Pilot'
    key=('CockpitTub_'+('Rear' if rear else 'Front'),'E3_shell_Paint_PBR')
    v,n,t,f=a.unpack(key)
    pick=((abs(abs(v[:,0])-176)<32.1)&(abs(v[:,1]+849)<.01)&(abs(v[:,2]+508)<201.1))
    mask=pick[f].all(1)
    assert mask.sum()==16
    repack(a,key,v,n,t,f,~mask)
    ids,new_faces=np.unique(f[mask].ravel(),return_inverse=True)
    r,h,u=v[ids].copy(),n[ids],t[ids].copy()
    for side in (-1,1):
        k=2*rear+int(side>0)
        start=1120+k*230
        land=r[:,0]*side>0
        assert land[new_faces].reshape(-1,3).all(1).sum()==8
        u[land,0]=start+110+3*(176-r[land,0]*side)
        u[land,1]=1280+3*(508+r[land,2])
    key=seat+'_Panels'
    v,n,t,f=a.unpack(key)
    extra=('FS_36231_DARK_GULL_GRAY',len(v)+new_faces.reshape(-1,3))
    repack(a,key,np.vstack([v,r]),np.vstack([n,h]),np.vstack([t,u]),f,np.ones(len(f),bool),extra)

def boosts(a):
    # Dedicated sleeved ends for LEFT and RIGHT. Other switches keep
    # the existing thin transfer lever. Preserve pivots, stops and length.
    names=['fuel_boost_l_sw','fuel_boost_r_sw']
    v,n,t,f=a.unpack(names[0])
    y=v[:,1]
    for old,radius,raised in [(14.45,4.05,13.0),(16.09,3.99,15.24),(17.14,2.51,16.98)]:
        row=abs(y-old)<.01
        v[np.ix_(row,[0,2])]=g.unit(v[row][:,[0,2]])*radius
        v[row,1]=raised
    for row,tilt in [(y<0,-.16),(abs(y-13)<.01,-.05),(abs(y-15.24)<.01,.4),(abs(y-16.98)<.01,1.03)]:
        n[np.ix_(row,[0,2])]=g.unit(v[row][:,[0,2]])*np.cos(tilt)
        n[row,1]=np.sin(tilt)
    t[:,0]+=928
    t[:,1]=890+y*3.9+(t[:,1]-10)*.6
    for i,base,cap in [(29,(52,55,60),(163,168,172)),(28,(255,121,20),(255,77,209))]:
        sheet(a,i).paste(base,(1055,866,1092,949))
        sheet(a,i).paste(cap,(1055,949,1092,981))
    # These two no longer share the bat geometry with the transfer bank.
    for field,data in zip(('POSITION','NORMAL','TEXCOORD_0'),(v*.001,n,t/2048)):
        src=a.doc['accessors'][a.parts[names[0]]['attributes'][field]]
        buf=data.astype('<f4')
        acc=dict(src,bufferView=len(a.doc['bufferViews']))
        if 'min' in acc:
            acc.update(min=buf.min(0).tolist(),max=buf.max(0).tolist())
        a.doc['bufferViews'].append(dict(buffer=0,byteOffset=len(a.blob),byteLength=buf.nbytes,target=34962))
        a.blob+=buf.tobytes()
        for name in names:
            a.parts[name]['attributes'][field]=len(a.doc['accessors'])
        a.doc['accessors'].append(acc)


def recolor(a,i,fn):
    # Preserve all pixel indices and the original weave, pebbled leather
    # and rolled sheet normals. Adjust only the selected material colours.
    pic=sheet(a,i)
    pal=np.array(pic.getpalette()).reshape(-1,3)
    new=np.array([fn(*rgb) for rgb in pal])
    pic.putpalette(np.clip(new,0,255).astype('uint8').tobytes())


def fabrics(a):
    def seat(r,g,b):
        if 105<=r<=161 and 8<=g-r<=14 and 3<=r-b<=9:
            return r-21,g-23,b-25  # dyed webbing
        if 30<=r<=46 and g-r==3 and b-r==6:
            return r+4+(r-38)*.35,g+4+(g-41)*.35,b+4+(b-44)*.35
        if 31<=r<=40 and g-r==3 and b-r==9:
            return r+6,g+5,b+1
        return r,g,b
    recolor(a,11,seat)
    def response(ao,r,m):
        if m==0 and 177<=r<=203:
            r+=19
        if m==4 and 99<=r<=125:
            r+=22
        if m==23 and 141<=r<=174:
            r=159+2*(r-158)
        return ao,r,m
    recolor(a,10,response)

    def shell(r,g,b):
        if 85<=r<=97 and g-r==6 and b-r==11:
            return r*2-97,g*2-101,b*2-103
        if 24<=r<=32 and g-r==2 and b-r==5:
            return r-4,g-4,b-4
        return r,g,b
    recolor(a,23,shell)
    def trim(ao,r,m):
        if m==20 and 144<=r<=172:
            r=145+2*(r-158)
        if m==5 and 155<=r<=188:
            r-=22
        return ao,r,m
    recolor(a,22,trim)


def panel(a):
    from PIL import Image
    # FS 36231 is already on two dedicated chart islands. Vary sheen at
    # handling height and along the fitted cases. Keep unrelated samples intact.
    for i in (19,20):
        pic=sheet(a,i)
        for rear in (0,1):
            rect=(1124,12+800*rear,1281,788+800*rear)
            data=np.array(pic.crop(rect)).astype(int)
            j,k=np.indices(data.shape[:2])
            x=(j-388)/.94
            height=(k+1124-1319.746)/.473
            # Long passes of the spray gun with drier edges under the brow.
            # Coordinates here are local to each panel, not to the aircraft.
            band=(height+400)/34
            edge=(x+400)/65
            grain=(np.cos(.58*band+.41*edge+rear)+np.sin(.95*band-.53*edge))
            compound=np.rint(grain).astype(int)
            handling=np.exp(-((height+325)/45)**2)*np.maximum(.0,np.cos(.023*x+rear))
            if i==19:
                proximity=np.clip((255-data[:,:,0])/80,0,1)
                data[:,:,1]=149+5*compound+np.rint(14*proximity-16*handling).astype(int)
                data[:,:,0]=np.maximum(72,255-(255-data[:,:,0])*6//5)
            else:
                assert np.all(data==[91,97,102])
                data[:]=[84,92,99]
                data+=(compound+np.rint(4*handling).astype(int))[:,:,None]
            pic.paste(Image.fromarray(data.astype('uint8')),rect)


def refresh(a):
    b=a.encode()
    a.blob=b[28+int.from_bytes(b[12:16],'little'):]
    a.pending.clear()


def build(trial=False,history=None):
    a=approved()
    import catchwork
    catchwork.clean(a,sheet)
    for rear in (0,1):
        import machining
        machining.indicator(a,rear,trim,repack)
    finish_cells(a)
    markings(a)
    pointers(a)
    refresh(a)
    fabrics(a)
    import textiles,metalrelief
    textiles.cloth(a,sheet)
    metalrelief.painted(a,sheet)
    import tread
    tread.pans(a,sheet)
    for rear in (0,1):
        contact(a,rear)
    boosts(a)
    panel(a)
    refresh(a)
    import installed
    import detail
    import handles
    handles.camera(a,sheet)
    handles.fittings(a,sheet)
    detail.ribbons(a)
    detail.levers(a,sheet)
    detail.pedals(a,sheet)
    refresh(a)
    installed.apply(a,sheet,repack)
    catchwork.lightplates(a,sheet)
    refresh(a)
    import seatwork, forwardwork, consolework, footwell, rebalance, repairs, sillwork, sightwork
    import yoke, thumbwheel, rockerwork, pedalwork, cheekwork
    for section in (seatwork,forwardwork,consolework,footwell,repairs,sillwork,catchwork,sightwork,thumbwheel,rockerwork,pedalwork,cheekwork,yoke):
        before=rebalance.count(a)
        section.apply(a,sheet,repack)
        refresh(a)
        print(section.__name__,rebalance.count(a)-before,flush=True)
    if history:history(a,'before')
    rebalance.apply(a,repack)
    refresh(a)
    if history:history(a,'apply')
    prior=rebalance.inventory(a)
    import quadrants, structure, cord, restraints, fascia
    for section in (quadrants,structure,cord,restraints,fascia):
        before=rebalance.count(a)
        section.apply(a,sheet,repack)
        refresh(a)
        print(section.__name__,rebalance.count(a)-before,flush=True)
    if history:history(a,'before')
    rebalance.fit(a,repack,prior)
    if history:history(a,'fit')
    fascia.fix_corners(a)
    refresh(a)
    import patina, settling
    settling.apply(a,sheet,repack)
    refresh(a)
    patina.apply(a,sheet,repack)
    refresh(a)
    import acq_face
    acq_face.apply(a,sheet,repack)
    refresh(a)
    import loadpaths, turning, recoil, hoodtrim, acquisition, palm_roll, lampwork, metering
    for module in (loadpaths,turning,recoil,hoodtrim,acquisition,palm_roll,lampwork,metering):
        before=rebalance.count(a)
        module.apply(a,sheet,repack)
        refresh(a)
        print(module.__name__,rebalance.count(a)-before,flush=True)
    metalrelief.simplify(a,sheet)
    import grip_finish, backs
    grip_finish.apply(a,sheet,repack)
    refresh(a)
    import slide_fits, relief_backs, rotary_fits
    slide_fits.apply(a,sheet,repack)
    refresh(a)
    rotary_fits.apply(a,sheet,repack)
    refresh(a)
    import webbing_fit, land_stock, stay_hardware, plinth, arch_detail, drum_finish
    import rivets,switch_ears,optics_finish,panel_coat,pull_eye,rail_support,engine_start
    for module in (webbing_fit,land_stock,stay_hardware,plinth,arch_detail,drum_finish,
                   rivets,switch_ears,optics_finish,panel_coat,pull_eye,rail_support,engine_start):
        before=rebalance.count(a)
        module.apply(a,sheet,repack)
        refresh(a)
        print(module.__name__,rebalance.count(a)-before,flush=True)
    import rim_stock, wall_caps, pedal_ink
    import pressed_skins
    import link_coat
    import pillow_fit,hose_shoulder,lift_fillet
    import skirt_roll,selector_key
    import flare_channel
    import bolster
    import sight_land
    import iff_bank,turned_collar,foot_post,plate_lands
    import release_rim
    import gaiter_clamp
    import box_ends,liner_land
    import cross_strips,free_curves
    import gaiter_tape,drive_crown,rail_union,vinyl_face,card_relief,toe_metal,precision_rims
    import foot_lands,plate_ink_fit,pad_join,compass_sleeve,strut_shoes,trim_returns
    import grip_inners,outer_button,safety_lips,console_finish,casting_reserve
    import guide_courses,fingerwork,compass_bowl,sill_floor,seat_cradle,seat_tapes
    import pedal_finish,pivot_metals,hook_wings,seat_outlets,adjuster_roll,radar_dials
    for module in (rim_stock,wall_caps,pedal_ink,pressed_skins,link_coat,pillow_fit,hose_shoulder,lift_fillet,skirt_roll,selector_key,flare_channel,bolster,sight_land,iff_bank,turned_collar,foot_post,plate_lands,release_rim,gaiter_clamp,box_ends,liner_land,cross_strips,free_curves,gaiter_tape,drive_crown,rail_union,vinyl_face,card_relief,toe_metal,precision_rims,
                   foot_lands,plate_ink_fit,pad_join,compass_sleeve,strut_shoes,trim_returns,
                   grip_inners,outer_button,safety_lips,console_finish,casting_reserve,
                   guide_courses,fingerwork,compass_bowl,sill_floor,seat_cradle,seat_tapes,
                   pedal_finish,pivot_metals,hook_wings,seat_outlets,adjuster_roll,radar_dials):
        before=rebalance.count(a)
        module.apply(a,sheet,repack)
        refresh(a)
        print(module.__name__,rebalance.count(a)-before,flush=True)
    print('Assembled before trimming contact surfaces',rebalance.count(a),flush=True)
    backs.apply(a,repack)
    refresh(a)
    relief_backs.apply(a,sheet,repack)
    refresh(a)
    import wheel_backs
    wheel_backs.apply(a,sheet,repack)
    refresh(a)
    # The generator uses Python aliases for several needle and tuner records.
    # Freeze the actual glTF accessor graph before separating the exposed ends.
    # Reusing a nested Python dict here would also edit the opposite gauge.
    import layout
    charts=a.sheets
    a=layout.decode(a.encode())
    a.sheets=charts
    import ledge_fit, pnl_lights_fit, roller_fit, sill_fit, recoil_cost, relief_cost, radio_hood, well_edge, forward_saddle, rear_trim, foot_trim, turned_detail, static_interior, saddle_cost, mesh_rows
    for module in (ledge_fit, pnl_lights_fit, roller_fit, sill_fit, recoil_cost, relief_cost, radio_hood, well_edge, forward_saddle, rear_trim, foot_trim, turned_detail, static_interior, saddle_cost, mesh_rows):
        before=rebalance.count(a)
        module.apply(a,sheet,repack)
        refresh(a)
        print(module.__name__,rebalance.count(a)-before,flush=True)
    print('Fitted assembly',rebalance.count(a),flush=True)
    sheet(a,18)  # Lossless re-encoding only. No change to normal samples.
    import layout
    from compact import compact
    import rail_ends_p3
    raw=rail_ends_p3.finalize(compact(finish(a,trial)))
    layout.verify(approved(),raw,sheet)
    patina.tuning(layout.decode(raw),False)
    from check_pass3 import Export, sweeps
    # Final rail and access-skin edits change source runs after the assembly snapshot.
    motion=sweeps(Export(raw,read_art=False),layout.decode(raw).doc)
    assert not motion['conflicts'],motion['conflicts']
    return raw


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    raw=build('--trial' in sys.argv)
    print('Candidate',len(raw),sha256(raw).hexdigest())
    if '--reproduce' in sys.argv:
        assert raw==(OUT/'study.glb').read_bytes()
        print('Byte-identical study rebuild')
    else:
        (OUT/'study.glb' if '--study' in sys.argv or '--trial' in sys.argv else HERE/'f5f_2seat.glb').write_bytes(raw)
