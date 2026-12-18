# -*- coding: utf-8 -*-
"""v18 per-effect main-thread budget via CDP Performance metrics + rAF frame deltas.
Attribution: ScriptDuration / RecalcStyleDuration / LayoutDuration / TaskDuration per frame.
Usage: python fx2.py [headless]
"""
import io, os, json, sys, statistics
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', '..', 'v18', 'out'))
HEADLESS = len(sys.argv) > 1 and sys.argv[1] == 'headless'

HARNESS = r"""
() => {
  if (window.__fx) return 'already';
  const S = window.__fx = { frames: [], lt: [], gbcr: 0, gcs: 0, t0: null, target: null };
  const raf = window.requestAnimationFrame.bind(window);
  function tick(t) { S.frames.push(performance.now()); raf(tick); }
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
  const S = window.__fx; S.frames.length = 0; S.lt.length = 0; S.gbcr = 0; S.gcs = 0;
  const el = document.querySelector(opts.selector);
  if (!el) return res({err: 'no el'});
  const n = opts.frames || 90, evs = [], marks = [];
  let i = 0;
  const r0 = el.getBoundingClientRect();
  function step() {
    const u = i / n;
    const x = r0.left + r0.width * (0.08 + 0.84 * Math.abs(((u * 2) % 2) - 1));
    const y = r0.top + r0.height * (0.12 + 0.76 * ((u * 3) % 1));
    const t = document.elementFromPoint(x, y) || el;
    const t0 = performance.now();
    if (opts.over) t.dispatchEvent(new PointerEvent('pointerover', {bubbles: true, clientX: x, clientY: y, pointerType: 'mouse'}));
    t.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, clientX: x, clientY: y, pointerType: 'mouse', isPrimary: true}));
    marks.push(performance.now());
    evs.push(performance.now() - t0);
    i++;
    if (i < n) requestAnimationFrame(step);
    else res({ ev: evs, gbcr: S.gbcr, gcs: S.gcs, frames: S.frames.slice(), lt: S.lt.slice() });
  }
  requestAnimationFrame(step);
})
"""

ENTER = r"""
(opts) => new Promise(res => {
  const S = window.__fx; S.frames.length = 0; S.gbcr = 0; S.gcs = 0;
  const els = [...document.querySelectorAll(opts.selector)].slice(0, opts.max || 12);
  const evs = []; let i = 0;
  function step() {
    const el = els[i % els.length];
    const r = el.getBoundingClientRect();
    const t0 = performance.now();
    el.dispatchEvent(new PointerEvent(opts.kind, {bubbles: opts.kind !== 'pointerenter',
      clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, pointerType: 'mouse'}));
    evs.push(performance.now() - t0);
    i++;
    if (i < (opts.frames || 30)) requestAnimationFrame(step); else res({ev: evs, gbcr: S.gbcr, gcs: S.gcs, frames: S.frames.slice()});
  }
  requestAnimationFrame(step);
})
"""

DROPDOWN = r"""
() => new Promise(res => {
  const t = document.querySelector('[data-menu]');
  const panel = document.getElementById(t.getAttribute('data-menu'));
  const S = window.__fx; S.gbcr = 0;
  const r = t.getBoundingClientRect();
  const t0 = performance.now();
  t.dispatchEvent(new PointerEvent('pointerenter', {bubbles: false, clientX: r.left + 4, clientY: r.top + 4, pointerType: 'mouse'}));
  const open_ms = performance.now() - t0;
  const opened = panel.classList.contains('open');
  setTimeout(() => {
    const t1 = performance.now();
    t.dispatchEvent(new PointerEvent('pointerleave', {bubbles: false, clientX: 20, clientY: 880, pointerType: 'mouse'}));
    const leave_ms = performance.now() - t1;
    setTimeout(() => res({open_ms, leave_ms, opened, open_after_60: panel.classList.contains('open'),
                          gbcr: S.gbcr}), 60);
  }, 240);
})
"""

SCROLL = r"""
(opts) => new Promise(res => {
  const S = window.__fx; S.frames.length = 0; S.gbcr = 0; S.gcs = 0;
  let i = 0;
  function step() { window.scrollBy(0, opts.dy || 14); i++; if (i < (opts.steps || 60)) requestAnimationFrame(step);
    else setTimeout(() => res({frames: S.frames.slice(), gbcr: S.gbcr, gcs: S.gcs}), 150); }
  requestAnimationFrame(step);
})
"""

NAIVE = r"""
() => { let raf = null;
  window.addEventListener('scroll', () => { if (raf) return;
    raf = requestAnimationFrame(() => { raf = null;
      const els = document.querySelectorAll('[data-reveal]');
      for (let k = 0; k < els.length; k++) { const r = els[k].getBoundingClientRect();
        if (r.top < innerHeight * 0.92 && r.bottom > 0) els[k].classList.add('is-in'); } });
  }, {passive: true}); return 'naive on'; }
"""

CLONE = r"""
(n) => { const host = document.querySelector('[data-reveal]'); if (!host) return 0;
  const parent = host.parentElement;
  for (let k = 0; k < n; k++) { const c = host.cloneNode(true); c.classList.remove('is-in');
    c.setAttribute('data-reveal', ''); parent.appendChild(c); }
  return document.querySelectorAll('[data-reveal]').length; }
"""

KEYS = ('ScriptDuration', 'RecalcStyleDuration', 'LayoutDuration', 'TaskDuration',
        'RecalcStyleCount', 'LayoutCount', 'JSHeapUsedSize')


