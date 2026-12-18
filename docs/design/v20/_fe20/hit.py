# -*- coding: utf-8 -*-
"""Hit-box empirics: does tilt / magnet move the clickable region?
elementFromPoint grid sampling (2px), before vs after the visual transform.
"""
import io, os, json
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', '..', 'v18', 'out'))

GRID = r"""
(opts) => {
  const sel = opts.sel;
  const el = document.querySelector(sel);
  if (!el) return {err: 'no el'};
  const STEP = opts.step || 2;
  const rest = el.getBoundingClientRect();
  // union bbox: rest + generous margin for the moved quad
  const M = opts.margin || 24;
  const x0 = Math.floor(rest.left - M), y0 = Math.floor(rest.top - M);
  const x1 = Math.ceil(rest.right + M), y1 = Math.ceil(rest.bottom + M);
  const isHit = (x, y) => {
    const e = document.elementFromPoint(x, y);
    return !!(e && (e === el || el.contains(e)));
  };
  function scan() {
    let hit = 0, total = 0;
    const map = new Uint8Array(Math.ceil((x1 - x0) / STEP) * Math.ceil((y1 - y0) / STEP));
    let k = 0;
    for (let y = y0; y < y1; y += STEP) {
      for (let x = x0; x < x1; x += STEP) {
        const h = isHit(x, y) ? 1 : 0;
        map[k++] = h; hit += h; total++;
      }
    }
    return {map: Array.from(map), hit, total, w: Math.ceil((x1 - x0) / STEP), h: Math.ceil((y1 - y0) / STEP)};
  }
  return {rest: {l: rest.left, t: rest.top, w: rest.width, h: rest.height},
          x0, y0, STEP, A: scan()};
}
"""

RESCAN = r"""
(opts) => {
  const el = document.querySelector(opts.sel);
  const STEP = opts.STEP, x0 = opts.x0, y0 = opts.y0, x1 = x0 + opts.w * STEP, y1 = y0 + opts.h * STEP;
  const isHit = (x, y) => { const e = document.elementFromPoint(x, y); return !!(e && (e === el || el.contains(e))); };
  let hit = 0, total = 0; const map = new Uint8Array(opts.w * opts.h); let k = 0;
  for (let y = y0; y < y1; y += STEP) { for (let x = x0; x < x1; x += STEP) { const h = isHit(x, y) ? 1 : 0; map[k++] = h; hit += h; total++; } }
  return {map: Array.from(map), hit, total};
}
"""

COMPARE_JS = r"""
(arg) => {
  const [a, b, w] = arg;
  let both = 0, onlyA = 0, onlyB = 0, either = 0, n = a.length;
  let maxShift = 0, sumShift = 0, cols = 0;
  for (let i = 0; i < n; i++) {
    if (a[i] && b[i]) both++;
    else if (a[i] && !b[i]) onlyA++;
    else if (!a[i] && b[i]) onlyB++;
  }
  // per-row boundary shift
  for (let r = 0; r < Math.floor(n / w); r++) {
    const row = r * w;
    const firstA = a.slice(row, row + w).indexOf(1), firstB = b.slice(row, row + w).indexOf(1);
    if (firstA >= 0 && firstB >= 0) { const d = Math.abs(firstA - firstB); if (d > maxShift) maxShift = d; sumShift += d; cols++; }
    const lastA = a.slice(row, row + w).lastIndexOf(1), lastB = b.slice(row, row + w).lastIndexOf(1);
    if (lastA >= 0 && lastB >= 0) { const d = Math.abs(lastA - lastB); if (d > maxShift) maxShift = d; sumShift += d; cols++; }
  }
  return {onlyA, onlyB, both, union: both + onlyA + onlyB,
          losePct: +(100 * onlyA / Math.max(1, both + onlyA)).toFixed(2),
          gainPct: +(100 * onlyB / Math.max(1, both + onlyA)).toFixed(2),
          maxEdgeShiftPx: maxShift * 2, meanEdgeShiftPx: +(sumShift / Math.max(1, cols) * 2).toFixed(2)};
}
"""


