#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v18 13-screen UX probe: 5-second test inputs, focus model, state coverage.
Writes UTF-8 JSON; prints ASCII only (GBK console).
"""
import io, json, os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V18 = r"D:/健脑/docs/design/v18/out"
OUT = os.path.join(ROOT, "_work", "probe1.json")

PAGES = [
    ("00-cover", 1440, 900), ("01-landing", 1440, 900), ("02-today", 1440, 900),
    ("03-trend", 1440, 900), ("04-evidence", 1440, 900), ("05-ai", 1440, 900),
    ("07-mobile", 390, 844), ("08-switch", 1440, 900), ("11-train", 1440, 900),
    ("12-flanker", 1440, 900), ("13-nback", 1440, 900), ("14-settle", 1440, 900),
    ("15-effects", 1440, 900),
]

JS_MEASURE = r"""
() => {
  const VW = innerWidth, VH = innerHeight;

  function parentVis(el) {
    let o = 1;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none') return 0;
      if (cs.visibility === 'hidden' || cs.visibility === 'collapse') return 0;
      const op = parseFloat(cs.opacity);
      if (!isNaN(op)) o *= op;
      if (o <= 0.02) return 0;
    }
    return o;
  }
  function clipRect(el) {
    let l = 0, t = 0, r = VW, b = VH;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      const ox = cs.overflowX, oy = cs.overflowY;
      if (/hidden|auto|scroll|clip/.test(ox) || /hidden|auto|scroll|clip/.test(oy)) {
        const q = n.getBoundingClientRect();
        l = Math.max(l, q.left); t = Math.max(t, q.top);
        r = Math.min(r, q.right); b = Math.min(b, q.bottom);
      }
    }
    return {l, t, r, b};
  }

  // ---- visible reading characters inside the first viewport ----
  let chars = 0, charsAria = 0, charsDoc = 0, nodesSeen = 0;
  const sample = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let nd;
  while ((nd = walker.nextNode())) {
    const s = nd.nodeValue;
    if (!s || !s.trim()) continue;
    const el = nd.parentElement;
    if (!el) continue;
    const total = s.replace(/\s+/g, '').length;
    if (!total) continue;
    charsDoc += total;
    if (!parentVis(el)) continue;
    const rg = document.createRange();
    rg.selectNodeContents(nd);
    const rects = Array.from(rg.getClientRects()).filter(q => q.width > 0.5 && q.height > 0.5);
    if (!rects.length) continue;
    const cr = clipRect(el);
    let area = 0, vis = 0;
    for (const q of rects) {
      area += q.width * q.height;
      const il = Math.max(q.left, cr.l), it = Math.max(q.top, cr.t);
      const ir = Math.min(q.right, cr.r), ib = Math.min(q.bottom, cr.b);
      if (ir > il && ib > it) vis += (ir - il) * (ib - it);
    }
    if (area <= 0 || vis <= 0) continue;
    nodesSeen++;
    const frac = Math.min(1, vis / area);
    const c = Math.round(total * frac);
    const hidden = el.closest('[aria-hidden="true"]');
    if (hidden) { charsAria += c; }
    else { chars += c; if (sample.length < 12) sample.push({t: s.trim().slice(0, 26), c: c}); }
  }

  // ---- tabbable ----
  function isTabbable(el) {
    if (el.disabled) return false;
    if (el.getAttribute('tabindex') === '-1') return false;
    if (el.tagName === 'A' && !el.hasAttribute('href')) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    if (cs.pointerEvents === 'none') { /* still focusable */ }
    if (!parentVis(el)) return false;
    const q = el.getBoundingClientRect();
    if (q.width < 1 || q.height < 1) return false;
    return true;
  }
  const SEL = 'a[href],button,input,select,textarea,[tabindex]';
  const all = Array.from(document.querySelectorAll(SEL));
  const tab = all.filter(isTabbable);
  const inView = tab.filter(el => {
    const q = el.getBoundingClientRect();
    return q.bottom > 0 && q.top < VH && q.right > 0 && q.left < VW;
  });

  // ---- clickable semantics ----
  function label(el) {
    return (el.getAttribute('aria-label') || el.innerText || el.textContent || '')
      .replace(/\s+/g, ' ').trim().slice(0, 30);
  }
  const anchors = Array.from(document.querySelectorAll('a[href]'));
  const buttons = Array.from(document.querySelectorAll('button'));
  const hrefs = {};
  anchors.forEach(a => { const h = a.getAttribute('href'); hrefs[h] = (hrefs[h] || 0) + 1; });
  const dead = anchors.filter(a => {
    const h = a.getAttribute('href');
    return h === '#' || h === '' || h === 'javascript:void(0)';
  });

  // primary action candidates: cinnabar filled / .btn-primary / .go
  const primSel = '.btn-primary,.go,.cta,[data-primary]';
  const prim = Array.from(document.querySelectorAll(primSel)).map(el => {
    const cs = getComputedStyle(el);
    const q = el.getBoundingClientRect();
    return {cls: el.className.toString().slice(0, 40), text: label(el),
            href: el.getAttribute('href') || null,
            bg: cs.backgroundColor, rect: [Math.round(q.left), Math.round(q.top), Math.round(q.width), Math.round(q.height)]};
  });

  // ---- reveal ----
  const rv = Array.from(document.querySelectorAll('[data-reveal]'));
  const rvInfo = rv.map(el => {
    const cs = getComputedStyle(el);
    const q = el.getBoundingClientRect();
    return {delay: el.getAttribute('data-delay'), op: cs.opacity, tr: cs.transform,
            inFold: q.top < VH * 0.92 && q.bottom > 0, top: Math.round(q.top), h: Math.round(q.height)};
  });

  // ---- dropdown / menu ----
  const dips = Array.from(document.querySelectorAll('.dropdown')).map(el => {
    const cs = getComputedStyle(el);
    const q = el.getBoundingClientRect();
    return {vis: cs.visibility, op: cs.opacity, links: el.querySelectorAll('a[href]').length,
            rect: [Math.round(q.left), Math.round(q.top), Math.round(q.width), Math.round(q.height)]};
  });

  // ---- contrast of in-viewport text (solid bg only) ----
  function lum(r, g, b) {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function parse(c) {
    const m = c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x));
    return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
  }
  function bgOf(el) {
    let img = false;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') img = true;
      const c = parse(cs.backgroundColor);
      if (c && c.a >= 0.92) return {c, img};
    }
    return {c: {r: 255, g: 255, b: 255, a: 1}, img};
  }
  let worst = null, checked = 0, overImg = 0, fails = 0;
  const seen = new Set();
  for (const el of document.querySelectorAll('h1,h2,h3,p,span,div,a,li,td,th,strong,em,b,i')) {
    if (el.children.length && el.childElementCount > 2) continue;
    const txt = (el.textContent || '').trim();
    if (txt.length < 2) continue;
    const q = el.getBoundingClientRect();
    if (q.bottom <= 0 || q.top >= VH || q.right <= 0 || q.left >= VW) continue;
    if (!parentVis(el)) continue;
    const cs = getComputedStyle(el);
    const fg = parse(cs.color);
    if (!fg) continue;
    const {c: bg, img} = bgOf(el);
    if (img) { overImg++; continue; }
    const L1 = lum(fg.r, fg.g, fg.b), L2 = lum(bg.r, bg.g, bg.b);
    const hi = Math.max(L1, L2), lo = Math.min(L1, L2);
    const ratio = (hi + 0.05) / (lo + 0.05);
    checked++;
    if (ratio < 4.5) fails++;
    const fs = parseFloat(cs.fontSize);
    const bold = parseInt(cs.fontWeight, 10) >= 700;
    const large = fs >= 24 || (fs >= 18.66 && bold);
    const need = large ? 3 : 4.5;
    if (ratio < need) {
      if (!worst || ratio < worst.ratio) {
        worst = {ratio: Math.round(ratio * 100) / 100, need: need, fs: fs,
                 color: cs.color, bg: `rgb(${bg.r},${bg.g},${bg.b})`, txt: txt.slice(0, 20)};
      }
    }
  }

  return {
    vw: VW, vh: VH, title: document.title,
    docH: Math.round(document.documentElement.scrollHeight),
    charsViewport: chars, charsAria: charsAria, charsDoc: charsDoc, textNodes: nodesSeen,
    sample: sample,
    tabbable: tab.length, tabbableInView: inView.length,
    tabList: tab.slice(0, 14).map(el => ({
      tag: el.tagName, cls: el.className.toString().slice(0, 34),
      txt: label(el), href: el.getAttribute('href'),
      rect: (q => [Math.round(q.left), Math.round(q.top), Math.round(q.width), Math.round(q.height)])(el.getBoundingClientRect())
    })),
    anchors: anchors.length, buttons: buttons.length, deadLinks: dead.length,
    hrefs: hrefs, prim: prim,
    reveal: rvInfo, dropdown: dips,
    magnet: document.querySelectorAll('.magnet').length,
    tilt: document.querySelectorAll('.tilt').length,
    measureAttr: document.body.hasAttribute('data-measure'),
    spotHost: !!document.querySelector('[data-spot]'),
    nameHosts: document.querySelectorAll('[data-name]').length,
    nameplateShown: !!document.querySelector('.nameplate.show'),
    contrast: {checked, overImg, fails, worst},
    reduceMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
    finePointer: matchMedia('(hover: hover) and (pointer: fine)').matches,
    cssFocusVisible: (() => {
      const out = [];
      for (const sheet of document.styleSheets) {
        try { for (const r of sheet.cssRules) {
          if (r.selectorText && /focus/.test(r.selectorText)) out.push(r.selectorText.slice(0, 90));
        } } catch (e) {}
      }
      return out;
    })()
  };
}
"""

JS_TAB = r"""
() => {
  const el = document.activeElement;
  if (!el || el === document.body) return {none: true, tag: 'BODY'};
  const cs = getComputedStyle(el);
  const af = getComputedStyle(el, '::after');
  const q = el.getBoundingClientRect();
  return {
    tag: el.tagName, cls: el.className.toString().slice(0, 34),
    txt: (el.getAttribute('aria-label') || el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 28),
    href: el.getAttribute('href'),
    outline: cs.outlineWidth + ' ' + cs.outlineStyle + ' ' + cs.outlineColor,
    outlineVisible: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 1,
    ringAfter: (af.boxShadow && af.boxShadow !== 'none') ? af.boxShadow.slice(0, 46) : null,
    inView: q.bottom > 0 && q.top < innerHeight && q.right > 0 && q.left < innerWidth,
    rect: [Math.round(q.left), Math.round(q.top), Math.round(q.width), Math.round(q.height)],
    focusVisible: el.matches(':focus-visible')
  };
}
"""


def run():
    res = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--force-color-profile=srgb"])
        for name, w, h in PAGES:
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
            url = "file:///" + V18.replace("\\", "/") + "/" + name + ".html"
            pg.goto(url, wait_until="load")
            pg.wait_for_timeout(260)
            m = pg.evaluate(JS_MEASURE)
            m["name"] = name
            m["jsErrors"] = errs
            # ---- tab walk ----
            pg.evaluate("() => { document.body.focus(); }")
            seq = []
            for i in range(14):
                pg.keyboard.press("Tab")
                pg.wait_for_timeout(35)
                seq.append(pg.evaluate(JS_TAB))
            m["tabSeq"] = seq
            # trap: consecutive identical element / focus reverts to body mid-run
            traps = []
            for i in range(1, len(seq)):
                a, b = seq[i - 1], seq[i]
                if a.get("none") and b.get("none"):
                    traps.append("stuck-body@%d" % i)
                elif not a.get("none") and not b.get("none") and a["tag"] == b["tag"] and a["cls"] == b["cls"] and a["txt"] == b["txt"]:
                    traps.append("stuck@%d" % i)
                elif b.get("none") and i > 0:
                    traps.append("escaped-to-body@%d" % i)
            m["traps"] = traps
            m["tabSteps"] = len([s for s in seq if not s.get("none")])
            m["ringCount"] = len([s for s in seq if s.get("outlineVisible")])
            m["offViewFocus"] = len([s for s in seq if not s.get("none") and not s.get("inView")])
            res.append(m)
            print("probed", name, "chars=%d tab=%d reveal=%d" % (m["charsViewport"], m["tabbable"], len(m["reveal"])))
            ctx.close()
        br.close()
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write(json.dumps(res, ensure_ascii=False, indent=1))
    print("wrote", OUT, len(res))


if __name__ == "__main__":
    run()
