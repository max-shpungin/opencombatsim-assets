# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""1986 aircraft 49. Procedural airframe plates, restrained lacquer and local wear."""
import math
import sys
from pathlib import Path
import random
from PIL import Image,ImageFilter
import numpy as np
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parents[2]/'tools'/'blender'),str(HERE.parent)]
from f5e_exterior import paint,wing_paint
from f5e_exterior.paint import Draft,relief
from whole_aircraft.scheme import alconbury,ramp,band
from closure import metal
from underside.laps import spine
sys.path.append(str(HERE.parent/'v8'))
from patina import equipment
from ocs_mil_std.pbr_bake import verify_normal_concavity


class Press:
    """Flush rows and cover fasteners follow their actual local UV scales."""
    def __init__(self,p,c,r,o):
        self.layers=(p,c,r,o)
        self.p,self.c,self.r,self.o=self.layers
        self.random=random.Random(1549)

    def head(self,x,y,r,h=1.,quarter=False):
        q=self.random
        box=x-r,y-h*r,x+r,y+h*r
        self.c.ellipse(box,39,outline=q.randint(151,213),width=.82 if not quarter else 1.13)
        self.r.arc(box,40,134,q.randrange(84,154),.65)
        if quarter:
            t=q.random()*math.pi
            dx,dy=.68*r*math.cos(t),.68*r*h*math.sin(t)
            self.c.line([(x-dx,y-dy),(x+dx,y+dy)],223,1.1)

    def run(self,path,step=0,shift=5.,aspect=1.,rad=1.45,strength=175,width=1.1):
        self.c.line(path,strength,width)
        self.r.line([(x+1.2,y+1.2) for x,y in path],min(88,strength//2),.74)
        if not step:return
        for (x,y),(a,b) in zip(path,path[1:]):
            dx,dy=a-x,(b-y)/aspect
            length=math.hypot(dx,dy)
            n=int(length/step)
            for j in range(n):
                f=(j+.5)/n
                self.head(x+f*dx-dy*shift/length,y+aspect*(f*dy+dx*shift/length),rad,aspect)

    def wash(self,x,y,l,w,n=7,k=60):
        q=self.random
        for j in range(n):
            u=x+q.uniform(-2,3)
            v=y+q.uniform(-w,w)
            self.o.polygon([(u,v),(u+q.uniform(.25,1.)*l,v+q.uniform(-1,4)),
                           (u,v+q.uniform(.74,3.4))],q.randint(int(k*.28),k))

    def cover(self,path,centres,shade=124,aspect=1.,rad=2.45):
        for sheet,k in zip(self.layers,(shade,0,0,0)):
            sheet.polygon(path,k)
        self.run(path+path[:1],strength=206,width=1.4)
        for x,y in centres:self.head(x,y,rad,aspect,True)


def plating(p,c,r,o):
    """Draft against the project forebody, aft body, fin and stabilator islands."""
    w=Press(p,c,r,o)
    for panel,k in zip(w.layers,(128,0,0,0)):
        panel.rectangle((0,0,4095,4095),k)
    # Keep only the approved canopy lap, dedicated islands and trough.
    # Produce the remaining skins in one order-aware process after this pass.
    spine(p,c,r,o)

class Skin:
    """Finish callbacks for the original P-12d gun and canopy atlas generator."""
    JACKET=metal.JACKET

    def enamel(self,surface,groove,edge,stain):
        stain[:1318,:3755]=0
        stain[1358:2663,:3601]=0
        metal.enamel(surface,groove,edge,stain)
        self.plate=surface
        self.stain=stain
        # Do not stretch the fastener motif around a compound D turn.
        rect=np.s_[3460:4040,3568:4050]
        y,x=np.mgrid[rect]
        seams=band(x-3703,1.14)*ramp(y,3496,3564)*ramp(y,4000,3964)
        returns=band(y-3644,1.)*ramp(x,3628,3664)+band(y-3890,.99)*ramp(x,3624,3672)
        groove[rect]=.28*seams+.23*returns
        edge[rect]=.12*band(x-3705,1.4)
        stain[rect]=.13*band(y-3689,82.)*band(x-3900,121.)
        # A few lines along the splitter, avoiding oblique UV stretch.
        for x0 in (3809,3899,3993):
            slot=np.s_[2862:3360,x0-5:x0+6]
            groove[slot]*=.57
            edge[slot]*=.62

    def livery(self,grain,mist,groove):
        self.grain=grain
        # Keep the weather from concealing the roll of the airframe.
        overlay=alconbury(grain,mist*.142,groove,jacket=metal.jacket)
        # Old fin repairs are obsolete after redrawing the riveting.
        return [p for p in overlay if p[0]==self.JACKET or p[0][0].start==6]

    def inlet_finish(self,ch,name,i,tile,depth,shade,groove,edge,lip):
        for r in (np.s_[4:1319,687:3756],np.s_[1358:2670,5:4066],
                  np.s_[2792:4090,6:3567]):
            p,g,e,d=self.plate[r],groove[r],edge[r],self.stain[r]
            # Thin colour at high spots and broken reflectivity in the
            # access zones. Painted sheets are predominantly dielectric.
            if name=='Alloy':
                ch[r]=[169.,181.,191.][i]+p*1.23+1.3*self.grain[r]-98*g+23*e-d*(85+i*5)
            elif i==0:ch[r]=249-91*g-38*d
            elif i==1:ch[r]=127-p*3.81-28*e+72*d+19*g+2.01*self.grain[r]
            else:ch[r]=29+99*e+1.42*p-9*g+3*d
        # Reserve only the actual inner face for the soft axial darkening.
        # The P12d perforations continue across the plane change.
        across=np.clip((np.arange(3780,4040)-3780)/250,0,1)
        for r,t in ((tile,depth),(np.s_[2800:3420,3780:4040],.09+.34*across)):
            fall=ramp(t,.021,.99)
            relief=groove[r]
            if name=='Alloy':
                bias=191 if r==tile else 187
                ch[r]=(bias+(i-1)*8-68*relief+23*edge[r]+.83*self.grain[r])*(1-.775*fall)
            elif i==0:ch[r]=249-164*fall-42*relief
            elif i==1:ch[r]=123+65*fall-13*edge[r]
            else:ch[r]=48-24*fall+16*edge[r]


def wings(folder):
    verify_normal_concavity()
    n=4096
    p,c,r,o=[Draft('L',(n,n),k) for k in (128,0,0,0)]
    drawing=Press(p,c,r,o)
    # Measured sweep of the canopy flange at 27 mm intervals on the hoop.
    # No shell vertices move. Flush fasteners, the fixed-width gasket and
    # the access plate relief fit inside the two fold radii in reference 13.
    hoop=lambda u,y:(24+u*1.5,784+(y-970)*1.5)
    fore=(1330,1330,1330,1330,1330,1331,1331,1332,1333,1335,1337,1340,1344,
          1349,1354,1360,1367,1375,1383,1392,1401,1410,1418,1426)
    aft=(1022,1022,1024,1028,1032,1038,1045,1054,1064,1074,1086,1100,1114,
          1129,1146,1163,1181,1200,1220,1241,1262,1283,1304,1323)
    for values,k,j in ((fore,-12,0),(aft,12,1)):
        edgepoints=[hoop(27*i,y+k*.16) for i,y in enumerate(values)]
        drawing.run(edgepoints,0,0,rad=0,strength=102 if not j else 79,width=1.32)
        if j:continue  # The aft row already has turned heads in the mesh.
        for u in range(12,609,34):
            y=np.interp(u,np.arange(len(values))*27,values)
            drawing.head(*hoop(u,y+k),5.9 if not j else 4.,1.,j==0)
    plate=[(334,1165),(367,1185),(482,1260),(491,1273),(491,1348),(478,1356),
           (336,1313),(326,1304),(326,1174)]
    panel=[hoop(*q) for q in plate]
    p.polygon(panel,124)
    drawing.run(panel+[panel[0]],0,strength=193,width=2.)
    for a,b in ((335,1179),(371,1201),(422,1234),(479,1270),(481,1301),(481,1340),
                (435,1332),(384,1318),(337,1301),(336,1268),(336,1227)):
        drawing.head(*hoop(a,b),4.36,1.,True)
    clean=o.image.crop((0,0,8192,2472)).resize((1760,1236),Image.Resampling.LANCZOS)
    port=stbd=np.zeros((1096,n),dtype=np.float32)
    # Use spare atlas space under the outboard leading edge for
    # the unwalked underside, recorded before traffic scuffs.
    panel,cut,wear,oil=[s.resolve() for s in drawing.layers]
    g=np.asarray(cut,dtype=np.float32)/255
    e=np.asarray(wear,dtype=np.float32)/255
    s=np.asarray(oil.filter(ImageFilter.GaussianBlur(1.27)),dtype=np.float32)/255
    v=np.asarray(panel,dtype=np.float32)-128.
    grain=np.random.default_rng(49).standard_normal(v.shape,dtype=np.float32)
    xx=np.arange(n,dtype=np.float32)
    yy=xx[:,None]
    t0=t1=np.zeros_like(port)
    abrasion=.29*s
    abrasion[:1096]+=t0
    s[:1096]+=port
    shade=v*1.32+1.29*grain-104*g+17*e-84*s-16*abrasion
    # The bow is satin lacquer on a harder formed substrate.
    rim=np.s_[760:1554,0:1118]
    shade[rim]+=6.
    for key,fields in [('Color',(169+shade,181+shade,191+shade)),
                       ('ORM',(249-91*g-38*s,124-2.51*v-23*e+37*s+32*abrasion+grain*2,
                               29+95*e-9*g+11*abrasion))]:
        out=np.stack(fields,axis=-1).clip(0,255).astype(np.uint8)
        if key=='ORM':
            out[rim]=np.clip(out[rim].astype(np.float32)+[0.,-11.,35.],0,255)
        root=np.s_[0:1236,:]
        dirt=np.asarray(clean,dtype=np.float32)/255
        base=Image.fromarray(out)
        if key=='Color':
            region=shade[root]+84*s[root]+16*abrasion[root]
            buf=[169+region,181+region,191+region]
        else:
            buf=[249-91*g[root],124-2.51*v[root]-23*e[root]+grain[root]*2,29+95*e[root]-9*g[root]]
        shape=Image.fromarray(np.stack(buf,2).clip(0,255).astype(np.uint8)).resize((1760,1236),Image.Resampling.LANCZOS)
        trim=np.asarray(shape,dtype=np.float32)+dirt[:,:,None]*np.array([-57]*3 if key=='Color' else [-38,37,0])
        base.paste(Image.fromarray(trim.clip(0,255).astype(np.uint8)),(12,2770))
        face=out[:1096].astype(np.float32)
        dw,dt=stbd-port,t1-t0
        if key=='Color':
            face+=(-84*dw-16*dt)[:,:,None]
        else:
            face+=np.dstack([-38*dw,37*dw+32*dt,11*dt])
        right=Image.fromarray(face.clip(0,255).astype(np.uint8))
        base.paste(right.resize((2048,1096),Image.Resampling.LANCZOS),(16,1560))
        base.save(folder/('Wing'+key+'.jpg'),quality=94,optimize=True,subsampling=0)
    bump=-.365*g+.064*e+.0072*abrasion
    bump[2770:4006,12:1772]=np.asarray(Image.fromarray(-.365*g[:1236]+.064*e[:1236]).resize(
                          (1760,1236),Image.Resampling.LANCZOS))
    bump[1560:2656,16:2064]=np.asarray(Image.fromarray(bump[:1096]+.0072*(t1-t0)).resize(
                          (2048,1096),Image.Resampling.LANCZOS))
    relief(folder/'WingNormal.png',bump,.93)


def lettering(folder):
    from ocs_mil_std.typography import MS33558_GLYPHS
    from PIL import ImageDraw
    # Restore real word spacing on the narrow fuselage title. The two
    # stops occupy a fraction of a capital. Hold the project stroke font.
    path=folder/'Numbers.png'
    ink=Image.open(path).convert('RGBA')
    box=paint.ART['service']
    x,y,w,h=box
    letters='U.S. AIR FORCE'
    s=3
    patch=Image.new('RGBA',(w*s,h*s))
    pen=ImageDraw.Draw(patch)
    widths=[.36 if k=='.' else .52 if k==' ' else .70 if k=='I' else 1 for k in letters]
    cap=h*.76*s
    unit=w*.95*s/sum(widths)
    u=.016*w*s
    for k,advance in zip(letters,widths):
        if k=='.':
            pen.ellipse((u,h*.75*s,u+.255*unit,h*.75*s+.255*unit),(18,24,33,255))
        elif k!=' ':
            for pathpoints in MS33558_GLYPHS[k]:
                pts=[(u+unit*(advance*.5+(a-3)/8.5),h*.11*s+cap*(1-b/8)) for a,b in pathpoints]
                pen.line(pts,fill=(18,24,33,255),width=round(cap*.143),joint='curve')
        u+=advance*unit
    ink.paste(patch.resize((w,h),Image.Resampling.LANCZOS),(x,y))
    ink.save(path,optimize=True)
    # The stencil band above the starboard emergency panel on 49 is
    # dark. Keep the inscription and high contrast in the exterior read.
    path=folder/'Transfers.png'
    ink=Image.open(path).convert('RGBA')
    x,y,w,h=paint.ART['data']
    field=Image.new('RGBA',(w,h),(24,28,33,254))
    text=ink.crop((x,y,x+w,y+h)).getchannel('A')
    field.paste((214,212,198,255),(13,10,w-13,h-10),text.resize((w-26,h-20)))
    ink.paste(field,(x,y))
    ink.save(path,optimize=True)


def build(folder):
    folder.mkdir(exist_ok=True,parents=True)
    paint.SERVICE_LABELS=()
    paint.transfers(folder,lettering=True)
    lettering(folder)
    if '--wings' not in sys.argv:
        finish=Skin()
        paint.weather(folder,lettering=True,gun_doors=True,livery=finish.livery,spine=plating,detailing=finish)
        del finish
    wings(folder)
    import door_stock
    original=door_stock.prepare
    def prepare(col,orm,nrm):
        original(col,orm,nrm)
        # Suppress the colour block across the strut door's folded
        # outer corners, retaining the true section and web attachments.
        j,i=1417,851
        y,x=np.mgrid[-8:316,-8:470]/456.
        sel=np.s_[j-8:j+316,i-8:i+470]
        change=np.where(x<.351,-1.9,np.where(x<.541,-.4,1.3))
        col[sel]-=change[:,:,None]
        orm[sel][:,:,1]-=1.76*change
    door_stock.prepare=prepare
    equipment(folder)


if __name__=='__main__':
    build(HERE/'_renders'/'maps' if len(sys.argv)<2 else Path(sys.argv[1]))
