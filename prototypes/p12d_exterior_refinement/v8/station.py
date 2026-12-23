# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Passive exterior flight station from the project's single-seat modules."""
from pathlib import Path
import math
import json
import numpy as np
import bpy
import bmesh
from mathutils import Matrix,Vector,Quaternion
from reader import HERE,unpack,digest
from moving_mesh import array, islands
from shop import (X,Y,Z,SIDES,F5E,arch_dims,ease,paint,kit,join,turn,bolt,pad as block,omit,split_sleeve)
from shop import cable,eye_plate
import detail


def artwork(doc,blob,tex,out,material):
    src=doc['images'][doc['textures'][tex]['source']]
    key='Cold_'+src['name']
    if key in bpy.data.materials:
        return key
    view=doc['bufferViews'][src['bufferView']]
    start=view.get('byteOffset',0)
    file=out/'maps'/(key+'.png')
    file.write_bytes(blob[start:start+view['byteLength']])
    m=paint(key,(1.,1.,1.),.52 if 'B8' not in key else .7,.04)
    tree=m.node_tree
    pic=tree.nodes.new('ShaderNodeTexImage')
    pic.image=bpy.data.images.load(str(file),check_existing=True)
    tree.links.new(pic.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
    return key


def finish(doc,blob,mat,out):
    m=doc['materials'][mat]
    name=m['name']
    info=m['pbrMetallicRoughness']
    if 'baseColorTexture' in info:
        return artwork(doc,blob,info['baseColorTexture']['index'],out,m)
    rgb=info.get('baseColorFactor',[1,1,1,1])[:3]
    if 'Lens' in name or 'lamp' in name:
        return 'Annunciator'
    if 'IVORY' in name or 'WHITE' in name:
        return 'Ivory'
    if 'RED' in name or 'red' in name:
        return 'Guard'
    if max(rgb)>.60 and min(rgb)<.04:
        return 'Ochre'
    if 'steel' in name or 'oxide' in name or 'anodized' in name:
        return 'Parkerizing'
    if max(rgb)<.011:
        return 'Depth'
    if max(rgb)<.032:
        return 'Bakelite'
    if max(rgb)>.29:
        return 'Steel'
    return 'Tub' if max(rgb)>.085 else 'Graphite'


def passive(key,out):
    # Read only project-built GLBs. No scene import or animation/controls.
    path=next(HERE.parents[1].glob('p'+key+'_*/*.glb'))
    doc,blob=unpack(path)
    parents={i:k for k,n in enumerate(doc['nodes']) for i in n.get('children',[])}
    def world(k):
        n=doc['nodes'][k]
        q=n.get('rotation',(0,0,0,1))
        local=Matrix.LocRotScale(Vector(n.get('translation',(0,0,0))),
                  Quaternion((q[3],*q[:3])),Vector(n.get('scale',(1,1,1))))
        return world(parents[k])@local if k in parents else local
    parts={}
    before=0
    label={'08':'E3','09':'Consoles','10b':'Grip'}[key]
    for i,n in enumerate(doc['nodes']):
        if 'mesh' not in n: continue
        nm=n['name']
        if nm.startswith(('OpticalSight_CombinerGlass','CanvasBoot','Pedestal breakers','Map case')):
            continue
        mat=np.asarray(world(i))
        for pr in doc['meshes'][n['mesh']]['primitives']:
            a=pr['attributes']
            pos=array(doc,blob,a['POSITION'])
            coords=(pos@mat[:3,:3].T+mat[:3,3])[:,[0,2,1]]*[1,-1,1]
            faces=array(doc,blob,pr['indices']).reshape(-1,3)
            before+=len(faces)
            shader=doc['materials'][pr['material']]['name']
            if shader in ('Domed instrument crystal','Laminated glass edge'):
                continue
            paint_name=finish(doc,blob,pr['material'],out)
            art=paint_name.startswith('Cold_')
            uv=array(doc,blob,a['TEXCOORD_0'])*[1,-1]+[0,1] if art else np.zeros((len(pos),2))
            group='Ink' if art else 'Casting' if nm in ('E3_RubberHood','E3_MainPanelCasting',
                 'RadarScope_APQ159','AOA_Indexer') or nm.startswith('Needle') else 'Relief'
            if group=='Relief':
                # Discard service fasteners and hidden equipment as complete islands.
                tri=coords[faces]
                keep=[]
                for ids in islands(tri):
                    vs=tri[ids].reshape(-1,3)
                    low,high=vs.min(0),vs.max(0)
                    if high[2]<-.588 or max(high-low)<.0075: continue
                    if key=='08' and low[2]>-.049 and abs(low[0])<.099 and high[2]>.001:
                        continue
                    keep.extend(ids.tolist())
                if not keep: continue
                faces=faces[sorted(keep)]
            if key=='09':
                # Retain the project console tops, inset under the liner and
                # leave the outboard piston chase clear aft of the throttle.
                coords[:,0]=np.sign(coords[:,0])*np.interp(abs(coords[:,0]),[0,.26,.429],[0,.26,.401])
                coords[:,1]=np.maximum(coords[:,1],-.205)
            parts.setdefault(group,[]).append((coords,faces,uv,paint_name))
    total=0
    for group,rows in parts.items():
        name='StationView_'+label+group
        points=[]; faces=[]; tex=[]; indices=[]
        names=list(dict.fromkeys(r[3] for r in rows))
        for p,f,uv,paint_name in rows:
            ids,ix=np.unique(f,return_inverse=True)
            faces.extend((ix.reshape(-1,3)+len(points)).tolist())
            tex.extend(uv[f].reshape(-1,2).tolist())
            indices.extend([names.index(paint_name)]*len(f))
            points.extend(p[ids].tolist())
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(points,[],faces)
        for k in names: mesh.materials.append(bpy.data.materials[k])
        mesh.polygons.foreach_set('material_index',indices)
        mesh.uv_layers.new().uv.foreach_set('vector',np.asarray(tex,dtype=np.float32).ravel())
        mesh.validate()
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent=bpy.data.objects['DesignEye_0']
        if group=='Relief' or key=='10b':
            mesh.update()
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000005)
            bm.to_mesh(mesh)
            bm.free()
            mod=obj.modifiers.new('Reduce peripheral relief','DECIMATE')
            mod.ratio={'08':.46,'09':.31,'10b':.37}[key]
            mod.use_collapse_triangulate=True
            with bpy.context.temp_override(object=obj,active_object=obj):
                bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.data.shade_smooth()
        obj.data.set_sharp_from_angle(angle=.66)
        total+=len(obj.data.loop_triangles)
    return dict(module=path.name,sha256=digest(path),input_faces=before,retained=total)


