#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v16 构建：把 base.css 内联进每页，产出可直接上传 Ardot 的单文件 HTML，并渲染 PNG。"""
import io, os, re, sys, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "out")
SHOT = os.path.join(ROOT, "shots")
os.makedirs(OUT, exist_ok=True)
os.makedirs(SHOT, exist_ok=True)

with io.open(os.path.join(SRC, "base.css"), encoding="utf-8") as f:
    BASE = f.read()

V18 = io.open(os.path.join(SRC, "v18.css"), encoding="utf-8").read() if os.path.exists(os.path.join(SRC, "v18.css")) else ""
EXTRA = io.open(os.path.join(SRC, "extra.css"), encoding="utf-8").read() if os.path.exists(os.path.join(SRC, "extra.css")) else ""
MOTION_PATH = os.path.join(SRC, "motion.js")
MOTION = io.open(MOTION_PATH, encoding="utf-8").read() if os.path.exists(MOTION_PATH) else ""

def build():
    pages = sorted(glob.glob(os.path.join(SRC, "pages", "*.html")))
    out = []
    for p in pages:
        with io.open(p, encoding="utf-8") as f:
            html = f.read()
        html = html.replace("/*__BASE__*/", BASE + "\n" + V18 + "\n" + EXTRA)
        if MOTION and "</body>" in html:
            html = html.replace("</body>", "<script>\n" + MOTION + "\n</script>\n</body>")
        name = os.path.basename(p)
        dst = os.path.join(OUT, name)
        with io.open(dst, "w", encoding="utf-8") as f:
            f.write(html)
        out.append(dst)
        print("built", name, len(html), "bytes")
    return out

def shoot(files):
    from playwright.sync_api import sync_playwright
    js_box = """() => {
      const df = document.querySelector('[data-frame]');
      if (df) {
        const p = df.getAttribute('data-frame').split('x');
        return {w: parseInt(p[0]), h: parseInt(p[1])};
      }
      let best = null;
      for (const el of document.querySelectorAll('body > *')) {
        const r = el.getBoundingClientRect();
        if (r.width > 200) {
          if (!best || r.width > best.w) best = {w: Math.round(r.width), h: Math.round(r.height)};
        }
      }
      return best;
    }"""
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for f in files:
            name = os.path.splitext(os.path.basename(f))[0]
            pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            pg.goto("file:///" + f.replace("\\", "/"))
            pg.wait_for_timeout(700)
            box = pg.evaluate(js_box)
            if box and box["w"]:
                pg.set_viewport_size({"width": box["w"], "height": max(box["h"], 400)})
                pg.wait_for_timeout(250)
                h = pg.evaluate("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)")
                pg.set_viewport_size({"width": box["w"], "height": max(h, box["h"])})
            else:
                w = pg.evaluate("Math.max(document.body.scrollWidth, document.documentElement.scrollWidth)")
                h = pg.evaluate("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)")
                pg.set_viewport_size({"width": w, "height": h})
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(SHOT, name + ".png"))
            print("shot", name, pg.evaluate("document.documentElement.clientWidth"), "x",
                  pg.evaluate("document.documentElement.clientHeight"))
            pg.close()
        b.close()

if __name__ == "__main__":
    fs = build()
    if "--no-shot" not in sys.argv:
        shoot(fs)
