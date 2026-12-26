# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fitted LOD0 returns and airframe pressings. Work in the installed parked section frame."""
from scan49 import *
from seams49 import form
import math
def add(rows,mat,tri,ids):
    return np.concatenate([rows,tri]),np.hstack([mat,ids]).astype(np.int32)
def solid(sections,shades,caps=True):
    # Clockwise cross section, ordered stations. Wind by enclosed volume.
    x=np.asarray(sections)
    tri=[];ids=[]
    for j in range(len(x)-1):
        for k in range(len(x[j])):
            l=(k+1)%len(x[j])
            a,b,c,d=x[j,k],x[j,l],x[j+1,l],x[j+1,k]
            tri.extend([[a,b,c],[c,d,a]])
            ids.extend([shades[k]]*2)
    for i in [0,-1]:
        sec=x[i,::(1 if i else -1)]
        for j in range(1,len(sec)-1):
            tri.append([sec[0],sec[j],sec[j+1]]);ids.append(shades[-1])
    xyz=np.asarray(tri)
    if (np.cross(xyz[:,0],xyz[:,1])*xyz[:,2]).sum()<0:xyz=xyz[:,::-1]
    if not caps:xyz=xyz[:(len(x)-1)*len(x[0])*2];ids=ids[:len(xyz)]
    return plain(xyz),ids
def plain(xyz):
    xyz=np.asarray(xyz);z=np.zeros((len(xyz),3,12))
    z[:,:,:3]=xyz
    z[:,:,3:6]=normalize(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))[:,None]
    z[:,:,6:8]=[[0,0],[1,0],[1,1]]
    return z
def blend(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)
from perimeter import hood,corner
def overlap(hand,origin):
    # A folded return on the fixed cuff runs just above the moving foil.
    # It stops at the fixed tangent land, ahead of the wing box. The
    # inner flange seats into the rigid cuff without crossing the hinge.
    rows=[]
    for d,h,x in [(8.176,1.33693,1.4277),(8.186,1.34275,1.4277),
                  (8.217,1.35205,1.4277),(8.2805,1.36282,1.4277),
                  (8.351,1.36950,1.4277),(8.3986,1.37427,1.4277),
                  (8.4294,1.37305,1.4277)]:
        # Clock the two ends to the leading edge and the rear lip.
        # Run the outer terminal underneath the fixed hinge return.
        tip=.00597 if d<8.180 else (.0118 if d>8.42 else 0.)
        rows.append(np.array([[hand*u,h-v,d+off-7.3405] for u,v,off in
                    [(x-.00077,.00022,0.),(1.4447,.00036,tip),
                     (1.445,.00129,tip),(x-.00077,.00183,0.)]])-origin)
    t,m=solid(rows,[11,15,4,4])
    m=np.asarray(m,np.int32)
    sel=m==11
    p,i=uniquep(t[sel,:,:3])
    n=np.zeros_like(p)
    np.add.at(n,i,t[sel,:,3:6])
    t[sel,:,3:6]=normalize(n)[i]
    t[sel,:,6:8]=([1272,1852]+np.array([[-5,-5],[5,-5],[5,5]]))/2048
    m[sel]=16
    return t,m

def toe(x,m,j,center):
    # Extend the exact adapter end sections. Keep the master middle band
    # and its UVs. Replace both original flat end faces with one welded
    # tapered return, closing all the way out to the rail.
    piece,=[i for i in pieces(x) if len(i)==44]
    remain=np.ones(len(x),bool)
    tips=[]
    for aft,end in enumerate([9.593,10.005]):
        cut=piece[np.max(abs(x[piece,:,2]+center[2]+7.3405-end),axis=1)<.000001]
        assert len(cut)==4
        tip=np.unique(x[cut,:,:3].reshape(-1,3),axis=0)
        assert len(tip)==6
        tip=tip[np.lexsort([j*tip[:,0],tip[:,1]])]
        top=tip[3:][np.argsort(j*tip[3:,0])]
        bot=tip[:3][np.argsort(j*tip[:3,0])]
        tips.append(np.vstack([bot,top[::-1]]))
        remain[cut]=False
    x=x[remain];m=m[remain]
    fore=[(9.508,3.868,.0016,.0021),(9.515,3.868,.0040,.0047),(9.534,3.868,.0071,.0100),
          (9.557,3.868,.0076,.0144),(9.580,3.870,.0057,.0168),(9.5915,3.878,.0047,.01785)]
    rear=[(10.0065,3.878,.00565,.02094),(10.018,3.879,.009,.0198),(10.044,3.879,.0123,.0181),
          (10.090,3.879,.0114,.0157),(10.165,3.879,.0087,.0118),(10.232,3.879,.0062,.0083),
          (10.301,3.879,.0033,.0044),(10.348,3.879,.0021,.0028),(10.36,3.879,.0013,.0018)]
    for aft,seq in enumerate([fore,rear]):
        rows=[]
        for d,a,h,k in seq:
            rows.append(np.array([[j*u,1.33+v,d-7.3405] for u,v in
                [(a,-h),(3.944,-k),(3.960,-k),(3.960,k),(3.944,k),(a,h)]])-center)
        if aft:rows.insert(0,tips[aft])
        else:rows.append(tips[aft])
        faces,ids=solid(rows,[11,6,4,6,11,7])
        # Only the exposed end is capped. The narrow inboard strip is
        # darker where the two painted cheeks turn in on the moving foil.
        keep=np.ones(len(faces),bool)
        if aft:keep[-8:-4]=False
        else:keep[-4:]=False
        ids=np.array(ids,np.int32)
        if aft:ids[:12]=6
        else:ids[-20:-8]=6
        # Average normals along each folded cheek only. Keep the narrow
        # metal bead and outer flange sharp under a moving reflection.
        pick=ids==11
        vs,ind=uniquep(faces[pick,:,:3])
        ns=np.zeros_like(vs)
        np.add.at(ns,ind,faces[pick,:,3:6])
        faces[pick,:,3:6]=normalize(ns)[ind]
        faces[pick,:,6:8]=([1272,1852]+np.array([[-5,-5],[5,-5],[5,5]]))/2048
        ids[pick]=16
        x,m=add(x,m,faces[keep],ids[keep])
    return x,m