def fit(objects,out):
    for key,c,r,m in [('Annunciator',(.057,.022,.013),.27,.04),
            ('Guard',(.31,.013,.009),.38,.12),('Ochre',(.71,.37,.019),.45,.01),
            ('Bakelite',(.014,.016,.019),.46,.08),('Parkerizing',(.054,.061,.073),.39,.47),
            ('Anodized',(.115,.129,.118),.45,.5),('Loom',(.36,.31,.199),.61,.02)]:
        paint(key,c,r,m)
    # Retain the shell, pressure band and nose-well relief. Discard ALL prior
    # inserts including the six faces, slab and shelf accessories.
    liner=objects['PressureBay']
    omit(liner,lambda a,b,v: b.z-a.z<.38)
    shell=kit('Demister')
    detail.coaming(objects,shell,lambda x,y,z:Vector(F5E.eye)+Vector((x,y,z)))
    join(liner,shell)
    rows=[passive(key,out) for key in ('08','09','10b')]
    print('STATION',rows)
    (out/'station.json').write_text(json.dumps(rows,indent=2))
    lens_crown(objects)
    sight(objects)
    aft(objects)
    glazing(objects)


def lens_crown(objects):
    # Extend the original edge as one continuous optical plate up to a
    # shallow arch. Both optical planes retain all four surveyed points.
    ob=objects['OpticalSight_CombinerGlass']
    old=ob.data
    points={tuple(v.co) for v in old.vertices}
    assert len(points)==8
    low=min(p[2] for p in points)
    high=max(p[2] for p in points)
    assert abs(low)<1e-5 and abs(high-.103)<1e-5
    half=max(p[0] for p in points)
    edges=[sorted(p[1] for p in points if p[0]>0 and p[2]==z) for z in (low,high)]
    verts,faces=[],[]
    slices=32
    for k in range(2):
        y0,y1=edges[0][k],edges[1][k]
        verts.extend([(-half,y0,low),(half,y0,low)])
        for j in range(slices+1):
            f=1-2*j/slices
            dz=.012*(1-f*f)
            verts.append((f*half,y1+dz*(y1-y0)/(high-low),high+dz))
    assert points.issubset(verts)
    n=slices+3
    faces.extend([list(range(n)),list(reversed(range(n,2*n)))])
    for i in range(n):
        j=(i+1)%n
        faces.append((i,n+i,n+j,j))
    data=bpy.data.meshes.new('CombinerLamination')
    data.from_pydata(verts,[],faces)
    data.materials.append(old.materials[0])
    data.update()
    ob.data=data
    if not old.users:
        bpy.data.meshes.remove(old)


