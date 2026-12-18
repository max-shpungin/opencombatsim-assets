"""Exercise the offline owner packet and record its live WebGL2 canvas (Playwright).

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
        page = browser.new_page(viewport=dict(width=1536,height=1030))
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
            data = canvas.evaluate("c => c.toDataURL('image/png').split(',')[1]")
            return base64.b64decode(data)

        def save(name):
            data = pixels()
            (DEST/(name+'.png')).write_bytes(data)
            print(name,len(data),flush=True)
            return data

        buttons = page.locator('[data-cam]')
        for i in range(buttons.count()):
            button = buttons.nth(i)
            key = button.get_attribute('data-cam')
            if len(sys.argv)>1 and key not in sys.argv[1:]:
                continue
            button.click()
            if key in ('installed','cockpit'):
                page.wait_for_function("Number(document.querySelector('canvas').dataset.loaded)>=15")
            save(key)
            if key=='hero':
                page.screenshot(path=DEST/'packet.png')
        if len(sys.argv)==1:
            def camera(key):
                page.locator(f'[data-cam="{key}"]').click()

            def row(key):
                return page.locator(f'[data-cid="front_{key}"]')

            def reset():
                page.locator('#btn-reset-controls').click()

            # Read pixels after the actual UI events. Captures must change
            # under both axes and return exactly to the neutral pose.
            for view,first,second in [('installed','stick_pitch_roll','stick_roll'),
                                      ('crown','trim_pitch','trim_roll')]:
                camera(view)
                rest = pixels()
                row(first).locator('input').press('End')
                pitched = pixels()
                row(second).locator('input').press('End')
                tilted = save(view+'_both_axes')
                assert len({rest,pitched,tilted})==3
                reset()
                assert rest==pixels()
            for key,view,values in [('weapon_release','crown',[1]),('stick_trigger','throat',[1,2]),
                                    ('radar_search','socket',[0,2]),('nosewheel_steering','paddle',[1]),
                                    ('pitch_damper_cutoff','base',[1])]:
                camera(view)
                rest = pixels()
                states = {rest}
                for value in values:
                    row(key).locator('button').nth(value).click()
                    states.add(save(f'{key}_{value}'))
                assert len(states)==len(values)+1,key
                reset()
                assert pixels()==rest
            camera('detail')
            page.locator('[data-light="glint"]').click()
            save('relief_glint')
            page.locator('[data-shade="normal"]').click()
            save('relief_normal')
            camera('hero')
            for key in 'wasdqecvzx':
                before = pixels()
                page.keyboard.down(key)
                page.wait_for_timeout(90)
                page.keyboard.up(key)
                assert pixels()!=before,key
            print('All 9 controls, both gimbals and 10 flight keys passed.')
        assert not errors,errors
        browser.close()


if __name__=='__main__':
    capture()
