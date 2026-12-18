# -*- coding: utf-8 -*-
"""生成「一页式」可编辑稿：
   底图 composite（12 屏无文字底图按 4 行拼成 5760×6905）
   文字层 sheet.html（每段文字一个绝对定位 div，字体/字号/字重/色/行高/字距全部内联）"""
import io, os, json
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
PG = os.path.join(ROOT, "out_text")
BGD = os.path.join(ROOT, "flat", "bg")

ROW1 = ["00-cover", "02-today", "03-trend", "04-evidence"]
ROW2 = ["05-ai", "08-switch", "11-train", "13-nback"]
ROW3 = ["12-flanker", "14-settle", "07-mobile"]
LAND = ["01-landing"]

POS = {}
for i, p in enumerate(ROW1): POS[p] = (i * 1440, 0)
for i, p in enumerate(ROW2): POS[p] = (i * 1440, 1000)
for i, p in enumerate(ROW3): POS[p] = (i * 1440, 2000)
POS["01-landing"] = (0, 3000)
W, H = 5760, 6905

JS = """() => {
  const out = [];
  const walk = (el) => {
    for (const n of el.childNodes) {
      if (n.nodeType === 3) {
        const t = n.textContent.replace(/\\s+/g, ' ');
        const p = n.parentElement;
        if (!t.trim() || !p) continue;
        const r = p.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) continue;
        const s = getComputedStyle(p);
        out.push({
          t: t, x: r.left, y: r.top, w: r.width, h: r.height,
          ff: s.fontFamily, fs: s.fontSize, fw: s.fontWeight, lh: s.lineHeight,
          ls: s.letterSpacing, col: s.color, ta: s.textAlign,
          wm: s.writingMode, ws: s.whiteSpace
        });
      } else if (n.nodeType === 1 && !['SCRIPT','STYLE','SVG','IMG','VIDEO','CANVAS'].includes(n.tagName)) {
        walk(n);
      }
    }
  };
  walk(document.body);
  return out;
}"""

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

pieces = []
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for page, (ox, oy) in POS.items():
        vw, vh = (390, 844) if page == "07-mobile" else (1440, 900)
        if page == "01-landing": vh = 3905
        pg = br.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
        pg.goto("file:///" + os.path.join(PG, page + ".html").replace("\\", "/"))
        pg.wait_for_timeout(220)
        items = pg.evaluate(JS)
        for it in items:
            pieces.append(dict(it, x=round(it["x"] + ox, 2), y=round(it["y"] + oy, 2)))
        print(page, len(items))
        pg.close()
    br.close()

rows = []
for it in pieces:
    st = ("position:absolute;left:%.2fpx;top:%.2fpx;width:%.2fpx;"
          "font-family:%s;font-size:%s;font-weight:%s;line-height:%s;letter-spacing:%s;"
          "color:%s;text-align:%s;white-space:%s;writing-mode:%s;margin:0;padding:0;"
          % (it["x"], it["y"], it["w"] + 2, it["ff"].replace('"', "'"), it["fs"], it["fw"], it["lh"],
             it["ls"], it["col"], it["ta"], it["ws"], it["wm"]))
    rows.append('<div style="%s">%s</div>' % (st, esc(it["t"].strip())))

html = ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<style>html,body{margin:0;padding:0;background:transparent;}"
        "div{box-sizing:border-box;}</style></head><body>"
        "<div style='position:relative;width:%dpx;height:%dpx;'>%s</div>"
        "</body></html>" % (W, H, "".join(rows)))
io.open(os.path.join(ROOT, "flat", "sheet.html"), "w", encoding="utf-8").write(html)

# 分行输出（转换器对大画布不友好）
ROWS = [("row1", ROW1, 0, 5760, 900), ("row2", ROW2, 1000, 5760, 900),
        ("row3", ROW3, 2000, 1440 * 3, 900), ("land", LAND, 0, 1440, 3905)]
for name, pages, oy, w, h in ROWS:
    sel = [r for it, r in zip(pieces, rows) if oy <= it["y"] < oy + h and it["x"] < w]
    sub = [r.replace("top:%.2fpx" % (0), "top:0px") for r in sel]
    # 重算相对 top
    out = []
    for it in pieces:
        if oy <= it["y"] < oy + h and it["x"] < w:
            st = ("position:absolute;left:%.2fpx;top:%.2fpx;width:%.2fpx;"
                  "font-family:%s;font-size:%s;font-weight:%s;line-height:%s;letter-spacing:%s;"
                  "color:%s;text-align:%s;white-space:%s;writing-mode:%s;margin:0;padding:0;"
                  % (it["x"], it["y"] - oy, it["w"] + 2, it["ff"].replace('"', "'"),
                     it["fs"], it["fw"], it["lh"], it["ls"], it["col"], it["ta"],
                     it["ws"], it["wm"]))
            out.append('<div style="%s">%s</div>' % (st, esc(it["t"].strip())))
    hh = ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
          "<style>html,body{margin:0;padding:0;background:transparent;}div{box-sizing:border-box;}</style>"
          "</head><body><div style='position:relative;width:%dpx;height:%dpx;'>%s</div></body></html>"
          % (w, h, "".join(out)))
    io.open(os.path.join(ROOT, "flat", "sheet-%s.html" % name), "w", encoding="utf-8").write(hh)
    print("sheet-%s.html" % name, len(out), "nodes", len(hh), "bytes")
print("sheet.html", len(html), "bytes", len(rows), "text nodes")

# 底图 composite
cv = Image.new("RGB", (W, H), (8, 7, 10))
for page, (ox, oy) in POS.items():
    im = Image.open(os.path.join(BGD, page + ".png")).convert("RGB")
    cv.paste(im, (ox, oy))
cv.save(os.path.join(ROOT, "flat", "sheet-bg.jpg"), "JPEG", quality=84, optimize=True, progressive=True)
print("bg", cv.size, os.path.getsize(os.path.join(ROOT, "flat", "sheet-bg.jpg")))