def sight(objects):
    s=kit('Binnacle')
    eye=Vector(F5E.eye)
    def p(x,y,z):
        return eye+Vector((x,y,z))
    # The cockpit insert supplied the upper surface of the rolled hood.
    # At low external sight angles the underside also needs a continuous
    # return. Carry the same arch past the casting to the light-tight
    # forward baffle. Two fillet radii at the rear rolled edge.
    for sign,_ in SIDES:
        liner=[]
        for i in range(51):
            f=i/50
            u=.117+.294*(1.53*f-.53*f*f)
            z=-.084-.153*max(0.,(u-.121)/.304)**3
            back=.614+.044*(u/.423)**2
            profile=[(back+.00046,z-.008),(back+.00046,z-.0098),(back+.002,z-.01126),
                     (back+.004,z-.01175),(.691,z-.0126),(.718,z-.0136),
                     (.72,z-.0164),(.721,min(-.264,z-.028)),
                     (.739,min(-.264,z-.028)),(.739,z-.0065),(back+.004,z-.0065)]
            liner.append([s.vertex(p(sign*u,y,h)) for y,h in profile])
        s.strips(liner,lambda j:'Seal' if j<4 else 'Bakelite' if j<7 else 'Depth',
                 sign<0,True,'Bakelite')
        s.pipe([p(sign*(.169+i*.022),.693,-.0986-.153*((.048+i*.022)/.304)**3)
                for i in range(9)],.00115,'Graphite',8)
    # The P-12c glass origin and all three ray intersections are immutable.
    # Fit new scalloped supports to this specific glass inclination.
    for side,_ in SIDES:
        a=side*X
        s.slab([p(side*.068,y,z) for y,z in ((.646,-.052),(.675,-.052),(.704,-.046),
               (.684,-.031),(.666,.009),(.653,.041),(.646,.047),(.640,.043),(.656,-.011))],
               a*.0065,'Parkerizing','Gunmetal')
        s.pipe([p(side*.067,.680-.037*f,-.051+.103*f) for f in (0,.2,.55,.9,1)],
               .0035,'Anodized',10)
        turn(s,p(side*.074,.670,-.021),a,[(0,.008),(.002,.008),(.004,.007)],14,
             ['Gunmetal','Steel'],'Parkerizing')
        bolt(s,p(side*.078,.67,-.021),a,.0032)
        # Return cheek extends down under the cowl into the end of the casting.
        s.slab([p(side*x,.668,z) for x,z in ((.336,-.175),(.368,-.18),(.397,-.201),
               (.413,-.234),(.413,-.334),(.36,-.356),(.347,-.271))],Y*.047,'Bakelite','Parkerizing')
        s.pipe([p(side*x,.666,z) for x,z in ((.359,-.167),(.377,-.183),
                (.393,-.202),(.40,-.221),(.407,-.241),(.407,-.284))],.0045,'Seal',9)
        for z in (-.225,-.299):
            bolt(s,p(side*.384,.667,z),-Y)
        # Shaped side liner and retaining strip follow the visible consoles.
        s.slab([p(side*.399,y,z) for y,z in ((-.135,-.447),(-.113,-.22),(.588,-.232),
                (.67,-.247),(.693,-.302),(.641,-.507),(.252,-.52),(-.08,-.498))],
                a*.017,'Tub','Parkerizing')
        s.pipe([p(side*.396,y,z) for y,z in ((-.09,-.28),(.385,-.294),(.535,-.299),(.64,-.338))],
               .007,'Anodized')
        for y in (.07,.34,.554):
            block(s,p(side*.398,y,-.291),(.015,.024,.042),'Tub')
            bolt(s,p(side*.390,y,-.291),-a)
        for j in range(3):
            s.pipe([p(side*(.386-j*.008),y,z) for y,z in
                    ((.514,-.442),(.566,-.402),(.605,-.382),(.66,-.379),(.708,-.354))],
                    .004,'Bakelite' if j!=1 else 'Loom')
        block(s,p(side*.378,.60,-.386),(.034,.014,.022),'Parkerizing')
        block(s,p(side*.364,.514,-.463),(.075,.045,.052),'Tub')
    # Stick boot returns into the bucket floor, behind the centre pedestal.
    for i in range(1):
        rings=[]
        for r,z in ((.094,-.78),(.092,-.768),(.074,-.754),(.081,-.75),
                    (.069,-.739),(.056,-.736),(.059,-.730),(.038,-.719),(.019,-.709)):
            rings.append([s.vertex(p(.875*r*math.cos(a),.295+.84*r+.81*r*math.sin(a),
                   z+.002*math.cos(3*a))) for a in np.arange(20)*math.tau/20])
        s.strips(rings,'Seal',loop=True)
        block(s,p(0,.386,-.824),(.188,.177,.097),'Tub',.014)
    join(objects['PressureBay'],s)


