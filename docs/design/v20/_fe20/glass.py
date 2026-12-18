# -*- coding: utf-8 -*-
"""Glass: (1) backdrop-filter frame cost DPR1/2 headed+headless, (2) baked-bitmap fidelity
vs full-res gaussian, (3) print/PDF: does backdrop-filter survive page.pdf.
ASCII console; JSON -> res/glass.json
"""
import io, os, json, statistics
import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, 'tmp'); RES = os.path.join(HERE, 'res')
V18 = os.path.abspath(os.path.join(HERE, '..', '..', 'v18'))
os.makedirs(TMP, exist_ok=True); os.makedirs(RES, exist_ok=True)

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;overflow:hidden;background:#111}
#bd{position:absolute;inset:-12%;width:124%;height:124%;
  background:repeating-linear-gradient(90deg,#f4ead6 0 8px,#221c14 8px 16px);}
#bd2{position:absolute;inset:0;background:
  radial-gradient(60% 50% at 20% 10%,rgba(255,180,120,.55),transparent 60%),
  radial-gradient(50% 45% at 85% 90%,rgba(80,120,110,.5),transparent 65%);}
.card{position:absolute;width:400px;height:250px;border-radius:18px;
  border:.5px solid rgba(255,255,255,.8);background:rgba(255,255,255,.22);
  backdrop-filter:blur(20px) saturate(1.2);-webkit-backdrop-filter:blur(20px) saturate(1.2);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.9),0 30px 60px -30px rgba(0,0,0,.6)}
.card.baked{backdrop-filter:none;-webkit-backdrop-filter:none;background-image:url("baked_stripes.png");
  background-size:cover;background-position:center}
.c0{left:40px;top:40px}.c1{left:460px;top:40px}.c2{left:40px;top:320px}.c3{left:460px;top:320px}
</style></head><body>
<div id="bd"></div><div id="bd2"></div>
<div class="card c0"></div><div class="card c1"></div><div class="card c2"></div>
<div class="card baked c3" id="baked"></div>
<script>window.__f = [];(function t(){window.__f.push(performance.now());requestAnimationFrame(t);})();</script>
</body></html>"""

PRINT_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#111}
#bd{position:fixed;inset:0;background:repeating-linear-gradient(90deg,#f4ead6 0 8px,#221c14 8px 16px)}
#bd2{position:fixed;inset:0;background:radial-gradient(60% 50% at 20% 10%,rgba(255,180,120,.55),transparent 60%)}
.card{position:absolute;left:120px;top:120px;width:420px;height:260px;border-radius:18px;
  border:.5px solid rgba(255,255,255,.8);background:rgba(255,255,255,.22);
  backdrop-filter:blur(20px) saturate(1.2);-webkit-backdrop-filter:blur(20px) saturate(1.2)}
.card.baked{left:620px;backdrop-filter:none;-webkit-backdrop-filter:none;
  background-image:url("baked_stripes.png");background-size:cover;background-position:center}
</style></head><body><div id="bd"></div><div id="bd2"></div>
<div class="card" id="live"></div><div class="card baked" id="baked"></div></body></html>"""

HARNESS = r"""
() => { if (window.__fx) return; const S = window.__fx = {gbcr:0};
  const P = Element.prototype.getBoundingClientRect;
  Element.prototype.getBoundingClientRect = function(){ S.gbcr++; return P.call(this); };
  return 'ok'; }
"""

ANIM_BD = r"""
(n) => new Promise(res => { const bd = document.getElementById('bd'); window.__f.length = 0;
  let i = 0; function step(){ const u = i / n;
    bd.style.transform = 'translate3d(' + (-70 + 140 * u).toFixed(2) + 'px,' + (-40 + 80 * u).toFixed(2) + 'px,0)';
    i++; if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice()}), 120); }
  requestAnimationFrame(step); })
"""

