#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v18 汇总：拼总览图 + 生成 index.html"""
import io, os, glob
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
SHOT = os.path.join(ROOT, "shots")

NAME = {
 "00-cover": ("封面", "Cover"),
 "01-landing": ("落地", "Landing"),
 "02-today": ("今天", "Today"),
 "03-trend": ("趋势", "Trend"),
 "04-evidence": ("依据", "Evidence"),
 "05-ai": ("解读", "AI Read"),
 "07-mobile": ("移动", "Mobile"),
 "08-switch": ("换挡", "Switch"),
 "11-train": ("训练台", "Train"),
 "12-flanker": ("Flanker", "Flanker"),
 "13-nback": ("n-back", "n-back"),
 "14-settle": ("结算", "Settle"),
 "15-effects": ("交互", "Interaction"),
}
ORDER = list(NAME.keys())

def montage():
    CW, PAD, GAP = 620, 56, 40
    ims = []
    for b in ORDER:
        p = os.path.join(SHOT, b + ".png")
        im = Image.open(p).convert("RGB")
        # 长页只取顶部 16:10 一段，避免总览图被一张长图拉高
        target_h = int(im.width * 10 / 16)
        if im.height > target_h:
            im = im.crop((0, 0, im.width, target_h))
        k = CW / im.width
        ims.append((b, im.resize((CW, int(im.height * k)), Image.LANCZOS)))
    rows = (len(ims) + 2) // 3
    ch = max(i.height for _, i in ims)
    W = PAD * 2 + CW * 3 + GAP * 2
    H = PAD * 2 + (ch + 26) * rows + GAP * (rows - 1)
    canvas = Image.new("RGB", (W, H), (233, 225, 206))
    d = ImageDraw.Draw(canvas)
    for idx, (b, im) in enumerate(ims):
        r, c = idx // 3, idx % 3
        x = PAD + c * (CW + GAP)
        y = PAD + r * (ch + 26 + GAP)
        canvas.paste(im, (x, y))
        d.rectangle([x, y, x + CW - 1, y + im.height - 1], outline=(196, 186, 164))
        d.text((x, y + im.height + 7), "%s  ·  %s" % (b.upper(), NAME[b][0]), fill=(96, 88, 74))
    out = os.path.join(SHOT, "_sheet.png")
    canvas.save(out)
    print("sheet", out, canvas.size)

def gallery():
    cards = "".join(
        '<a class="card" href="out/%s.html" target="_blank">'
        '<div class="shot"><img src="shots/%s.png" alt="%s" loading="lazy"></div>'
        '<div class="meta"><span class="n">%s</span><span class="t">%s</span><span class="e">%s</span></div></a>'
        % (b, b, NAME[b][0], b.split("-")[0], NAME[b][0], NAME[b][1])
        for b in ORDER
    )
    html = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>回神 Resnap · v18 十二屏</title>
<style>
:root{--paper:#F6F2E9;--ink:#171512;--ink3:#6B655A;--ink4:#736D61;--cin:#B0491D}
*{box-sizing:border-box}
body{margin:0;background:
 radial-gradient(74% 62% at 2% -8%, rgba(255,196,140,.46), rgba(255,224,190,.24) 30%, transparent 72%),
 radial-gradient(62% 56% at 98% 108%, rgba(78,100,90,.20), transparent 70%),
 linear-gradient(177deg,#FCF8F0,#F2ECDF);
 font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink)}
.wrap{max-width:1560px;margin:0 auto;padding:56px 40px 80px}
.head{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:1px solid rgba(31,29,24,.18);padding-bottom:18px}
h1{margin:0;font-family:"Noto Serif SC",serif;font-weight:600;font-size:48px;letter-spacing:.01em}
.k{font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:13px;letter-spacing:.12em;color:var(--ink4);text-transform:uppercase}
.sub{margin-top:14px;font-size:16px;line-height:1.7;color:var(--ink3);max-width:760px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:34px;margin-top:40px}
.card{text-decoration:none;color:inherit;display:block;transition:transform .35s cubic-bezier(.22,.61,.36,1)}
.card:hover{transform:translateY(-5px)}
.shot{position:relative;border-radius:16px;overflow:hidden;background:#EDE7D9;
 box-shadow:0 26px 44px -30px rgba(56,42,26,.45),inset 0 0 0 1px rgba(31,29,24,.10)}
.shot img{width:100%;display:block}
.meta{align-items:baseline;display:flex;gap:10px;margin-top:12px}
.meta .n{font-family:"IBM Plex Mono",monospace;font-size:13px;letter-spacing:.1em;color:var(--cin)}
.meta .t{font-family:"Noto Serif SC",serif;font-size:20px}
.meta .e{font-family:"IBM Plex Mono",monospace;font-size:13px;letter-spacing:.08em;color:var(--ink4);text-transform:uppercase;margin-left:auto}
</style></head><body><div class="wrap">
<div class="head"><div><span class="k">Resnap · Paper Edition · v18</span><h1>十二屏</h1></div>
<span class="k">1440 × 900</span></div>
<div class="sub">三层空间（深 / 中 / 亮）落地；正交边被手绘、斜切、撕边、倾斜印章打断；元素从 4 种扩到 9 种：文字、界格线、照片、图标、散点图、误差带、日历热力、手绘线、批注。</div>
<div class="grid">""" + cards + """</div></div></body></html>"""
    out = os.path.join(ROOT, "index.html")
    io.open(out, "w", encoding="utf-8").write(html)
    print("index", out, len(html))

if __name__ == "__main__":
    montage()
    gallery()
