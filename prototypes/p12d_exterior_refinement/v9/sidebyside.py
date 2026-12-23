# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare exact 30 Hz shots. Inset strips are 1:1 pixel windows."""
from tests9 import *
from plates import font,INK,ACCENT,WARM,FOIL,PAPER,LABEL
from PIL import ImageDraw
from concurrent.futures import ThreadPoolExecutor

def align(job,tag):
    orig=BASE/'_renders/ued5edf1cc6/detail'
    assert load(orig/'run.json')['sha256']==EXPECTED[0] and load(orig/'run.json')['motion']==EXPECTED[1]
    a=orig/'surface'
    b=ue(job)/'surface9'
    target=OUT/'matched'
    target.mkdir(exist_ok=True)
    t=load(a/'index.json')
    s=load(b/'index.json')
    assert s['source']==digest(work(tag)/NEW[0])
    assert t['rate']==s['rate']==30
    pairs=[]
    shots=[]
    windows={'wing':(572,196),'flaps':(709,236),'empennage':(384,497),'trunk':(485,405),'port':(801,298)}
    for k,(x,y) in windows.items():
        v8=next(j for j in t['cuts'] if j['view']==k)
        v9=next(j for j in s['cuts'] if j['view']==k)
        assert v8['path']==v9['path'] and v8['count']==v9['count']
        shots.append(dict(view=k,offset=len(pairs),count=v9['count'],label=v9['label'],
             v8=v8['offset'],v9=v9['offset'],window=[x,y,936,322]))
        for i in range(v8['count']):
            pairs.append((len(pairs),v8['offset']+i,v9['offset']+i,v9['label'],x,y))
    def frame(desc):
        num,i,j,title,x,y=desc
        board=Image.new('RGB',(1920,1080),INK)
        p=ImageDraw.Draw(board)
        def line(xs,ys,phrase,colour,size=22):
            p.text((xs,ys),phrase,fill=colour,font=font(size,True),anchor='lm')
        for offset,path,label,colour in ((16,a/f'f{i:05d}.png','V8',WARM),(968,b/f'f{j:05d}.png','V9',ACCENT)):
            with Image.open(path) as tmp:
                im=tmp.convert('RGB')
            assert im.size==(1920,1080)
            line(offset,45,label+'     /     '+title.upper(),colour,26)
            board.paste(im.resize((936,526),Image.Resampling.LANCZOS),(offset,86))
            p.rectangle((offset,618,offset+935,670),fill=FOIL)
            line(offset+15,643,'NATIVE DETAIL     /     936 x 322 px',LABEL,18)
            board.paste(im.crop((x,y,x+936,y+322)),(offset,677))
        line(16,1039,'F-5E    /    49        UE 5.9    /    EDITOR',PAPER,19)
        line(968,1039,f'V8    {i/30:06.2f} s          V9    {j/30:06.2f} s          30 fps',PAPER,19)
        board.save(target/f'f{num:05d}.png',compress_level=2)
    with ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(frame,pairs))
    dump(target/'index.json',dict(source=s['source'],original=t['source'],rate=30,saved=len(pairs),cuts=shots))
    print('Aligned pairs',len(pairs))

if __name__=='__main__':align(*sys.argv[1:])
