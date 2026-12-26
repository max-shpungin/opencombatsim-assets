# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Additional before/after measurements on the exported P-12e LOD0."""
from metric49 import *
from scan49 import pieces
from surface import Surface
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt

frozen=task/'_renders/l0r2/review-65940f9f5030-43f2772f36'
baseline=frozen/'runtime/f5e_exterior_lod0.glb'
first='65940f9f5030dfb1a8b8b3c326d4dbd4b39e007a787e2d6757722c8d6fc8b2d2'
def rounded(q):
    return np.round(q,5).tolist()

def article(g,control,a,b):
    assert g.nodes==control.nodes
    parts=[n for n,v in g.nodes.items() if v.get('extras',{}).get('ocs_part')]
    assert len(parts)==16
    assert len(g.nodes)==384 and 'PilotSocket_0' in g.nodes
    result={'source_nodes':len(Read().nodes),'including_carriers':len(g.nodes),'same_node_records':True,'interfaces':parts}
    def protected(s):
        pins=surface(s,'Fittings')[0]
        x={'radome':surface(s,'Airframe',[14])[0],'short_pitot':pins[pins[:,:,2].max(1)<.5901],
           'moving_glazing':surface(s,'Canopy',[21])[0]}
        for key in ['EjectionSeat_Front','Chute_Lid',*[q+'_'+h for h in 'LR' for q in (
            'WingBox','Stabilator','GunGasDeflector','LeadingEdgeFlap','TrailingEdgeFlap','Aileron')]]:
            x[key]=surface(s,key)[0]
        return x
    old,new=map(protected,(a,b))
    same={}
    for k,x in old.items():
        assert np.array_equal(x,new[k]),k
        same[k]={'triangles':len(x),'float64_position_sha256':hashlib.sha256(x.astype('<f8').tobytes()).hexdigest()}
    assert len(new['radome'])==1256 and len(new['short_pitot'])==302
    assert len(new['EjectionSeat_Front'])==2862
    result['identical_ordered_world_positions']=same
    result['unchanged_world_mesh_count']=sum(np.array_equal(surface(a,n)[0],surface(b,n)[0]) for n in a)
    result['part_count']=len(a)
    assert set(a)==set(b)
    return result

def moving(s):
    x=surface(s,'Canopy')[0]
    k=pieces(x)[0];p,f=uniquep(x[k])
    e=np.stack([f,f[:,[1,2,0]]],-1).reshape(-1,2)
    # Each edge has exactly one reverse. Detect crown gaps and duplicate
    # strips after material batching, across all split normal/UV vertices.
    pairs=set(map(tuple,e))
    assert len(pairs)==len(e) and pairs==set(map(tuple,e[:,::-1]))
    assert len(k)==2464
    # Distinguish the rigid clips inside this mesh from the fixed/moving
    # pairs in the separate collision sweep. Check sills through the
    # normal sweep and the four aft clips against both shell surfaces.
    covers=[Surface(surface(s,'Canopy',[mat])[0],(0,2),1) for mat in (22,21)]
    base=surface(s,'Canopy',[2])[0]
    clips=base[(base[:,:,2].min(1)>6.12)&(base[:,:,2].max(1)<6.25)&
               (base[:,:,1].min(1)>2.37)&(abs(base[:,:,0]).max(1)<.27)]
    # Visibility culling can disconnect the exposed flanks of each
    # retainer. Register all faces to the four known transverse stations.
    centres=np.array([-.252,-.206,.206,.252])
    index=np.argmin(abs(clips[:,:,0].mean(1)[:,None]-centres),axis=1)
    assert np.max(abs(clips[:,:,0]-centres[index,None]))<.0071
    clips=[clips[index==i] for i in range(len(centres))]
    assert len(clips)==4 and all(len(c)>0 and np.ptp(c[:,:,2])>.101 for c in clips)
    w=np.array([(a,b,24-a-b) for a in range(25) for b in range(25-a)])/24.
    q=(w@np.vstack(clips)).reshape(-1,3)
    gap=np.array([cover.sample(q[:,[0,2]])[:,1]-q[:,1] for cover in covers])*1000.
    assert np.isfinite(gap).all() and gap.min()>.45
    clear=dict(retainers=len(clips),samples_per_surface=len(q),outer_vertical_mm=float(gap[0].min()),
               pane_vertical_mm=float(gap[1].min()))
    return dict(internal_clearance=clear,connected_frame_triangles=len(k),welded_positions=len(p),unique_edges=len(pairs)//2,boundary_edges=0,
                all_moving_canopy_triangles=len(x),seal_triangles=[len(surface(s,'SillSeal_'+h)[0])for h in 'LR'])