def pct(v, p):
    if not v: return None
    s = sorted(v); k = min(len(s) - 1, max(0, int(round((len(s) - 1) * p))))
    return round(s[k], 2)


def fstats(fr):
    d = [fr[i] - fr[i - 1] for i in range(1, len(fr))]
    d = [x for x in d if 0 < x < 500]
    if not d: return {}
    return {'n': len(d), 'p50': pct(d, .5), 'p95': pct(d, .95), 'max': round(max(d), 2),
            'mean': round(statistics.fmean(d), 2), 'over17': sum(1 for x in d if x > 16.9),
            'over33': sum(1 for x in d if x > 33.0), 'fps': round(1000.0 / statistics.fmean(d), 1)}


def evstats(ev):
    if not ev: return {}
    return {'n': len(ev), 'mean': round(statistics.fmean(ev), 3), 'p95': pct(ev, .95), 'max': round(max(ev), 2)}


def metrics(cdp):
    m = cdp.send('Performance.getMetrics')
    return {x['name']: x['value'] for x in m['metrics'] if x['name'] in KEYS}


def run(cdp, pg, scenario, throttle):
    pg.evaluate(HARNESS)
    cdp.send('Emulation.setCPUThrottlingRate', {'rate': throttle})
    pg.wait_for_timeout(180)
    m0 = metrics(cdp)
    out = scenario(pg)
    m1 = metrics(cdp)
    d = {k: m1.get(k, 0) - m0.get(k, 0) for k in KEYS}
    nf = max(1, len((out.get('frames') or [])) - 1)
    rec = {
        'frames': fstats(out.get('frames') or []),
        'gbcr': out.get('gbcr'), 'gcs': out.get('gcs'),
        'script_ms_frame': round(d['ScriptDuration'] * 1000 / nf, 3),
        'style_ms_frame': round(d['RecalcStyleDuration'] * 1000 / nf, 3),
        'layout_ms_frame': round(d['LayoutDuration'] * 1000 / nf, 3),
        'task_ms_frame': round(d['TaskDuration'] * 1000 / nf, 3),
        'recalc': int(d['RecalcStyleCount']), 'layouts': int(d['LayoutCount']),
    }
    if 'ev' in out: rec['ev'] = evstats(out['ev'])
    for k in ('open_ms', 'leave_ms', 'opened', 'open_after_60'):
        if k in out: rec[k] = out[k]
    return rec


def main():
    S = {
        'idle': (lambda pg: (pg.wait_for_timeout(1500), {'frames': pg.evaluate("()=>window.__fx.frames.slice()"), 'gbcr': 0, 'gcs': 0})[1], '05-ai.html'),
        'nameplate_enter': (lambda pg: pg.evaluate(ENTER, {'selector': '[data-name]', 'frames': 30, 'kind': 'pointerenter'}), '02-today.html'),
        'dropdown': (lambda pg: pg.evaluate(DROPDOWN), '02-today.html'),
        'spotlight': (lambda pg: pg.evaluate(DRIVE, {'selector': '[data-spot] > *', 'frames': 90, 'over': True}), '05-ai.html'),
        'tilt': (lambda pg: pg.evaluate(DRIVE, {'selector': '.tilt.card', 'frames': 90}), '11-train.html'),
        'magnet': (lambda pg: pg.evaluate(DRIVE, {'selector': '.magnet', 'frames': 90}), '01-landing.html'),
        'reveal_io_scroll': (lambda pg: pg.evaluate(SCROLL, {'steps': 60, 'dy': 14}), '01-landing.html'),
        'reveal_naive4': (lambda pg: (pg.evaluate(NAIVE), pg.evaluate(SCROLL, {'steps': 60, 'dy': 14}))[1], '01-landing.html'),
        'reveal_naive44': (lambda pg: (pg.evaluate(CLONE, 40), pg.evaluate(NAIVE), pg.evaluate(SCROLL, {'steps': 60, 'dy': 14}))[2], '01-landing.html'),
    }
    res = {'mode': 'headless' if HEADLESS else 'headed-gpu', 'runs': {}}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=HEADLESS)
        for throttle in (1, 4):
            for key, (fn, pagefile) in S.items():
                ctx = br.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
                pg = ctx.new_page()
                pg.goto('file:///' + os.path.join(OUT, pagefile).replace('\\', '/'))
                pg.wait_for_timeout(650)
                cdp = ctx.new_cdp_session(pg)
                cdp.send('Performance.enable')
                try:
                    rec = run(cdp, pg, fn, throttle)
                except Exception as e:
                    rec = {'error': str(e)[:140]}
                res['runs']['%s@%dx' % (key, throttle)] = rec
                print('%-22s task=%6s script=%6s style=%6s layout=%6s recalc=%5s gbcr=%5s p95=%5s max=%6s' % (
                    key + '@' + str(throttle) + 'x', rec.get('task_ms_frame'), rec.get('script_ms_frame'),
                    rec.get('style_ms_frame'), rec.get('layout_ms_frame'), rec.get('recalc'),
                    rec.get('gbcr'), (rec.get('frames') or {}).get('p95'), (rec.get('frames') or {}).get('max')))
                ctx.close()
        br.close()
    io.open(os.path.join(HERE, 'res', 'fx2_%s.json' % res['mode']), 'w', encoding='utf-8').write(
        json.dumps(res, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
