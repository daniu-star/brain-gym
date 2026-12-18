# -*- coding: utf-8 -*-
"""v20 · 焦点审计：每屏「第一眼」与「第二等重焦点」的比值。
要求：两焦点比 >= 1.35（一屏只能有一个可命名焦点）。
输出 audit/focus.json，控制台只打 ASCII。
"""
import io, os, json, glob, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
AUD = os.path.join(ROOT, "audit")
os.makedirs(AUD, exist_ok=True)

JS = r"""
() => {
  const out = [];
  // 功能性元素不算「焦点」：刺激、键帽、进度点、脉冲点
  const FUNC = '[data-stim], .stim span, .keys .k, .keys .b, .dots, .dots .d, .stim, .grid, .tick, .live, .pulse, .cap';
  const walk = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return;
    if (el.closest(FUNC)) { for (const c of el.children) walk(c); return; }
    const hasOwnText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
    const r = el.getBoundingClientRect();
    if (hasOwnText && r.width > 0 && r.height > 0) {
      out.push({
        text: (el.textContent || '').trim().slice(0, 40),
        tag: el.tagName.toLowerCase(),
        fs: parseFloat(cs.fontSize),
        w: +r.width.toFixed(1), h: +r.height.toFixed(1),
        x: +r.x.toFixed(1), y: +r.y.toFixed(1),
        color: cs.color,
        serif: cs.fontFamily.indexOf('Serif') >= 0
      });
    }
    for (const c of el.children) walk(c);
  };
  walk(document.body);
  const root = document.body.firstElementChild;
  const rb = root ? root.getBoundingClientRect() : {width: innerWidth, height: innerHeight};
  return { nodes: out, w: Math.round(rb.width), h: Math.round(rb.height) };
}
"""

def lum(css):
    s = css.strip()
    if s.startswith("rgba") or s.startswith("rgb"):
        nums = s[s.index("(") + 1:s.index(")")].split(",")
        r, g, b = [float(v) for v in nums[:3]]
    else:
        return 128.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

rows = []
with sync_playwright() as p:
    br = p.chromium.launch()
    for f in sorted(glob.glob(os.path.join(OUT, "*.html"))):
        name = os.path.basename(f)[:-5]
        pg = br.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.goto("file:///" + f.replace("\\", "/"))
        pg.wait_for_timeout(700)
        data = pg.evaluate(JS)
        pg.close()
        nodes = data["nodes"]
        for n in nodes:
            n["lum"] = round(lum(n["color"]), 1)
            n["weight"] = round((n["fs"] ** 1.45) * ((n["w"] * n["h"]) ** 0.5) / 1000.0, 2)
        nodes.sort(key=lambda n: -n["weight"])
        top = nodes[:4]
        if len(nodes) >= 2:
            ratio = round(top[0]["weight"] / max(top[1]["weight"], 0.01), 2)
        else:
            ratio = 99.0
        rows.append({
            "page": name, "w": data["w"], "h": data["h"],
            "ratio": ratio,
            "focus": top[0] if top else None,
            "second": top[1] if len(top) > 1 else None,
            "top4": top,
            "n": len(nodes),
        })
    br.close()

json.dump(rows, io.open(os.path.join(AUD, "focus.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("%-13s %6s %6s %5s  %-26s %-26s" % ("page", "ratio", "nodes", "size", "focus", "second"))
for r in rows:
    f, s = r["focus"], r["second"]
    flag = "OK " if r["ratio"] >= 1.35 else "FAIL"
    print("%-13s %s %6.2f %6d %5s  %-26s %-26s" % (
        r["page"], flag, r["ratio"], r["n"],
        "%dpx" % f["fs"] if f else "-",
        (("%dpx " % f["fs"]) + f["text"][:16]) if f else "-",
        (("%dpx " % s["fs"]) + s["text"][:16]) if s else "-"))
print("FAIL count:", sum(1 for r in rows if r["ratio"] < 1.35))
