# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble UE frames into a silent, chapter-indexed review. Keep every source frame."""
from data49 import *
from PIL import Image,ImageDraw,ImageFont
from collections import defaultdict
import subprocess,imageio_ffmpeg,math,re
exe=imageio_ffmpeg.get_ffmpeg_exe()
sys.path.insert(0,str(src))
from sweep49 import motion
HOME=scratch/'screening'
GOLD='#f8bd74'; BLUE='#96deda'; LIGHT='#f1f6fa'; SECOND='#b4c6cc'; MID='#405566'; BG='#101e2b'
def write(path,obj):
    path.write_text(obj,encoding='utf-8',newline='\n')
def label(im,x,y,s,size,c,face='segoeui',anchor='lm'):
    d=ImageDraw.Draw(im)
    f=ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/(face+'.ttf')),size)
    box=d.textbbox((x,y),s,font=f,anchor=anchor)
    assert min(box[:2])>=0 and box[2]<=im.width and box[3]<=im.height,(box,s)
    d.text((x,y),s,font=f,fill=c,anchor=anchor)
    return box
def strip(path,group,label0,s,e,sha,j,n,compare):
    w,h=(2880,102) if compare else (1920,98)
    im=Image.new('RGB',(w,h),BG)
    d=ImageDraw.Draw(im)
    sub={'glints':'Raking light','rotorholds':'Intake   /   fixed 6°','rotorwalks':'Intake   /   moving 0–21°',
         'airshow':'Exterior','rigging':'Mechanisms','lampsweep':'Lamp test','turns':'Ground turn'}[group]
    # The image area remains clear. The strip below it is the only annotation.
    if compare:
        for x,col,tag,name,kind in [(0,GOLD,'v10','Accepted reference','Original images'),(1440,BLUE,'LOD0','1986 IHQ','Decoded BC top mip')]:
            d.rectangle([x,0,x+7,h],fill=col)
            label(im,x+34,29,tag,26,col,'segoeuib')
            label(im,x+34,69,name,24,LIGHT,'segoeui')
            label(im,x+392,27,sub,23,SECOND,'segoeui')
            label(im,x+392,67,label0,29,LIGHT,'segoeuib')
            label(im,x+1400,29,kind,22,SECOND,'segoeui','rm')
            label(im,x+1400,68,f'{j+1:02}  /  {n:02}     {s:05.2f} – {e:05.2f} s',23,col,'consola','rm')
    else:
        d.rectangle([0,0,8,h],fill=BLUE)
        label(im,36,28,'P-12e    /    F-5E   IHQ',22,BLUE,'segoeuib')
        label(im,36,66,'LOD0   ·   '+sha[:12],22,SECOND,'consola')
        label(im,426,27,sub+'    /    '+f'{j+1:02} of {n:02}',22,SECOND,'segoeui')
        label(im,426,65,label0,31,LIGHT,'segoeuib')
        label(im,w-35,28,'UE 5.9    /    Decoded BC top mip'+('    /    Test illumination' if group=='lampsweep' else ''),22,SECOND,'segoeui','rm')
        label(im,w-35,68,('Ground turn' if group=='turns' else 'Exterior clip')+f'    {s:05.2f} – {e:05.2f} s',22,BLUE,'consola','rm')
    im.save(path)
