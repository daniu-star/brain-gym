# -*- coding: utf-8 -*-
"""Misc bench:
 A) cursor schemes (svg-corner / canvas-trail / css-var-follow): frame cost, GBCR, layout, focus side-effects, touch+RM fallback
 B) v20 light bands: css repeating-gradient+mask vs svg-filter vs baked png
 C) magnet frame spike repeatability (5 runs)
 D) v20 baked glass: transmission (structure contrast ratio) grid + edge sharpness vs live backdrop-filter
ASCII console; JSON -> res/misc.json
"""
import io, os, json, statistics, math, base64
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, 'tmp'); RES = os.path.join(HERE, 'res'); V18 = os.path.abspath(os.path.join(HERE, '..', '..', 'v18'))
for d in (TMP, RES): os.makedirs(d, exist_ok=True)
PLATE = os.path.join(V18, 'assets', 'plate', 'plate-band-1.jpg')

def fstats(fr):
    d = [fr[i] - fr[i - 1] for i in range(1, len(fr))]
    d = [x for x in d if 0 < x < 900]
    if not d: return {}
    s = sorted(d); p = lambda q: round(s[min(len(s) - 1, int(round((len(s) - 1) * q)))], 2)
    return {'n': len(d), 'p50': p(.5), 'p95': p(.95), 'max': round(max(d), 2), 'mean': round(statistics.fmean(d), 2),
            'over17': sum(1 for x in d if x > 16.9), 'fps': round(1000 / statistics.fmean(d), 1)}

HARNESS = r"""()=>{ if(window.__fx) return; const S=window.__fx={gbcr:0,ls:0};
 const P=Element.prototype.getBoundingClientRect;
 Element.prototype.getBoundingClientRect=function(){S.gbcr++;return P.call(this);};
 const G=window.getComputedStyle.bind(window);
 window.getComputedStyle=function(e,pp){S.ls++;return G(e,pp);}; return 1; }"""

LOOP = r"""window.__f=[];(function t(){window.__f.push(performance.now());requestAnimationFrame(t);})();"""

# ---------------------------------------------------------------- A cursor
CUR_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#12100d;color:#f4ead6;font:16px/1.5 serif;overflow:hidden}
a,button{color:#f4ead6;background:none;border:1px solid #6b6152;padding:10px 18px;margin:10px;display:inline-block;cursor:pointer}
.wrap{position:relative;height:100%}
#dot{position:fixed;left:0;top:0;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;
  background:#f4ead6;pointer-events:none;z-index:99;will-change:transform;transform:translate3d(0,0,0)}
#ring{position:fixed;left:0;top:0;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;
  border:1px solid rgba(244,234,214,.45);pointer-events:none;z-index:99;will-change:transform;
  transform:translate3d(0,0,0);transition:width .18s,height .18s,margin .18s,border-color .18s}
