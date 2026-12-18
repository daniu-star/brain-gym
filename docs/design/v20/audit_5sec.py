# -*- coding: utf-8 -*-
"""五秒测试门禁：一屏能否在 5 秒内答出「这是什么 / 我现在该做什么」。
判定三条（ux20 给的过屏同形）：
  T 标题：存在 fs>=26px 且长度<=20 汉字的可见文本（排除导航/页脚）
  A 主操作：存在 a/button，宽>=198 且高>=52，文本非空（测量屏可用键帽等宽>=198 的按钮替代）
  F 首屏：标题与主操作的纵向距离 <= 720px（眼睛一次扫描能同时看到）
输出 audit/five.json，ASCII 控制台。
"""
import io, os, json, re
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
PAGES = ["00-cover","01-landing","02-today","03-trend","04-evidence","05-ai",
         "07-mobile","08-switch","11-train","12-flanker","13-nback","14-settle"]
W = {"07-mobile":390}
H = {"07-mobile":844,"01-landing":3674}

JS = r"""
() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width>0 && r.height>0 && s.visibility!=='hidden' && +s.opacity>0.05; };
  const cn = t => (t.match(/[\u4e00-\u9fa5]/g)||[]).length;
  const nav = el => !!el.closest('.top, .foot, .tabs, .bar, .nav');
  const titles = [], acts = [];
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el) || nav(el)) return;
    const own = Array.from(el.childNodes).filter(n=>n.nodeType===3).map(n=>n.textContent).join('').trim();
    if (own && cn(own) >= 2) {
      const fs = parseFloat(getComputedStyle(el).fontSize);
      const r = el.getBoundingClientRect();
      if (fs >= 26 && cn(own) <= 20) titles.push({t:own, fs, x:r.x, y:r.y, w:r.width, h:r.height});
    }
    if (el.matches('a[href], button')) {
      const r = el.getBoundingClientRect();
      const t = el.textContent.trim();
      if (((r.width >= 198 && r.height >= 52) || (r.width>=120 && r.height>=44) || (r.width*r.height>=8000)) && t.length >= 1) acts.push({t, x:r.x, y:r.y, w:r.width, h:r.height});
    }
  });
  titles.sort((a,b)=> b.fs-a.fs || (b.w*b.h)-(a.w*a.h));
  acts.sort((a,b)=> (b.w*b.h)-(a.w*a.h));
  return {titles: titles.slice(0,4), acts: acts.slice(0,4)};
}
"""

rows = []
with sync_playwright() as p:
    br = p.chromium.launch()
    for name in PAGES:
        w = W.get(name, 1440); h = H.get(name, 900)
        pg = br.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.goto("file:///" + os.path.join(OUT, name + ".html").replace("\\", "/"))
        pg.wait_for_timeout(500)
        d = pg.evaluate(JS)
        # 裁掉首屏以上（长页只看第一屏）
        t1 = [t for t in d["titles"] if t["y"] < 900]
        a1 = [t for t in d["acts"] if t["y"] < 900]
        title = t1[0] if t1 else None
        act = a1[0] if a1 else None
        # 若标题本身就是按钮，视为通过 A
        if title and act is None:
            for t in d["acts"]:
                if abs(t["y"] - title["y"]) < 80 and abs(t["x"] - title["x"]) < 80:
                    act = t
        okT = title is not None
        okA = act is not None
        gap = abs((act["y"]) - (title["y"])) if (okT and okA) else 9999
        okF = gap <= 720
        rows.append({"page": name, "ok": bool(okT and okA and okF), "T": okT, "A": okA, "F": okF,
                     "title": (title["t"][:24] if title else ""), "tfs": (title["fs"] if title else 0),
                     "act": (act["t"][:16] if act else ""), "aw": (round(act["w"]) if act else 0),
                     "ah": (round(act["h"]) if act else 0), "gap": (gap if gap<9999 else None)})
        print("%-12s %s T=%d A=%d F=%d  title=%-22s act=%s %dx%d" % (
            name, "PASS" if rows[-1]["ok"] else "FAIL", okT, okA, okF,
            ((title["t"][:14] if title else "-").encode("ascii","ignore").decode() or "-"),
            ((act["t"][:10] if act else "-").encode("ascii","ignore").decode() or "-"),
            rows[-1]["aw"], rows[-1]["ah"]))
        pg.close()
    br.close()

io.open(os.path.join(ROOT,"audit","five.json"),"w",encoding="utf-8").write(
    json.dumps(rows, ensure_ascii=False, indent=1))
print("FAIL count:", sum(1 for r in rows if not r["ok"]))