def splitter(s,hand):
    def rake(part):
        q=surface(s,part+'_'+hand)[0]*1000.
        a=q.reshape(-1,3)
        b=q[:,[1,2,0]].reshape(-1,3)
        d=[]
        for h in np.linspace(1150.,1630.,49):
            use=(a[:,1]>=h)!=(b[:,1]>=h)
            t=(h-a[use,1])/(b[use,1]-a[use,1])
            pts=a[use]+(b[use]-a[use])*t[:,None]
            mask=(abs(pts[:,0])<520.)&(abs(pts[:,0])>490.)
            d.append(pts[mask,2].min())
        run=d[0]-d[-1]
        return dict(height_mm=[1150.,1630.],station_mm=rounded([d[0],d[-1]]),offset_mm=round(run,4),
                    degrees_from_vertical=round(float(np.rad2deg(np.arctan(run/480.))),4))
    return {name:rake(name) for name in ('Duct','Diverter')}

def joins(s,hand):
    result=[]
    for part in ('Duct','Diverter'):
        p,uv=surface(s,part+'_'+hand,[77])
        start,scale=(64.,930.) if part=='Duct' else (1525.,802.)
        for station in (6.468,6.873):
            u=start+(station-6)*scale
            a=uv[:,:,0].ravel();b=uv[:,[1,2,0],0].ravel()
            cross=(a>=u)!=(b>=u)
            x=p.reshape(-1,3)[cross];y=p[:,[1,2,0]].reshape(-1,3)[cross]
            v=(u-a[cross])/(b[cross]-a[cross])
            q=x+v[:,None]*(y-x)
            assert len(q)>0
            error=max(abs(q[:,2]-station))*1000
            assert error<.003,(part,station,error)
            result.append(dict(name=part,station_m=station,edge_samples=len(q),max_station_error_mm=round(float(error),6)))
    return result

def seats(s,hand):
    sign=-1 if hand=='L' else 1
    surf=surface(s,'Airframe',[9 if hand=='L' else 77])[0]
    skin=Surface(surf[(surf[:,:,2].min(1)<5.9)&(surf[:,:,2].max(1)>2.98)],(1,2),sign)
    n=12
    w=np.array([[i,j,n-i-j] for i in range(n+1)for j in range(n+1-i)])/n
    result=[]
    for key,label in ((92,'cam'),(93,'static'),(94,'vane')):
        x=surface(s,'Fittings',[key])[0]
        x=x[x[:,:,0].mean(1)*sign>0]
        if not len(x):continue
        for ii in pieces(x):
            z=x[ii];q=(w@z).reshape(-1,3)
            ref=skin.sample(q[:,1:])
            height=(q[:,0]-ref[:,0])*1000*sign
            assert np.isfinite(height).all() and min(height)>.34 and max(height)<4.8
            rec=dict(fitting=label,surface_points=len(q),station_mm=round(float(q[:,2].mean()*1000),2),
                     x_clearance_mm=rounded([min(height),max(height)]))
            if key==92 and rec['station_mm']<5000:
                from forebody import lap,cam_u,datum
                station=rec['station_mm']
                u=min(cam_u,key=lambda i:abs(datum(i)-station))
                foot=q[:,1].min()*1000.
                assert abs(datum(u)-station)<.01
                assert abs(foot-lap(u)-18.)<.002
                rec.update(cam_column=u,bottom_mm=round(float(foot),4),
                           gap_above_lap_mm=round(float(foot-lap(u)),4))
            if key==94:
                v=np.unique(z.reshape(-1,3),axis=0)[:,1:]*1000-[1539.7,3974.5]
                dist=np.linalg.norm(v,axis=1)
                assert sum(abs(dist-45.)<.001)==32 and sum(abs(dist-27.)<.001)==20
                rec.update(outer_vertices=32,radii_yz_mm=rounded([min(dist),max(dist)]))
            result.append(rec)
    assert len(result)==(6 if hand=='L' else 5)
    return result