ANIM_GLASS = r"""
(n) => new Promise(res => { const cs = [...document.querySelectorAll('.card')]; window.__f.length = 0;
  let i = 0; function step(){ const u = i / n;
    cs.forEach((c, k) => { c.style.transform = 'translate3d(' + (10 * Math.sin(u * 6.28 + k)).toFixed(2) + 'px,'
      + (6 * Math.cos(u * 6.28 + k)).toFixed(2) + 'px,0)'; });
    i++; if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice()}), 120); }
  requestAnimationFrame(step); })
"""

STATIC = r"""
(ms) => new Promise(res => { window.__f.length = 0; setTimeout(() => res({frames: window.__f.slice()}), ms); })
"""


def fstats(fr):
    d = [fr[i] - fr[i - 1] for i in range(1, len(fr))]
    d = [x for x in d if 0 < x < 600]
    if not d: return {}
    s = sorted(d); p = lambda q: round(s[min(len(s) - 1, int(round((len(s) - 1) * q)))], 2)
    return {'n': len(d), 'p50': p(.5), 'p95': p(.95), 'max': round(max(d), 2),
            'mean': round(statistics.fmean(d), 2), 'over17': sum(1 for x in d if x > 16.9),
            'fps': round(1000 / statistics.fmean(d), 1)}


def make_baked_stripes():
    """Pre-blurred stripe plate used as the .baked card fill (sigma=10 == CSS blur(20px))."""
    w, h = 400, 250
    a = np.zeros((h, w, 3), np.float32)
    for x in range(w):
        v = 244 if (x % 16) < 8 else 34
        a[:, x, :] = (v, int(v * .93), int(v * .82))   # warm paper vs near-black
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    im.filter(ImageFilter.GaussianBlur(10)).save(os.path.join(TMP, 'baked_stripes.png'))
    return os.path.join(TMP, 'baked_stripes.png')


def std_box(path, box, scale=1):
    im = Image.open(path).convert('RGB')
    b = tuple(int(v * scale) for v in box)
    a = np.asarray(im.crop(b)).astype(np.float32)
    return round(float(a.std()), 2), round(float(a.mean()), 2)


def perf(headless):
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=headless)
        for dsf in (1, 2):
            for mode in ('live', 'baked_only'):
                ctx = br.new_context(viewport={'width': 1000, 'height': 650}, device_scale_factor=dsf)
                pg = ctx.new_page()
                pg.goto('file:///' + os.path.join(TMP, 'glass.html').replace('\\', '/'))
                pg.wait_for_timeout(550); pg.evaluate(HARNESS)
                if mode == 'baked_only':
                    pg.evaluate("""()=>{for(const c of document.querySelectorAll('.card'))
                      if(!c.classList.contains('baked')) c.style.display='none';}""")
                pg.wait_for_timeout(250)
                st = fstats(pg.evaluate(STATIC, 1200)['frames'])
                a1 = fstats(pg.evaluate(ANIM_BD, 90)['frames'])
                a2 = fstats(pg.evaluate(ANIM_GLASS, 90)['frames'])
                out['%s_dpr%d' % (mode, dsf)] = {'static': st, 'backdrop_moving': a1, 'glass_moving': a2}
                print('%-12s dpr%d | static p95=%5s | bd-move p95=%5s max=%6s over17=%2d | glass-move p95=%5s max=%6s' % (
                    mode, dsf, st.get('p95'), a1.get('p95'), a1.get('max'), a1.get('over17', 0),
                    a2.get('p95'), a2.get('max')))
                ctx.close()
        br.close()
    return out


