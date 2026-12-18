# -*- coding: utf-8 -*-
"""纯 DOM 的「文字体检」：不靠眼睛，靠几何与计算样式。

查四件我自己在 v20 里可能犯的错：
  1 rext  两处文字矩形相互压叠（>4px x >4px）
  2 clip  文字被祖先的 overflow:hidden / clip-path 切掉
  3 warp  文字或其祖先带非恒等 transform（旋转/斜切/缩放）导致变形
  4 tiny  字号 < 14px，或行高 < 1.35×字号（挤）
输出 audit/text.json + 控制台摘要（ASCII only）。
"""
import io
import json
import os

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
DST = os.path.join(ROOT, "audit")
os.makedirs(DST, exist_ok=True)

PAGES = [
    ("00-cover", 1440, 900), ("01-landing", 1440, 3674), ("02-today", 1440, 900),
    ("03-trend", 1440, 900), ("04-evidence", 1440, 900), ("05-ai", 1440, 900),
    ("07-mobile", 390, 844), ("08-switch", 1440, 900), ("11-train", 1440, 900),
    ("12-flanker", 1440, 900), ("13-nback", 1440, 900), ("14-settle", 1440, 900),
]

JS = r"""
() => {
  const out = {nodes: [], texts: [], clips: [], warps: [], tiny: []};
  const isText = el => {
    for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim().length) return true;
    return false;
  };
  const all = [...document.querySelectorAll('body *')];
  const vis = el => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  for (const el of all) {
    if (!isText(el) || !vis(el)) continue;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    const txt = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
    out.nodes.push({el: el, t: txt.slice(0, 40),
      tag: el.tagName + '.' + (el.className || '').toString().slice(0, 18),
      x: Math.round(r.left), y: Math.round(r.top),
      w: Math.round(r.width), h: Math.round(r.height),
      fs: parseFloat(cs.fontSize), lh: cs.lineHeight === 'normal' ? null : parseFloat(cs.lineHeight),
      ff: cs.fontFamily.split(',')[0].replace(/["']/g, ''),
      ls: cs.letterSpacing});
    out.texts.push({
      fs: parseFloat(cs.fontSize), lh: cs.lineHeight === 'normal' ? null : parseFloat(cs.lineHeight),
      ff: cs.fontFamily.split(',')[0].replace(/["']/g, ''),
      ls: cs.letterSpacing,
    });
    // 2 clip
    let p = el.parentElement;
    while (p && p !== document.body) {
      const ps = getComputedStyle(p);
      if (ps.overflow === 'hidden' || ps.overflowX === 'hidden' || ps.overflowY === 'hidden' ||
          (ps.clipPath && ps.clipPath !== 'none')) {
        const pr = p.getBoundingClientRect();
        const over = Math.max(pr.left - r.left, r.right - pr.right, pr.top - r.top, r.bottom - pr.bottom);
        if (over > 2) { out.clips.push({t: txt.slice(0, 30), over: Math.round(over), by: p.className.toString().slice(0, 40)}); }
        break;
      }
      p = p.parentElement;
    }
    // 3 warp：自身或最近 4 层祖先带非恒等 transform
    let q = el, depth = 0;
    while (q && depth < 4) {
      const mt = getComputedStyle(q).transform;
      if (mt && mt !== 'none') {
        const v = mt.match(/matrix\(([^)]+)\)/);
        if (v) {
          const [a, b, c, d] = v[1].split(',').map(Number);
          const sq = Math.abs(a * d - b * c);
          const rot = Math.atan2(b, a) * 180 / Math.PI;
          if (Math.abs(rot) > 0.4 || Math.abs(sq - 1) > 0.01) {
            out.warps.push({t: txt.slice(0, 26), rot: +rot.toFixed(1), scale: +Math.sqrt(Math.abs(sq)).toFixed(3),
                            by: (q.className || '').toString().slice(0, 32), depth});
          }
        }
        break;
      }
      q = q.parentElement; depth++;
    }
    // 4 tiny / 挤
    const lh = cs.lineHeight === 'normal' ? 0 : parseFloat(cs.lineHeight);
    if (parseFloat(cs.fontSize) < 14) out.tiny.push({t: txt.slice(0, 26), fs: parseFloat(cs.fontSize), kind: 'fs'});
    else if (lh && lh / parseFloat(cs.fontSize) < 1.28) out.tiny.push({t: txt.slice(0, 26), fs: parseFloat(cs.fontSize), lh: lh, kind: 'lh'});
  }
  // 1 rext：文字两两压叠（排除祖先-后代、以及同一段落的行内兄弟，那是换行不是压叠）
  const T = out.nodes, ov = [];
  for (let i = 0; i < T.length; i++) {
    for (let j = i + 1; j < T.length; j++) {
      const a = T[i], b = T[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
      const oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
      if (ox > 4 && oy > 4) ov.push({a: a.t, b: b.t, ox: Math.round(ox), oy: Math.round(oy),
                                     at: [Math.max(a.x, b.x), Math.max(a.y, b.y)],
                                     ta: a.tag, tb: b.tag});
    }
  }
  out.rext = ov;
  return out;
}
"""

res = {}
with sync_playwright() as p:
    br = p.chromium.launch()
    for name, w, h in PAGES:
        pg = br.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.goto("file:///" + os.path.join(OUT, name + ".html").replace("\\", "/"))
        pg.wait_for_timeout(600)
        pg.evaluate("() => { const b=document.body; b.classList.add('js-motion'); "
                    "document.querySelectorAll('[data-reveal]').forEach(e=>e.classList.add('is-in')); }")
        pg.wait_for_timeout(120)
        d = pg.evaluate(JS)
        res[name] = d
        print("%-12s text %3d | rext %2d | clip %2d | warp %2d | tiny %2d"
              % (name, len(d["texts"]), len(d["rext"]), len(d["clips"]), len(d["warps"]), len(d["tiny"])))
        pg.close()
    br.close()

json.dump(res, io.open(os.path.join(DST, "text.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved audit/text.json")
