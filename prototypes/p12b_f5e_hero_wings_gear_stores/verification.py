"""Audit the assembled aircraft at the actual rig pivots before batching.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import radians, atan2, tau, sin, cos
import json
from pathlib import Path
import tomllib
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from f5e_exterior import F5E,PROFILE,MAIN_AXLE_D,NOZZLE_D,NOZZLE_X,NOZZLE_Z
from f5e_exterior.wings_gear_stores import gl, TREAD, TIP


def verify(hull,root):
    meshes = {o.name:o for o in (*root.children_recursive,*hull.children_recursive) if o.type=="MESH"}
    hull_tris = sum(len(o.data.loop_triangles) for o in hull.children_recursive if o.type=="MESH")
    print("Installed hull triangles",hull_tris)
    assert hull_tris<=65000
    manifest = tomllib.loads(Path(__file__).with_name("asset_manifest.toml").read_text(encoding="utf8"))
    required = set(manifest["required_node_names"])
    controls = set(manifest["required_control_ids"])
    assert required <= meshes.keys() and len(required)==20
    assert controls <= {o.get("ocs_control_id") for o in meshes.values()} and len(controls)==5
    print("Verified",len(required),"required nodes and",len(controls),"required control IDs")
    axles = {}
    motion = {k:json.loads(o["ocs_motion"]) for k,o in meshes.items() if "ocs_motion" in o}
    data = {k:([v.co.copy() for v in o.data.vertices],[t.vertices[:] for t in o.data.loop_triangles])
            for k,o in meshes.items()}
    def tree(name,u=0):
        verts,faces = data[name]
        mx = meshes[name].matrix_world.copy()
        if u:
            spec = motion[name]
            x,y,z = spec["axis"]
            angle = radians(abs(u)*spec["travel"][0 if u<0 else 1])
            rot = Matrix.Rotation(angle,4,Vector((x,-z,y)))
            v = Vector((.23,-.32,.27))
            assert (Vector(gl(rot@v))-Matrix.Rotation(angle,4,Vector((x,y,z)))@Vector(gl(v))).length<1e-6
            if "jack" in spec:
                jack = spec["jack"]
                a,p = [Vector((x,-z,y)) for x,y,z in (jack["origin"],jack["pin"])]
                delta = a+rot@p
                mx = Matrix.Translation(mx.translation)@Matrix.Rotation(atan2(-delta.z,-delta.y),4,"X")
                if spec.get("extend"):
                    mx = mx@Matrix.Diagonal(Vector((1,delta.length/(a+p).length,1,1)))
                    end = mx@Vector((0,-(a+p).length,0))
                    assert (end-mx.translation-delta).length<1e-5
            else:
                mx = mx@rot
        pts = [mx@v for v in verts]
        return BVHTree.FromPolygons(pts,faces,all_triangles=True),pts,faces
    fixed = {n:tree(n) for n in meshes if n not in motion or motion[n]["group"]=="Stations"}
    joints = {}
    for suffix in ("_L","_R"):
        for k in ("LandingGear_Main","MainDoor_Strut"):
            joints[k+suffix] = "MainBearing"+suffix
        joints["SpeedBrake"+suffix] = "BrakeBearing"+suffix
        joints["BrakeJack"+suffix] = "JackBearing"+suffix
        joints["MainDoor_Inboard"+suffix] = "InboardBearing"+suffix
        joints["TrunnionDoor"+suffix] = "CuffBearing"+suffix
        for control in ("LeadingEdgeFlap","TrailingEdgeFlap","Aileron"):
            joints[control+suffix] = "WingBearing"+suffix
    for n in ("NoseDoor_Forward","NoseDoor_Aft","LandingGear_Nose"):
        joints[n] = "NoseBearing"
    fail = {}
    tests = 0
    def check(name,t,a,b):
        nonlocal tests
        tests += 1
        hits = a[0].overlap(b[0])
        if joints.get(name[0])==name[1]:
            assert hits,("lost bearing",name,t)
            return
        if not hits:
            return
        if name not in fail or fail[name][1]<len(hits):
            points = [a[1][k] for i,j in hits for k in a[2][i]]
            span = [(round(min(v[j] for v in points),3),round(max(v[j] for v in points),3)) for j in range(3)]
            fail[name] = round(t,2),len(hits),span
    def obstacles(n,current,t):
        for label,other in fixed.items():
            if n.startswith("J85_Feather") and label=="J85_"+n.split("_")[2]:
                # Each actuator is captured on its own collar.
                continue
            check((n,label),t,current,other)

    # Rebuild the exact fixed surface without the captured hinge pins.
    # Include the ceramic tiles, transition sleeve and all fixed internals.
    for side,label in ((-1,"L"),(1,"R")):
        engine = "J85_"+label
        mask = meshes[engine].vertex_groups["Liner"].index
        ids = {v.index for v in meshes[engine].data.vertices if any(g.group==mask for g in v.groups)}
        _,pts,faces = fixed[engine]
        tris = [t for t in faces if ids.issuperset(t)]
        assert tris and len(tris)<len(faces)
        liner = BVHTree.FromPolygons(pts,tris,all_triangles=True),pts,tris
        names = ["J85_Feather_%s_%02d"%(label,j) for j in range(32)]
        for i in range(101):
            t = i/100
            leaves = [tree(n,t) for n in names]
            for j,(n,leaf) in enumerate(zip(names,leaves)):
                check((n,engine+"_liner"),t,leaf,liner)
                # Every pair, including like-layer neighbours and wraparound.
                for k in range(j):
                    check((n,names[k]),t,leaf,leaves[k])
            # Probe the hinge bridge, middle and narrow end for daylight.
            for length in (.106,.111,.119,.135,.23,.35,.361):
                origin = F5E.point(side*NOZZLE_X,NOZZLE_D+length,NOZZLE_Z)
                for k in range(256):
                    a = tau*k/256
                    ray = (cos(a),0,sin(a))
                    start = (k//16)*2
                    surfaces = (leaves[start],leaves[start+1],leaves[(start+2)%32],liner)
                    assert any(part[0].ray_cast(origin,ray,.221)[0] is not None
                               for part in surfaces),(engine,t,k,length)
        print(engine,"101 poses, 496 leaf pairs and 32 liner checks per pose")
    for n,spec in motion.items():
        group = spec["group"]
        if group not in ("Slats","Flaps","Roll","Brakes","Gear","NoseDoors","Nozzles"):
            continue
        samples = 36
        for i in range(-samples if group=="Roll" else 0,samples+1):
            t = i/samples
            current = tree(n,t)
            obstacles(n,current,t)
        if group in ("Slats","Flaps","Brakes") and "jack" not in spec:
            neutral,full = tree(n)[1],tree(n,1)[1]
            assert min(v.z for v in full)<min(v.z for v in neutral)-.02,n
        if n.startswith("SpeedBrake"):
            mesh = tree(n)[0]
            side = 1 if n.endswith("_R") else -1
            for i in range(4):
                for j in range(8):
                    x = side*(.289+(i+.5)*.327/4)
                    d = 8.236+(j+.5)*.692/8
                    for k in (0,.019,.03):
                        ray = F5E.point(x+side*k,d,0)
                        assert bool(mesh.ray_cast(ray,(0,0,1))[0])==(k>.024)
        if n.startswith("LandingGear"):
            pts = tree(n)[1]
            parts = []
            for key in ("Tyre","Leg"):
                idx = meshes[n].vertex_groups[key].index
                ids = {v.index for v in meshes[n].data.vertices if any(g.group==idx for g in v.groups)}
                if key=="Tyre":
                    axles[n] = Vector(tuple((min(pts[i][k] for i in ids)+max(pts[i][k] for i in ids))*.5
                                            for k in range(3)))
                tris = [tri for tri in data[n][1] if ids.issuperset(tri)]
                assert tris
                parts.append((BVHTree.FromPolygons(pts,tris,all_triangles=True),pts,tris))
            check((n,"Tyre versus leg and hoses"),0,parts[1],parts[0])
            axle = min(pts,key=lambda v:v.z)
            assert abs(axle.z)<1e-5
            stowed = tree(n,1)[1]
            if "Nose" in n:
                assert max(p.y for p in stowed)>axle.y+.9
            else:
                assert max(abs(p.x) for p in stowed)<1.75
    for i in range(51):
        t = i/50
        poses = {k:tree(k,min(1,max(0,(t-.15)/.7)) if sp["group"]=="Gear" else max(0,(t-.85)/.15))
                 for k,sp in motion.items() if sp["group"] in ("Gear","NoseDoors")}
        for k,(n,part) in enumerate(poses.items()):
            for label,other in list(poses.items())[:k]:
                check((n,label),t,part,other)
    for sign in ("_L","_R"):
        for i in range(17):
            for j in range(9):
                check(("Flap"+sign,"Aileron"+sign),i/16,tree("TrailingEdgeFlap"+sign,i/16),
                      tree("Aileron"+sign,j/4-1))
        for station in ("Tip","Outbd","Inbd"):
            fit = fixed["Station_"+station+sign][0].overlap(fixed["WingBox"+sign][0])
            assert fit,(station,sign)
    assert fixed["Station_CL"][0].overlap(fixed["Airframe"][0])
    for name,info in fail.items():
        print("INTERSECTION",*name,*info)
    print("Tested",tests,"pairs,",len(fail),"pairs with contacts")
    assert not fail,fail
    assert abs(2*TREAD-3.81)<1e-6
    assert abs(MAIN_AXLE_D-F5E.nose_axle_d-5.156)<1e-6
    left,right = (axles["LandingGear_Main_"+side] for side in ("L","R"))
    assert abs(right.x-left.x-PROFILE["main_gear_tread_m"])<1e-6
    for main in (left,right):
        assert abs(axles["LandingGear_Nose"].y-main.y-PROFILE["wheelbase_f5e_m"])<1e-6
    tips = [side*max(side*v.x for v in fixed["Station_Tip_"+suffix][1])
            for side,suffix in ((-1,"L"),(1,"R"))]
    assert all(abs(abs(x)-TIP)<1e-6 for x in tips)
    assert abs(tips[1]-tips[0]-PROFILE["wingspan_with_rails_m"])<1e-6
    assert {k for k in fixed if k.startswith("Station_")} == {
        k for k,v in motion.items() if v["group"]=="Stations"}
    assert len([k for k in fixed if k.startswith("Station_")])==7
    print("8.128 m rail span / 3.810 m tread / 5.156 m wheelbase")
