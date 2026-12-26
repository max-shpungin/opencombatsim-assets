# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Independent exported sections through the sill, seal, curved light and bow."""
from sections50 import *
from scan49 import pieces
from surface import Surface

def stats(data):
    x=np.asarray(data,dtype=float)
    names=['min','median','max']
    return {k:round(float(z),5) for k,z in zip(names,np.quantile(x,[0,.5,1]))}
def rail(s,sign,base=False):
    side='R' if sign>0 else 'L'
    def cut(n,ids=None,trim=False):
        p,u=surface(s,n,ids)
        if trim and not base:p=p[(u[:,:,1].min(1)>2680.)&(u[:,:,1].max(1)<2780.)]
        return Stations(p*[sign*1000.,1000.,1000.])
    pane=cut('Canopy',[21])
    fixed=cut('Airframe',[11,15] if base else [9,77])
    frame=cut('Canopy',[22])
    seal=cut('SillSeal_'+side)
    turned=cut('Canopy',[7])
    light=cut('Glazing',[21])
    rim=cut('Airframe',[11,15] if base else [9,77],True)
    out=[]
    widths=[]
    for d in np.arange(4780.5,5060.,1):
        face=light(d).reshape(-1,2)
        outer=rim(d).reshape(-1,2)
        outer=outer[outer[:,1]>1958.]
        widths.append(outer[:,0].max()-face[:,0].max())
    for d in np.arange(5150.5,6010.,1.):
        p=pane(d).reshape(-1,2)
        x,y=p[np.argmax(p[:,0])]
        z=fixed(d).reshape(-1,2)
        z=z[(z[:,1]>y-3.6)&(z[:,1]<y+1.)] if not base else z[(z[:,1]>y-8.2)&(z[:,1]<y)]
        if not len(z):raise ValueError((side,d,x,y))
        f=z[:,0].max()
        moving=frame(d).reshape(-1,2)
        moving=moving[(moving[:,1]>y-3.)&(moving[:,1]<y+27.)]
        a=moving[:,0].max()
        rubber=seal(d)
        bearing=at(rubber,x,0)
        lip=at(turned(d),x,0)
        top=max(bearing)
        bottom=lip.min()
        out.append([f-a,a-x,f-x,a-rubber[:,:,0].max(),top-bottom])
    rec=dict(sill_mm=[5150.5,6009.5],sections=len(out),front_mm=[4780.5,5059.5],front_sections=len(widths),
          foot_minus_glass=stats(widths))
    for name,row in zip(('fixed_minus_moving','moving_minus_glass','fixed_minus_glass',
                     'seal_inset','seal_compression_at_glass_line'),np.array(out).T):
        rec[name]=stats(row)
    return widths,rec

def light(s):
    p=surface(s,'Glazing',[21])[0]*1000.
    edge=p.reshape(-1,3)
    # The lower chain has one sample per lateral coordinate.
    chain=[]
    for x in np.unique(edge[:,0]):
        pt=edge[edge[:,0]==x]
        chain.append(pt[pt[:,1].argmin()])
    q=np.array(chain)
    assert len(q) in (53,69)
    i=len(q)//2
    skin=Surface(p,(0,2),1)
    shield=surface(s,'Glareshield_Front')[0]*1000
    w=np.array([[i,j,8-i-j]for i in range(9)for j in range(9-i)])/8
    test=(w@shield).reshape(-1,3)
    z=skin.sample(test[:,[0,2]])[:,1]
    clear=z-test[:,1]
    coords=Stations(p)
    widths={str(d):round(float(np.max(coords(d)[:,:,0])),3) for d in [4340,4400,4500,4600,4700,4800,4900,5000]}
    return dict(points_mm=q.round(4).tolist(),half_span_mm=widths,
                rise_over_central_106_mm=round(float(q[i+2,2]-q[i,2]),4),
                shield_points=int(np.isfinite(clear).sum()),shield_vertical_mm=stats(clear[np.isfinite(clear)]))
def get(s,base):
    a,b=rail(s,-1,base);c,d=rail(s,1,base)
    return dict(L=b,R=d,foot_max_asymmetry=round(float(np.max(abs(np.subtract(a,c)))),6),fixed=light(s))
def measure():
    data={'parent':digest(previous),'revision':digest(runtime)}
    for case,x in [('before',previous),('after',runtime)]:
        s=triangles(Read(x))
        a=data[case]=get(s,case=='before')
        print(case,a['L'],a['foot_max_asymmetry'],a['fixed']['shield_vertical_mm'])
    dump(scratch/'cabin-sections.json',data)
    b=data['before'];a=data['after']
    assert abs(b['foot_max_asymmetry']-3.5704)<.01 and a['foot_max_asymmetry']<.01
    for hand in 'LR':
        l=a[hand]
        assert abs(b[hand]['fixed_minus_moving']['median']-9.74)<.1
        assert abs(l['fixed_minus_moving']['median'])<.5
        assert l['seal_inset']['min']>0.
    assert a['fixed']['shield_vertical_mm']['min']>0.
if __name__=='__main__':measure()
