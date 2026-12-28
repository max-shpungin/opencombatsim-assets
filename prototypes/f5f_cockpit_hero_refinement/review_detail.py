# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compose the section comparison using verified UE captures. Run with the PDF runtime."""
import io
import json
from hashlib import sha256
from pathlib import Path
import sys

from PIL import Image
from reportlab import rl_config
from reportlab.pdfgen.canvas import Canvas
rl_config.useA85=0
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders/pass2'
TEMP=OUT/'tmp'
TEMP.mkdir(exist_ok=True,parents=True)
FROZEN='--archive' in sys.argv
def read(path):
    return json.loads(path.read_bytes())


old=read(HERE/'sections.json')
index=read(HERE/'detail_review.json' if FROZEN else OUT/'study_index.json')
before=old['run']
goal=index['candidate_sha256']
if FROZEN:
    current=index['run']
    base=HERE/'evidence/detail'
    model=HERE/'f5f_2seat.glb'
else:
    current=read(OUT/'study_run.json')
    base=OUT
    assert read(OUT/'study_import.json')['sha256']==goal
    model=OUT/'study.glb'
assert sha256(model.read_bytes()).hexdigest()==goal
assert old['candidate_sha256']=='1aa3fa3d5bdf95f72975f1d4c019b908fd9fd7afd7aa4c3c8644b4f713f69f3c'
for field in ('frames','states','exposure','sun','engine','index_lights','materials','front_envelope_rfu_mm'):
    assert before[field]==current[field],field

pages=[]
def plate(group,title,note,heads,rows):
    pages.append((group,title,note,heads,rows))


def pair(group,title,note,rows):
    pairs=[]
    for label,view,rect in rows:
        pairs.append((label,[('prev_'+view,rect),('study_'+view,rect)]))
    plate(group,title,note,['BEFORE    /    REVISION 3','AFTER    /    REVISION 4'],pairs)


def both(name,rect=None):
    return [('study_'+name+str(i),rect) for i in (0,1)]


seats=['PILOT    /    FRONT','INSTRUCTOR    /    REAR']
plate('Overview','F-5F   /   The two stations',
      'Look forward from each seat, then inspect the shoulder harness and fittings. Paired close-ups on the following pages use identical cameras.',
      seats,[('Daylight    /    Radar hood fitted',both('day_hood')),
             ('Seat back and side fittings    /    Inspection light',both('bench_shell',(0,85,1440,805)))])
pair('Seat','Seat actuator and lower link',
     'Follow the clamp around the cylinder, then look under the instructor seat fitting at the end of the link and its two fasteners.',
     [('Pilot    /    Side mounting and hose    /    Inspection light','bench_actuator0',(72,167,1404,833)),
      ('Instructor    /    Lower link and end fitting    /    Inspection light','bench_joint1',(79,202,1299,812))])
pair('Seat','Clamp shoulders and fasteners',
     'The mounting points stay in place. The fastener style and the actuator end cap are estimates where the photographs lack detail.',
     [('Instructor    /    Clamp and trunnion    /    Inspection light','bench_actuator1',(242,207,1170,671)),
      ('Pilot    /    Lower mounting and joint    /    Inspection light','bench_joint0',(385,363,1285,813))])
pair('Pedals','Footwells from above',
     'Look below the NORTHROP pedals on either side of the centre console. The following pages show the supports and cable anchors in detail.',
     [('Pilot    /    Both pedals and floor    /    Inspection light','bench_pairDown0',(0,190,1440,910)),
      ('Instructor    /    Both pedals and floor    /    Inspection light','bench_pairDown1',(0,190,1440,910))])
pair('Pedals','Toe hinge and pedal arms',
     'Study photos 03, 26 and 29 show open space below the tread. We removed the extra bar and kept both pivot axes in place.',
     [('Pilot    /    Left pedal    /    Inspection light','bench_portDown0',(47,190,1391,862)),
      ('Instructor    /    Right pedal    /    Inspection light','bench_starDown1',(47,190,1391,862))])
pair('Pedals','Cable foot and inner guide',
     'The outer foot sits under the cable eye. Across the same well, the bright guide runs beside the black stop and pedal bearing.',
     [('Pilot    /    Left pedal, outer foot and pan fasteners    /    Inspection light','bench_lefttoe0',(0,671,748,1045)),
      ('Instructor    /    Left pedal, inner edge and stop    /    Inspection light','bench_lefttoe1',(736,728,1440,1080))])
