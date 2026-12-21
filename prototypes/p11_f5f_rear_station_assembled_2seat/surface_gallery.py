"""Build the local, generated-only comparison index after the paired audits.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

from PIL import Image


HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'
ROOT=OUT/'p5bench'
WEB=ROOT/'surfaces'
UE=ROOT/'ue'


def read(folder,name):
    return json.loads((folder/(name+'.json')).read_bytes())


def picture(folder,key,digest=None):
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',key)
    source=folder/(key+'.png')
    assert source.resolve().is_relative_to(OUT.resolve())
    if digest:
        assert sha256(source.read_bytes()).hexdigest()==digest,source
    with Image.open(source) as image:
        assert image.size==(1200,800)
    return '../'+source.relative_to(OUT).as_posix()


def proofs(history):
    summary,driver,pupils=[read(WEB,key) for key in ('summary','driver','pupils')]
    imported=read(UE,'physical')
    model=sha256((HERE/'f5f_2seat.glb').read_bytes()).hexdigest()
    assert model==driver['model']==pupils['model']==imported['sha256']
    assert set(imported['views'])==set(driver['views'])
    assert imported['input_sha256']==sha256((WEB/'driver.json').read_bytes()).hexdigest()
    assert set(pupils['views']).isdisjoint(summary['views'])
    assert set(pupils['views'])|set(summary['views'])==set(driver['views'])
    topics={}
    match=read(WEB,'paired')
    angular=read(WEB,'pupil_check')
    def pair(key):
        job=driver['views'][key]
        name=key
        if key in summary['views']:
            source=summary['views'][key]
            digest=source['sha256']
            camera=match['cameras'][key]
            info=f'{job["light"]} · {job["demo"]} · {camera["vertical_deg"]:.1f}° vertical · {camera["near_mm"]:.1f} mm near'
            if job['dc']:
                info+=' · AC unavailable'
        else:
            source=pupils['views'][key]
            digest=source['sha256']['color']
            x,y,z=source['eye']
            offset=','.join(str(round(v*1000)) for v in [x,y-.130*source['seat'],z-1.43*source['seat']])
            name=('Instructor' if source['seat'] else 'Pilot')+(' · port' if source['side']<0 else ' · starboard')
            info=f'{key} · pupil offset ({offset}) mm · hood {source["hood"]*38:g}°'
        return [name,picture(WEB,key,digest),picture(UE,key,imported['views'][key]['sha256']),info]
    topics['Flight deck']=[]
    for seat in ('pilot','wso'):
        for end in ('','glint','cloud','dusk','night','dark','reticle','flt_instr','eng_instr','console','flood',
                    'dc','dc_dark','test','dim','both','inhibit'):
            topics['Flight deck'].append(pair(seat+('_'+end if end else '')))
    topics['Mirror colour']=[pair(key) for key in sorted(pupils['views'])]
    for key in sorted(summary['views']):
        row=pair(key)
        if row in topics['Flight deck']:
            continue
        group='Hardware and surfaces'
        for pattern,heading in [
            ('^(balance|wall|inner)_[lr]_', 'Inter-seat lighting'),
            ('^(rear_pushlights|aft_pushlights|down_lights)', 'Gear indicator tests'),
            ('^(aft_)?wheel', 'Gear warning wheel'),
            ('_round_', 'Round indicator lenses'),
            ('^read_', '20 px per degree'),('_pool_|_lens_|_wall_|_brow_', 'Local lights'),
            ('^camera_(head|top|prism|forward|assembly)', 'KB-26A'),
            ('matrix|caution|fuel|gyro|hook|wheel|lights|indexer|_aoa','Signals'),
            ('mag_|compass|standby|flight','Instruments'),
            ('knees|footwell|pedal|_ramp|power','Footwells and throttles'),
            ('liner|lightplate|aux|_lid','Sidewalls and consoles'),
            ('_move_|mirror','Moving eyes')]:
            if re.search(pattern,key):
                group=heading
                break
        topics.setdefault(group,[]).append(row)
    labels={k:['WebGL2 · hardware','UE 5.9 · Interchange'] for k in topics}
    assert sum(map(len,topics.values()))==len(driver['views'])
    channels=imported['channels']
    labels['Base colour']=['UE 5.9 · imported','UE 5.9 · transient preview']
    topics['Base colour']=[[key,*[picture(UE,f'{phase}_base_{key}',channels[phase]['base'][key])
                            for phase in ('stock','physical')],'Unlit material output']
                            for key in sorted(channels['stock']['base'])]
    labels['Mirror diagnostics']=['First opaque return','Acrylic · incident red, reflected green']
    topics['Mirror diagnostics']=[]
    for key,source in sorted(pupils['views'].items()):
        item=angular['views'][key]
        details=f'{item["samples"]:,} interior rays · {item["part_error_pct"]:.3f}% differ in identity'
        topics['Mirror diagnostics'].append([key,*[picture(WEB,key+k,source['sha256'][k])
                                             for k in ('_parts','_glass')],details])
    if history:
        ref=OUT/'archive'/'c7d69e7'
        assert sha256((ref/'f5f_2seat.glb').read_bytes()).hexdigest()==(
            '0f4caf65300b0ce5a7ad406edbe60f16aa51d174f3caec81e0bb48a515c8eb70')
        report=read(HERE,'ue5_import_report')
        assert report['sha256']==model
        diffuse=report['hatch_study']['diffuse']
        labels['Rear hood in overcast']=['WebGL2 · hardware','UE 5.9 · Interchange']
        rows=topics['Rear hood in overcast']=[]
        for name,item in diffuse['captures'].items():
            poses=f"Front {item['front_deg']}° · Rear {item['rear_deg']}°"
            rows.append([name,picture(ROOT/'hatch',name,item['web_sha256']),
                         picture(ROOT/'hatch_ue',name,item['ue_sha256']),poses])
        # An earlier CPU run may accompany the same model. Keep those
        # exact frames separate from the hardware run used in the packet.
        earlier=ROOT/'before_alpha'/'_renders'
        saved=ROOT/'camera_inventory_h.json'
        cpu=read(ROOT,saved.stem) if saved.is_file() else {}
        has_cpu=cpu.get('model')==model and earlier.is_dir()
        adapter=OUT/'cameras_hardware.json'
        accelerated=read(OUT,adapter.stem) if adapter.is_file() else {}
        matches=accelerated.get('model')==model and accelerated.get('packet')==summary['packet']
        if matches:
            digests=dict(accelerated['frames'])
            assert all(digests[k]==r['web']['png_sha256'] for k,r in report['captures'].items())
        if matches and has_cpu:
            labels['Browser adapters']=['Pass 5 · SwiftShader · earlier preview','Pass 5 · hardware']
            topics['Browser adapters']=[[key,picture(earlier,'web_'+key,item['sha256']),
                                        picture(OUT,'web_'+key,digests[key]),'Same GLB and view']
                                       for key,item in cpu['software'].items()]
        for prefix,renderer in [('web_','Browser'),('ue_','Unreal')]:
            category=renderer+' history'
            source=OUT
            if prefix=='web_':
                if matches and has_cpu:
                    source=earlier
                kind='hardware' if matches and source==OUT else 'SwiftShader'
                labels[category]=['Pass 4 · SwiftShader','Pass 5 · '+kind]
            else:
                labels[category]=['Pass 4 · UE 5.9','Pass 5 · UE 5.9']
            topics[category]=[]
            for key in ('pilot wso hero pilot_flight rear_flight fore_standby aft_standby mag_card camera_head '
                        'camera_forward mirror rear_mirror pilot_aux rear_light power_cheek fore_knees aft_knees '
                        'pilot_hook rear_hook down_lights aft_pushlights wheel aft_wheel seat_load b8_trigger '
                        'groove fore_liner_l aft_liner_r').split():
                topics[category].append([key,picture(ref,prefix+key),picture(source,prefix+key),
                                    'Original cameras, native renderer output of each revision'])
    return dict(model=model,labels=labels,groups=topics,poses=len(driver['views']),renderer=summary['renderer'])


STYLE="""
*{box-sizing:border-box}
body{margin:auto;max-width:2450px;background:#0c1315;color:#eef5f4;font:15px/1.4 system-ui,sans-serif;padding:1.4rem}
header,section,nav{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center}
header,section{justify-content:space-between}
h1{font-size:1.45rem;margin:0}
h2{font-size:1.1rem;margin:0;overflow-wrap:anywhere}
p,small,footer{color:#b7c5c6}
nav{margin:1rem auto}
button,input{font:inherit;background:#172528;border:1px solid #385154;color:#dce6e6;padding:.35rem .6rem;border-radius:4px}
button,a{cursor:pointer}
button[aria-pressed=true]{color:#89f5ca;border-color:#4cb7a0;background:#123b33}
:focus-visible{outline:2px solid #f2bc6c}
main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;margin-top:1rem}
figure{margin:0}
figcaption,output{color:#87ecca}
img{margin:.3rem 0;width:100%;aspect-ratio:3/2;display:block;object-fit:contain}
b{color:#f8c078}
@media(max-width:900px){main{grid-template-columns:1fr}}
"""


SCRIPT="""
const data=JSON.parse(document.querySelector('template').content.textContent);
const nav=document.querySelector('nav'),search=document.querySelector('input');
let group,index=0,rows;
const buttons={};
function show(i){
  if(!rows.length){
    document.querySelector('main').hidden=true;
    document.querySelector('h2').textContent='No matching frames';
    document.querySelector('output').textContent='';
    document.querySelector('p').textContent='';
    document.querySelectorAll('figure').forEach(f=>f.hidden=true);
    return;
  }
  index=(i+rows.length)%rows.length;
  const [name,a,b,note]=rows[index];
  document.querySelector('main').hidden=false;
  document.querySelector('h2').textContent=name;
  document.querySelector('output').textContent=(index+1)+' / '+rows.length;
  document.querySelector('p').textContent=note;
  document.querySelectorAll('figure').forEach((f,j)=>{
    f.hidden=false;
    const title=data.labels[group][j];
    f.querySelector('figcaption').textContent=title;
    f.querySelector('a').href=f.querySelector('img').src=j?b:a;
    f.querySelector('img').alt=name+' · '+title;
  });
}
function reset(){
  rows=data.groups[group].filter(row=>[row[0],row[3]].join(' ').toLowerCase().includes(search.value.toLowerCase()));
  show(0);
}
for(const name of Object.keys(data.groups)){
  const key=buttons[name]=document.createElement('button');
  key.textContent=name;
  key.onclick=()=>{
    group=name;
    for(const [k,b] of Object.entries(buttons))b.setAttribute('aria-pressed',k===name);
    search.value='';reset();
  };
  nav.append(key);
}
search.oninput=reset;
function start(){
  const [section,shot]=location.hash.slice(1).split('/');
  const names=Object.keys(buttons);
  const initial=names.find(k=>k.toLowerCase().replace(/[^a-z0-9]+/g,'-')===section);
  buttons[initial||'Flight deck'].click();
  const n=rows.findIndex(r=>r[0]===shot);
  if(n>=0)show(n);
}
start();
window.addEventListener('hashchange',start);
document.querySelector('#prev').onclick=()=>show(index-1);
document.querySelector('#next').onclick=()=>show(index+1);
window.onkeydown=e=>{
  if(e.target===search||e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show(index+(e.key==='ArrowLeft'?-1:1))}
};
"""


def build(dest,data):
    notice=__doc__.splitlines()[1]
    def policy(text):
        return "'sha256-"+b64encode(sha256(text.encode()).digest()).decode()+"'"
    figure='<figure><figcaption></figcaption><a target="_blank" rel="noopener"><img alt=""></a></figure>'
    script='/*\n'+notice+'\n*/\n'+SCRIPT
    payload=json.dumps(data,separators=(',',':'),ensure_ascii=False)
    assert '<' not in payload and '&' not in payload
    page=f"""<!doctype html>
<!--
{notice}
-->
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; script-src {policy(script)}; style-src {policy(STYLE)}; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>P-11 · Paired cockpit views</title><style>{STYLE}</style></head><body>
<header><h1>F-5F · Pilot and instructor</h1><small>{data['poses']} matched views · GLB {data['model'][:12]}</small></header>
<nav aria-label="View groups"></nav>
<section><input type="search" aria-label="Find a frame in this group" placeholder="Filter this group">
<button id="prev">← Previous</button><output></output><button id="next">Next →</button></section>
<main>{figure}{figure}</main>
<h2></h2><p></p>
<footer><b>Local comparison</b> · Open either image at its native 1,200 × 800 size. Use arrow keys to step.
The diagnostic returns measure geometry. Judge appearance in the colour views.
<br>{data['renderer']}</footer>
<template>{payload}</template><script>{script}</script></body></html>"""
    dest.write_bytes(page.encode('utf8'))
    print(dest,dest.stat().st_size,'bytes',len(data['groups']),'groups')


if __name__=='__main__':
    import sys
    build(ROOT/'gallery.html',proofs('--history' in sys.argv))
