# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Make offline contact sheets. Only the ignored study sheet ever reads the private photos."""
import hashlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
EV = ROOT/'evidence'
SCRATCH = ROOT/'_renders'
OWNER = ROOT.parent/'p11_f5f_rear_station_assembled_2seat/_renders/owner_refs/abaec65/otto-b8'
DIGEST = hashlib.sha256((ROOT/'b8_grip.glb').read_bytes()).hexdigest()
INK, MUTED, RED = '#19232d', '#53606b', '#ab251e'

def font(name,size):
    return ImageFont.truetype(name+'.ttf',size)

def label(sheet,xy,text,sz=22,color=INK,bold=False):
    ImageDraw.Draw(sheet).text(xy,text,fill=color,font=font('segoeuib' if bold else 'segoeui',sz))

def board(w,h,title):
    result = Image.new('RGB',(w,h),'#f7f8f9')
    label(result,(32,18),'F-5F    /    B-8',23,RED,True)
    label(result,(240,12),title,31,INK,True)
    label(result,(w-325,22),'GLB    '+DIGEST[:16],19,MUTED)
    return result

def stock(name):
    return Image.open(EV/(name+'.png')).convert('RGB')

def place(sheet,x,y,w,h,im):
    scale = min(w/im.width,h/im.height)
    im = im.resize((round(scale*im.width),round(scale*im.height)),Image.Resampling.LANCZOS)
    sheet.paste(im,(x+(w-im.width)//2,y+(h-im.height)//2))

def overview():
    poses = [('control','Control side'),('thumb','Thumb side'),
             ('palm','Palm side'),('pair_right','Trigger three-quarter')]
    panels = [(stock(key),title) for key,title in poses]
    widths = [round(im.width*662/im.height) for im,_ in panels]
    sheet = board(sum(widths)+64+20*(len(panels)-1),826,'Isolated grip    /    F-2 controls')
    x = 32
    for (im,title),w in zip(panels,widths):
        place(sheet,x,78,w,662,im)
        label(sheet,(x,753),title,23,INK,True)
        x += w+20
    sheet.save(EV/'overview.jpg',quality=95,subsampling=0)

def comparisons():
    SCRATCH.mkdir(exist_ok=True)
    sheet = board(1550,2648,'OTTO study    /    Isolated grip')
    # Photo windows frame the upper mould separately from the bench fittings.
    refs = [
        ('01','control','Control side',(180,0,1790,2540)),
        ('02','worn_angle','Release platform',(0,0,180,365)),
        ('03','trigger','Trigger profile',(0,0,230,371)),
        ('05','thumb','Thumb side',(75,0,325,400)),
        ('04','pair_left','Left three-quarter',(0,0,199,403)),
        ('04','pair_right','Right three-quarter',(224,0,457,403)),
        ('06','palm','Palm side',(70,0,320,400))]
    for i,(num,key,title,crop) in enumerate(refs):
        if num=='04':
            continue
        x, y = 32+(i%2)*754, 80+(i//2)*634
        label(sheet,(x,y),num+'   '+title,22,INK,True)
        label(sheet,(x+376,y),'F-2    /    '+title,22,MUTED)
        photo = Image.open(next(OWNER.glob(num+'-*'))).convert('RGB').crop(crop)
        ImageDraw.Draw(sheet).rectangle((x,y+42,x+354,y+609),fill='white')
        place(sheet,x,y+42,354,568,photo)
        place(sheet,x+376,y+42,354,568,stock(key))
    y = 1348
    label(sheet,(32,y),'04   OTTO pair',22,INK,True)
    label(sheet,(786,y),'F-2    /    Left three-quarter',22,MUTED)
    label(sheet,(1162,y),'F-2    /    Right three-quarter',22,MUTED)
    pair = Image.open(next(OWNER.glob('04-*'))).convert('RGB')
    ImageDraw.Draw(sheet).rectangle((32,y+42,762,y+609),fill='white')
    place(sheet,32,y+42,730,568,pair)
    place(sheet,786,y+42,354,568,stock('pair_left'))
    place(sheet,1162,y+42,354,568,stock('pair_right'))
    x,y = 786,1982
    label(sheet,(x,y),'F-2    /    Switch detail',22,INK,True)
    place(sheet,x,y+42,568,568,stock('switches'))
    sheet.save(SCRATCH/'matched.jpg',quality=95,subsampling=0)


if __name__=='__main__':
    overview()
    comparisons()
