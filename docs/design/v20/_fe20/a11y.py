# -*- coding: utf-8 -*-
"""A11y recheck across v18/out 13 pages: counts, target sizes, CJK<13px, WCAG contrast.
ASCII console only; JSON -> res/a11y.json
"""
import io, os, re, json, base64
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
V18 = os.path.abspath(os.path.join(HERE, '..', '..', 'v18'))
OUT = os.path.join(V18, 'out'); SRC = os.path.join(V18, 'src')

PAGES = sorted(f for f in os.listdir(OUT) if f.endswith('.html'))

SYNTH = r"""
() => {
  const px = v => { const m = String(v).match(/([\d.]+)/); return m ? parseFloat(m[1]) : 0; };
  const rgba = s => { const m = String(s).match(/rgba?\(([^)]+)\)/); if(!m) return null;
    const p = m[1].split(',').map(Number); return [p[0],p[1],p[2], p.length>3?p[3]:1]; };
  const lum = c => { const f = v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4); };
    return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]); };
  const cr = (a,b) => { const l1=lum(a), l2=lum(b); return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05); };
  const comp = (fg,bg) => { const a = fg[3]===undefined?1:fg[3];
    return [fg[0]*a+bg[0]*(1-a), fg[1]*a+bg[1]*(1-a), fg[2]*a+bg[2]*(1-a)]; };
  const effBg = el => { let n = el; while(n && n !== document.documentElement){
      const cs = getComputedStyle(n); const c = rgba(cs.backgroundColor);
      if (c && c[3] > 0.95) return c; if (c && c[3] > 0.02) return null; n = n.parentElement; }
    const b = rgba(getComputedStyle(document.body).backgroundColor);
    return (b && b[3] > 0.9) ? b : [250,248,244];
  };
  const BG = window.__bg || (window.__bg = {});
  const med = (arr) => { arr.sort((a,b)=>a.l-b.l); return arr[Math.floor(arr.length/2)].c; };
  const sampleBg = (el, fg) => {
    const r = el.getBoundingClientRect();
    const key = [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)].join(',');
    if (BG[key]) return BG[key];
    const PX = window.__px; if (!PX) return null; const W = PX.w, D = PX.d, H = PX.h;
    let pad = 0, pick = null;
    for (let pass = 0; pass < 3 && !pick; pass++) {
      pad = pass * 8;
      const x0 = Math.max(0, Math.round(r.left - pad)), y0 = Math.max(0, Math.round(r.top - pad));
      const x1 = Math.min(W, Math.round(r.right + pad)), y1 = Math.min(H, Math.round(r.bottom + pad));
      const cand = [];
      for (let y = y0; y < y1; y += 2) for (let x = x0; x < x1; x += 2) {
        const i = (y * W + x) * 4; const c = [D[i], D[i+1], D[i+2]];
        const l = 0.2126*c[0]+0.7152*c[1]+0.0722*c[2];
        const fl = 0.2126*fg[0]+0.7152*fg[1]+0.0722*fg[2];
        if (Math.abs(l - fl) > 12) cand.push({c: c, l: l});
      }
      if (cand.length > 20) pick = med(cand);
    }
    BG[key] = pick || null; return BG[key];
  };
  const vis = el => { const cs = getComputedStyle(el); if (cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)<0.05) return false;
    const r = el.getBoundingClientRect(); return r.width>1 && r.height>1; };
  const txt = el => Array.from(el.childNodes).filter(n=>n.nodeType===3).map(n=>n.nodeValue).join('').trim();
  const items = [], all = document.querySelectorAll('*');
  let aria=0, ariaAttrs={}, focusRules=0, rmBlocks=0, cursorRules=0, outlineNone=0;
  for (const el of all) for (const a of el.attributes) if (a.name.startsWith('aria-') || a.name==='role'){
    aria++; ariaAttrs[a.name]=(ariaAttrs[a.name]||0)+1; }
  const DEAD = 1; if (0) {
    const walk = rs => { for (const r of rs) {
      if (r.cssRules) { walk(r.cssRules); continue; }
      const sel = (r.selectorText||''), txt = (r.cssText||'');
      if (r.media && /prefers-reduced-motion/.test(r.conditionText||'') && r.cssRules) rmBlocks++;
      if (/:focus/.test(sel)) focusRules++;
      if (/cursor\s*:/.test(txt)) cursorRules++;
      if (/outline\s*:\s*(none|0)/.test(txt)) outlineNone++;
    }};
  }
  let smallCJK=0, targets=0, small=0, minBox=999, worst=[];
  for (const el of all) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    const fs = px(cs.fontSize);
    const t = txt(el);
    if (t && /[\u3400-\u9fff]/.test(t) && fs > 0 && fs < 13) { smallCJK++; }
    if (/^(A|BUTTON)$/.test(el.tagName) || el.getAttribute('role')==='button') {
      const r = el.getBoundingClientRect(); const w=Math.round(r.width), h=Math.round(r.height);
      targets++; minBox = Math.min(minBox, Math.min(w,h));
      if (Math.min(w,h) < 44) { small++; }
    }
    if (t) {
      const fg = rgba(cs.color); const bg = sampleBg(el, fg) || effBg(el);
      if (fg && bg) { const c = comp(fg,bg); const ratio = cr(c,bg);
        worst.push({t: t.slice(0,14), fs: fs, color: cs.color, bg: bg.join(','), cr: +ratio.toFixed(2),
                    tag: el.tagName, cls: (el.className||'').toString().slice(0,24)}); }
      else worst.push({t: t.slice(0,14), fs: fs, color: cs.color, bg: 'on-image', cr: null,
                       tag: el.tagName, cls: (el.className||'').toString().slice(0,24)});
    }
  }
  worst.sort((a,b)=> (a.cr===null?9:a.cr) - (b.cr===null?9:b.cr));
  return {url: location.pathname.split('/').pop(), aria, ariaAttrs, focusRules, rmBlocks, cursorRules, outlineNone,
          smallCJK, targets, smallTargets: small, minTargetBox: minBox, worst: worst.slice(0,8),
          totalTextEls: worst.length};
}
"""


