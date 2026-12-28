# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Restore axial and radial seating on the tandem instrument and console controls.

Local glTF millimetres throughout. Read contact surfaces directly from the
approved Pass 2 geometry. Keep the reduced outer castings, engraved strokes,
rotating crowns, controls and actuator frames on the current assembly.
"""
import numpy as np

STEEL='CADMIUM_CHROMATE_STEEL'
BLACK='SATIN_BLACK_PHENOLIC'
RIM='Blue black anodized edges'
DIALS=('adi_pitch_trim_knob','airspeed_index_knob','altimeter_baro_knob',
       'clock_aux_knob','clock_set_knob','hsi_crs_knob','hsi_hdg_knob','stby_adi_cage_knob')
CHANNELS=('uhf_channel_knob','tacan_channel_tens')+tuple(f'uhf_tuning_{i}_knob' for i in range(1,6))


def read(a,key):
    v,n,t,f=a.unpack(key)
    runs=a.parts[key]['extras']['source_runs']
    assert len(set(x for x,_ in runs))==len(runs)
    groups=np.split(f,np.cumsum([length for _,length in runs])[:-1])
    return np.column_stack((v,n,t)),dict(zip((x for x,_ in runs),groups))


class Stock:
    def __init__(self,a,source,model,name):
        self.name=name
        self.key=(name,'F2_Finishes')
        self.model=model
        self.rows,self.f=read(a,self.key)
        self.old,self.base=read(source,self.key)
        self.size=len(self.rows)
        self.pool=np.vstack((self.rows,self.old))
        self.keep={mat:np.ones(len(f),bool) for mat,f in self.f.items()}
        self.extra={mat:[] for mat in self.f}

    def frame(self,cid):
        # Use the actual control axis in the exported parent frame.
        m=self.model
        name=next(n['name'] for n in m.nodes if n.get('extras',{}).get('ocs_control_id')==cid)
        anchor=m.transforms[name]
        frame=m.transforms[self.name]
        rot=frame[:3,:3].T@anchor[:3,:3]
        centre=1000*(anchor[:3,3]-frame[:3,3])@frame[:3,:3]
        return centre,rot

    def local(self,cid):
        centre,rot=self.frame(cid)
        return tuple((rows[:,:3]-centre)@rot for rows in (self.rows,self.old))

    def replace(self,material,regions,count,part=None):
        faces=self.f[material]
        drop=regions[0][faces].all(1)
        src=self.base[material]
        body=src[regions[1][src].all(1)]
        assert len(body)==count and 0<drop.sum()<=count,(self.name,material,len(body),drop.sum(),count)
        keep=self.keep[material]
        assert keep[drop].all()
        keep[drop]=False
        if part is None:
            self.extra[material].append(body+self.size)
        else:
            self.extra[material].append(part[1]+len(self.pool))
            self.pool=np.vstack((self.pool,part[0]))

    def join(self,material,regions,num):
        # Split just the incident edge where a reduced shoulder meets the
        # missing knots of the original journal. An approved edge supplies
        # both original corners, including split normals and UVs.
        def rim(rows,f,region):
            edges={}
            for idx in np.flatnonzero(region[f].sum(1)==2):
                face=np.roll(f[idx],-np.argmin(region[f[idx]]))
                a,b=map(tuple,rows[face[1:],:3])
                assert a not in edges
                edges[a]=(b,idx,face)
            return edges
        short=rim(self.rows,self.f[material],regions[0])
        full=rim(self.old,self.base[material],regions[1])
        assert len(full)==num and set(short)<=set(full),(self.name,len(short),len(full),num)
        assert set(short)=={q[0] for q in short.values()}
        for p,(end,idx,face) in short.items():
            if full[p][0]==end:
                continue
            assert self.keep[material][idx]
            self.keep[material][idx]=False
            for _ in range(num):
                p,_,src=full[p]
                corner=self.rows[face[0]].copy()
                if material!='F-2 hardware':
                    # All faces on this contact share one constant tile.
                    # ARC skirt rims use a separate lower graphite swatch.
                    corner[6:]=self.old[src[0],6:]
                self.extra[material].append(np.array([[len(self.pool),self.size+src[1],self.size+src[2]]]))
                self.pool=np.vstack((self.pool,corner))
                if p==end:
                    break
            else:
                raise ValueError('Open bearing edge '+self.name)

    def install(self,a,repack):
        parts=[]
        cost=0
        for run in a.parts[self.key]['extras']['source_runs']:
            mat=run[0]
            add=self.extra[mat]
            f=self.f[mat][self.keep[mat]]
            if add:
                fresh=np.vstack(add)
                tri=self.pool[fresh]
                n=np.cross(tri[:,1,:3]-tri[:,0,:3],tri[:,2,:3]-tri[:,0,:3])
                z=np.linalg.norm(n,axis=1)
                assert z.min()>.001
                cosine=(n[:,None]*tri[:,:,3:6]).sum(2)/z[:,None]
                assert cosine.min()>.025,(self.name,mat,cosine.min())
                uv=tri[:,:,6:].astype('float16').astype(float)
                assert np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).min()>.02,(self.name,mat)
                f=np.vstack((f,fresh))
            cost+=len(f)-run[1]
            run[1]=len(f)
            parts.append(f)
        f=np.vstack(parts)
        repack(a,self.key,self.pool[:,:3],self.pool[:,3:6],self.pool[:,6:],f,np.ones(len(f),bool))
        return cost

def ferrule(center,r):
    # Preserve the approved full-depth bearing and its inscribed radius.
    # The non-pulling knobs cover the small ten-flat seat. A slightly
    # broader outer land keeps the edge outside .88 R on all its flats.
    count=10
    a=(np.arange(count)+.5)*2*np.pi/count
    radial=np.c_[np.cos(a),np.sin(a),np.zeros(count)]
    rim=max(r-.42,.932*r)
    bore=r*.868*np.cos(np.pi/16)/np.cos(np.pi/count)
    assert rim*np.cos(np.pi/count)>.88*r and rim-bore>.14
    rings=[center+radial*rad+[0.,0.,z] for rad,z in
           ((r,-1.65),(rim,-.1),(bore,-.1),(bore,-1.59))]
    slope=radial+[0.,0.,(r-rim)/1.55]
    planes=[slope/np.linalg.norm(slope,axis=1)[:,None],
            np.tile([0.,0.,1.],(count,1)),-radial]
    i=np.arange(count)
    j=(i+1)%count
    faces=np.vstack([np.c_[i,j,i+count],np.c_[j,j+count,i+count]])
    uv=[1970.,10.]+np.c_[np.tile(3*(i%2),2),np.repeat([0.,9.],count)]
    points=[np.column_stack((np.vstack(rings[k:k+2]),np.vstack([axis,axis]),uv))
            for k,axis in enumerate(planes)]
    return np.vstack(points),np.vstack([faces+2*count*k for k in range(3)])


def instruments(part,prefix):
    for name in DIALS:
        q=part.local(prefix+name)
        r=[np.linalg.norm(v[:,:2],axis=1) for v in q]
        ring=[(d<6.01)&(d>4.1)&(v[:,2]>-1.66)&(v[:,2]<-.09) for d,v in zip(r,q)]
        if name=='stby_adi_cage_knob':
            # The 2.4 mm pull exposes the shoulder and the central pin.
            part.replace(RIM,ring,96)
            pin=[(abs(d-2.8014)<.001)&(abs(v[:,2]-1.13)<1.59) for d,v in zip(r,q)]
            part.replace(STEEL,pin,34)
        else:
            radius=4.83 if 'clock_' in name else 5.95
            ctr=part.rows[0,:3]-q[0][0]
            part.replace(RIM,ring,72,ferrule(ctr,radius))
    if prefix:
        # The entire stepped video plate seats the trim shaft. The two
        # long cap triangles must both lie in the control's zero plane.
        patch=[]
        for v,rows in zip(part.local('rear_video_trim'),(part.rows,part.old)):
            x,y,z=v.T
            patch.append((x>=-27.51)&(x<=119.51)&(y>=-22.01)&(y<=16.01)&
                         (z>=-.92)&(z<=.01)&(abs(rows[:,6]-1071)<3))
        part.replace(BLACK,patch,38)


def select(part,cid,radius,low,high):
    return [(abs(np.hypot(v[:,0],v[:,2])-radius)<.001)&(v[:,1]>=low-.001)&(v[:,1]<=high+.001)
            for v in part.local(cid)]



def lathe(part,cid,profile,tile,root=None,cap=False):
    """Matched courses in the console spindle's local Y frame.

    A fixed shaft has a short exposed length but a complete press-fit
    below. If it shares a seam with the casting, reuse every registered
    foot point at the existing position. Only the covered tip contracts.
    """
    from turning import band
    center,axes=part.frame(cid)
    rings=[]
    for count,r,y,_ in profile:
        a=2*np.pi*np.arange(count)/count
        d=np.c_[np.cos(a),np.zeros(count),-np.sin(a)]
        p=(r*d+[0,y,0])@axes.T+center
        if not rings and root is not None:
            src=part.old[root,:3]
            matches=np.linalg.norm(p[:,None]-src[None],axis=2)
            assert matches.min(1).max()<.001,(cid,matches.min(1))
            p=src[matches.argmin(1)]
        rings.append((p,d))
    rows=[]
    faces=[]
    origin=0
    for i,((a,u),(b,w)) in enumerate(zip(rings,rings[1:])):
        angle=np.deg2rad(profile[i][3])
        normal=(np.cos(angle)*np.vstack([u,w])+[0,np.sin(angle),0])@axes.T
        uv=tile+np.c_[3*(np.r_[np.arange(len(a)),np.arange(len(b))]%2),
                            np.repeat([0,9],[len(a),len(b)])]
        rows.append(np.column_stack((np.vstack([a,b]),normal,uv)))
        faces.append(band(len(a),len(b))+origin)
        origin+=len(a)+len(b)
    if cap:
        j=np.arange(len(b))
        uv=tile+np.c_[3*(j%2),9*(j==0)]
        rows.append(np.column_stack((b,np.tile(axes[:,1],(len(b),1)),uv)))
        j=j[1:-1]
        faces.append(origin+np.c_[j*0,j,j+1])
    return np.vstack(rows),np.vstack(faces)


def console(part,prefix):
    for name in CHANNELS:
        # Short, fixed posts. Preserve the R6 rolled collars and the
        # taller ARC flutes. The only shared edge is at the spindle foot.
        cid=prefix+name
        contact=select(part,cid,2.14,.04,1.29)
        journal=lathe(part,cid,[(10,2.14,.04,0),(8,2.14,1.29,0)],
                      [142,10],root=contact[1],cap=False)
        part.replace(STEEL,contact,28,journal)
        part.join('Graphite',contact,10)
    for name,lo,hi in [('intercom_volume_knob',-.1,4.48),('tacan_channel_units',-2.49,4.93)]+(
            [] if prefix else [('iff_selector_1',-.1,3.83),('iff_selector_3',-.1,3.83)]):
        cid=prefix+name
        contact=select(part,cid,2.64,lo,hi)
        journal=lathe(part,cid,[(12,2.64,lo,0),(8,2.64,hi,0)],[142,10],cap=name!='tacan_channel_units')
        part.replace(STEEL,contact,34,journal)
    # Restore the static return around the TACAN band post as well. The
    # old shortened chords could bite through the post on the underside.
    cid=prefix+'tacan_channel_units'
    guide=select(part,cid,2.84,-2.35,.04)
    part.replace('Graphite',guide,24)
    part.join('Graphite',guide,12)

    # Both annular contact paths retain the original diameter, tilt,
    # depth and wall thickness. Twenty regular flats keep the button
    # clear throughout travel, including just below the mouth.
    cid=prefix+'emer_all_jett_btn'
    R=16.54 if prefix else 14.54
    cup=[]
    for v in part.local(cid):
        r=np.hypot(v[:,0],v[:,2])
        cup.append((r<R+1.32)&(r>R-.01)&(v[:,1]>-2.81)&(v[:,1]<1.33))
    slope=np.degrees(np.arctan(.64/4.12))
    sleeve=lathe(part,cid,[(24,R+1.31,-2.8,slope),(20,R+.67,1.32,90),
                           (20,R,1.32,180),(28,R,-2.7,0)],[1070,10])
    part.replace(BLACK,cup,164,sleeve)
    if not prefix:
        cup=select(part,'select_jett_btn',4.17,-2.50,.67)
        black='FS_37038_INSIGNIA_FLAT_BLACK'
        part.replace(black,cup,32)
        part.join(black,cup,16)


def restore(a,source,model,repack):
    charges={}
    controls={node['extras']['ocs_control_id']:node['name']
              for node in model.nodes if 'ocs_control_id' in node.get('extras',{})}
    for prefix,name in (('','Pilot'),('rear_','Instructor')):
        part=Stock(a,source,model,name+'_Fittings')
        instruments(part,prefix)
        charges[part.name]=part.install(a,repack)
        part=Stock(a,source,model,name+'_Panels')
        console(part,prefix)
        charges[part.name]=part.install(a,repack)
    # These four independent bores share two copies of the intercom
    # streams. The assembler checks their compacted bytes agree.
    for cid in ('iff_selector_1','iff_selector_3','intercom_volume_knob','rear_intercom_volume_knob'):
        part=Stock(a,source,model,controls[cid])
        contact=select(part,cid,2.94,0.,2.13)
        part.replace('F-2 hardware',contact,20)
        part.join('F-2 hardware',contact,20)
        charges[cid]=part.install(a,repack)
    print('Rotary seats',charges,'total',sum(charges.values()),flush=True)


def apply(a,sheet,repack):
    from check_pass3 import Export
    from finish import approved
    assert not a.pending
    restore(a,approved(),Export(a.encode(),read_art=False),repack)


def verify(model):
    """Use the existing full rotor, selector and press checks with signed analytic motion."""
    import travel5  # Register the original P-11 audit modules in Blender.
    from rotary_checks import verify_rotary
    result=verify_rotary(model)
    assert len(result)==64  # 35 adjusters, 20 selectors, six pull commands and three buttons.
    return result