def ribs(x,m):
    # Two channels on each existing auxiliary recess. Their deepest point is
    # 4 mm INBOARD of the original backing. Perimeter and end walls are fixed.
    keep=(m!=13)
    new=x[keep];ids=m[keep];p=x[~keep,:,:3].reshape(-1,3)
    for s in (-1,1):
        v=np.unique(p[p[:,0]*s>0],axis=0)
        a=v[np.lexsort((v[:,1],v[:,2]))].reshape(3,8,3)
        tri=[];cols=[]
        for row,b in zip(a,a[1:]):
            bands=[row]
            for t,z in [(.32,0),(.375,-.004),(.615,-.004),(.68,0)]:
                step=row+(b-row)*t
                step[1:-1,0]+=s*z
                bands.append(step)
            bands.append(b)
            for k,(u,vv) in enumerate(zip(bands,bands[1:])):
                for r in range(7):
                    tri.extend([[u[r],u[r+1],vv[r]],[u[r+1],vv[r+1],vv[r]]])
                    cols.extend([[3,12,13,12,3][k]]*2)
        t=plain(np.array(tri)[:,::s])
        assert np.min(t[:,0,3]*s)>.4
        new,ids=add(new,ids,t,cols)
    return new,ids
def fair(x,m):
    p=x[:,:,:3];u=x[:,:,6:8]*4096
    a,z,d=p.transpose(2,0,1);d=d+7.3405
    # Displaced dorsal return vs the nominal forebody chart.
    pick=np.isin(m,[9,77])[:,None]&(d>5.91)&(d<7.205)&(u[:,:,1]>296)&(u[:,:,1]<350)&(u[:,:,0]>2900)
    x[:,:,6][pick]=(18+560*(d[pick]-.55))/4096
    # Ease the cusp into a common strip of polished alloy. Preserve both
    # mating circles, petal stations and the chute's swept envelope.
    bridge=blend((d-14.275)/.026)*blend((14.343-d)/.019)*blend((.088-abs(a))/.083)*blend((z-1.74)/.09)
    z-=.0026*bridge
    mid=np.isin(m,[9,77])[:,None]&(u[:,:,1]>2684)&(u[:,:,1]<2781)&(d>=14.29)
    n=x[:,:,3:6].copy()
    k=blend((.081-abs(a))/.075)*blend((z-1.72)/.12)*mid
    n[:,:,0]*=1-k*.96
    target=normalize(np.stack([a*3,np.ones_like(z)*.32,np.ones_like(z)],axis=2))
    n=normalize(n*(1-.61*k[:,:,None])+target*(.61*k[:,:,None]))
    x[:,:,3:6]=n
    return x
def return_plate(t):
    # Outer skin and inside corner share all positions. Raise the swept
    # splitter return progressively until it meets the top turn at the back.
    x=t[:,:,:3]
    a,z,d=x.transpose(2,0,1)
    d=d+7.3405
    def rise(q):
        return blend((q-6.075)/.20)*np.interp(q,[6.07,6.21,6.35,6.49,6.626,6.767,6.909,7.053,7.198],
                                   [0,.014,.020,.0238,.0275,.0325,.0378,.042,.04575])
    # Transfer the normal by the inverse transpose of the local shear.
    extent=blend((z-1.44)/.158)
    crest=rise(d)
    slope=(rise(d+.020)-rise(d-.020))/.040
    taper=(blend((z-1.439)/.158)-blend((z-1.441)/.158))/.002
    t[:,:,4]/=(1.+crest*taper)
    t[:,:,5]-=t[:,:,4]*slope*extent
    t[:,:,3:6]=normalize(t[:,:,3:6])
    z+=crest*extent
    # Separate islands in unused RH sheet. Index the underside by
    # transverse surface distance, not by its nearly constant height.
    upper=z.min(1)>1.58;lower=z.max(1)<1.20
    t[:,:,6]=(np.where((upper|lower)[:,None],1525,2690)+(d-6)*802)/4096
    t[:,:,7]=np.where(lower[:,None],(2850+np.abs(a)*843),
                      np.where(upper[:,None],3400+np.abs(a)*839,2824+(z-1.0)*1170))/4096
    return t
