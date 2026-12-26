# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Relief of the two wheel-well pressings with the production door seats preserved."""
from belly58 import *
from surface import Surface

def host(folder,hand):
    parts=[]
    for name,k in [('Airframe',9 if hand=='L' else 77),('WingBox_'+hand,78)]:
        with np.load(folder/(name+'.npz')) as obj:r=obj['r'][obj['m']==k].copy()
        r[:,:,:3]=mm(r)
        keep=(r[:,:,2].min(1)<10100)&(r[:,:,2].max(1)>8650)&(r[:,:,1].min(1)<1350)
        parts.append(r[keep])
    return Surface(np.vstack(parts))

def zipper(a,b,pos):
    # Courses include both endpoints. The links at the corners are common
    # to the inclined panels and to the curved closure around the trunnion.
    i=l=0
    f=[]
    while i+1<len(a) or l+1<len(b):
        # Compare normalised arc distance on each edge. Compare within
        # a single turn only, so no short cut through the moving opening.
        if l==len(b)-1 or (i+1<len(a) and pos[a[i]]+pos[a[i+1]] <= pos[b[l]]+pos[b[l+1]]):
            f.append([a[i],b[l],a[i+1]])
            i+=1
        else:
            f.append([a[i],b[l],b[l+1]])
            l+=1
    return f

