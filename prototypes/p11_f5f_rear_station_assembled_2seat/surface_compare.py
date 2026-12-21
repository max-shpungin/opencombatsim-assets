"""Audit paired display-space evidence, cameras and imported mesh responses.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Display RGB and Y' describe the recorded 8-bit outputs only. Tone curves,
indirect light and atmospheric models differ. No real light meter, motion
stability or human legibility conclusion follows from these statistics.
"""
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

from instrument_audit import Export
from surface_signal import project,read_frame,shape


HERE=Path(__file__).resolve().parent


def luma(values):
    return values@[.2126,.7152,.0722]


def summarize(values):
    assert len(values)
    y=luma(values)
    q=np.percentile(y,[2,10,50,90,98])
    return dict(pixels=len(values),median_rgb=np.median(values,0).tolist(),
                luma_p02_p10_p50_p90_p98=q.tolist(),upper_contrast=float(q[-1]-q[2]),
                full_white=int((values.min(1)>=254).sum()),black=int((values.max(1)==0).sum()))


def exposure_samples(images,web,engine):
    """Independent stock and transient G-buffer agreement selects neutral paint.

    Sample every third pixel away from image edges. Exclude saturated
    colours, hard edges and changed base materials before reading lit RGB.
    The groups below span dark, grey, approximately 18% and light albedos.
    """
    old,base=images
    y,x=np.mgrid[3:797:3,3:1197:3]
    here=base[y,x].astype('i2')
    valid=(np.ptp(here,axis=2)<=16)&(np.abs(here-old[y,x]).max(2)<=3)
    for dx,dy in ((1,0),(0,1)):
        for step in (-3,-1,1,3):
            valid&=np.abs(here-base[y+dy*step,x+dx*step]).max(2)<=8
    mean=here.mean(2)
    t=np.arange(256)/255.
    linear=np.where(t<=.04045,t/12.92,((t+.055)/1.055)**2.4)
    result={}
    groups={'dark':(14,43),'grey':(78,103),'middle':(105,132),'white':(183,245)}
    for name,(lo,hi) in groups.items():
        keep=valid&(mean>=lo)&(mean<=hi)
        if keep.sum()<60:
            continue
        row=result[name]=dict(points=int(keep.sum()))
        for kind,image in [('web',web),('ue',engine)]:
            rgb=image[y[keep],x[keep]]
            row[kind]=dict(linear_p10_p50_p90=np.percentile(luma(linear[rgb]),[10,50,90]).tolist(),
                           near_white=int(np.sum(rgb.min(1)>=250)),black=int(np.sum(rgb.max(1)==0)))
    return result


def transfer_check(folder,meta,read):
    """Compare native display bytes to linear half-float tonemapper samples.

    LDR antialiasing differs at edges. Record all errors and separately
    test flat patches using a 3×3 neighbourhood. Never rewrite a capture.
    """
    proof=meta['transfer']
    result={k:v for k,v in proof.items() if k not in ('linear','repeat')}
    assert 'SCS_FINAL_COLOR_LDR' in proof['source'] and 'RTF_RGBA8:' in proof['target']
    assert 'AEM_MANUAL' in proof['method']
    assert abs(proof['gamma']-2.2)<1e-5 and abs(proof['bias']-1.)<1e-5 and abs(proof['toe']-.15)<1e-5
    assert len(proof['repeat'])==11 and proof['repeat'].keys()==proof['linear'].keys()
    samples=result['samples']={}
    all_flat=[]
    for key,window in proof['linear'].items():
        digest=sha256((folder/'repeat'/(key+'.png')).read_bytes()).hexdigest()
        assert digest==proof['repeat'][key]==meta['views'][key]['sha256']
        frame=read(key,'ue')
        x,y,w,h=(window[name] for name in ('x','y','width','height'))
        assert (w,h)==(28,9)
        source=np.array(window['rgb']).reshape(h,w,3)
        assert np.isfinite(source).all() and source.min()>=0
        encoded=np.where(source<=.0031308,12.92*source,1.055*source**(1/2.4)-.055)
        delta=np.abs(255*encoded-frame[y:y+h,x:x+w])
        nearby=np.lib.stride_tricks.sliding_window_view(frame[y-1:y+h+1,x-1:x+w+1],(3,3),axis=(0,1))
        flat=np.ptp(nearby,axis=(3,4)).max(2)<=5
        all_flat.append(delta[flat])
        samples[key]=dict(pixels=w*h,flat=int(flat.sum()),mean=float(delta.mean()),maximum=float(delta.max()),
                          mean_flat=float(delta[flat].mean()) if flat.any() else None)
    error=np.concatenate(all_flat)
    result.update(flat_pixels=len(error),mean_flat=float(error.mean()),
                  p99_flat=float(np.percentile(error,99)),max_flat=float(error.max()))
    assert len(error)>1000 and result['mean_flat']<.8 and result['p99_flat']<2.5,result
    return result


