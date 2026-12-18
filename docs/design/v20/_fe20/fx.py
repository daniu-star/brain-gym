# -*- coding: utf-8 -*-
"""v18 six-effect frame-cost bench. ASCII console; JSON -> res/fx.json.
Usage: python fx.py [headless]
"""
import io, os, json, sys, statistics
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', '..', 'v18', 'out'))
HEADLESS = len(sys.argv) > 1 and sys.argv[1] == 'headless'

HARNESS = r"""
() => {
  if (window.__fx) return 'already';
  const S = window.__fx = { frames: [], lt: [], gbcr: 0, gcs: 0, t0: null };
  const raf = window.requestAnimationFrame.bind(window);
  function tick(t) { if (S.t0 == null) S.t0 = t; S.frames.push(performance.now()); raf(tick); }
  raf(tick);
  const P = Element.prototype.getBoundingClientRect;
  Element.prototype.getBoundingClientRect = function () { S.gbcr++; return P.call(this); };
  const G = window.getComputedStyle;
  window.getComputedStyle = function () { S.gcs++; return G.apply(window, arguments); };
  try { new PerformanceObserver(l => { for (const e of l.getEntries()) S.lt.push(e.duration); })
        .observe({ entryTypes: ['longtask'] }); } catch (e) {}
  return 'ok';
}
"""

DRIVE = r"""
(opts) => new Promise(res => {
  const S = window.__fx;
  const el = document.querySelector(opts.selector);
  if (!el) return res({err: 'no el ' + opts.selector});
  const n = opts.frames || 90;
  S.frames.length = 0; S.lt.length = 0; S.gbcr = 0; S.gcs = 0;
  const evs = [];
  let i = 0;
  const r0 = el.getBoundingClientRect();
  function step() {
    const u = i / n;
    const w = r0.width, h = r0.height;
    const x = r0.left + w * (0.08 + 0.84 * Math.abs(((u * 2) % 2) - 1));
    const y = r0.top + h * (0.12 + 0.76 * ((u * 3) % 1));
    const t = document.elementFromPoint(x, y) || el;
    const t0 = performance.now();
    if (opts.over) t.dispatchEvent(new PointerEvent('pointerover', {bubbles: true, clientX: x, clientY: y, pointerType: 'mouse'}));
    t.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, clientX: x, clientY: y, pointerType: 'mouse', isPrimary: true, buttons: 0}));
    const t1 = performance.now();
    evs.push(t1 - t0);
    i++;
    if (i < n) requestAnimationFrame(step);
    else res({ ev: evs, gbcr: S.gbcr, gcs: S.gcs, frames: S.frames.slice(), lt: S.lt.slice() });
  }
  requestAnimationFrame(step);
})
"""

IDLE = r"""
(ms) => new Promise(res => {
  const S = window.__fx; S.frames.length = 0; S.lt.length = 0; S.gbcr = 0; S.gcs = 0;
  setTimeout(() => res({ frames: S.frames.slice(), lt: S.lt.slice(), gbcr: S.gbcr }), ms);
})
"""

ENTER = r"""
(opts) => new Promise(res => {
  const S = window.__fx;
  const els = [...document.querySelectorAll(opts.selector)].slice(0, opts.max || 12);
  S.frames.length = 0; S.lt.length = 0; S.gbcr = 0; S.gcs = 0;
  const evs = []; let i = 0;
  const KIND = opts.kind || 'pointerenter';
  function step() {
    const el = els[i % els.length];
    const r = el.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const t0 = performance.now();
    el.dispatchEvent(new PointerEvent(KIND, {bubbles: KIND !== 'pointerenter', clientX: x, clientY: y, pointerType: 'mouse'}));
    const t1 = performance.now();
    evs.push(t1 - t0);
    i++;
    if (i < (opts.frames || 40)) requestAnimationFrame(step);
    else res({ ev: evs, gbcr: S.gbcr, gcs: S.gcs, frames: S.frames.slice(), lt: S.lt.slice() });
  }
  requestAnimationFrame(step);
})
"""

