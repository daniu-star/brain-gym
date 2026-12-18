# -*- coding: utf-8 -*-
"""C3：六种构图骨架（治「每页同质化」）"""
import base64, io, pathlib
import numpy as np
from PIL import Image, ImageFilter

D = pathlib.Path(__file__).parent
SRC = D.parent / "v6" / "art-sd"

CREAM = "#F2ECDE"
CREAM2 = "rgba(242,236,222,.86)"
CREAM3 = "rgba(236,231,219,.58)"

def tone(im, exp=1.34, bloom=0.17, vig_min=0.56, grain_s=0.010, seed=7):
    a = np.asarray(im, np.float32) / 255.0
    l = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    t = np.clip(l, 0, 1) ** exp
    warm = np.array([1.00, 0.80, 0.62]); cool = np.array([0.34, 0.52, 0.60])
    mix = t[..., None] * warm + (1 - t)[..., None] * cool
    out = mix * (t[..., None] ** 0.92) * 0.84 + np.array([0.055, 0.050, 0.062])
    # bloom
    hi = np.clip((t - 0.52) / 0.48, 0, 1)
    hb = Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(70))
    out = out + (np.asarray(hb, np.float32) / 255.0)[..., None] * 0.26
    # 左上光源
    H, W = out.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d2 = ((xx - W * 0.12) / (W * 0.55)) ** 2 + ((yy - H * 0.10) / (H * 0.55)) ** 2
    out = out + np.exp(-d2 * 2.1)[..., None] * 0.13
    # 晕影
    nx = (xx / W - 0.5) * 2; ny = (yy / H - 0.5) * 2
    vi = np.clip((nx * nx + ny * ny) / 2, 0, 1)
    out = out * (1 - (1 - vig_min) * vi ** 1.5)[..., None]
    # 颗粒（零均值，不要抬亮整张图）
    rng = np.random.default_rng(seed)
    g = rng.normal(0, grain_s, l.shape).astype(np.float32)
    out = out + g[..., None]
    return Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8))

def asset(src, box, size, q=82, **kw):
    im = Image.open(SRC / src).convert("RGB")
    im = im.crop(box).resize(size, Image.LANCZOS)
    im = tone(im, **kw)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=q, optimize=True)
    return base64.b64encode(buf.getvalue()).decode(), len(buf.getvalue()) // 1024

def small(src, box, size, q=76, **kw):
    return asset(src, box, size, q=q, **kw)

