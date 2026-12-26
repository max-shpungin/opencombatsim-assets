# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C03. A narrow fixed windscreen arch and a single swept spine joint."""
from cabin50 import *
from screen50 import arc,angle,line,rimlines

def tablet(a,b,k,axis):
    # Isolated strip of painted surface at v 2692..2772.
    return quad(a,b,k,axis,uv=(np.c_[np.linspace(171.,1197.,len(a)),np.full(len(a),2692.)],
                                np.c_[np.linspace(171.,1197.,len(b)),np.full(len(b),2772.)]))
def triangle(a,b,c,k,axis):
    p=np.array([[a,b,c]])
    if (normals(p)[0]@axis)<0:p=p[:,::-1]
    t=np.zeros((1,3,12))
    t[:,:,:3]=p;t[:,:,3:6]=normals(p)[:,None]
    t[:,:,6:8]=np.array([[760,2705],[793,2705],[777,2756]])/4096
    return t,np.array([k],np.int32)

def front(s,out):
    # Use the actual stations of the front face and its backing. No
    # offset contact sheet buried under the centre of the glass.
    k=9 if s<0 else 77
    h=np.arange(27);u=np.sin(h*angle);w=np.cos(h*angle)
    xx=arc((26-h)*s,1.)
    w[-1]=0.
    yy=panel(441.38135*s*w,1963.502+(2392.837-1963.502)*u,5119.07)
    left=xx+panel(s*w*2.15,1.26+1.16*u,1.53*u)
    right=xx+panel(s*w*6.65,1.05+5.93*u,3.15*u)
    back=yy+panel(s*w*6.44,1.96+3.98*u,-1.8-.41*u)
    curves=[xx,left,right,back,yy]
    axis=np.array([s,1.,-.32])
    q=[]
    for j in range(4):
        f,g=curves[j:j+2]
        if j==0 or j==3:q.append(quad(f,g,7,axis))
        else:q.append(tablet(f,g,k,axis))
    # Fair the last 28 mm into the sill with the same painted finish.
    q.extend([triangle(right[0],out[0],out[1],k,[s,0,0]),
              triangle(right[0],out[1],back[0],k,[s,0,0]),
              triangle(out[1],out[2],back[0],k,[s,0,0]),
              triangle(out[2],out[3],back[0],k,[s,0,0]),
              triangle(out[3],yy[0],back[0],7,[s,0,0])])
    return q

def back(s,out,spine,g):
    k=9 if s<0 else 77
    h=np.arange(27);a=h*angle;u=np.sin(a);w=np.cos(a)
    # The first edge is the old pressure bow behind the moving skirt.
    # Bring the *outer* paint up to it with a single small turned lip.
    inside=g[-1]*[s,1,1]
    inside[0,1]=2034.12
    inside[:,2]+=np.where(h==0,0.,.1)
    # The first four knots sweep more sharply than the upper arch.
    # Keep their land immediately behind the opening, clear of the
    # outward-moving skirt during the first degrees of rotation.
    lift=5.62+2.5*ease(1.-h/4.)
    q=inside+panel(s*w*lift,u*lift,2.45+1.7*ease(h/6.))
    q[0]=out[16]
    # Use interior support at the edge of the first skirt radius.
    q[0,2]=out[16,2]
    outer=spine
    direction=[s,1.,0.]
    from heel51 import stations
    curve,ns=stations()
    curve=curve*[s,1.,1.]
    q[:5]=curve[[0,7,8,9,10]]
    q=np.vstack([curve[:7],q[1:]])
    radius=curve+panel(-s*.74,0,0)+ns*.58
    back=curve+panel(-s*11.8,0,0)+ns*.42
    foot=back-ns*8.5
    # End on the incoming pressure land. Use the actual lower bow as
    # backing, and carry its return all the way to the rail's inner foot.
    foot[7:]=inside[1:5]
    foot[7,2]=6039.9
    foot[8,2]=6047.
    foot[9,2]=6062.
    paint=[quad(curve,radius,7,direction),
           quad(radius,foot,7,direction),
           quad(inside[4:],np.vstack([radius[-1],q[11:]]),7,direction),
           triangle(q[10],radius[-1],q[11],7,direction)]
    def uv(p):return np.c_[fore(p[:,2]),316.4-294.4*h/26]
    sheet,ids=quad(q[6:],outer,k,direction,uv=(uv(q[6:]),uv(outer)))
    # The first course follows all the knots in the coaming edge.
    # Triangulate it as a strip with both intermediate rail stations.
    v=np.vstack([q[:8],out[17:19],outer[:2]])
    f=np.array([[j,8,j+1] for j in range(7)]+[[8,9,7],[9,11,7],[9,10,11]])
    indices=(q[:8,1]-q[0,1])/(q[7,1]-q[0,1])
    uv0=np.vstack([np.c_[fore(q[:8,2]),316.4-(294.4/26.)*indices],
                   np.c_[fore(out[17:19,2]),[316.4,316.4]],uv(outer)[:2]])
    if normals(v[f])[:,0].mean()*s<0:f=f[:,::-1]
    patch=np.zeros((len(f),3,12))
    patch[:,:,:3]=v[f]
    patch[:,:,6:8]=uv0[f]/4096.
    sheet=np.vstack([patch,sheet[2:]])
    sheet=smooth(sheet)
    paint.append((sheet,np.full(len(sheet),k,np.int32)))
    return paint

def inside(folder):
    t,m=read(folder,'Fittings')
    found=0
    lands=0
    for ids in pieces(t):
        if len(ids)==90 and t[ids,:,2].min()<4840.1 and t[ids,:,2].max()>6144.9:
            q=t[ids].copy()
            x,y,d=np.moveaxis(q[:,:,:3],-1,0)
            # Hide the forward ends of both inner longerons under the
            # narrower footprint. Stop well short of the opening seal.
            k=ease((5059.9-d)/191.)
            q[:,:,0]-=np.sign(x)*13.*k
            q[:,:,1]-=11.9*k
            t[ids]=q
            lands+=1
        if len(ids)!=648 or abs(t[ids,:,2].mean()-5090)>21:continue
        q=t[ids].copy()
        x,y,d=np.moveaxis(q[:,:,:3],-1,0)
        l=np.clip((5120.-d)/60.,0,1.)
        # Carry the rolled dark channel aft with the windshield.
        # The heel and aft station retain their interface at 5120.
        q[:,:,0]+=.19*l*x/441.
        q[:,:,1]+=l*(1.85+18.75*np.maximum(0,(y-1960.)/397.))
        q[:,:,2]+=l*32.-.93*(1.-l)
        row=abs(d-5092)<.01
        # Preserve the exact join against the new pane. The other
        # courses remain inside the sight opening.
        ang=np.arcsin(np.clip(x/441.19,-1.,1.))
        contact=row&(abs((x/441.19)**2+((y-1961.85)/(2377.6-1961.85))**2-1.)<.0001)&(y>1961.)
        a=np.rint(ang[contact]/angle)
        q[contact,:3]=arc(a,1.)
        assert contact.sum()>=52
        clean=m[ids]
        clean[np.isin(clean,[6,11,15])]=7
        m[ids]=clean
        t[ids]=q
        found+=1
    assert found==1 and lands==2,(found,lands)
    save(folder,'Fittings',t,m)