DROPDOWN = r"""
() => new Promise(res => {
  const t = document.querySelector('[data-menu]');
  const panel = document.getElementById(t.getAttribute('data-menu'));
  const S = window.__fx; S.gbcr = 0; S.gcs = 0;
  const r = t.getBoundingClientRect();
  const t0 = performance.now();
  t.dispatchEvent(new PointerEvent('pointerenter', {bubbles: false, clientX: r.left + 4, clientY: r.top + 4, pointerType: 'mouse'}));
  const open_ms = performance.now() - t0;
  const opened = panel.classList.contains('open');
  setTimeout(() => {
    const t1 = performance.now();
    t.dispatchEvent(new PointerEvent('pointerleave', {bubbles: false, clientX: 20, clientY: 880, pointerType: 'mouse'}));
    const leave_ms = performance.now() - t1;
    const closedStill = panel.classList.contains('open');
    setTimeout(() => res({open_ms, leave_ms, opened, closedStill, closed_after_120: panel.classList.contains('open'), gbcr: S.gbcr}),
              60);   // 60 < 200ms: must still be open
  }, 260);
})
"""

SCROLL = r"""
(opts) => new Promise(res => {
  const S = window.__fx; S.frames.length = 0; S.lt.length = 0; S.gbcr = 0; S.gcs = 0;
  const steps = opts.steps || 60;
  let i = 0;
  function step() {
    window.scrollBy(0, opts.dy || 12);
    i++;
    if (i < steps) requestAnimationFrame(step);
    else setTimeout(() => res({ frames: S.frames.slice(), gbcr: S.gbcr, gcs: S.gcs, lt: S.lt.slice() }), 120);
  }
  requestAnimationFrame(step);
})
"""

# naive rAF-scroll reveal: one getBoundingClientRect per candidate per scroll frame
NAIVE = r"""
() => {
  window.__naive = 0;
  const sel = '[data-reveal]';
  let raf = null;
  window.addEventListener('scroll', () => {
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = null;
      const els = document.querySelectorAll(sel);
      for (let k = 0; k < els.length; k++) {
        const r = els[k].getBoundingClientRect();
        if (r.top < innerHeight * 0.92 && r.bottom > 0) els[k].classList.add('is-in');
      }
      window.__naive++;
    });
  }, {passive: true});
  return 'naive on';
}
"""

CLONE = r"""
(n) => {
  const host = document.querySelector('[data-reveal]');
  if (!host) return 0;
  const parent = host.parentElement;
  for (let k = 0; k < n; k++) {
    const c = host.cloneNode(true);
    c.classList.remove('is-in');
    c.setAttribute('data-reveal', '');
    parent.appendChild(c);
  }
  return document.querySelectorAll('[data-reveal]').length;
}
"""


def pct(v, p):
    if not v:
        return None
    s = sorted(v)
    k = min(len(s) - 1, max(0, int(round((len(s) - 1) * p))))
    return round(s[k], 2)


def frames_stats(fr):
    d = [fr[i] - fr[i - 1] for i in range(1, len(fr))]
    d = [x for x in d if 0 < x < 500]
    if not d:
        return {}
    return {
        'n': len(d),
        'p50': pct(d, 0.50), 'p95': pct(d, 0.95), 'max': round(max(d), 2),
        'mean': round(statistics.fmean(d), 2),
        'over17': sum(1 for x in d if x > 16.9), 'over33': sum(1 for x in d if x > 33.0),
        'fps': round(1000.0 / statistics.fmean(d), 1),
    }


def ev_stats(ev):
    if not ev:
        return {}
    return {'n': len(ev), 'mean': round(statistics.fmean(ev), 3), 'p95': pct(ev, 0.95), 'max': round(max(ev), 2)}