A = {}
A["p1"], k1 = asset("V6-01.jpg", (300, 60, 1740, 1084), (1440, 1024), q=66)      # 窗光全幅
A["p2"], k2 = asset("V6-09.jpg", (900, 0, 2340, 1025), (1440, 1024), q=66, vig_min=0.60)  # 水汽
A["p3"], k3 = asset("V6-01.jpg", (700, 500, 2140, 1524), (1440, 1024), q=62, exp=1.55, vig_min=0.44)  # 极暗
A["p5"], k5 = small("V6-09.jpg", (1150, 120, 1900, 1170), (300, 420), q=78)
A["m1"], m1 = small("V6-01.jpg", (700, 100, 1500, 1900), (320, 640), q=76)
A["m2"], m2 = small("V6-09.jpg", (1600, 60, 2400, 1860), (320, 640), q=76)
print("assets", {k: v for k, v in zip(["p1","p2","p3","p5","m1","m2"], [k1,k2,k3,k5,m1,m2])})

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{background:#0B0A0D}
body{font-family:"Noto Serif SC","Songti SC",serif;-webkit-font-smoothing:antialiased}
.pg{position:relative;width:1440px;height:1024px;overflow:hidden;background:#0B0A0D}
.ph{position:absolute;display:block}
.sans{font-family:"Noto Sans SC","PingFang SC",sans-serif}
.mono{font-family:"IBM Plex Mono",monospace}
.cr{color:__CREAM__}
.po{position:absolute}
.glass{position:absolute;overflow:hidden}
.glass .refr{position:absolute;filter:blur(24px) saturate(1.2);opacity:.5;transform:scale(1.04)}
.glass .tint{position:absolute;inset:0;background:linear-gradient(150deg,rgba(16,15,18,.42),rgba(16,15,18,.26) 48%,rgba(16,15,18,.40))}
.glass .et{position:absolute;left:0;top:0;height:1px;width:100%;background:linear-gradient(90deg,rgba(255,255,255,.30),rgba(255,255,255,.04))}
.glass .el{position:absolute;left:0;top:0;width:1px;height:100%;background:linear-gradient(180deg,rgba(255,255,255,.26),rgba(255,255,255,.02))}
.hl{position:absolute;height:5px;background:__LIME__;border-radius:2px}
"""

def page(inner, bg="#0B0A0D"):
    return f'<section class="pg" style="background:{bg}">{inner}</section>'

# ---------- P1 全幅出血 · 单句 ----------
p1 = page(f"""
<img class="ph" src="data:image/jpeg;base64,{A['p1']}" style="left:0;top:0;width:1440px;height:1024px">
<div class="po" style="left:0;top:0;width:1440px;height:1024px;
  background:linear-gradient(180deg,rgba(9,8,11,.66) 0%,rgba(9,8,11,.14) 20%,rgba(9,8,11,.34) 50%,rgba(9,8,11,.90) 76%,rgba(9,8,11,.96) 100%)"></div>
<div class="po" style="left:0;top:0;width:1440px;height:200px;background:linear-gradient(180deg,rgba(9,8,11,.62),rgba(9,8,11,.18) 58%,rgba(9,8,11,0))"></div>
<div class="po" style="left:44px;top:26px;width:520px;height:104px;background:radial-gradient(60% 72% at 26% 50%,rgba(9,8,11,.90),rgba(9,8,11,.44) 58%,rgba(9,8,11,0) 86%);filter:blur(10px)"></div>
<div class="po mono" style="left:96px;top:60px;font-size:11px;letter-spacing:.34em;color:rgba(248,244,234,.96)">回神 · RESNAP</div>
<div class="po mono" style="left:1178px;top:58px;font-size:13px;letter-spacing:.06em;color:{CREAM2}">免费测一次 →</div>
<div class="po cr" style="left:96px;top:566px;font-size:192px;line-height:1;letter-spacing:-.05em">雾会散。</div>
<div class="po sans" style="left:100px;top:800px;width:470px;font-size:26px;line-height:1.55;color:{CREAM2}">不承诺变聪明。<br>只承诺今天比昨天清醒一点。</div>
<div class="po mono" style="left:100px;top:938px;font-size:12px;letter-spacing:.10em;color:{CREAM3}">4 分钟 / 天 · 6 分钟基线 · 不用注册</div>
""")

# ---------- P2 对角错位 · 今天 ----------
p2 = page(f"""
<img class="ph" src="data:image/jpeg;base64,{A['p2']}" style="left:0;top:0;width:1440px;height:1024px">
<div class="po" style="left:-120px;top:392px;width:1700px;height:180px;transform:rotate(15deg);
  background:linear-gradient(90deg,transparent,rgba(255,150,95,.34) 42%,rgba(255,186,140,.12) 70%,transparent);
  filter:blur(46px);opacity:.40"></div>
<div class="po" style="left:0;top:0;width:1440px;height:1024px;
  background:linear-gradient(100deg,rgba(9,8,11,.86) 0%,rgba(9,8,11,.66) 24%,rgba(9,8,11,.20) 46%,rgba(9,8,11,0) 62%),linear-gradient(180deg,rgba(9,8,11,.55) 0%,rgba(9,8,11,.05) 26%,rgba(9,8,11,.30) 68%,rgba(9,8,11,.90) 96%)"></div>
<div class="po mono" style="left:96px;top:112px;font-size:11px;letter-spacing:.30em;color:{CREAM3}">此刻 · 14:10</div>
<div class="po cr" style="left:92px;top:150px;font-size:112px;line-height:1;letter-spacing:-.04em">偏涩</div>
<div class="po" style="left:58px;top:246px;width:520px;height:210px;background:radial-gradient(66% 58% at 28% 46%,rgba(9,8,11,.84),rgba(9,8,11,.36) 62%,rgba(9,8,11,0) 86%);filter:blur(14px)"></div>
<div class="po sans" style="left:96px;top:292px;width:330px;font-size:15px;line-height:1.7;color:rgba(246,241,230,.92)">比平时低一点。<br>今天练短一点。</div>
<div class="po" style="left:820px;top:132px;width:540px;height:300px;background:radial-gradient(64% 62% at 38% 46%,rgba(9,8,11,.92),rgba(9,8,11,.48) 60%,rgba(9,8,11,0) 86%);filter:blur(10px)"></div>
<div class="po mono" style="left:900px;top:214px;font-size:44px;letter-spacing:-.02em;color:{CREAM}">58–72</div>
<div class="po mono" style="left:902px;top:276px;font-size:11px;letter-spacing:.22em;color:{CREAM3}">记忆 · 区间</div>
<div class="mono po" style="left:900px;top:344px;font-size:13px;color:rgba(250,246,238,.97)">注意 46–61&nbsp;&nbsp;/&nbsp;&nbsp;速度 42–49</div>
<div class="glass" style="left:846px;top:596px;width:498px;height:340px;border-radius:46px 0 0 46px;
  box-shadow:0 60px 120px rgba(0,0,0,.46),inset 0 -60px 80px rgba(8,10,12,.26)">
  <img class="refr" src="data:image/jpeg;base64,{A['p2']}" style="left:-846px;top:-596px;width:1440px;height:1024px">
  <div class="tint"></div><div class="et"></div><div class="el"></div>
  <div style="position:absolute;left:0;top:0;width:100%;height:104px;background:linear-gradient(180deg,rgba(8,9,11,.42),rgba(8,9,11,0))"></div>
  <div class="mono" style="position:absolute;left:52px;top:44px;font-size:11px;letter-spacing:.24em;color:rgba(252,249,242,1)">今天三件</div>
  <div class="sans" style="position:absolute;left:52px;top:88px;width:290px;font-size:20px;line-height:2.15;color:{CREAM}">
    位置记忆 · 4 分钟<br>持续注意 · 5 分钟<br>任务切换 · 3 分钟</div>
  <div class="mono" style="position:absolute;left:52px;top:266px;font-size:12px;color:rgba(242,236,222,.80)">共 12 分钟 · 可换一批</div>
</div>
<div class="po" style="left:96px;top:842px;width:84px;height:5px;background:#D6F25F;border-radius:2px"></div>
<div class="po mono" style="left:96px;top:864px;font-size:17px;letter-spacing:.04em;color:{CREAM}">开始今日训练</div>
<div class="po mono" style="left:96px;top:902px;font-size:12px;color:rgba(236,231,219,.72)">睡眠 5.4h · 咖啡 2 杯 · 就寝 01:37</div>
""")

# ---------- P3 单点留白 · 结算 ----------
p3 = page(f"""
<img class="ph" src="data:image/jpeg;base64,{A['p3']}" style="left:0;top:0;width:1440px;height:1024px">
<div class="po" style="left:0;top:0;width:1440px;height:1024px;
  background:radial-gradient(60% 55% at 46% 46%,rgba(9,8,11,.10),rgba(9,8,11,.82) 78%)"></div>
<div class="po" style="left:474px;top:392px;width:9px;height:9px;border-radius:50%;background:#D6F25F;opacity:.92"></div>
<div class="po cr" style="left:140px;top:430px;font-size:98px;letter-spacing:-.03em;line-height:1">清了一次</div>
<div class="po sans" style="left:144px;top:562px;font-size:17px;color:{CREAM2}">+0.3 · 还在误差里</div>
<div class="po mono" style="left:144px;top:944px;font-size:11px;color:{CREAM3}">4 分 10 秒 · 3 件</div>
<div class="po mono" style="left:1206px;top:944px;font-size:11px;color:{CREAM3}">本周 3/3</div>
""")

# ---------- P4 纯图形 · 趋势 ----------
pts = []
import random
random.seed(4)
for i in range(31):
    x = 300 + i * 31
    y = 742 - i * 13.2 + random.uniform(-16, 16)
    pts.append((x, y))
d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#F2ECDE" opacity=".85"/>'
               for i, (x, y) in enumerate(pts) if i % 7 == 0)
p4 = page(f"""
<div class="po" style="left:0;top:0;width:1440px;height:1024px;
  background:radial-gradient(58% 60% at 62% 44%,rgba(60,74,82,.30),rgba(11,10,13,0) 72%)"></div>
<div class="po sans" style="left:96px;top:118px;width:290px;font-size:17px;line-height:1.75;color:{CREAM2}">30 天，抬了一点。<br>但还没超过误差。</div>
<div class="po mono" style="left:96px;top:238px;font-size:11px;letter-spacing:.14em;color:{CREAM3}">基线 58–72 → 现在 63–76</div>
<svg class="po" style="left:0;top:0" width="1440" height="1024" viewBox="0 0 1440 1024">
  <path d="{d}" fill="none" stroke="__CREAM__" stroke-opacity=".55" stroke-width="2.2"/>
  {dots}
</svg>
<div class="po mono" style="left:300px;top:790px;font-size:11px;color:rgba(244,239,228,.80)">01.05</div>
<div class="po mono" style="left:1148px;top:396px;font-size:11px;color:rgba(244,239,228,.80)">02.03</div>
<div class="po mono" style="left:1230px;top:952px;font-size:11px;color:rgba(244,239,228,.80)">睡眠 ≥7h 的 6 天，抬得更明显</div>
""")

# ---------- P5 不等宽网格 · 证据 ----------
rows = [("练两周就能见效", "待证"), ("熬夜之后更清醒", "有据"), ("变聪明", "不说"), ("能替代睡眠", "不说")]
rhtml = "".join(f'<div style="position:absolute;left:0;top:{i*74+0}px;width:520px;display:flex;justify-content:space-between;align-items:baseline">'
                f'<span class="sans" style="font-size:19px;color:{CREAM}">{t}</span>'
                f'<span class="mono" style="font-size:12px;color:{"#8FB086" if s=="有据" else ("#FF8F5A" if s=="待证" else CREAM3)}">{s}</span></div>'
                for i, (t, s) in enumerate(rows))
p5 = page(f"""
<img class="ph" src="data:image/jpeg;base64,{A['p5']}" style="left:632px;top:196px;width:300px;height:420px;filter:saturate(.92)">
<div class="po sans" style="left:88px;top:96px;font-size:64px;letter-spacing:-.02em;color:{CREAM}">哪些敢说。</div>
<div class="po" style="left:88px;top:214px;width:520px;height:1px;background:rgba(240,232,214,.20)"></div>
<div class="po" style="left:88px;top:258px;width:520px;height:296px">{rhtml}</div>
<div class="po sans" style="left:1016px;top:96px;width:330px;font-size:15px;line-height:1.95;color:{CREAM2}">每条都标了证据强度。<br>写不出出处的，我们就不写。</div>
<div class="po" style="left:88px;top:660px;width:520px;height:1px;background:rgba(240,232,214,.20)"></div>
<div class="po mono" style="left:88px;top:686px;font-size:13px;line-height:2.0;color:rgba(242,236,222,.78)">近迁移：稳（n≈40 研究）<br>远迁移：有争议<br>临床人群：证据更强</div>
<div class="po mono" style="left:1016px;top:952px;font-size:11px;color:{CREAM3}">研究记录见 /evidence</div>
""")

# ---------- P6 手机三屏 · 移动 ----------
def phone(b64, inner, x):
    return f"""<div class="glass po" style="left:{x}px;top:216px;width:320px;height:640px;border-radius:38px;
  box-shadow:0 50px 100px rgba(0,0,0,.5),inset 0 -50px 70px rgba(8,10,12,.28)">
  <img class="refr" src="data:image/jpeg;base64,{b64}" style="left:0;top:0;width:320px;height:640px">
  <div class="tint" style="background:linear-gradient(180deg,rgba(20,18,22,.66),rgba(20,18,22,.34) 42%,rgba(20,18,22,.80))"></div>
  <div class="et"></div>{inner}</div>"""

p6 = page(f"""
<div class="po mono" style="left:88px;top:112px;font-size:11px;letter-spacing:.26em;color:{CREAM3}">同一个产品 · 三种时刻</div>
{phone(A['m1'], '<div class="po mono" style="left:34px;top:40px;font-size:10px;letter-spacing:.22em;color:rgba(236,231,219,.55)">14:10</div><div class="po cr" style="left:30px;top:70px;font-size:64px;line-height:1;letter-spacing:-.04em">偏涩</div><div class="po sans" style="left:34px;top:158px;font-size:12px;color:rgba(246,241,230,.94)">今天练短一点</div><div class="po" style="left:34px;top:520px;width:252px;height:52px;border-radius:999px;background:#FF8F5A"></div><div class="po mono" style="left:34px;top:538px;width:252px;text-align:center;font-size:13px;color:#121114">开始</div>', 88)}
{phone(A['m2'], '<div class="po mono" style="left:34px;top:40px;font-size:10px;letter-spacing:.22em;color:rgba(236,231,219,.55)">训练 · 3/3</div><div style="position:absolute;left:34px;top:120px;width:0;height:0"><div style="position:absolute;left:126px;top:180px;width:8px;height:8px;border-radius:50%;background:#1F1D18"></div></div><div class="po sans" style="left:34px;top:470px;font-size:12px;line-height:1.8;color:rgba(246,241,230,.94)">轻触 F 或 J<br>跟着位置走</div>', 512)}
{phone(A['m2'], '<div class="po mono" style="left:30px;top:44px;font-size:10px;letter-spacing:.22em;color:rgba(236,231,219,.55)">第 12 天</div><div class="po cr" style="left:28px;top:72px;font-size:52px;line-height:1.12;letter-spacing:-.03em">清了一次</div><div class="po sans" style="left:32px;top:206px;font-size:12px;color:rgba(246,241,230,.94)">+0.3 · 还在误差里</div><div class="po" style="left:32px;top:560px;width:120px;height:4px;background:#D6F25F"></div>', 936)}
<div class="po mono" style="left:88px;top:952px;font-size:11px;letter-spacing:.06em;color:{CREAM3}">移动不是网页的缩小版：一屏一个决定，一个动作。</div>
""")

html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>Resnap · C3 构图</title>
<style>{CSS}</style></head><body>{p1}{p2}{p3}{p4}{p5}{p6}</body></html>"""
html = (html.replace("__CREAM__", CREAM).replace("__CREAM2__", CREAM2)
            .replace("__CREAM3__", CREAM3).replace("__LIME__", "#D6F25F"))
out = D / "style-c3.html"
out.write_text(html, encoding="utf-8")
print("wrote", out, len(html) // 1024, "KB")
