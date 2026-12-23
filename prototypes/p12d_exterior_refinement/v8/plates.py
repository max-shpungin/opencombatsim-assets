# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Contact prints from untouched UE captures. Text and rules stay outside the frame."""
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from math import ceil

INK='#111c25'
FOIL='#1b2c39'
PAPER='#f1f4f3'
LABEL='#b5c9d3'
ACCENT='#50deca'
WARM='#ffbf70'
FONTS=Path('C:/Windows/Fonts')


@lru_cache
def font(size,bold):
    return ImageFont.truetype(str(FONTS/('segoeuib.ttf' if bold else 'segoeui.ttf')),size)


class Sheet:
    def __init__(self,w,h,title,slug,tag,accent=ACCENT):
        self.w=w
        self.h=h
        self.im=Image.new('RGB',(w,h),INK)
        self.p=ImageDraw.Draw(self.im)
        self.p.rectangle((0,0,10,135),accent)
        self.text(36,32,'OPENCOMBATSIM     /     F-5E TIGER II     /     527th TFTAS     /     1986',18,accent,True)
        self.text(38,86,title,41,PAPER,True)
        self.text(w-36,33,slug,20,PAPER,True,'rm')
        self.text(w-36,92,tag,20,LABEL,False,'rm')
        self.p.line((36,h-55,w-36,h-55),fill='#364755',width=2)
        self.text(36,h-29,'49     /     01549',17,accent,True)
        self.text(w-36,h-29,'UNREAL ENGINE 5.9     /     EDITOR     /     1,920 × 1,080 SOURCE FRAMES',16,LABEL,False,'rm')

    def text(self,x,y,s,size=21,c=PAPER,b=False,anchor='lm',width=None):
        f=font(size,b)
        if width:
            while f.getlength(s)>width and size>12:
                size-=1
                f=font(size,b)
        self.p.text((x,y),s,font=f,fill=c,anchor=anchor)

    def tile(self,path,x,y,w,h,title,caption='',ratio=None,accent=ACCENT):
        with Image.open(path) as img:
            assert img.size==(1920,1080),(img.size,path)
            img=img.convert('RGB')
            if ratio:
                cw=round(1080*ratio)
                a=(1920-cw)//2
                img=img.crop((a,0,a+cw,1080))
            factor=min(w/img.width,h/img.height,1.)
            size=(round(img.width*factor),round(img.height*factor))
            if size!=img.size:img=img.resize(size,Image.Resampling.LANCZOS)
            self.im.paste(img,(x+(w-size[0])//2,y+(h-size[1])//2))
        self.p.rectangle((x,y+h,x+w-1,y+h+45),FOIL)
        self.text(x+14,y+h+22,title,19,PAPER,True,width=w*.63)
        self.text(x+w-14,y+h+22,caption,17,accent,False,'rm',width=w*.31)

    def save(self,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        self.im.save(path,compress_level=6)


def board(dest,title,slug,rows,cols=2,tag='EXTERIOR MASTER     /     V8',width=1008):
    count=ceil(len(rows)/cols)
    pitch=width+14
    ht=round(width*9/16)
    sheet=Sheet(pitch*cols+58,187+(ht+60)*count,title,slug,tag)
    for j,(source,label,sub) in enumerate(rows):
        sheet.tile(source,36+pitch*(j%cols),126+(ht+60)*(j//cols),width,ht,label,sub)
    sheet.save(dest)


def compare(dest,title,entries,slug,tag='REGISTERED VIEWS     /     49',width=968):
    # Row-specific centred crops are used only for the four requested
    # owner perspectives. The full frames remain in the paired register.
    ht=round(width*9/16)
    periods=[(round(width/row[3]) if len(row)>3 and row[3] else ht)+102 for row in entries]
    sheet=Sheet(width*2+86,181+sum(periods),title,slug,tag,WARM)
    y=121
    for row,period in zip(entries,periods):
        title,cells,descr=row[:3]
        ratio=row[3] if len(row)>3 else None
        sheet.text(36,y+19,title,22,LABEL,True)
        sheet.text(sheet.w-36,y+19,descr,18,LABEL,False,'rm')
        for j,(source,caption,extra) in enumerate(cells):
            sheet.tile(source,36+(width+14)*j,y+42,width,period-102,caption,extra,ratio,WARM if j==0 else ACCENT)
        y+=period
    sheet.save(dest)
