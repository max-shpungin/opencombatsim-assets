"""F-5E front console module, including the P-02 three-piece assembly.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Call build_front_consoles_pedestal(scratch) from a metric Blender scene.
Only the new geometry is batched. All dimensions inside a panel are mm,
with +X right, +Y towards the top of the lettering and +Z out of the face.
"""
from importlib.util import module_from_spec, spec_from_file_location
from math import acos, ceil, cos, radians, sin
from pathlib import Path
import tomllib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

from ocs_loft.subd_cage import loft_station_profiles
from ocs_mil_std.controls import stamp_ocs_control_extras
from ocs_mil_std.panels import (
    build_mil_dtl_7788_lightplate, make_ams_std_595_material, ms25212_panel_dimensions_mm,
)
from ocs_mil_std.typography import draw_rounded_segment_mm
from . import (
    GEAR_SUBPANEL_ORIGIN_M, FLAP_WINDOW_ORIGIN_M, THROTTLE_QUADRANT_ORIGIN_M,
    MAIN_PANEL_BOTTOM_Z_M, MAIN_PANEL_Y_M, CONSOLE_LEFT_X_M, CONSOLE_RIGHT_X_M,
    CONSOLE_TOP_Z_M, CONSOLE_RAIL_WIDTH_M, PEDESTAL_ORIGIN_M,
)
from . import avionics as f2

REPO = Path(__file__).resolve().parents[3]
P02 = REPO / "prototypes/p02_f5e_gear_flap_panel/generate_f5e_gear_flap_panel.py"
SPEC_FILE = REPO / "tools/proto/ref_specs/f5e_f2_full_cockpit_2seat/SPEC_SHEET.toml"
SPEC = {c["id"]: c for c in tomllib.loads(SPEC_FILE.read_text("utf8"))["controls"]}
ORIGINS = dict(landing_gear_subpanel=GEAR_SUBPANEL_ORIGIN_M,
               flap_position_window_bezel=FLAP_WINDOW_ORIGIN_M,
               throttle_quadrant_e3=THROTTLE_QUADRANT_ORIGIN_M)
MM = .001
UP = Matrix.Identity(3)


def stamp(node, key, axis=None, span=None):
    row = SPEC[key]
    return stamp_ocs_control_extras(
        node, key, row["ocs_control_kind"], row["ocs_seat_id"],
        row.get("ocs_axis", axis), row.get("ocs_range_deg", span),
        row.get("ocs_detents"), row["ocs_sound_profile"])


def bind(obj, key, kind, axis, span, stops, sound):
    """Ranges are signed end-to-end degrees in the part's Blender frame."""
    obj.name = key
    return stamp_ocs_control_extras(obj, key, kind, 0, axis, span, stops, sound)


def press(obj, key, sound="pushbutton_momentary", travel=-1.8):
    obj["ocs_travel_mm"] = travel
    return bind(obj, key, "momentary", "z", 0, "0.0,1.0", sound)


def configure_p02(scratch, preset, tandem=False):
    """Use a private instance so presets never mutate P-02 or shared builders."""
    spec = spec_from_file_location("front_console_p02", P02)
    g = module_from_spec(spec)
    spec.loader.exec_module(g)
    g.SCRATCH = Path(scratch).resolve()
    g.tandem = False
    # Retain the complete original masks, grooves and wear. Limit uncorrelated
    # dust which otherwise dominates the size of the three lossless images.
    class Enamel(g.Tile):
        def bake(self, ink=g.WHITE, grain=1):
            super().bake(ink, grain * .31)
    g.Tile = Enamel
    (g.GEAR, g.FLAP, g.FACES, g.GRIP, g.GATE, g.SCALE, g.HEAD, g.BEZEL) = g.bake_plates()
    if tandem:
        from .hardware_finish import get
        g.HARDWARE=get(g.SCRATCH)
        from .f2_power import legends
        from .f2_gear import finish
        legends(g)
        finish(g)
    g.INK = g.plain("Quadrant and gear legends", (1, 1, 1), 1, 1)
    map_atlas(g, "Quadrant")
    for attr, code in dict(TUB="FS_36231_DARK_GULL_GRAY", SATIN="FS_37038_INSIGNIA_FLAT_BLACK",
                           CAST="FS_36440_LIGHT_AIRCRAFT_GRAY_CAST_ALUMINUM",
                           CAP="SATIN_BLACK_PHENOLIC", STEEL="CADMIUM_CHROMATE_STEEL",
                           RED="FS_31136_INSIGNIA_RED", GOLD="FS_13538_ORANGE_YELLOW",
                           BONE="MOLDED_PHENOLIC_IVORY").items():
        setattr(g, attr, make_ams_std_595_material(code))
    g.VOID = g.plain("Deep slots", (.001, .001, .002), .92)
    g.RUBBER = g.plain("Black rubber", (.004, .005, .007), .83)
    g.DARK = g.plain("Black oxide steel", (.033, .036, .041), .38, .61)
    g.GRAPHITE = g.plain("Graphite", (.12, .105, .095), .31, .78)
    g.NICKEL = g.plain("Turned nickel", (.46, .43, .37), .34, .81)
    g.AMBER = g.plain("Amber acrylic", (.73, .42, .12), .17)
    g.HONEY = g.plain("Amber ribs", (.56, .32, .073), .21)
    for mat, opacity in ((g.AMBER, .42), (g.HONEY, .29)):
        g.shader(mat).inputs["Alpha"].default_value = opacity
        mat.surface_render_method = "BLENDED"
    g.RUBY = g.plain("Ruby lamp", (.19, .003, .002), .24)
    g.shader(g.RUBY).inputs["Emission Color"].default_value = (.65, .003, .002, 1)
    g.shader(g.RUBY).inputs["Emission Strength"].default_value = .06
    if preset == "assembly":
        assembly_tessellation(g)
    elif preset != "detail":
        raise ValueError("Expected assembly or detail")
    return g


