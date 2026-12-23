# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local, second-stage comparison sheets only. The model build does not import this module."""
from paths10 import *
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
import shutil

LIB=HERE.parents[2]/'reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views'
STUDY=OUT/'study'
def ref(stem):return next(LIB.glob(stem+'_*'))
def stamp(canvas,xy,label,sz=21,light='#e7ecf0',bold=False):
    font=ImageFont.truetype('C:/Windows/Fonts/'+('segoeuib' if bold else 'segoeui')+'.ttf',sz)
    ImageDraw.Draw(canvas).text(xy,label,font=font,fill=light)
def read(p):return Image.open(p).convert('RGB')
def plate(title,rows,out):
    w,h=928,522
    canvas=Image.new('RGB',(w*2+90,len(rows)*(h+74)+102),'#10171d')
    stamp(canvas,(30,22),title,33,bold=True)
    stamp(canvas,(w*2-255,36),'01549     /     UE 5.9     /     EDITOR',17,'#9bb8cc')
    for i,row in enumerate(rows):
        for j,(text,im) in enumerate(row):
            x,y=30+(30+w)*j,89+i*(h+74)
            stamp(canvas,(x,y-1),text,22,'#a7cfde' if j==0 else '#f6f5eb')
            tile=ImageOps.contain(im,(w,h),Image.Resampling.LANCZOS)
            canvas.paste(tile,(x+(w-tile.width)//2,y+40+(h-tile.height)//2))
    canvas.save(out,quality=96,subsampling=0)
def fit(old,new,photo,src,dst,tests,box,zoom,title,path):
    # Least-squares similarity fit with no anisotropic correction. The test
    # points do not participate in the fit. Origin is the upper left.
    a=np.array(src)@[1,1j]
    b=np.array(dst)@[1,1j]
    m,k=np.linalg.lstsq(np.array([a,np.ones_like(a)]).T,b,rcond=None)[0]
    error=a*m+k-b
    result=dict(landmarks=src,observations=dst,scale=float(abs(m)),roll_deg=float(np.angle(m,deg=True)),
       origin=[k.real,k.imag],fit_error_px=[[p.real,p.imag] for p in error],held_out={})
    for key,(pos,meas) in tests.items():
        q=m*complex(*pos)+k
        result['held_out'][key]=dict(model=pos,reference=meas,projected=[q.real,q.imag],
                residual=[q.real-meas[0],q.imag-meas[1]])
    def aligned(im,area,scale=1.):
        l,t,r,b=area
        z=(l+1j*t-k)/m
        u=1/(scale*m)
        return im.transform((int((r-l)*scale),int((b-t)*scale)),Image.Transform.AFFINE,
             (u.real,-u.imag,z.real,u.imag,u.real,z.imag),Image.Resampling.BICUBIC,fillcolor='#182028')
    bounds=(0,0,*photo.size)
    plate(title,[
          [('Photograph    /    native frame',photo),('v10    /    fixed landmarks',aligned(new,bounds))],
          [('Photograph    /    inspection area',photo.crop(box)),('v10    /    same projection',aligned(new,box,zoom))],
          [('v9    /    same projection',aligned(old,box,zoom)),('v10    /    same projection',aligned(new,box,zoom))]],path)
    return result

def generate(base,ue,before,b_extra):
    base.mkdir(exist_ok=False,parents=True)
    old=load(before/'run.json')
    extra=load(b_extra/'run.json')
    assert old['sha256']==extra['sha256']==EXPECTED[0]
    def pair(k):
        home=before if (before/(k+'.png')).exists() else b_extra
        return read(home/(k+'.png')),read(ue/(k+'.png'))
    if (ue/'run.json').exists():
        views=load(ue/'run.json')['frames']
        for key,frame in {**old['frames'],**extra['frames']}.items():
            for field in ('pitch','yaw','eye_rfu_mm','light','rig','hfov','t','size','air','direction','ramp_fill'):
                assert frame.get(field)==views[key].get(field),(key,field)
    data={}
    data['08']=fit(*pair('profile_starboard_open'),read(ref('08')),
           [[160,584],[1690,640],[1398,756],[320,300],[1296,545]],
           [[54,284],[697,290],[574,344],[119,159],[529,253]],
           {'crown':((1191,583),(481,273)),'foot':((1182,646),(481,299)),
            'light':((1096,605),(437,286)),'cuff':((1136,623),(455,291)),
            'chute':((206,545),(74,265))},
            (335,213,603,349),3.,'01    /    49 at Alconbury     ·     Starboard',base/'01-side.jpg')
    data['13']=fit(*pair('photo13_A57'),read(ref('13')),
           [[381,522],[842,445],[1118,447],[1345,446]],
           [[17,702],[647,476],[1153,448],[1458,415]],
           {'crown':((1352,556),(1527,636)),'foot':((1373,714),(1550,890)),
            'rim':((1499,646),(1777,748)),'cuff':((1517,651),(1833,821)),
            'sill':((1344,445),(1502,455))},
           (1120,274,2100,995),1.,'02    /    5272     ·     Port oblique, 57 degrees',base/'02-oblique.jpg')
    dump(base/'landmarks.json',data)
    def crop(key,box=None):
        tile=read(ue/(key+'.png'))
        return tile.crop(box) if box else tile
    # Projection and variant differences intentionally remain visible.
    drawing=read(ref('owner_02'))
    plate('03    /    Section and plan',[
        [('03    /    NASA, centreline tank',read(ref('03')).crop((219,1120,865,1395))),
         ('52 m    /    bare stations',crop('ramp_front'))],
        [('Owner 02    /    frontal arrangement',drawing.crop((0,990,1210,1400))),
         ('UE    /    nose and shoulders',crop('ramp_front',(621,328,1300,810)))],
        [('Owner 01    /    station drawing',read(ref('owner_01')).crop((0,223,944,818))),
         ('UE    /    plan',crop('at_plan'))]],base/'03-section.jpg')
    plate('04    /    Tail and engine access',[
        [('08    /    49, starboard',read(ref('08')).crop((49,154,298,312))),('UE    /    right',crop('serial_R'))],
        [('Owner 02    /    single seat',drawing.crop((24,0,714,444))),('UE    /    left',crop('serial_L'))],
        [('08    /    bank and insignia',read(ref('08')).crop((211,238,313,304))),('UE    /    bank and insignia',crop('aft_R',(998,120,1920,840)))]],base/'04-tail.jpg')
    plate('05    /    Wing, brake and ground service',[
        [('Owner 01    /    root and spine',read(ref('owner_01')).crop((315,324,785,721))),('UE    /    upper root',crop('top_L'))],
        [('12    /    inboard gear',read(ref('12'))),('UE    /    underside',crop('at_brakes'))],
        [('UE    /    brake, outside',crop('leaf_L2')),('UE    /    brake, inside',crop('back_R2'))]],base/'05-underside.jpg')
    plate('06    /    Forward service and access',[
        [('11    /    gun and upper deck',read(ref('11'))),('UE    /    gun and upper deck',crop('gun_L'))],
        [('13    /    equipment and catches',read(ref('13')).crop((110,445,1517,922))),('UE    /    left sill',crop('ramp_eye_90_up'))],
        [('UE    /    left wall',crop('sidewall_L')),('UE    /    right wall',crop('sidewall_R'))]],base/'06-nose.jpg')
    groups=[
       ('07-entry','Intake and light','profile_starboard_open photo13_A57 study13_L blade_R'),
       ('08-aft','Tail','serial_R fin_L_noon sidecase case_2'),
       ('09-mechanics','Brakes and doors','leaf_L2 back_R2 aux_L2 starter_2'),
       ('10-root','Root','top_L top_R bottom_L bottom_R'),
       ('11-skin','Wing and lower skin','wing_step_3 rail_R gearclose keel'),
       ('12-colour','Rake and fill','sky_tarmac_5 glint_5 shine_2 sky_top_8'),
       ('13-access','Service','dorsal_L aft_R gun_L hot_L'),
       ('14-cabin','Cockpit','padtop sidewall_L sidewall_R near_open'),
       ('15-light','Lens','lens_L lens_R lamp_live_R lamp_live_L'),
       ('16-wide','Daylight','ramp_L ramp_R at_plan ramp_front')]
    for n,title,names in groups:
        rows=[]
        for k in names.split():
            a,b=pair(k)
            rows.append([('v9     /     '+k,a),('v10     /     '+k,b)])
        plate(n[:2]+'    /    '+title,rows,base/(n+'.jpg'))
    dump(base/'originals.json',{str(f.relative_to(HERE.parents[2])):digest(f) for f in LIB.iterdir() if f.is_file()})
    return data