def main():
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)

        # ---------- tilt ----------
        pg = br.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
        pg.goto('file:///' + os.path.join(OUT, '11-train.html').replace('\\', '/'))
        pg.wait_for_timeout(650)
        # freeze transitions so sampling is on a settled quad
        pg.add_style_tag(content='.tilt{transition:none !important}')
        info = pg.evaluate(GRID, {'sel': '.tilt.card', 'step': 2, 'margin': 28})
        # apply the same transform initTilt() writes at a corner (nx=+.5, ny=-.5 -> MAX)
        pg.evaluate("""() => { const c = document.querySelector('.tilt.card');
            c.style.transform = 'perspective(1100px) rotateY(1.8deg) rotateX(1.8deg) translateZ(0)';
            c.style.boxShadow = '0 18px 48px rgba(46,38,26,.09), 0 58px 120px rgba(46,38,26,.055)'; }""")
        pg.wait_for_timeout(120)
        live = pg.evaluate("()=>getComputedStyle(document.querySelector('.tilt.card')).transform")
        b = pg.evaluate(RESCAN, {'sel': '.tilt.card', 'STEP': info['STEP'], 'x0': info['x0'], 'y0': info['y0'],
                                 'w': info['A']['w'], 'h': info['A']['h']})
        cmp = pg.evaluate(COMPARE_JS, [info['A']['map'], b['map'], info['A']['w']])
        rt_after = pg.evaluate("()=>{const r=document.querySelector('.tilt.card').getBoundingClientRect();return {w:+r.width.toFixed(2),h:+r.height.toFixed(2)}}")
        out['tilt'] = {'rest_rect': info['rest'], 'matrix_live': live[:60],
                       'area_rest_px2': info['A']['hit'] * 4, 'area_tilted_px2': b['hit'] * 4,
                       'area_kept_pct': round(100.0 * b['hit'] / max(1, info['A']['hit']), 2),
                       'bbox_union_px2': info['A']['total'] * 4, 'vs': cmp, 'bbox_after': rt_after}
        pg.close()

        # ---------- magnet ----------
        pg = br.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
        pg.goto('file:///' + os.path.join(OUT, '01-landing.html').replace('\\', '/'))
        pg.wait_for_timeout(650)
        pg.add_style_tag(content='.magnet .magnet-inner{transition:none !important}')
        m = pg.evaluate("""() => { const c = document.querySelector('.magnet');
            const r = c.getBoundingClientRect(); const inn = c.querySelector('.magnet-inner');
            return {l: r.left, t: r.top, w: r.width, h: r.height, hasInner: !!inn,
                    inner: inn ? {l: inn.getBoundingClientRect().left, t: inn.getBoundingClientRect().top,
                                  w: inn.getBoundingClientRect().width, h: inn.getBoundingClientRect().height} : null}; }""")
        # max pull direction: +x/+y, magnitude 5px (MAXD), as initMagnet() writes on .magnet-inner
        pg.evaluate("""() => { const c = document.querySelector('.magnet');
            const inn = c.querySelector('.magnet-inner') || c.firstElementChild;
            inn.style.transform = 'translate3d(5px,5px,0)'; c.classList.add('is-pulling'); }""")
        pg.wait_for_timeout(100)
        m2 = pg.evaluate("""() => { const c = document.querySelector('.magnet');
            const r = c.getBoundingClientRect(); const inn = c.querySelector('.magnet-inner');
            const ri = inn ? inn.getBoundingClientRect() : null;
            return {rect: {l: r.left, t: r.top, w: r.width, h: r.height},
                    inner: ri ? {l: ri.left, t: ri.top, w: ri.width, h: ri.height} : null}; }""")
        # pixel-level: visible content pixels that are NOT clickable
        vis = pg.evaluate("""() => { const c = document.querySelector('.magnet');
            const inn = c.querySelector('.magnet-inner') || c.firstElementChild;
            const ri = inn.getBoundingClientRect(); const STEP = 1;
            let visible = 0, clickable = 0;
            for (let y = Math.floor(ri.top); y < Math.ceil(ri.bottom); y += STEP)
              for (let x = Math.floor(ri.left); x < Math.ceil(ri.right); x += STEP) {
                visible++;
                const e = document.elementFromPoint(x, y);
                if (e && (e === c || c.contains(e))) clickable++;
              }
            return {visible, clickable, missPct: +(100 * (visible - clickable) / Math.max(1, visible)).toFixed(2)};
        }""")
        out['magnet'] = {'rest': m, 'pulled': m2,
                         'hit_box_dx': round(m2['rect']['l'] - m['l'], 2),
                         'hit_box_dy': round(m2['rect']['t'] - m['t'], 2),
                         'inner_shift_px': round((m2['inner']['l'] - m['inner']['l']) if m['inner'] else 0, 2),
                         'visible_but_dead': vis}
        pg.close()
        br.close()
    print(json.dumps(out, ensure_ascii=True, indent=1)[:2200])
    io.open(os.path.join(HERE, 'res', 'hit.json'), 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
