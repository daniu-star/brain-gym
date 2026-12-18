# -*- coding: utf-8 -*-
"""把每屏的「装饰层」单独烘焙成 PNG：隐藏所有文字，只留照片/渐变/纹理/阴影。
用途：Ardot 的 html_to_ardot 不解析 CSS 里的位图背景，需要一张底图垫在导入图层之下。
输出：flat/bg/<name>.png（1x，与画幅同尺寸）
"""
import io, os, glob
from playwright.sync_api import sync_playwright

OUT = os.path.abspath('out')
DST = os.path.abspath('flat/bg')
os.makedirs(DST, exist_ok=True)

HIDE = """
html,body{background:transparent!important}
*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;
  text-shadow:none!important;caret-color:transparent!important}
img,svg image{opacity:1!important}
"""

def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for f in sorted(glob.glob(os.path.join(OUT, '*.html'))):
            name = os.path.basename(f)[:-5]
            pg = b.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
            pg.goto('file:///' + f.replace('\\', '/'))
            pg.wait_for_timeout(400)
            pg.add_style_tag(content=HIDE)
            pg.wait_for_timeout(220)
            box = pg.evaluate("""()=>{const els=[...document.body.children].filter(e=>{const r=e.getBoundingClientRect();return r.width>200&&r.height>200;});
              if(!els.length)return null;const r=els[0].getBoundingClientRect();return {w:Math.round(r.width),h:Math.round(r.height)};}""")
            if not box:
                print('%-16s NO FRAME' % name); pg.close(); continue
            pg.set_viewport_size({'width': box['w'], 'height': box['h']})
            pg.wait_for_timeout(180)
            out = os.path.join(DST, name + '.png')
            pg.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': box['w'], 'height': box['h']})
            print('%-16s %4dx%-5d %6.0f KB' % (name, box['w'], box['h'], os.path.getsize(out) / 1024.0))
            pg.close()
        b.close()

if __name__ == '__main__':
    main()