pair('Pedals','Opposite side of the footwell',
     'Follow the right pedal cable to its base. Below, compare the guide and the rounded end of the black stop beside it.',
     [('Instructor    /    Right pedal, outer cable anchor    /    Inspection light','bench_toe1',(692,671,1440,1045)),
      ('Pilot    /    Right pedal, inner bearing and stop    /    Inspection light','bench_toe0',(0,728,704,1080))])
plate('Console','Left console and throttle',
      'The brace sits below the stowage box on the inboard wall. The fluted button is on the throttle beside the speed brake.',
      seats,[('Stowage box, fasteners and footwell    /    Inspection light',both('bench_portedge',(0,236,1440,956))),
             ('Right throttle grip    /    Inspection light',both('bench_rocker',(0,48,1440,768)))])
pair('Console','Console edge and footwell brace',
     'The folded rib carries the cable bracket. Both stations keep the same attachment points along the edge of the console.',
     [('Pilot    /    Left wall below the stowage lid    /    Inspection light','bench_portedge0',(676,462,1404,826)),
      ('Instructor    /    Left wall and fasteners    /    Inspection light','bench_portedge1',(675,468,1403,832))])
pair('Throttle','Chaff and flare pushbutton',
     'The fluted button travels 1.8 mm within a fixed sleeve. The lower view also shows the grips on the two adjacent switches.',
     [('Pilot    /    Button and sleeve    /    Inspection light','bench_rocker0',(452,315,964,571)),
      ('Instructor    /    Button, speed brake and flap switches    /    Inspection light','bench_rocker1',(464,116,1432,600))])
pair('Hardware','Right console fasteners',
     'The F-2 drawing shows four main catches on each plate, five small screws on the instructor lighting panel and a row along the map case hinge.',
     [('Instructor    /    Lighting plate    /    Inspection light','bench_deck1',None),
      ('Instructor    /    Map case and hinge    /    Inspection light','bench_starboard1',(0,160,1440,880))])
plate('Night','Both stations under power',
      'These views use the same lighting settings in both stations. The eye positions simulate a 64 mm separation. Headset testing remains open.',
      seats,[('Forward view    /    Simulated left eye',both('night_eyeL')),
             ('Console illumination    /    Right side',both('night_deck',(0,152,1440,872)))])

paths={}
for _,_,_,_,rows in pages:
    for _,views in rows:
        for key,_ in views:
            if key in paths:
                continue
            prior=key.startswith('prev_')
            frame=key.replace('prev_','study_')
            if 'Down' in key:
                frame=frame.replace('study_',('foot3_' if prior else 'foot4_'))
                path=base/(frame+'.png')
                if FROZEN:
                    h=index['oblique']['frames'][frame]
                else:
                    series=frame[:5]
                    assert read(OUT/(series+'_import.json'))['sha256']==(old['candidate_sha256'] if prior else goal)
                    h=sha256(path.read_bytes()).hexdigest()
                foot=index['oblique']['runs'] if FROZEN else {s:read(OUT/(s+'_run.json')) for s in ('foot3','foot4')}
                assert foot['foot3']['frames'][frame.replace('foot4','foot3')]==foot['foot4']['frames'][frame.replace('foot3','foot4')]
                assert foot['foot3']['states']==foot['foot4']['states']
            else:
                path=((HERE/'evidence/sections') if prior else base)/(frame+'.png')
                h=(old if prior else index)['frames'][frame]
            assert sha256(path.read_bytes()).hexdigest()==h,key
            paths[key]=path

