# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D01, D03 and D04. Re-read BC top mips, sheet paths and final UV/position pairs."""
from register50 import *
from course51 import distance
from rootband49 import top_edge
from scipy.spatial.distance import pdist
from rear51 import shared,extent

def cut_tests(plane,duct=False):
    # Original straight runs from the frozen inspection and the swept
    # groove at the front, sampled in the direction normal to the path.
    tests={}
    for label,y,runs in [('intake',2047,[(168,300),(482,603),(811,922)]),
            ('over doors',1811,[(1250,1322),(1499,1610),(1980,2092),(2280,2380)]),
            ('aft step',2015,[(2290,2420),(2540,2670)])]:
        tests[label]=np.column_stack((np.concatenate([np.arange(a,b)+.5 for a,b in runs]),
                       np.full(sum(b-a for a,b in runs),float(y))))
    tests['crossing at service']=np.c_[np.arange(1698.,1843.),np.full(145,2125.)]
    u=np.arange(1096.,1169.)
    tests['rising step']=np.c_[u,2047.-57.*(u-1095.)/74.]
    tests['retained low joint']=np.c_[np.arange(2258.,2748.),np.full(490,2327.)]
    if duct:
        d=np.arange(6.487,7.198,.001)
        t=64.+930.*(d-6.)
        for name,z in (('inlet outer',[753.,698.,697.]),('inlet underside',[1038.,1020.,1020.])):
            v=2824.+(np.interp(d,[6.468,6.873,7.22],z)-462.832)*1.828
            tests[name]=np.c_[t,v]
    from scipy.ndimage import map_coordinates
    stats={}
    for name,q in tests.items():
        vals=map_coordinates(plane,[q[None,:,1]-0.5+np.arange(-5.5,6.,1)[:,None],
                                     np.broadcast_to(q[:,0]-.5,(12,len(q)))],order=1,output=float)
        med=np.median(vals,axis=1)
        stats[name]=dict(positions=len(q),profile=med.round(3).tolist(),swing=round(float(np.ptp(med)),3))
    return stats

def spans(im,uv):
    return np.array([np.ptp(im[int(v)-3:int(v)+4,int(u)-3:int(u)+4,:2],axis=(0,1)).max() for u,v in uv])

def body(s,h,sign,sheet,k,b0,b):
    develop=Develop(s,'Airframe',k)
    stock={r['part']:r for r in load(scratch/'stock'/(sheet+'.json'))}
    joints=stock['registered joints']['paths']
    assert not any(q['part'] in ('maintenance line','forward side right angle') for q in joints)
    wing=surface(s,'WingBox_'+h,[22,79])[0]
    result=dict(frames=[],bands=[],covers={},map_checks={})
    for layer,comp in [('Color',0),('ORM',1),('Normal',1)]:
        before=plane(b0,sheet,layer)
        after=plane(b,sheet,layer)
        # All texturing in front of the revised footprint must stay as before.
        rect=np.s_[:1312,:2816]
        peak=np.max(np.abs(before[rect].astype(float)-after[rect]))
        assert peak==0.,(sheet,layer,peak)
        a0,a1=[cut_tests(im[:,:,comp],h=='R') for im in (before,after)]
        tests={}
        for name in a0:
            if name in ('inlet underside','retained low joint'):
                assert a1[name]['swing']>.8*a0[name]['swing']
            else:assert a1[name]['swing']<=2. and a0[name]['swing']>5.
            tests[name]=dict(original=a0[name],revision=a1[name])
        print(layer,{name:(a0[name]['swing'],a1[name]['swing']) for name in a0})
        result['map_checks'][layer]=dict(paths=tests,peak_forebody_delta=float(peak))
    # The last decoded plane was the normal map. Verify that no fastener
    # is merely a dark printed spot. These samples include the removed lap.
    for row in stock['wing-root frames']['columns']:
        x=np.array(row['heads'])
        p=develop(x)
        pitch=np.linalg.norm(np.diff(p,axis=0),axis=1)
        swings=spans(after,x)
        assert (x[:,1]<2047).any() and (x[:,1]>2047).any()
        assert len(p)==row['requested'] and swings.min()>15 and pitch.max()<1.1*np.median(pitch)
        result['frames'].append(dict(u=row['u'],heads=len(p),pitch_mm=extent(pitch),
            max_pitch_ratio=float(pitch.max()/np.median(pitch)),normal_8bit=extent(swings)))
    for label in ['wing-root strip 1','wing-root strip 2','service lower border']:
        book=stock[label]
        u=np.array(book.get('heads',book.get('coordinates')))
        xyz=develop(u)
        use=xyz[:,2]<10512.
        root=top_edge(wing,xyz[use,2]/1000.)*1000.
        gap=xyz[use,1]-root
        delta=abs(gap-book['clearance_mm'])
        assert delta.max()<.03
        result['bands'].append(dict(name=label,count=len(gap),gap_mm=extent(gap),
               max_residual_mm=float(delta.max()),ends=xyz[[0,-1]].round(5).tolist()))
    for name in ('service threshold','bank header','auxiliary threshold','low aft lap',
            'engine inspection','oil service','upper nacelle access',
            'electrical access' if h=='L' else 'right lower check'):
        uv=np.asarray(stock[name]['heads'])
        xyz=develop(uv)
        result['covers'][name]=dict(count=len(xyz),station_mm=extent(xyz[:,2]),
                   height_mm=extent(xyz[:,1]),normal_8bit=extent(spans(after,uv)))
    for j,row in enumerate(stock['service upright courses']['columns']):
        uv=np.array(row['heads'])
        xyz=develop(uv)
        assert len(uv)==row['requested']
        result['covers']['upright '+str(j+1)]=dict(u=row['u'],stations_mm=extent(xyz[:,2]),
            count=len(uv),normal_8bit=extent(spans(after,uv)))
    assert min(e['normal_8bit'][0] for e in result['covers'].values())>15
    print(h,'pitch',max(r['max_pitch_ratio'] for r in result['frames']),
          'normal',min(r['normal_8bit'][0] for r in result['frames']),min(r['normal_8bit'][0] for r in result['covers'].values()),
          [(r['name'],r['gap_mm']) for r in result['bands']])
    return result