#ring.hot{width:56px;height:56px;margin:-28px 0 0 -28px;border-color:rgba(244,234,214,.9)}
#cv{position:fixed;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:98}
.corner{position:fixed;width:14px;height:14px;pointer-events:none;z-index:99;
  background:
   linear-gradient(#f4ead6,#f4ead6) 0 0/8px 1px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 0 0/1px 8px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 100% 0/8px 1px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 100% 0/1px 8px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 0 100%/8px 1px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 0 100%/1px 8px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 100% 100%/8px 1px no-repeat,
   linear-gradient(#f4ead6,#f4ead6) 100% 100%/1px 8px no-repeat;
  will-change:transform}
</style></head><body><div class="wrap">
<a href="#a">甲</a><button>乙</button><a href="#c">丙</a>
<div id="dot"></div><div id="ring"></div><canvas id="cv"></canvas><div class="corner" id="cr"></div>
</div><script>__LOOP__</script></body></html>"""

CUR_INIT = r"""
(kind) => { window.__cx = {kind: kind, x: -100, y: -100, n: 0, moves: 0};
  const st = window.__cx;
  if (kind === 'svg-corner') {
    const cr = document.getElementById('cr'); cr.style.display = 'block';
    document.getElementById('dot').style.display = 'none';
    document.getElementById('ring').style.display = 'none';
    document.getElementById('cv').style.display = 'none';
    st.step = () => { cr.style.transform = 'translate3d(' + (st.x - 7) + 'px,' + (st.y - 7) + 'px,0)'; };
  } else if (kind === 'canvas-trail') {
    const cv = document.getElementById('cv'); const c = cv.getContext('2d');
    cv.width = innerWidth; cv.height = innerHeight;
    document.getElementById('dot').style.display = 'none'; document.getElementById('ring').style.display = 'none';
    document.getElementById('cr').style.display = 'none';
    st.pts = [];
    st.step = () => { st.pts.push([st.x, st.y]); if (st.pts.length > 22) st.pts.shift();
      c.clearRect(0, 0, cv.width, cv.height);
      for (let i = 0; i < st.pts.length; i++) { const p = st.pts[i]; const a = (i / st.pts.length) * 0.5;
        c.beginPath(); c.arc(p[0], p[1], 1 + i * 0.55, 0, 6.283); c.fillStyle = 'rgba(244,234,214,' + a.toFixed(3) + ')'; c.fill(); } };
  } else {  // css-var-follow
    const dot = document.getElementById('dot'), ring = document.getElementById('ring');
    document.getElementById('cr').style.display = 'none';
    document.getElementById('cv').style.display = 'none';
    st.cur = [st.x, st.y]; st.ring = [st.x, st.y];
    st.step = () => { const k = 0.18;
      st.cur[0] += (st.x - st.cur[0]) * k; st.cur[1] += (st.y - st.cur[1]) * k;
      st.ring[0] += (st.x - st.ring[0]) * 0.12; st.ring[1] += (st.y - st.ring[1]) * 0.12;
      dot.style.transform = 'translate3d(' + st.cur[0].toFixed(2) + 'px,' + st.cur[1].toFixed(2) + 'px,0)';
      ring.style.transform = 'translate3d(' + st.ring[0].toFixed(2) + 'px,' + st.ring[1].toFixed(2) + 'px,0)'; };
  }
  const move = e => { st.x = e.clientX; st.y = e.clientY; st.moves++; };
  document.addEventListener('pointermove', move);
  (function loop(){ st.step(); requestAnimationFrame(loop); })();
  return kind + ' on, moves=' + st.moves; }
"""

CUR_DRIVE = r"""
(n) => new Promise(res => { const st = window.__cx; window.__f.length = 0;
  let i = 0; function step(){ const u = i / n;
    const e = new PointerEvent('pointermove', {clientX: 200 + 700 * Math.sin(u * 6.283),
      clientY: 200 + 300 * Math.cos(u * 6.283), bubbles: true});
    document.dispatchEvent(e); st.step(); i++;
    if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice(),
      moves: st.moves, gbcr: window.__fx.gbcr}), 120); }
  requestAnimationFrame(step); })
"""

# ------------------------------------------------------------- B light bands
BAND_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;overflow:hidden;background:#0d0f0e}
.photo{position:absolute;inset:0;background-image:url("plate.jpg");background-size:cover;
  background-position:center;filter:saturate(.55) brightness(.42) contrast(1.06)}
.v{position:absolute;inset:0}
#css{background:repeating-linear-gradient(18deg, rgba(255,241,214,.30) 0 26px,
   rgba(255,241,214,0) 26px 96px);
   -webkit-mask-image:linear-gradient(18deg,rgba(0,0,0,.95) 0 22%,rgba(0,0,0,0) 62%);
   mask-image:linear-gradient(18deg,rgba(0,0,0,.95) 0 22%,rgba(0,0,0,0) 62%);
   mix-blend-mode:screen}
#svg{display:none}
#bake{display:none;background-image:url("bands.png");background-size:cover;mix-blend-mode:screen}
</style></head><body>
<div class="photo"></div>
<div class="v" id="css"></div>
<svg class="v" id="svg" viewBox="0 0 1000 650" preserveAspectRatio="none">
  <defs><filter id="fb" x="-20%" y="-20%" width="140%" height="140%">
    <feGaussianBlur stdDeviation="16"/></filter>
    <linearGradient id="gm" x1="0" y1="0" x2="1" y2="0.35">
      <stop offset="0" stop-color="#FFF1D6" stop-opacity=".42"/><stop offset="1" stop-color="#FFF1D6" stop-opacity="0"/></linearGradient>
  </defs>
  <g filter="url(#fb)" fill="url(#gm)" opacity=".55">
__BANDS__
  </g>
</svg>
<div class="v" id="bake"></div>
<script>__LOOP__</script></body></html>"""