def trace(s,hand):
    group=9 if hand=='L' else 77
    x,u=surface(s,'Airframe',[group])
    atlas='Port' if hand=='L' else 'Starboard'
    rows=load(scratch/'stock'/(atlas+'.json'))
    art={v['part']:v for v in rows}
    metric={}
    for label,diam,n in (('nacelle check point',129.,7),('pivot seat',164.,8)):
        row=art[label]
        def loc(field):
            q=project_uv(x,u,row[field])*1000.
            return (q-row['origin'])@np.asarray(row['axes']).T
        r={}
        for field,factor in [('perimeter',1.),('inset',.675),('heads',.842)]:
            v=loc(field)
            if field=='heads':assert len(v)==n
            r0=2*np.linalg.norm(v,axis=1)
            assert np.max(abs(r0-diam*factor))<.006
            r[field]=dict(samples=len(v),tangent_diameters_mm=rounded([min(r0),max(r0)]))
        r['centre_xyz_mm']=rounded(row['origin'])
        r['true_spatial_chords_mm']=rounded(np.percentile(np.linalg.norm(np.diff(
            (project_uv(x,u,row['perimeter'])*1000.).reshape(2,32,3),axis=0),axis=2),[0,100]))
        metric[label]=r
    for label in ('stabilator bearing access','lower keel inspection','hook attachment access'):
        row=art[label]
        t=project_uv(x,u,row['perimeter'])*1000.
        v=t[:,1] if label.startswith('stabilator') else abs(t[:,0])
        # The upper straight includes its two fillets' tangent points.
        top=row['datum_mm']+row['dimensions_mm'][1]*.5
        pick=abs(v-top)<.1
        assert pick.sum()>40
        err=abs(v[pick]-top).max()
        assert err<.003
        metric[label]=dict(projected_size_mm=rounded([np.ptp(t[:,2]),np.ptp(v)]),
                           straight_samples=int(sum(pick)),edge_deviation_mm=round(float(err),6),
                           screws=len(row['heads']))
    from forebody import gun,lap,chin,sill
    for label,fn in (('trough',gun),('lower lap',lap),('chin',chin),('sill',sill)):
        path=np.array(art[label]['perimeter'])
        q=project_uv(x,u,path)*1000.
        err=abs(q[:,1]-fn(path[:,0])).max()
        assert err<.015
        metric[label]=dict(start_yz_mm=rounded(q[0,1:]),end_yz_mm=rounded(q[-1,1:]),
                           guide_samples=len(path),max_height_error_mm=round(float(err),6))
    for row in rows:
        if not row['part'].endswith(' fasteners'):continue
        fn=gun if row['part'].startswith('gun') else chin
        q=project_uv(x,u,row['heads'])*1000.
        dist=q[:,1]-fn(q[:,2]*.56-290.)
        assert np.max(abs(dist-row['offset_mm']))<.007
        metric[row['part']+' '+str(row['offset_mm'])]=dict(count=len(q),elevation_offset_mm=rounded([min(dist),max(dist)]))
    return metric

def cuff(s,hand):
    from course49 import ends,plan
    row=next(r for r in load(scratch/'stock/Lower.json') if r['part']=='cuff join')
    x,uv=surface(s,'WingBox_'+hand,[78])
    p=plan(row['perimeter'])
    old=np.array([.84,7.335])
    limit=ends(plan(uv),old,p[1])[0]
    offset=np.linalg.norm(old-p[0])
    assert abs(limit+offset)<.0001
    first=plan(row['heads'][0])
    return dict(original_start_mm=rounded(1000*old),first_root_intersection_mm=rounded(1000*p[0]),
                original_shortfall_along_seam_mm=round(float(-1000*limit),4),
                end_miss_mm=round(float(1000*abs(limit+offset)),5),
                first_rivet_from_end_mm=round(float(np.linalg.norm(first-p[0])*1000),4),
                count=len(row['heads']),pitch_mm=round(float(row['pitch_mm']),4))

def clearances(g):
    # Re-rasterise the two repacked areas from the exported primitive
    # accessors. Reflectors use the hardware map on the lower page too.
    result={}
    for key in ('fairing','flap'):
        images=[Image.new('L',(4096,4096)) for _ in range(2)]
        pens=[ImageDraw.Draw(v) for v in images]
        for n,p,a,f in elements(g):
            page=p['material']
            if page not in ((1,) if key=='fairing' else (3,9)):continue
            regions=p.get('extras',{}).get('rigidRanges',[[list(g.nodes).index(n),page,len(f),0]])
            i=0
            for idx,k,size,owner in regions:
                name=g.d['nodes'][idx]['name']
                chosen=(name.startswith('MainWell_') and k==9) if key=='fairing' else (name=='TrailingEdgeFlap_R' and k==78)
                uv=a['TEXCOORD_0'][f[i:i+size]]*4096.
                for tri in uv:pens[int(chosen)].polygon(tri.ravel().tolist(),255)
                i+=size
            assert i==len(f)
        a,b=[np.asarray(img)>0 for img in images]
        assert b.sum()>20000
        gap=distance_transform_edt(~b)[a].min()
        assert gap>=42.,(key,gap)
        result[key]=dict(area_pixels=int(b.sum()),nearest_other_island_px=round(float(gap),3))
    return result

def measure():
    assert digest(baseline)==first and digest(task/'f5e_exterior_lod0.glb')==first
    h=Read(baseline);g=Read(runtime)
    a=triangles(h);b=triangles(g)
    report=dict(frozen=first,revised=digest(runtime),aircraft=article(g,h,a,b),frame=moving(b))
    for hand in 'LR':
        report[hand]=dict(old_splitter=splitter(a,hand),new_splitter=splitter(b,hand),
            inlet_lines=joins(b,hand),hardware=seats(b,hand),artwork=trace(b,hand),lower_wing=cuff(b,hand))
    report['islands']=clearances(g)
    dump(scratch/'corrections.json',report)
    print('Measured on export',report['revised'],report['islands'])
if __name__=='__main__':measure()