def baked_fidelity():
    cands = []
    for rel in ('assets/plate/plate-glass-2.jpg', 'assets/plate/plate-band-3.jpg',
                'assets/plate/plate-hero-1.jpg', 'assets/blur/blur-glass-2.jpg'):
        p = os.path.join(V18, rel)
        if os.path.exists(p): cands.append(p)
    rows = []
    for p in cands:
        im = Image.open(p).convert('RGB')
        W, H = 900, 600
        im = im.resize((W, H), Image.LANCZOS)
        ref = np.asarray(im.filter(ImageFilter.GaussianBlur(10))).astype(np.float32)   # CSS blur(20px) => sigma 10
        is_preblur = 'blur' in p.replace('\\', '/').split('/')[-2]
        if is_preblur:
            native = np.asarray(im).astype(np.float32)
            d = np.abs(native - ref)
            rows.append({'src': os.path.basename(p), 'k': 0, 'mae255': round(float(d.mean()), 3),
                         'p99_255': round(float(np.percentile(d, 99)), 2), 'max255': round(float(d.max()), 1),
                         'within2pct': round(100 * float((d <= 2).mean()), 2), 'note': 'repo pre-blur asset vs sigma10 ref'})
            continue
        for k in (2, 4, 6, 8, 12):
            small = im.resize((max(1, W // k), max(1, H // k)), Image.LANCZOS)
            small = small.filter(ImageFilter.GaussianBlur(10.0 / k))
            up = small.resize((W, H), Image.LANCZOS)
            a = np.asarray(up).astype(np.float32); d = np.abs(a - ref)
            rows.append({'src': os.path.basename(p), 'k': k, 'mae255': round(float(d.mean()), 3),
                         'p99_255': round(float(np.percentile(d, 99)), 2), 'max255': round(float(d.max()), 1),
                         'within2pct': round(100 * float((d <= 2).mean()), 2)})
    return rows


def print_test():
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        pg = br.new_page(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        pg.goto('file:///' + os.path.join(TMP, 'print.html').replace('\\', '/'))
        pg.wait_for_timeout(600)
        shot = os.path.join(TMP, 'print_shot.png'); pg.screenshot(path=shot)
        pdf = os.path.join(TMP, 'glass.pdf')
        pg.pdf(path=pdf, width='1280px', height='800px', print_background=True,
               margin={'top': '0', 'left': '0', 'right': '0', 'bottom': '0'})
        pg.emulate_media(media='print'); pg.wait_for_timeout(150)
        pg.screenshot(path=os.path.join(TMP, 'print_media.png'))
        br.close()
    pdf_png = os.path.join(TMP, 'pdf_raster.png')
    ok = False
    try:
        import pymupdf
        doc = pymupdf.open(pdf)
        doc[0].get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(pdf_png)
        ok = True
    except Exception as e:
        out['pdf_err'] = str(e)[:150]
    bands = {'live_inside': (200, 180, 460, 300), 'baked_inside': (700, 180, 960, 300),
             'stripes_outside': (200, 640, 460, 760)}
    for label, path, scale in (('png', shot, 1), ('pdf', pdf_png, 2), ('print_media_png', os.path.join(TMP, 'print_media.png'), 1)):
        if not ok and label == 'pdf':
            continue
        try:
            out[label] = {k: std_box(path, b, scale) for k, b in bands.items()}
        except Exception as e:
            out[label] = str(e)[:100]
    return out


def main():
    with open(os.path.join(TMP, 'glass.html'), 'w', encoding='utf-8') as f: f.write(PAGE)
    with open(os.path.join(TMP, 'print.html'), 'w', encoding='utf-8') as f: f.write(PRINT_PAGE)
    make_baked_stripes()
    out = {'perf_headless': perf(True), 'perf_headed': perf(False),
           'baked_fidelity': baked_fidelity(), 'print': print_test()}
    with open(os.path.join(RES, 'glass.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('--- baked MAE vs full-res gaussian sigma=10 (0-255) ---')
    for r in out['baked_fidelity']:
        print('%-20s k=%-3d mae=%7.3f p99=%6.2f max=%5.1f within2=%6.2f%% %s' % (
            r['src'][:20], r['k'], r['mae255'], r['p99_255'], r['max255'], r['within2pct'], r.get('note', '')))
    print('--- print/PDF: std of stripe pattern inside panel (high=stripes visible, low=blurred) ---')
    print(json.dumps(out['print'], ensure_ascii=True, indent=1)[:1200])


if __name__ == '__main__':
    main()