BANDS = '\n'.join('    <rect x="%d" y="-40" width="26" height="760" transform="rotate(18 %d 325)"/>' % (-100 + i * 120, -100 + i * 120)
                  for i in range(9))

BAND_SHOW = r""" (which) => { for (const k of ['css','svg','bake']) document.getElementById(k).style.display = 'none';
  document.getElementById(which).style.display = which==='svg' ? 'block' : 'block'; return which; } """

BAND_DRIVE = r"""
(n, which) => new Promise(res => { const el = document.getElementById(which); window.__f.length = 0;
  let i = 0; function step(){ const u = i / n;
    el.style.transform = 'translate3d(' + (-24 * u).toFixed(2) + 'px,' + (10 * u).toFixed(2) + 'px,0) scale(1.03)';
    i++; if (i < n) requestAnimationFrame(step); else setTimeout(() => res({frames: window.__f.slice()}), 120); }
  requestAnimationFrame(step); })
"""

# ------------------------------------------------------------- D bake recipe
def bake_recipe():
    """baked glass panes from the real plate: transmission + edge sharpness"""
    im = Image.open(PLATE).convert('RGB')
    W, H = 600, 400
    im = im.resize((W, H), Image.LANCZOS)
    base = np.asarray(im).astype(np.float32)
    L = lambda a: 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    rows, out_png = [], None
    pane_box = (140, 90, 460, 310)   # x0,y0,x1,y1
    x0, y0, x1, y1 = pane_box
    back_l = L(base)[y0:y1, x0:x1]
    for sigma in (6, 10, 14, 20):
        blur = np.asarray(im.filter(ImageFilter.GaussianBlur(sigma))).astype(np.float32)
        for alpha in (0.55, 0.68, 0.78, 0.86, 0.92):
            comp = blur * (1 - alpha) + np.array([255.0, 246.0, 233.0], np.float32) * alpha
            lc = L(comp)[y0:y1, x0:x1]
            # structure transmission = std(comp) / std(back) inside pane
            t = float(lc.std() / max(1e-6, back_l.std()))
            rows.append({'sigma': sigma, 'alpha': round(alpha, 2), 'transmission': round(t, 3),
                         'lum_pane': round(float(lc.mean()), 1),
                         'lum_plate': round(float(back_l.mean()), 1),
                         'cr_vs_15px': None})
    # pick recipe: sigma 10, alpha .78 -> build a real pane png with crisp 1px border
    sig, al = 10, 0.78
    blur = np.asarray(im.filter(ImageFilter.GaussianBlur(sig))).astype(np.float32)
    comp = blur * (1 - al) + np.array([255.0, 246.0, 233.0], np.float32) * al
    pane = Image.fromarray(comp.clip(0, 255).astype(np.uint8)).crop((x0, y0, x1, y1))
    pane = pane.convert('RGBA')
    # crisp hairline: 1px #FBFFFE at .9 + inner top highlight 1px
    d = ImageDraw.Draw(pane)
    d.rectangle([0, 0, pane.width - 1, pane.height - 1], outline=(252, 250, 244, 230), width=1)
    d.line([1, 1, pane.width - 2, 1], fill=(255, 255, 255, 255), width=1)
    if True:
        raw = os.path.join(TMP, 'pane_baked.png')
        pane.save(raw)
        # also a 1:1 sharp-edged version WITHOUT the white alpha, to isolate edge measurement
    # edge sharpness: gradient across border of baked pane vs css backdrop-filter screenshot later
    ga = np.asarray(pane.convert('L')).astype(np.float32)
    edge = float(np.abs(ga[1, :] - ga[0, :]).mean())
    inner = float(np.abs(ga[2:-2, 2:-2] - ga[3:-1, 3:-1]).mean())
    return rows, {'sigma': sig, 'alpha': al, 'edge_dL': round(edge, 2), 'inner_grad': round(inner, 2),
                  'pane_png': os.path.join(TMP, 'pane_baked.png')}

