"""Offline P-12a inspection from the exported GLB. References stay in _renders.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from pathlib import Path
import sys
import subprocess


def inspect(glb,out):
    import bpy
    from mathutils import Vector, Matrix
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 5
    scene.cycles.max_bounces = 3
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.world = bpy.data.worlds.new("Overcast")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (.44,.55,.68,1)
    bg.inputs[1].default_value = .68
    for position,intensity,spread in [((-4,2,6),3.0,.26),((2,-3,2),2,.18),((-2,-4,.4),.52,.35)]:
        sun = bpy.data.lights.new("Sun","SUN")
        sun.energy,sun.angle = intensity,spread
        obj = bpy.data.objects.new("Sun",sun)
        scene.collection.objects.link(obj)
        obj.rotation_euler = Vector(position).to_track_quat("Z","Y").to_euler()
    cam = bpy.data.cameras.new("Free flight")
    eye = bpy.data.objects.new("Free flight",cam)
    scene.collection.objects.link(eye)
    scene.camera = eye
    cam.clip_start = .002
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.use_persistent_data = True

    def shot(name,centre,ray,span,w=1120,h=660,ortho=False):
        x,d,z = centre
        p = Vector((x,7.3405-d,z))
        eye.location = p+Vector(ray)
        eye.rotation_euler = (p-eye.location).to_track_quat("-Z","Y").to_euler()
        if name=="plan":
            eye.rotation_euler = Matrix(((0,1,0),(-1,0,0),(0,0,1))).to_euler()
        cam.type = "ORTHO" if ortho else "PERSP"
        cam.ortho_scale = span
        cam.lens = 36*Vector(ray).length/span
        scene.render.resolution_x,scene.render.resolution_y = w,h
        scene.render.filepath = str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)

    only = sys.argv[sys.argv.index("--shots")+1:] if "--shots" in sys.argv else []
    def view(name,*args,**kw):
        if not only or name in only:
            shot(name,*args,**kw)
    view("profile",(0,2.68,1.56),(-6,0,0),5.64,1380,500,True)
    view("m39",(-.241,2.33,1.51),(-.245,.54,.24),.68)
    view("collar",(0,4.92,2.10),(-1.08,1.91,1.04),1.95)
    view("deck",(0,6.36,2.19),(-1.57,-1.53,1.00),2.20)
    view("intake",(-.62,6.38,1.51),(-1.11,1.58,.215),1.67,1200,840)
    view("louvers",(-.514,6.17,1.48),(-.170,.376,.018),.514)
    view("aerials",(0,3.13,.986),(-1.12,.40,-.34),1.09)
    view("navigation",(-.875,6.615,1.494),(-.40,.135,.075),.452)
    view("E_20cm",(-.47,5.44,1.812),(-.2,0,0),.311,1000,720)
    view("RESCUE_20cm",(-.475,4.78,1.558),(-.2,0,0),.507,1360,560)
    view("PULL_20cm",(-.475,4.5,1.558),(-.2,0,0),.215,900,700)
    view("01549_20cm",(-.047,12.48,2.694),(-.2,0,0),.829,1620,640)
    view("tail",(0,12.86,2.65),(-4.2,-1.4,1.05),4.34,1200,990)
    view("trunnion",(-.69,13.01,1.45),(-1.05,-.91,.81),1.64)
    view("auxiliary",(-.735,10.90,1.55),(-.89,.39,.20),1.17,920,720)
    view("insignia",(-.77,9.25,1.53),(-2.22,0,.07),3.6,1560,560)
    view("gun_bay",(-.44,3.265,1.42),(-1.12,.28,.18),1.33)
    view("hero",(0,6.48,1.92),(-14,9,4.7),15.5,1700,710)
    bpy.data.objects["Glazing"].hide_render = True
    view("open_bay",(0,5.36,1.81),(-.96,1.33,2.85),3.53,1200,865)
    bpy.data.objects["Glazing"].hide_render = False
    scene.render.film_transparent = True
    scene.cycles.samples = 2
    scene.cycles.use_denoising = False
    # Opaque silhouette including clear parts.
    override = bpy.data.materials.new("Mask")
    scene.view_layers[0].material_override = override
    view("side",(0,7.3405,2.1),(-20,0,0),16,1920,540,True)
    view("plan",(0,7.3405,2.1),(0,0,20),16,1920,660,True)
    view("front",(0,7.3405,2.1),(0,20,0),6,720,540,True)
    if not only or "side" in only:
        subprocess.run(["python",str(Path(__file__).resolve()),"overlay"],check=True)


def overlay():
    from PIL import Image, ImageDraw, ImageFilter
    base = Path(__file__).resolve().parent
    out = base/"_renders"
    refs = base.parents[1]/"reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views"
    canvas = Image.new("RGB",(2220,1610),"#182632")
    pen = ImageDraw.Draw(canvas)
    for i,(prefix,ppm,tip,ground,plan,front) in enumerate([
        ("owner_01",62.2,14,270,553,(553,938)),("03_nasa",71.0,282,1714,782,(577,1381))]):
        plate = Image.open(next(refs.glob(prefix+"*"))).convert("RGBA")
        bg = Image.new("RGB",plate.size,"white")
        bg.paste(plate,mask=plate.getchannel("A"))
        x = 16+1100*i
        pen.text((x,18),"OWNER 01   /   7 STATIONS" if not i else "NASA CR-158936   /   FIGURE 3",
                 fill="#f4bc5e",font_size=22)
        for j,(name,cx,cy,w,h,y) in enumerate([
            ("side",tip+7.3405*ppm,ground-2.1*ppm,1076,320,60),
            ("plan",tip+7.3405*ppm,plan,1076,600,395),
            ("front",front[0],front[1]-2.1*ppm,1076,510,1010)]):
            background = bg.transpose(Image.Transpose.ROTATE_90) if i==0 and j==2 else bg
            if i==0 and j==2:
                cy += 1200-2*front[1]
            scale = 66 if j<2 else 112
            factor = ppm/scale
            frame = background.transform((w,h),Image.Transform.AFFINE,
                    (factor,0,cx-factor*w/2,0,factor,cy-factor*h/2),
                    Image.Resampling.BICUBIC,fillcolor="white")
            mask = Image.open(out/(name+".png")).getchannel("A")
            mask = mask.resize(tuple(round(a*scale/120) for a in mask.size),Image.Resampling.LANCZOS)
            pos = ((w-mask.width)//2,(h-mask.height)//2)
            frame.paste("#007f8b",pos,mask.filter(ImageFilter.MaxFilter(5)))
            # Keep every reference line visible beneath the interior wash.
            orig = background.transform((w,h),Image.Transform.AFFINE,
                    (factor,0,cx-factor*w/2,0,factor,cy-factor*h/2),Image.Resampling.BICUBIC,fillcolor="white")
            frame.paste(Image.blend(orig,Image.new("RGB",(w,h),"#35bda4"),.31),mask=centred(mask,(w,h)))
            canvas.paste(frame,(x,y))
    pen.text((22,1544),"P-12a    /    teal silhouette, uniform scale per plate, ground and pitot registration. "
             "Wing, gear, stores and final engines belong to P-12b.",fill="white",font_size=21)
    canvas.save(out/"ortho_overlay_check.png")


def centred(im,size):
    from PIL import Image
    result = Image.new("L",size)
    result.paste(im,((size[0]-im.width)//2,(size[1]-im.height)//2))
    return result


def webgl(shots):
    """Capture the actual offline packet with a fresh headless Edge profile.
    Arguments after 'webgl' select a subset, or omit to run every station.
    Eye positions are offsets in Blender space from the indicated station.
    """
    from os import environ
    from time import sleep, monotonic
    from tempfile import TemporaryDirectory
    from PIL import Image
    root = Path(__file__).resolve().parent
    out = root/"_renders"
    out.mkdir(exist_ok=True)
    viewer = (root/"review_packet.html").as_uri()
    browser = next(Path(environ[k])/"Microsoft/Edge/Application/msedge.exe"
                   for k in ("ProgramFiles(x86)","ProgramFiles") if
                   (Path(environ[k])/"Microsoft/Edge/Application/msedge.exe").is_file())
    views = {
        "radome": ((0,1.19,1.31),(-2.60,0,.01)),
        "shoulder": ((.20,3.97,1.76),(2.81,2.05,1.22)),
        "diverters": ((0,6.55,1.72),(.001,-.49,2.85)),
        "diverter_rear": ((-.48,6.47,1.76),(-.72,-1.02,.90)),
        "blade": ((0,6.85,2.45),(-.46,-.12,.189)),
        "ventral": ((0,3.14,.97),(-1.02,.38,-.55)),
        "roots_top": ((-.70,12.935,1.45),(-.61,-.09,1.86)),
        "roots_bottom": ((.72,12.94,1.45),(.61,-.08,-1.85)),
        "roots_up": ((-.72,12.94,1.45),(-.56,.14,-1.79),"&Pitch=1"),
        "roots_down": ((.72,12.94,1.45),(.56,.12,1.79),"&Pitch=-1"),
        "fin": ((0,12.48,3.03),(-4.61,0,.07)),
        "fillet": ((0,11.35,2.32),(-1.38,1.03,.47)),
        "rudder": ((-.05,13.51,2.26),(-1.75,-.10,.26)),
        "bay": ((0,5.36,1.83),(-1.08,1.89,3.17)),
        "intake": ((-.64,6.36,1.50),(-.87,1.69,.27)),
        "nav_port": ((-.868,6.61,1.495),(-.40,.045,.107)),
        "nav_starboard": ((.868,6.61,1.495),(.40,.075,.081)),
        "slots": ((-.52,6.22,1.495),(-.40,.625,.052)),
        "heel": ((0,13.48,2.215),(-1.39,-.48,.16),"&Yaw=1"),
        "sill": ((-.467,5.15,1.85),(-1.22,.20,.18)),
        "shroud": ((0,14.28,1.73),(-.96,-1.90,.62)),
        "aft": ((0,14.32,1.77),(0,-1.86,.25)),
        "release": ((-.47,4.53,1.598),(-1.01,-.31,.166)),
        "trough": ((-.266,2.28,1.461),(-.47,.64,.366)),
        "probe": ((-.483,4,1.534),(-.306,-.18,.067)),
        "static": ((.470,3.97,1.423),(.826,.196,-.064)),
        "number": ((.411,3.24,1.39),(.99,0,.012)),
        "chin": ((0,1.99,1.157),(-2.37,.035,-.148)),
        "crown": ((0,3.97,1.92),(.27,2.89,.65)),
        "bow": ((-.428,5.087,1.979),(.356,.164,.094)),
        "bow_rear": ((.424,6.08,2.035),(-.401,.222,.114)),
        "throat": ((-.582,7.96,1.49),(-.078,1.803,.009)),
        "compressor": ((.567,7.99,1.495),(.039,.765,.005)),
        "diverter_low": ((.509,6.294,1.22),(.636,.976,-.443)),
        "splice": ((-.78,7.211,1.575),(-1.62,.38,.427)),
        "aux": ((-.747,10.89,1.52),(-1.40,.274,.135)),
        "bilge": ((0,12.63,1.37),(-1.563,-2.708,-1.637)),
        "web": ((0,14.28,1.56),(.86,-1.36,-.63)),
        "boat_tail": ((0,11.95,1.32),(-4.118,.30,-.48)),
        "nose": ((0,2.98,1.65),(-6.29,.66,.297)),
        "keel": ((0,11.99,1.49),(-5.03,.12,-.033)),
        "waist": ((-.32,6.78,1.1),(-.398,.23,-.98)),
        "hero": ((0,6.6,1.91),(-15,9.8,4.6)),
    }
    with TemporaryDirectory(dir=out,prefix="WebGL-",ignore_cleanup_errors=True) as profile:
        for name in shots or views:
            (x,d,z),(dx,dy,dz),*options = views[name]
            coords = (x+dx,z+dz,d-7.3405-dy,x,z,d-7.3405)
            url = viewer+"#view="+",".join(map(str,coords))+"".join(options)
            target = out/("webgl_"+name+".png")
            print(name,url,flush=True)
            start = target.stat().st_mtime_ns if target.exists() else 0
            run = subprocess.run([str(browser),"--headless=new","--disable-background-networking",
                            "--no-first-run","--no-default-browser-check","--user-data-dir="+profile,
                            "--window-size=1440,900","--virtual-time-budget=6500",
                            "--screenshot="+str(target),url],check=True,timeout=100,
                           capture_output=True)
            # The Windows launcher can return before the headless process.
            deadline = monotonic()+90
            while monotonic()<deadline:
                if target.exists() and target.stat().st_mtime_ns>start:
                    sleep(.45)
                    if not (Path(profile)/"lockfile").exists():
                        break
                sleep(.15)
            else:
                raise RuntimeError(name+run.stderr.decode(errors="replace")[-1000:])
            assert target.stat().st_mtime_ns>start and target.stat().st_size>18000,name
            with Image.open(target) as image:
                image.verify()
    if not shots:
        inspection_index(root)


def inspection_index(root):
    """Local contact sheet of unmodified packet views, never shipped with the asset."""
    from PIL import Image, ImageDraw
    out = root/"_renders"
    captures = [
        ("nose","Chin and windscreen profile"),("crown","Forebody crown"),("trough","M39 liner and muzzle"),
        ("number","Squadron number"),("probe","Port AoA vane"),("nav_port","Port navigation light"),
        ("bow","Windscreen bow foot"),("bow_rear","Rear bow and seal"),("bay","Cockpit recess"),
        ("intake","Splitter and rolled lip"),("slots","Perforations and throat"),("compressor","Compressor face"),
        ("diverter_low","Lower diverter"),("splice","Fuselage at 7.20 m"),("aux","Auxiliary intake"),
        ("bilge","Aft bilge"),("rudder","Rudder heel at neutral"),("shroud","Nozzle collars and drag chute")]
    sheet = Image.new("RGB",(2232,3110),"#14222c")
    pen = ImageDraw.Draw(sheet)
    pen.text((18,19),"P-12a     /     F-5E   01549      /      WebGL2     /     Free-Fly inspection",
             fill="#ebf5fa",font_size=31)
    for i,(key,label) in enumerate(captures):
        x,y = 18+(i%3)*738,78+(i//3)*504
        path = out/("webgl_"+key+".png")
        assert path.stat().st_mtime_ns >= (root/"review_packet.html").stat().st_mtime_ns,key
        with Image.open(path) as im:
            sheet.paste(im.resize((720,450),Image.Resampling.LANCZOS),(x,y))
        pen.text((x+2,y+459),label,fill="#62dec3",font_size=23)
    sheet.save(out/"inspection_index.png")


if __name__=="__main__":
    if "webgl" in sys.argv:
        webgl(sys.argv[sys.argv.index("webgl")+1:])
    elif "index" in sys.argv:
        inspection_index(Path(__file__).resolve().parent)
    elif "overlay" in sys.argv:
        overlay()
    else:
        here = Path(__file__).resolve().parent
        inspect(here/"f5e_hero_fuselage.glb",here/"_renders")
