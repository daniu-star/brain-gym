# -*- coding: utf-8 -*-
"""重建 v20「一页式可编辑稿」的文本节点表。
   - 取块级元素的盒（left/top/width/height），内联子元素合并成一条
   - 全量属性：字号/字重/行高/字距/颜色/水平对齐/竖排/行数
   - 与已写入 Ardot 的 388 条按 (x,y) 对齐，标出差异
   输出 flat/nodes.json"""
import io, json, math, os, re
from playwright.sync_api import sync_playwright

ROOT = r"D:\健脑\docs\design\v20"
PG = os.path.join(ROOT, "out_text")
OUTJ = os.path.join(ROOT, "flat", "nodes.json")

ROW1 = ["00-cover", "02-today", "03-trend", "04-evidence"]
ROW2 = ["05-ai", "08-switch", "11-train", "13-nback"]
ROW3 = ["12-flanker", "14-settle", "07-mobile"]
LAND = ["01-landing"]
POS = {}
for i, p in enumerate(ROW1):
    POS[p] = (i * 1440, 0)
for i, p in enumerate(ROW2):
    POS[p] = (i * 1440, 1000)
for i, p in enumerate(ROW3):
    POS[p] = (i * 1440, 2000)
POS["01-landing"] = (0, 3000)
W, H = 5760, 6905

JS = r"""() => {
  const out = [];
  const INLINE = new Set(['SPAN','B','I','EM','STRONG','A','SMALL','SUP','SUB','U','S','MARK','CODE','BR','FONT']);
  const skip = new Set(['SCRIPT','STYLE','SVG','IMG','VIDEO','CANVAS','NOSCRIPT']);
  const fin = (v) => (typeof v === 'number' && isFinite(v)) ? v : 0;
  const walk = (el) => {
    for (const n of el.children) {
      if (skip.has(n.tagName)) continue;
      if (INLINE.has(n.tagName)) continue;
      const hasBlockChild = [...n.children].some(c => !INLINE.has(c.tagName) && !skip.has(c.tagName));
      const st = getComputedStyle(n);
      if (hasBlockChild) { walk(n); continue; }
      const txt = (n.innerText || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
      const r = n.getBoundingClientRect();
      if (!txt || fin(r.width) < 2 || fin(r.height) < 2) continue;
      const wm = st.writingMode || 'horizontal-tb';
      out.push({
        t: txt, x: fin(r.left), y: fin(r.top), w: fin(r.width), h: fin(r.height),
        ff: st.fontFamily, fs: parseFloat(st.fontSize) || 16,
        fw: st.fontWeight, lh: st.lineHeight,
        ls: st.letterSpacing, col: st.color,
        ta: st.textAlign, wm: wm,
        tag: n.tagName, cls: (n.className || '').toString().slice(0, 48),
        html: n.innerHTML.slice(0, 120)
      });
    }
  };
  walk(document.body);
  return out;
}"""

pieces = []
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for page, (ox, oy) in POS.items():
        vw, vh = (390, 844) if page == "07-mobile" else (1440, 900)
        if page == "01-landing":
            vh = 3905
        pg = br.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
        pg.goto("file:///" + os.path.join(PG, page + ".html").replace("\\", "/"))
        pg.wait_for_timeout(260)
        items = pg.evaluate(JS)
        for it in items:
            it["page"] = page
            it["x"] = round(it["x"] + ox, 2)
            it["y"] = round(it["y"] + oy, 2)
            pieces.append(it)
        print("%-12s %3d blocks" % (page, len(items)))
        pg.close()
    br.close()


def px(v, default=0.0):
    if v in (None, "normal", "auto"):
        return default
    m = re.match(r"(-?[\d.]+)px", str(v))
    return float(m.group(1)) if m else default


for it in pieces:
    fs = it["fs"]
    lh = px(it["lh"], round(fs * 1.5, 1))
    it["lh_px"] = lh
    it["ls_px"] = px(it["ls"], 0.0)
    it["lines"] = max(1, int(round(it["h"] / lh)))
    fw = str(it["fw"])
    it["bold"] = fw in ("600", "700", "800", "900", "bold")

def fam(it):
    ff = it["ff"]
    if "Plex Mono" in ff:
        return "IBM Plex Mono"
    if "Serif SC" in ff:
        return "Noto Serif SC"
    return "Noto Sans SC"

def style(it):
    fw = str(it["fw"])
    f = fam(it)
    if f == "Noto Serif SC":
        return {"600": "SemiBold", "500": "Medium", "700": "Bold"}.get(fw, "Regular")
    if f == "IBM Plex Mono":
        return {"400": "Regular", "500": "Medium", "600": "Semi Bold", "300": "Light"}.get(fw, "Regular")
    return {"300": "Light", "400": "Regular", "500": "Medium", "600": "SemiBold", "700": "Bold"}.get(fw, "Regular")

for it in pieces:
    it["family"] = fam(it)
    it["style"] = style(it)

# 与已写入的 388 条对齐
written = []
for i in range(1, 5):
    for line in io.open(os.path.join(ROOT, "flat", "op3_%d.txt" % i), encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        c = re.search(r'content:"(.*?)",fontSize:', line, re.S)
        num = lambda k: float(re.search(k + r":([-\d.]+)", line).group(1))
        written.append(dict(t=c.group(1) if c else "", x=num("x"), y=num("y"),
                            w=num("width"), fs=num("fontSize"), lh=num("lineHeight")))

import collections
pool = collections.defaultdict(list)
for i, wn in enumerate(written):
    pool[(round(wn["x"]), round(wn["y"]))].append(i)
used = set()
miss = 0
for it in pieces:
    k = (round(it["x"]), round(it["y"]))
    for kk in (k, (k[0] - 1, k[1]), (k[0] + 1, k[1]), (k[0], k[1] - 1), (k[0], k[1] + 1)):
        lst = pool.get(kk)
        if lst:
            it["wid"] = lst.pop(0)
            used.add(it["wid"])
            break
    else:
        miss += 1

multi = [p for p in pieces if p["lines"] > 1]
ta = collections.Counter(p["ta"] for p in pieces)
wm = collections.Counter(p["wm"] for p in pieces)
print("pieces %d  written %d  matched %d  unmatched-extract %d  unwritten %d"
      % (len(pieces), len(written), len(used), miss, len(written) - len(used)))
print("multi-line blocks:", len(multi))
print("textAlign:", dict(ta))
print("writingMode:", dict(wm))
print("families:", dict(collections.Counter(p["family"] for p in pieces)))
json.dump(pieces, io.open(OUTJ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("->", OUTJ)
