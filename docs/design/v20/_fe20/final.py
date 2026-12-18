# -*- coding: utf-8 -*-
"""Final probes: (a) attribution of full-screen band-animation cost (blend/filter/mask on-off),
(b) dark-field contrast on the baked v20 plate, (c) stagger payload per reveal element.
ASCII console; JSON -> res/final.json
"""
import io, os, json, statistics
import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, 'tmp'); RES = os.path.join(HERE, 'res'); V18 = os.path.abspath(os.path.join(HERE, '..', '..', 'v18'))
PLATE = os.path.join(V18, 'assets', 'plate', 'plate-band-1.jpg')
LOOP = "window.__f=[];(function t(){window.__f.push(performance.now());requestAnimationFrame(t);})();"

def fstats(fr):
    d = [fr[i] - fr[i - 1] for i in range(1, len(fr))]
    d = [x for x in d if 0 < x < 900]
    s = sorted(d); p = lambda q: round(s[min(len(s) - 1, int(round((len(s) - 1) * q)))], 2)
    return {'n': len(d), 'p50': p(.5), 'p95': p(.95), 'max': round(max(d), 2),
            'fps': round(1000 / statistics.fmean(d), 1), 'over17': sum(1 for x in d if x > 16.9)}

# variants: (name, band css, photo filter, blend)
VAR = [
    ('plain_alpha_no_blend', '', 'none', 'normal'),
    ('screen_no_photoFilter', '', 'none', 'screen'),
    ('screen_with_photoFilter', '', 'saturate(.5) brightness(.40) contrast(1.08)', 'screen'),
    ('screen_photoFilter_bakeLayer', '', 'saturate(.5) brightness(.40) contrast(1.08)', 'screen'),
]

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;overflow:hidden;background:#0b0d0c}
#photo{position:absolute;inset:0;background-image:url("plate1440.jpg");background-size:cover;background-position:center;
  filter:__PF__}
#lay{position:absolute;inset:-6%;will-change:transform;
  background:__BG__;mix-blend-mode:__BL__}
#mask{position:absolute;inset:0;background:linear-gradient(18deg,rgba(0,0,0,.6),rgba(0,0,0,0) 60%)}
</style></head><body><div id="photo"></div><div id="lay"></div>
<script>__LOOP__</script>
<script>window.__anim=(n)=>new Promise(res=>{const el=document.getElementById('lay');window.__f.length=0;let i=0;
 function step(){const u=i/n;el.style.transform='translate3d('+(-40*u).toFixed(2)+'px,'+(18*u).toFixed(2)+'px,0) scale(1.04)';
 i++;if(i<n)requestAnimationFrame(step);else setTimeout(()=>res({frames:window.__f.slice()}),150);}requestAnimationFrame(step);});</script>
</body></html>"""

BAND_BG = ("repeating-linear-gradient(18deg, rgba(255,241,214,.34) 0 30px, rgba(255,241,214,0) 30px 118px)")
BAKE_BG = "url(bands1440.png) center/cover"


def bands():
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        brh = pw.chromium.launch(headless=False)
        for headless, b in ((True, br), (False, brh)):
            tag = 'headless' if headless else 'headed'
            for name, bg, pf, bl in [('grad_alpha_noBlend_noFilter', BAND_BG, 'none', 'normal'),
                                     ('grad_screen_noFilter', BAND_BG, 'none', 'screen'),
                                     ('grad_screen_photoFilter', BAND_BG, 'saturate(.5) brightness(.40) contrast(1.08)', 'screen'),
                                     ('bake_screen_photoFilter', BAKE_BG, 'saturate(.5) brightness(.40) contrast(1.08)', 'screen')]:
                html = PAGE.replace('__PF__', pf).replace('__BG__', bg).replace('__BL__', bl).replace('__LOOP__', LOOP)
                p = os.path.join(TMP, 'var_%s.html' % name)
                with open(p, 'w', encoding='utf-8') as f: f.write(html)
                ctx = b.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
                pg = ctx.new_page(); pg.goto('file:///' + p.replace('\\', '/')); pg.wait_for_timeout(500)
                r = pg.evaluate('window.__anim(120)')
                out['%s/%s' % (tag, name)] = fstats(r['frames'])
                ctx.close()
        br.close(); brh.close()
    return out


def dark_contrast():
    """v20: real photo floor, darkened; where does 15px body text sit and what CR does it get."""
    im = Image.open(PLATE).convert('RGB').resize((1440, 900), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255.0
    # emulate CSS filter saturate(.5) brightness(.40) contrast(1.08)
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    sat = 0.5; s = (1 - sat) * lum[..., None]; a = a * sat + s
    a = a * 0.40
    a = (a - 0.5) * 1.08 + 0.5
    a = a.clip(0, 1)
    # + light bands (screen, avg alpha .34 on 30/118 duty)
    band = np.zeros_like(a)
    yy, xx = np.mgrid[0:900, 0:1440]
    u = xx * np.cos(np.radians(18)) + yy * np.sin(np.radians(18))
    ph = np.mod(u, 118.0)
    k = np.clip((30.0 - ph) / 30.0, 0, 1) * 0.34
    for c, v in enumerate((1.0, 0.945, 0.84)):
        band[..., c] = k * v
    comp = 1 - (1 - a) * (1 - band)   # screen blend
    L = 0.2126 * comp[..., 0] + 0.7152 * comp[..., 1] + 0.0722 * comp[..., 2]
    def cr(fg, bg):
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        l1, l2 = f(fg), f(bg)
        return round((max(l1, l2) + 0.05) / (min(l1, l2) + 0.05), 2)
    txt = np.array([0.949, 0.925, 0.878])  # #F2ECE0
    txtL = float(0.2126 * txt[0] + 0.7152 * txt[1] + 0.0722 * txt[2])
    # text placed in the lower third (typical body area), avoid the pane
    reg = L[600:860, 60:900]
    out = {'plate_after_filter_p05_p50_p95': [round(float(np.percentile(reg, q)), 3) for q in (5, 50, 95)],
           'cr_text_on_p50': cr(txtL, float(np.percentile(reg, 50))),
           'cr_text_on_p95': cr(txtL, float(np.percentile(reg, 95))),
           'cr_text_on_p05': cr(txtL, float(np.percentile(reg, 5))),
           'cr_white_15px_rgba88': cr(float(0.2126 * 0.949 + 0.7152 * 0.925 + 0.0722 * 0.878) * 0.55 + float(np.percentile(reg, 50)) * 0.45, float(np.percentile(reg, 50))),
           'badAreaPct_below4.5': round(100 * float((np.array([cr(txtL, float(v)) for v in L[600:860, 60:900].ravel()[::97]]) < 4.5).mean()), 1)}
    return out


def main():
    out = {'bands': bands(), 'dark_contrast': dark_contrast()}
    with open(os.path.join(RES, 'final.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for k, v in out['bands'].items():
        print('%-42s p50=%6s p95=%6s max=%6s fps=%5s' % (k, v['p50'], v['p95'], v['max'], v['fps']))
    print(json.dumps(out['dark_contrast'], ensure_ascii=True, indent=1))


if __name__ == '__main__':
    main()
