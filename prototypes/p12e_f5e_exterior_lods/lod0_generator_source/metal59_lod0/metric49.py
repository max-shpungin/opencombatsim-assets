# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Project procedural artwork and plan cuts through actual exported faces."""
from verify49 import *
from scan49 import get
def triangles(o):
    store={}
    mat=globals_at(o)
    for n,p,a,f in elements(o):
        part=p.get('extras',{}).get('rigidRanges')
        if not part:
            i=list(o.nodes).index(n)
            part=[[i,p['material'],len(f),i]]
        at=0
        for ix,k,count,owner in part:
            label=o.d['nodes'][ix]['name']
            pos=a['POSITION'][f[at:at+count]]@mat[n][:3,:3].T+mat[n][:3,3]+[0.,0.,origin]
            uv=a.get('TEXCOORD_0')
            uv=uv[f[at:at+count]]*4096 if uv is not None else np.zeros((*pos.shape[:2],2))
            store.setdefault(label,[]).append((k,pos,uv));at+=count
    return store
def surface(o,n,ms=None):
    t=[(p,u)for k,p,u in o[n] if ms is None or k in ms]
    return tuple(np.vstack(x).astype('d') for x in zip(*t))
def project_uv(x,uv,pts):
    mask=np.abs(np.linalg.det(uv[:,1:]-uv[:,:1]))>1.e-8
    uv=uv[mask];x=x[mask]
    inv=np.linalg.inv(uv[:,1:]-uv[:,:1])
    def find(q):
        a=np.einsum('ij,ijk->ik',q-uv[:,0],inv)
        weights=np.column_stack([1.-a.sum(1),a])
        sel=weights.min(1).argmax()
        assert weights[sel].min()>-.0001,(q,weights[sel])
        return weights[sel]@x[sel]
    return np.array([find(q) for q in pts])
def cuts(x,values,axis,goal):
    p=x.reshape(-1,3);q=x[:,[1,2,0]].reshape(-1,3)
    edge=[]
    for d in values:
        i=(p[:,axis]>=d)!=(q[:,axis]>=d)
        v=p[i]+(q[i]-p[i])*((d-p[i,axis])/(q[i,axis]-p[i,axis]))[:,None]
        edge.append(v[:,goal].min())
    return np.array(edge)
def measures(o,out):
    s=triangles(o)
    v10='Shell_fixed' not in o.mesh
    count={n:sum(len(p) for k,p,u in a)for n,a in s.items()}
    for side,name,k,j in [('L','Port',9,-1),('R','Starboard',77,1)]:
        x,u=surface(s,'Airframe',[k])
        art={i['part']:i for i in load(scratch/f'stock/{name}.json')}
        results={}
        for label,a,b in [('paired_access_screw',1134.,494.),('paired_right_screw',1226.,520.),('service',1001.,793.)]:
            if label=='service' and j<0:continue
            t=np.arange(64)*math.tau/64
            r=35. if label=='service' else 4.3
            aspect=1.46;skew=0.
            if not v10 and label!='service':
                record=next(v for v in load(scratch/f'stock/{name}.json')if v.get('uv')==[a,b])
                r=record['r'];aspect=record['aspect'];skew=record['shear']
            pts=([a,b]+r*np.column_stack([np.cos(t),aspect*np.sin(t)-skew*np.cos(t)]))
            if not v10 and label=='service':pts=art['right servicing point']['perimeter']
            p=project_uv(x,u,pts)*1000
            chord=np.linalg.norm(p[:32]-p[32:],axis=1)
            results[label]=dict(axes=chord[[0,16]].round(4).tolist(),range_mm=np.round([min(chord),max(chord)],4).tolist())
            if not v10:assert max(chord)/min(chord)<1.06,(label,results[label])
        if not v10:
            for label in ['pivot seat','stabilator bearing access']:
                p=project_uv(x,u,art[label]['perimeter'])*1000
                results[label]=[round(float(f(p[:,2])),3)for f in [min,max]]
        edge=surface(s,'WingBox_'+side)[0]*[j,1,1]
        axis=np.linspace(.87,1.3999,530)
        limit=cuts(edge,axis,0,2)
        lead=surface(s,'Duct_'+side)[0]*[j,1,1]
        values=np.linspace(.53,.862,21)
        front=cuts(lead,values,0,2)
        mid=(values>.545)&(values<.846)
        line=np.polyfit(values[mid],front[mid],1)
        marks=cuts(edge,[.87,.905,1.0525,1.104916,1.2,1.399],0,2)
        out[side]=dict(wing_plan_m2=float(np.trapezoid(limit,axis)),wing_le_m=marks.round(6).tolist(),
                       intake_front_mm=(front*1000).round(2).tolist(),
                       intake_peak_deviation_from_linear_mm=round(float(abs(front[mid]-np.polyval(line,values[mid])).max()*1000),3),
                       chart_mm=results)
    out['by_part']=count
    out['total']=sum(count.values())
def run():
    doc=dict(v10={},model={})
    measures(Read(),doc['v10']);measures(Read(runtime),doc['model'])
    for k in ['v10','model']:
        q=doc[k]
        print(k,q['R'],q['total'])
        print([(n,c) for n,c in q['by_part'].items()if n.startswith(('Compressor','Starter_leaf','Fittings_StarterDoor','Turbine'))])
    doc['added_area_ft2']=sum(doc['v10'][k]['wing_plan_m2']-doc['model'][k]['wing_plan_m2']for k in 'LR')/.3048**2
    print('delta',doc['added_area_ft2'])
    dump(scratch/'metric.json',doc)
if __name__=='__main__':run()


