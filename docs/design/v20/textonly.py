# -*- coding: utf-8 -*-
"""从 out/*.html 生成「纯文字层」版本：去掉所有背景/阴影/边框/滤镜/SVG 装饰，
只留文字与排版，供 html_to_ardot 导入后叠在烘焙底图上。"""
import io, os, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "out")
DST = os.path.join(ROOT, "out_text")
os.makedirs(DST, exist_ok=True)

HIDE = """
<style id="textonly">
*, *::before, *::after {
  background-image: none !important;
  background-color: transparent !important;
  box-shadow: none !important;
  border-color: transparent !important;
  outline: none !important;
  text-shadow: none !important;
  filter: none !important;
  backdrop-filter: none !important;
  mix-blend-mode: normal !important;
}
svg, img, video, canvas { display: none !important; }
[data-reveal], [data-reveal].is-in { opacity: 1 !important; transform: none !important; }
.tilt, .tilt-inner, .magnet, .magnet-inner { transform: none !important; }
.grain, .spotlight, .shaft, .haze, .vig, .scrim, .veil, .grade, .desk, .pool, .catch, .plate { display: none !important; }
.nameplate, .dropdown, .crop { display: none !important; }
</style>
</head>"""

total = 0
for p in sorted(glob.glob(os.path.join(SRC, "*.html"))):
    html = io.open(p, encoding="utf-8").read()
    if "</head>" not in html:
        print("SKIP no head:", os.path.basename(p)); continue
    out = html.replace("</head>", HIDE, 1)
    q = os.path.join(DST, os.path.basename(p))
    io.open(q, "w", encoding="utf-8").write(out)
    total += 1
    print("%-24s %7d -> text-only" % (os.path.basename(p), len(out)))
print("done", total)