def main():
    res = {'mode': 'headless' if HEADLESS else 'headed-gpu', 'pages': {}}
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=HEADLESS)
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)

        def page(name):
            pg = ctx.new_page()
            pg.goto('file:///' + os.path.join(OUT, name).replace('\\', '/'))
            pg.wait_for_timeout(650)
            pg.evaluate(HARNESS)
            return pg

        # ---- idle baseline
        pg = page('05-ai.html')
        res['idle_05ai'] = {'frames': frames_stats(pg.evaluate(IDLE, 2000)['frames'])}
        pg.close()

        # ---- 1 nameplate (pointerenter on [data-name] hosts)
        pg = page('02-today.html')
        r = pg.evaluate(ENTER, {'selector': '[data-name]', 'frames': 36, 'kind': 'pointerenter'})
        r2 = pg.evaluate(ENTER, {'selector': '[data-name]', 'frames': 36, 'kind': 'pointerleave'})
        res['nameplate'] = {'enter': ev_stats(r['ev']), 'leave': ev_stats(r2['ev']), 'frames': frames_stats(r['frames']),
                            'gbcr': r['gbcr'], 'gcs': r['gcs']}
        pg.close()

        # ---- 2 dropdown
        pg = page('02-today.html')
        res['dropdown'] = pg.evaluate(DROPDOWN)
        pg.close()

        # ---- 3 spotlight (05-ai has [data-spot])
        pg = page('05-ai.html')
        r = pg.evaluate(DRIVE, {'selector': '[data-spot] > *', 'frames': 90, 'over': True})
        if 'err' in r:
            r = pg.evaluate(DRIVE, {'selector': '[data-spot]', 'frames': 90, 'over': True})
        res['spotlight'] = {'ev': ev_stats(r.get('ev')), 'frames': frames_stats(r.get('frames', [])),
                            'gbcr': r.get('gbcr'), 'gcs': r.get('gcs'), 'lt': [round(x, 1) for x in r.get('lt', [])][:8]}
        pg.close()

        # ---- 4 tilt (11-train .tilt.card)
        pg = page('11-train.html')
        r = pg.evaluate(DRIVE, {'selector': '.tilt.card', 'frames': 90})
        res['tilt'] = {'ev': ev_stats(r['ev']), 'frames': frames_stats(r['frames']), 'gbcr': r['gbcr'],
                       'gcs': r['gcs'], 'lt': [round(x, 1) for x in r['lt']][:8]}
        pg.close()

        # ---- 5 magnet (01-landing .magnet; handler is on document)
        pg = page('01-landing.html')
        r = pg.evaluate(DRIVE, {'selector': '.magnet', 'frames': 90})
        res['magnet'] = {'ev': ev_stats(r['ev']), 'frames': frames_stats(r['frames']), 'gbcr': r['gbcr'],
                         'gcs': r['gcs'], 'lt': [round(x, 1) for x in r['lt']][:8]}
        pg.close()

        # ---- 6 reveal: IO (as shipped)
        pg = page('01-landing.html')
        res['reveal_io'] = pg.evaluate(SCROLL, {'steps': 60, 'dy': 14})
        res['reveal_io'] = {'frames': frames_stats(res['reveal_io']['frames']),
                            'gbcr': res['reveal_io']['gbcr'], 'lt': res['reveal_io']['lt']}
        pg.close()

        # ---- 7 reveal: naive rAF scroll, 4 elements
        pg = page('01-landing.html')
        pg.evaluate(NAIVE)
        r = pg.evaluate(SCROLL, {'steps': 60, 'dy': 14})
        res['reveal_naive4'] = {'frames': frames_stats(r['frames']), 'gbcr': r['gbcr'], 'gcs': r['gcs'],
                                'lt': [round(x, 1) for x in r['lt']][:8]}
        pg.close()

        # ---- 8 reveal: naive rAF scroll, 44 elements (stress: 10 screens worth)
        pg = page('01-landing.html')
        n = pg.evaluate(CLONE, 40)
        pg.evaluate(NAIVE)
        r = pg.evaluate(SCROLL, {'steps': 60, 'dy': 14})
        res['reveal_naive44'] = {'n': n, 'frames': frames_stats(r['frames']), 'gbcr': r['gbcr'],
                                 'gcs': r['gcs'], 'lt': [round(x, 1) for x in r['lt']][:8]}
        pg.close()

        b.close()
    for k, v in res.items():
        if isinstance(v, dict) and 'frames' in v:
            f = v['frames']
            print('%-16s %s' % (k, {kk: f[kk] for kk in ('p50', 'p95', 'max', 'over17', 'fps') if kk in f}))
        elif isinstance(v, dict):
            print('%-16s %s' % (k, json.dumps(v, ensure_ascii=True)[:260]))
    io.open(os.path.join(HERE, 'res', 'fx_%s.json' % res['mode']), 'w', encoding='utf-8').write(
        json.dumps(res, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
