# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local inspection sheets only. Study views stay in the ignored tree."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
def board(items, path, w=480, h=270, cols=3):
    items=list(items)
    out=Image.new('RGB',(cols*w, ((len(items)+cols-1)//cols)*(h+24)),(20,24,29))
    draw=ImageDraw.Draw(out)
    font=ImageFont.truetype('segoeui.ttf',16)
    for i,(file,name) in enumerate(items):
        with Image.open(file) as im:
            im.thumbnail((w-2,h), Image.Resampling.LANCZOS)
            x,y=(i%cols)*w,(i//cols)*(h+24)
            out.paste(im,(x+(w-im.width)//2,y+(h-im.height)//2))
            draw.text((x+8,y+h+1),name[:(w//9)],font=font,fill=(208,219,228))
    out.save(path)
if __name__=='__main__':
    root,w,h,cols,*args=sys.argv[1:]
    files=[p for pat in (args or ['*']) for p in sorted(Path(root).glob(pat)) if p.suffix.lower() in ('.png','.jpg','.jpeg')]
    board(((p,p.stem) for p in files),Path(__file__).parent/'_renders'/'check.png',int(w),int(h),int(cols))
