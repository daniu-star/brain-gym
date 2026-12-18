# -*- coding: utf-8 -*-
"""v16/out 12 屏无障碍与交互硬指标实测（Playwright + 真实 DOM/CSSOM，非正则猜测）。

用法:  python docs/design/v17/scripts/audit_12screens.py [--json out.json]
输出:  每屏一行 + 汇总；--json 落盘供评审引用。
测量口径全部写在 measure() 里，可复跑。
"""
import argparse
import glob
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
OUT = os.path.join(ROOT, "docs", "design", "v16", "out")

CJK = r"[\u4e00-\u9fff\u3400-\u4dbf]"

# 在页面内执行：所有度量都在浏览器真实布局下完成
MEASURE_JS = r"""
() => {
  const CJK = /[\u4e00-\u9fff\u3400-\u4dbf]/;
  const vis = el => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none') return false;
    if (parseFloat(s.opacity) === 0) return false;
    return true;
  };

  // ---------- 1. 交互元素与命中框 ----------
  const sel = 'a,button,[role="button"],input,select,textarea,[tabindex]:not([tabindex="-1"]),[onclick]';
  const inter = [...document.querySelectorAll(sel)];
  const anchors = [...document.querySelectorAll('a')];
  const buttons = [...document.querySelectorAll('button')];
  const hit = [];
  for (const el of inter) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 44 || r.height < 44) {
      hit.push({
        tag: el.tagName.toLowerCase(),
        cls: (el.className || '').toString().slice(0, 40),
        txt: (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 18),
        w: +r.width.toFixed(1), h: +r.height.toFixed(1)
      });
    }
  }

  // ---------- 2. CSSOM：:focus / reduced-motion / cursor / backdrop ----------
  let focusRules = 0, prmBlocks = 0, cursorRules = 0, backdropRules = 0,
      hoverRules = 0, willChangeRules = 0, transRules = 0, kfRules = 0;
  const walk = rules => {
    for (const r of rules) {
      let t = '';
      try { t = (r.cssText || '').toLowerCase(); } catch (e) { t = ''; }
      if (r.selectorText && /:focus/.test(r.selectorText)) focusRules++;
      if (r.selectorText && /:hover/.test(r.selectorText)) hoverRules++;
      if (r.selectorText && /:active/.test(r.selectorText)) { /* counted via t */ }
      if (/cursor\s*:/.test(t) && r.selectorText) cursorRules++;
      if (/backdrop-filter/.test(t)) backdropRules++;
      if (/will-change/.test(t)) willChangeRules++;
      if (/transition\s*:/.test(t) && r.selectorText) transRules++;
      if (r.type === CSSRule.KEYFRAMES_RULE) kfRules++;
      if (r.type === CSSRule.MEDIA_RULE) {
        if (/prefers-reduced-motion/.test(r.conditionText || '')) prmBlocks++;
        walk(r.cssRules);
      }
      if (r.cssRules) walk(r.cssRules);
    }
  };
  for (const sh of document.styleSheets) {
    try { walk(sh.cssRules); } catch (e) { /* file:// 同源，正常可读 */ }
  }

  // ---------- 3. aria ----------
  let ariaCount = 0;
  const ariaNames = {};
  for (const el of document.querySelectorAll('*')) {
    for (const a of el.attributes) {
      if (a.name.startsWith('aria-') || a.name === 'role') {
        ariaCount++;
        ariaNames[a.name] = (ariaNames[a.name] || 0) + 1;
      }
    }
  }

  // ---------- 4. 中文 <13px ----------
  const small = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = tw.nextNode())) {
    const txt = (node.nodeValue || '').trim();
    if (!txt || !CJK.test(txt)) continue;
    const p = node.parentElement;
    if (!p) continue;
    const s = getComputedStyle(p);
    if (s.display === 'none' || s.visibility === 'hidden') continue;
    const fs = parseFloat(s.fontSize);
    if (fs < 13) {
      small.push({ fs: +fs.toFixed(1), txt: txt.replace(/\s+/g, ' ').slice(0, 22),
                   cls: (p.className || '').toString().slice(0, 34) });
    }
  }

  // ---------- 5. 对比度（真实前景/背景） ----------
  const parse = c => {
    const m = c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x));
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lum = c => {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const over = (fg, bg) => ({
    r: fg.r * fg.a + bg.r * (1 - fg.a),
    g: fg.g * fg.a + bg.g * (1 - fg.a),
    b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1
  });
  const ratio = (a, b) => {
    const l1 = lum(a), l2 = lum(b);
    return +(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)).toFixed(2));
  };

  const bgOf = el => {
    // 向上找第一个不透明背景；遇到渐变/图片返回 {complex:true}
    let n = el, acc = null, complex = false;
    while (n && n !== document.documentElement) {
      const s = getComputedStyle(n);
      if (s.backgroundImage && s.backgroundImage !== 'none') complex = true;
      const c = parse(s.backgroundColor);
      if (c && c.a > 0) {
        acc = acc ? over(acc, c) : c;
        if (acc.a >= 0.999) return { c: acc, complex };
      }
      n = n.parentElement;
    }
    const body = parse(getComputedStyle(document.body).backgroundColor);
    const base = (body && body.a > 0) ? body : { r: 246, g: 242, b: 233, a: 1 };
    return { c: acc ? over(acc, base) : base, complex };
  };

  let minRatio = 99, minAt = null, complexCount = 0, textSamples = 0;
  const below45 = [];
  const tw2 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while ((node = tw2.nextNode())) {
    const txt = (node.nodeValue || '').trim();
    if (txt.length < 1) continue;
    const p = node.parentElement;
    if (!p || !vis(p)) continue;
    const s = getComputedStyle(p);
    const fg0 = parse(s.color);
    if (!fg0) continue;
    const bg = bgOf(p);
    if (bg.complex) { complexCount++; continue; }
    const fg = over(fg0, bg.c);
    const r = ratio(fg, bg.c);
    textSamples++;
    if (r < minRatio) {
      minRatio = r;
      minAt = { txt: txt.replace(/\s+/g, ' ').slice(0, 20), fs: parseFloat(s.fontSize),
                color: s.color, bg: `rgb(${bg.c.r | 0},${bg.c.g | 0},${bg.c.b | 0})`,
                cls: (p.className || '').toString().slice(0, 30) };
    }
    if (r < 4.5 && below45.length < 200) below45.push(r);
  }

  // ---------- 6. 计算样式层的动效面 ----------
  let backdropEls = 0, willChangeEls = 0, fixedEls = 0, cursorNoneEls = 0;
  for (const el of document.querySelectorAll('*')) {
    const s = getComputedStyle(el);
    if (s.backdropFilter && s.backdropFilter !== 'none') backdropEls++;
    if (s.willChange && s.willChange !== 'auto') willChangeEls++;
    if (s.position === 'fixed') fixedEls++;
    if (s.cursor === 'none') cursorNoneEls++;
  }

  // ---------- 7. 文本规模 ----------
  const allText = document.body.innerText || '';
  const cjkChars = (allText.match(/[\u4e00-\u9fff]/g) || []).length;
  const totalChars = allText.replace(/\s/g, '').length;

  return {
    anchors: anchors.length, buttons: buttons.length, interactive: inter.length,
    smallHit: hit.length, smallHitEx: hit.slice(0, 5),
    focusRules, prmBlocks, cursorRules, backdropRules, hoverRules,
    willChangeRules, transRules, kfRules,
    ariaCount, ariaNames,
    cjkSmall: small.length, cjkSmallEx: small.slice(0, 6),
    minRatio, minAt, below45: below45.length, complexCount, textSamples,
    backdropEls, willChangeEls, fixedEls, cursorNoneEls,
    cjkChars, totalChars,
    docW: document.documentElement.scrollWidth,
    docH: document.documentElement.scrollHeight,
    nodeCount: document.querySelectorAll('*').length
  };
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(OUT, "*.html")))
    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-device-scale-factor=1"])
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        for f in files:
            pg.goto("file:///" + f.replace("\\", "/"))
            pg.wait_for_timeout(320)  # 等字体与首帧
            d = pg.evaluate(MEASURE_JS)
            d["file"] = os.path.basename(f)
            rows.append(d)
            print(
                "%s | a=%2d btn=%d hit<44=%2d focus=%d prm=%d aria=%2d cjk<13=%2d "
                "minContrast=%5.2f | backdrop=%d willchange=%d fixed=%d nodes=%d"
                % (d["file"], d["anchors"], d["buttons"], d["smallHit"], d["focusRules"],
                   d["prmBlocks"], d["ariaCount"], d["cjkSmall"], d["minRatio"],
                   d["backdropEls"], d["willChangeEls"], d["fixedEls"], d["nodeCount"])
            )
        b.close()

    tot = lambda k: sum(r[k] for r in rows)
    print("-" * 100)
    print("TOTAL anchors=%d buttons=%d hit<44=%d focus=%d prm=%d aria=%d cjkSmall=%d "
          "hoverRules=%d cursorRules=%d backdropRules=%d willChangeRules=%d keyframes=%d"
          % (tot("anchors"), tot("buttons"), tot("smallHit"), tot("focusRules"), tot("prmBlocks"),
             tot("ariaCount"), tot("cjkSmall"), tot("hoverRules"), tot("cursorRules"),
             tot("backdropRules"), tot("willChangeRules"), tot("kfRules")))
    worst = min(rows, key=lambda r: r["minRatio"])
    print("MIN CONTRAST %s %.2f  %s" % (worst["file"], worst["minRatio"], json.dumps(worst["minAt"], ensure_ascii=False)))
    print("failing(<4.5) text nodes: %d / %d measured" % (tot("below45"), tot("textSamples")))

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
        print("json ->", args.json)


if __name__ == "__main__":
    main()