def aft(objects):
    from hood_links import mounts,legs
    from mathutils.bvhtree import BVHTree
    hull=objects['Airframe'].data
    tree=BVHTree.FromPolygons([v.co for v in hull.vertices],[f.vertices[:] for f in hull.polygons])
    lid=objects['Canopy']
    s=kit('AftDeck')
    h=kit('HoodCrown')
    surface=BVHTree.FromPolygons([v.co.copy() for v in lid.data.vertices],
            [f.vertices[:] for f in lid.data.polygons if lid.data.materials[f.material_index].name=='Optical'])
    def inner(x,y,depth=.002):
        beam=Vector((x,y,2.16))-lid.location
        q=surface.ray_cast(beam,Z)[0]
        assert q,(x,y)
        return q-Z*depth
    # Form a stepped dished pressure bulkhead on the real sloped diaphragm.
    def skin(x,z,d=0):
        hit=tree.ray_cast((x,1.415,z),-Y)[0]
        assert hit and hit.y>.82,(x,z,hit)
        return hit+Y*d
    def arch(t,r,off):
        return skin(.365*r*math.cos(t),2.044+.387*r*math.sin(t),off)
    rows=[[s.vertex(arch(j*math.pi/48,r,d)) for j in range(49)] for r,d in
          ((1.044,-.012),(1.038,.021),(1.01,.034),(.97,.034),(.955,.028),
           (.95,.009),(.742,.009),(.723,.017),(.694,.017),(.68,.01),(.11,.01))]
    s.strips(rows,['Tub','Anodized','Tub','Anodized','Parkerizing','Graphite',
                    'Anodized','Parkerizing','Gunmetal','Bakelite'],True)
    s.face(rows[-1],'Bakelite',True)
    for j in range(1,30,2):
        bolt(s,arch(math.pi*j/30,.99,.034),Y,.0044)
    # Deep channel with a hemmed front edge and two levels of equipment.
    shelves=[]
    for x in (-.358,-.326,-.289,-.23,-.17,0,.17,.23,.289,.326,.358):
        fore=1.39-.066*ease(.25,.36,abs(x))
        aft=skin(x,2.044).y-.017
        shelves.append([s.vertex((x,y,z)) for y,z in
          ((aft,2.016),(fore-.03,2.016),(fore-.007,2.014),(fore,2.008),
           (fore,1.974),(fore-.006,1.97),(fore-.03,1.97),(aft,1.954))])
    s.strips(shelves,lambda k:('Tub','Anodized','Steel','Tub','Parkerizing','Gunmetal','Tub','Tub')[k],
             flip=True,loop=True,caps='Tub')
    for side,label in SIDES:
        axis=X*side
        a,b=mounts(side)
        crown=[]
        for t in (-.076,-.060,-.039,-.018,0,.018,.039,.060):
            # Bonded shoe extends back into the opaque skirt.
            y=b.y+t
            crown.append([h.vertex(inner(side*(b.x*side+x),y,d))
                         for x,d in ((-.050,.0007),(-.051,.003),(-.045,.008),(-.034,.009),
                         (-.025,.015),(.036,.015),(.046,.010),(.05,.006),(.05,.0007))])
        h.strips(crown,lambda k:['Seal','Seal','Anodized','Anodized','Parkerizing',
                 'Anodized','Seal','Seal','Seal'][k],side>0,True,'Anodized')
        for offset in (-.023,.023):
            q=inner(b.x+side*offset,b.y-.073,.004)
            h.pipe([q,inner(b.x+side*offset,1.147,.008),
                    inner(b.x+side*offset,1.097,.01)],.007,'Parkerizing',10)
        # Gusset into the transverse shelf, separate rotating knuckles.
        block(s,a-Z*.032,(.106,.121,.020),'Anodized')
        for q in (-1,1):
            pad=a+axis*(.024*q)
            s.slab([pad+Y*f+Z*z for f,z in ((-.048,-.019),(-.019,.012),
                    (-.009,.018),(.009,.018),(.047,-.02))],axis*(.009*q),'Tub','Anodized')
            bolt(s,pad+Y*.041-Z*.021,Z)
            top=b-lid.location+axis*(.024*q)
            h.slab([inner(top.x,y,.009) for y in (1.23,1.267,1.33)]+[top+Y*f+Z*z for f,z in
                    ((.022,.004),(.01,-.014),(-.009,-.015),(-.019,-.008))],
                    axis*(.008*q),'Parkerizing','Anodized')
        for surf,base in ((h,b-lid.location),(s,a)):
            turn(surf,base,axis,[(-.036,.009),(-.032,.011),(.032,.011),(.035,.009)],
                 14,'Steel','Anodized')
            bolt(surf,base+axis*.035,axis,.007)
        # Match the 6150 silhouette of a dog-legged pair with inset webs.
        for i,(pose,run) in enumerate(zip(legs(side,Matrix.Identity(4)),(.302,.310))):
            bar=kit(('Deck_Link_' if i==0 else 'Hood_Link_')+label)
            dx=-.010 if not i else .010
            def p(y,z,x=dx):
                return axis*x+Y*y+Z*z
            for w,offset,mat in ((.008,0,'Anodized'),(.001,.009,'Parkerizing')):
                span=.019 if not offset else .010
                bar.slab([p(y,z,dx+offset-w) for y,z in
                    ((-span,.016),(-span,.082),(.006-span,.124),(.008-span,run-.025),
                     (0,run-.0125),(span,run-.022),(.008+span,.09),(span,.016))],
                     2*w*axis,mat,'Tub')
            for z in (0,run):
                split_sleeve(bar,p(0,z),axis,(.0114 if not z else .0094,.019),(-.009,.009),18,'Anodized')
            if i:
                turn(bar,p(0,run,0),axis,[(-.023,.011),(-.019,.009),(.019,.009),(.023,.011)],
                     14,'Steel','Parkerizing')
                bolt(bar,p(0,run,.023),axis,.008)
            obj=bar.emit()
            obj.rotation_mode='QUATERNION'
            obj.matrix_local=pose
        # Electrical tray against diaphragm and paired connections with stand-offs.
        cx=side*.148
        top=2.274 if side<0 else 2.31
        # Flanged instrument tray beds into the sloping back wall.
        for x in (cx-.042,cx+.042):
            for z in (top-.092,top-.009):
                s.rod(skin(x,z,-.003),(x,1.003,z),.012,'Tub',10,caps=True)
        block(s,(cx,.984,top-.052),(.115,.089,.136),'Bakelite',.009)
        block(s,(cx,1.029,top-.05),(.108,.009,.126),'Parkerizing')
        for x in (cx-.042,cx+.042):
            for z in (top-.102,top+.002):
                bolt(s,Vector((x,1.034,z)),Y,.004)
        for j in range(3):
            p=Vector((cx+side*(j-1)*.028,1.032,top-.046))
            turn(s,p,Y,[(0,.012),(.009,.012),(.011,.009),(.021,.009)],10,'Anodized','Steel')
            q=Vector((side*(.109+.023*j),1.19-.012*j,2.016))
            cable(s,[p+Y*.02,p+Y*.055,p+Y*.078-Z*.021,p+Y*.085-Z*.061,
                     q-Y*.015+Z*.098,q+Z*.066,q+Z*.012],.0056,
                     ['Loom','Bakelite','Anodized'][j],9,.032)
            for h0 in (.029,.034,.067):
                turn(s,q,Z,[(h0,.0063),(h0+.002,.0063)],10,'Steel' if h0<.032 else 'Seal')
            turn(s,p,Y,[(.01,.0105),(.013,.0105),(.013,.008)],12,'Steel')
            turn(s,q,Z,[(-.003,.01),(.014,.01),(.018,.007)],10,'Parkerizing','Steel')
        block(s,(cx,1.114,top-.077),(.095,.008,.01),'Anodized')
        for x in (cx-.043,cx+.043):
            block(s,(x,1.075,top-.077),(.009,.081,.011),'Parkerizing')
            bolt(s,Vector((x,1.118,top-.077)),Y,.004)
        # Slotted backrest support, torque tube and ferrules are visible
        # past the headbox in the single-seat walkaround.
        mid=Vector((side*.133,1.33,2.137))
        base=mid-Z*.115
        eye_plate(s,mid,axis,Y,(.051,.043),.028,.013,'Tub','Anodized')
        for k in (-1,1):
            s.slab([mid+Y*y+Z*z for y,z in ((.048*k,-.001),(.025*k,-.024),
                    (.006*k,-.12),(.054*k,-.128))],axis*.013,'Tub','Anodized')
        block(s,base,(.059,.122,.018),'Parkerizing')
        for dy in (.044,-.044): bolt(s,base+Z*.009+Y*dy,Z)
        q=mid+Z*.049
        s.slab([q+Y*y+Z*z for y,z in ((-.036,-.016),(-.015,.059),(.007,.096),
                (.027,.097),(.046,.006),(.043,-.027),(.026,-.019))],axis*.013,'Tub','Steel')
        for center,r in ((q+Y*.014+Z*.079,.009),(base+Z*.04,.016),(q,.021)):
            turn(s,center,axis,[(-.016,r),(.013,r),(.017,r*1.16),(.025,r*1.16),(.028,r)],
                 16,['Parkerizing','Anodized','Steel','Anodized'],'Parkerizing')
            bolt(s,center+axis*.028,axis,r*.58)
        s.rod(q,q-axis*.133,.016,'Anodized',18)
        cable(s,[base+axis*.035-Z*.021,base+axis*.035+Z*.060,
                 q+axis*.039-Y*.018,q+axis*.028+Y*.013+Z*.074,
                 q+axis*.012+Y*.015+Z*.084],.005,'Loom',9)
        post=Vector((side*.306,1.238,2.017))
        block(s,post+Z*.035,(.062,.118,.073),'Parkerizing',.007)
        for j in range(2):
            port=post+Z*.037+X*(j*2-1)*.013
            turn(s,port,Y,[(.058,.011),(.064,.011),(.070,.009)],10,'Steel','Bakelite')
            s.pipe([port+Y*.069,port+Y*.093,port+Y*.106-Z*.011,
                    port+Y*.109-Z*.028,port+Y*.109-Z*.046],.005,'Seal',9)
        # Cushion-rail cross shaft with retained clamp rings.
        turn(s,Vector((0,1.265,2.025)),axis,[(0,.012),(.165,.012),(.17,.015),
             (.18,.015),(.183,.012),(.197,.012),(.201,.01)],14,
             ['Parkerizing','Anodized','Steel','Tub','Steel','Parkerizing'])
        block(s,(side*.188,1.265,2.018),(.024,.048,.052),'Tub')
        bolt(s,Vector((side*.201,1.265,2.025)),axis,.007)
    join(lid,h)
    s.emit()


