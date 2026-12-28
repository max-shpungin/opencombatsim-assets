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
index=json.loads(((HERE/'sections.json') if FROZEN else (OUT/'study_index.json')).read_bytes())
old=json.loads((HERE/'pass3.json').read_bytes())
prior=old['candidate_sha256']
goal=index['candidate_sha256']
if FROZEN:
    assert sha256((HERE/'f5f_2seat.glb').read_bytes()).hexdigest()==goal
    current,before=index['run'],index['comparison']
    base=HERE/'evidence/sections'
else:
    base=OUT
    def report(label):
        return json.loads((base/(label+'.json')).read_bytes())
    current,before=report('study_run'),report('match_run')
    assert report('study_import')['sha256']==goal and report('match_import')['sha256']==prior
    assert sha256((OUT/'study.glb').read_bytes()).hexdigest()==goal

for source in [old,before]:
    for k in ('engine','index_lights','materials','exposure','sun','front_envelope_rfu_mm'):
        assert source[k]==current[k],k
for k in before['states']:
    assert before['states'][k]==current['states'][k]

# Coordinates refer to the native image, measured from its top-left corner.
# Context plates precede detail pairs. The same crop is used on both sides.
pages=[]
def plate(group,title,note,heads,rows):
    pages.append((group,title,note,heads,rows))

def pair(group,title,note,rows):
    pairs=[]
    for label,view,rect in rows:
        now='study_'+view
        ref=next(n for n in ['match_'+view,'p3_'+view,'p3_feet_'+view]
                 if n in before['frames'] or n in old['frames'])
        src=before if ref.startswith('match_') else old
        row=current['frames'][now]
        assert src['frames'][ref]==row and src['states'][row['state']]==current['states'][row['state']],ref
        pairs.append((label,[(ref,rect),(now,rect)]))
    plate(group,title,note,['BEFORE    /    REJECTED REVISION 2','AFTER    /    REVISION 3'],pairs)

def both(name,rect=None):
    return [('study_'+name+str(i),rect) for i in (0,1)]

seats=['PILOT    /    FRONT','INSTRUCTOR    /    REAR']
plate('Overview','F-5F   /   Both stations at the design eye',
      'The front seat is occupied in the instructor view. The fields and runway are a fixed Unreal lighting and sightline test scene.',
      seats,[('Daylight    /    Radar hood fitted',both('day_hood')),
             ('Powered night    /    Simulated left eye, 32 mm left of center',both('night_eyeL'))])
pair('Forward','Sight housing and rear glare shield',
     'The pilot camera sits above the sight controls. In the rear, follow the padded edge over MASTER CAUTION and both fire warnings.',
     [('Pilot    /    Camera casting and the joint with the glare shield    /    Inspection light','bench_cheek0',(0,38,1296,686)),
      ('Instructor    /    Glare shield, warning lamps and panel backing    /    Daylight','day_high1',(0,53,1440,773))])
plate('Seats','Seat fit and restraints',
      'The upper shot locates the side fittings, hose and shoulder belts. The lower shot follows both straps down to the lap buckle.',
      seats,[('Back frame and shoulder belts    /    Inspection light',both('bench_seat',(0,148,1440,868))),
             ('Lumbar cushion, lap belt and seat pan    /    Inspection light',both('bench_cushion',(0,200,1440,920)))])
pair('Seats','Actuator mounts on both seats',
     'Follow the clamps around the barrel, then check the end opening and the bracket below it from the opposite angle.',
     [('Pilot    /    Outboard face and clamps    /    Inspection light','bench_actuator0',(28,181,1420,877)),
      ('Instructor    /    Underside, end fitting and lower attachment    /    Inspection light','bench_joint1',(0,180,1400,880))])
pair('Seats','Headrest vinyl and cushion fabric',
     'The headrest creases follow the perimeter. The pale lumbar cushion meets the straps above the lap belt.',
     [('Instructor    /    Lower headrest and stitched edge    /    Inspection light','bench_head1',(346,465,1406,995)),
      ('Pilot    /    Lumbar cloth, hems and shoulder belts    /    Inspection light','bench_cushion0',(95,120,1355,750))])
plate('Floor','Pedals and heel plates in place',
      'The roller sits above the heel plate. The lower row shows two of the four wear paths. The other two appear on the next page.',
      seats,[('Left pedal    /    Roller and lower attachment    /    Inspection light',both('bench_lefttoe',(0,330,1440,1050))),
             ('Pilot left heel and instructor right heel    /    Side rails and lower wall    /    Inspection light',[(name,(0,152,1440,872)) for name in ('study_bench_heel0','study_bench_foot1')])])
pair('Floor','Wear at the heel contact points',
     'Each foot has a separate wear pattern. Look for the broader polished patch and the smaller breaks in the paint within it.',
     [('Pilot    /    Right heel    /    Inspection light','bench_foot0',(98,164,1338,784)),
      ('Instructor    /    Left heel    /    Inspection light','bench_heel1',(62,202,1302,822))])
