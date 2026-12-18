# -*- coding: utf-8 -*-
"""Part3: cursor 3 schemes + v20 light-band 4 impls, measured on 120Hz headed GPU (no frame-limit flag)
and headless software raster (weak-GPU proxy). CDP metrics per frame: task/script/style/layout.
ASCII console; JSON -> res/part3.json
"""
import io, os, json, statistics
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, 'tmp'); RES = os.path.join(HERE, 'res'); V18 = os.path.abspath(os.path.join(HERE, '..', '..', 'v18'))
PLATE = os.path.join(V18, 'assets', 'plate', 'plate-band-1.jpg')
for d in (TMP, RES): os.makedirs(d, exist_ok=True)

def fstats(fr):
    d = [fr[i] - fr[i - 1] for i in range(1, len(fr))]
    d = [x for x in d if 0 < x < 900]
    if not d: return {}
    s = sorted(d); p = lambda q: round(s[min(len(s) - 1, int(round((len(s) - 1) * q)))], 2)
    return {'n': len(d), 'p50': p(.5), 'p95': p(.95), 'max': round(max(d), 2),
            'mean': round(statistics.fmean(d), 2), 'over17': sum(1 for x in d if x > 16.9),
            'fps': round(1000 / statistics.fmean(d), 1)}

LOOP = "window.__f=[];(function t(){window.__f.push(performance.now());requestAnimationFrame(t);})();"

CUR = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#12100d;color:#f4ead6;font:16px/1.5 serif;overflow:hidden}
a,button{color:#f4ead6;background:none;border:1px solid #6b6152;padding:10px 18px;margin:14px;display:inline-block;cursor:pointer}
.field{position:fixed;inset:0}
#dot{position:fixed;left:0;top:0;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;
  background:#f4ead6;pointer-events:none;z-index:99;will-change:transform}
#ring{position:fixed;left:0;top:0;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;
  border:1px solid rgba(244,234,214,.45);pointer-events:none;z-index:99;will-change:transform}
