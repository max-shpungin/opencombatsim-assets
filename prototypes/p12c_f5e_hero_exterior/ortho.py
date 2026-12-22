# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12a registered study, expanded for complete wings and gear. Local output only."""
from pathlib import Path
import sys
import subprocess


def inspect(glb,out):
    import bpy
    from mathutils import Vector, Matrix
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    for obj in bpy.context.scene.objects:
        if obj.name.startswith('Gauge_'):
            obj.hide_render = True
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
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

    shot("profile",(0,2.68,1.56),(-6,0,0),5.64,1380,500,True)
    shot("collar",(0,4.92,2.10),(-1.08,1.91,1.04),1.95)
    shot("deck",(0,6.36,2.19),(-1.57,-1.53,1.00),2.20)
    shot("intake",(-.62,6.38,1.51),(-1.11,1.58,.215),1.67,1200,840)
    shot("louvers",(-.514,6.17,1.48),(-.170,.376,.018),.514)
    shot("E_20cm",(-.47,5.44,1.812),(-.2,0,0),.311,1000,720)
    shot("RESCUE_20cm",(-.475,4.78,1.558),(-.2,0,0),.507,1360,560)
    scene.render.film_transparent = True
    scene.cycles.samples = 2
    scene.cycles.use_denoising = False
    # Opaque silhouette including clear parts.
    override = bpy.data.materials.new("Mask")
    scene.view_layers[0].material_override = override
    shot("side",(0,7.3405,2.1),(-20,0,0),16,1920,540,True)
    shot("plan",(0,7.3405,2.1),(0,0,20),16,1920,1080,True)
    shot("front",(0,7.3405,2.1),(0,20,0),9,1080,600,True)
    subprocess.run(["python","-B",str(Path(__file__).resolve()),"overlay"],check=True)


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
    pen.text((22,1544),"P-12c    /    teal silhouette, uniform scale per plate, ground and pitot registration. "
             "Bare racks, gear down, aperture open.",fill="white",font_size=21)
    canvas.save(out/"ortho_overlay_check.png")


def centred(im,size):
    from PIL import Image
    result = Image.new("L",size)
    result.paste(im,((size[0]-im.width)//2,(size[1]-im.height)//2))
    return result



if __name__=='__main__':
    if 'overlay' in sys.argv:
        overlay()
    else:
        out = Path(__file__).resolve().parent/'_renders'
        inspect(out/'F5E.glb',out)