W,H=1184,821
ink='#edf3f6'
quiet='#b0c2cc'
aqua='#83dfc5'
gold='#e3c59d'
def render(blind):
    name='blind4.pdf' if blind else 'F-5F-Pass-3-Revision-4.pdf'
    path=TEMP/name
    c=Canvas(str(path),pagesize=(W,H),invariant=True,pageCompression=1)
    c.setTitle('F-5F  |  Pass 3  |  Revision 4')
    c.setAuthor('OpenCombatSim')
    def txt(x,y,s,pt=15,col=ink,heavy=False,limit=None):
        if blind:
            return
        font='Helvetica-Bold' if heavy else 'Helvetica'
        width=c.stringWidth(s,font,pt)
        if limit and width>limit:
            pt*=limit/width
            assert pt>12.9,s
        c.setFillColor(HexColor(col))
        c.setFont(font,pt)
        c.drawString(x,H-y,s)
    def box(x,y,w,h,color):
        c.setFillColor(HexColor(color))
        c.rect(x,H-y-h,w,h,stroke=0,fill=1)
    def photo(key,crop,x,y,w,h):
        with Image.open(paths[key]) as im:
            if crop:
                assert 0<=crop[0]<crop[2]<=im.width and 0<=crop[1]<crop[3]<=im.height
                im=im.crop(crop)
            if 'bench_deck' in key and not crop:
                # Retain both long rails, including the outboard corners.
                width=h*im.width/im.height
                box(x,y,w,h,'#0d161e')
                x+=(w-width)/2
                w=width
            scale=max(w/im.width,h/im.height)
            iw,ih=round(w/scale),round(h/scale)
            left=(im.width-iw)//2
            top=(im.height-ih)//2
            im=im.crop((left,top,left+iw,top+ih))
            im.thumbnail((int(2.1*w),int(2.1*h)),Image.Resampling.LANCZOS)
            stream=io.BytesIO()
            im.convert('RGB').save(stream,'JPEG',quality=94,optimize=True,subsampling=0)
            stream.seek(0)
            c.drawImage(ImageReader(stream),x,H-y-h,w,h)
    for page,(group,title,note,heads,rows) in enumerate(pages,1):
        dest='p'+str(page)
        c.bookmarkPage(dest)
        c.addOutlineEntry(title if not blind else str(page),dest)
        box(0,0,W,H,'#111b24')
        box(32,20,4,16,aqua)
        txt(45,33,'OCS    /    F-5F     +     PASS 3     /     REVISION 4',14,aqua,True)
        if not blind:
            x=455
            for section in dict.fromkeys(g for g,*_ in pages):
                go=next(i for i,p in enumerate(pages,1) if p[0]==section)
                txt(x,33,section,14,ink if group==section else quiet,group==section)
                dx=c.stringWidth(section,'Helvetica-Bold',14)
                c.linkRect('', 'p'+str(go),(x-5,H-43,x+dx+5,H-12),relative=0,thickness=0)
                if group==section:
                    box(x,40,dx,2,aqua)
                x+=dx+26
            assert x<1185,x
        txt(32,78,title,29,ink,True,1120)
        txt(32,104,note,15.4,quiet,limit=1120)
        for j,s in enumerate(heads):
            if len(heads)==3:
                txt(32+j*379,138,s,14,aqua,True)
                continue
            if group=='Sightlines':
                continue
            txt(32+j*568,138,s,14,gold if s.startswith('BEFORE') else aqua,True)
        step=312 if len(rows)==2 else 208
        for i,(label,views) in enumerate(rows):
            y=148+step*i
            txt(32,y+16,label,15,ink,True,1120)
            for j,(key,rect) in enumerate(views):
                pitch,width=(379,362) if len(views)==3 else (568,552)
                photo(key,rect,32+j*pitch,y+25,width,step-38)
        box(32,776,1120,1,'#354755')
        txt(32,802,'UE 5.9 EDITOR    /    '+goal[:8].upper()+'    /    SIMULATED VIEWS    /    PHYSICAL HEADSET TEST PENDING',13,quiet,True)
        if not blind:
            for j,go in enumerate((page-1,page+1)):
                if 1<=go<=len(pages):
                    x=936+167*j
                    txt(x,802,['PREV','NEXT'][j],13,aqua,True)
                    c.linkRect('','p'+str(go),(x-6,10,x+47,39),relative=0,thickness=0)
        txt(1016,802,f'{page:02d}    /    {len(pages)}',14,ink,True)
        c.showPage()
    c.save()
    pdf=PdfReader(str(path))
    assert len(pdf.pages)==len(pages)
    for page,(_,title,_,_,rows) in zip(pdf.pages,pages):
        copy=page.extract_text()
        assert (not copy.strip()) if blind else (title in copy)
        assert len(page['/Resources']['/XObject'])==sum(len(views) for _,views in rows)
        if not blind:
            for annotation in page['/Annots']:
                assert annotation.get_object()['/Dest'][0].get_object()['/Type']=='/Page'
    print(name,len(pages),'pages',len(paths),'sources',path.stat().st_size,sha256(path.read_bytes()).hexdigest())

if __name__=='__main__':
    render(False)
    if '--blind' in sys.argv:
        render(True)
    (TEMP/'views4.json').write_text(json.dumps({k:sha256(v.read_bytes()).hexdigest() for k,v in paths.items()},indent=2))