def form_apron(source,folder,hand):
    name='MainWell_'+hand
    sign=1 if hand=='R' else -1
    with np.load(source/(name+'.npz'))as file:t,m=file['r'],file['m']
    original=t[m==9].copy()
    ref=mm(original);ref[:,:,0]*=sign
    host_mesh=host(folder,hand)
    verts=np.unique(ref.reshape(-1,3),axis=0)
    rim=verts[(abs(verts[:,2]-9055.)<.01)&(verts[:,0]<1740.01)]
    assert len(rim)==37
    x0,y0,_=rim.T
    def lip(x):return np.interp(x,x0,y0)
    # The steep part closes progressively against the body. Keep it
    # outside the swept brake, and continue level at the wing station.
    X=[274.,348.,460.,535.,610.,624.,650.,688.,721.,740.,753.,765.,800.,880.,1003.,1740.]
    # Land behind the closed walls of the existing wing slot. A straight
    # run here avoids crossing the hairline channel at station 8.747 m.
    forward=Pchip(X,[58.,60.,79.,96.,104.,112.,138.,182.,222.,249.,267.,274.,276.,276.,276.,276.])
    aft=Pchip(X,[58.,60.,75.,94.,112.,116.,124.,145.,174.,199.,220.,228.,231.,231.,231.,231.])
    # Lower edge is fixed to the original mesh including every vertex.
    # One straight landing, two small-radius bends, one ruled section,
    # then positive engagement with the actual underside.
    knots=[
      None,
      [274,350,460,535,610,660,705,737,762,805,880,960,1105,1260,1440,1570,1655,1740],
      [274,350,460,535,610,665,713,744,762,800,880,960,1105,1260,1440,1570,1655,1740],
      [274,350,460,535,610,630,658,689,720,741,754,763,770,800,867,960,1055,1170,1260,1350,1400,1570,1655,1740],
      [274,313,350,425,460,475,490,503,518,535,572,610,624,650,687,720,740,750,755,757,760,763,766.5,790,838,895,960,1055,1170,1260,1350,1400,1570,1655,1740]]
    # Each ring goes from the inboard front land around the exposed
    # hinge end and back to the fuselage behind the wheel.
    lattice=[];curves=[];vertices=[];normals=[];hosts=[]
    # Exactly preserve the short turned lips at the inside of the cut.
    # The underlying fuselage ends on a separate vertical return here.
    inside=verts[abs(verts[:,0]-274.)<.01]
    cap=[inside[inside[:,2]<9400.],inside[inside[:,2]>9400.]]
    cap=[k[np.argsort(abs(k[:,2]-9400.))] for k in cap]
    order=[0,5,7,9,12]
    assert all(len(k)==13 for k in cap)
    for ring,xs in enumerate(knots):
        xs=np.array(xs if ring else x0)
        high=np.linspace(0.,np.pi/2.,[1,4,5,7,9][ring]) if ring else np.zeros(1)
        middle=np.linspace(9055.,9745.,[15,5,5,5,12][ring])
        u=(xs-274.)/1466.
        end=np.r_[high[1:]*75.,(middle[1:]-9055.)+np.pi*37.5]
        # Perimeter coordinate is common to all rows. Clamp both corner
        # joins explicitly, including the collapsed arc on the door lip.
        front=np.column_stack((xs,np.full_like(u,9055.)))
        aftedge=np.column_stack((xs,np.full_like(u,9745.)))
        chain=np.vstack((front,np.tile([1740.,9055.],(len(high)-1,1)),
                        np.c_[middle[1:]*0.+1740.,middle[1:]],np.tile([1740.,9745.],(len(high)-1,1)),aftedge[-2::-1]))
        # The wing meets the shell at slightly different spans ahead
        # and aft of the cut. Keep a short join across that hard corner.
        if ring>=3:
            chain[(chain[:,0]>762.)&(chain[:,0]<771.)&(chain[:,1]<9400.),0]+=.65
        sx=np.r_[np.zeros(len(xs)),np.sin(high[1:]),np.ones(len(middle)-1),np.sin(high[-2::-1]),np.zeros(len(xs)-1)]
        sd=np.r_[-np.ones(len(xs)),-np.cos(high[1:]),np.zeros(len(middle)-1),np.cos(high[-2::-1]),np.ones(len(xs)-1)]
        x,d=chain.T
        wall=np.where(d<9400.,forward(x),aft(x))
        ox=sx*212.
        od=sd*wall
        rimY=lip(x)
        a=host_mesh.sample(np.c_[sign*(x+ox),d+od])
        assert np.isfinite(a).all(),(ring,chain[~np.isfinite(a).all(1)])
        outside=a[:,1]
        H=outside-rimY
        width=np.hypot(ox,od)
        lead=15.+1.6*ease((x-595.)/170.)
        bend=np.minimum(19.,(width-lead)*.28)
        roll=np.minimum(35.,(width-lead)*.32)
        run=width-lead-.5*(bend+roll)
        ratio=np.maximum(H,0.)/run
        u=[np.zeros_like(x),lead,lead+bend,width-roll,width][ring]
        rise=[np.zeros_like(x),np.minimum(1.,.018*np.maximum(H,0.)),.5*ratio*bend,H-.5*ratio*roll,H+2.7+2.*ease((x-715.)/26.)*ease((817.-x)/27.)][ring]
        q=np.c_[x+u*ox/width,rimY+rise,d+u*od/width]
        if ring==0:
            for idx,p in enumerate(q):
                j=length(verts-p).argmin()
                assert length(verts[j]-p)<.001
                q[idx]=verts[j]
        for edge,slot in enumerate([0,-1]):
            q[slot]=cap[edge][order[ring]]
        q[:,0]*=sign
        row=np.arange(len(q))+len(vertices)
        b0=len(xs)-1;b1=b0+len(high)-1;b2=b1+len(middle)-1;b3=b2+len(high)-1
        lattice.append([row[:b0+1],row[b0:b1+1],row[b1:b2+1],row[b2:b3+1],row[b3:]])
        vertices.extend(q)
        hosts.extend(normalize(a[:,3:6]))
        normals.extend(np.c_[sign*(lip(x+1)-lip(x-1))*.5,-np.ones(len(x)),.028*sd])
        curves.extend([ring]*len(q))
    p=np.array(vertices)
    ids=np.array(curves)
    faces=[]
    for j in range(4):
        for k,(a,b) in enumerate(zip(lattice[j],lattice[j+1])):
            param=np.zeros(len(p))
            for row in [a,b]:
                coord=p[row,0]*sign if k==0 else (-p[row,0]*sign if k==4 else
                      (p[row,2] if k==2 else np.arange(len(row))))
                param[row]=(coord-coord[0])/max(1.,coord[-1]-coord[0])
            faces.extend(zipper(a,b,param))
    # Split the inside triangles at all intermediate knots so that no
    # triangle along the existing folded edge is replaced by a chord.
    for k in range(4):
        for edge,side in enumerate([0,-1]):
            start=lattice[k][side][side];end=lattice[k+1][side][side]
            found,=[i for i,tri in enumerate(faces) if start in tri and end in tri]
            face=faces.pop(found)
            middle,=[i for i in face if i not in [start,end]]
            row=[start]
            for index in range(order[k]+1,order[k+1]):
                v=cap[edge][index]
                row.append(len(p))
                p=np.vstack([p,v*[sign,1.,1.]])
                ids=np.append(ids,max(1,k))
                normals.append([0.,-1.,0.])
                hosts.append([0.,-1.,0.])
            row.append(end)
            if (face.index(start)+1)%3!=face.index(end):row.reverse()
            for a,b in zip(row,row[1:]):faces.append([a,b,middle])
    f=np.array(faces)[:,::sign]
    tri=p[f]
    facet=flat(tri)
    if (-facet[:,1]).min()<.1:
        print('Bad faces',tri[facet[:,1]>-.1][:3])
    assert (-facet[:,1]).min()>.1
    e=np.roll(tri,-1,1)-tri
    ang=np.arccos(np.clip((normalize(e)*normalize(-np.roll(e,1,1))).sum(2),-1.,1.))
    def field(sel):
        summed=np.zeros_like(p)
        np.add.at(summed,f[sel],(ang[:,:,None]*facet[:,None])[sel])
        return normalize(summed)
    mid=field((ids[f].min(1)==2))
    allfaces=field(np.ones(len(f),bool))
    # A separate tight radius at the edge of the door, then a panel
    # whose normals are shared across the width of the pressing.
    blend=np.choose(ids,[0.,.17,.85,.77,.0])[:,None]
    base=normalize(np.array(normals))
    normal=allfaces.copy()
    normal[ids<=1]=normalize((.89*base+.11*allfaces)[ids<=1])
    normal[ids==4]=np.array(hosts)[ids==4]
    normal=normalize((1.-blend)*normal+blend*mid)
    # At the inboard runout, let the outer bend take up the host
    # tangent as the two planes approach one another.
    soften=(ids==3)&(abs(p[:,0])>275.)&(abs(p[:,0])<760.)
    alpha=.53*ease((abs(p[soften,0])-310.)/86.)*ease((760.-abs(p[soften,0]))/65.)
    normal[soften]=normalize(normal[soften]*(1-alpha[:,None])+np.array(hosts)[soften]*alpha[:,None])
    # The collapsed inner wrap is a continuously fitted scarf against the hull.
    r=np.zeros((len(f),3,12))
    r[:,:,:3]=(tri-origin)*.001
    r[:,:,3:6]=normal[f]
    r[:,:,6:8]=np.array([.12,.27])
    from patina49 import skirt_uv
    test=r.copy()
    skirt_uv(test)
    gradient=(normal[f]*facet[:,None]).sum(2)
    assert np.isfinite(r).all() and gradient.min()>.12,gradient.min()
    # No exposed back removal is needed here. Keep the indices of all
    # previously tested hardware, including the bearing supports.
    base_count=np.flatnonzero(m!=9).max()+1
    assert len(r)<=len(original) and np.all(m[base_count:]==9)
    end=len(t)-(len(original)-len(r))
    t=t[:end].copy();m=m[:end].copy()
    assert np.sum(m==9)==len(r)
    t[m==9]=r
    np.savez(folder/(name+'.npz'),r=t,m=m)
    print(name,len(r),'fixed',sum(ids==0),'dot',round(gradient.min(),4))
    return dict(sheet_faces=len(r),rim_vertices=int(sum(ids==0)),min_alignment=float(gradient.min()),
                bands=[int(sum(ids==k)) for k in range(5)])

def generate(source,folder):
    return {k:form_apron(source,folder,k)for k in 'LR'}

if __name__=='__main__':
    from seed58 import baseline,require
    require()
    dump(scratch/'bay.json',generate(baseline/'refined/lod0/temp/formed',scratch/'formed'))