EDGE_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:650px;overflow:hidden;background:#0d0f0e}
.photo{position:absolute;inset:0;background-image:url("plate.jpg");background-size:cover;background-position:center}
#live,#bake{position:absolute;width:320px;height:220px;border-radius:14px;
 border:1px solid rgba(252,250,244,.9);background:rgba(255,246,233,.78);box-sizing:border-box}
#live{left:140px;top:90px;backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px)}
#bake{left:140px;top:330px;background-image:url("pane_baked.png");background-size:100% 100%;
 border-radius:0}
</style></head><body><div class="photo"></div><div id="live"></div><div id="bake"></div></body></html>"""

def edge_measure():
    p = os.path.join(TMP, 'edge.html')
    with open(p, 'w', encoding='utf-8') as f:
        f.write(EDGE_PAGE)
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        pg = br.new_page(viewport={'width': 1000, 'height': 650}, device_scale_factor=1)
        pg.goto('file:///' + p.replace('\\', '/')); pg.wait_for_timeout(400)
        shot = os.path.join(TMP, 'edge.png'); pg.screenshot(path=shot); br.close()
    a = np.asarray(Image.open(shot).convert('L')).astype(np.float32)
    res = {}
    for name, y in (('live_backdrop', 90), ('baked_png', 330)):
        row = a[y, 140:460]
        inside = a[y + 6:y + 60, 150:450]
        outside = a[y - 12:y - 3, 150:450]
        res[name] = {'edgeStep_dL': round(float(abs(row[3] - row[0])), 1),
                     'inside_std': round(float(inside.std()), 2), 'outside_std': round(float(outside.std()), 2)}
    return res

# ------------------------------------------------------------- C magnet repeat
MAG_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#12100d}
.row{display:flex;gap:10px;padding:40px}
.magnet{padding:10px 20px;border:1px solid #6b6152;border-radius:999px}
.magnet-inner{will-change:transform;transition:transform .38s cubic-bezier(.34,1.56,.64,1);display:inline-block}
</style></head><body><div class="row">
__MAGS__
</div><script>__LOOP__</script><script>
const R=72, MAXD=5, items=[...document.querySelectorAll('.magnet')];
let mx=0,my=0,queued=false;
function step(){ queued=false; for(const m of items){ const r=m.getBoundingClientRect();
 const dx=mx-(r.left+r.width/2), dy=my-(r.top+r.height/2), d=Math.hypot(dx,dy);
 const k=d<R? (1-d/R):0, tx=(dx/(d||1))*MAXD*k, ty=(dy/(d||1))*MAXD*k;
 m.firstElementChild.style.transform='translate3d('+tx.toFixed(2)+'px,'+ty.toFixed(2)+'px,0)'; } }
document.addEventListener('pointermove', e=>{ mx=e.clientX; my=e.clientY; if(!queued){queued=true;requestAnimationFrame(step);} });
</script></body></html>"""