def assembly_tessellation(g):
    """Preserve P-02's authored cages, profiles, articulated parts and UVs."""
    original_turn = g.turn
    original_mesh = g.mesh_part

    def reduced_loft(*args, **kw):
        kw["subd_levels"] = 0 if g.tandem and args[0] in ("Right grip casting","Palm casting") else 1
        return loft_station_profiles(*args, **kw)

    def turned(parent, name, center, profile, mat, basis=UP, n=40, bore=False, tooth=0, tile=None):
        sides = 16 if name.startswith("Breaker") else 32 if tooth else 24 if profile[0][0] > 10 else 16 if profile[0][0] >= 6 else 12
        if name in ("Shank","Canopy pull bezel","Round collar","Window ferrule"):
            sides = n
        if not g.tandem:
            return original_turn(parent,name,center,profile,mat,basis,min(n,sides),bore,tooth,tile)
        # In the installed cockpit a 12-sided 11.9 mm bushing or a 12.6 mm
        # breaker differs from the 16-sided version by <0.22 mm radially.
        # Keep all profile shoulders and the narrow reset band.
        if name in ("Breaker","Round collar"):
            sides = 12
        if name=="Bar skirt":
            # Leave the dished crown, omit only a 0.19 mm shoulder.
            profile = [*profile[:3],*profile[4:]]
            sides = 18
        if name=="Recessed screw" and profile[0][0]<4.05:
            sides = 8
        # Planar mounting lands are already supplied by the lightplate.
        # Open only concealed ends, keeping whole rings around each axis.
        mounted = ("Window ferrule","Round collar","Hex nut","Dzus","Recessed screw","Skirt","Breaker",
                   "Cap","Bat","Bar skirt","Canopy pull bezel","Rolled lip","Diamond ferrule")
        if name not in mounted:
            return original_turn(parent,name,center,profile,mat,basis,min(n,sides),bore,tooth,tile)
        if name in ("Dzus","Recessed screw"):
            from .fasteners import crown
            return crown(g,parent,name,center,profile[0][0],profile[-1][1],basis)
        if name=="Round collar":
            profile = [profile[0],profile[-3],profile[-2],profile[-1]]
        count = min(n,sides)
        verts = [basis@Vector((rad*cos(i*g.tau/count),rad*sin(i*g.tau/count),d))
                 for r,d in profile for i in range(count) for rad in (r-(i%2)*tooth,)]
        faces = g.strip_faces(count,len(profile))[:-2]
        if not bore and name not in ("Round collar","Diamond ferrule"):
            faces.append(list(range(len(verts)-count,len(verts))))
        def uv(face,point):
            u,v,_ = basis.transposed()@point
            return tile.uv(u,v)
        obj = original_mesh(parent,name,center,verts,faces,mat,smooth=not tooth,uv=uv if tile else None)
        # Reorient open lathed shells using their known external circumference.
        if obj.data.polygons[0].normal.dot(basis.col[0])<0:
            obj.data.flip_normals()
        return obj

    def lip(parent, center, r, inner, h, mat, basis=UP, n=32):
        b = min((r-inner)*.32, h*.3, .55)
        section = [(r,0),(r,h-b),(r-b,h),(inner,h),(inner,0)]
        if g.tandem:
            section = [(r,0),(r-b,h),(inner,h),(inner,0)]
        return turned(parent,"Rolled lip",center,section,mat,basis,min(n,24 if r>=8 else 16),True)

    def screw(parent, center, basis=UP, angle=0, r=3.6):
        basis = basis @ Matrix.Rotation(radians(angle), 3, "Z")
        turned(parent, "Recessed screw", center, [(r+.25, 0), (r, .8), (r*.78, 1.3)],
               g.INK, basis, 10, tile=g.HEAD)

    def chamfer(parent, name, center, verts, faces, mat, bevel=0, smooth=False, uv=None):
        if not bevel:
            return original_mesh(parent, name, center, verts, faces, mat, smooth=smooth, uv=uv)
        # Break only hard edges. Long continuous arcs should not acquire
        # extra loops on every station when the rim is chamfered.
        bm = bmesh.new()
        points = [bm.verts.new(v) for v in verts]
        for f in faces:
            bm.faces.new([points[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()
        edges = [e for e in bm.edges if e.calc_face_angle(0) > radians(24)]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
        bm.verts.index_update()
        coords = [v.co.copy() for v in bm.verts]
        indices = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        return original_mesh(parent, name, center, coords, indices, mat, smooth=smooth, uv=uv)

    def arc(root, name, x0, x1, r, depth, mat, angle=55, scale=False):
        count = 21 if angle > 30 else 15
        verts = [(x, radius*sin(a), radius*cos(a))
                 for a in np.linspace(-radians(angle), radians(angle), count)
                 for x, radius in ((x0, r-depth), (x1, r-depth), (x1, r), (x0, r))]

        def uv(face, v):
            return g.SCALE.uv(v.x-(x0+x1)/2, r*g.atan2(v.y, v.z)) if abs(face.normal.x) < .01 else None

        part = g.mesh_part(root, name, (0, 0, -124), verts, g.strip_faces(4, count), mat,
                           uv=uv if scale else None)
        if scale:
            part.data.materials.append(g.INK)
        for f in part.data.polygons:
            if f.index < 4*(count-1) and f.index % 2 == 0:
                f.use_smooth = True
                f.material_index = int(scale and f.index % 4 == 2)

    g.loft_station_profiles = reduced_loft
    g.turn, g.collar, g.screw, g.mesh_part, g.arch = turned, lip, screw, chamfer, arc


def open_mounting_face(obj):
    """The main casting closes this face. Leave the perimeter bevel intact."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    back = max(v.co.y for v in bm.verts)
    faces = [f for f in bm.faces if all(back-v.co.y < 1e-7 for v in f.verts)]
    assert faces, obj.name
    bmesh.ops.delete(bm,geom=faces,context="FACES")
    bm.to_mesh(obj.data)
    bm.free()


def rear_window_legend(g, window):
    """Flanged vertical lightplate between the aft gear and altimeter."""
    # The circular seating land follows the tapered outside of the ferrule.
    # The two studs and the 5.5 mm flange reach the actual panel casting.
    verts = []
    for r,d in [(13,0),(12.34,5.5),(0,5.5),(0,0)]:
        for a in np.arange(32)*g.tau/32:
            u,v = cos(a),sin(a)
            radius = r or min(13.71/max(abs(u),1e-6),31/max(abs(v),1e-6))
            verts.append((radius*u,-d,radius*v))
    g.mesh_part(window,'Rear mounting flange',(11,-6.5,-9),verts,
                g.strip_faces(32,4)[:-2],g.SATIN)
    g.mesh_part(window,'Rear flap legend',(11,-12.056,11.13),
                [(a,0,b) for a,b in g.rect(23.1,5.35)],[(0,1,2,3)],g.INK,
                uv=lambda face,p:g.FLAP.uv(10+p.x,7.8+p.z))
    for z in (-26.4,26.4):
        g.screw(window,(11,-12,z-9),g.FRONT,z,3.35)


def installed_window(g, window, rear=False):
    """Seat the P-02 legend and drum directly on the tandem panel."""
    # The P-02 legend's back is 6.5 mm aft of its origin. Retain the
    # registration of its two fasteners and tile on the new mounting plane.
    window.location.y = MAIN_PANEL_Y_M + .0065
    shape = [(-24,-9),(-3,-9),(-2,-4),(1,1.2),(5,3.6),(10,4.3),
             (24,4.3),(24,21),(2,21),(-24,-2)]
    if rear:
        rear_window_legend(g,window)
    else:
        legend = g.plate(window,"Clipped legend",(0,-9.25,0),shape,5.5,
                         g.SATIN,1,g.FRONT,g.FLAP)
        open_mounting_face(legend)
        for x,z in g.FLAP_BOLTS:
            g.screw(window,(x,-12,z),g.FRONT,x+z)
    # Return the lip over the 12.5 mm bore. The inner cone clears the
    # corners of the pentagon as the drum changes indication.
    g.turn(window,"Window ferrule",(11,-6.5,-9),
           [(13,0),(12.2,6.7),(11.5,7.6),(10.05,7.6),(10.05,6.7),
            (12.37,4.2),(12.37,0)],g.DARK,g.FRONT,32,bore=True)
    # A single rectangular mask seats against the shoulder of the round
    # ferrule. Its rounded corners cover the journals through the eye box.
    ring = []
    for i in range(32):
        a = i*g.tau/32
        u,v = cos(a),sin(a)
        reach = min(9.6,(8.84 if u>0 else 7.42)/max(1e-8,abs(u)),
                    (5.62 if v>0 else 3.49)/max(1e-8,abs(v)))
        ring.append((u,v,reach))
    lands = [(u*(r if inner else 10.05),d,v*(r if inner else 10.05))
             for inner,d in [(False,-.41),(True,-.41),(True,.41)] for u,v,r in ring]
    g.mesh_part(window,'Flap drum mask',(11,-13.53,-9),lands,g.strip_faces(32,3)[:-2],g.CAP)
    rotor = g.control("flap_position_indicator",window,(11,-4.55,-9),axis="x",throw=288)
    if rear:
        rotor.name = 'Rear_flap_position_indicator'
        rotor['ocs_control_id'] = 'rear_flap_position_indicator'
        rotor['ocs_seat_id'] = 1
    rotor['ocs_legend'] = 'UP,FXD,AUTO,FULL,Barber pole'
    # Fig 1-52. The flap fractions are airframe positions, not drum legends.
    # A single pentagonal drum avoids five overlapping end plates.
    verts = [(x,-7.96*cos(a),-7.96*sin(a)) for x in (-9,9)
             for a in (radians(180-i*72) for i in range(5))]
    def uv(face,point):
        n = face.normal
        if abs(n.x)>.5:
            return None
        i = round(g.atan2(-n.z,-n.y)/radians(72))
        return g.FACES.uv(point.x,point.y*n.z-point.z*n.y+12*i)
    wheel = g.mesh_part(rotor,'Indication drum',g.ZERO,verts,g.strip_faces(5,2),g.RUBBER,uv=uv)
    wheel.data.materials.append(g.INK)
    for face in wheel.data.polygons:
        if abs(face.normal.x)<.5:
            face.material_index = 1
    g.turn(rotor,'Spindle',g.ZERO,[(1.28,-12.07),(1.28,12.07)],g.STEEL,g.SIDE,n=10)
    for a,b in ((-12.53,-11.15),(11.15,12.53)):
        g.turn(window,'Journal',(11,-4.55,-9),[(2.25,a),(2.25,b),(1.62,b),(1.62,a)],
               g.DARK,g.SIDE,n=10,bore=True)


def installed_gear_wheel(g,gear):
    """One moulded MS25165 shell, an axle, and a separately driven annular lamp."""
    arm = next(o for o in gear.children_recursive if o.name=='Gear yoke')
    lamp = next(o for o in arm.children if o.get('ocs_control_id')=='gear_warning_lamp')
    center = lamp.location/MM
    # Retain the yoke, hinge, both slotted heads and all control transforms.
    # Replace the intersecting clear treads and end collars with one closed
    # casting. The opaque hub seats inside its through-bore.
    for obj in list(arm.children)+list(lamp.children):
        if obj.type=='MESH' and obj.data.materials[0] in (g.AMBER,g.HONEY,g.NICKEL,g.RUBY):
            bpy.data.objects.remove(obj,do_unlink=True)
    # The knurl and engraved PRESS TO TEST annulus share one seat
    # profile in f2_gear. Keep full pitch and split the unmarked seam.
    from .f2_gear import indicators, wheel
    indicators(g,gear)
    wheel(g,arm,lamp,center)


def build_quadrant(g,power_check=None):
    gear, window, power = [g.pivot(name, None, Vector(pos)/MM) for name, pos in ORIGINS.items()]
    g.gear_assembly(gear)
    if g.tandem:
        installed_gear_wheel(g,gear)
        face = next(o for o in gear.children if o.name=="Gear lightplate")
        thickness = g.PLATE["acrylic_faceplate_thickness_mm"]*MM
        face.location.y = MAIN_PANEL_Y_M-gear.location.y-thickness
        carrier = next(o for o in face.children if o.name=="Gull gray carrier")
        bpy.data.objects.remove(carrier,do_unlink=True)
        acrylic=next(o for o in face.children if o.name=="Notched acrylic")
        open_mounting_face(acrylic)
        from .f2_gear import mortise
        mortise(g,face,acrylic)
        installed_window(g,window)
        from . import DESIGN_EYE_REAR_M
        from .front_main_panel import F2_FLAP_CENTER
        x,z = F2_FLAP_CENTER
        aft = g.pivot("Rear_flap_position_window_bezel",None,(x-11,0,z+9))
        installed_window(g,aft,rear=True)
        aft.location += Vector(DESIGN_EYE_REAR_M)
    else:
        g.flap_window(window)
    if g.tandem:
        from . import f2_power
        f2_power.quadrant(g,power)
        f2_power.grips(g,power)
        if power_check:
            power_check(g,power)
    else:
        g.quadrant(power)
        g.grips(power)
    grip_buttons = {
        "ThrottleLeft_MissileUncageSw": ("missile_uncage_switch", "x", 1.8),
        "ThrottleRight_ChaffFlareBtn": ("chaff_flare_release_button", "x", -1.8),
        "ThrottleRight_SightCageSw": ("sight_cage_button", "y", -1.8),
    }
    for obj in power.children:
        if obj.name in ("ThrottleLever_L", "ThrottleLever_R"):
            stamp(obj, "front_throttle_" + obj.name[-1].lower())
    for obj in (gear, power):
        for item in obj.children_recursive:
            if item.name in grip_buttons:
                key, axis, travel = grip_buttons[item.name]
                stamp_ocs_control_extras(item, key, "momentary", 0, axis, 0.0,
                                         "0.0,1.0", "pushbutton_momentary")
                item["ocs_travel_mm"] = travel
            key = item.get("ocs_control_id")
            if key in ("gear_handle", "flap_thumb_switch"):
                stamp(item, key, "x", 0)
            if item.name in ("ThrottleFingerLift_L", "ThrottleFingerLift_R"):
                stamp_ocs_control_extras(item, "front_finger_lift_"+item.name[-1].lower(),
                                         "axis_lever", 0, "x", 20, "0.0,1.0", "axis_mechanical")
    g.consolidate()
    g.check_flap_travel()
    for obj in bpy.context.scene.objects:
        key = obj.get("ocs_control_id")
        if not key:
            continue
        kind = obj["ocs_control_kind"]
        defaults = {"ocs_sound_profile": {"indicator_lamp": "silent_lamp", "rotary": "rotary_detent",
                    "momentary": "pushbutton_momentary", "toggle_3pos": "bat_toggle_snap"}.get(kind),
                    "ocs_axis": "x" if key == "microphone_button" else "y",
                    "ocs_range_deg": 0.0, "ocs_detents": "0.0,1.0"}
        for field, value in defaults.items():
            if field not in obj:
                assert value is not None, key
                obj[field] = value
        if kind == "momentary" and "ocs_travel_mm" not in obj:
            obj["ocs_travel_mm"] = -1.8 if key == "microphone_button" else 1.8
        if key == "flap_thumb_switch":
            obj["ocs_travel_mm"] = 8.4
    count = sum(len(o.data.polygons) for o in bpy.context.scene.objects if o.type == "MESH")
    print(f"P-02 tessellation {count:,} triangles")
    return count

def map_atlas(g, name):
    # Average ORM in linear space. Resolve supersampled legends and relief
    # to the 2048-pixel export limit, leaving smaller sheets at native size.
    color, orm, normal = g.ATLAS
    h,w = orm.shape[:2]
    packed = orm.reshape(h//2, 2, w//2, 2, 3).mean((1, 3), dtype=np.float32)
    packed[:, :, 0] = 255 - 4 * np.rint((255-packed[:, :, 0])/4)
    if g.SIZE > 2048:
        # Filter the linear tangent vectors, then renormalize, never gamma-correct.
        vectors = normal.reshape(h//2, 2, w//2, 2, 3).mean((1, 3), dtype=np.float32) - 127.5
        vectors /= np.maximum(np.linalg.norm(vectors, axis=2, keepdims=True), 1e-6)
        normal = np.rint(127.5 + 127.5*vectors).astype(np.uint8)
        color = np.rint(color.reshape(h//2, 2, w//2, 2, 3).mean((1, 3))).astype(np.uint8)
    g.map_materials([g.INK], name, color, packed, normal)


class Atlas:
    """Four strips in one shared set of base colour, ORM and normal images."""
    def __init__(self, g, name="Console"):
        self.name = name
        self.g = g
        self.lenses = []
        self.passive = []
        g.SIZE = 4096
        g.ATLAS = np.empty((3, g.SIZE, g.SIZE, 3), dtype=np.uint8)
        g.ATLAS[0], g.ATLAS[1], g.ATLAS[2] = g.BLACK, (255, 149, 6), (128, 128, 255)
        g.INK = g.plain("Console engraved faces", (1, 1, 1), 1, 1)
        self.strips = dict(right=[0, 0, 738, 4096, 4.65], left=[738, 0, 1640, 4096, 5.75],
                           upper=[1640, 0, 4096, 1500, 6.5], center=[1640, 1500, 2780, 4096, 7.1],
                           lower=[2780, 1500, 4096, 4096, 7.1])
        if g.tandem and name=='Console':
            # Reuse the margins of the console sheet at native pitch. Packing
            # the aft-only lighting and card inserts here also preserves room
            # for the longer F-2 annunciator strip on the instructor sheet.
            self.strips['right'][3] = 3560
            self.strips['left'][3] = 3240
            self.strips['lower'][3] = 3200
            self.strips['upper'][2] = self.strips['lower'][2] = 3800
            self.strips['cheek'] = [3800,0,4096,3200,7.1]
            self.strips.update(aft_light=[738,3240,1640,4096,4.65],
                               correction=[2780,3200,3836,3895,7.1],
                               chart=[2780,3895,3836,4096,6.0],
                               wheels=[3836,3200,4096,4096,8.0],
                               button=[0,3560,336,4096,9.0],
                               small=[336,3560,738,4096,8.0])
        if g.tandem and self.name=='Console':
            # The installed AJ5s have their own full-resolution hardware
            # map. Spend this strip on the lower FUEL SHUTOFF extension.
            self.slot=None
            return
        self.slot = self.tile("lower", 12, 12, (86, 89, 93), .38, .68)
        s = self.slot
        s.relief_cut(np.maximum(abs(s.x)-3.7, abs(s.z)-.7), .95, .56)
        s.ao *= np.clip(1+s.relief, .16, 1)
        s.bake(grain=0)

    def tile(self, strip, w, h, color, rough=.58, metal=.025):
        left, top, end, bottom, density = self.strips[strip]
        width, height = ceil(w*density)+12, ceil(h*density)+12
        assert left+width <= end and top+height <= bottom, (strip, width, top+height)
        self.strips[strip][1] += height
        return self.g.Tile(left, top, width, height, density, color, rough, metal)

    def finish(self):
        map_atlas(self.g, self.name)
        if self.passive:
            paint = self.g.INK.copy()
            paint.name = 'F-2 '+self.name+' stencils'
            paint['ocs_passive'] = 1
            for obj, slot in self.passive:
                assert obj.data.materials[slot]==self.g.INK
                obj.data.materials[slot] = paint
        for obj,slot,group in getattr(self,'lighting',()):
            ink = self.g.INK.copy()
            ink.name = 'F-2 '+group+' legend plate'
            ink['ocs_light_group'] = group
            obj.data.materials[slot] = ink
        # Copies share the same three image resources. Each tile still has
        # its own material instance so clients can set emission independently.
        for obj in self.lenses:
            lens = self.g.INK.copy()
            lens.name = obj["ocs_control_id"] + "_LensMat"
            light = f2.lens_color(obj.get("ocs_lens_color","amber"))
            lens["ocs_lens_rgb"] = list(light)
            bs = self.g.shader(lens)
            bs.inputs["Emission Color"].default_value = (*light, 1)
            # P-11 exports a de-energized annunciator. The per-lens
            # linear output remains available in the control material.
            bs.inputs["Emission Strength"].default_value = 0. if self.g.tandem else .002
            slot = 0 if len(obj.data.materials)==1 else 1
            assert obj.data.materials[slot]==self.g.INK
            obj.data.materials[slot] = lens
            if self.g.tandem:
                obj["ocs_lens_material"] = lens.name


def twist(degrees):
    return Matrix.Rotation(radians(degrees), 3, "Z")


class Panel:
    """Physical face, legends and panel-local fittings batched into a rigid mesh."""
    def __init__(self, atlas, strip, name, center, units, *, size=None, light=False, tilt=0,
                 fasteners=None):
        self.g = g = atlas.g
        self.atlas = atlas
        self.root = g.pivot(name, None, center)
        self.root.rotation_euler.x = radians(tilt)
        self.light = light
        if size:
            w, h = size
            studs = [(i*(w/2-6), j*(h/2-6)) for i in (-1, 1) for j in (-1, 1)]
        else:
            w, h, studs = ms25212_panel_dimensions_mm(units)
            if g.tandem:
                from .fasteners import occupied
                studs=occupied(g,units,studs)
        self.w, self.h = w, h
        self.wells={}
        self.section_name=name
        self.section=None
        if g.tandem:
            from .f2_vertical import BORDERS, STUDS
            self.section=BORDERS.get(name)
            if self.section:
                fasteners=STUDS[name]
        if g.tandem:
            from . import f2_console as console
        case=g.tandem and name in ('Map case','Rear_Map case')
        stock=console.stock(self,units) if case else h
        self.t = t = atlas.tile(strip,w,stock,(110,118,121) if light else g.BLACK)
        if g.tandem:
            t.roughness=np.full_like(t.x,t.roughness)
        self.face = face = build_mil_dtl_7788_lightplate(name+" plate", w, h, (0, 0, -.0055),
                                             face_material=g.TUB if light else g.SATIN,
                                             backplate_material=g.TUB, parent=self.root)
        face.data.materials.append(g.INK)
        if g.tandem and name=='Left vertical':
            atlas.lighting = [(face,3,'armament')]
        elif g.tandem and light:
            atlas.passive.append((face,3))
        face.data.update()
        for poly in face.data.polygons:
            if poly.normal.z > .999 and poly.center.z > .005:
                poly.material_index = 3
        if case:
            console.press_chart(self)
        else:
            g.project(face, lambda f, v: t.uv(v.x, v.y) if f.material_index == 3 else None)
        if g.tandem and name in ('Throttle apron','Rear throttle apron'):
            console.mitre(face,1)
        for x, y in studs if fasteners is None else fasteners:
            a = 19*x+7*y
            g.turn(self.root, "Dzus", (x, y, -.14), [(4.75, 0), (4.7, .7), (4.1, 1.29)],
                   g.INK, twist(a), 8, tile=atlas.slot)
            if g.tandem:
                from .fasteners import grommet
                grommet(self,x,y)
            else:
                self.seat(x, y, 4.7)
        d = np.minimum(w/2-abs(t.x), stock/2-abs(t.z))
        variation = g.RNG.random(d.shape)
        self.metal = None
        if g.tandem:
            # The slightly rounded rim rolls into a smooth painted face.
            # Crazed or exposed metal would be out of place on a lightplate.
            rim=np.clip(1-(d-1.31)/.83,0.,1.)
            t.relief-=rim**2*.074
            t.roughness-=.057*np.round(rim*3)/3
        else:
            wear = (d > 1.95) & (d < 2.3) & (np.sin(t.x*.46+t.z*.15) > .71)
            t.color[wear & (variation < .42)] = (133, 131, 119)
            self.metal = wear & (t.color[:, :, 0] == 133)

    def finish(self):
        t = self.t
        if self.wells or self.section:
            from .switch_hardware import fitted_plate
            fitted_plate(self)
        t.mask[:] = np.round(t.mask*8)/8
        t.ao[:] = np.round(t.ao*16)/16
        t.bake(ink=(22, 24, 28) if self.light else self.g.WHITE, grain=0)
        if self.metal is not None:
            t.dest[1, :, :, 2][self.metal] = 150

    def label(self, text, x, y, h=3.18):
        self.t.legend(text, x, y, h)

    def line(self, x, y, u, v, width=.57):
        t = self.t
        draw_rounded_segment_mm(t.mask, t.x, t.z, (x, y), (u, v), width, t.density, t.width, t.height)

    def ring(self, x, y, radius, width=.52):
        t = self.t
        distance = abs(np.hypot(t.x-x, t.z-y)-radius)
        np.maximum(t.mask, np.clip((width/2-distance)*t.density+.5, 0, 1), out=t.mask)

    def seat(self, x, y, r):
        t = self.t
        # Localize the AO and milled witness groove for each fitting.
        a, b = t.density, r+6
        ix, iy = (x+t.width/2)*a, (t.height/2-y)*a
        clip = np.s_[max(0, int(iy-b*a)):int(iy+b*a), max(0, int(ix-b*a)):int(ix+b*a)]
        d = np.hypot(t.x[clip]-x, t.z[clip]-y)-r
        t.ao[clip] *= 1-.78*np.exp(-np.maximum(d, 0)/1.85)
        if self.g.tandem:
            # A retaining ring and the heel of a thumb burnish the seat
            # and near side of a larger control. Keep the legend intact.
            extent=1.2+min(1.7,r*.13)
            land=np.clip(1-abs(d-.58)/extent,0.,1.)
            if r>5:
                land*=np.clip(.66+(y-t.z[clip])/r,.32,1.)
            t.roughness[clip]-=.017*np.round(land*4)
        t.relief[clip] -= .18*np.clip(1.4-abs(d-.46)*3.2, 0, 1)

    def box(self, x, y, z, w, h, depth, mat, bevel=0, angle=0):
        return self.g.block(self.root, "Fitting", (x, y, z), (w, h, depth), mat, bevel, twist(angle))

    def disc(self, x, y, r, height, mat, z=0, n=14):
        return self.g.turn(self.root, "Cap", (x, y, z), [(r, 0), (r, height-.6), (r-.55, height)], mat, n=n)

    def button(self, x, y, r=6, mat=None, height=6, key=None):
        g = self.g
        self.seat(x, y, r+1.6)
        if g.tandem:
            # The skirt enters the open body at all positions. A short land
            # leaves the sleeve visible around the crown, even at full press.
            n = 24 if r>10 else 14
            g.turn(self.root,'Rolled lip',(x,y,0),
                   [(r+1.7,0),(r+1.21,3),(r+.59,3),(r+.59,.16)],
                   g.GRAPHITE,n=n,bore=True)
            cap = self.disc(x,y,r,height,mat or g.CAP,2.8,n)
        else:
            self.disc(x, y, r+1.7, 3, g.GRAPHITE)
            cap = self.disc(x, y, r, height, mat or g.CAP, 2.8)
        if key:
            press(cap, key)
        self.ring(x, y, r+2.8)
        return cap

    def toggle(self, x, y, angle=15, tip=None, key=None, three=False, axis="x"):
        g = self.g
        self.seat(x, y, 7.8)
        sw = g.STD["switches_mil_s_3950"]["ms24523_bat_toggle"]
        if g.tandem:
            from . import switch_hardware as hardware
            hardware.collar(self,x,y,key)
            bat=hardware.bat(self,x,y,key,tip)
        else:
            r = sw["hex_nut_across_flats_mm"] / 3**.5
            nut = g.turn(self.root, "Hex nut", (x, y, 0), [(r, 0), (r, 1.56), (r-.56, 2.0)],
                         g.GRAPHITE, n=6)
            for face in nut.data.polygons:
                face.use_smooth = False
            g.turn(self.root, "Round collar", (x, y, 2), [(5.95, 0), (5.95, .75), (5.62, .92),
                   (5.95, 1.1), (5.95, 1.85), (5.56, 2.2), (3.1, 2.2)], g.STEEL, n=16)
            rest = 0 if key else angle
            bat = g.turn(self.root, "Bat", (x, y, 4.2), [(1.8, -.6), (2.78, 14.3), (3.05, 16), (1.89, 17.26)],
                         tip or g.STEEL, Matrix.Rotation(radians(rest), 3, "X"), 10)
        if not g.tandem:
            self.ring(x, y, 8.36, .43)
        if key:
            if key in SPEC:
                row = SPEC[key]
                bind(bat, key, row["ocs_control_kind"], row.get("ocs_axis", axis),
                     row.get("ocs_range_deg", 2*sw["throw_half_angle_deg"]),
                     row.get("ocs_detents") or ("0.0,0.5,1.0" if three else "0.0,1.0"),
                     row["ocs_sound_profile"])
            else:
                bind(bat, key, "toggle_3pos" if three else "toggle_2pos", axis,
                     2*sw["throw_half_angle_deg"], "0.0,0.5,1.0" if three else "0.0,1.0", "bat_toggle_snap")
        return bat

    def guard_hinge(self, hinge, w, wall):
        """Seat a 2 mm steel pin flush in two rounded hinge ears."""
        g = self.g
        height = hinge[2]
        if g.tandem:
            from .switch_hardware import seated_hinge
            return seated_hinge(g,self.root,hinge,w)
        radius, half_pin, n = 1.0, w/2 + 2.4, 9
        # Use the exposed shaft between the moving cheeks. The concealed
        # portions terminate in steel end faces sharing the ear's rim.
        span = w/2-wall
        g.turn(self.root, "Hinge shaft", hinge, [(radius, -span), (radius, span)], g.STEEL, g.SIDE, n)
        arc = [(2.65*cos(a), 2.65*sin(a)) for a in np.linspace(0, radians(180), n-2)]
        outline = [(2.65, -height), *arc, (-2.65, -height)]
        ring = [(radius*cos(a), radius*sin(a)) for a in (radians(360*i/n) for i in range(-2, n-2))]
        for side in (-1, 1):
            seat = w/2
            verts = [(side*x, y, z) for x, points in
                     ((seat, outline), (half_pin, outline), (half_pin, ring)) for y, z in points]
            ear = g.mesh_part(self.root, "Hinge ear", hinge, verts, g.strip_faces(n, 3), g.DARK)
            ear.data.materials.append(g.STEEL)
            for f in ear.data.polygons:
                f.use_smooth = f.index < n-1
                if min(f.vertices) >= 2*n:
                    f.material_index = 1

    def cover(self, x, y, key, switch, three=False, *, arrow=False, hazard=False):
        """Hollow MS25224 switch guard channel hinged over a separate interactive toggle."""
        g = self.g
        spec = g.STD["switches_mil_s_3950"]["ms25224_switch_guard"]
        w, length, high, wall, pin = (spec[k] for k in
            ("channel_width_mm", "channel_length_mm", "channel_height_closed_mm",
             "wall_thickness_mm", "hinge_pin_offset_z_mm"))
        if g.tandem:
            self.wells[x,y]=key
        switch = self.toggle(x, y, key=switch, three=three)
        hinge = (x, y+length/2-3, pin)
        part = bind(g.pivot(key, self.root, hinge), key, "guard", "x", -spec["open_angle_deg"],
                    "0.0,1.0", "guard_cover_flip")
        if g.tandem:
            from . import switch_hardware as hardware
            hardware.channel(g,part,w,wall,length,high,pin,arrow,hazard)
            self.guard_hinge(hinge,w,wall)
            return switch
        # The 14.29 mm nut is wider across corners than the inside of
        # the channel. Leave clearance over the 2 mm mounting flange.
        low, top, end = 2.2-pin, high-pin, 3-length
        profile = [(end, low), (end, top-3), (end+3, top), (-7, top),
                   (3, 3), (3, low)]
        shell_mat = g.GOLD if hazard else g.RED
        for side in (-1, 1):
            g.plate(part, "Channel cheek", (side*(w-wall)/2, 0, 0), profile, wall, shell_mat, .26, g.SIDE)
        # The bridge follows the sloped nose. No bottom or interior fill.
        bridge = [*profile[1:5], (3-wall, 3), (-7.9, top-wall), (end+3.6, top-wall),
                  (end+wall, top-3.6)]
        g.plate(part, "Bridge", (0, 0, 0), bridge, w-2*wall+.08, shell_mat, .18, g.SIDE)
        if arrow:
            # Crisp white upward arrow per T.O. 1F-5E-1 / owner_14 GUNS MSL & CAMR guard.
            arrow_pts = [(-1.6, -31.5), (1.6, -31.5), (1.6, -18.5), (4.0, -18.5),
                         (0.0, -10.5), (-4.0, -18.5), (-1.6, -18.5)]
            g.plate(part, "Guard arrow", (0, 0, top+.14), arrow_pts, .28, g.BONE)
        if hazard:
            # Split the enamel at the colour boundaries. One set of parallel
            # planes in the parent's frame registers the print across all
            # three pieces, including the rolled edges and the sloped end.
            normal = Vector((.84, -1, .63))
            pitch, ink = 12.7 * MM, 4.85 * MM
            for piece in part.children:
                mesh = piece.data
                mesh.materials.append(g.SATIN)
                bm = bmesh.new()
                bm.from_mesh(mesh)
                offset = normal.dot(piece.location) + 1.87 * MM
                limits = [normal.dot(v.co) + offset for v in bm.verts]
                for i in range(int(min(limits)//pitch), ceil(max(limits)/pitch)):
                    for phase in (0, ink):
                        plane = normal * ((i*pitch + phase - offset)/normal.length_squared)
                        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces],
                                               plane_co=plane, plane_no=normal, dist=1e-7)
                for f in bm.faces:
                    f.material_index = int((normal.dot(f.calc_center_median()) + offset) % pitch < ink)
                assert all(e.is_manifold for e in bm.edges)
                bm.to_mesh(mesh)
                bm.free()
                mesh.update()
        self.guard_hinge(hinge, w, wall)
        return switch

    def bar_knob(self, x, y, angle=0, r=10.8, mat=None, key=None, span=120, stops=None):
        """Rounded cast bar with a dished skirt and a paint-filled groove."""
        g = self.g
        self.seat(x, y, r+1)
        parent = self.root
        if key:
            parent = g.pivot(key, self.root, (x, y, 0))
            bind(parent, key, "rotary", "z", span, stops or "0.0,1.0",
                 "rotary_detent" if stops else "rotary_smooth")
            x = y = 0
        if g.tandem:
            from .rotary_hardware import moulded
            return moulded(self,parent,(x,y,0),twist(angle),r,True,mat==g.CAP,key)
        if mat is None:
            if not hasattr(self, "bar_paint"):
                self.bar_paint = g.plain("Satin gray casting", (.204, .212, .222), .345, .26)
            mat = self.bar_paint
        g.turn(parent, "Bar skirt", (x, y, 0),
               [(r+1, .1), (r+1.55, .52), (r+1.55, 2.5), (r+1.3, 2.96),
                (r+.86, 3.15), (r+.25, 3.15), (r-.4, 2.75), (r-1.6, 2.75)], mat, n=24)
        # Each cross-section is a soft rectangle with bowed ends. Two
        # support loops roll the top over into a flat crown. Continue the
        # same surface down into the recessed index to avoid a decal seam.
        basis = twist(angle)
        rings = [
            # half width, half length, rise, end radius, forward offset
            (7.2, 9.68, 2.1, 4.6, 0), (7.05, 9.68, 3.6, 4.5, 0),
            (6.28, 9.58, 5.2, 4, 0), (5.83, 9.58, 15.9, 3.7, 0),
            (5.94, 9.7, 18.42, 3.7, 0), (5.82, 9.6, 19.12, 3.6, 0),
            (5.45, 9.25, 19.48, 3.35, 0), (4.86, 8.65, 19.56, 3.0, 0),
            (.82, 3.92, 19.56, .68, 4.2), (.61, 3.71, 19.29, .47, 4.2)]
        coords = []
        for width, length, height, radius, shift in rings:
            for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
                for a in (0, 30, 60, 90):
                    arc = radians(90*i+a)
                    u = sx*(width-radius) + radius*cos(arc)
                    v = sy*(length-radius) + radius*sin(arc)
                    coords.append(basis @ Vector((u*(1-.065*v/length), v+shift, height)))
        ridge = g.mesh_part(parent, "Cast ridge", (x, y, 0), coords,
                            g.strip_faces(16, len(rings)), mat, smooth=True)
        ridge.data.materials.append(g.BONE)
        for face in ridge.data.polygons:
            if min(face.vertices) >= len(coords)-32:
                face.use_smooth = False
                face.material_index = int(min(face.vertices) >= len(coords)-16)
        return parent

    def palm_casting(self, ctrl):
        """Loft transverse stations with the wheel well in the cage itself."""
        g = self.g
        # One face frame for both pieces. Local Y runs down the slope,
        # local Z points out of the casting, and X stays transverse.
        bevel = Matrix.Rotation(radians(-45), 3, "X")
        face_center = Vector((0, 29.3, 36.8))
        # Subdivision rounds the two lips about 0.3 mm below this plane.
        wheel_x, wheel_radius, exposure = -11.0, 9.65, 3.6
        wheel = face_center + bevel @ Vector((wheel_x, 0, exposure-wheel_radius))
        # Width stations, fore/aft fullness, crown height, pocket depth.
        # Tighter pairs support the end fillets and the two rolled lips.
        stations = [
            (-26.0, .72, .60, 0), (-25.8, .911, .81, 0), (-23.6, .981, .96, 0),
            (wheel_x-5.8, 1.004, 1.045, 0), (wheel_x-4.5, 1.006, 1.052, 0),
            (wheel_x-4.4, 1.006, 1.053, 1), (wheel_x-3.5, 1.008, 1.058, 1),
            (wheel_x+3.5, 1.017, 1.085, 1), (wheel_x+4.4, 1.017, 1.087, 1),
            (wheel_x+4.5, 1.017, 1.087, 0), (wheel_x+5.8, 1.018, 1.088, 0),
            (9.5, 1.008, 1.055, 0), (23.5, .967, .928, 0),
            (26.1, .848, .80, 0), (26.2, .66, .62, 0)]
        # Distance along the face, along the pocket, and into the pocket.
        # Only the recessed stations widen beneath the rolled edge.
        side = [(13.2, 13.2, 0), (9.65, 9.2, 0), (8.7, 11.2, 7.2),
                (6.8, 9.6, 13.25), (3.7, 5.4, 16.4)]
        well = [(-u, -v, d) for u, v, d in side] + [(0, 0, 17.5)] + side[::-1]
        rings = []
        for x, fullness, crown, recess in stations:
            section = [(-35, .12), (-39.5, .24), (-41, 4), (-41.6, 21),
                       (-38, 33), (-28, 43.2), (-14, 48), (4, 49.6), (15, 48.5)]
            # Blend the common face into the crown at its outer shoulders.
            bevel_start = len(section)
            for surface, pocket, depth in well:
                along = pocket if recess else surface
                _, y, z = face_center + bevel @ Vector((0, along, -depth*recess))
                section.append((y, z))
            section.extend([(39.8, 21.8), (40.3, 5), (39.2, .2), (34, .12)])
            ring = []
            for index, (y, z) in enumerate(section):
                flank = x*(1-.075*max(0, 1-z/18) - .042*max(0, -y/40)**2)
                blend = 1.0
                if bevel_start <= index < bevel_start+len(well):
                    blend = max(0, (abs(x)-22)/4.2)
                ring.append(Vector((flank, y + blend*y*(fullness-1),
                                    z + blend*(z-22)*(crown-1)))*MM)
            rings.append(ring)
        enamel = g.plain("Palm casting enamel", (.012, .0135, .016), .44, .17)
        if g.tandem:
            from . import f2_palm
            return f2_palm.install(g,ctrl,bind,rings,stations,bevel_start,len(well),
                                   enamel,face_center,bevel,wheel,wheel_radius)
        palm = loft_station_profiles("Palm housing", rings, subd_levels=0 if g.tandem else 1, material=enamel, parent=ctrl)
        g.project(palm)

        # Small polished breaks separate the dark seat, hex flats and
        # turned lip. All details stay in the original local pivot frames.
        def lathe(name, center, profile, paint, hollow=False):
            # Spend 24 segments on the highlights visible in this close-up.
            # The shared assembly tessellator caps small fittings at 12.
            verts = [(depth, r*cos(radians(a)), r*sin(radians(a)))
                     for r, depth in profile for a in range(0, 360, 15)]
            return g.mesh_part(ctrl, name, center, verts, g.strip_faces(24, len(profile), hollow),
                               paint, smooth=True)

        socket = (25.2, 6.0, 27.0)
        g.turn(ctrl, "Socket seat", socket, [(7.45, -.9), (7.45, .8), (7.13, 1.2)],
               g.RUBBER, g.SIDE, 16)
        nut = g.turn(ctrl, "Bezel flats", socket,
                     [(6.97, 1.06), (6.97, 2.18), (6.48, 2.58)], g.STEEL, g.SIDE, 6)
        for face in nut.data.polygons:
            face.use_smooth = False
        lathe("Turned bezel", socket, [(5.8, 2.43), (5.8, 3.36), (5.61, 3.73),
              (5.32, 3.89), (4.47, 3.89), (4.21, 3.64), (4.21, 2.43)], g.NICKEL, hollow=True)
        red = g.plain("Satin red cap", (.54, .014, .009), .32, .04)
        acq = lathe("radar_acq_btn", (27.6, 6.0, 27.0),
                    [(3.92, -.8), (3.92, 3.75), (3.82, 4.16), (3.49, 4.49),
                     (2.74, 4.72), (1.36, 4.9), (.35, 4.94)], red)
        acq["ocs_travel_mm"] = -1.8
        bind(acq, "radar_acq_btn", "momentary", "x", 0, "0.0,1.0", "pushbutton_momentary")
        gray = g.plain("Knurled gray aluminum", (.165, .181, .197), .35, .44)
        elev = self.thumbwheel(ctrl, wheel, gray, radius=wheel_radius, n=24, tooth=.28)
        bind(elev, "radar_elev_wheel", "rotary", "x", 180.0, "0.0,1.0", "rotary_smooth")

        # The bevel is baked into both meshes. Keep the pivots aligned
        # with the console axes, with pitch riding on the lateral collar.
        seat = face_center + Vector((12, 0, 0))
        collar = g.turn(ctrl, "Slew collar", seat, [(7.55, -1.4), (7.55, 1.06),
                        (5.3, 1.46), (4.5, 3.6)], g.DARK, bevel, n=16)
        bind(collar, "radar_tdc_slew_az", "axis_lever", "y", 14.0, "0.0,0.5,1.0", "axis_mechanical")
        flutes = 20
        count = 2*flutes
        profile = [(7.25, 1.3, 0), (8, 1.96, .49), (8, 7.06, .49),
                   (7.29, 7.8, 0), (2.9, 7.26, 0)]
        vertices = []
        for radius, height, relief in profile:
            for i in range(count):
                a = radians(360*i/count)
                r = radius - (i%2)*relief
                vertices.append(bevel @ Vector((r*cos(a), r*sin(a), height)))
        cap = g.mesh_part(collar, "radar_tdc_slew_cap", bevel.col[2]*1.28, vertices,
                          g.strip_faces(count, len(profile)), gray, smooth=True)
        # Keep flute highlights out of the shallow dish.
        for face in cap.data.polygons:
            if count <= min(face.vertices) < 2*count:
                face.use_smooth = False
        for edge in cap.data.edges:
            if all(3*count <= v < 4*count for v in edge.vertices):
                edge.use_edge_sharp = True
        bind(cap, "radar_tdc_slew_cap", "axis_lever", "x", 14.0, "0.0,0.5,1.0", "axis_mechanical")

    def thumbwheel(self, ctrl, center, gray, *, radius, n, tooth):
        # Keep each end perfectly circular. Only the central tread gets
        # a valley halfway between consecutive stations of the rim.
        g = self.g
        vertices, faces = [], []

        def ring(x, radius, fluted=False):
            count = 2*n if fluted else n
            start = len(vertices)
            for i in range(count):
                a = radians(360*i/count)
                r = radius - (tooth if fluted and i%2 else 0)
                vertices.append((x, r*cos(a), r*sin(a)))
            return [start+i for i in range(count)]

        def end_face(side):
            # The deep well hides the hub. A single circular face meets
            # the chamfer without the extra two rings of the exposed hub.
            edge = ring(side*3.6, 8.94)
            tread = ring(side*3.0, radius, True)
            faces.append(edge)
            for i in range(n):
                j = (i+1) % n
                faces.extend([(edge[i], edge[j], tread[2*i+1]),
                              (edge[i], tread[2*i+1], tread[2*i]),
                              (edge[j], tread[2*j], tread[2*i+1])])
            return tread

        left, right = end_face(-1), end_face(1)
        for i in range(2*n):
            j = (i+1) % (2*n)
            faces.append((left[i], left[j], right[j], right[i]))
        wheel = g.mesh_part(ctrl, "radar_elev_wheel", center, vertices, faces, gray)
        # Smooth the triangular transition to the circular end faces only.
        # Keep a sharp normal break between consecutive flutes.
        for face in wheel.data.polygons:
            face.use_smooth = len(face.vertices) == 3
        return wheel

    def knob(self, x, y, angle=0, r=11.43, mat=None, key=None, ticks=0, span=250, stops=None):
        g = self.g
        self.seat(x, y, r+1)
        if ticks:
            for a in np.linspace(-128, 128, ticks):
                v = twist(a).col[1]
                self.line(x+v.x*(r+2), y+v.y*(r+2), x+v.x*(r+4), y+v.y*(r+4), .85)
        parent = self.root
        if key:
            parent = g.pivot(key, self.root, (x, y, 0))
            if key in SPEC:
                stamp(parent, key, "z", 120)
            else:
                bind(parent, key, "rotary", "z", span, stops or "0.0,1.0",
                     "rotary_detent" if stops else "rotary_smooth")
            x = y = 0
        if g.tandem:
            from .rotary_hardware import moulded
            return moulded(self,parent,(x,y,0),twist(angle),r,False,mat==g.CAP,key)
        paint = mat or g.TUB
        size = r/11.43
        g.turn(parent, "Skirt", (x, y, 0), [(r, 0), (r, 5*size), (.8*r, 7*size), (.73*r, 11*size)],
               paint, n=16)
        basis = twist(angle)
        pointer = [(-4, -10), (4, -10), (5, -5), (3.1, 10), (0, 15.8), (-3.1, 10), (-5, -5)]
        g.plate(parent, "Pointer", (x, y, size*10), [(a*size, b*size) for a, b in pointer],
                11.76*size, paint, .86*size, basis)
        loc = Vector((x, y, size*15.94)) + basis.col[1]*(size*6.2)
        g.block(parent, "Index", loc, (size*1.35, size*11.5, .24), g.BONE, basis=basis)
        return parent

    def gauge(self, x, y, radius, label):
        if self.g.tandem:
            return f2.oxygen_meter(self,x,y,radius,label)
        g = self.g
        self.seat(x, y, radius)
        g.collar(self.root, (x, y, 0), radius, radius-3, 5.4, g.DARK, n=32)
        t = self.t
        t.color[np.hypot(t.x-x, t.z-y) < radius-2] = (13, 15, 18)
        r = radius-4
        for k, a in enumerate(np.linspace(128, -128, 41)):
            v = twist(a).col[1]
            inner = r-(3 if k % 5 == 0 else 1.6)
            self.line(x+v.x*r, y+v.y*r, x+v.x*inner, y+v.y*inner, .55)
            if k % 10 == 0:
                self.label(str(k//5), x+v.x*(r-5.5), y+v.y*(r-5.5), min(3, r*.21))
        self.label(label, x, y-r*.46, min(3.18, r*.17))
        self.disc(x, y, 2.5, 2.5, g.GRAPHITE)
        g.plate(self.root, "Needle", (x, y, 1.1), [(-1, -3), (1, -3), (.45, r-1), (-.45, r-1)],
                .6, g.BONE, basis=twist(-37))


ROCKER_RADIUS = 12.65
ROCKER_INSET = 4.15  # spindle depth below the engraved surface, mm


def rocker_wells(p, console, slots):
    """Fit the mouths to the drums and continue the wells through the hidden plates."""
    g = p.g
    # At the face, allow only a hairline seam. Below it the wall follows
    # the tangent to the hub so its widest section can rotate freely.
    chord = (ROCKER_RADIUS**2 - ROCKER_INSET**2)**.5
    lip = chord + .05
    throat = lip + 5.5*ROCKER_INSET/chord
    for (x, y), width in slots:
        d = np.maximum(abs(p.t.x-x)-width/2, abs(p.t.z-y)-lip)
        p.t.ao *= 1-.76*np.exp(-np.maximum(d, 0)/1.25)

    def rings(bm, z, half_length, offset):
        return [[bm.verts.new((offset.x+(x+u)*MM, offset.y+(y+v)*MM, z))
                 for u, v in g.rect(width+.1, 2*half_length)] for (x, y), width in slots]

    def cut(bm, face, half_length, offset):
        # Constrain the four corners of every opening. Only the exposed
        # face needs its original engraving coordinates projected back.
        index = face.material_index
        outer = list(face.verts)
        if face.normal.z < 0:
            outer.reverse()
        holes = rings(bm, outer[0].co.z, half_length, offset)
        bm.faces.remove(face)
        verts = outer + [v for hole in holes for v in hole]
        rectangles = [list(range(i, i+4)) for i in range(0, len(verts), 4)]
        _, _, triangles, sources, _, regions = delaunay_2d_cdt(
            [v.co.xy for v in verts], [], rectangles, 0, 1e-7)
        for tri, region in zip(triangles, regions):
            if region != [0]:
                continue
            f = bm.faces.new([verts[sources[i][0]] for i in tri])
            f.material_index = index
            if index == 3:
                for loop in f.loops:
                    v = loop.vert.co
                    loop[bm.loops.layers.uv.active].uv = p.t.uv(v.x/MM, v.y/MM)
        return holes

    def bridge(bm, upper, lower, material):
        for a, b in zip(upper, lower):
            for i in range(4):
                bm.faces.new((a[i], a[i-1], b[i-1], b[i])).material_index = material

    def finish(bm, mesh):
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        assert all(e.is_manifold for e in bm.edges)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

    mesh = p.face.data
    mesh.materials.append(g.DARK)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    zero = Vector((0, 0, 0))
    # Cut both skins independently so each remains a closed solid.
    for top, bottom in ((3, 0), (1, 1)):
        front, = [f for f in bm.faces if f.material_index == top and f.normal.z > .999]
        back, = [f for f in bm.faces if f.material_index == bottom and f.normal.z < -.999]
        upper = cut(bm, front, lip if top == 3 else throat, zero)
        lower = cut(bm, back, throat, zero)
        bridge(bm, upper, lower, 4)
    finish(bm, mesh)

    # The rail lies flush against the backing. Pocket just the three
    # footprints underneath the switches, leaving the rail datum intact.
    bm = bmesh.new()
    bm.from_mesh(console.data)
    offset = p.root.location - console.parent.location
    deck = max((f for f in bm.faces if f.normal.z > .999), key=lambda f: f.calc_area())
    upper = cut(bm, deck, throat, offset)
    lower = rings(bm, offset.z-11.1*MM, throat, offset)
    bridge(bm, upper, lower, 0)
    for ring in lower:
        bm.faces.new(ring)
    finish(bm, console.data)


def oxygen_rocker(p, center, paint, width, arm, reach):
    """One molded lever, extruded along the spindle through the round hub."""
    g = p.g
    radius, fillet, tip = ROCKER_RADIUS, 3.45, 1.15
    # The shoulder circle is tangent to the drum and the straight blade.
    cy = arm/2 + fillet
    angle = acos(cy/(radius+fillet))
    cz = (radius+fillet)*sin(angle)
    seam = reach-2.55

    def outline(inset):
        # Carry the round surface below the lip even at the 22 degree stop.
        # Only the concealed chord across the back of the drum is flat.
        arc = [radians(-8), *np.linspace(radians(5), angle, 6)]
        half = [((radius-inset)*cos(a), (radius-inset)*sin(a)) for a in arc]
        half += [(cy-(fillet+inset)*cos(a), cz-(fillet+inset)*sin(a))
                 for a in (2*angle/3, angle/3, 0)]
        if paint != g.BONE:
            half.append((arm/2-inset, seam))
        half += [(arm/2-tip+(tip-inset)*cos(a), reach-tip+(tip-inset)*sin(a))
                 for a in (0, radians(45), radians(90))]
        return half + [(-y, z) for y, z in reversed(half)]

    # Inset flat cheeks give the rim a thin, continuous edge highlight.
    w, edge = width/2, .42
    n = len(outline(0))
    verts = [(x, y, z) for x, inset in ((-w, edge), (-w+edge, 0), (w-edge, 0), (w, edge))
             for y, z in outline(inset)]
    faces = g.strip_faces(n, 4)
    if paint != g.BONE:
        # The installed cheeks cover the axle. Split just the paint line
        # so the ivory tip stays flush across the blade and its bevels.
        for rim in faces[-2:]:
            cut = next(i for i, v in enumerate(rim) if verts[v][2] >= seam)
            faces.append(rim[cut:-cut])
            del rim[cut+1:-cut-1]

    blade = g.mesh_part(p.root, "Rocker", (*center, -ROCKER_INSET), verts, faces, paint, smooth=True)
    if paint != g.BONE:
        blade.data.materials.append(g.BONE)
        for face in blade.data.polygons:
            if all(verts[i][2] >= seam for i in face.vertices):
                face.material_index = 1
    return blade


def oxygen_regulator(p, console):
    g = p.g
    if g.tandem:
        from .f2_regulator import panel
        return panel(p,console)
    p.label("OXYGEN REGULATOR", -18, 34, 3.9)
    p.label("PRESSURE DEMAND", -18, 27, 2.75)
    p.gauge(26, 15, 18, "PSI")
    p.seat(-42, 11, 8.2)
    p.label("FLOW", -23, 11, 3.35)
    flow = bind(g.pivot("Flow blinker", p.root, (-42, 11, 0)), "oxygen_flow_indicator",
                "indicator_lamp", "z", 0, "0.0,1.0", "silent_lamp")
    g.turn(flow, "Recessed bezel", (0, 0, 0),
           [(8.2, -.2), (8.2, 2.1), (7.5, 2.8), (6.2, 2.8), (5.65, .25)], g.DARK, n=16, bore=True)
    shutter = g.plain("Flow shutter", (.001, .001, .0015), .76, .95)
    shutter["ocs_lens_rgb"] = [.92, .94, .90]
    g.turn(flow, "Flow window", (0, 0, 0), [(5.67, .08), (5.67, .36)], shutter, n=16)

    green = g.plain("Oxygen supply green", (.014, .115, .072), .34, .05)
    # Body width, blade thickness and pivot-to-tip reach in millimetres.
    switches = (((-55, -19), "emergency", g.RED, 8.55, 4.9, 28.3),
                ((-10, -19), "diluter", g.BONE, 8.9, 5.3, 30.2),
                ((53, -19), "supply", green, 9.2, 6.1, 29.4))
    rocker_wells(p, console, [(center, width) for center, _, _, width, _, _ in switches])
    for center, role, paint, width, arm, reach in switches:
        three = role == "emergency"
        span = 44.0 if three else 36.0
        blade = oxygen_rocker(p, center, paint, width, arm, reach)
        bind(blade, f"oxygen_{role}_lever", "toggle_3pos" if three else "toggle_2pos", "x",
             span, "0.0,0.5,1.0" if three else "0.0,1.0", "bat_toggle_snap")

    for y, text in ((-8, "EMERGENCY"), (-19, "NORMAL"), (-30, "TEST MASK")):
        p.ring(-46, y, .39, .8)
        p.label(text, -43.6+len(text)*1.32, y, 2.75)
    # MS33558's stencil has no percent sign. Draw it at the legend's cap height.
    p.label("100", 5.5, -8, 2.9)
    p.line(10.7, -9.45, 12.95, -6.55, .42)
    p.ring(10.9, -7.09, .44, .39)
    p.ring(12.82, -8.91, .44, .39)
    p.label("OXY", 19.5, -8, 2.9)
    p.label("NORMAL OXY", 12.5, -30, 2.75)
    p.label("ON", 40, -8, 3)
    p.label("OFF", 40, -30, 3)
    p.label("SUPPLY", 29, -19, 2.94)
    p.line(40, -15.4, 40, -22.6)
    for s in (-1, 1):
        tip, base = -19+7.3*s, -19+3.6*s
        p.line(38.6, base, 41.4, base)
        for x in (38.6, 41.4):
            p.line(x, base, 40, tip)
    p.finish()


def breakers(p, title, rows, cols):
    g = p.g
    p.label(title, 0, p.h/2-7, 3.8)
    p.line(-55, p.h/2-12, 55, p.h/2-12)
    for j, y in enumerate(np.linspace(p.h/2-24, -p.h/2+12, rows)):
        for i, x in enumerate(np.linspace(-49, 49, cols)):
            p.seat(x, y, 6.2)
            # One turned button, with a bright reset band below the black crown.
            button = g.turn(p.root, "Breaker", (x, y, 0),
                            [(6.3, 0), (6, 3.3), (4.45, 3.8), (4.45, 6), (4.9, 10.6),
                             (4.35, 11.2)], g.CAP, n=16)
            button.data.materials.append(g.GRAPHITE)
            button.data.materials.append(g.BONE)
            for face in button.data.polygons:
                face.material_index = 1 if face.center.z < .0038 else 2 if face.center.z < .006 else 0
            p.ring(x, y, 6.95, .42)
            offset = (-14 if i==cols-1 else 14) if cols==3 else 11.5
            p.label(f"{j*cols+i+1:02}", x+offset, y, 3.1)
    p.finish()


def consoles(atlas):
    g = atlas.g
    if g.tandem:
        from . import breaker_bank as bank, f2_console as console
    pitch = g.STD["panels_dzus_ms25212"]["ms25212_type_i"]["dzus_vertical_pitch_mm"]
    deck = THROTTLE_QUADRANT_ORIGIN_M[2]/MM-75.4
    rail_top = CONSOLE_TOP_Z_M/MM
    front = THROTTLE_QUADRANT_ORIGIN_M[1]/MM + (11+4)*pitch
    length = (92 if g.tandem else 78)*pitch
    width = CONSOLE_RAIL_WIDTH_M/MM
    for side, x in (("left", CONSOLE_LEFT_X_M), ("right", CONSOLE_RIGHT_X_M)):
        extra = console.ADDED*pitch if g.tandem and side=='right' else 0.
        y = front+extra
        if g.tandem and side=='left':
            base = g.pivot('Console_left',None,(x/MM,0,0))
            console.port_carrier(g,base)
        else:
            span = length+extra
            base = g.pivot("Console_"+side, None, (x/MM, y-span/2, rail_top))
            section = [(-width/2, -2.5), (-width/2, -55), (-width/2+12, -76),
                       (width/2-12, -76), (width/2, -57), (width/2, -2.5)]
            well = g.plate(base, "Console well", (0, 0, 0), section, span, g.TUB, 2, g.FRONT)
            for sign in (-1, 1):
                g.block(base, "Rolled rail", (sign*(width/2-2), 0, -5), (6, span, 10), g.DARK, 1)
                g.block(base, "Return", (sign*width/2, 0, -27), (1.6, span-14, 15), g.TUB, .45)

        def next_panel(name, units, light=False):
            nonlocal y
            y -= units*pitch
            return Panel(atlas, side, name, (x/MM, y+units*pitch/2, deck), units, light=light)

        if side == "left":
            if g.tandem:
                console.stowage(g,atlas,x/MM)
                y -= (4+console.POWER)*pitch
            else:
                p = next_panel("Forward stowage", 4, True)
                p.box(0, 0, 1, 109, 30, 2, g.DARK, .95)
                p.box(0, 0, 2.4, 105, 27, 2, g.TUB, .85)
                p.box(0, -5, 4, 23, 7, 3, g.NICKEL, 1)
                p.finish()
                y -= 23*pitch  # mounting tray, original P-02 half-pitch offset
            if g.tandem:
                next_panel("Throttle apron",3,True).finish()
                f2.maneuver(atlas)
                f2.radar_controls(next_panel("Radar console",11))
                f2.programmer(next_panel("Programmer",8))
                f2.stability(next_panel("Stability augmenter",8))
            else:
                p = next_panel("Nose strut", 3)
                p.toggle(27, 0, key="nose_strut_sw")
                p.label("NOSE STRUT", -19, 0, 4)
                p.label("EXTEND", 48, 5, 2.65)
                p.label("RETRACT", 48, -5, 2.65)
                p.finish()
                p = next_panel("Radar console", 11)
                p.label("RADAR", 33, 46.5, 3.2)
                p.line(3, -47, 3, 47)
                p.label("RANGE", 33, 40.5, 2.55)
                p.bar_knob(33, 15, 0, 10.0, key="radar_range_knob", span=120, stops="0.0,0.3333,0.6667,1.0")
                for a, txt in zip((60, 20, -20, -60), ("5", "10", "20", "40")):
                    v = twist(a).col[1]
                    p.line(33+v.x*12.5, 15+v.y*12.5, 33+v.x*15, 15+v.y*15, .85)
                    p.label(txt, 33+v.x*20.0, 15+v.y*19.0, 2.3)
                p.bar_knob(33, -24, 0, 10.0, key="radar_mode_knob", span=120, stops="0.0,0.3333,0.6667,1.0")
                for a, txt in zip((60, 20, -20, -60), ("OFF", "STBY", "OPER", "TEST")):
                    v = twist(a).col[1]
                    p.line(33+v.x*12.5, -24+v.y*12.5, 33+v.x*15, -24+v.y*15, .85)
                    p.label(txt, 33+v.x*21.5, -24+v.y*19.5, 2.25)
                p.label("MODE", 33, -44.5, 2.65)
                # Consolidation folds the stationary casting into the console
                # while retaining the wheel, button and nested slew pivots.
                p.box(-29, 0, 2.0, 56, 86, 4.0, g.RUBBER, 1.2)
                p.palm_casting(g.pivot("Fixed palm rest", p.root, (-29, 0, 4.0)))
                p.finish()
                p = next_panel("Programmer", 8)
                p.label("CHAFF", -38, 32, 3.3)
                p.knob(-38, 4, 0, 8.8, key="ale40_chaff_knob", ticks=4, span=120, stops="0.0,0.3333,0.6667,1.0")
                for a, txt in zip((60, 20, -20, -60), ("OFF", "SGL", "PRGM", "MULT")):
                    v = twist(a).col[1]
                    p.label(txt, -38+v.x*19.5, 4+v.y*19.0, 2.05)
                p.label("00", -38, -21, 4.6)
                p.line(-47, -27, -29, -27)
                p.line(-17, -32, -17, 32)
                p.label("FLARE", 3, 32, 3.3)
                p.knob(3, 4, 0, 8.8, key="ale40_flare_knob", ticks=3, span=90, stops="0.0,0.5,1.0")
                for a, txt in zip((45, 0, -45), ("OFF", "SGL", "PRGM")):
                    v = twist(a).col[1]
                    p.label(txt, 3+v.x*18.5, 4+v.y*18.5, 2.05)
                p.label("00", 3, -21, 4.6)
                p.line(-6, -27, 12, -27)
                p.line(23, -32, 23, 32)
                p.label("FLARE", 44, 30, 2.55)
                p.label("JETT", 44, 24, 2.55)
                p.cover(44, -6, "flare_jettison_guard", "flare_jettison_sw", hazard=True)
                p.finish()
                p = next_panel("Stability augmenter", 8)
                p.label("DAMPER", -27, 29, 3.97)
                p.label("RUDDER TRIM", 32, 29, 3.18)
                p.toggle(-42, 4, key="pitch_damper_sw")
                p.toggle(-14, 4, key="yaw_damper_sw")
                p.label("PITCH", -42, -14)
                p.label("YAW", -14, -14)
                p.line(3, -29, 3, 30)
                p.knob(32, 0, 0, 14, g.CAP, key="rudder_trim_knob", ticks=15)
                p.label("L     0     R", 32, -25)
                p.finish()
            next_panel("Blanking plate", 5, True).finish()
            p = next_panel("Anti G test", 6)
            p.button(0, 3, 9, g.BONE, key="anti_g_test_btn")
            p.label("ANTI-G TEST", 0, -17)
            p.finish()
            if g.tandem:
                y=bank.console(g,'port_dc',x/MM,y)
            else:
                breakers(next_panel("Left breakers", 10), "28 VOLT DC", 3, 5)
        else:
            oxygen_regulator(next_panel("Oxygen regulator", 9), well)
            if g.tandem:
                f2.caution_matrix(next_panel("Caution lights",8))
                f2.iff(next_panel("IFF SIF",14))
                f2.compass_block(next_panel("Compass",5))
                f2.oxygen_test(atlas)
                f2.transfer(next_panel("Transfer",3))
                p = next_panel("Lighting",18)
                f2.lighting(p)
                x0,y0,z0 = p.root.location/MM
                p = Panel(atlas,"aft_light","Rear_Lighting",(x0,y0+22*pitch,z0),18)
                f2.lighting(p,True)
            else:
                p = next_panel("Caution lights", 8)
                p.label("CAUTION", -42, 28, 3.75)
                p.label("LAMP TEST", 17, 28)
                p.button(45, 28, 4.4, g.BONE, 4.4, key="caution_lamp_test_btn")
                legends = ("L GEN", "R GEN", "L FUEL", "R FUEL", "OXY LOW", "CANOPY", "HYD 1", "HYD 2",
                           "L OIL", "R OIL", "FLAPS", "TRIM", "PITCH", "YAW", "CABIN", "ICE",
                           "L INLET", "R INLET", "FUEL", "DC BUS")
                for j, text in enumerate(legends):
                    u, v = (j%4-1.5)*30, 14.5-(j//4)*10.65
                    t = p.t
                    d = np.maximum(abs(t.x-u)-14.45, abs(t.z-v)-4.95)
                    t.relief_cut(abs(d)-.32)
                    t.color[d < 0] = (44, 38, 29)
                    p.label(text, u, v, 2.67)
                    t.mask[d < 0] *= .47
                    key = "caution_lamp_"+text.lower().replace(" ", "_")
                    lens = g.plate(p.root, key, (u, v, .85), g.rect(29.05, 10.05), 1.7,
                                   g.CAP, .36, tile=t, offset=(u, v))
                    bind(lens, key, "indicator_lamp", "z", 0, "0.0,1.0", "silent_lamp")
                    atlas.lenses.append(lens)
                p.finish()
                p = next_panel("IFF SIF", 14)
                p.label("IFF / SIF", 0, 57, 4.25)
                for u in (-44, 0, 44):
                    p.knob(u, 33, u+30, 10.3, g.CAP, key=f"iff_selector_{u//44+2}", ticks=7,
                           stops="0.0,0.17,0.33,0.5,0.67,0.83,1.0")
                p.line(-58, 13, 58, 13)
                for i, u in enumerate(range(-50, 51, 20)):
                    title = ("M1", "M2", "M3", "C", "TEST", "MON")[i]
                    p.toggle(u, -6, key="iff_"+title.lower()+"_sw")
                    p.label(title, u, 7, 2.6)
                for i in range(6):
                    u = (i-2.5)*15
                    p.label("102400"[i], u, -31, 6.3)
                    key = f"iff_digit_wheel_{i+1}"
                    wheel = g.turn(p.root, key, (u, -45, 0), [(6.3, -5), (6.3, 5)], g.GRAPHITE,
                                   g.SIDE, 20, tooth=.84)
                    bind(wheel, key, "rotary", "x", 315, "0.0,0.143,0.286,0.429,0.571,0.714,0.857,1.0",
                         "rotary_detent")
                p.label("MODE 1           MODE 3/A", 0, -58, 2.65)
                p.finish()
                p = next_panel("Compass", 5)
                p.toggle(-42, 0, key="compass_mode_sw", three=True)
                p.label("COMPASS", -12, 7)
                p.label("DIR GYRO", -12, -3, 2.6)
                p.label("MAG", -12, -10, 2.6)
                p.line(6, -16, 6, 16)
                p.button(25, 0, 6, key="fuel_oxygen_gauge_test_btn")
                p.label("FUEL", 47, 6, 2.6)
                p.label("OXY", 47, 0, 2.6)
                p.label("TEST", 47, -6, 2.6)
                p.finish()
                p = next_panel("Lighting", 18)
                p.label("LIGHTING CONTROL", 0, 75, 4.45)
                p.line(-57, 66, 57, 66)
                for i, label in enumerate(("FLOOD", "FLT INSTR", "NAV", "INTERIOR", "ENG INSTR",
                                           "FORMATION", "WARNING", "CONSOLE", "BEACON")):
                    u, v = (i%3-1)*41, 46-(i//3)*48
                    key = "lighting_"+label.lower().replace(" ", "_")
                    if i in (3, 6, 8):
                        p.toggle(u, v, key=key+"_sw")
                    else:
                        p.knob(u, v, (i*41)%119-64, 10.7, key=key+"_knob", ticks=9)
                    p.label(label, u, v-20, 3.1)
                p.line(21, -74, 21, 63)
                p.finish()
            if g.tandem:
                bank.map_case(next_panel("Map case",16+console.ADDED,True))
                y=bank.console(g,'star_ac',x/MM,y)
            else:
                p = next_panel("Map case", 13, True)
                for u in (-52, 52):
                    p.box(u, 0, 2, 6, 108, 5, g.TUB, 1.7)
                p.box(0, 22, 1.1, 70, 54, 2.2, g.DARK, .8)
                p.box(0, 22, 2.3, 64, 48, 2, g.TUB, .8)
                p.box(0, 3, 5, 28, 5, 6, g.GRAPHITE, .95)
                p.label("MAP CASE", 0, -26, 7)
                p.label("NO STEP", 0, -46, 5)
                p.finish()
                next_panel("Service cover", 3, True).finish()
                breakers(next_panel("Right breakers", 8), "115 / 200 V AC", 2, 4)
        assert abs(front-y-length) < .001


def inlet(p,x,y):
    """Black inlet collar with both layers of grille below the rolled lip."""
    g = p.g
    p.disc(x,y,14.6,2.8,g.VOID,n=24)
    g.collar(p.root,(x,y,0),18,14.5,6,g.SATIN,n=28)
    for d in range(-12,13,4):
        chord = 2*(14.3**2-(abs(d)+.4)**2)**.5
        p.box(x+d,y,3.35,.8,chord,1.2,g.GRAPHITE)
        p.box(x,y+d,4.35,chord,.8,.96,g.GRAPHITE)


def canopy_pull(p,atlas,x,y,key,scale=1):
    g = p.g
    if g.tandem:
        from .f2_emergency import canopy
        return canopy(p,atlas,x,y,key)
    p.seat(x,y,12.5)
    g.turn(p.root, "Canopy pull bezel", (x,y,0),
           [(12.5,0),(12.5,3.7),(11.8,4.8),(9.8,4.8),(8.8,3.5),(8.8,1.6)],
           g.DARK,n=24,bore=True)
    handle = press(g.pivot("Canopy pull",p.root,(x,y,4.8)),
                   key,"canopy_latch_heavy",9)
    g.turn(handle,"Shank",(0,0,0),[(5.35,-14),(5.35,12),(6.35,15),(6.35,18)],g.STEEL,n=20)
    stripe = atlas.tile("right" if atlas.name=="Instructor" else "lower",49,18,g.BLACK)
    stripe.stripe(0,0,48,17,11,g.YELLOW)
    stripe.bake(grain=0)
    # Soft elliptical grip with bulb ends, canted down to starboard.
    sections = [(-23,.9),(-22.3,3.9),(-20.6,5.9),(-17.4,6.8),(-8,7.1),
                (0,7.5),(8,7.1),(17.4,6.8),(20.6,5.9),(22.3,3.9),(23,.9)]
    verts = [Vector((scale*x,r*cos(a),.79*r*sin(a)-.005*x*x)) for x,r in sections
             for a in np.arange(16)*np.pi/8]
    def uv(face,v):
        if g.tandem and len(face.vertices)==16:
            return stripe.uv((22 if v.x>0 else -22)+v.z+2.645,v.y)
        return stripe.uv(v.x/scale,v.y)
    bar = g.mesh_part(handle,"Striped crossbar",(0,0,20),verts,g.strip_faces(16,len(sections)),
                      g.INK,smooth=True,uv=uv)
    bar.rotation_euler.z = radians(-13)


def vertical_stock(g, shell, side, *, pilot=False):
    """The instructor uses the same blank, without the pilot LG bore."""
    contour = [(74, -1), (435, -1), (435, -202), (364, -225),
               (278, -208), (278, -137), (255, -112), (74, -112)]
    if g.tandem:
        contour[0]=(75.15,-1)
        contour[-1]=(75.15,-112)
        # Rounded outboard corner of each leg aperture, Figs 1-7,
        # 1-8 and 1-19. Both tangents meet the original straight runs.
        contour[-2:-2] = [(255+23*cos(radians(a)),-137+25*sin(radians(a)))
                          for a in range(15,90,15)]
    if g.tandem and side<0:
        # Back the longer FUEL SHUTOFF plate even at its two
        # outboard corners. Overlap the apron return in depth.
        contour[2:5]=[(435,-218.2),(424,-223),(356,-225),
                      (285,-223),(278,-217.6)]
    casting=g.plate(shell, "Gull gray casting", (0, 0, 0), [(side*x, v) for x, v in contour],
            22, g.TUB, 2.2, g.FRONT)
    if g.tandem and pilot and side<0:
        from .f2_emergency import gear_seat
        gear_seat(casting)
    g.screw(shell, (side*352, 7, -213), g.FRONT)


def vertical_panels(atlas):
    g = atlas.g
    # Seat vertical panels 18 mm aft of MAIN_PANEL_Y_M so lower fuel-shutoff guards
    # clear Console_left by > 28 mm at full 105 deg open travel and stay visible from eye point.
    y = MAIN_PANEL_Y_M/MM-18
    z = MAIN_PANEL_BOTTOM_Z_M/MM
    # Stepped carrier cheeks leave open foot wells either side of the pedestal.
    for side in (-1, 1):
        shell = g.pivot("Vertical carrier "+("L" if side < 0 else "R"), None, (0, y+16, z))
        vertical_stock(g,shell,side,pilot=True)
    p = Panel(atlas, "upper", "Left vertical", (-239, y, z-55), 0, size=(326, 106), tilt=90)
    if g.tandem:
        f2.armament(p)
    else:
        p.line(-114, 45, -114, -42)
        p.label("LG DOWN", -136, 42, 2.75)
        p.disc(-136, 21, 9.5, 10, g.GRAPHITE)
        release = press(g.pivot("Alternate gear pull", p.root, (-136, 21, 10)),
                        "alternate_gear_handle", "gear_handle_clunk", 10)
        g.turn(release, "Stem", (0, 0, 0), [(3.6, -9), (3.6, 5)], g.STEEL, n=12)
        g.block(release, "Handle", (0, 0, 5), (12, 30, 9), g.GOLD, 2.0, twist(-14))
        p.label("MSL VOL", -136, -6, 2.55)
        p.label("INC", -136, -13, 2.15)
        msl_vol = g.turn(p.root, "missile_volume_knob", (-136, -29, 0),
                         [(10.2, 0), (10.2, 3.2), (8.2, 4.0), (8.2, 13.5), (7.5, 14.2)], g.TUB, n=20, tooth=.48)
        bind(msl_vol, "missile_volume_knob", "rotary", "z", 250.0, "0.0,1.0", "rotary_smooth")
        p.label("INTERVAL", -93, 40, 2.8)
        p.label(".06", -93, 33, 2.25)
        p.label(".10", -79, 19, 2.25)
        p.label(".14", -93, 5, 2.25)
        p.toggle(-93, 19, key="armt_interval_sw", three=True)
        p.label("BOMBS ARM", -58, 42, 2.7)
        p.label("NOSE", -58, 34, 2.2)
        p.label("TAIL", -58, 4, 2.2)
        p.toggle(-58, 19, tip=g.BONE, key="bombs_arm_sw", three=True)
        p.line(-39, 46, -39, -8)
        p.cover(-22, 18, "master_arm_guard", "master_arm_sw", three=True, arrow=True)
        for j, text in enumerate(("GUNS MSL", "& CAMR", "OFF", "CAMR ONLY")):
            p.label(text, 5, (38, 33, 19, 3)[j], 2.68)
        p.line(23, 46, 23, -8)
        p.label("EXTERNAL STORES", 62, 43, 2.75)
        p.label("SAFE", 62, 35, 2.3)
        p.label("BOMB", 44, 29, 2.2)
        p.label("RIPL", 38, 17, 2.2)
        p.label("RKT", 82, 29, 2.2)
        p.knob(62, 16, 0, 12.5, key="external_stores_knob", ticks=4, span=150, stops="0.0,0.3333,0.6667,1.0")
        p.line(100, 46, 100, -42)
        p.label("EMER ALL JETT", 130, 44, 2.65)
        p.t.stripe(130, 18, 43, 41, 12, g.YELLOW)
        p.button(130, 18, 14, g.GOLD, 9, key="emer_all_jett_btn")
        g.collar(p.root, (116, -27, 0), 11.2, 9.2, 9.5, g.RED, n=20)
        p.button(116, -27, 6.2, g.RED, 6.0, key="select_jett_btn")
        p.toggle(142, -27, key="select_jett_sw", three=True)
        p.label("SELECT JETT", 128, -9, 2.55)
        p.label("ALL", 142, -45, 2.2)
        p.line(-105, -10, 91, -10)
        p.line(-23, -10, -12, -3)
        p.line(-12, -3, -1, -10)
        for i in range(7):
            u = -96+i*29
            p.toggle(u, -28, tip=g.GOLD if i in (0, 3, 6) else None, key=f"armt_pos_{i+1}_sw")
            p.line(u, -9, u, -14)
            p.label("OFF", u, -40, 2.05)
        p.label("ARMT POSITION SELECT", -9, -47, 2.65)
        p.finish()
    extra=5 if g.tandem else 0
    p = Panel(atlas, "lower", "Engine start", (-349, y, z-158.5-extra), 0,
              size=(140, 99+2*extra), tilt=90)
    if g.tandem:
        f2.engine_start(p)
    else:
        # Center the bat between the two fuel guard sweep envelopes.
        p.label("LDG & TAXI", -35, 40, 2.9)
        p.toggle(-35, 25, key="landing_taxi_light_sw", three=True)
        p.label("ENGINE START", 21, 41)
        for i, text in ((1, "L"), (41, "R")):
            p.button(i, 19, 9, key="engine_start_"+text.lower()+"_btn")
            p.label(text, i-14, 29)
        p.line(-63, 3, 60, 3)
        for i, side in ((-49, "l"), (-21, "r")):
            p.cover(i, -21, "fuel_shutoff_"+side+"_guard", "fuel_shutoff_"+side+"_sw")
            p.label(side, i, 7, 2.9)
        p.label("FUEL SHUTOFF", -35, 12, 2.65)
        p.label("ARMT LIGHT", 28, -5)
        p.knob(28, -26, -36, key="armt_light_knob", ticks=7)
        p.finish()

    p = Panel(atlas, "upper", "Right vertical", (239, y, z-55), 0, size=(326, 106), tilt=90)
    if g.tandem:
        f2.right_vertical(p)
    else:
        p.label("CABIN PRESS", -116.5, 43)
        cabin_y = 4.5
        p.cover(-143, cabin_y, "cabin_press_guard", "cabin_press_ram_dump_sw", three=True)
        for v, label in ((14, "RAM"), (9.5, "DUMP"), (0, "NORMAL"), (-8, "DEFOG"), (-12.5, "ONLY")):
            p.label(label, -121, cabin_y+v, 2.52)
        p.label("CABIN TEMP", -76, 43)
        p.toggle(-99, 20, key="cabin_temp_sw", three=True)
        p.label("AUTO", -99, 35, 2.57)
        p.label("MAN", -99, 6, 2.57)
        p.knob(-62, 18, 32, 12, key="cabin_temp_knob", ticks=7)
        p.label("COLD", -78, 4, 2.48)
        p.label("HOT", -45, 4, 2.48)
        p.knob(-120, -27, 45, 11, key="canopy_defog_knob", ticks=7)
        p.label("CANOPY DEFOG", -120, -46, 2.7)
        p.line(-35, 48, -35, -47)
        for u, text in ((-87, "PITOT"), (-54, "ENGINE")):
            p.label(text, u, -11, 2.84)
            p.toggle(u, -25, key=text.lower()+"_heat_sw")
        p.label("ANTI-ICE", -70, -45, 2.8)
        p.label("EXT FUEL", 10, 44)
        p.line(-34, 6, 149, 6)
        for u, text, key in ((-9, "CL", "ext_fuel_center"), (31, "PYLONS", "ext_fuel_pylons"),
                             (111, "AUTO BAL", "fuel_auto_balance")):
            p.toggle(u, 22, key=key+"_sw")
            p.label(text, u, 36, 2.6)
            p.label("OFF", u, 10, 2.35)
        p.label("INT FUEL", 32, -2)
        for u, text, key in ((-9, "L BOOST PUMP", "fuel_boost_l"), (33, "CROSSFEED", "crossfeed"),
                             (75, "R BOOST PUMP", "fuel_boost_r")):
            p.toggle(u, -21, key=key+"_sw")
            p.label(text, u, -38, 2.6)
        p.label("CANOPY JETTISON", 126, -2, 2.8)
        canopy_pull(p,atlas,126,-26,"canopy_jettison_handle")
        p.finish()
    p = Panel(atlas, "lower", "Generators and oxygen", (349, y, z-158.5), 0, size=(140, 99), tilt=90)
    if g.tandem:
        from .f2_air import oxygen_base
        oxygen_base(p,False)
        f2.generator_switches(p)
    else:
        p.toggle(-38, 18, key="batt_master_sw")
        p.label("BATT", -38, 36, 4.2)
        for u, text in ((-52, "L GEN"), (-22, "R GEN")):
            p.toggle(u, -19, key="generator_"+text[0].lower()+"_sw", three=True)
            p.label(text, u, -4, 3.68)
    dial = g.STD["instruments_ms33638"]["two_inch_secondary_2ati"]
    radius = dial["panel_cutout_diameter_mm"]/2
    assert np.hypot(43-19,29+19)-radius-18 >= 5
    p.gauge(19,-19,radius,"LOX")
    if not g.tandem:
        inlet(p,43,29)
    p.finish()


# F-2 installation. This visual fit preserves the P-09 part origin,
# pitch and rail size. With both vertical carriers at Y=682, the top of
# ARC-164 reaches Y=682.63 and the two cheek faces meet the upper inside
# corners of the openings in the pilot and instructor views (Figs 1-7/8).
F2_RACK_ADVANCE_MM = 100.


def pedestal_frame(g, *, rear=False):
    origin = Vector(PEDESTAL_ORIGIN_M)/MM
    local = Matrix.Rotation(radians(76), 3, "X")
    # The sloping radio rack bears on a folded plinth between the heel pans.
    travel=F2_RACK_ADVANCE_MM if g.tandem else 0.
    reach=707 if g.tandem else 708
    frame = g.pivot("Rear_Pedestal frame" if rear else "Pedestal frame", None, (0, travel, 0))
    # Follow the face normal in rack coordinates, with the first land
    # 9 mm behind the rail. The lower return carries load to the heel pan.
    def skirt_edge(z):
        return origin.y+(z-origin.z)*local.col[1].y/local.col[1].z+10
    for sign in (-1,1):
        g.plate(frame,"Rack skirt",(sign*69,0,0),
                [(504,-852),(504,-758),(skirt_edge(-740),-740),
                 (skirt_edge(-403),-403),(reach,-403),(reach,-852)],4,g.TUB,1,g.SIDE)
        if g.tandem:
            g.block(frame,"Foot flange",(sign*76,602.5,-848.75),(14,204,8.5),g.DARK,1)
        else:
            g.block(frame,"Foot flange",(sign*76,606,-849),(14,211,9),g.DARK,1)
    base=105 if g.tandem else 106
    g.block(frame,"Floor boot",(0,558,-748-base/2),(132,105,base),g.TUB,3)
    if g.tandem:
        # A short folded angle directly below the main panel. The long
        # overhanging saddle in the single-seat mockup would pass through
        # both the beam and the carrier here. Follow the 76 degree case.
        profile = [(582.74,-404.26),(582.24,-403.3),(582.24,-399.1),(583.5,-398),
                   (615.4,-398),(618,-399.2),(618,-412.94),(596,-407.45)]
        g.plate(frame,"Rack cap" if rear else "Upper saddle",(0,0,0),
                profile,149.1,g.SATIN,.28,g.SIDE)
        if not rear:
            # Return under the flat of the scope, stopping before the
            # lower main panel. No hard contact with the adjustment knobs.
            g.plate(frame,"Scope collar",(0,0,0),
                    [(565.3,-397.2),(566.7,-395),(570,-395),(592,-396.4),
                     (597,-397.4),(597,-398),(582,-398),(567,-398.1)],
                    134,g.CAP,.16,g.SIDE)
    elif rear:
        # The offset repeater has no centreline eyebrow. Close the rack
        # immediately behind the rail, below the vertical carrier lip.
        g.plate(frame,"Rack cap",(0,0,0),
                [(597.2,-402),(707,-402),(707,-415),(635,-415),(599,-407)],
                149.1,g.SATIN,.45,g.SIDE)
    else:
        # A slim folded eyebrow bridges the rack to the underside of the radar.
        g.plate(frame,"Upper saddle",(0,0,0),
                [(584.45,-399.04),(587,-397.9),(636,-397.4),(658,-397.1),
                 (707,-396.9),(707,-415),(635,-415),(599,-407),(597.2,-402.2)],
                149.1,g.SATIN,.32,g.SIDE)
        g.plate(frame,"Scope collar",(0,0,0),
                [(600,-398),(622,-396.6),(644,-395.7),(660,-395.3),(672,-394.5),
                 (694,-394.5),(703,-396),(703,-402),(623,-401)],134,g.CAP,.48,g.SIDE)
    for sign in (-1,1):
        for v in (517,675):
            g.screw(frame,(sign*77,v,-844.5),UP,sign*29,3)


def pedestal(atlas):
    g = atlas.g
    origin = Vector(PEDESTAL_ORIGIN_M)/MM
    if g.tandem:
        origin.y += F2_RACK_ADVANCE_MM
    angle = 76
    local = Matrix.Rotation(radians(angle), 3, "X")
    top = (MAIN_PANEL_BOTTOM_Z_M/MM-origin.z-1)/local.col[1].z
    if g.tandem:
        # Seat the rack 5.25 mm below the upper lip. The full 105 degree chart
        # clears the video knob even at its maximum turning radius.
        top -= 5.25/local.col[1].z
    pitch = g.STD["panels_dzus_ms25212"]["ms25212_type_i"]["dzus_vertical_pitch_mm"]
    support = g.pivot("Center pedestal", None, origin)
    support.rotation_euler.x = radians(angle)
    height = 37*pitch
    backing=g.block(support, "Pedestal body", (0, top-height/2, -55), (146, height, 95.8), g.TUB, 3)
    for u in (-73.4, 73.4):
        g.block(support, "Pedestal rail", (u, top-height/2, -7), (2.3, height, 13), g.DARK, .84)
    pedestal_frame(g)
    y = top

    def row(name, units, light=False):
        nonlocal y
        y -= units*pitch
        location = origin + local.col[1]*(y+units*pitch/2)
        return Panel(atlas, "center", name, location, units, tilt=angle, light=light)

    if g.tandem:
        f2.arc164(row("AN ARC-164 UHF",12))
        f2.tacan(row("AN ARN-118 TACAN",7))
        f2.navigation(row("Navigation mode",3))
    else:
        p = row("AN ARC-164 UHF", 12)
        p.label("AN/ARC-164 UHF", -23, 49, 3.6)
        p.label("PRESET", 30, 49, 2.88)
        p.label("CHAN", 48, 28, 2.9)
        p.knob(48, 8, -30, 9, key="uhf_channel_knob",
               stops=",".join(f"{i/19:.4f}" for i in range(20)))
        # Individual cylindrical drum windows with a shared engraved texture.
        # Arc length across the cylinder keeps the numbers evenly spaced.
        for i, digit in enumerate("25100"):
            u = -45+i*14
            p.box(u, 33, 2.2, 13.9, 23, 4.4, g.GRAPHITE, .48)
            p.box(u, 33, 4.5, 12.3, 21, 1.2, g.RUBBER)
            for side in (-1, 1):
                p.box(u, 33+side*8, 7.4, 13.85, 5.5, 3.6, g.DARK, .45)
            tile = atlas.tile("lower", 13, 23, (226, 219, 195), .45)
            tile.legend(digit, 0, 0, 6.65)
            tile.bake(ink=(23, 24, 27), grain=0)
            verts = [(x, 16*sin(a), 16*cos(a)) for a in np.linspace(-.65, .65, 11) for x in (-5.5, 5.5)]
            faces = [(k, k+1, k+3, k+2) for k in range(0, 20, 2)]
            drum = g.mesh_part(p.root, "Tuning drum", (u, 33, -7.6), verts, faces, g.INK, smooth=True,
                               uv=lambda f, v: tile.uv(v.x, 16*g.atan2(v.y, v.z)))
            if drum.data.polygons[0].normal.z < 0:
                drum.data.flip_normals()
            p.knob(u, 9, 12, 5.6, g.TUB, key=f"uhf_tuning_{i+1}_knob", span=324,
                   stops=",".join(f"{k/9:.4f}" for k in range(10)))
        p.label("04", 30, 36, 6.2)
        p.ring(30, 36, 9)
        p.label("MHZ", -17, -3, 2.4)
        p.line(-58, -8, 57, -8)
        p.knob(-40, -33, 0, key="uhf_function_knob")
        for a, text in zip((60, 20, -20, -60), ("OFF", "MAIN", "BOTH", "ADF")):
            v = twist(a).col[1]
            p.line(-40+v.x*14, -33+v.y*14, -40+v.x*17, -33+v.y*17, .9)
            p.label(text, -40+v.x*23, -33+v.y*21, 2.54)
        p.button(-16, -40, 4.3, key="uhf_tone_btn")
        p.label("TONE", -16, -51, 2.6)
        p.knob(-3, -22, 28, 7.5, g.CAP, key="uhf_volume_knob")
        p.label("VOL", -3, -12, 2.6)
        p.toggle(12, -37, key="uhf_squelch_sw", axis="y")
        p.label("OFF", 3, -46, 2.4)
        p.label("ON", 21, -46, 2.4)
        p.label("SQUELCH", 12, -51, 2.6)
        p.knob(41, -36, 0, 10.5, key="uhf_freq_mode_knob", span=100, stops="0.0,0.5,1.0")
        for a, text in zip((50, 0, -50), ("MANUAL", "PRESET", "GUARD")):
            v = twist(a).col[1]
            p.line(41+v.x*13, -36+v.y*13, 41+v.x*16, -36+v.y*16, .9)
            p.label(text, 41+v.x*20, -36+v.y*22, 2.46)
        p.finish()
        p = row("AN ARN-118 TACAN", 7)
        p.label("AN/ARN-118 TACAN", -32, 24, 3.2)
        p.label("0 8 3 X", -32, 9, 6.5)
        for x, v, w, h in ((-32, 17, 56, 2), (-32, 1, 56, 2), (-59, 9, 2, 16), (-5, 9, 2, 16)):
            p.box(x, v, 1.5, w, h, 3, g.GRAPHITE)
        for u in (-48, -16):
            p.knob(u, -16, u, 7.6, key="tacan_channel_"+("tens" if u == -48 else "units"),
                   span=324, stops=",".join(f"{k/9:.4f}" for k in range(10)))
        p.label("CHAN", -32, -4.3, 2.55)
        p.button(-32, -16, 4, key="tacan_test_btn")
        p.label("TEST", -32, -27, 2.6)
        p.toggle(7, 12, key="tacan_band_sw")
        p.label("X", 18, 18, 2.8)
        p.label("Y", 18, 6, 2.8)
        p.knob(31, 18, -60, 7, g.CAP, key="tacan_volume_knob")
        p.label("VOL", 46, 18, 2.7)
        p.knob(39, -16, 0, 10, key="tacan_mode_knob", span=120, stops="0.0,0.33,0.67,1.0")
        for a, text in zip((60, 20, -20, -60), ("OFF", "REC", "T/R", "A/A")):
            v = twist(a).col[1]
            p.line(39+v.x*12, -16+v.y*12, 39+v.x*15, -16+v.y*15, .9)
            p.label(text, 39+v.x*20, -16+v.y*20, 2.55)
        p.finish()
        p = row("Transfer", 3)
        p.label("INTERCOM", -40, 8, 3)
        p.toggle(-41, -3, key="intercom_sw")
        for u,word in ((-7, "COMM"), (20, "RADAR"), (47, "NAV")):
            p.label(word, u, 8, 2.75)
            p.toggle(u, -3, key="transfer_"+word.lower()+"_sw")
        p.finish()
    p = row("Rudder adjustment", 5, True)
    p.label("RUDDER PEDAL ADJ", 0, 15, 3.6)
    pull = press(g.pivot("Rudder pull", p.root, (0, -2, 0)),
                 "rudder_pedal_adjust", "axis_mechanical", 10)
    if g.tandem:
        from .f2_emergency import pedal_adjuster
        pedal_adjuster(p,pull,backing,y+5*pitch/2-2-(top-height/2))
    else:
        p.box(0, -2, 1.1, 78, 22, 2.2, g.DARK, 1)
        p.box(0, -2, 2.3, 73, 18, .4, g.VOID, .18)
        g.turn(pull, "Stem", (0, 0, 0), [(4.6, -9), (4.6, 12), (7, 15)], g.STEEL, n=12)
    # Radiused end caps and a shallow finger scallop on either side of the boss.
    rings = [[Vector((x, r*cos(a), 17+offset+.77*r*sin(a)))*MM
              for a in np.arange(12)*np.pi/6] for x,r,offset in
             [(-31,3,0),(-30,6,0),(-26,7,0),(-14,5.8,1),(0,8.2,-2),
              (14,5.8,1),(26,7,0),(30,6,0),(31,3,0)]]
    loft_station_profiles("Cast T pull", rings, parent=pull, material=g.CAP, subd_levels=0 if g.tandem else 1)
    p.finish()
    p = row("Pedestal breakers",10)
    if g.tandem:
        from .breaker_bank import fitted_pedestal
        fitted_pedestal(p)
        p = Panel(atlas,'correction','Rear_Card_sleeves',p.root.location/MM,10,tilt=angle)
        f2.correction_cards(p)
        f2.aft(p)
    else:
        breakers(p,"28 VOLT DC",4,3)
    assert abs(y-top+height) < .001


def batch_fixed(g, required):
    """Keep each datum's primary surface and share the remaining rigid parts.

    The mesh-bearing roots retain their local frames. No descending through
    a control: its entire moving subtree must survive, including the lenses.
    """
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    roots = [o for o in scene.objects if o.parent is None and "ocs_control_id" not in o]
    controls = {o: o.matrix_world.copy() for o in scene.objects if "ocs_control_id" in o}
    surfaces = {name: g.INK for name in required}
    for name in ORIGINS:
        surfaces[name] = g.QUADRANT_INK
    for name in ("Console_left", "Console_right", "Center pedestal"):
        surfaces[name] = g.TUB
    assert required <= {o.name for o in roots}
    # Near-black, low-gloss finishes share a single static draw. Moving
    # parts retain their authored materials, including all lamp instances.
    palette = {g.CAP: g.SATIN, g.VOID: g.RUBBER, g.NICKEL: g.STEEL}
    combined = bpy.data.objects.new("Fixed fittings", bpy.data.meshes.new("Fixed fittings"))
    scene.collection.objects.link(combined)
    pieces = []

    def subset(mesh, index, keep):
        bm = bmesh.new()
        bm.from_mesh(mesh)
        discard = [f for f in bm.faces if (f.material_index == index) != keep]
        bmesh.ops.delete(bm, geom=discard, context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        assert len(mesh.polygons)

    for obj in roots:
        if obj.name in required:
            index = list(obj.data.materials).index(surfaces[obj.name])
            part = bpy.data.objects.new("Hardware", obj.data.copy())
            scene.collection.objects.link(part)
            part.matrix_world = obj.matrix_world.copy()
            subset(obj.data, index, True)
            subset(part.data, index, False)
        else:
            for child in list(obj.children):
                world = child.matrix_world.copy()
                child.parent = None
                child.matrix_world = world
            part = obj
        for slot in part.material_slots:
            # Preserve the palm's polished bezel after static batching.
            if slot.material in palette and not (slot.material == g.NICKEL and obj.name == "Radar console"):
                slot.material = palette[slot.material]
        pieces.append(part)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = combined
    for obj in [combined, *pieces]:
        obj.select_set(True)
    bpy.ops.object.join()
    combined.select_set(False)
    # Joining into an initially empty mesh can leave the render UV unset
    # in Blender. In that case glTF would export an invalid texCoord of -1.
    assert len(combined.data.uv_layers) == 1
    combined.data.uv_layers.active_index = 0
    combined.data.uv_layers[0].active_render = True
    bpy.context.view_layer.update()
    for obj, matrix in controls.items():
        assert np.allclose(obj.matrix_world, matrix, atol=1e-6), obj.name
    print(f"Preserved {len(controls)} complete pivot transforms and {len(required)} mating surfaces.")


def build_front_consoles_pedestal(scratch, parent=None, preset="assembly", tandem=None, power_check=None):
    """Add this module to an existing cockpit, preserving the caller's scene."""
    window = bpy.context.window
    destination = window.scene
    workspace = bpy.data.scenes.new("P09 build")
    window.scene = workspace
    try:
        g = configure_p02(scratch, preset, bool(tandem))
        g.tandem = bool(tandem)
        count = build_quadrant(g,power_check)
        if preset == "assembly" and not tandem:
            assert 20000 <= count <= 25000, count
        g.QUADRANT_INK = g.INK
        atlas = Atlas(g)
        consoles(atlas)
        vertical_panels(atlas)
        pedestal(atlas)
        atlas.finish()
        g.consolidate()
        if tandem:
            tandem(g, workspace)
        card = REPO / "prototypes/p09_f5e_front_consoles_vertical_pedestal/asset_manifest.toml"
        if not tandem:
            batch_fixed(g, set(tomllib.loads(card.read_text("utf8"))["required_node_names"]))
        objects = list(workspace.objects)
        for obj in objects:
            destination.collection.objects.link(obj)
            if obj.parent is None and parent is not None:
                obj.parent = parent
        return objects
    finally:
        window.scene = destination
        bpy.data.scenes.remove(workspace)
