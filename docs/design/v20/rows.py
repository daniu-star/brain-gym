# -*- coding: utf-8 -*-
"""把 12 屏拼成四条像素版（行1 00/02/03/04，行2 05/08/11/13，行3 12/14/07，落地页单独）"""
import io, os
from PIL import Image

S = "shots"
def load(p):
    return Image.open(os.path.join(S, p + ".png")).convert("RGB")

ROWS = [
    ("row-row1.png", [("00-cover"), ("02-today"), ("03-trend"), ("04-evidence")]),
    ("row-row2.png", [("05-ai"), ("08-switch"), ("11-train"), ("13-nback")]),
    ("row-row3.png", [("12-flanker"), ("14-settle"), ("07-mobile")]),
]
os.makedirs("flat", exist_ok=True)
for out, pages in ROWS:
    ims = [load(p) for p in pages]
    h = max(i.height for i in ims)
    w = sum(i.width for i in ims)
    cv = Image.new("RGB", (w, h), (8, 7, 10))
    x = 0
    for i in ims:
        cv.paste(i, (x, 0)); x += i.width
    cv.save(os.path.join("flat", out), "PNG", optimize=True)
    print(out, cv.size)
im = load("01-landing")
im.save("flat/row-landing.png", "PNG", optimize=True)
print("row-landing.png", im.size)