def magnet_repeat():
    out = []
    html = MAG_PAGE.replace('__MAGS__', ''.join('<div class="magnet"><span class="magnet-inner">%d</span></div>' % i for i in range(6))
                          ).replace('__LOOP__', LOOP)
    with open(os.path.join(TMP, 'magnet.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=False, args=['--disable-frame-rate-limit'])
        for run in range(5):
            pg = br.new_page(viewport={'width': 1000, 'height': 650}, device_scale_factor=1)
            pg.goto('file:///' + os.path.join(TMP, 'magnet.html').replace('\\', '/')); pg.wait_for_timeout(400)
            pg.evaluate(HARNESS)
            fr = pg.evaluate(r"""(n)=>new Promise(res=>{window.__f.length=0; let i=0;
              function step(){ const u=i/n; const e=new PointerEvent('pointermove',{clientX:200+700*Math.sin(u*6.283),
                clientY:200+300*Math.cos(u*6.283),bubbles:true}); document.dispatchEvent(e); i++;
                if(i<n) requestAnimationFrame(step); else setTimeout(()=>res({frames:window.__f.slice()}),120); }
              requestAnimationFrame(step); })""", 90)['frames']
            out.append(fstats(fr))
            pg.close()
        br.close()
    return out

# ------------------------------------------------------------- main
def per_page(fn, pages_spec):
    """pages_spec: list of (name, url, steps) ; steps = [(label, js, arg)]"""
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=False, args=['--disable-frame-rate-limit'])
        brh = pw.chromium.launch(headless=True)
        for headless, browser in ((False, br), (True, brh)):
            tag = 'headless' if headless else 'headed'
            for name, url, steps, rm in pages_spec:
                ctx = browser.new_context(viewport={'width': 1000, 'height': 650}, device_scale_factor=1,
                                          reduced_motion=rm)
                pg = ctx.new_page()
                pg.goto('file:///' + url.replace('\\', '/')); pg.wait_for_timeout(420)
                pg.evaluate(HARNESS)
                r = {}
                for label, js, arg in steps:
                    if arg is None: v = pg.evaluate(js)
                    else: v = pg.evaluate(js, arg)
                    if isinstance(v, dict) and 'frames' in v:
                        v = dict(fstats(v['frames']), gbcr=v.get('gbcr'), moves=v.get('moves'))
                    r[label] = v
                out['%s/%s' % (tag, name)] = r
                ctx.close()
        br.close(); brh.close()
    return out


def pA(A):
    print('=== A CURSOR ===')
    for k, v in A.items():
        if not isinstance(v, dict): continue
        d = v.get('drive', {}) or {}
        print('%-28s p50=%s p95=%s max=%s over17=%s gbcr=%s moves=%s pe_dot=%s curnone=%s' % (
            k, d.get('p50'), d.get('p95'), d.get('max'), d.get('over17'), d.get('gbcr'), d.get('moves'),
            (v.get('nohit_test') or {}).get('pe_dot'), str((v.get('nohit_test') or {}).get('curnone'))[:24]))
    print('touch-emulated:', json.dumps(A.get('touch-emulated', {})))

def pB(B):
    print('=== B BANDS ===')
    for k, v in B.items():
        a = (v.get('anim') or {})
        print('%-22s p50=%s p95=%s max=%s over17=%s fps=%s' % (k, a.get('p50'), a.get('p95'), a.get('max'), a.get('over17'), a.get('fps')))

def main():
    shutil_copy_plate = os.path.join(TMP, 'plate.jpg')
    if not os.path.exists(shutil_copy_plate):
        Image.open(PLATE).convert('RGB').resize((1000, 650), Image.LANCZOS).save(shutil_copy_plate, quality=88)
    # A. cursor
    cur = CUR_PAGE.replace('__LOOP__', LOOP)
    with open(os.path.join(TMP, 'cur.html'), 'w', encoding='utf-8') as f: f.write(cur)
    cur_specs = []
    for kind in ('svg-corner', 'canvas-trail', 'css-var-follow'):
        cur_specs.append((kind, os.path.join(TMP, 'cur.html'), [
            ('init', CUR_INIT, kind), ('drive', CUR_DRIVE, 90),
            ('nohit_test', r"""()=>{ const d=document.getElementById('dot'),r=document.getElementById('ring'),c=document.getElementById('cr');
              const cv=document.getElementById('cv');
              const at=(x,y)=>{const e=document.elementFromPoint(x,y); return e?e.tagName+'#'+(e.id||''):'none';};
              return {at_dot: (d.style.display!=='none')? at(500,300):'hidden',
                      at_ring: (r.style.display!=='none')? at(500,300):'hidden',
                      at_canvas: (cv.style.display!=='none')? at(500,300):'hidden',
                      pe_dot: getComputedStyle(d).pointerEvents, pe_canvas: getComputedStyle(cv).pointerEvents,
                      curnone: (()=>{document.body.dataset.cursor='on'; return getComputedStyle(document.querySelector('a')).cursor;})()}; }""", None),
            ('aria_focusable', r"""()=>{ const f=[...document.querySelectorAll('a,button')]; return {n:f.length,
              tabidx:f.map(e=>e.getAttribute('tabindex')||'auto'), cursorEls:(document.querySelectorAll('.corner,#dot,#ring,#cv').length)}; }""", None),
        ], 'no-preference'))
    cur_specs.append(('touch-fallback', os.path.join(TMP, 'cur.html'), [('probe', r"""()=>{ const m=window.matchMedia('(hover: hover) and (pointer: fine)');
       return {fine:m.matches, hover:window.matchMedia('(hover:hover)').matches, pointer:window.matchMedia('(pointer:fine)').matches,
       maxTouch: navigator.maxTouchPoints}; }""", None)], 'no-preference'))
    A = per_page(None, cur_specs)

    # touch context: emulate touch to prove FINE gate disables
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        pg = ctx.new_page(); pg.goto('file:///' + os.path.join(TMP, 'cur.html').replace('\\', '/'))
        A['touch-emulated'] = pg.evaluate(r"""()=>({fine:matchMedia('(hover: hover) and (pointer: fine)').matches,
          hover:matchMedia('(hover:hover)').matches, pointer:matchMedia('(pointer:fine)').matches,
          maxTouch:navigator.maxTouchPoints})""")
        br.close()

    pA(A)
    # B. bands
    bands_html = BAND_PAGE.replace('__BANDS__', BANDS).replace('__LOOP__', LOOP)
    with open(os.path.join(TMP, 'bands.html'), 'w', encoding='utf-8') as f: f.write(bands_html)
    B = per_page(None, [(b, os.path.join(TMP, 'bands.html'), [
        ('show', BAND_SHOW, b), ('anim', r"""([n,w])=>new Promise(res=>{const el=document.getElementById(w);window.__f.length=0;
            let i=0;function step(){const u=i/n; el.style.transform='translate3d('+(-24*u).toFixed(2)+'px,'+(10*u).toFixed(2)+'px,0) scale(1.03)';
              i++; if(i<n) requestAnimationFrame(step); else setTimeout(()=>res({frames:window.__f.slice()}),120);}
            requestAnimationFrame(step);})""", [90, b]),
        ('cost_once', r"""()=>{ const el=document.getElementById('css'); const t0=performance.now();
           el.style.display='none'; getComputedStyle(el).opacity; el.style.display='block'; getComputedStyle(el).opacity;
           return Math.round((performance.now()-t0)*100)/100; }""", None)], 'no-preference') for b in ('css', 'svg', 'bake')])

    pB(B)
    # D. bake recipe + edge
    rows, recipe = bake_recipe()
    EDGE = edge_measure()
    print('=== D BAKE ===')
    for r in rows: print('sigma=%-2d alpha=%s trans=%s lum_pane=%s plate=%s' % (r['sigma'], r['alpha'], r['transmission'], r['lum_pane'], r['lum_plate']))
    print('recipe', json.dumps({k: v for k, v in recipe.items() if k != 'pane_png'}))
    print('edge', json.dumps(EDGE))
    # pane_baked.png lives in tmp; referenced by edge.html
    C = magnet_repeat()
    print('=== C MAGNET 5 runs ===')
    for r in C: print('p95=%s max=%s over17=%s fps=%s' % (r.get('p95'), r.get('max'), r.get('over17'), r.get('fps')))

    out = {'cursor': A, 'bands': B, 'bake': {'grid': rows, 'recipe': recipe}, 'edge': EDGE, 'magnet_runs': C}
    with open(os.path.join(RES, 'misc.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)



if __name__ == '__main__':
    main()