def glazing(objects):
    lid=objects['Canopy']
    paint('WindscreenEdge',(.045,.125,.121),.19,.16,.65)
    glass=paint('OCS_CANOPY_GLASS',(.095,.204,.231),.065,.035,.196)
    # Preserve the crown surface itself. Replace the competing short strips,
    # their two rows of dots and the small boot with a continuous folded rail.
    def obsolete(a,b,v):
        a=a+lid.location
        b=b+lid.location
        return (min(abs(a.x),abs(b.x))>.41 and a.x*b.x>0 and b.z<2.098 and
             ((b.y-a.y)>.56 or (min(abs(a.x),abs(b.x))>.427 and b.x-a.x<.026)))
    omit(lid,obsolete)
    # Bed the tips of the two original metal hoops inside the rubber.
    # Leave every optical vertex in its original place.
    for v in lid.data.vertices:
        q=v.co+lid.location
        if abs(q.x)>.43 and (q.y<1.36 or q.y>2.175):
            d=7.3405-q.y
            for _ in range(6): d=7.3405-q.y+.255*ease(5.41,6.32,d)
            w,z,_=arch_dims(d)
            maximum=w+.001+.007*ease(.011,.025,q.z-z)
            if abs(q.x)>maximum:
                v.co.x=math.copysign(maximum,q.x)
    # Develop the untextured canopy hoop onto a vacant part of the wing
    # sheet. The angle follows the perimeter of the actual moving hoop,
    # eliminating a texture seam across its crown or down either flank.
    mesh=lid.data
    frame=mesh.materials.find('Frame')
    mesh.materials.append(bpy.data.materials['Wing'])
    layer=mesh.uv_layers.active.data
    count=0
    for face in mesh.polygons:
        if face.material_index!=frame:continue
        center=face.center+lid.location
        if center.y>1.437 or center.z<2.04:continue
        if face.normal.dot(Vector((center.x,0,center.z-2.04)))<.24:continue
        face.material_index=len(mesh.materials)-1
        for i in face.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co+lid.location
            u=24+675*math.atan2(abs(x),z-2.04)
            v=784+1500*(y-.97)
            assert 20<u<1112 and 780<v<1550,(x,y,z,u,v)
            layer[i].uv=(u/4096,1-v/4096)
        count+=1
    assert count>200,count
    rail=kit('HoodRail')
    rubber=kit('SealCorners')
    paint('Sash',(.348,.396,.436),.436,.318)
    # Fine anodized plinth against the pressure shell. The fixed sill is
    # deliberately duller than the hoop directly above it.
    base=paint('SillReturn',(.322,.369,.411),.57,.132)
    for name in ('Airframe','Fittings'):
        mesh=objects[name].data
        band=mesh.materials.find('Frame')
        mesh.materials.append(base)
        for f in mesh.polygons:
            if f.material_index!=band:continue
            x,y,z=f.center
            if abs(x)>.401 and 1.178<y<2.70 and 2.<z<2.068:
                f.material_index=len(mesh.materials)-1
    for sign,label in SIDES:
        def station(d):
            w,z,_=arch_dims(d)
            y=7.3405-d+.255*ease(5.41,6.32,d)
            return Vector((sign*w,y,z))-lid.location
        rows=[]
        ds=[5.122,5.123,5.126,5.131,5.144,5.155,5.163]+[5.164+i*.004 for i in range(11)]
        ds+=[5.214+i*.0265 for i in range(37)]+[6.18,6.205,6.227,6.25,6.266,6.274,6.276,6.278,6.279]
        for d in ds:
            at=station(d)
            front=1-ease(5.157,5.208,d)
            aft=ease(5.9,6.17,d)
            # Flange turns up into both bows. The bottom bead bears on
            # SillSeal while the rigid return clears the longeron.
            top=.051+.027*front+.025*aft
            taper=(1-ease(5.122,5.128,d))+ease(6.273,6.279,d)
            k=.008-.0029*taper
            # Bring the rolled edge in with the flange at the two ends.
            # A constant-width bead rolls back on itself at the narrow tip.
            u=k/.008
            section=[(-.011,.007),(.001,.006),(.0047*u,.0066),(.0053*u,.009),
                     (.0054*u,.012),(.0061*u,.013),(k-.0008*u,.0133),(k,.0142),(k,.017),
                     (k,top-.007),(k-.0005,top-.005),(k-.002,top-.004),
                     (.003,top-.004),(.001,top-.0034),(.0005,top-.002),
                     (-.001,top),(-.005,top),(-.0065,top-.0006),(-.008,top-.002),
                     (-.015,top-.003),(-.016,top-.006),(-.015,.025),(-.014,.012)]
            # Curve the flange end into the rear hoop, distinct from the
            # rubber return that continues underneath it.
            setback=.014*ease(6.241,6.279,d)
            rows.append([rail.vertex(at+Vector((sign*x,setback*ease(.012,.070,h)*
                (1-ease(.061,.079,h)*.3),h))) for x,h in section])
        finishes=('Seal','Seal','Seal','Seal','Gunmetal','Parkerizing','Steel','Sash',
                  'Sash','Sash','Sash','Sash','Gunmetal','Seal','Seal','Seal','Seal',
                  'Seal','Parkerizing','Parkerizing','Parkerizing','Anodized','Seal')
        # Rounded heel pad let into the fixed pressure band below the
        # rebate, behind the moving flange. Blend out into the arc.
        r=[]
        for h,recess in ((-.005,0),(.004,0),(.009,0),(.013,0),(.016,.0003),
                         (.020,.001),(.023,.003)):
            r.append([rubber.vertex((sign*(.437+x-recess),y,2.035+h)) for x,y in
                      ((-.011,1.295),(.001,1.295),(.002,1.297),(.002,1.301),(.001,1.3035),
                       (-.008,1.3035),(-.011,1.302))])
        rubber.strips(r,'Seal',sign<0,True,'Seal')
        # Continue the lower cord over the last 9 mm of the glazing. A
        # moulded rebate moving with the hood ends ahead of the fixed pad.
        tip=[]
        for y,h,dx in ((1.316,0.,0.),(1.308,.0001,0.),(1.306,.0005,.0004),
                       (1.3054,.0013,.0012)):
            tip.append([rail.vertex(Vector((sign*(x-dx),y,z+k*h))-lid.location)
                  for x,z,k in ((.4375,2.0404,1),(.4418,2.0404,1),(.4425,2.0415,1),
                        (.4425,2.0467,-1),(.4418,2.0478,-1),(.4376,2.0478,-1))])
        rail.strips(tip,'Seal',sign<0,True,'Seal')
        rail.strips(rows,lambda j:finishes[j],sign<0,True,'Seal')
        for d in (5.162,5.269,5.379,5.494,5.611,5.749,5.912,6.064,6.203):
            p=station(d)+X*(sign*.008)+Z*(.032+.005*ease(5.92,6.16,d))
            # Flush countersunk screws on the moving rail, with a fine cut
            # across a plated head to continue the windscreen bow rhythm.
            turn(rail,p,sign*X,[(-.0011,.0046),(.00011,.0046),(.00022,.004),
                 (.00025,.00395)],20,['Gunmetal','Parkerizing','SillReturn'],'Anodized')
            axis=(Y*math.cos(d*9)+Z*math.sin(d*9))*.00272
            a=p+sign*X*.00027
            rail.rod(a-axis,a+axis,.00043,'Parkerizing',7,caps=True)
        for d in (5.25,5.75,6.04):
            v=station(d)-X*(sign*.022)+Z*.042
            block(rail,v,(.014,.054,.023),'Parkerizing')
            for y in (-.017,.017):
                bolt(rail,v-X*(sign*.007)+Y*y,-sign*X,.0045)
    join(objects['Fittings'],rubber)
    join(lid,rail)
    for obj in (lid,objects['Glazing']):
        mesh=obj.data
        opt=mesh.materials.find('Optical')
        assert opt>=0
        mesh.materials[opt]=glass
        # Fore-to-aft V and transverse arc U. Keep these on the source
        # even though the clear inspection shader needs no image sampler.
        uv=mesh.uv_layers.active.data
        boundaries={}
        for f in mesh.polygons:
            if f.material_index!=opt: continue
            for i in f.loop_indices:
                x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co+obj.location
                uv[i].uv=(.5+math.atan2(x,z-1.89)/math.pi,(y-.9)/2.18)
            for i,j in zip(f.vertices,list(f.vertices[1:])+[f.vertices[0]]):
                if (j,i) in boundaries: del boundaries[j,i]
                else: boundaries[i,j]=1
        edge=kit('AcrylicReturn')
        for i,j in boundaries:
            verts=[mesh.vertices[k] for k in (i,j)]
            a,b=[v.co for v in verts]
            # Close only the exposed section. One transmissive interface
            # avoids sorting two transparent shells at cockpit distances.
            # The laminated edge beds into a rabbet in the moving bow.
            # Keep the full section inside the line of the rigid rim.
            v=(b-a).normalized()
            off=.012*(verts[0].normal+verts[1].normal).normalized().cross(v)
            def land(p):
                q=p+off
                if obj==lid:
                    q.y=min(q.y,2.214-obj.location.y)
                return edge.vertex(q)
            edge.face([land(p) for p in (b,a,a-.006*verts[0].normal,
                     b-.006*verts[1].normal)],'WindscreenEdge')
        join(obj,edge)