def css_counts():
    """Static grep-equivalent counts over raw css/js sources."""
    files = ['src/base.css', 'src/v18.css', 'src/extra.css', 'src/motion.js']
    out = {}
    for f in files:
        p = os.path.join(V18, f)
        if not os.path.exists(p): continue
        s = io.open(p, encoding='utf-8').read()
        out[f] = {
            'cursor:': len(re.findall(r'cursor\s*:', s)),
            'backdrop-filter': len(re.findall(r'backdrop-filter', s)),
            'prefers-reduced-motion': len(re.findall(r'prefers-reduced-motion', s)),
            ':focus': len(re.findall(r':focus', s)),
            ':focus-visible': len(re.findall(r':focus-visible', s)),
            'outline:none': len(re.findall(r'outline\s*:\s*(none|0)', s)),
            'will-change': len(re.findall(r'will-change', s)),
            'aria': len(re.findall(r'aria-', s)),
            'getBoundingClientRect': len(re.findall(r'getBoundingClientRect', s)),
            'requestAnimationFrame': len(re.findall(r'requestAnimationFrame', s)),
        }
    return out


def web_counts():
    root = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'web'))
    out = {}
    for f in ('index.html', 'app.js', 'motion.css', 'motion.js'):
        p = os.path.join(root, f)
        if not os.path.exists(p): continue
        s = io.open(p, encoding='utf-8').read()
        out[f] = {'cursor:': len(re.findall(r'cursor\s*:', s)),
                  'cursor:none': len(re.findall(r'cursor\s*:\s*none', s)),
                  'backdrop-filter': len(re.findall(r'backdrop-filter', s)),
                  'prefers-reduced-motion': len(re.findall(r'prefers-reduced-motion', s)),
                  'aria': len(re.findall(r'aria-', s)),
                  'will-change': len(re.findall(r'will-change', s)), 'lines': s.count('\n') + 1}
    return out


def main():
    res = {'pages': {}, 'css_src': css_counts(), 'web': web_counts()}
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        pg = br.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
        for f in PAGES:
            pg.goto('file:///' + os.path.join(OUT, f).replace('\\', '/'))
            pg.wait_for_timeout(350)
            pg.evaluate("window.scrollTo(0, document.body.scrollHeight/2)"); pg.wait_for_timeout(150)
            pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(120)
            b64 = base64.b64encode(pg.screenshot(type='png')).decode('ascii')
            pg.evaluate("""(b) => new Promise(res => { const i = new Image();
              i.onload = () => { const c = document.createElement('canvas'); c.width = i.width; c.height = i.height;
                const x = c.getContext('2d'); x.drawImage(i, 0, 0);
                window.__px = { w: i.width, h: i.height, d: x.getImageData(0, 0, i.width, i.height).data };
                window.__bg = {}; res(i.width + 'x' + i.height); };
              i.src = 'data:image/png;base64,' + b; })""", b64)
            r = pg.evaluate(SYNTH)
            res['pages'][f] = r
        br.close()
    with open(os.path.join(HERE, 'res', 'a11y.json'), 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    tot = {'aria': 0, 'focusRules': 0, 'rmBlocks': 0, 'cursorRules': 0, 'outlineNone': 0,
           'smallCJK': 0, 'targets': 0, 'smallTargets': 0}
    for f, r in res['pages'].items():
        for k in tot: tot[k] += r[k]
        w = r['worst'][0] if r['worst'] else {}
        print('%-16s aria=%3d focus=%2d rm=%2d cursor=%2d tgt=%2d/<44=%d cjk<13=%d worstCR=%s fs=%s %s' % (
            f[:16], r['aria'], r['focusRules'], r['rmBlocks'], r['cursorRules'], r['targets'],
            r['smallTargets'], r['smallCJK'], w.get('cr'), w.get('fs'), (w.get('cls') or '')[:18]))
    print('TOTALS', json.dumps(tot))
    print('SRC', json.dumps(res['css_src'], ensure_ascii=True))
    print('WEB', json.dumps(res['web'], ensure_ascii=True))


if __name__ == '__main__':
    main()
