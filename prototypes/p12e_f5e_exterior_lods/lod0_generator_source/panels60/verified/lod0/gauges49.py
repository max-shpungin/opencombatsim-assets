# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Cross sections through the delivered part geometry in the accepted axes.
Report intersections, visible seal material, tire weights and datum distances.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ray49 import *
def world(a,n):
    p,d,f=a.geo[n]
    return apply(p,a.rest[a.driver[n]])[np.asarray(f)]+[0,0,7.3405]
def section(p,d,axis=2):
    q=p.reshape(-1,3);b=np.roll(p,-1,axis=1).reshape(-1,3)
    mask=(q[:,axis]>=d)!=(b[:,axis]>=d)
    q=q[mask];b=b[mask]
    return np.unique(np.round(q+(b-q)*((d-q[:,axis])/(b[:,axis]-q[:,axis]))[:,None],7),axis=0)
def seal(a):
    # Material identity, not just contact. Include the edges of the
    # original five millimetre gap and both sides under the curved crown.
    names=['Glazing','Canopy','Airframe','SillSeal_L','SillSeal_R','PressureBay']
    hit=frame(a,0,only=names)
    rows=[];openings=[]
    for mm in [5120.15,5121.,5122.5,5124.,5124.85]:
        for z in np.linspace(2060,2376,81):
            for sign in [-1,1]:
                eyes=[sign*1.,z*.001,mm*.001-7.3405]
                vals=list(hit(eyes,[-sign,0,0],back=True,limit=20,skip=(),distance=1.))
                opaque=[(n,m) for n,i,m,p,c,r in vals if m not in (21,24,63) and c<0]
                if not opaque:openings.append([mm,z,sign])
                rows.append([mm,round(z,3),sign,opaque[0] if opaque else None])
    measured=[q for q in rows if q[0]==5121. and q[1] in (2060.,2139.,2218.,2297.,2376.)]
    t=world(a,'Canopy')
    at=t[(a.mat['Canopy']==7)&(t[:,:,2].mean(1)<5.2)]
    print('bow',len(rows),len(openings),openings[:4],measured[:1])
    return dict(strip_rays=len(rows),unblocked=openings,examples=measured,opaque_leading_mm=float(1000*at[:,:,2].min()))
def fittings(a,s):
    sign=-1 if s=='L' else 1
    def get(n):return world(a,n+'_'+s)*[sign,1.,1.]
    wing=get('WingBox');flap=get('LeadingEdgeFlap');ail=get('Aileron')
    tips=get('Station_Tip')
    def edge(p,d,most):
        x=section(p,d)
        return most(x[:,0]) if len(x) else None
    marks={}
    for d,n,p,r in [(9.55,'leading_tip',flap,tips),(9.616,'beside_adapter',flap,tips),
                    (10.20,'trailing_tip',ail,tips)]:
        x=edge(p,d,max);y=edge(r,d,min)
        marks[n]=dict(station=d,x_mm=round(x*1000,3),outboard_mm=round(y*1000,3),gap_mm=round((y-x)*1000,3))
    for d in [8.26,8.33]:
        v=section(wing,d)
        core=section(wing[wing[:,:,0].max(1)<1.44],d)
        root=core[core[:,0]>1.33]
        if len(root):
            marks['inboard_'+str(d)]=round((edge(flap,d,min)-root[:,0].max())*1000,3)
            over=v[(v[:,0]<1.449)&(v[:,0]>1.33)]
            marks['return_overlap_'+str(d)]=round((over[:,0].max()-edge(flap,d,min))*1000,3)
    splitter=get('Diverter');intake=get('Duct')
    gr=[]
    for d in [6.30,6.468,6.873,7.10,7.16,7.19]:
        l=section(splitter,d);r=section(intake,d)
        gr.append(dict(station=d,splitter_top_mm=round(l[:,1].max()*1000,3),duct_top_mm=round(r[:,1].max()*1000,3),
                     delta_mm=round((r[:,1].max()-l[:,1].max())*1000,3)))
    marks['crest']=gr
    marks['same_station_at_1200_mm']=round(1000*section(wing,1.2,0)[:,2].min(),4)
    marks['leading_edge_at_1104_916_mm']=round(1000*section(wing,1.104916,0)[:,2].min(),4)
    print('fit',s,[v.get('gap_mm') if isinstance(v,dict) else v for k,v in marks.items() if k!='crest'],[v['delta_mm'] for v in gr])
    return marks
def tires(a):
    rows={}
    for n in ('Carcass_Main_L','Carcass_Main_R','Carcass_Nose'):
        p,d,f=a.geo[n]
        ground=float((apply(p,a.rest[a.driver[n]]))[:,1].min())
        load=-p[:,1].min()
        free=np.linalg.norm((p+d)[:,1:3],axis=1).max()
        weights=[[t,a.keyframe(t,0,[n])[n,'weights'][0]] for t in (0.,15.,29.,39.,74.,75.,118.)]
        rows[n]=dict(loaded_mm=round(1000*load,3),airborne_mm=round(1000*free,3),
                     ground_mm=round(1000*ground,3),weights=weights)
        print(n,rows[n])
    return rows
def run(a):
    d=dict(sha256=a.sha,canopy=seal(a),clearances={k:fittings(a,k) for k in 'LR'},tires=tires(a))
    dest=scratch/'checks'/a.sha[:12]
    dest.mkdir(exist_ok=True,parents=True)
    dump(dest/'gauges.json',d)
if __name__=='__main__':
    for master in (True,False):run(Ship(master))



