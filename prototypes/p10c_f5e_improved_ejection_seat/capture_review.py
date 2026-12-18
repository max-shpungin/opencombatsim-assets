"""Exercise the live packet in headless Edge with Playwright. Saves untracked renders.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
DEST = HERE/'_renders'


def capture():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge',headless=True,
                                     args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
        page = browser.new_page(viewport=dict(width=1540,height=1060))
        errors = []
        page.on('pageerror',lambda exc: errors.append(str(exc)))
        page.on('console',lambda msg: errors.append(msg.text) if msg.type=='error' else None)
        page.on('request',lambda req: errors.append(req.url) if req.url.startswith('http') else None)
        page.goto((HERE/'review_packet.html').as_uri())
        canvas = page.locator('#gl-canvas')
        assert not errors,errors
        page.wait_for_function("Number(document.querySelector('canvas').dataset.loaded)>=3")
        print(canvas.evaluate("c => c.getContext('webgl2').getParameter(7938)"))
        def pixels():
            page.evaluate('() => new Promise(f => requestAnimationFrame(()=>requestAnimationFrame(()=>f(true))))')
            return base64.b64decode(canvas.evaluate("c => c.toDataURL('image/png').split(',')[1]"))

        def save(name):
            data = pixels()
            (DEST/(name+'.png')).write_bytes(data)
            print(name,len(data),flush=True)
            return data

        def camera(key):
            page.locator(f'[data-cam="{key}"]').click()
            if key in ('installed','notch','pilot'):
                page.wait_for_function("Number(document.querySelector('canvas').dataset.loaded)>=18")

        def set_control(key,index):
            page.locator(f'[data-cid="front_{key}"] button').nth(index).click()

        buttons = page.locator('[data-cam]')
        for i in range(buttons.count()):
            key = buttons.nth(i).get_attribute('data-cam')
            if len(sys.argv)>1 and key not in sys.argv[1:]:
                continue
            camera(key)
            rest = save(key)
            if key in ('installed','pilot'):
                # Read the live projection after rendering, including aspect correction.
                fov = canvas.evaluate("""c => {
                    const gl = c.getContext('webgl2');
                    const program = gl.getParameter(gl.CURRENT_PROGRAM);
                    const proj = gl.getUniform(program,gl.getUniformLocation(program,'u_proj'));
                    return 360/Math.PI*Math.atan(1/proj[5]);
                }""")
                assert abs(fov-56)<.001,(key,fov)
                print(key,'vertical FOV',round(fov,2),flush=True)
            if key=='hero':
                page.screenshot(path=DEST/'packet.png')
            poses = {'handle':[('ejection_handgrip_l',1),('firing_trigger_l',1)],
                     'trigger':[('ejection_handgrip_r',1),('firing_trigger_r',1)],
                     'trough':[('ejection_handgrip_r',1)],
                     'left':[('shoulder_harness_lock',1)],'right':[('seat_adjust',0),('seat_adjust',2)]}
            if key in poses:
                states = {rest}
                for cid,index in poses[key]:
                    set_control(cid,index)
                    states.add(save('trough_raised' if key=='trough' else cid+str(index)))
                assert len(states)==len(poses[key])+1,key
                page.locator('#btn-reset-controls').click()
                assert pixels()==rest
        if len(sys.argv)==1:
            camera('weave')
            page.locator('[data-light="glint"]').click()
            save('glint')
            page.locator('[data-shade="normal"]').click()
            save('normals')
            camera('hero')
            for key in 'wasdqecvzx':
                before = pixels()
                page.keyboard.down(key)
                page.wait_for_timeout(100)
                page.keyboard.up(key)
                assert pixels()!=before,key
            print('6 controls, resets and 10 free-flight keys verified.')
        assert not errors,errors
        assert canvas.evaluate("c => c.getContext('webgl2').getError()")==0
        browser.close()


def comparisons():
    from PIL import Image, PngImagePlugin
    sys.path.insert(0,str(HERE.parents[1]/'tools/blender'))
    from render_ref_comparison import fit_tile, REF_COMPARISON_MARKER_KEY
    pack = 'f5e_f2_full_cockpit_2seat'
    views = HERE.parents[1]/'reference_docs/visual_refs/packs'/pack/'views'
    pairs = [('23_manual','front','ejection_handgrip_r1'),('owner_31','hero','warning'),
             ('owner_33','head','hoses'),('11_photo','gun','rear'),
             ('owner_35','pan','arm'),('owner_34','side','right'),
             ('owner_29','left','ejection_handgrip_l1'),('owner_32','installed','lap'),
             ('owner_26','pilot','notch')]
    w,h = 620,464
    sheet = Image.new('RGB',(3*w,len(pairs)*h))
    for row,(prefix,*shots) in enumerate(pairs):
        path, = views.glob(prefix+'_*')
        sheet.paste(fit_tile(path,path.name,w,h),(0,row*h))
        for col,key in enumerate(shots,1):
            tile = fit_tile(DEST/(key+'.png'),'WEBGL2 / '+key,w,h)
            sheet.paste(tile,(col*w,row*h))
    info = PngImagePlugin.PngInfo()
    info.add_text(REF_COMPARISON_MARKER_KEY,'1')
    info.add_text('OCS_REF_PACK_ID',pack)
    sheet.save(DEST/'seat_vs_webgl2.png',pnginfo=info)

    details = [('slide','Koch release'),('flap','Lap buckle'),('tangs','Shoulder links'),
               ('fold','Koch returns'),('return','Buckle return'),('anchor','Hip anchor'),
               ('adel','Cushioned clamp'),('clamps','Rail brackets'),('upper','Upper flange'),
               ('blade','Striker edge'),('piercers','Crown mounts'),('warning','Drogue placard'),
               ('installed','In tub / 56 deg'),('pilot','Pilot view / 56 deg'),('notch','Full aft')]
    sheet = Image.new('RGB',(3*w,5*h))
    for i,(key,caption) in enumerate(details):
        tile = fit_tile(DEST/(key+'.png'),caption,w,h)
        sheet.paste(tile,(w*(i%3),h*(i//3)))
    sheet.save(DEST/'macro_views.png')


if __name__=='__main__':
    capture()
    if len(sys.argv)==1:
        comparisons()