def normalized_range(web,master):
    """Actual normalized renderbuffers on the same device and viewport."""
    folder=web/'normalized'
    report=json.loads((folder/'summary.json').read_bytes())
    for key in ('renderer','packet'):
        assert report[key]==master[key]
    comparisons={}
    for key,row in report['views'].items():
        first=master['views'][key]
        a,b=first['stats']['auxiliary'],row['stats']['auxiliary']
        assert a['linearHDR'] and not b['linearHDR']
        assert row['camera']==first['camera'] and row['signals']==first['signals']
        hdr=read_frame(web/(key+'.png'),first['sha256'],True)
        ldr=read_frame(folder/(key+'.png'),row['sha256'],True)
        change=abs(ldr.astype('i2')-hdr)
        per_pixel=change.max(2)
        comparisons[key]=dict(mean_code=float(change.mean()),peak=int(change.max()),
            quantiles=np.percentile(per_pixel,[50,90,95,99,99.9,99.99]).tolist(),
            changed_over_8=int((per_pixel>8).sum()),targets=b['targetBytes'],samples=b['samples'])
    assert len(comparisons)==23
    return comparisons


def check_pose(job,row):
    v=np.array(job['camera']['view']).reshape(4,4).T
    p=np.array(job['camera']['projection']).reshape(4,4).T
    origin=-v[:3,:3].T@v[:3,3]
    direction=-v[2,:3]
    def ue(values):
        x,y,z=values
        return np.array([-z,x,y])
    position_mm=10.*np.linalg.norm(ue(origin)*100.-row['eye_cm'])
    angle=np.linalg.norm(ue(direction)-row['forward'])
    fov=math.degrees(2*math.atan(1./p[1,1]))
    near_mm=1000.*p[2,3]/(p[2,2]-1.)
    assert position_mm<.005 and angle<.00001,(position_mm,angle)
    assert abs(near_mm-10*row['near_cm'])<.0001
    assert abs(fov-row['vertical_deg'])<.00005
    return dict(observer_error_mm=float(position_mm),axis_error=float(angle),
                vertical_deg=fov,near_mm=float(near_mm))


def lens_windows(model,addresses):
    """Independent native front plate, objective, prism and label masks."""
    out={}
    for key,start,end in [('aperture',-606.,-571.),('prism',-593.76,-593.74),('objective',-652.73,-652.71)]:
        # At oblique angles the real oblique annulus hides part of the
        # prism. A single address for both would count the occluder itself.
        name='F-2 mechanical inscriptions' if key=='aperture' else 'KB-26A optical cell'
        part,=[p for p in model.parts if p.node=='Pilot_Panels' and p.material==name]
        tri=part.xyz[part.faces]
        dose=addresses[part.node,part.material]
        x,y,z=tri.transpose((2,0,1))
        take=((abs(x)<13.68)&(abs(y+37.55)<13.68)&(z>=start)&(z<=end)).all(axis=1)
        if key=='aperture':
            take &= np.ptp(z,axis=1)>.1
        faces=part.faces[take]
        if key=='aperture':
            assert len(faces)==40,len(faces)
        else:
            assert len(faces)==18 and len(part.faces)==36
            centre=[0.,-37.55 if key=='objective' else -41.90]
            radius=10.83 if key=='objective' else 3.77
            contour=part.xyz[np.unique(faces)]
            assert abs(np.linalg.norm(contour[:,:2]-centre,axis=1)-radius).max()<.001
            assert np.ptp(contour[:,2])<.001
        ids,indices=np.unique(faces,return_inverse=True)
        out[key]=dose,part.xyz[ids],indices.reshape(-1,3)
    return out