def trim(s,h,sign,b):
    x,uv=surface(s,'Canopy',[22])
    one=x[:,:,0].mean(1)*sign>0
    x=x[one]*1000;uv=uv[one]
    source=load(scratch/'sash-datum.json')
    q=shared(s,'Canopy',22)
    rear=q[(q[:,0]*sign>=-.001)&(q[:,2]>5850.)]
    inner=rear[(rear[:,2]<5980.)&(rear[:,1]>2078.)]
    inner=inner[inner[:,1].argsort()]
    outer=rear[(rear[:,2]>5952.)&((rear[:,1]<2075.)|(rear[:,2]>6000.))]
    outer=outer[outer[:,1].argsort()]
    im=plane(b,'Lower','Normal')
    points=lambda xy:project_uv(x,uv,np.array(xy))
    plate=points(source['hatch'])
    rec={}
    full=[]
    for item in source['courses']:
        label=item['part']
        xyz=points(item['uv'])
        full.extend(xyz)
        err=np.linalg.norm(xyz-np.array(item['xyz'])*[sign,1.,1.],axis=1)
        r=distance(xyz,inner if label=='glass' else outer)
        p=distance(xyz,plate)
        rec[label]=dict(count=len(xyz),projected_error_mm=extent(err),edge_mm=extent(r),
                access_mm=extent(p),nearest_mm=float(pdist(xyz).min()),normal_8bit=extent(spans(im,item['uv'])),
                station_mm=xyz[:,2].round(5).tolist())
        print(h,label,len(xyz),'edge',extent(r),'cover',extent(p),'error',extent(err),rec[label]['normal_8bit'])
    rec['minimum_pitch_mm']=float(pdist(np.asarray(full)).min())
    assert rec['minimum_pitch_mm']>12.
    for key,off in [('glass',13.4),('outer',15.6)]:
        assert abs(np.array(rec[key]['edge_mm'])-off).max()<.15
        assert rec[key]['access_mm'][0]>18.
        assert rec[key]['projected_error_mm'][1]<.5
        assert rec[key]['normal_8bit'][0]>30.
    assert min(np.diff(rec['glass']['station_mm']))>0 and rec['lid']['access_mm'][0]>9.
    rec['hatch_to_glass_mm']=extent(distance(plate,inner))
    rec['hatch_to_outer_mm']=extent(distance(plate,outer))
    return rec

def main():
    a=Read(parent/'Bound.glb');b=Read(bound)
    s=triangles(Read(runtime))
    results=dict(revision=digest(runtime),parent=digest(parent/'runtime'/runtime.name),bound=digest(bound))
    for h,sign,sheet,k in [('L',-1,'Port',9),('R',1,'Starboard',77)]:
        results[h]=dict(body=body(s,h,sign,sheet,k,a,b),trim=trim(s,h,sign,b))
    dump(scratch/'decoded-skin.json',results)
if __name__=='__main__':main()
