"""Northrop improved seat, Fig 1-70. Stations in eye-relative Blender millimetres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, pi, tau, radians, sqrt, hypot, exp
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from . import DESIGN_EYE_FRONT_M, DESIGN_EYE_REAR_M, SEAT_SRP_FRONT_M
from ocs_loft import loft_station_profiles
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.controls import stamp_ocs_control_extras
from ocs_mil_std.typography import draw_ms33558_text
from ocs_mil_std.pbr_bake import (heightfield_to_opengl_normal_rgb8, pack_orm_rgb8,
                                  verify_normal_concavity, write_rgb8_png)

X, Y, Z = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
SRP = Vector(SEAT_SRP_FRONT_M)*1000
BAT = load_mil_std_specs()['switches_mil_s_3950']['ms24523_bat_toggle']
# Tiles have replicated gutters, independent of physical edge wear.
PAD = 16
TILES = {
    'nomex': (0,0,1024,1024), 'black': (1024,0,512,1024), 'gull': (1536,0,512,1024),
    'hide': (0,1024,640,512), 'web': (640,1024,384,1024),
    'steel': (1024,1024,512,384), 'knurl': (1024,1408,512,128), 'hose': (1536,1024,512,512),
    'stripe': (0,1536,640,192), 'danger': (0,1728,320,320), 'lock': (320,1728,320,320),
    'adjust': (1024,1536,384,512), 'plate': (1408,1536,640,272),
    'screw': (1408,1808,160,160), 'stud': (1568,1808,160,160),
    'bronze': (1728,1808,320,240), 'welt': (1408,1968,320,80),
}
INSTALLED = {'data':(1408,1536,432,272),'phenolic':(1840,1536,208,272)}
# sRGB, roughness, metal fraction
COAT = {
    'nomex': ((111,109,76),.86,0), 'black': ((38,41,44),.62,.09),
    'gull': ((90,96,101),.62,.08), 'steel': ((168,173,176),.31,.84),
    'hide': ((31,33,38),.52,.015), 'web': ((110,121,103),.79,0),
    'knurl': ((77,83,87),.39,.68),
    'hose': ((54,67,58),.56,0), 'bronze': ((158,130,78),.36,.77),
    'stripe': ((238,176,29),.47,.04), 'welt': ((51,51,45),.73,0),
}


def paint(key, w, h,installed=False):
    """All artwork is analytic. Repeat a short thread draft and a longer
    mottled finish to keep the lossless maps inexpensive in both stations."""
    y,x = np.indices((h,w),dtype='f')
    u,v = (x+.5)/w, (y+.5)/h
    rgb,rough,metal = COAT.get(key,((27,30,33),.62,.04))
    if installed:
        # Guarded tones between the pale sage and darker olive survivor
        # sets in 31–35. Keep the leatherette roll close to charcoal.
        rgb={'nomex':(130,126,104),'web':(138,150,132),'hide':(35,38,44),
             'hose':(48,62,56)}.get(key,rgb)
    field = np.zeros_like(x)
    ao = field+1
    relief = field.copy()
    color = field[:,:,None]+np.array(rgb,dtype='f')
    rng = np.random.default_rng(170)
    # Continuous, periodic 3-scale milling and enamel grain.
    def noise(n, scale):
        grid = rng.standard_normal((n,n)).astype('f')
        a,b = x/scale,y/scale
        i,j = a.astype(int),b.astype(int)
        def tap(d):
            return grid[(j+d)%n,i%n]*(1-(a-i))+grid[(j+d)%n,(i+1)%n]*(a-i)
        return tap(0)*(1-(b-j))+tap(1)*(b-j)

    if key=='phenolic':
        # Polished black lever ball, visibly distinct from the pad hide.
        color[:]=(26,30,36)
        rough=.285
        field=np.rint(noise(8,4)*1.62)
        relief=.004*field
    elif key in ('nomex','web','hide','welt'):
        if key=='nomex':
            # The thread draft is continuous. Tension and compression are in the loft.
            warp,fill = np.cos(tau*x/4),np.cos(tau*y/4)
            twill = np.cos(tau*(x-y)/8)
            yarn = (warp+fill)*.46+.33*twill
            field = np.round(yarn*11+noise(4,12)*2)*1.
            relief = yarn*.12
            if installed:
                # Match the developed crown below. The two pressure
                # ridges and short gathers die out before the guards.
                left=(u-.5)*410
                fore=(.5-v)*410+110
                dx=abs(left)
                padding=np.clip(1.-((fore-75)/143)**2-((dx-80)/101)**2,0.,1.)
                rolled=np.clip(1.-((fore-166)/44)**2-((dx-96)/45)**2,0.,1.)
                theta=dx-86+.63*(fore-186)
                gather=(np.exp(-((theta-1)/2.36)**2)+
                        .46*np.exp(-((theta+13)/3.61)**2))*rolled
                field-=np.round(4*padding+10*gather)
                relief-=np.round(35*gather)/32
                ao-=np.round(gather*3)*.043
                rough=.838-.025*np.round(2*padding)+.018*np.round(yarn)
            else:
                ao -= .17*np.exp(-((v-.075)/.135)**2)
        elif key=='web':
            braid = np.cos(tau*x/6)+.6*np.cos(tau*(x+y)/12)+.4*np.sin(tau*y/4)
            relief = braid*.08
            field = np.round(8*braid+3*np.cos(tau*x/30))
            edge = np.minimum(u,1-u)
            field -= 35*(edge<.052)
            seam = (np.abs(edge-.091)<.007)&(y%26<17)
            field += seam*55
            relief += .15*seam
            # Reserve the last 14% of the web tile for a lockstitched box-X.
            a,c = abs(u-.5)*33,abs(v-.926)*96
            def thread(dist,along):
                return np.clip(1.3-abs(dist)*5,0,1)*np.clip(3.9-abs(along%2.5-1.25)*4,0,1)
            box = np.maximum(thread(c-4.7,a)*(a<12.9),thread(a-12.8,c)*(c<4.8))
            box = np.maximum(box,thread(c-a*.367,a*1.066)*(a<12.8))
            field += 65*box
            relief += .28*box
            if installed:
                # Twin bound edges over the face weave. The upper
                # float of each pick rubs smoother than the valley.
                floaters=np.round(braid*2)
                binding=np.clip(1-abs(edge-.068)*105,0.,1.)
                field+=np.rint(13*binding+17*seam)
                relief+=binding*.176
                rough=.737-.014*floaters-.059*binding+.046*seam
                ao-=.082*(edge<.048)+.061*(braid<-.79)
        elif key=='hide':
            grain = np.round(noise(12,2)*1.6)
            field = grain+np.rint(1.5*noise(3,8))
            relief = grain*.016
            if installed:
                # Embossed vinyl. A shallow pore is duller than the
                # smooth land surrounding it. Keep the cut seams sharp.
                pores=np.maximum(0.,-grain-1.5)
                rough=.438+.021*pores-.008*field
                relief-=.022*pores
                field=field-np.round(1.5*pores)
        else:
            # Two separately guarded rows with the thread set in a sunken
            # channel. The top half is leather, the bottom is olive canvas.
            leather = v<.5
            color[leather] = (32,34,38)
            color[~leather] = (81,81,56)
            t = (v%0.5-.25)*h
            slot = np.exp(-(t/4.3)**2)
            dx = np.maximum(0,abs((x+.5)%12-6)-2.65)
            thread = np.clip(1.8-np.hypot(dx,t),0,1)
            field = -6*slot+thread*np.where(leather,46,49)
            color[~leather,2] -= thread[~leather]*10
            relief = .21*np.cos(t*.24)-.66*slot+.41*thread
            ao -= .26*slot*(1-.8*thread)
    elif key in ('gull','black','steel','bronze'):
        satin = key in ('steel','bronze')
        grain = np.rint(noise(8,4)*1.5+1.75*noise(4,8))
        field = grain + (np.round(3*np.cos(y*2.4)) if satin else 0)
        # Sparse directional abrasions away from UV boundaries.
        for i in range(46):
            a,b = rng.uniform(.05,.95,2)
            length = rng.uniform(4,35)
            streak = np.maximum(0,1-abs(x-w*a)/length)*np.maximum(
                0,1-abs(y-h*b+(x-w*a)*rng.uniform(-.65,.65)))
            field += np.rint(streak*34)
            relief -= streak*.08
        rough = rough+np.rint(grain*.45)*.015
        relief += np.rint(noise(4,4)*1.15)*.012
    elif key=='stripe':
        # Four whole turns around the grip. Integrate the sloping paint
        # edge over a texel to suppress stairsteps at macro magnification.
        band = (x-y*384/(h-1))%96
        coverage = np.clip(.5+(13-np.abs(band-48))/2.7,0,1)
        color += coverage[:,:,None]*(np.array([26,25,23])-color)
        relief = .035*np.cos(tau*y/8)
        field = np.rint(noise(8,8)*3)
    elif key=='knurl':
        crown = np.minimum(1,np.minimum(v,1-v)*10)
        cuts = np.minimum(np.cos(tau*(x+y*.6)/8),np.cos(tau*(x-y*.6)/8))
        relief = crown*(1.4+.63*cuts)
        field = crown*(9+13*cuts)-12
        ao -= .18*(1-crown)
    elif key=='hose':
        ridge = np.cos(tau*y*16/h)
        field = 11*ridge+1.7*np.cos(tau*x/6)
        relief = 2.1*ridge
        ao = .83+.17*ridge
        if installed:
            # Keep all sixteen corrugations. Round the contact ridge,
            # pinch the return and carry a slight fabric relief around
            # the rubber jacket, sharing phase across both swages.
            crown=.5+.5*ridge
            fiber=np.cos(tau*x/6)*np.sin(tau*y/6)
            rough=.691-.196*crown+.013*fiber
            relief=1.96*ridge-.37*np.cos(tau*y*32/h)+.024*fiber
            field+=np.rint(5*crown+2*fiber)
            ao=.69+.31*crown
    elif key in ('stud','screw'):
        r = np.hypot(u-.5,v-.5)*2
        color[:] = (97,102,104) if key=='stud' else (158,163,170)
        lip = np.exp(-((r-.84)/.074)**2)
        field = 14*np.maximum(0,1-r*r)-64*lip
        relief = 5*np.maximum(0,1-(r/.83)**2)-lip*2
        if key=='screw':
            slot = (np.minimum(abs(u-.5),abs(v-.5))<.045)&(r<.55)
            field -= slot*108
            relief -= slot*3
        rough,metal = .39,.67
    else:
        mask = field.copy()
        def text(label, pos, size, tracking=1.02):
            draw_ms33558_text(mask,x-w/2,h/2-y,label,0,h*(.5-pos),size,1,w,h,tracking)
        edge = np.minimum(np.minimum(x,w-1-x),np.minimum(y,h-1-y))
        if key=='danger':
            color[:] = (170,27,24)
            mask[(edge>=7)&(edge<11)] = 1
            text('DANGER',.19,40)
            mask[(y>=87)&(y<=91)&(edge>8)] = 1
            text('WARNING',.425,30)
            text('DROGUE GUN',.615,23)
            text('KEEP CLEAR',.826,22)
        elif key=='plate':
            color[:] = (53,58,60)
            mask[(edge>=9)&(edge<13)] = 1
            text('NORTHROP',.255,46)
            text('IMPROVED SEAT',.53,33)
            mask[(abs(y-163)<2)&(edge>18)] = 1
            text('F-5  /  PILOT ESCAPE SYSTEM',.816,17)
        elif key=='data':
            # A small metal identification tag with an unfilled shop
            # record, not a fictitious serial or an aircraft tail number.
            color[:]=(162,159,145)
            mask[(edge>=6)&(edge<9)]=1
            text('NORTHROP',.167,38)
            text('EJECTION SEAT',.347,21)
            mask[(np.abs(y-h*.462)<1.43)&(edge>=17)]=1
            mask[(np.abs(y-h*.692)<1.43)&(edge>=17)]=1
            mask[(np.abs(x-w*.5)<1.47)&(y>h*.462)&(edge>=17)]=1
            for label,cx,cy in [('PART NO.',.246,.54),('SERIAL NO.',.745,.54),
                                ('DATE',.246,.772),('REWORK',.745,.772)]:
                draw_ms33558_text(mask,x-w/2,h/2-y,label,w*(cx-.5),h*(.5-cy),15.,1,w,h,1.04)
            color+=mask[:,:,None]*(np.array([38,38,37])-color)
            field=np.rint(noise(6,5)*2.3)
            rough,metal=.47,.46
            relief=-mask*.093
            mask.fill(0)
        else:
            mask[(edge>5)&(edge<9)] = 1
            forward,aft=('DOWN','UP') if installed else ('UP','DOWN')
            for label,pos,cap in ([('LOCK',.159,36),('SHOULDER',.408,30),
                                  ('HARNESS',.582,30),('AUTO',.846,36)] if key=='lock'
                                  else [(forward,.167,53),('SEAT',.5,53),(aft,.833,53)]):
                text(label,pos,cap)
            if installed and key=='lock':
                # Two short arrows by the LOCK and AUTO rows, pointing
                # in the physical direction of the handle's two throws.
                dx=np.abs(x-w*.161)
                for dy in (y-.094*h,.91*h-y):
                    mask[((dx<2.08)&(dy>0)&(dy<.144*h))|
                         ((dy>=0)&(dy<.053*h)&(dx<dy*.585))]=1
            else:
                mask[(np.abs(y-h*.296)<1.6)&(edge>w*.12)] = 1
                mask[(np.abs(y-h*.704)<1.6)&(edge>w*.12)] = 1
        color += mask[:,:,None]*(np.array([239,236,220])-color)
        if key!='data':
            relief = -.06*mask if key in ('adjust','lock') else field
    color += field[:,:,None]
    normal = heightfield_to_opengl_normal_rgb8(relief,1.0)
    if key=='nomex':
        normal[:,:,:2] = (normal[:,:,:2].astype('i2')//3*3+1).astype('u1')
    return np.clip(color,0,255).astype('u1'),pack_orm_rgb8(ao,y*0+rough,y*0+metal),normal


def atlas(installed=False):
    name = 'Northrop | Improved seat'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    verify_normal_concavity()
    maps = [np.zeros((2048,2048,3),'u1') for _ in range(3)]
    layout=TILES.copy()
    if installed:
        del layout['plate']
        layout.update(INSTALLED)
    for (key,(x,y,w,h)) in layout.items():
        for dst,src in zip(maps,paint(key,w-2*PAD,h-2*PAD,installed)):
            dst[y:y+h,x:x+w] = np.pad(src,((PAD,PAD),(PAD,PAD),(0,0)),mode='edge')
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    add,link = tree.nodes.new,tree.links.new
    shader = tree.nodes['Principled BSDF'].inputs
    channels = []
    with TemporaryDirectory() as scratch:
        for title,data in zip(('Albedo','ORM','Normal'),maps):
            tex = add('ShaderNodeTexImage')
            path = write_rgb8_png(Path(scratch)/('Northrop_'+title+'.png'),data)
            tex.image = bpy.data.images.load(str(path))
            tex.image.colorspace_settings.name = 'sRGB' if title=='Albedo' else 'Non-Color'
            tex.image.pack()
            channels.append(tex.outputs[0])
    link(channels[0],shader['Base Color'])
    split = add('ShaderNodeSeparateColor')
    link(channels[1],split.inputs[0])
    link(split.outputs[1],shader['Roughness'])
    link(split.outputs[2],shader['Metallic'])
    from io_scene_gltf2.blender.com.material_helpers import create_settings_group
    settings = add('ShaderNodeGroup')
    settings.node_tree = bpy.data.node_groups.get('glTF Material Output') or create_settings_group('glTF Material Output')
    link(split.outputs[0],settings.inputs['Occlusion'])
    bump = add('ShaderNodeNormalMap')
    link(channels[2],bump.inputs['Color'])
    link(bump.outputs[0],shader['Normal'])
    return mat

def uv(key,u,v):
    x,y,w,h = INSTALLED[key] if key in INSTALLED else TILES[key]
    assert -.0001<=u<=1.0001 and -.0001<=v<=1.0001,(key,u,v)
    return ((x+PAD+.5+u*(w-2*PAD-1))/2048,1-(y+h-PAD-.5-v*(h-2*PAD-1))/2048)


def lengths(row):
    steps = [0.]
    for p,q in zip(row,row[1:]+row[:1]):
        steps.append(steps[-1]+(Vector(q)-Vector(p)).length)
    return steps


def inset(poly,d):
    """Parallel inward offset of a CCW section, including re-entrant corners."""
    p = list(map(Vector,poly))
    edges = [(b-a).normalized() for a,b in zip(p,p[1:]+p[:1])]
    for i,v in enumerate(p):
        a,b = edges[i-1],edges[i]
        t = (a+b)*(d/(1+a.dot(b)))
        yield (v.x-t.y,v.y+t.x)


def rounded(w,h,r,n=3):
    return [(a*(w/2-r)+r*cos(t),b*(h/2-r)+r*sin(t))
            for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in [(i+j/n)*pi/2 for j in range(n+1)]]


class Batch:
    """One draw per rigid transform. Face labels survive through BVH testing."""
    def __init__(self, rig, name, pivot=(0,0,0), parent=None, control=None):
        self.rig,self.name,self.parent,self.control = rig,name,parent,control
        self.pivot = Vector(pivot)
        self.points,self.faces,self.info = [],[],[]
        self.tag = name
        self.sewn_returns = 0
        self.selvedges = {}
        self.rollers = []
        self.koch = []
        self.radial = {}
        self.flush = []
        self.res = rig.res
        rig.bodies[name] = self

    def face(self,indices,key,coords,smooth=True):
        self.faces.append(tuple(indices))
        self.info.append((self.tag,smooth,[uv(key,*c) for c in coords]))

    def paint(self,row,key):
        """Project the two cheeks and caps using the same metric chart.

        On the tandem seat, fit the chart to this bracket rather than the
        entire seat. A 0.4 mm rolled edge has real space in the alloy die
        even after the texture coordinates pass through half storage.
        """
        from mathutils.geometry import normal
        pts = [self.points[i] for i in row]
        direction = normal(pts)
        axis = max(range(3),key=lambda i:abs(direction[i]))
        a,b = ((1,2),(0,2),(0,1))[axis]
        _,_,w,h = TILES[key]
        scale = .32 if key=='steel' else .60
        origin = (0,0,-355)
        if self.rig.installed and getattr(self,'chart',None) is not None:
            origin,span = self.chart
            scale = min(7.25 if key=='steel' else 5.75,
                        (w-2*PAD-4)/max(.01,span[a]),
                        (h-2*PAD-4)/max(.01,span[b]))
            assert scale >= (.32 if key=='steel' else .60)
        return [(.5+scale*(p[a]-origin[a])/(w-2*PAD-1),
                 .5+scale*(p[b]-origin[b])/(h-2*PAD-1)) for p in pts]

    def cap(self,row,key,smooth=False):
        if key in ('gull','black','steel'):
            return self.face(row,key,self.paint(row,key),smooth)
        if key=='nomex' and self.rig.installed:
            # Collinear vertices along the pan sides give a zero three-point
            # normal. The underside uses the same X/Y chart as its crown.
            return self.face(row,key,[(.5+self.points[i].x/410,.5+(self.points[i].y-110)/410)
                                      for i in row],smooth)
        pts = [self.points[i] for i in row]
        norm = (pts[1]-pts[0]).cross(pts[-1]-pts[0])
        axis = max(range(3),key=lambda a:abs(norm[a]))
        a,b = ((1,2),(0,2),(0,1))[axis]
        lo,bt = min(p[a] for p in pts),min(p[b] for p in pts)
        w,h = max(p[a] for p in pts)-lo,max(p[b] for p in pts)-bt
        # The port placard reads from forward to aft when viewed from -X.
        coords = [((p[a]-lo)/w,(p[b]-bt)/h) for p in pts]
        if key=='danger':
            coords = [(1-u,v) for u,v in coords]
        self.face(row,key,coords,smooth)

    def loft(self,rows,key,*,bottom=None,top=None,coords=None,sides=None,soft=False,loop=False,open_top=False):
        rings = []
        for row in rows:
            rings.append(list(range(len(self.points),len(self.points)+len(row))))
            self.points.extend(map(Vector,row))
        n = len(rows[0])
        arc = lengths(rows[len(rows)//2])
        if self.rig.installed:
            verts=np.asarray(self.points[rings[0][0]:])
            self.chart = ((verts.max(0)+verts.min(0))*.5,np.ptp(verts,axis=0))
        for j,(a,b) in enumerate(zip(rings,rings[1:]+(rings[:1] if loop else []))):
            tile = sides[j] if sides else key
            for i in range(n):
                k = (i+1)%n
                if coords:
                    tex = coords(i,j)
                elif tile in ('gull','black','steel'):
                    tex = self.paint([a[i],a[k],b[k],b[i]],tile)
                else:
                    u,v = arc[i]/arc[-1],arc[i+1]/arc[-1]
                    t = 1/(len(rows)-1+int(loop))
                    tex = [(u,j*t),(v,j*t),(v,(j+1)*t),(u,(j+1)*t)]
                self.face([a[i],a[k],b[k],b[i]],tile,tex)
        if not loop:
            self.cap(rings[0][::-1],bottom or key,soft)
            if not open_top:
                self.cap(rings[-1],top or key,soft)
        self.chart = None
        return rings

    def lathe(self,p,axis,rz,key='steel',n=None,top=None,sides=None):
        n = n or self.res(20,16)
        if self.rig.installed and self.tag in ('oxygen','anti G','Adel clamp','catapult','drogue actuator'):
            n = min(n,10)
        if self.rig.installed and self.name=='EjectionSeat':
            # Secondary stationary stud heads and stamped washers only.
            # Leave the through-shafts and every moving journal intact.
            if self.tag in ('link stud','fairlead') or (
                    self.tag in ('grip spindle l','grip spindle r') and len(rz)==3):
                n=min(n,10)
        axis = axis.normalized()
        q = Z.rotation_difference(axis)
        rays = [q@Vector((cos(i*tau/n),sin(i*tau/n),0)) for i in range(n)]
        first = len(self.info)
        self.loft([[Vector(p)+axis*z+rad*r for rad in rays] for r,z in rz],key,
                  top=top,sides=sides)
        if n==6:
            for i in range(first,len(self.info)):
                tag,_,coords = self.info[i]
                self.info[i] = (tag,False,coords)

    def peg(self,p,axis,r,d,key='steel',n=None):
        self.lathe(p,axis,[(r,0),(r,d)],key,n)

    def verify_heads(self):
        """Check contact with the actual flat plate at every rim knot."""
        from mathutils.bvhtree import BVHTree
        if not self.flush:
            return 0
        verts = np.array(self.points)
        ordinary = np.ones(len(verts),bool)
        for start,n,*_ in self.flush:
            ordinary[start:start+n+1] = False
        polys = [f for f in self.faces if ordinary[f[0]]]
        support = BVHTree.FromPolygons(verts,polys)
        for start,n,p,axis,r in self.flush:
            for i in range(start+1,start+n+1):
                v = self.points[i]
                assert abs((v-p).dot(axis)+.036)<.00015
                rim = (v-p+axis*.036)/1.08
                assert abs(rim.length-r)<.0001
                hit = support.ray_cast(p+rim+axis*.1,-axis,.2)[0]
                assert hit is not None and (hit-p-rim).length<.001,(self.tag,start,v,hit)
        return len(self.flush)

    def countersunk(self,p,axis,r,n):
        """Finish the head against a planar mounting plate.

        The contact circle stays at r on the mounting plane. Continue
        the crown into a flat back 0.036 mm inside the plate. Retain
        a watertight part until the independent solid-coverage check.
        """
        p,normal = Vector(p),axis.normalized()
        turn = Z.rotation_difference(normal)
        depth,lift = .036,.45
        span = (lift+depth)/lift
        centre = len(self.points)
        self.flush.append((centre,n,p,normal,r))
        self.points.append(p+normal*lift)
        tex = [(.5,.5)]
        for i in range(n):
            a = tau*i/n
            x,y = cos(a),sin(a)
            self.points.append(p+turn@Vector((r*x*span,r*y*span,-depth)))
            tex.append((.5+.5*x,.5+.5*y))
        # Keep the 0.84-radius groove on the visible side of the
        # intersection and the entire head inside its padded UV tile.
        assert .84*span<.91
        for i in range(n):
            ids = [0,i+1,(i+1)%n+1]
            self.face([centre+k for k in ids],'screw',[tex[k] for k in ids])
        self.face(list(range(centre+n,centre,-1)),'screw',tex[:0:-1],False)

    def stud(self,p,axis,r=4,key='stud'):
        if key=='screw':
            # The painted annulus and recessed drive are in the normal map.
            # Taper the buried shank to one point inside the mating face.
            q = Z.rotation_difference(axis)
            first = len(self.points)
            if self.tag in ('catapult','catapult channels','bucket'):
                n = 8
            else:
                n = self.res(10,8) if r<=3.7 else self.res(12,10)
            if (self.rig.installed and not self.rig.hero and self.tag in (
                    'bucket','catapult','warning','breaker screws','service casting',
                    'rear yoke','drogue actuator','suit clamp','oxygen','Adel clamp',
                    'manual latch pin','Legbrace spindle','EjectionSeat_braces')):
                return self.countersunk(p,axis,r,n)
            self.points.append(Vector(p)-axis*.62)
            for i in range(n):
                a = i*tau/n
                self.points.append(Vector(p)+q@Vector((r*cos(a),r*sin(a),.24)))
            self.cap(list(range(first+1,first+1+n)),key)
            for i in range(n):
                self.face([first,first+1+(i+1)%n,first+1+i],'black',
                          [(.5,.25),((i+1)/n,.75),(i/n,.75)])
            return
        # A shallow convex lens, countersunk rim and normal-baked crown.
        n = self.res(8,7)
        q = Z.rotation_difference(axis)
        start = len(self.points)
        self.points.extend([Vector(p)+axis*.9,Vector(p)-axis*.83])
        for i in range(n):
            a = i*tau/n
            self.points.append(Vector(p)+q@Vector((r*cos(a),r*sin(a),-.09)))
        for i in range(n):
            a,d = i*tau/n,(i+1)*tau/n
            tex = [(.5,.5),(.5+.5*cos(a),.5+.5*sin(a)),(.5+.5*cos(d),.5+.5*sin(d))]
            j,k = start+2+i,start+2+(i+1)%n
            self.face([start,j,k],key,tex)
            self.face([start+1,k,j],key,tex[::-1])

    def panel(self,c,u,v,poly,depth,key='gull',bevel=0,*,top=None):
        """Place a panel from its outer face. u cross v points outwards."""
        c,n = Vector(c),u.cross(v)
        if self.rig.installed and self.tag in ('catapult','arm gasket'):
            bevel = 0
        cuts = [(0,depth),(0,0)] if not bevel else [
            (0,depth),(0,bevel),(bevel,0)]
        self.loft([[c+x*u+y*v-z*n for x,y in inset(poly,d)] for d,z in cuts],
                  key,top=top)

    def pad(self,c,u,v,w,h,r,d,key='gull',bevel=0,top=None):
        # Keep small secondary flanges simple, reserving the curved lands
        # for moving hardware, collars and upholstery.
        simple = ('catapult','catapult channels','bucket','harness guides','Adel clamp',
                  'control housing','warning','grip cradle','Koch releases','hip')
        n = 1 if self.tag in simple or self.tag.startswith('ejection_handgrip') else self.res(2,1)
        if self.tag in ('bucket','grip cradle','hip'):
            n = 4
        self.panel(c,u,v,rounded(w,h,r,n),d,key,bevel,top=top)

    def finish(self):
        root = self.parent is None
        name = self.name+'_'+self.rig.suffix
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(p-self.pivot)*.001 for p in self.points],[],self.faces)
        mesh.materials.append(self.rig.material)
        layer = mesh.uv_layers.new(name='Northrop')
        labels = mesh.attributes.new('seat_part','INT','FACE')
        self.parts = list(dict.fromkeys(tag for tag,_,_ in self.info))
        for f,(tag,smooth,tex) in zip(mesh.polygons,self.info):
            f.use_smooth = smooth
            labels.data[f.index].value = self.parts.index(tag)
            for j,coord in zip(f.loop_indices,tex):
                layer.data[j].uv = coord
        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert all(e.is_manifold for e in bm.edges),name
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.normal_update()
        part = bm.faces.layers.int['seat_part']
        hard = {'bucket','back ribs','grip cradle','hip','canister'}
        for e in bm.edges:
            tag = self.parts[e.link_faces[0][part]]
            crease = 35 if tag in hard else (70 if tag.endswith('webbing') else 57)
            if tag=='breaker blades' and self.rig.installed:
                # Avoid discontinuities between successive sections of
                # the grind. Keep the boundary to the dark cheek sharp.
                a,d=(all(v.index in self.ground_edges for v in f.verts) for f in e.link_faces)
                if a!=d:e.smooth=False
            if e.calc_face_angle()>radians(crease):
                e.smooth = False
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        if self.selvedges or self.radial:
            # A narrow flat weave has broad faces and 2.4 mm woven
            # edges. Bend the shading through the rounded selvedge,
            # keeping the sewn junction and the cut end flat.
            normals=[Vector() for _ in mesh.loops]
            for loop in mesh.loops:
                if loop.vertex_index in self.radial:
                    normal=self.radial[loop.vertex_index]
                    if mesh.corner_normals[loop.index].vector.dot(normal)>.68:
                        normals[loop.index]=normal
                edge=self.selvedges.get(loop.vertex_index)
                if edge is None:continue
                face=mesh.corner_normals[loop.index].vector
                across,out=edge
                if face.dot(out)>.83:
                    normals[loop.index]=(face+.23*across).normalized()
                elif face.dot(across)>.85:
                    normals[loop.index]=(face+.55*out).normalized()
            mesh.normals_split_custom_set(normals)
        self.obj = obj = bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = self.rig.parent if root else self.parent.obj
        obj.location = self.rig.offset+self.pivot*.001 if root else (self.pivot-self.parent.pivot)*.001
        if self.control:
            kind,deg,profile,stops = self.control
            stamp_ocs_control_extras(obj,self.rig.suffix.lower()+'_'+self.name,
                                     kind,self.rig.seat,getattr(self,'axis','x'),deg,stops,profile)
            for attr,field in (('legend','ocs_legend'),('peer','ocs_linked_control'),
                               ('catch','ocs_release_catch'),('rest','ocs_shape_rest'),
                               ('travel','ocs_travel_mm'),('home','ocs_rest'),
                               ('requires','ocs_grip_required'),('spring','ocs_spring_rest')):
                if hasattr(self,attr):
                    obj[field]=getattr(self,attr)
        if hasattr(self,'driver'):
            obj['ocs_grip_driver']=self.driver
            obj['ocs_unlock_deg']=self.unlock
            obj['ocs_rise_deg']=self.rise


class Seat:
    def __init__(self,parent,seat_id,detail,installed=False):
        if seat_id not in (0,1) or detail not in ('hero','assembly'):
            raise ValueError('Expected seat 0 or 1, hero or assembly detail')
        self.parent,self.seat,self.hero = parent,seat_id,detail=='hero'
        self.suffix = ('Front','Rear')[seat_id]
        self.offset = Vector((DESIGN_EYE_FRONT_M,DESIGN_EYE_REAR_M)[seat_id])-Vector(DESIGN_EYE_FRONT_M)
        self.material = atlas(installed)
        self.bodies = {}

    def res(self,hi,lo):
        return hi if self.hero else lo


def seam_uv(distance,leather):
    width = min(1,max(1,round(distance/4))/24)
    v = .75 if leather else .25
    return [(0,v-.18),(width,v-.18),(width,v+.18),(0,v+.18)]


def stitched(b,rows,key,*,welt=None):
    """Unroll each dress panel by meridian length and perimeter distance.
    Split the perimeter at seams to keep physical weave pitch on the crown."""
    mid = rows[len(rows)//2]
    around = lengths(mid)
    n = len(mid)
    along = [lengths(list(column))[:-1] for column in zip(*rows)]
    span = max(c[-1] for c in along)
    strips = []
    start = 0
    for i in range(n):
        if around[i+1]-around[start]>405:
            start = i
        strips.append(start)

    def coords(i,j):
        if j==welt:
            return seam_uv(around[i+1]-around[i],True)
        def st(k,m):
            s = around[k]-around[strips[i]]
            t = along[k%n][m]
            return s/410,t/span
        return [st(i,j),st(i+1,j),st(i+1,j+1),st(i,j+1)]
    b.loft(rows,key,coords=coords,sides=['welt' if i==welt else key for i in range(len(rows)-1)],
           soft=True)


def pan_outline(n):
    # Counter-clockwise around the stick boot, including the concave U.
    corners = [(162,247,27,0),(111,250,24,90),(70,198,17,0),
               (-70,198,17,-90),(-111,250,24,0),(-162,247,27,90),
               (-156,-21,33,180),(156,-21,33,270)]
    points = []
    for i,(x,y,r,start) in enumerate(corners):
        for j in range(n+1):
            a = radians(start+(-1 if i in (2,3) else 1)*90*j/n)
            points.append((x+r*cos(a),y+r*sin(a)))
    return points


def nomex_crown(b):
    """Develop the complete upper cover in one island. The final roll
    shares its vertices, UVs and normals with the constrained crown grid."""
    guide = pan_outline(2 if b.rig.installed else b.res(4,3))
    path = []
    for a,d in zip(guide,guide[1:]+guide[:1]):
        a,d = Vector(a),Vector(d)
        steps = 1+int((d-a).length/b.res(35,54))
        path.extend(a.lerp(d,i/steps) for i in range(steps))

    def contour(x,y):
        u = abs(x)
        bowl = -7.5*exp(-(x/104)**2-((y-48)/96)**2)
        thigh = 5.7*exp(-((u-135)/40)**2-((y-190)/69)**2)
        # Compression fans out from the inner radii, tapering toward the
        # thigh supports. The rear tuck is pulled toward the lumbar roll.
        phase = u-85+.63*(y-186)
        tuck = 1.45*sin((x+.37*y)/10)*exp(-((y+27)/26)**2)
        pleat = 1.75*sin(phase/5)*exp(-((u-99)/36)**2-((y-168)/36)**2)
        if not b.rig.installed:
            return bowl+thigh+tuck+pleat
        # The belt turns under at the bar. Seating pressure continues
        # out toward the thigh bolsters and tightens the inner seam.
        side=1 if b.rig.seat else -1
        track=exp(-((u-108)/41)**2-((y-119)/31)**2)
        block=exp(-((x+3)/53)**2-((y-98)/31)**2)
        ribs=exp(-((u-137)/40)**2-((y-222)/44)**2)
        folds=1.62*sin((x+.38*y)/8.1+side)*ribs
        groove=1.14*cos((u-.49*y+side*11)/5.48)*ribs
        return bowl+thigh+tuck+pleat+folds+groove-.93*track-1.12*block

    def point(x,y,h,weight=1):
        if b.rig.installed:
            # Eased gusset at the waist, small wavy seam allowance
            # drawn towards the front corners. Keep the foam section.
            rim=exp(-((abs(x)-175)/42)**2)+.83*exp(-((y-251)/42)**2)
            x+=rim*weight*(1.26*sin((y+23)*.04)+.54*cos(x*.094))
            y+=rim*weight*.94*cos((x-y*.38)*.11)
        return (x,y,SRP.z+.039*y+h+weight*contour(x,y))

    def chart(x,y):
        return .5+x/410,.5+(y-110)/410

    rows,charts = [],[]
    # The third value is the developed offset, allowing for arc length
    # on the nearly vertical part above the welt.
    for d,h,flat in [(6,-28,0),(0,-21,0),(.7,-10,0),(-.6,-8,0),(-.6,-5,-10),
                     (1,0,-5),(3.5,5,1),(8,9,7),(15,11,15)]:
        rows.append([point(x,y,h,min(1,(h+28)/27)) for x,y in inset(path,d)])
        charts.append([chart(x,y) for x,y in inset(path,flat)])
    n = len(path)
    arc = lengths(rows[3])
    def coords(i,j):
        k = (i+1)%n
        if j==3:
            return seam_uv(arc[i+1]-arc[i],False)
        if j<3:
            u = (arc[i]%300)/410
            v = u+(arc[i+1]-arc[i])/410
            return [(u,j*.024),(v,j*.024),(v,(j+1)*.024),(u,(j+1)*.024)]
        return [charts[j][i],charts[j][k],charts[j+1][k],charts[j+1][i]]
    rings = b.loft(rows,'nomex',coords=coords,
                   sides=['nomex']*3+['welt']+['nomex']*4,open_top=True)

    grid = [Vector(p[:2]) for p in rows[-1]]
    pitch = 43 if b.rig.installed else b.res(21,29)
    for y in range(-30,256,pitch):
        for x in range(-163,166,pitch):
            if y<155 or abs(x)>109:
                grid.append(Vector((x,y)))
    # Local extra density for the seam tension near the two inside corners.
    for s in (-1,1):
        for y in (138,149,158,166,176,188):
            for x in range(66 if y<=158 else 94 if y<=166 else 106,119,9):
                if min((p-Vector((s*x,y))).length for p in grid)>5:
                    grid.append(Vector((s*x,y)))
    boundary = [(i,(i+1)%n) for i in range(n)]
    if b.rig.installed:
        for s in (-1,1):
            for y in (204,221,237):
                for x in (120,137,152,166):
                    p=Vector((s*x,y))
                    if min((p-v).length for v in grid)>5:
                        grid.append(p)
    _,_,tris,indices,_,_ = delaunay_2d_cdt(grid,boundary,[],1,.001)
    lookup = list(rings[-1])
    for x,y in grid[n:]:
        lookup.append(len(b.points))
        b.points.append(Vector(point(x,y,11.55)))
    for tri in tris:
        ids = [indices[i][0] for i in tri]
        b.face([lookup[i] for i in ids],'nomex',[chart(*grid[i]) for i in ids])


def upholstery(b):
    b.tag = 'survival pan'
    outline = pan_outline(1 if b.rig.installed else 2)
    def section(d,z):
        return [(x,y,SRP.z+z+.039*y) for x,y in inset(outline,d)]
    b.loft([section(d,z) for d,z in [(0,-62),(-3,-58),(-3,-45),(-1,-42)]],'gull')
    b.loft([section(d,z) for d,z in [(3,-42),(0,-38),(0,-30),(3,-27)]],'black')
    b.tag = 'Nomex cushion'
    nomex_crown(b)
    b.tag = 'lumbar'
    # Transverse pillow with a shallow valley across the spine.
    rows = []
    for d in (26,13,5,1,0,0,4,11,24):
        j = len(rows)
        y = (-112,-98,-87,-72,-62,-59,-47,-40,-36)[j]
        # Keep the long rolls within the 24-stitch repeat. Extra stations
        # also carry the middle of the seam around the lumbar hollow.
        outline = rounded(374-2*d,161-2*d,43-d*.77,b.res(3,2))
        row = []
        for a,q in zip(outline,outline[1:]+outline[:1]):
            spans = 4 if abs(q[0]-a[0])>96 else 1
            for i in range(spans):
                x,z = Vector(a).lerp(Vector(q),i/spans)
                py=y-.12*z+19*(x/180)**2
                h=-687+z-16*(x/180)**2
                if b.rig.installed:
                    shoulder=exp(-((abs(x)-86)/48)**2-((z-46)/39)**2)
                    bias=sin((x+12*b.rig.seat)*.038)
                    py-=3.81*shoulder+1.52*bias
                    h+=1.9*bias+.89*sin((x-.65*z)/16)
                row.append((x,py,h))
        rows.append(row)
    stitched(b,rows,'hide',welt=4)


UP = (Z-.12*Y).normalized()
FWD = (Y+.12*Z).normalized()


def back(x,z):
    return Vector((x,-119-.12*(z-SRP.z),z))


def frame(b):
    b.tag = 'bucket'
    c = back(0,-481)
    b.pad(c,-X,UP,386,674,28,24,'black',4)
    # The forward flange rolls into the pan. A full-width structural
    # shoe and two channels close the underside behind the stick socket.
    b.panel((0,0,-808),X,Y,[(-194,-109),(-174,-132),(174,-132),(194,-109),
            (194,206),(165,242),(104,242),(96,174),(-96,174),(-104,242),
            (-165,242),(-194,206)],24,'black',4)
    # The load shoe and two channels sit between the bucket return
    # and the pressure floor. Retain their exact flat lands, depth,
    # footprint and fasteners. Clip the concealed corners once.
    def shoe(x,y,z,w,h,r,d):
        if b.rig.installed:
            b.panel((x,y,z),X,-Y,rounded(w,h,r,1),d,'gull')
        else:
            b.pad((x,y,z),X,-Y,w,h,r,d,'gull',2)
    shoe(0,-59,-833,329,99,18,6)
    for s in (-1,1):
        shoe(132*s,110,-835,26,197,10,7)
        for y in (30,183):
            b.stud((132*s,y,-835),-Z,4,'screw')
    b.tag = 'back ribs'
    for s in (-1,1):
        outer,inner=(2,1) if b.rig.installed else (b.res(5,3),)*2
        b.panel(c+X*(s*178)+FWD*5,-X,UP,rounded(24,636,10,outer),8,'gull',2)
        b.panel(c+X*(s*148)+FWD*2,-X,UP,rounded(11,615,5,inner),3,'black')
        # Domed rivets have a closed skirt seated below the paint.
        # In the installed variant the lumbar pad and back pan hide
        # the internal rows of rib rivets. Retain the exposed edge studs.
        for j in range(13):
            if (s<0 and j in (1,2,3,4)) or (s>0 and j in (1,2)):
                continue
            b.stud(c+X*(s*178)+UP*(292-j*44)+FWD*5,FWD,3.55)
        for h in (() if b.rig.installed else (-59,83,226)):
            for a in (25,79,131):
                b.stud(c+X*(s*a)+UP*h,FWD,3.2)
        b.tag = 'catapult channels'
        base = back(s*137,-485)
        if b.rig.installed:
            b.panel(base-FWD*51,X,UP,rounded(57,658,9,1),28,'gull')
            b.panel(base-FWD*54,X,UP,rounded(34,640,7,1),5,'black')
            b.tag = 'back ribs'
            continue
        b.pad(base-FWD*51,X,UP,57,658,9,28,'gull',3)
        b.pad(base-FWD*54,X,UP,34,640,7,5,'black')
        b.lathe(base-FWD*54,UP,[(10,-312),(10,312)],'steel',b.res(10,8))
        for a in (-288,0,287):
            b.pad(base-FWD*69+UP*a,X,UP,46,34,7,18,'gull')
            b.stud(base-FWD*69+UP*a,-FWD,5,'screw')
        b.tag = 'back ribs'
    b.tag = 'catapult'
    # Rear actuator, gland, telescopic inner tube and crosshead.
    p = back(0,-771)-47*FWD
    b.lathe(p,UP,[(24,0),(24,304),(26,305),(26,327),(17,330),
                  (17,556),(20,557),(20,577)],'gull',b.res(12,10),
            sides=['gull','black','black','steel','steel','black','gull'])
    for t in ((28,574) if b.rig.installed else (28,273,574)):
        b.pad(p+t*UP-27*FWD,X,UP,132,35,10,52,'black')
        for s in (-1,1):
            b.stud(p+t*UP-27*FWD+48*s*X,-FWD,5,'screw')
    for s in (-1,1):
        b.tag = 'elbow shield'
        # Closed bent-sheet profile also supports the two cheek controls.
        profile = [(-145,-778),(-131,-810),(-101,-819),(229,-819),
                   (263,-807),(288,-780),(298,-747),(298,-694),
                   (286,-676),(272,-671),(129,-671),(108,-659),
                   (87,-642),(52,-623),(-12,-582),(-89,-523),
                   (-118,-505),(-145,-511),(-167,-535)]
        b.panel((s*250,0,0),s*Y,Z,[(s*y,z) for y,z in profile[::s]],60,'gull',3)
        b.panel((s*252,0,0),s*Y,Z,[(s*y,z) for y,z in
                ([(-134,-760),(-110,-792),(190,-792),(223,-742),(90,-674),(-129,-550)]
                 [::s])],3,'black',1)
        for y,z in [(-107,-804),(-33,-804),(40,-804),(114,-804),(188,-804),
                    (249,-792),(270,-757),(-144,-552),(-47,-578),(11,-620),(67,-653)]:
            b.stud((s*250,y,z),s*X)
        for y,z in ((-103,-744),(-106,-612),(170,-752)):
            b.stud((s*252,y,z),s*X,6,'screw')
        # Sample the actual elbow return rather than extrapolating a line
        # through its shoulder. A recessed gasket sits on the metal. Only
        # this bed enters the shield, the leather remains above the paint.
        rail = profile[11:17][::-1]
        def height(y):
            for (a,h0),(d,h1) in zip(rail,rail[1:]):
                if a<=y<=d:
                    return h0+(h1-h0)*(y-a)/(d-a)
            raise ValueError(y)
        stations = [-110,-89,-12,52,87,96]
        b.tag = 'arm gasket'
        b.loft([[(220*s+x,y,height(y)+z) for x,z in
                 [(-23,-1),(23,-1),(23,4),(-23,4)]] for y in stations],'black')
        b.tag = 'arm upholstery'
        rows = []
        for y,w,h,lift in [(-117,27,7,10),(-114,45,16,6),(-107,52,22,3),
                           (-89,54,24,3),(-12,54,25,3),(52,54,24,3),
                           (87,53,23,3),(95,50,20,3),(100,42,14,6),(103,25,7,9)]:
            row=[]
            for x,z in rounded(w,h,.45*h,b.res(3,2)):
                upper=height(y)+lift+h*.5+z
                if b.rig.installed:
                    # Crease across the sewn fore end and a softer
                    # depression under the point of the elbow.
                    weight=(z/h+.5)
                    upper-=weight*(2.4*exp(-((y+25.)/43)**2)+
                             .9*cos((y+4*s)/9)*exp(-((y-80)/29)**2))
                    x+=.77*sin(y*.045)*weight
                row.append((220*s+x,y,upper))
            rows.append(row)
        stitched(b,rows,'hide')


def support_recess(z):
    """Recess the actual pad support in the cast shell. The cushion
    sits on its original land at unchanged girth and sagittal depth."""
    # The bell seats behind the lower edge of the side return (o33,
    # o35). Carry the moulding and its landing back together. Fade the
    # recess to zero at the pad crown, leaving both breaker lands fixed.
    t = min(1.,max(0.,(z-39)/52))
    return 6.6+2.5*exp(-((z-21)/88)**2)+2.4*(1-t*t)


def head(b):
    b.tag = 'canister'
    # Equal half-sections reserve a flat mounting land on either cheek.
    flank = 146
    installed = b.rig.installed
    rows = []
    for z,half,y0,y1,rad in [(-164,133,-252,-129,18),(-158,143,-262,-120,17),
            (-148,flank,-266,-118,15),(-50,flank,-266,-120,15),
            (-37,144,-266,-122,17),(-22,136,-266,-124,20),
            (8,114,-266,-128,23),(43,97,-266,-134,23),(86,90,-265,-142,19),
            (98,87,-261,-147,16),(103,82,-255,-151,15)]:
        # The installed pad nests in a shallower box under the same crown.
        # Keep the rear plate, rail, blade seats and eye datums fixed.
        if installed:
            y1 = -163 - min(max(z+148,0)*.145,17)
            y1-=support_recess(z)
            if z>86:
                y1 -= (z-86)*.45
            rad = min(rad,(y1-y0)*.35)
        rows.append([(x,(y0+y1)/2+y,z)
                     for x,y in rounded(2*half,y1-y0,rad,4)])
    b.loft(rows,'gull')

    # Fig. 1-70, left drogue chute container cover. A dark joint at the
    # mounting plane leads into the drawn sidewall and its rolled bevel.
    b.tag = 'drogue cover'
    proud = 18
    station,span = (-220,58) if installed else (-193,112)
    cover = []
    for dx,inset_mm in [(0,0),(1.6,0),(3,.5),(14,2.6),(proud,6)]:
        cover.append([(-flank-dx,station-u,-99+v) for u,v in
                      rounded(span-2*inset_mm,90-2*inset_mm,14-inset_mm,2)])
    b.loft(cover,'gull',sides=['black','gull','gull','gull'])
    face = -flank-proud
    b.tag = 'warning'
    label_width = 43.4 if installed else 72
    b.pad((face-.45,station,-99),-Y,Z,label_width,label_width*62/72,3,.45,'black',
          .235 if installed else .1,'danger')
    for y in (station-span/2+13,station+span/2-13):
        for z in (-131,-67):
            b.stud((face,y,z),-X,3.7,'screw')
    if installed:
        b.panel((-42,-266.61,-32),X,Z,
                [(-29,-18),(28,-18),(33,-14),(33,14),(29,18),(-29,18),(-33,14),(-33,-14)],
                .86,'steel',.25,top='data')
    else:
        b.pad((0,-266.62,1),X,Z,142,54,5,.8,'black',.2,'plate')
    for s in (-1,1):
        for z in (-115,-38):
            b.stud((s*83,-266,z),-Y,4,'screw')
        if installed:
            continue
        # Keep the flanges within the flat crown, clear of its rolled lip.
        b.tag = 'breaker feet'
        foot = Vector((s*50,-221 if installed else -204,105.5))
        length = .75 if installed else 1.
        b.panel(foot,X,Y,rounded(34,80*length,5,b.res(2,1)),3,'black',1)
        b.tag = 'breaker blades'
        # Forge the broad heel into a narrow crown and a bright striker bevel.
        blade = []
        for z,heel,edge,w in [(-.5,-34,33,5),(4,-28,32,3.9),(19,-10,29,3.4),
                              (28,2,27,3),(32,11,26,2.65),(33,17,23,2.2)]:
            # Leave a narrow flat where the two bevels meet at the tip.
            bevel = min(3,.45*(edge-heel))
            blade.append([foot+x*X+length*y*Y+z*Z for x,y in
                          [(0,heel),(w,heel+bevel),(w,edge-bevel),(.7,edge),
                           (-.7,edge),(-w,edge-bevel),(-w,heel+bevel)]])
        b.loft(blade,'steel')
        b.tag = 'breaker screws'
        for x in (-10,10):
            for y in (-29,29):
                b.stud(foot+x*X+length*y*Y,Z,3.5,'screw')
        b.tag = 'warning'
    if installed:
        from .f2_headbox import headbox
        headbox(b)
    b.tag = 'head pad'
    # A Catmull-Clark cage gives the pad its bell-shaped, cupped front.
    rows = []
    # A firm, contoured pad against the mounting land. The aft wall of the
    # cushion beds inside the canister, with no floating perimeter welt.
    installed_profile = [(-157,221,-161,22,3),(-153,247,-160,30,4),
            (-143,256,-161,36,5),(-101,241,-164,40,5),
            (-14,205,-171,44,5),(60,173,-178,43,4),
            (89,155,-182,38,3),(104,110,-189,30,2),(105,70,-191,22,1)]
    for z,w,y,depth,bow in installed_profile if installed else [(-157,221,-113,30,8),(-153,247,-112,45,13),
            (-143,256,-116,54,16),(-101,241,-119,63,17),
            (-14,205,-127,76,18),(60,173,-140,79,12),
            (89,155,-150,67,7),(104,110,-162,46,4),(105,70,-166,29,3)]:
        row = []
        if installed:
            y-=support_recess(z)
            # Ease the lower corners back. Keep the cupped support
            # at the cranium and the full width of the lower bell.
            bow-=2.1*exp(-((z+138)/42)**2)
        for x,a in rounded(w,depth,depth*.42,2):
            row.append(Vector((x,y+a+bow*(2*x/w)**2,z-6*(2*x/w)**2))*.001)
        rows.append(row)
    form = loft_station_profiles('Improved headrest',rows,cap_ends=True,subd_levels=1)
    mesh = form.data
    first = len(b.points)
    b.points.extend(v.co*1000 for v in mesh.vertices)
    for f in mesh.polygons:
        pts = [b.points[first+i] for i in f.vertices]
        axis = max(range(3),key=lambda i:abs(f.normal[i]))
        a,d = ((1,2),(0,2),(0,1))[axis]
        b.face([first+i for i in f.vertices],'hide',[(.5+p[a]/330 if a==0 else .5+(p[a]+125)/330,
                .5+(p[d]+(125 if d==1 else 25))/330) for p in pts])
    # Lay the welt directly on the evaluated surface. Sampling from the
    # forward side preserves the soft crown and the wider lower corners.
    hull = BVHTree.FromPolygons([v.co*1000 for v in mesh.vertices],
                                [f.vertices[:] for f in mesh.polygons])
    # Cubic Bezier arcs concentrate stations on the two tight radii.
    path = []
    for pts,count in [
            ([(0,93),(43,93),(62,86),(70,61)],b.res(12,8)),
            ([(70,61),(78,36),(103,-82),(108,-118)],b.res(13,9)),
            ([(108,-118),(111,-140),(106,-145),(84,-145)],b.res(9,6)),
            ([(84,-145),(57,-145),(25,-144),(0,-144)],b.res(6,4))]:
        a,c,d,e = map(Vector,pts)
        for j in range(count):
            t = j/count
            path.append(a*(1-t)**3+3*c*t*(1-t)**2+3*d*(1-t)*t*t+e*t**3)
    path.append(e)
    path.extend([Vector((-v.x,v.y)) for v in path[-2:0:-1]])
    points,normals = [],[]
    for x,z in path:
        p,normal,_,_ = hull.ray_cast(Vector((x,0,z)),-Y)
        assert p is not None,(x,z)
        points.append(p)
        normals.append(normal if normal.y>0 else -normal)
    seam = []
    for j,(p,normal) in enumerate(zip(points,normals)):
        tangent = (points[(j+1)%len(points)]-points[j-1]).normalized()
        cross = normal.cross(tangent).normalized()
        out = tangent.cross(cross)
        seam.append([p+cross*x+out*z for x,z in
                     [(-1.05,.45),(1.05,.45),(0,-1.1)]])
    def stitch(i,j):
        pitch = (points[j]-points[(j+1)%len(points)]).length
        u = max(1,round(pitch/3.9))/24
        v,w = [(.57,.93),(.93,.98),(.51,.57)][i]
        return [(0,v),(0,w),(u,w),(u,v)]
    b.tag = 'headrest welt'
    b.loft(seam,'welt',coords=stitch,loop=True)
    bpy.data.objects.remove(form,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    b.tag = 'drogue actuator'
    # Two trunnions carry the barrel above a pinned bellcrank.
    axis = (Y+.06*Z).normalized()
    p = Vector((177,-261,-98))
    # Each bracket starts on the starboard land and bears on a 14 mm
    # journal. The inside bends are tangent to the barrel in its own frame.
    up = X.cross(axis)
    root = flank-p.x
    # The barrel has a vertex on X and a flat across the top. Seat the
    # underside on the actual flat at each detail level.
    segments = 10 if b.rig.installed else b.res(18,14)
    land = 14*cos(pi/segments)
    saddle = [(root,-10),(-14,-10),(-14,3.76),(-10.26,10.26),(-5,land),
              (11,land),(15,16),(15,25),(12,27),(root,27)]
    for d in ((24,67) if installed else (24,102)):
        centre = p+axis*d
        b.panel(centre-9*axis,X,up,saddle,18,'gull',1.6)
        b.stud(centre+15*X+20.5*up,X,3.6,'screw')
    b.lathe(p,axis,[(11,0),(16,3),(16,11),(14,14),(14,34),(17,37),(17,84),
                    (14,88),(14,115),(8,122),(8,138),(5,141)],
            'steel',segments,sides=['steel','black','steel','steel','bronze','black',
                                        'bronze','steel','gull','black','steel'])
    pin = -194 if installed else -164
    b.peg((flank,pin,-119),X,6,152-flank,n=12)
    b.panel((161,0,0),Y,Z,[(-217,-134),(-170,-133),(-155,-126),(-155,-111),
            (-165,-108),(-181,-111 if installed else -118),(-217,-112 if installed else -121)],9,'steel',2)
    b.stud((161,pin-1,-119),X,5,'screw')
    b.peg((flank,-211,-127),X,6,152-flank,'bronze',12)
    b.stud((161,-210,-127),X,3.7,'screw')
    b.tag = 'harness guides'
    for s in (-1,1):
        if installed:
            # The belt exits a recessed throat. Number 1-70 shows the
            # two entries below the headrest, framed by a common return.
            # Give the rolled lip its own clearance on both yarn edges.
            guides=[]
            for y,z,w,h,r in [(-201,-173,74,32,8),(-135,-173,74,32,8),
                              (-132,-173,68,26,5),(-131,-172,48,12,4),
                              (-133,-172,43,10,3),(-201,-172,43,10,3)]:
                guides.append([Vector((58*s+x,y,z+d)) for x,d in rounded(w,h,r,1)])
            b.loft(guides,'black',sides=['black','black','black','gull','black','black'],loop=True)
            b.tag='reel'
            b.panel((58*s,-134.53,-171),-X,Z,
                    [(-24,-8),(24,-8),(24,8),(-24,8)],4.5,'black')
            b.tag='harness guides'
            continue
        b.pad((58*s,-132,-173),-X,Z,74,32,8,69,'black',3)
        b.pad((58*s,-131,-172),-X,Z,53,13,5,3,'gull',1)


def spline(knots,count):
    """Chord-sampled cubic Hermite route with tangent-constrained end sockets."""
    pts = list(map(Vector,knots))
    path = []
    for j,(p,q) in enumerate(zip(pts,pts[1:])):
        a = (q-pts[j-1])*.5 if j else q-p
        d = (pts[j+2]-p)*.5 if j+2<len(pts) else q-p
        for i in range(16):
            t = i/16
            path.append(p+(q-p)*t*t*(3-2*t)+t*(1-t)*((1-t)*a-t*d))
    path.append(pts[-1])
    span = lengths(path)[:-1]
    curve = []
    j = 1
    for i in range(count+1):
        u = span[-1]*i/count
        while j<len(path)-1 and span[j]<u:
            j += 1
        curve.append(path[j-1].lerp(path[j],(u-span[j-1])/(span[j]-span[j-1])))
    return curve


def tangents(curve):
    return [(curve[min(i+1,len(curve)-1)]-curve[max(0,i-1)]).normalized()
            for i in range(len(curve))]


def socket(b,land,t,r):
    """The flange face is the datum for nut, bayonet, swage and boot."""
    b.peg(land-t,t,r+7,8,'steel',6)
    b.lathe(land,t,[(r+7,6.85),(r+7,15),(r+4,16),(r+2,23),(r+.6,32)],
            'black',b.res(28,18),sides=['knurl','steel','bronze','hide'])
    return land+30*t


def clamp(b,p,t):
    """A lined Adel band. Its pinched tails share the mounting bolt with
    the bent rail strap. Work in the hose frame, even on the lower bend."""
    b.tag = 'Adel clamp'
    # The turned liner emerges 0.8 mm past each side of the 13.2 mm band.
    b.lathe(p,t,[(14.5,-7.4),(15.35,-6.6),(15.35,6.6),(14.5,7.4)],
            'hide',b.res(28,16),sides=['hide','steel','hide'])
    aft = -(Y-t*t.y).normalized()
    side = t.cross(aft).normalized()
    if side.x<0:
        side = -side
    bolt = p+23*aft
    for s in (-1,1):
        # Rolled roots converge on the two flat ears.
        ear = [(6,12.8),(7.6,13.4),(2,19),(2,28),(.08,28),(.08,18)]
        b.panel(p+side.cross(aft)*6.5,side,aft,[(s*x,y) for x,y in ear[::s]],13,'steel')
    foot = back(178,bolt.z)+FWD*7
    b.panel(foot,-X,UP,rounded(21,43,6,b.res(3,1)),4,'gull',1)
    for s in (-1,1):
        b.stud(foot+UP*(14*s),FWD,3.2,'screw')
    # A constant gauge L-section bends up from the rail and lands on
    # the inboard ear. The cheek is thin enough to see the clevis nut.
    reach = bolt.y-foot.y
    x = bolt.x
    outline = [(-5,-1),(11,-1),(11,2),(-1,2),(-2,4),
               (-2,reach+5),(-5,reach+5)]
    b.panel((x,foot.y,bolt.z+6),X,Y,outline,12,'gull',.7)
    # The steel shank nests inside the nut head. Terminating at the
    # outermost nut face would leave two visible, coplanar caps.
    if b.rig.installed:
        b.peg(bolt-6.75*side,side,3.2,10.75,'steel',b.res(10,8))
    else:
        b.peg(bolt-8*side,side,3.2,12,'steel',b.res(10,8))
    b.peg(bolt-8*side,side,4.9,3.3,'black',6)
    b.peg(bolt+1.8*side,side,5.2,3.3,'steel',6)
    b.stud(bolt+5.1*side,side,4,'screw')
    b.tag = 'oxygen'


def hose(b,knots,segments,clamps,r,end):
    step = 5 if b.rig.installed else b.res(5,4)
    curve = spline(knots,segments*step)
    dirs = tangents(curve)
    dirs[0],dirs[-1] = FWD,-end
    axis = X
    rows = []
    n = 12 if b.rig.installed else b.res(13,10)
    for p,t in zip(curve,dirs):
        axis = (axis-t*t.dot(axis)).normalized()
        binormal = t.cross(axis)
        rows.append([p+r*(axis*cos(k*tau/n)+binormal*sin(k*tau/n)) for k in range(n)])
    def coords(i,j):
        a,c = i/n,(i+1)/n
        t,d = (j%step)/step,(j%step+1)/step
        return [(a,t),(c,t),(c,d),(a,d)]
    b.loft(rows,'hose',coords=coords)
    for part in clamps:
        i = round(part*segments*step)
        clamp(b,curve[i],dirs[i])


def flange(b,s,z,half):
    p = back(s*173,z)+FWD*12
    # Narrow ears above and below the round body fit between adjacent studs.
    n = 2 if b.rig.installed else b.res(5,3)
    plate = [(23,half+8)]+[(10*cos(a),half+22+10*sin(a))
             for a in [radians(36+54*i/n) for i in range(2*n+1)]]+[(-23,half+8)]
    b.panel(p,-X,UP,plate+[(-x,-y) for x,y in plate],9,'gull',1.6)
    for sign in (-1,1):
        b.stud(p+sign*(half+24)*UP,FWD,3.7,'screw')
    return p


def services(b):
    if b.rig.installed:
        from .f2_services import suit,breathing
        suit(b)
        breathing(b)
    else:
        stowed(b)
        oxygen(b)


def stowed(b):
    b.tag = 'anti G'
    base = flange(b,-1,-300,49)
    ports = []
    for sign in (1,-1):
        p = base+sign*49*UP
        b.lathe(p,FWD,[(22,-.5),(22,4),(19,11)],'gull',b.res(18,12))
        ports.append(socket(b,p+10.8*FWD,FWD,12))
    a,d = ports
    hose(b,[a,a+36*FWD,(-173,-24,-257),(-173,0,-294),(-173,-20,-333),
            d+36*FWD,d],3,[],12,FWD)


def oxygen(b):
    b.tag = 'oxygen'
    p = flange(b,1,-252,0)
    b.lathe(p,FWD,[(22,-.5),(22,5),(19,16)],'gull',b.res(18,12))
    a = socket(b,p+15.8*FWD,FWD,13)
    # Angled shelf against the inboard wall, separate from the seat foam.
    b.panel((185,36,-674),-Y,Z,[(-24,-11),(-18,-20),(18,-20),(24,-11),
            (24,13),(15,24),(-15,24),(-24,13)],7,'gull',1.5)
    for s in (-1,1):
        b.stud((185,36+s*16,-686),-X,3.5,'screw')
    b.panel((0,46,0),-X,Z,[(-188,-668),(-176,-668),(-151,-657),
            (-151,-649),(-188,-649)],20,'gull',1.5)
    p = Vector((161,36,-646))
    b.lathe(p,Z,[(20,-9),(23,-6),(23,-2),(21,0)],'gull',b.res(20,12))
    # Return the feed into a bulkhead gland through a continuous elbow.
    b.peg(p-Z*20,Z,9,12,'black',b.res(16,12))
    centre = p+12*X-23*Z
    rows = []
    n = 12
    turns = 5
    for i in range(turns+1):
        t = pi*i/(2*turns)
        radial = X*cos(t)+Z*sin(t)
        rows.append([centre-12*radial+7.6*(radial*cos(k*tau/n)+Y*sin(k*tau/n)) for k in range(n)])
    b.loft([[q+4*Z for q in rows[0]]]+rows+[[q+10*X for q in rows[-1]]],'steel')
    b.lathe(centre-12*Z,X,[(9,5),(11,7),(11,13)],'black',n)
    d = socket(b,p,Z,13)
    hose(b,[a,a+27*FWD,(173,-83,-282),(173,-108,-348),(173,-108,-421),
            (173,-91,-493),(166,-37,-548),(161,24,-578),d+20*Z,d],
         5,[.35,.55],13,Z)


def wrap(b,bar,run,face,drift=Vector((0,0,0))):
    """Trace from the straight run around the roller and back onto the
    tape. Run points into the fold, face points to the loaded layer."""
    b.rollers.append((bar,run,face))
    n = b.res(14,8)
    def point(distance,radius):
        return bar-run*distance+face*radius+drift*max(0,distance-6)**2/484
    # Form the fold around the 7.04 mm bar. Allow for the thickness
    # of the material and the chord across the bend.
    pitch=4.93 if b.rig.installed else 4.65
    main = [point(d,pitch) for d in (28,15,7)]
    arc = [bar+pitch*(run*sin(pi*i/n)+face*cos(pi*i/n)) for i in range(n+1)]
    # Match both planes of the 13 mm sewn lap, including the bias at the tang.
    tail = [point(3,.42-pitch),point(7,-1.53),point(11,1.35),point(15,pitch-2.4),point(28,pitch-2.4)]
    return main+arc+tail


def tape(b,curve,across,width,*,start=None,end,twist=0.):
    """A six-point selvedge section with a welded box tack at each return.
    Two shared edges replace the coincident faces of the sewn layers.
    The installed version uses a folded rectangular weave with continuous
    sewn edges, locally rounded normals and a restrained bias on the run."""
    points = (start[:0:-1] if start else [])+curve+(end[1:] if end else [])
    dirs = tangents(points)
    joins = []
    for fold,first,step in ((start,0,1),(end,len(points)-1,-1)):
        if fold:
            j = first+(len(fold)-1)*step
            for offset in (0,1):
                i = first+offset*step
                m = j-offset*step
                dirs[m] = (points[j]-points[j-step]).normalized()*step
                dirs[i] = -dirs[m]
                joins.append((i,m))
    h = width*.5
    section = [(-h+.85,-1.2),(h-.85,-1.2),(h,0),(h-.85,1.2),(-h+.85,1.2),(-h,0)]
    if b.rig.installed:
        section=[(-h,-1.2),(h,-1.2),(h,1.2),(-h,1.2)]
    rows = []
    basis=[]
    for i,(p,t) in enumerate(zip(points,dirs)):
        normal = across.cross(t).normalized()
        u=across
        j=i-(len(start)-1 if start else 0)
        if 0<j<len(curve)-1 and twist:
            f=j/(len(curve)-1)
            roll=radians(twist)*sin(pi*f)**2*cos(1.2*pi*f-.6)
            u=cos(roll)*across+sin(roll)*normal
            normal=u.cross(t).normalized()
        basis.append((u,normal))
        rows.append([p+u*x+normal*z for x,z in section])
    alias = {}
    sewn = set()
    for i,m in joins:
        assert abs((points[i]-points[m]).length-2.4)<.001
        for k in (0,1,len(section)//2,len(section)//2+1):
            if (rows[i][k]-rows[m][k]).length<.001:
                alias[max(i,m),k] = (min(i,m),k)
                sewn.update(((i,k),(m,k)))
    assert len(alias)==2*len(joins)
    b.sewn_returns += len(joins)//2
    rings = []
    for i,row in enumerate(rows):
        ring = []
        for k,p in enumerate(row):
            if (i,k) in alias:
                j,a = alias[i,k]
                ring.append(rings[j][a])
            else:
                ring.append(len(b.points))
                if b.rig.installed and (i,k) not in sewn:
                    x,z=section[k]
                    u,t=basis[i]
                    b.selvedges[len(b.points)]=(u if x>0 else -u,t if z>0 else -t)
                b.points.append(p)
        rings.append(ring)
    span = lengths(points)
    origin = 0
    for j,(a,c) in enumerate(zip(rings,rings[1:])):
        if span[j+1]-origin>158:
            origin = span[j]
        v,w = (.16+(span[j+i]-origin)/192 for i in (0,1))
        tuck = (start and j==0) or (end and j==len(rings)-2)
        strips = (
            (0,1),(1,.97),(.97,.94),(1,0),(0,.03),(.03,.06))
        if b.rig.installed:
            strips=((0,1),(1,.94),(1,0),(0,.06))
        for k,(l,r) in enumerate(strips):
            if k in (0,len(section)//2) and (j,k) in sewn and (j+1,k) in sewn:
                continue
            lo,hi = (.006,.142) if tuck and k in (0,len(section)//2) else (v,w)
            d = (k+1)%len(section)
            b.face([a[k],a[d],c[d],c[k]],'web',[(l,lo),(r,lo),(r,hi),(l,hi)])
    for edge in (rings[0][::-1],rings[-1]):
        chart = [(.03,.3),(.97,.3),(.99,.307),(.97,.314),(.03,.314),(.01,.307)]
        if b.rig.installed:
            chart=[(.03,.3),(.97,.3),(.97,.314),(.03,.314)]
        b.face(edge,'web',chart,False)


def roller(b,centre,axis,span):
    tag = b.tag
    b.tag += " roller"
    b.peg(centre-axis*(span/2),axis,3.52,span,'steel',b.res(9,8))
    b.tag = tag


def traction(b,p,u,v,w,h):
    """A bright milled lip and a sunken diamond-cut centre, one closed skin."""
    n = u.cross(v)
    # Preserve all four machined lands, the 1.8 mm inside corner,
    # the original pattern, its physical pitch and the grip width.
    corners = 2 if b.rig.installed else b.res(5,3)
    rows = [[p+u*x+v*y+n*z for x,y in rounded(w-2*d,h-2*d,4.2-d,corners)]
            for d,z in [(0,-.6),(.6,1.35),(1.7,1.35),(2.4,.54)]]
    b.loft(rows,'steel',sides=['gull','steel','black'],top='knurl')
    # Use a physical pitch comparable to the collar knurl on this short face.
    b.info[-1] = b.tag,False,[uv('knurl',.5+x/76,.5+y/13)
                              for x,y in rounded(w-4.8,h-4.8,1.8,corners)]


def koch_release(b,p,v):
    """Male upper riser, open female receiver and guarded spring slide.
    Local +v runs down the harness, n faces the instrument panel."""
    b.tag = 'Koch releases'
    n = X.cross(v)
    b.koch.append((p,v,n))
    upper,lower = p-39*v,p+39*v
    for bar in (upper,lower):
        roller(b,bar,X,51)
    for s in (-1,1):
        # Outer walls of the two independent, open web slots.
        for direction in (-1,1):
            shape = [(-23,15),(-18,15),(-18,40),(-20,44),(-23,44),(-25,41)]
            shape = [(x*s,y*direction) for x,y in shape[::s*direction]]
            b.panel(p+5*n,X,v,shape,9.58 if b.rig.installed else 10,'steel',.9)
        # Pins and raised receiver fences protect both edges of the slide.
        b.panel(p+X*(s*20+3),v,n,[(-12,-5),(18,-5),(21,3),(18,11),
                (12,15),(-4,15),(-12,9)],6,'steel',1)
        b.stud(p+X*(s*23)+n*6+v*6,X*s,3.1)
    b.pad(p-2*n,X,v,45,27,5,5,'gull',1)
    if b.rig.installed:b.tag='Koch tongue'
    b.panel(p+3*n,X,v,[(-24,-22),(24,-22),(24,-15),(13,-11),
            (13,6),(-13,6),(-13,-11),(-24,-15)],5.65 if b.rig.installed else 6,'steel',1)
    if b.rig.installed:b.tag='Koch receiver'
    b.panel(p+7*n,X,v,[(-21,2),(21,2),(21,18),(17,22),
            (-17,22),(-21,18)],10,'steel',1)
    b.tag='Koch releases'
    b.pad(p+7.6*n+v*4,X,v,33,21,3,4,'black')
    traction(b,p+7.6*n+v*4,X,v,30,17)
    for s in (-1,1):
        b.stud(p+7*n+v*16+s*12*X,n,2.4)
    return upper,lower


def link_tang(b,s,offset=Vector((0,0,0))):
    """Forged eye with a wide insertion lobe and a narrow latch throat."""
    b.tag = 'shoulder tangs'
    bar = Vector((s*24,47,-735))+offset
    roller(b,bar,X,43)
    # The angled outside arm keeps its section through the bend.
    # The roller has a little lateral play for both selvedges.
    outer_arm = [(42,44),(45.5,44),(46.5,45),(46.5,56.5),
                 (45,58.6),(24,69),(21.5,64.5),(41.5,54.5),(41.5,45)]
    inner_arm = [(2.5,44),(5.5,44),(6.25,45),(6.25,54),
                 (8.5,65),(4,68),(1.75,55),(1.75,45)]
    for arm in (inner_arm,outer_arm):
        b.panel(offset-Z*731,X,Y,[(s*x,y) for x,y in arm[::s]],7,'steel',.75)
    c = Vector((s*15,75,-735))+offset
    outer = [(0,-15),(7,-14),(11,-10),(12,-4),(11,2),(9,10),
             (6,14),(0,15)]
    inner = [(0,-10),(4,-9),(6.5,-6),(6.8,-3),(4.5,1),(4.5,7),
             (3,10),(0,11)]
    rows = []
    for d,z in [(0,0),(0,3.5),(.1,4.5),(.9,4.5),(1,3.5),(1,0)]:
        curve = [Vector(a).lerp(Vector(q),d) for a,q in zip(outer,inner)]
        curve.extend([Vector((-x,y)) for x,y in curve[-2:0:-1]])
        if b.rig.hero:
            smooth = []
            for i,a in enumerate(curve):
                q,r = curve[(i+1)%len(curve)],curve[(i+2)%len(curve)]
                smooth.append(a)
                if i not in (2,3,4,9,10,11):
                    smooth.append((9*(a+q)-curve[i-1]-r)/16)
            curve = smooth
        rows.append([c+x*X+y*Y+z*Z for x,y in curve])
    b.loft(rows,'steel',loop=True)
    return bar


def lap_release(b):
    """HBU-style lap catch. A two-ear pivot carries the lift flap over
    the tongue. The studs capture the two shoulder links below their heads."""
    b.tag = 'lap catch'
    p = Vector((0,112,-731))
    b.panel(p-3*Z,X,Y,[(-28,-35),(27,-35),(30,-28),(26,14),(20,21),
            (-24,21),(-30,13),(-30,-27)],5,'gull',1.2)
    b.panel(p+2*Z,X,Y,[(5,-13),(23,-13),(29,-18),(36,-18),(36,18),
            (29,18),(23,13),(5,13)],5.57 if b.rig.installed else 6,'steel',1)
    b.pad(p-3*X+5*Z,X,Y,48,40,7,10,'black',1.5)
    for s in (-1,1):
        b.lathe(p+s*15*X-31*Y,Z,[(3.8,-5),(3.8,.5),(6.3,.5),(6.3,2.5),
                (5.3,3.3)],'bronze',b.res(20,12),top='stud')
        b.panel(p+(s*22+3)*X,Y,Z,[(-18,-4),(17,-4),(17,4),(12,7),
                (-9,7),(-13,12),(-18,9)],6,'steel',1)
        # Rails around the adjuster window. The right pair are carried
        # on the mating tongue, the left pair on the buckle body.
        for k in (-1,1):
            b.pad(p+s*39*X+k*21.8*Y+4*Z,X,Y,29,6,2.5,10,'steel',.8)
        roller(b,p+s*48*X,Y,49)
        b.peg(p+s*37*X-Y*22,Y,2.55,44,'bronze',b.res(10,8))
    roller(b,p-Y*14+Z*8,X,52)
    # Stepped, hinged lifting lip, with recessed traction strip.
    b.panel(p+18*X,Y,Z,[(-15,6),(8,6),(16,8),(21,13),(21,16),
            (16,16),(12,12),(-12,12),(-16,10)],36,'steel',1.1)
    traction(b,p+Z*12,X,Y,31,17)


def hip(b,s):
    b.tag = 'hip'
    bar = Vector((s*168,112,-721))
    if b.rig.installed:
        b.panel((s*186,112,-721),-s*Y,Z,rounded(65,31,7,2),6,'gull',1.8)
    else:
        b.pad((s*186,112,-721),-s*Y,Z,65,31,7,6,'gull',1.8)
    for k in (-1,1):
        b.stud((s*186,112+k*27,-721),-s*X,3.6,'screw')
        c = bar+(k*21+2)*Y
        b.panel(c,-X,Z,[(-s*x,z) for x,z in
                [(-5,-3),(0,-6),(19,-9),(19,9),(0,6),(-5,3)][::-s]],
                4,'steel',1)
    roller(b,bar,Y,47)
    return bar


def restraints(b):
    lap_release(b)
    for s in (-1,1):
        v = (-Z+.24*Y).normalized()
        n = X.cross(v)
        upper,lower = koch_release(b,Vector((s*94,-124,-450)),v)
        tang = link_tang(b,s)
        b.tag = 'shoulder webbing'
        entry = wrap(b,upper,v,-n)
        curve = spline([(58*s,-135,-171),(58*s,-127,-175),(58*s,-122,-182),
                        (59*s,-121,-191),(62*s,-125,-205),(72*s,-144,-234),
                        (85*s,-157,-305),(93*s,-151,-357),entry[0]-12*v,entry[0]],
                       b.res(22,19))
        tape(b,curve,X,35,end=entry)
        exit_loop = wrap(b,lower,-v,-n)
        hook = wrap(b,tang,Y,-Z,9*s*X)
        curve = spline([exit_loop[0],exit_loop[0]+v*9,(103*s,-96,-540),
                        (108*s,-54,-579),(100*s,-16,-640),(82*s,-7,-692),
                        (59*s,2,-724),(43*s,10,-737),hook[0]],b.res(36,22))
        tape(b,curve,X,34,start=exit_loop,end=hook)
        anchor = hip(b,s)
        b.tag = 'lap webbing'
        start = wrap(b,Vector((48*s,112,-731)),-s*X,-Z)
        incline = (s*X+.27*Z).normalized()
        end = wrap(b,anchor,incline,Y.cross(incline)*s)
        # Cubic Hermite run tangent to the flat buckle and raised outer eye.
        span = []
        distance = (end[0]-start[0]).length
        steps = b.res(18,11)
        for i in range(steps+1):
            t = i/steps
            ease = t*t*(3-2*t)
            tangent = (s*X*(1-t)-incline*t)*distance*t*(1-t)
            span.append(start[0].lerp(end[0],ease)+tangent-(4*Y+2.6*Z)*sin(pi*t)**2)
        tape(b,span,Y,36,start=start,end=end)


def cradle(b,pivot,s):
    x = pivot.x
    b.tag = 'grip cradle'
    # Cast trough with a sunken centre pocket and raised side guides.
    b.pad((x,176,-669),X,Y,47,131,8,5.51 if b.rig.installed else 6,'black',1.5)
    for k in (-1,1):
        cheek = x+k*22
        b.panel((cheek+3,0,0),Y,Z,[(107,-675),(244,-675),(244,-653),
                (232,-645),(148,-645),(135,-637),(118,-637),(107,-651)],6,'gull',1.7)
        b.panel((x+15*k+4,0,0),Y,Z,[(154,-672),(229,-672),(226,-663),
                (216,-661),(159,-661)],8,'gull',1)
        boss = pivot+k*X*25
        b.lathe(boss,k*X,[(10,-.5),(10,1.6),(8.8,2.8)],'steel',b.res(18,12),top='black')
        b.stud(boss+k*X*2.8,k*X,6.7,'screw')
    b.panel((x+20,0,0),Y,Z,[(107,-673),(115,-673),(115,-645),(111,-645),
            (107,-651)],40,'gull',1.2)
    b.panel((x+20,0,0),Y,Z,[(235,-674),(243,-674),(243,-648),(240,-646),
            (235,-648)],40,'gull',1)
    b.pad((x,233.6,-653),X,Z,30,15,4,3,'hide')
    if s>0:
        # Safety-pin lug on the outboard ear, Fig 1-70 item 5.
        p = Vector((x+22,234,-650))
        b.lathe(p,Z,[(8,-6),(8,6),(6.8,7.4),(4.3,7.4),(4.3,2)],
                'steel',b.res(20,14),top='black',sides=['gull','steel','bronze','black'])


def squeeze(trigger,pin):
    # Two clevis cheeks straddle the tang inside the moving handle ears.
    for s in (-1,1):
        trigger.panel(pin+X*(s*5+1.9),Y,Z,[(-4,-2),(-2,-4),(9,-4),
                      (11,1),(1,3.1),(-3,2.6)],3.8,'steel',.6)
    rows = []
    for y,w,lo,hi in [(5,9,-3,1),(11,13,-4,1.8),(20,14,-4.6,1.5),
                      (35,14,-4.1,.6),(49,15,-5,-.7),(57,15,-5.7,-.7),
                      (62,13,-5.6,-.9),(64,8,-4.7,-2)]:
        rows.append([pin+X*x+Y*y+Z*(z+(lo+hi)/2)
                     for x,z in rounded(w,hi-lo,1.15,1)])
    trigger.loft(rows,'bronze',soft=True)


def controls(b):
    for s,letter in ((-1,'l'),(1,'r')):
        x = 220*s
        pivot = Vector((x,127,-650))
        cradle(b,pivot,s)
        b.tag = 'grip spindle '+letter
        b.peg(pivot-21*X,X,6.5,42,'steel')
        grip = Batch(b.rig,'ejection_handgrip_'+letter,pivot,b,
                     ('axis_lever',63,'canopy_latch_heavy','0.0,1.0'))
        # Radiused handle, continuous developed diagonal band across the top.
        section = rounded(31,16,6,b.res(4,3))
        rows = []
        for d,scale in [(-9,.65),(-6,.95),(-3,1),(14,1),(33,.97),(72,.97),
                        (94,1),(100,1),(104,.88),(106,.63)]:
            rows.append([pivot+Y*d+(X*u+Z*v)*scale for u,v in section])
        arc = lengths(section)
        def coords(i,j):
            def at(k,m):
                return ((rows[m][k%len(section)].y-118)/115,arc[k]/arc[-1])
            return [at(i,j),at(i+1,j),at(i+1,j+1),at(i,j+1)]
        grip.loft(rows,'stripe',bottom='black',top='black',coords=coords)
        pin = Vector((x,143,-662))
        grip.tag = 'trigger pin'
        grip.peg(pin-X*13,X,3.25,26,'steel',b.res(10,8))
        for k in (-1,1):
            grip.pad(pin+X*(10*k)+Z*5,X,Y,5,14,2,9,'black')
        trigger = Batch(b.rig,'firing_trigger_'+letter,pin,grip,
                        ('momentary',3.8,'pushbutton_momentary',None))
        squeeze(trigger,pin)
        b.tag = 'control housing'
        b.pad((x,267,-649),X,Y,59,57,9,27,'gull',3)
        a = x-s*10
        b.pad((a,267,-648),X,Y,34,42,3,2,'black',.6,'lock' if s<0 else 'adjust')
        q = Vector((x+s*19,267,-649))
        if s<0:
            b.tag = 'lever bearing'
            b.pad(q+Z,X,Y,13,39,6,3,'black')
            b.lathe(q,Z,[(6.3,.9),(6.3,2.5),(5.6,3.25)],'steel',b.res(14,12),top='black')
            ball = Batch(b.rig,'shoulder_harness_lock',q+Z*2,b,
                         ('toggle_2pos',48,'locking_toggle_pull','0.0,1.0'))
            ball.peg(q+1.6*Z,Z,2.2,31,'steel',10)
            ball.lathe(q+Z*35,Z,[(10.4*cos(t),10.4*sin(t)) for t in
                       [(-.45+.9*i/b.res(8,6))*pi for i in range(b.res(8,6)+1)]],
                       'hide',b.res(16,14))
        else:
            b.tag = 'toggle bearing'
            b.peg(q,Z,BAT['hex_nut_across_flats_mm']/sqrt(3),2,'steel',6)
            r = BAT['bushing_outer_diameter_mm']/2
            b.lathe(q,Z,[(r,2),(r,3.9),(r-.5,4.4)],'steel',b.res(14,12),top='black')
            arm = Batch(b.rig,'seat_adjust',q+Z*3,b,
                        ('toggle_3pos',2*BAT['throw_half_angle_deg'],'bat_toggle_snap','0.0,0.5,1.0'))
            arm.lathe(q,Z,[(1.8,2.2),(1.8,7),(3.05,18.8),(2.92,20),(2.3,21),(1,21.8)],
                      'steel',b.res(16,12))


def build_improved_ejection_seat(parent=None, *, seat_id=0, detail='hero', installed=False):
    """Create one station relative to parent, sharing the atlas between seats.
    Return a rig with .root, .material and the rigid .bodies for inspection."""
    rig = Seat(parent,seat_id,detail,installed)
    rig.installed = installed
    body = Batch(rig,'EjectionSeat',SRP)
    frame(body)
    upholstery(body)
    head(body)
    services(body)
    if installed:
        from .f2_seat_controls import controls as installed_controls
        from .f2_harness import restraints as installed_restraints
        installed_restraints(body)
        installed_controls(body)
    else:
        restraints(body)
        controls(body)
    for part in rig.bodies.values():
        part.finish()
    rig.root = body.obj
    bpy.context.view_layer.update()
    return rig
