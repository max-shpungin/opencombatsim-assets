# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12e E02. External housing, rigid auxiliary units and lamp seating.
Only this modeler's local x changes on the wrapper. Positive d points aft.
"""
from data49 import *
from scipy.interpolate import PchipInterpolator
from cowl50 import ease
from hood52 import transfer
from scan49 import pieces
from lamp50 import wall
from cabin50 import smooth

# Exactly representable in metres, including when added to each pivot.
step=25./512.
millimetres=1000.*step
sides=(('L',-1),('R',1))
banks={f'Aux_{h}_{i}':s for h,s in sides for i in range(8)}
datum=np.array([0.,0.,7340.5])
def relocate(ob):
    for name,sign in banks.items():
        node=ob.nodes[name]
        assert ob.parents[name]=='TigerII' and not node.get('children')
        assert node['translation'][0]*sign>.68
        node['translation'][0]+=sign*step
        assert float(np.float32(node['translation'][0]))==node['translation'][0]

# The exposed metal begins behind the independent lip roll. Develop a
# broad crest over the lamp, then taper across the front spar. Ease into
# the old waist station and recover to the smaller engine shoulder.
profile=PchipInterpolator(
    [6387.,6484.,6597.,6750.,6956.,7079.,7200.,7400.,7600.,7800.,8000.,8200.,8400.,8600.,8800.,
     9000.,9200.,9400.,9600.,9745.,9800.,10000.,10200.,10445.,10680.,11110.,11200.,11440.,11680.,11920.,12020.],
    [0.,11.,34.,51.,60.5,63.,64.,60.,55.,50.,48.,47.,46.,43.,39.,
     28.,16.,12.,10.,10.,10.5,17.,27.,35.,millimetres,millimetres,39.,20.,11.,2.,0.])
def push(x,y,d):
    strength=profile(d.clip(6387.,12020.))
    # Keep the shoulder reference 583 mm off center. The metal on the
    # upper and lower edges of the auxiliary aperture must receive the
    # complete lateral shift. Hold the gear bay rim and lower joint.
    aft=ease((d-9940.)/695.)
    band=ease((np.abs(x)-584.)/(164.-69.*aft))
    # Taper the extra breadth into the inboard shoulder above the louvres.
    # Both diagonals at the end of the bank must keep the gap from the
    # descending spine closing smoothly. The entire frame ends below 1834.
    band*=1.-.72*ease((y-1834.)/32.)*ease((d-10150.)/480.)
    foot=1275.-191.*aft
    sill=ease((y-foot)/(109.+23.*aft))
    # Roll the lower cheek into the enlarged upper shoulder. Ease the
    # displacement away from the landing-light socket and the wheel bay,
    # leaving the floor joint and all interface points there undisturbed.
    front=1.-ease((d-8020.)/1030.)
    heel=ease((y-1030.)/331.)
    root=ease((np.abs(x)-652.)/152.)
    low=ease((1320.-y)/112.)
    footpath=heel*((1.-low)*band+low*root)
    # Leave the first full lower land next to the light socket in place.
    footpath*=1.-(1.-ease((np.abs(x)-707.)/54.))*ease((1155.-y)/45.)*ease((d-6980.)/220.)
    # Lift the buried lateral support directly over the well into the
    # adjoining cheek. The stock LE/TE skins are differently triangulated
    # at this joint. Holding the paired returns on the same gentle tangent
    # keeps the actual emerging seam aligned on both sides.
    lap=4.65*ease((np.abs(x)-650.)/72.)*ease((y-1341.)/32.)*ease((1438.-y)/58.)
    lap*=ease((d-9600.)/145.)*ease((9980.-d)/230.)
    return np.sign(x)*(strength*((1.-front)*band*sill+front*footpath)+lap)

def skin(n,t,m):
    org=t[:,:,:3].copy()
    select=[77] if n!='Airframe' else [9,77]
    p,mask,dx=transfer(t,m,push,datum,np.isin(m,select)[:,None],axis=0)
    if n=='Airframe':
        # Two stations on the side-sheet boundary end halfway along
        # edges of the reduced intake. Preserve their barycentric seats.
        for h,s in sides:
            upper=(m[:,None]==(9 if s<0 else 77))&(abs(p[:,:,2]-7200.)<.001)
            def knot(x):
                sel=upper&(abs(p[:,:,0]*s-x)<.01)
                assert len(np.unique(p[sel],axis=0))==1
                return sel
            for left,mid,right in ((617.111,650.,706.821),(706.821,747.589,768.845)):
                a,b,c=map(knot,(left,mid,right))
                u,v,w=[p[q][0]for q in (a,b,c)]
                alpha=(v[1]-u[1])/(w[1]-u[1])
                assert 0.<alpha<1. and np.linalg.norm(u+alpha*(w-u)-v)<.0001
                shift=(1.-alpha)*dx[a][0]+alpha*dx[c][0]
                t[b,0]=org[b,0]+shift*.001
        # The complete aperture, recess, interior backing and trim.
        keep=np.isin(m,[3,4,12,13])[:,None]&(p[:,:,2]>10680.)&(p[:,:,2]<11110.)
        assert np.all(keep.sum(1)%3==0)
        assert np.min(abs(p[keep,0]))>615.
        t[keep,0]+=np.sign(p[keep,0])*step
        outer=p[mask&(p[:,:,2]>=10689.)&(p[:,:,2]<=11101.)&(p[:,:,1]>=1223.)&(p[:,:,1]<=1835.)]
        assert abs(outer[:,0]).min()>679.
        v=np.abs(t[:,:,0]-org[:,:,0])[mask&(p[:,:,2]>=10689.)&(p[:,:,2]<=11101.)&(p[:,:,1]>=1223.)&(p[:,:,1]<=1835.)]
        assert np.max(abs(v-step))<1e-12
    else:
        assert not mask[np.isin(m,[9,42])].any()
        # Fixed original attachment to the inboard plate and metal roll.
        rim=np.unique(p[m==42].reshape(-1,3),axis=0)
        assert not set(map(tuple,rim))&set(map(tuple,p[mask]))
    from brow57 import fair
    return fair(n,t,m)

def mm(rows):
    t=rows.copy()
    t[:,:,:3]=t[:,:,:3]*1000.+datum
    return t

def lights(t,m,walls):
    # Hold the metal and lens rigid. Rotate about the center of their
    # footprint by the change in wall tangent measured on each cheek.
    clusters=pieces(t)
    for h,s in sides:
        old,new=[wall(mm(r),k,s) for r,k in walls[h]]
        xyz=t[:,:,:3]*1000.+datum
        sets=[i for i in clusters if s*xyz[i,:,0].mean()>850. and abs(xyz[i,:,2].mean()-6910.)<250. and abs(xyz[i,:,1].mean()-1472.)<55.]
        case,lens,pad=sorted(sets,key=lambda x:-len(x))
        assert [len(case),len(lens),len(pad)]==[684,336,60]
        d=np.linspace(6747.,7072.,170)
        y=np.full_like(d,1472.)
        u,v=old(y,d),new(y,d)
        a,b=[np.arctan(np.polyfit(d,row,1)[0])for row in (u,v)]
        end=xyz[case].reshape(-1,3)
        end=end[[end[:,2].argmin(),end[:,2].argmax()]]
        offset=s*end[:,0]-old(end[:,1],end[:,2])
        assert (offset<-.5).all()
        prev=np.array([s*np.mean(u),1472.,np.mean(d)])
        yaw=s*(b-a)
        target=np.array([s*v.mean(),1472.,np.mean(d)])
        for _ in range(5):
            c,sn=np.cos(yaw),np.sin(yaw)
            R=np.array([[c,0.,-sn],[0.,1.,0.],[sn,0.,c]])
            t1=(end-prev)@R+target
            err=s*(new(t1[:,1],t1[:,2])+offset)-t1[:,0]
            yaw+=(err[1]-err[0])/np.ptp(t1[:,2])
            target[0]+=err.mean()
        assert max(abs(err))<1.e-5
        idx=np.r_[case,lens]
        t[idx,:,:3]=((xyz[idx]-prev)@R+target-datum)*.001
        t[idx,:,3:6]=t[idx,:,3:6]@R
        foot=t[pad].copy()
        x,y,d=np.moveaxis(xyz[pad].reshape(-1,3),-1,0)
        foot[:,:,0]=((x+s*(new(y,d)-old(y,d)))*.001).reshape(-1,3)
        foot[:,:,:3]*=1000.
        t[pad,:,3:6]=smooth(foot)[:,:,3:6]
        t[pad,:,:3]=foot[:,:,:3]*.001
        print(h,'lamp tangent change',np.rad2deg(yaw),'mean seat movement',s*(target[0]-prev[0]),flush=True)

def compress(t,m,past,walls):
    # One redundant station per rubber backing. Both rings remain
    # closed and every altered face is fully inside the duct skin.
    keep=np.ones(len(t),bool)
    depths=[]
    for h,s in sides:
        x=mm(t)[:,:,:3]
        sample=wall(mm(walls[h][1][0]),walls[h][1][1],s)
        def pick(y):
            v=x[(x[:,:,0]*s>850.)&(abs(x[:,:,1]-y)<.01)&(abs(x[:,:,2]-6896.95)<.01)]
            return v[(s*v[:,0]).argmin()]
        a,b=pick(1472.-s*15.28),pick(1472.-s*24.73)
        source=(x==a).all(2)
        chosen=source.any(1)
        assert chosen.sum()==6 and set(m[chosen])=={7}
        target=(x==b).all(2)
        remove=target.any(1)&chosen
        assert remove.sum()==2
        keep[remove]=False
        tris=x[chosen].copy()
        t[source]=t[target][0]
        changed=mm(t)[chosen,:,:3]
        def vectors(p):return np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        va,vb=map(vectors,(tris,changed))
        valid=~remove[chosen]
        assert np.min((normalize(va[valid])*normalize(vb[valid])).sum(1))>.9
        grid=np.array([[i,j,64-i-j] for i in range(65) for j in range(65-i)])/64.
        for test in (tris,changed):
            xx,yy,dd=(grid@test).reshape(-1,3).T
            depth=float(np.min(sample(yy,dd)-s*xx))
            assert depth>.6
            depths.append(depth)
        # Same map texels on every surviving triangle. All dropped
        # faces were in the rubber backing, independent of the case.
    print('recessed pad backing',np.flatnonzero(~keep),'depths',depths,flush=True)
    np.savez(scratch/'stamp57.npz',source=np.flatnonzero(keep),depths=depths)
    return t[keep],m[keep],past[keep]

def apply(folder):
    saved={}
    walls={}
    entries=('Airframe','Duct_L','Duct_R','AuxBearing_L','AuxBearing_R','Fittings')
    for n in entries:
        file=folder/(n+'.npz')
        with np.load(file)as f:t,m=f['r'],f['m']
        if n.startswith('Duct_'):
            saved[n]=t[:,:,:3].copy()
            rows=[(t.copy(),m)]
            skin(n,t,m)
            rows.append((t,m));walls[n[-1]]=rows
        else:
            # Keep the construction space of small constant-finish UV
            # patches. No normal, triangle, UV or map is read from a photo.
            saved[n]=t[:,:,:3].copy()
            if n=='Airframe':skin(n,t,m)
            elif n.startswith('AuxBearing_'):
                s=-1 if n.endswith('_L')else 1
                assert (s*t[:,:,0]>.6).all()
                t[:,:,0]+=s*step
            else:
                lights(t,m,walls)
                t,m,saved[n]=compress(t,m,saved[n],walls)
        np.savez(file,r=t,m=m)
    np.savez(folder.parent/'pad-space57.npz',**saved)
if __name__=='__main__':apply(scratch/'formed')