def inlet(t,m):
    # The outer D surface gets its own developed island. The extreme
    # rows of the narrow rolled edge stay in their own trim.
    pick=(m==9)&(t[:,:,7].mean(1)<.39)
    q=t[pick];uv=q[:,:,6:8]*4096
    q[:,:,6]=(64+(q[:,:,2]+7.3405-6)*930)/4096
    q[:,:,7]=(2824+(uv[:,:,1]-462.832)*1.828)/4096
    t[pick]=q;m[pick]=77
    return t,m
def hinge_web(x,m):
    # Both v10 fixed, aft-facing webs lie on the same ruled station.
    # Set the dark inner strip proud 0.67 mm inside the recess, still
    # 5+ mm forward of the lips. Carry the connected edge points with it.
    p,ind=uniquep(x[:,:,:3])
    station=x[:,:,2]+7.3405
    inner=(m==16)&(x[:,:,6].mean(1)*4096<240)&(station.min(1)>9.96)&(station.max(1)<10.03)
    inner&=np.ptp(x[:,:,1],axis=1)>.022
    use=np.zeros(len(p),bool)
    use[ind[inner]]=True
    assert 18<=use.sum()<=30
    assert not use[ind[m!=16]].any()
    x[:,:,2]+=use[ind]*.00067
    return x

def build():
    check();ob=Read()
    folder=scratch/'formed';folder.mkdir(exist_ok=True)
    from ihq import probe,radome
    for n in ob.mesh:
        z=np.load(scratch/'milled'/(n+'.npz'))
        x,m=z['r'],z['m']
        if n=='Airframe':
            from aft49 import keel
            keel(x,m)
            ring=form([x[m==k] for k in [9,77]])
            sel=~np.isin(m,[9,77])
            x,m=x[sel],m[sel]
            for k,t in zip([9,77],ring):x,m=add(x,m,t,[k]*len(t))
            x=fair(x,m)
            x,m=ribs(x,m)

            x,m=radome(x,m)
        if n=='Fittings':x,m=probe(ob,x,m)
        if n.startswith('J85_Feather_'):
            from ihq import fold
            x,m=fold(ob,n,x,m)
        if n.startswith('SillSeal_'):
            from heel51 import rubber
            x,m=rubber(x,m,-1 if n.endswith('_L') else 1)
            m=np.asarray(m,np.int32)
        if n=='Canopy':x,m=hood(ob,x,m)
        if n.startswith('Station_Tip_'):
            x,m=toe(x,m,-1 if '_L' in n else 1,ob.tr(n))
        if n.startswith('WingBox_'):
            from w44 import lex
            from wick49 import splice
            x,m=splice(lex(hinge_web(x,m),m),m)
            p=x[:,:,0];sel=(np.abs(np.abs(p)-1.421)<.00005)&(x[:,:,2]+7.3405<8.75)
            p[sel]+=np.sign(p[sel])*.0067*blend((8.744-(x[:,:,2][sel]+7.3405))/.173)
            x,m=add(x,m,*overlap(-1 if n.endswith('_L') else 1,ob.tr(n)))
        from throat import rake,shoe
        if n.startswith('Duct_'):x,m=inlet(rake(x),m)
        if n.startswith('Diverter_'):
            x=shoe(x);m=np.full(len(x),77,np.int32)
        if n=='Airframe' or n.startswith(('Diverter_','Duct_')):
            from lip49 import saddle
            x=saddle(x,m)
        if n.startswith(('MainWell_','SpeedBrake_','StationView_')):
            from winding49 import volumes
            for idx,volume in volumes(x):
                if volume<0:
                    x[idx]=x[idx,::-1]
                    x[idx,:,3:6]*=-1
        np.savez(folder/(n+'.npz'),r=x,m=m)
    from pod import housing
    housing(folder)
    from well49 import lap
    for side in 'LR':lap(folder,side)
    from fairings49 import fit
    target=folder/'Fittings.npz'
    from locks import seats
    with np.load(target) as f:x,m=add(*seats(folder,f['r'],f['m']),*fit(folder))
    np.savez(target,r=x,m=m)
    from cowl50 import fit as cowl
    cowl(folder)
    from cabin50 import rebuild as cockpit
    cockpit(folder)
    from spine51 import apply as dorsal
    dorsal(folder)
    import hood52
    hood52.install(folder)
    from deck52 import dress
    dress(folder)
    import plan52
    plan52.apply(folder)
    import launch52
    launch52.fit(folder)
    import fair55
    fair55.apply(folder)
    from lamp50 import fit as landing
    landing(folder)
    print('formed',sum(len(np.load(f)['r']) for f in folder.glob('*.npz')))
if __name__=='__main__':build()