def sample_windows(windows,keys,views,read,mask):
    result={}
    for key in keys:
        group={}
        components=mask(key)
        for name,(index,points,faces) in windows.items():
            panel=views[key]['input']['key']
            if (panel=='camera_forward')!=(name=='objective'):
                continue
            screen=project(views[key]['camera'],points)
            if screen.min()<1 or not (screen<[1199,799]).all():
                group[name]=dict(cropped=True)
                continue
            x,y,inside=shape(screen,faces)
            exact=(components[y,x]==[8*(index%32),8*(index//32),255]).all(2)
            acceptable=inside.all(2)&exact
            entry=dict(visible=int(acceptable.sum()),raster=int(inside.all(2).sum()))
            if entry['visible']:
                u,v=x[acceptable],y[acceptable]
                for renderer in ['web','ue']:
                    entry[renderer]=summarize(read(key,renderer)[v,u])
            group[name]=entry
        result[key]=group
    return result


def filter_probe(images,box):
    """Registered G-buffer strips. Compare detail and mean independently."""
    x,y,w,h,slope=box
    rows=np.arange(h)[:,None]
    cols=np.arange(w)[None,:]+np.floor(slope*rows).astype(int)
    def measure(image):
        code=luma(image[rows+y,cols+x])
        step=np.abs(np.diff(code,axis=1))
        return np.array([code.mean(),step.mean(),np.percentile(step,95)])
    stock,physical=map(measure,images)
    assert stock.min()>1.,(box,stock)
    ratio=physical/stock
    # Hold the grazing-angle text, webbing and a frontal instrument
    # close to the actual import. Missing detail and aliasing can move
    # the two contrast measures in opposite directions.
    assert np.all(abs(ratio-1.)<.07),(box,stock,physical,ratio)
    return dict(region=box,metrics=['mean','mean_abs_dx','p95_abs_dx'],
                stock=stock.tolist(),physical=physical.tolist(),ratio=ratio.tolist())


def import_samples(ue,meta,read):
    channels=meta['channels']
    assert set(channels)=={'stock','physical'}
    sampling=meta['sampling']
    assert {t['channel'] for t in sampling['samplers']}=={'Chart','Response','Detail'}
    assert all('SSM_WRAP_WORLD_GROUP_SETTINGS' in t['source'] and 'TMVM_NONE' in t['mode']
               for t in sampling['samplers'])
    console=[896,692,96,42,.59]
    strap=[1044,497,39,49,.61]
    boxes={'pilot':console,'wso':console,'pilot_flight':[354,97,111,37,0],
           'seat_load':strap,'aft_seat_load':strap}
    regions={}
    stats={}
    calibration={}
    matched={'pilot','wso','groove','pilot_flight','seat_load','aft_seat_load','power',
             'fore_knees','aft_knees','fore_port_lightplate','aft_stbd_lightplate','mag_card','camera_head'}
    for key in channels['stock']['base']:
        images=[]
        for stage in ('stock','physical'):
            sha=channels[stage]['base'][key]
            images.append(read_frame(ue/(stage+'_base_'+key+'.png'),sha,False))
        a,b=images
        if key in matched:
            calibration[key]=exposure_samples(images,read(key,'web'),read(key,'ue'))
        if key in boxes:
            regions[key]=filter_probe(images,boxes[key])
        change=np.abs(a.astype('i2')-b)
        stats[key]=dict(mean=change.mean((0,1)).tolist(),peak=int(change.max()),
                        changed=int((change.max(2)>0).sum()))
    groove={}
    for stage,data in channels.items():
        values=np.array([data['groove'][str(y)] for y in (410,425)])
        assert values.shape==(2,168,3)
        groove[stage]=values.mean(1).tolist()
        assert np.max(abs(np.linalg.norm(values,axis=-1)-1))<.05
    assert np.max(abs(np.array(groove['stock'])-groove['physical']))<.02
    assert set(regions)==set(boxes)
    assert set(calibration)==matched
    return dict(imported_base=stats,groove_normals=groove,sampling=sampling,detail=regions,
                transfer=transfer_check(ue,meta,read),calibration=calibration)


def gear_tests(driver,views,address,read,mask):
    """Three in-frame instructor domes and independent warning-wheel drives."""
    domes={}
    wheels={}
    def matrix(name,state):
        return np.array(state['moved'].get(name,driver['datum'][name])).reshape(4,4).T
    def pixels(part,ids):
        code=address[part['node'],part['material']]
        return (ids==[8*(code%32),8*(code//32),255]).all(2)
    lenses={p['control']:p for p in driver['coatings'] if p.get('lit')}
    for suffix in ('','_test','_dim','_press_n','_press_l','_press_r'):
        name='rear_pushlights'+suffix
        shot=driver['views'][name]
        assert shot['signature']==driver['views']['aft_pushlights'+suffix]['signature']
        state=driver['states'][shot['signature']]
        ids=mask(name)
        rgb={kind:read(name,kind) for kind in ('web','ue')}
        for tag in ('n','l','r'):
            control='rear_gear_down_lamp_'+tag
            lamp=lenses[control]
            node=lamp['node']
            y,x=np.where(pixels(lamp,ids))
            assert len(x)>10000 and min(x.min(),y.min(),1199-x.max(),799-y.max())>3,(name,control)
            travel=1000*(driver['datum'][node][14]-matrix(node,state)[2,3])
            pressed=suffix=='_press_'+tag
            assert abs(travel-2.2*int(pressed))<.001,(name,node,travel)
            measured=dict(displacement_mm=float(travel),area=len(x),box=[int(v) for v in (x.min(),y.min(),x.max(),y.max())])
            for kind,frame in rgb.items():
                measured[kind]=np.median(frame[y,x],axis=0).tolist()
            domes.setdefault(name,{})[tag]=measured
    for tag in ('n','l','r'):
        for kind in ('web','ue'):
            green=lambda suffix:domes['rear_pushlights'+suffix][tag][kind][1]
            assert green('')+12<green('_dim')<green('_test')-12
            for pressed in ('n','l','r'):
                delta=green('_press_'+pressed)-green('')
                assert delta>40 if pressed==tag else abs(delta)<3,(tag,kind,pressed,delta)
    for seat,prefix in enumerate(('wheel','aft_wheel')):
        lamp=lenses[('rear_' if seat else '')+'gear_warning_lamp']
        guide,=[row for row in driver['coatings'] if row['role']==-13 and row['station']==seat]
        assert guide['material']=='Amber acrylic' and not guide['lit']
        state=driver['states'][driver['views'][prefix]['signature']]
        pos=matrix(lamp['node'],state)
        relative=np.linalg.inv(matrix(guide['node'],state))@pos
        assert np.linalg.norm(1000*relative[:3,3]-[0,-17.56,45.74543])<.001
        visible=pixels(lamp,mask(prefix))
        assert visible.sum()>10000
        for kind in ('web','ue'):
            assert np.array_equal(read(prefix,kind),read(prefix+'_opposite',kind))
            for a,z in (('','_alone'),('_night','_night_alone'),('_glint','_glint_alone'),
                        ('_face_off','_face_on'),('_oblique_off','_oblique_on')):
                name=prefix+z
                assert views[name]['camera']==views[prefix+a]['camera']
                before=read(prefix+a,kind)
                after=read(name,kind)
                delta=after[:,:,0].astype('i2')-before[:,:,0]
                y,x=np.where(delta>8)
                assert len(x)>10000
                shot=dict(red_pixels=len(x),peak=int(after[y,x,0].max()),saturated=int((after[y,x,0]==255).sum()))
                if z=='_night_alone':
                    r,g,b=after[visible].mean(0)
                    assert r>2.5*max(g,b) and not shot['saturated'],(name,kind,r,g,b,shot)
                    shot.update(ruby_rgb=[r,g,b],red_p05_p95=np.percentile(after[visible,0],[5,95]).tolist())
                if z=='_alone':
                    shot.update(outside_ruby=int((~visible[y,x]).sum()))
                    assert shot['outside_ruby']>1000
                if z=='_oblique_on':
                    cap=1000*(pos[:3,3]+pos[:3,0]*.00751)
                    u,v=np.rint(project(views[name]['camera'],cap[None,:])[0]).astype(int)
                    shot['axle_change']=int(abs(delta[v-5:v+6,u-5:u+6]).max())
                    assert shot['axle_change']==0,(kind,name,shot)
                wheels.setdefault(name,{})[kind]=shot
    return dict(instructor=domes,wheels=wheels)


def indicators(driver,views,address,read,mask):
    """Six independent, unlettered jewels in the actual sockets."""
    samples={}
    for part in driver['coatings']:
        role=part['role']
        if role not in (-14,-15,-16):
            continue
        key='wso' if part['station'] else 'pilot'
        name=key+'_round_'+{-14:'iff',-15:'tacan',-16:'fcr'}[role]+'_'
        control=part['control']
        row=samples[control]=dict(name=name)
        code=address[part['node'],part['material']]
        returned=mask(name+'off')
        y,x=np.where((returned==[8*(code%32),8*(code//32),255]).all(2))
        assert len(x)>3000 and min(x.min(),y.min(),1199-x.max(),799-y.max())>3,(control,len(x))
        # Estimate the foreshortened outline independently of the shader.
        # For a uniform ellipse, variance along either axis is radius²/4.
        xy=np.stack([x-x.mean(),y-y.mean()],axis=1)
        scaled=xy@np.linalg.inv(xy.T@xy/len(x))
        radius2=.25*np.sum(xy*scaled,axis=1)
        core=radius2<.25**2
        rim=(radius2>.82**2)&(radius2<.90**2)
        assert min(core.sum(),rim.sum())>100
        row.update(visible=len(x),core=int(core.sum()),rim=int(rim.sum()))
        channel=np.argmax(part['on'])
        for suffix,duty in [('off',0.),('dim',.2),('on',1.)]:
            shot=name+suffix
            assert views[shot]['camera']==views[name+'off']['camera']
            assert views[shot]['mask']==views[name+'off']['mask']
            state=driver['states'][driver['views'][shot]['signature']]
            assert state['duty'][control]==duty
            for kind in ('web','ue'):
                rgb=read(shot,kind)[y,x]
                a=rgb[:,channel]
                centre=np.median(rgb[core],axis=0)
                outer=np.median(rgb[rim],axis=0)
                contrast=float(centre[channel]-outer[channel])
                row.setdefault(kind,{})[suffix]=dict(median=float(np.median(a)),peak=int(rgb.max()),
                    centre=centre.tolist(),outer=outer.tolist(),contrast=contrast)
                if duty:
                    assert contrast>30 and rgb.max()<255 and np.argmax(centre)==channel,(control,kind,row)
        for kind in ('web','ue'):
            off,dim,on=[row[kind][suffix]['median'] for suffix in ('off','dim','on')]
            assert off+12<dim<on-12,(control,kind,row)
    assert set(samples)=={'iff_reply_lamp','iff_test_lamp','fcr_lamp','rear_fcr_lamp',
                          'tacan_test_lamp','rear_tacan_test_lamp'}
    return samples


def divider(views,address,read,mask):
    """Look for a step at z=555 mm inside an uninterrupted metal face."""
    report={}
    for part in ('balance','wall','inner'):
        canopy=part=='balance'
        node='PilotCanopy_Balance' if canopy else 'CockpitTub_Rear'
        # The closed balance arm now uses the single-sided variant of the
        # same painted casting. Require an unambiguous primitive at each site.
        index,=(i for (name,material),i in address.items() if name==node
                and material.removesuffix(' | Shell')=='F5E | Gull gray - castings and trim')
        code=[8*(index%32),8*(index//32),255]
        for side in ('l','r'):
            for light in ('noon','overcast','glint','night'):
                key=f'{part}_{side}_{light}'
                job=views[key]
                x,y,z=1000*np.array(job['input']['options']['target'])
                assert abs(z-555)<1e-5
                span=2.9 if canopy else 48.
                a,b=project(job['camera'],np.array([[x,y-span,z],[x,y+span,z]]))
                rows=np.arange(math.ceil(min(a[1],b[1])),math.floor(max(a[1],b[1])))
                rows=rows[(rows>=0)&(rows<800)]
                line=a[0]+(rows+.5-a[1])*(b[0]-a[0])/(b[1]-a[1])
                cols=np.floor(line[:,None]+[-8,-5,-2,2,5,8]).astype(int)
                assert cols.min()>=0 and cols.max()<1200
                # Reject occluded or silhouette samples with the opaque
                # primitive pass. Reuse the mask at the paired UE pose.
                keep=(mask(key)[rows[:,None],cols]==code).all((1,2))
                assert keep.sum()>=(50 if canopy else 300),(key,keep.sum())
                row=report[key]=dict(samples=int(keep.sum()))
                for kind in ('web','ue'):
                    stripe=read(key,kind)[rows[keep,None],cols[keep]]
                    gradient=np.diff(luma(stripe),axis=1)
                    delta=np.abs(gradient)
                    p50,p95=np.percentile(delta[:,2],[50,95])
                    flank=np.median(delta[:,[0,1,3,4]])
                    # Dark UE readbacks carry a high-frequency dither.
                    # Also check for a coherent step in either direction.
                    signed=float(gradient[:,2].mean())
                    row[kind]=dict(median=float(p50),p95=float(p95),flank=float(flank),mean_step=signed)
                    assert abs(signed)<3.,(key,kind,row)
                    if kind=='web':
                        assert p50<2 and p95<4,(key,row)
    print('Across divider, worst WebGL median',max(r['web']['median'] for r in report.values()))
    return report


def cable_contrast(views,read):
    """Measure a projected steel run and sleeve against both adjacent strips."""
    report={}
    for seat,station in enumerate(('pilot','rear')):
        shift=np.array([0.,130.,1430.])*seat
        upper=np.array([-272.,-564.,-735.])+shift
        lower=np.array([-272.,-837.,-816.])+shift
        axis=(lower-upper)/np.linalg.norm(lower-upper)
        for suffix in ('','_pressed','_glint'):
            key=station+'_footwell'+suffix
            camera=views[key]['camera']
            a,b=project(camera,np.array([upper,lower]))
            normal=np.array([b[1]-a[1],a[0]-b[0]])/np.linalg.norm(b-a)
            view=np.array(camera['view']).reshape(4,4).T
            focal=400*camera['projection'][5]
            frames={k:read(key,k) for k in ('web','ue')}
            sections=report[key]={}
            for label,start,stop,radius in [('upper',35,109,1.65),('sleeve',130,167,5.1),('lower',192,241,1.65)]:
                points=upper+np.arange(start,stop,2)[:,None]*axis
                center=project(camera,points)
                size=focal*radius/(-points@view[2,:3]-1000*view[2,3])
                assert size.min()>1.
                span=size[:,None]*np.linspace(-.75,.75,7)
                offset=size[:,None]+[2.,4.,6.]
                sample=center[:,None,:]+np.hstack([span,-offset,offset])[:,:,None]*normal
                x,y=np.rint(sample).astype(int).transpose(2,0,1)
                assert x.min()>=0 and y.min()>=0 and x.max()<1200 and y.max()<800
                section=sections[label]={}
                for kind,image in frames.items():
                    code=luma(image[y,x])
                    delta=code[:,:7].mean(1)-code[:,7:].mean(1)
                    section[kind]=dict(samples=len(delta),median_abs=float(np.median(abs(delta))),
                                       signed=np.percentile(delta,[5,50,95]).tolist())
                    # Display-space regression margin for these six fixed
                    # shots. Each section must be brighter than its surround.
                    assert np.median(delta)>8.,(key,label,kind,section[kind])
            print('Cable',key,[round(sections[k]['web']['median_abs'],2) for k in sections])
    return report


def airspeed_index(model,driver,views,read):
    """The black index joins two light sections across the open Mach sector."""
    report={}
    for prefix,station in (('','pilot'),('Rear_','rear')):
        name=prefix+'Needle_Airspeed_0'
        # Three paint regions on a single verified outward shell.
        pieces={p.material.removesuffix(' | Shell'):p for p in model.parts if p.node==name}
        assert len(pieces)==3 and all(p.material.endswith(' | Shell') for p in pieces.values())
        index=pieces['FS_37038_INSIGNIA_FLAT_BLACK']
        link=np.unique(index.xyz[index.faces].reshape(-1,3),axis=0)
        assert link.shape==(8,3) and index.opaque
        datum=model.transforms[name]
        radius=np.linalg.norm(link-1000*datum[:3,3],axis=1)
        inner,outer=np.split(link[np.argsort(radius)],2)
        for ring,label in ((inner,'MOLDED_PHENOLIC_IVORY'),(outer,'FS_37875_INSIGNIA_WHITE')):
            part=pieces[label]
            vertices=part.xyz[part.faces].reshape(-1,3)
            assert all((vertices==point).all(1).any() for point in ring),(name,label)
        # Measure the actual box edges from either corner of the inner cap.
        length=np.linalg.norm(outer.mean(0)-inner.mean(0))
        depth,width=np.sort(np.linalg.norm(inner-inner[0],axis=1))[1:3]
        assert .38<width<.39 and .28<depth<.30 and 11.<length<11.1
        local=(index.xyz*.001-datum[:3,3])@datum[:3,:3]
        records=report[name]=dict(width_mm=float(width),depth_mm=float(depth),
                                  length_mm=float(length),views={})
        for tail in ('','_turn','_night','_cloud','_glint'):
            key=station+'_flight'+tail
            state=driver['states'][driver['views'][key]['signature']]
            world=np.array(state['moved'].get(name,datum.T.ravel())).reshape(4,4).T
            xyz=(local@world[:3,:3].T+world[:3,3])*1000
            screen=project(views[key]['camera'],xyz)
            grid_x,grid_y,hit=shape(screen,index.faces)
            core=hit.all(2)
            x,y=grid_x[core],grid_y[core]
            assert len(x)>50
            # The minor covariance axis is perpendicular to the bridge.
            _,axes=np.linalg.eigh(np.cov(np.c_[x,y],rowvar=False))
            dx,dy=np.rint(3*axes[:,0]).astype(int)
            assert x.min()>=3 and x.max()<1197 and y.min()>=3 and y.max()<797
            view=records['views'][key]=dict(samples=len(x),step=[int(dx),int(dy)])
            for engine in ('web','ue'):
                frame=read(key,engine)
                shade=luma(frame[y,x])
                flank=.5*(luma(frame[y+dy,x+dx])+luma(frame[y-dy,x-dx]))
                gap=float(np.median(flank-shade))
                view[engine]=dict(median=float(np.median(shade)),median_difference=gap)
                # A light stroke would erase the dark mark on the scale.
                assert gap>0,(name,key,engine,gap)
    return report


def shadow_contact(read):
    """Night underbrow cuts at the two existing 1200 × 800 flight cameras.

    Track the 50% crossing of each local light / shadow pair. Remove a
    straight or smoothly curved edge, leaving the periodic stepping.
    Use the nearest 10% and 90% crossings on either side for edge width.
    """
    def assess(lines,dark,lit,degree,limits):
        a,b=dark
        c,d=lit
        low=np.median(lines[a:b],axis=0)
        high=np.median(lines[c:d],axis=0)
        step=high-low
        assert np.min(step)>0 and np.percentile(step,5)>8
        level=(lines-low)/step
        edges=[]
        widths=[]
        for scan in level.T:
            def crossings(threshold):
                cuts=np.flatnonzero((scan[1:]>=threshold)&(scan[:-1]<threshold))
                return cuts+(threshold-scan[cuts])/(scan[cuts+1]-scan[cuts])
            middle=crossings(.5)
            mid=middle[(middle>=b-1)&(middle<c)][0]
            begin=crossings(.1)
            end=crossings(.9)
            edges.append(mid)
            widths.append(end[end>mid][0]-begin[begin<mid][-1])
        cols=np.arange(len(edges))
        residual=edges-np.polyval(np.polyfit(cols,edges,degree),cols)
        result=dict(lines=len(edges),contrast=float(np.median(step)),
                    width=float(np.median(widths)),peak_to_peak=float(np.ptp(residual)),
                    rms=float(np.std(residual)),max_step=float(abs(np.diff(edges)).max()))
        for field,limit in zip(('peak_to_peak','rms','max_step','width'),limits):
            assert result[field]<limit,(field,result)
        return result

    # The trim rim changed from 37.5 to 26.5 mm. The old strip at x=890
    # now sees lit panel throughout. Measure both clean arcs of the new
    # shadow on the same camera, clear of the diagonal screw at (848,120).
    # All 144 profiles use the original trim limits and native sampling.
    trim=luma(read('pilot_flight_night','web'))
    fire=luma(read('rear_flight_night','web')[116:162,719:936])
    limits=(5,1.2,2,13)
    result=dict(trim=assess(trim[32:96,850:905].T,(4,9),(34,43),4,limits),
                trim_lower=assess(trim[120:163,742:822],(9,13),(35,40),4,limits),
                fire=assess(fire,(5,11),(31,38),1,(2,.5,1,13)))
    # Bound the actual native means on the same shadow and exposed enamel.
    trim=luma(read('pilot_flight_night','ue'))
    fire=luma(read('rear_flight_night','ue')[:,718:934])
    for key,shadow,lit in (('trim',trim[32:96,854:859],trim[32:96,884:893]),
                           ('trim_lower',trim[129:133,742:822],trim[155:160,742:822]),
                           ('fire',fire[118:132],fire[147:154])):
        result[key].update(ue_shadow=float(shadow.mean()),ue_lit=float(lit.mean()))
        assert 0<shadow.mean()<.63*lit.mean(),(key,result[key])
    return result


def conductor_fit():
    """Integrate the correlated GGX direct lobe with constant unit Fresnel."""
    # Uniform midpoint cells in squared cosine of the view angle,
    # the GGX normal distribution's cumulative probability and azimuth.
    nv=np.sqrt((np.arange(32)+.5)/32)[:,None,None]
    q=(np.arange(96)+.5)[None,:,None]/96
    cos_phi=np.cos((np.arange(96)+.5)*np.pi/96)
    samples=[]
    for rough in np.linspace(.08,1.,32):
        a2=rough**4
        nh=1/np.sqrt(1+a2*q/(1-q))
        vh=nv*nh+np.sqrt((1-nv*nv)*(1-nh*nh))*cos_phi
        nl=np.maximum(0.,2*vh*nh-nv)
        g=.5/(nl*np.sqrt(a2+nv*nv*(1-a2))+nv*np.sqrt(a2+nl*nl*(1-a2)))
        # Importance density D(h) N.H cancels D. The reflected solid
        # angle introduces a 4 V.H Jacobian relative to the halfway vector.
        exact=float(np.mean(nl*g*4*vh/nh))
        estimate=float(1-rough**3/(1+.69*a2))
        assert abs(exact-estimate)<.005,(rough,exact,estimate)
        samples.append(dict(roughness=float(rough),quadrature=exact,fit=estimate))
    return samples


def compare(root=HERE,web=None,ue=None):
    scratch=root/'_renders'/'p5bench'
    web=web or scratch/'surfaces'
    ue=ue or scratch/'ue'
    views=json.loads((web/'summary.json').read_bytes())
    driver=json.loads((web/'driver.json').read_bytes())
    meta=json.loads((ue/'physical.json').read_bytes())
    model=Export((root/'f5f_2seat.glb').read_bytes(),read_art=False)
    assert driver['model']==model.hash==meta['sha256']
    assert sha256((web/'driver.json').read_bytes()).hexdigest()==meta['input_sha256']
    assert set(meta['views'])==set(driver['views'])
    address={tuple(v):int(k) for k,v in views['addresses'].items()}
    report=dict(model=model.hash,input_sha256=meta['input_sha256'],normalized=normalized_range(web,views))
    cameras=report['cameras']={}
    measurements=report['fixtures']={}
    for key,item in meta['views'].items():
        assert item['signature']==driver['views'][key]['signature']
        assert item['geometry']['nodes']==len({p.node for p in model.parts})
        assert item['geometry']['max_origin_uu']<.001
        assert item['geometry']['max_axis_delta']<.00002
        if key in views['views']:
            cameras[key]=check_pose(views['views'][key],item['camera'])
        assert sha256((ue/(key+'.png')).read_bytes()).hexdigest()==item['sha256']
    def read(key,renderer):
        local=renderer=='web'
        folder=web if local else ue
        descriptor=views if local else meta
        return read_frame(folder/(key+'.png'),descriptor['views'][key]['sha256'],local)
    def mask(key):
        return read_frame(web/(key+'_opaque.png'),views['views'][key]['mask'],True)
    report.update(import_samples(ue,meta,read))
    report['gear']=gear_tests(driver,views['views'],address,read,mask)
    report['indicators']=indicators(driver,views['views'],address,read,mask)
    report['divider']=divider(views['views'],address,read,mask)
    report['cable']=cable_contrast(views['views'],read)
    report['metal_fit']=conductor_fit()
    report['shadow_contact']=shadow_contact(read)
    report['airspeed_index']=airspeed_index(model,driver,views['views'],read)
    for key in cameras:
        if not (key.startswith(('pilot_','wso_')) and '_pool_' in key or
                key.startswith(('pilot_','wso_')) and '_lens_' in key or
                key.endswith(('_dark','_night','_flood','_dim','_reticle','_brow_l1','_brow_r1')) or
                key in ('pilot','wso','hero','fore_knees','aft_knees','pilot_flight','rear_flight','camera_head')):
            continue
        measurements[key]={}
        for renderer in ('web','ue'):
            frame=read(key,renderer)
            # Fixed stride for global luminance statistics only.
            measurements[key][renderer]=summarize(frame[1::4,1::4].reshape(-1,3))
    outcome={}
    for seat in ('pilot','wso'):
        for view in ('pool','lens'):
            for renderer in ('web','ue'):
                prefix=seat+'_'+view+'_'
                keys=[k for k in cameras if k.startswith(prefix)]
                off=read(prefix+'off',renderer).astype('i2')
                bright=read(prefix+'wide',renderer).astype('i2')
                for k in keys:
                    current=read(k,renderer).astype('i2')
                    delta=current-off
                    changed=delta.max(2)>4
                    energy=np.maximum(delta,0).sum((0,1))
                    full_scale=int(((current>=255)&(delta>2)).any(2).sum())
                    outcome[renderer+'_'+k]=dict(increase=energy.tolist(),changed=int(changed.sum()),
                        full_scale=full_scale,
                        peak=int(delta.max()),wide_difference=int(abs(current-bright).sum()))
                    assert not full_scale,(renderer,k,full_scale)
                def sample(name):
                    return outcome[renderer+'_'+prefix+name]
                for mode in ['red','rose','spot','wide','low','press']:
                    r,g,b=sample(mode)['increase']
                    assert sample(mode)['changed']>1000
                    if mode in ('red','rose'):
                        assert r>3*max(g,b)
                    else:
                        assert min(g,b)>.47*r
                assert 0<sum(sample('low')['increase'])<sum(sample('wide')['increase'])
                assert sample('press')['wide_difference']==0
                if view=='pool':
                    assert sample('wide')['changed']>sample('spot')['changed']
                    assert sample('rose')['changed']>sample('red')['changed']
                    assert sample('red_down')['changed']>1000
                    assert sample('white_down')['changed']>sample('white_up')['changed']
    report['utility']=outcome
    plate=lens_windows(model,address)
    keys=[k for k in cameras if k.startswith(('camera_head','camera_top','camera_forward','camera_prism'))]
    report['camera']=sample_windows(plate,keys,views['views'],read,mask)
    # Compare actual pixel intensities as well as the numerical entrance
    # pupil command from the viewer. A larger opening admits a larger view
    # into the dark interior. Use the complete first-return clear footprint.
    pupil=report['entrance_pupil']={}
    for side,which in [('forward','objective'),('prism','prism')]:
        for light in ('noon','glint'):
            seq=[f'camera_{side}_axial_{i}_{light}' for i in range(4)]
            a=[report['camera'][k][which] for k in seq]
            assert all(row['visible']>=.98*row['raster'] for row in a)
            for kind in ('web','ue'):
                frames=[read(k,kind) for k in seq]
                first=mask(seq[0])
                index=plate[which][0]
                visible=(first==[8*(index%32),8*(index//32),255]).all(2)
                assert visible.sum()>10000
                y=np.stack([luma(f[visible]) for f in frames])
                name=f'{side}_{light}_{kind}'
                pupil[name]=dict(mean_y=y.mean(1).tolist(),pixels=len(y[0]),
                                 changed=np.sum(abs(np.diff(y,axis=0))>.5,axis=1).tolist())
                assert min(pupil[name]['changed'])>3000,(name,pupil[name])
                assert np.all(np.diff(y.mean(1))>0),(name,pupil[name])
                print('Camera',name,pupil[name])
    (web/'paired.json').write_text(json.dumps(report,indent=1)+'\n','utf8')
    print(len(cameras),'paired cameras plus',len(meta['views'])-len(cameras),'mirror views')
    print('Maximum position difference',max(r['observer_error_mm'] for r in cameras.values()),'mm')
    for key in ('camera_head','camera_head_night','camera_forward'):
        print(key,report['camera'][key])
    return report


if __name__=='__main__':
    compare()
