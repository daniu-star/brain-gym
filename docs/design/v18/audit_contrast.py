# -*- coding: utf-8 -*-
"""Collect every text node's box + color + font-size from the built pages, then audit contrast."""
import io, json, os
from playwright.sync_api import sync_playwright
from PIL import Image
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'out')
SH = os.path.join(ROOT, 'shots')

JS = """
() => {
  const out = [];
  const walk = (el) => {
    for (const node of el.childNodes) {
      if (node.nodeType !== 3) { if (node.nodeType === 1) walk(node); continue; }
      const txt = node.textContent.trim();
      if (!txt) continue;
      const p = node.parentElement;
      if (!p) continue;
      const cs = getComputedStyle(p);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = (function(){
        const rg = document.createRange(); rg.selectNodeContents(node);
        return rg.getBoundingClientRect();
      })();
      if (!r.width || !r.height) continue;
      out.push({t: txt.slice(0, 40), x: r.x, y: r.y, w: r.width, h: r.height,
                c: cs.color, fs: parseFloat(cs.fontSize)});
    }
  };
  walk(document.body);
  return out;
};
"""

def lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

def L(rgb):
    r, g, b = [float(x) for x in rgb]
    return 0.2126 * lin(np.array(r)) + 0.7152 * lin(np.array(g)) + 0.0722 * lin(np.array(b))

def ratio(a, b):
    la, lb = float(L(a)), float(L(b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def parse(s):
    s = s.strip()
    if s[:3] in ('rgb',):
        v = [float(x) for x in s[s.find('(') + 1:s.rfind(')')].split(',')[:3]]
        return v
    if s[0] == '#':
        h = s[1:]
        if len(h) == 3: h = ''.join(c * 2 for c in h)
        return [int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)]
    return None

def main():
    pages = sorted([p for p in os.listdir(OUT) if p.endswith('.html')])
    bad = []
    total = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
        for p in pages:
            name = p[:-5]
            png = os.path.join(SH, name + '.png')
            if not os.path.exists(png):
                continue
            pg.goto('file:///' + os.path.join(OUT, p).replace('\\', '/'))
            pg.wait_for_timeout(400)
            texts = pg.evaluate(JS)
            img = Image.open(png).convert('RGB')
            W, H = img.size
            arr = np.asarray(img).astype(np.float32)
            for t in texts:
                col = parse(t['c'] or '')
                if col is None:
                    continue
                pad = 3
                x0, y0 = max(0, int(t['x']) - pad), max(0, int(t['y']) - pad)
                x1, y1 = min(W, int(t['x'] + t['w']) + pad), min(H, int(t['y'] + t['h']) + pad)
                if x1 - x0 < 3 or y1 - y0 < 3:
                    continue
                crop = arr[y0:y1, x0:x1].reshape(-1, 3)
                # 先剔除字形自身：与文字色接近的像素不是背景
                d = np.abs(crop - np.array(col, dtype=np.float32)).max(axis=1)
                keep = crop[d > 40]
                if len(keep) >= 12:
                    crop = keep
                if len(crop) < 12:
                    continue
                lum = crop[:, 0] * 0.299 + crop[:, 1] * 0.587 + crop[:, 2] * 0.114
                n = max(1, len(lum) // 8)
                lo = crop[np.argsort(lum)[:n]].mean(axis=0)
                hi = crop[np.argsort(lum)[-n:]].mean(axis=0)
                bg = hi if float(L(col)) < 0.2 else lo
                worst = ratio(col, bg)
                need = 3.0 if t['fs'] >= 20 else 4.5
                total += 1
                if worst < need:
                    bad.append((name, t['t'], round(t['fs'], 1), round(worst, 2), need,
                                t['c'], [int(v) for v in bg]))
        br.close()
    bad.sort(key=lambda r: r[3])
    with io.open(os.path.join(ROOT, 'audit', 'contrast.txt'), 'w', encoding='utf-8') as f:
        for r in bad:
            f.write('%-14s %-24s fs=%-5s ratio=%-6s need=%s color=%s bg=%s\n' % (r[0], r[1], r[2], r[3], r[4], r[5], r[6]))
    print('checked %d text nodes, below threshold %d' % (total, len(bad)))
    for r in bad[:30]:
        print('  %-12s fs=%-4s ratio=%-5s color=%s bg=%s' % (r[0], r[2], r[3], r[5], r[6]))

main()