plate('Consoles','Left and right console layout',
      'The top row looks across the throttle toward the stowage lid. The lower row follows the panel edge beside the lighting knobs.',
      seats,[('Left console    /    Throttle and stowage lid    /    Inspection light',both('bench_portedge',(0,143,1440,863))),
             ('Right console    /    Lighting controls and fasteners    /    Inspection light',both('bench_deck',(0,135,1440,855)))])
pair('Consoles','Throttle shell and panel fasteners',
     'The shell seam crosses the top of the grip. At the edge of the console the metal now supports the full screw surround.',
     [('Pilot    /    Left console, grip casting    /    Inspection light','bench_rocker0',(323,0,1403,540)),
      ('Instructor    /    Right console, edge of the cover    /    Inspection light','bench_sill1',(487,511,1171,853))])
plate('Indicators','AUX INTAKE DOORS in operation',
      'The pilot has a vertical plate. The instructor has a horizontal plate. Each row follows one shutter from closed through transit to open.',
      ['CLOSED','IN TRANSIT','OPEN'],[(label+'    /    Daylight',[('study_'+name+'_aux'+str(i),None)
             for name in ['day','stripe','open']]) for i,label in enumerate(seats)])
plate('Sightlines','The radar hood and the camera are separate',
      'The hood shades the radar and covers part of its grid. The raised monitor cameras below are editor trials. The hardware and labels stay fixed.',
      ['HOOD OFF    /    PILOT','HOOD ON    /    PILOT'],
      [('Pilot design eye    /    Hood off at left, hood fitted at right',[('study_day_'+v+'0',(681,642,1293,948)) for v in ('eye','hood')]),
       ('Monitor trials, hood off    /    Pilot +18 mm at left, instructor +50 mm at right',both('day_monitor'))])
plate('Sightlines','What a head turn reveals',
      'The lever and rocker hide lettering straight ahead. These right-eye views simulate 64 mm eye spacing. Headset fit and comfort remain untested.',
      ['JETTISON    /    PILOT','TEMPERATURE    /    PILOT'],
      [('Daylight    /    Left image from the design eye at ALL PYLONS. Right image from a lower position looking at MAN COLD and MAN HOT.',
        [('study_day_jetLookR0',(342,347,976,664)),('study_day_tempLookR0',(318,329,906,623))]),
       ('MIC under the rocker    /    Viewpoint 105 mm right, 60 mm forward and 110 mm lower    /    Pilot at left, instructor at right',
        [('study_day_micLookR'+str(i),(283,396,981,745)) for i in (0,1)])])

paths={}
for _,_,_,_,rows in pages:
    for _,views in rows:
        for key,_ in views:
            if key in paths:
                continue
            if key.startswith('p3_'):
                path=HERE/'evidence/p3'/(key+'.png')
                h=old['ue_captures'][path.relative_to(HERE).as_posix()]
            else:
                path=base/(key+'.png')
                if key.startswith('match_'):
                    h=index['comparison_sha256'][key] if FROZEN else sha256(path.read_bytes()).hexdigest()
                else:
                    h=index['frames'][key]
            assert sha256(path.read_bytes()).hexdigest()==h,key
            paths[key]=path

W,H=1184,821
ink='#edf3f6'
quiet='#b0c2cc'
aqua='#83dfc5'
gold='#e3c59d'
def render(blind):
    name='blind.pdf' if blind else 'F-5F-Pass-3-Revision-3.pdf'
    path=TEMP/name
    c=Canvas(str(path),pagesize=(W,H),invariant=True,pageCompression=1)
    c.setTitle('F-5F  |  Pass 3  |  Revision 3')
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
            scale=max(w/im.width,h/im.height)
            iw,ih=round(w/scale),round(h/scale)
            left=(im.width-iw)//2
            top=(im.height-ih)//2
            im=im.crop((left,top,left+iw,top+ih))
            im.thumbnail((int(2.1*w),int(2.1*h)),Image.Resampling.LANCZOS)
            stream=io.BytesIO()
            im.convert('RGB').save(stream,'JPEG',quality=91,optimize=True,subsampling=0)
            stream.seek(0)
            c.drawImage(ImageReader(stream),x,H-y-h,w,h)
    for page,(group,title,note,heads,rows) in enumerate(pages,1):
        dest='p'+str(page)
        c.bookmarkPage(dest)
        c.addOutlineEntry(title if not blind else str(page),dest)
        box(0,0,W,H,'#111b24')
        box(32,20,4,16,aqua)
        txt(45,33,'OCS    /    F-5F     +     PASS 3     /     REVISION 3',14,aqua,True)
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
    (TEMP/'views.json').write_text(json.dumps({k:sha256(v.read_bytes()).hexdigest() for k,v in paths.items()},indent=2))