def invoke(cmd):
    r=subprocess.run([exe,'-hide_banner','-nostdin','-y','-loglevel','error']+list(map(str,cmd)),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if r.returncode:raise RuntimeError(r.stderr.decode('utf8','replace'))
def openrun(tag):
    spec=work/tag/'detail'
    return spec,load(spec/'run.json')
def clip(out,group,j,bar,amount,current,original):
    def sequence(folder):
        return ['-framerate','24','-start_number','0','-threads','3','-i',folder/(group+f'_{j:02}_%04d.png')]
    args=['-filter_complex_threads','4']
    # Compose left to right. Keep RGB while laying out, convert to video levels once.
    if original:
        args+=sequence(original)+sequence(current)
        graph='[0:v]scale=1440:810:flags=lanczos,format=gbrp[l];[1:v]scale=1440:810:flags=lanczos,format=gbrp[r];[l][r]hstack=inputs=2:shortest=1,pad=2880:912:0:0[p];[p][2:v]overlay=x=0:y=810:format=rgb:repeatlast=1'
    else:
        args+=sequence(current)
        graph='[0:v]format=gbrp,pad=1920:1178:0:0[p];[p][1:v]overlay=x=0:y=1080:format=rgb:repeatlast=1'
    graph+=',scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[out]'
    invoke(args+['-i',bar,'-filter_complex',graph,'-map','[out]','-an','-frames:v',amount,
                 '-c:v','libx264','-threads','8','-preset','fast','-crf','14','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-pix_fmt','yuv420p',out])
def timecode(n):
    return '%02d:%02d:%02d'%((n//24)//60,(n//24)%60,n%24)
def main(title,dest,items,trial=False):
    sha=load(scratch/'export-check.json')['identities']
    where=HOME/sha['model'][:12]/title
    where.mkdir(exist_ok=True,parents=True)
    dest.mkdir(exist_ok=True,parents=True)
    output=dest/(title+'.mp4')
    assert not output.exists()
    entries=[];wanted=0
    chapterlog=[';FFMETADATA1','title='+title]
    files=['ffconcat version 1.0']
    for item in items:
        group,tag,*ref=item.split(',')
        path,run=openrun(tag)
        assert trial or (run['source']==sha['model'] and run['sha256']==sha['conversion'] and run['assembly']['errors']=={})
        if ref:
            folder,old=openrun(ref[0])
            assert old['sha256']==hashes[0]
        else:folder=None
        stories=list(motion(group))
        for j,(s,e,name,cam) in enumerate(stories):
            n=math.ceil((e-s)*24-1.e-6)
            prefix=group+f'_{j:02}_'
            keys=[prefix+f'{k:04}' for k in range(n)]
            assert all(k in run['frames'] for k in keys)
            assert len([k for k in run['frames'] if k.startswith(prefix)])==n
            if ref:
                for k in keys:
                    a=run['frames'][k];b=old['frames'][k]
                    for field in ('eye_rfu_mm','yaw','pitch','size','hfov','rig','light','direction','t','air','aim_rfu_m'):
                        assert a.get(field)==b.get(field),(field,k,a.get(field),b.get(field))
            bar=where/(prefix+'caption.png')
            strip(bar,group,name,s,e,sha['model'],j,len(stories),bool(ref))
            part=where/(prefix+'cut.mp4')
            clip(part,group,j,bar,n,path,folder)
            files.append("file '"+part.name+"'")
            entries.append(dict(group=group,shot=j,source_runs=item.split(',')[1:],layout='v10 left, LOD0 right' if ref else 'LOD0',
                          frame=wanted,timecode=timecode(wanted),count=n,subject=name,start_seconds=s,end_exclusive=e))
            chapterlog+=['[CHAPTER]','TIMEBASE=1/24','START='+str(wanted),'END='+str(wanted+n),'title='+name]
            wanted+=n
            print(group,j+1,name,n,flush=True)
            if trial:break
    write(where/'all.txt','\n'.join(files)+'\n')
    write(where/'chapters.txt','\n'.join(chapterlog)+'\n')
    invoke(['-f','concat','-safe','0','-i',where/'all.txt','-f','ffmetadata','-i',where/'chapters.txt',
            '-map','0:v','-map_metadata','1','-map_chapters','1','-c:v','copy','-an','-movflags','+faststart',where/'cut.mp4'])
    # Full decode, count and timestamp check before moving the review copy.
    run=subprocess.run([exe,'-hide_banner','-nostdin','-v','info','-xerror','-i',str(where/'cut.mp4'),'-map','0:v:0',
                        '-fps_mode','passthrough','-f','null','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    msg=run.stderr.decode('utf8','replace')
    assert not run.returncode and int(re.findall(r'frame=\s*(\d+)',msg)[-1])==wanted and 'Audio:' not in msg,msg[-900:]
    assert '24 fps' in msg
    import shutil
    shutil.copyfile(where/'cut.mp4',output)
    rec=dict(file=output.name,sha256=digest(output),total_frames=wanted,fps=24,seconds=wanted/24,binding=sha,chapters=entries)
    dump(where/'index.json',rec)
    print('verified',output.name,wanted,rec['sha256'],flush=True)
if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]),sys.argv[3:],sys.argv[1].startswith('trial'))

