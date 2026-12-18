# -*- coding: utf-8 -*-
"""v18 probe: hook counts + a11y counters per screen (ASCII console output)."""
import io, os, json, glob, re
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, '..', 'v18', 'out')
OUT = os.path.abspath(OUT)

JS = r"""
() => {
  const q = s => document.querySelectorAll(s).length;
  const cjk = /[\u4e00-\u9fff]/;
  let smallCjk = 0, smallCjkSamples = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const t = (n.nodeValue || '').trim();
    if (!t || !cjk.test(t)) continue;
    const el = n.parentElement; if (!el) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const fs = parseFloat(cs.fontSize);
    if (fs < 13) { smallCjk++; if (smallCjkSamples.length < 6) smallCjkSamples.push([fs, t.slice(0, 10)]); }
  }
  // hit boxes
  const clickable = [...document.querySelectorAll('a[href],button,[role="button"],.magnet,.cropable')];
  let small = 0, smallSamples = [];
  const boxes = [];
  for (const el of clickable) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    boxes.push([Math.round(r.width), Math.round(r.height)]);
    if (r.width < 44 || r.height < 44) { small++; if (smallSamples.length < 8) smallSamples.push([Math.round(r.width), Math.round(r.height), (el.textContent||'').trim().slice(0,8)]); }
  }
  const minBox = boxes.length ? Math.min(...boxes.map(b => Math.min(b[0], b[1]))) : -1;
  // aria attrs
  let aria = 0; const arNames = {};
  for (const el of document.querySelectorAll('*')) {
    for (const a of el.attributes) if (a.name.startsWith('aria-')) { aria++; arNames[a.name] = (arNames[a.name]||0)+1; }
  }
  // computed glass
  const bd = [...document.querySelectorAll('*')].filter(e => { const cs = getComputedStyle(e); return (cs.backdropFilter && cs.backdropFilter !== 'none') || (cs.webkitBackdropFilter && cs.webkitBackdropFilter !== 'none'); });
  return {
    name: location.pathname.split('/').pop(),
    dataName: q('[data-name]'), dataMenu: q('[data-menu]'), dataSpot: q('[data-spot]'),
    dataReveal: q('[data-reveal]'), tilt: q('.tilt'), magnet: q('.magnet'), crop: q('.crop'),
    a: q('a[href]'), button: q('button'), roleBtn: q('[role="button"]'), tabindex: q('[tabindex]'),
    glass: q('.glass'), glassBaked: q('.glass-baked'), bdActive: bd.length,
    bdSelectors: bd.slice(0,4).map(e => e.tagName.toLowerCase()+'.'+(e.className||'').toString().split(' ')[0]),
    aria: aria, ariaNames: arNames,
    smallCjk: smallCjk, smallCjkSamples: smallCjkSamples,
    clickable: clickable.length, smallHit: small, minBox: minBox, smallSamples: smallSamples,
    h1: q('h1'), lang: document.documentElement.lang, title: document.title
  };
}
"""

def main():
    pages = sorted(glob.glob(os.path.join(OUT, '*.html')))
    rows = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for f in pages:
            pg = b.new_page(viewport={'width': 1440, 'height': 900})
            pg.goto('file:///' + f.replace('\\', '/'))
            pg.wait_for_timeout(500)
            try:
                rows.append(pg.evaluate(JS))
            except Exception as e:
                rows.append({'name': os.path.basename(f), 'error': str(e)[:120]})
            pg.close()
        b.close()
    # css-level counts (inlined into out html, so count per page)
    css = {'media_rm': 0, 'focus_visible': 0, 'focus_any': 0, 'outline_none': 0, 'backdrop': 0, 'cursor': 0}
    for f in pages:
        s = io.open(f, encoding='utf-8').read()
        css['media_rm'] += len(re.findall(r'prefers-reduced-motion', s))
        css['focus_visible'] += len(re.findall(r':focus-visible', s))
        css['focus_any'] += len(re.findall(r':focus(?!-visible)', s))
        css['outline_none'] += len(re.findall(r'outline:\s*none', s))
        css['backdrop'] += len(re.findall(r'backdrop-filter', s))
        css['cursor'] += len(re.findall(r'cursor\s*:', s))
    data = {'pages': rows, 'cssPerPageSum': css}
    os.makedirs(os.path.dirname(os.path.abspath(__file__)) + os.sep + 'res', exist_ok=True)
    io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'res', 'probe.json'), 'w', encoding='utf-8').write(
        json.dumps(data, ensure_ascii=False, indent=1))
    for r in rows:
        print('%-14s dn=%d menu=%d spot=%d rev=%2d tilt=%d mag=%d crop=%3d a=%3d btn=%d glass=%d bd=%d smallCJK=%2d hit<44=%2d/%2d minbox=%d' % (
            r.get('name','?')[:14], r.get('dataName',0), r.get('dataMenu',0), r.get('dataSpot',0), r.get('dataReveal',0),
            r.get('tilt',0), r.get('magnet',0), r.get('crop',0), r.get('a',0), r.get('button',0), r.get('glass',0),
            r.get('bdActive',0), r.get('smallCjk',0), r.get('smallHit',0), r.get('clickable',0), r.get('minBox',-1)))
    print('CSS sums:', css)
    print('aria total:', sum(r.get('aria',0) for r in rows))

if __name__ == '__main__':
    main()
