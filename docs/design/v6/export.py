"""按落位表导出显示尺寸：裁切(object-position) + 压到 KB 预算 + 2x。
输出 docs/design/v6/art/ui/ART-xx.jpg
"""
import os
from PIL import Image

G = "docs/design/v6/art/grade"; U = "docs/design/v6/art/ui"; os.makedirs(U, exist_ok=True)

# (art_id, src, out_w, out_h, focus_x, focus_y, budget_kb)
JOBS = [
 ("ART-01","V6-01",1440,1024,0.50,0.46,200),
 ("ART-02","V6-08", 976, 560,0.50,0.40, 48),
 ("ART-03","V6-16", 720, 480,0.50,0.62, 36),
 ("ART-04","V6-03", 840,1536,0.50,0.58,150),
 ("ART-05","V6-04", 236, 368,0.50,0.35, 24),
 ("ART-06","V6-05", 236, 368,0.50,0.35, 24),
 ("ART-07","V6-06", 236, 368,0.50,0.35, 24),
 ("ART-08","V6-07", 236, 368,0.50,0.35, 24),
 ("ART-09","V6-09", 992, 576,0.50,0.30, 56),
 ("ART-10","V6-10", 976, 544,0.50,0.50, 52),
 ("ART-11","V6-11", 784, 544,0.50,0.45, 44),
 ("ART-12","V6-14", 816, 736,0.50,0.40, 60),
 ("ART-13","V6-13", 780, 960,0.50,0.54, 72),
 ("ART-14","V6-12", 684, 304,0.50,0.50, 28),
 ("ART-15","V6-13", 736,1280,0.50,0.42, 96),
 ("ART-16","V6-15", 960, 416,0.50,0.50, 40),
 ("BG-EV", "V6-02",1440, 420,0.50,0.50, 90),
]

def crop_to(im, W, H, fx, fy):
    tr = W/H; sr = im.width/im.height
    if sr > tr:
        nw = int(round(im.height*tr)); x = int(round((im.width-nw)*fx))
        return im.crop((max(0,x), 0, max(0,x)+nw, im.height))
    nh = int(round(im.width/tr)); y = int(round((im.height-nh)*fy))
    return im.crop((0, max(0,y), im.width, max(0,y)+nh))

for aid, src, W, H, fx, fy, budget in JOBS:
    im = Image.open(os.path.join(G, src + ".jpg")).convert("RGB")
    im = crop_to(im, W, H, fx, fy).resize((W, H), Image.LANCZOS)
    out = os.path.join(U, aid + ".jpg")
    for q in (84, 80, 76, 72, 68, 64, 60):
        im.save(out, quality=q, optimize=True, progressive=True)
        if os.path.getsize(out)//1024 <= budget or q == 60: break
    kb = os.path.getsize(out)//1024
    flag = "" if kb <= budget else f"  !! over {budget}"
    print(f"{aid}  {W}x{H}  {kb:4d}KB (q{q}){flag}")