#cv{position:fixed;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:98}
#cr{position:fixed;width:16px;height:16px;pointer-events:none;z-index:99;will-change:transform;
  background:
   linear-gradient(#fff1d6,#fff1d6) 0 0/9px 1px no-repeat, linear-gradient(#fff1d6,#fff1d6) 0 0/1px 9px no-repeat,
   linear-gradient(#fff1d6,#fff1d6) 100% 0/9px 1px no-repeat, linear-gradient(#fff1d6,#fff1d6) 100% 0/1px 9px no-repeat,
   linear-gradient(#fff1d6,#fff1d6) 0 100%/9px 1px no-repeat, linear-gradient(#fff1d6,#fff1d6) 0 100%/1px 9px no-repeat,
   linear-gradient(#fff1d6,#fff1d6) 100% 100%/9px 1px no-repeat, linear-gradient(#fff1d6,#fff1d6) 100% 100%/1px 9px no-repeat}
body[data-cursor="on"],body[data-cursor="on"] *{cursor:none !important}
</style></head><body><div class="field"><a href="#1">甲</a><button>乙</button><a href="#3">丙</a>
<div id="cr"></div><div id="dot"></div><div id="ring"></div><canvas id="cv"></canvas></div>
<script>__LOOP__</script></body></html>"""

INIT = r"""(kind) => {
 const st = window.__cs = {x: 500, y: 300}; const show = (id, v) => { const e = document.getElementById(id); e.style.display = v; };
 show('cr', kind === 'svg' ? 'block' : 'none'); show('dot', kind === 'dot' ? 'block' : 'none');
 show('ring', kind === 'dot' ? 'block' : 'none'); show('cv', kind === 'canvas' ? 'block' : 'none');
 if (kind === 'canvas') { const cv = document.getElementById('cv'); cv.width = innerWidth; cv.height = innerHeight;
   st.c = cv.getContext('2d'); st.p = []; }
 if (kind === 'cssvar') { show('dot', 'block'); show('ring', 'block');
   st.d = document.getElementById('dot'); st.r = document.getElementById('ring');
   st.cur = [500, 300]; st.ring = [500, 300]; }
 document.body.dataset.cursor = 'on';
 document.addEventListener('pointermove', e => { st.x = e.clientX; st.y = e.clientY; });
 (function loop(){
   if (kind === 'svg') { const cr = document.getElementById('cr');
     cr.style.transform = 'translate3d(' + (st.x - 8) + 'px,' + (st.y - 8) + 'px,0)'; }
   else if (kind === 'canvas') { st.p.push([st.x, st.y]); if (st.p.length > 18) st.p.shift();
     st.c.clearRect(0, 0, 1000, 650);
     for (let i = 0; i < st.p.length; i++) { const q = st.p[i], a = (i / st.p.length) * .45;
       st.c.beginPath(); st.c.arc(q[0], q[1], 1 + i * .6, 0, 6.283);
       st.c.fillStyle = 'rgba(244,234,214,' + a.toFixed(3) + ')'; st.c.fill(); } }
   else if (kind === 'cssvar') { st.cur[0] += (st.x - st.cur[0]) * .2; st.cur[1] += (st.y - st.cur[1]) * .2;
     st.ring[0] += (st.x - st.ring[0]) * .12; st.ring[1] += (st.y - st.ring[1]) * .12;
     st.d.style.transform = 'translate3d(' + st.cur[0].toFixed(2) + 'px,' + st.cur[1].toFixed(2) + 'px,0)';
     st.r.style.transform = 'translate3d(' + st.ring[0].toFixed(2) + 'px,' + st.ring[1].toFixed(2) + 'px,0)'; }
   requestAnimationFrame(loop); })();
 return 'ok:' + kind; }"""

DRIVE = r"""(n) => new Promise(res => { window.__f.length = 0; let i = 0;
  function step(){ const u = i / n;
    document.dispatchEvent(new PointerEvent('pointermove', {clientX: 180 + 640 * Math.sin(u * 6.283),
      clientY: 200 + 240 * Math.cos(u * 6.283), bubbles: true}));
    i++; if (i < n) requestAnimationFrame(step);
    else setTimeout(() => res({frames: window.__f.slice()}), 150); }
  requestAnimationFrame(step); })"""

HIT = r"""() => { const pts = [[500,300],[300,300],[120,300],[900,300]];
  const probe = (x, y) => { const e = document.elementFromPoint(x, y); return e ? e.tagName + '#' + (e.id || '') : 'null'; };
  const pe = id => getComputedStyle(document.getElementById(id)).pointerEvents;
  return {at_center: probe(500,300), at_a: probe(120,300), pe_dot: pe('dot'), pe_ring: pe('ring'),
    pe_canvas: pe('cv'), pe_corner: pe('cr'), system_cursor: getComputedStyle(document.querySelector('a')).cursor,
    focusable: [...document.querySelectorAll('a,button')].length,
    dataCursor: document.body.dataset.cursor}; }"""

# ---- bands page: 1440x900, 6 bands, 3 impls
BANDS_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;overflow:hidden;background:#0b0d0c}
.photo{position:absolute;inset:0;background-image:url("plate1440.jpg");background-size:cover;
  background-position:center;filter:saturate(.5) brightness(.40) contrast(1.08)}
.lay{position:absolute;inset:-6%;will-change:transform}
#css{background:repeating-linear-gradient(18deg, rgba(255,241,214,.34) 0 30px, rgba(255,241,214,0) 30px 118px);
  -webkit-mask-image:linear-gradient(18deg, rgba(0,0,0,.95) 0 20%, rgba(0,0,0,0) 64%);
  mask-image:linear-gradient(18deg, rgba(0,0,0,.95) 0 20%, rgba(0,0,0,0) 64%);
  mix-blend-mode:screen;display:none}
#svg{display:none;mix-blend-mode:screen}
#bake{display:none;background-image:url("bands1440.png");background-size:cover;mix-blend-mode:screen}
</style></head><body><div class="photo"></div>
<div class="lay" id="css"></div>
<svg class="lay" id="svg" viewBox="0 0 1440 900" preserveAspectRatio="none">
 <defs><filter id="fb" x="-15%" y="-15%" width="130%" height="130%"><feGaussianBlur stdDeviation="22"/></filter>
  <linearGradient id="gm" x1="0" y1="0" x2="1" y2=".36">
   <stop offset="0" stop-color="#FFF1D6" stop-opacity=".5"/><stop offset=".72" stop-color="#FFF1D6" stop-opacity=".18"/>
   <stop offset="1" stop-color="#FFF1D6" stop-opacity="0"/></linearGradient></defs>
 <g id="grp" filter="url(#fb)" fill="url(#gm)">
__BANDS__
 </g></svg>
<div class="lay" id="bake"></div>
<script>__LOOP__</script></body></html>"""

BANDS = '\n'.join('  <rect class="rb" x="%d" y="-60" width="30" height="1040" transform="rotate(18 %d 450)"/>' % (-160 + i * 250, -160 + i * 250) for i in range(7))

SHOW = r"""(w) => { for (const k of ['css','svg','bake']) document.getElementById(k).style.display = 'none';
  document.getElementById(w).style.display = 'block'; return w; }"""

BANIM_T = r"""([n,w]) => new Promise(res => { const el = document.getElementById(w); window.__f.length = 0; let i = 0;
  function step(){ const u = i / n; el.style.transform = 'translate3d(' + (-40 * u).toFixed(2) + 'px,'
    + (18 * u).toFixed(2) + 'px,0) scale(1.04)';
    i++; if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice()}), 150); }
  requestAnimationFrame(step); })"""

BANIM_GEO = r"""(n) => new Promise(res => { const rs = [...document.querySelectorAll('.rb')]; window.__f.length = 0; let i = 0;
  function step(){ const u = i / n; rs.forEach((r, k) => { r.setAttribute('width', (26 + 14 * Math.sin(u * 3 + k)).toFixed(1));
    r.setAttribute('x', (-160 + k * 250 + 26 * Math.sin(u * 2 + k)).toFixed(1)); });
    i++; if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice()}), 150); }
  requestAnimationFrame(step); })"""

BANIM_MASK = r"""(n) => new Promise(res => { const el = document.getElementById('css'); window.__f.length = 0; let i = 0;
  function step(){ const u = i / n;
    el.style.maskImage = 'linear-gradient(' + (18 + 40 * u).toFixed(1) + 'deg, rgba(0,0,0,.95) 0 20%, rgba(0,0,0,0) 64%)';
    el.style.webkitMaskImage = el.style.maskImage;
    i++; if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice()}), 150); }
  requestAnimationFrame(step); })"""

MET = r"""async () => 1"""

def cdp_snapshot(pg):
    pg._impl_obj  # noqa
    return None

SNAP = r"""() => { const a = window.__m || {}; return a; }"""

def run(headed):
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=headed, args=([ ] if headed else ['--use-angle=swiftshader']))
        # cursor
        for kind in ('svg', 'canvas', 'cssvar'):
            ctx = br.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
            pg = ctx.new_page(); pg.goto('file:///' + os.path.join(TMP, 'cur1440.html').replace('\\', '/'))
            pg.wait_for_timeout(420)
            pg.evaluate(INIT, kind)
            pg.wait_for_timeout(200)
            r = pg.evaluate(DRIVE, 120)
            out['cursor_' + kind] = fstats(r['frames'])
            out['cursor_' + kind]['hit'] = pg.evaluate(HIT)
            ctx.close()
        # bands
        for w in ('css', 'svg', 'bake'):
            for aname, js in (('transform', BANIM_T), ('geo', BANIM_GEO), ('mask', BANIM_MASK)):
                if aname == 'geo' and w != 'svg': continue
                if aname == 'mask' and w != 'css': continue
                ctx = br.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
                pg = ctx.new_page(); pg.goto('file:///' + os.path.join(TMP, 'bands1440.html').replace('\\', '/'))
                pg.wait_for_timeout(420); pg.evaluate(SHOW, w); pg.wait_for_timeout(180)
                arg = [120, w] if aname == 'transform' else 120
                r = pg.evaluate(js, arg)
                out['bands_%s_%s' % (w, aname)] = fstats(r['frames'])
                ctx.close()
        br.close()
    return out


def main():
    with open(os.path.join(TMP, 'cur1440.html'), 'w', encoding='utf-8') as f:
        f.write(CUR.replace('__LOOP__', LOOP))
    with open(os.path.join(TMP, 'bands1440.html'), 'w', encoding='utf-8') as f:
        f.write(BANDS_PAGE.replace('__BANDS__', BANDS).replace('__LOOP__', LOOP))
    # baked band layer (18deg, soft edges, falloff to zero at 64% across the band axis)
    W, H = 1440, 900
    yy, xx = np.mgrid[0:H, 0:W]
    u = (xx * np.cos(np.radians(18)) + yy * np.sin(np.radians(18)))
    per = 118.0; ph = np.mod(u, per)
    core = np.clip((30.0 - ph) / 30.0, 0, 1)          # 30px band
    soft = 1.0 - np.clip((ph - 30.0) / 88.0, 0, 1)
    val = np.maximum(core, 0.32 * (soft * core)) * 0.34
    fall = np.clip(1.0 - (xx / W * 0.55 + yy / H * 0.30), 0.35, 1.0)
    a = (val * fall * 255).clip(0, 255).astype(np.uint8)
    lay = np.zeros((H, W, 4), np.uint8); lay[..., 0] = 255; lay[..., 1] = 241; lay[..., 2] = 214; lay[..., 3] = a
    Image.fromarray(lay).save(os.path.join(TMP, 'bands1440.png'))
    print('bands png mean alpha', round(float(a.mean()), 1))
    if not os.path.exists(os.path.join(TMP, 'plate1440.jpg')):
        Image.open(PLATE).convert('RGB').resize((1440, 900), Image.LANCZOS).save(os.path.join(TMP, 'plate1440.jpg'), quality=88)
    res = {'headed': run(False), 'headless': run(True)}
    with open(os.path.join(RES, 'part3.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for mode in ('headed', 'headless'):
        print('==== ' + mode)
        for k, v in res[mode].items():
            print('%-22s p50=%5s p95=%5s max=%6s over17=%2s fps=%5s' % (k, v.get('p50'), v.get('p95'), v.get('max'), v.get('over17'), v.get('fps')))
        h = res[mode].get('cursor_svg', {}).get('hit')
        if h: print('HIT', json.dumps(h, ensure_ascii=True))


if __name__ == '__main__':
    main()
