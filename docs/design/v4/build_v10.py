# -*- coding: utf-8 -*-
"""回神 Resnap · v10
修正 v9 的三个问题：①左右「拼接感」（灰渐变）②双重心 ③玻璃太假。
做法：整屏满幅照片 + 照片上盖一整块真实玻璃（blur 40 / saturate 1.15 / 暗化渐变），
使 UI 与照片处在同一个空间里；一个屏幕只留一个视觉焦点。
"""
import base64, io, os
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ART = r"D:\健脑\docs\design\v6\art-sd"
OUT = r"D:\健脑\docs\design\html-v10"
os.makedirs(OUT, exist_ok=True)

CANVAS = "#0E0D11"
INK = "#F6F0E4"
DIM = "#C2BAAC"
MUTE = "#A79F91"
CORAL = "#FF8F5A"
LIME = "#D6F25F"
MOSS = "#8FB086"
RED = "#E4736B"
RULE = "rgba(246,240,228,.14)"


def photo(name, w, h, bias=(0.5, 0.5), q=84, dim=0.0, mono=False):
    im = Image.open(os.path.join(ART, name)).convert("RGB")
    s = max(w / im.width, h / im.height)
    nw, nh = max(w, int(im.width * s)), max(h, int(im.height * s))
    im = im.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * bias[0]); y = int((nh - h) * bias[1])
    im = im.crop((x, y, x + w, y + h))
    if dim:
        im = ImageEnhance.Brightness(im).enhance(1 - dim)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def glassify(im, x_split, feather=180, blur=30, dark=0.26, veil=(255, 246, 236, 20), side="right"):
    """右侧做成真实磨砂玻璃：模糊 + 压暗 + 极淡奶白veil，左缘羽化过渡。"""
    w, h = im.size
    blurred = im.filter(ImageFilter.GaussianBlur(blur))
    blurred = ImageEnhance.Brightness(blurred).enhance(1 - dark)
    xx = np.arange(w, dtype=np.float32)
    if side == "right":
        t = np.clip((xx - (x_split - feather / 2)) / feather, 0, 1)
    else:
        t = np.clip(((x_split + feather / 2) - xx) / feather, 0, 1)
    m = (t * t * (3 - 2 * t))[None, :, None]
    a = np.asarray(im, np.float32)
    b = np.asarray(blurred, np.float32)
    out = a * (1 - m) + b * m
    veil_a = (m[..., 0] * (veil[3] / 255.0))[..., None]
    out = out * (1 - veil_a) + np.array(veil[:3], np.float32) * veil_a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def glassify_rect(im, box, blur=38, dark=0.16, veil=(255, 246, 236, 26), radius=30, soft=44, sheen=0.10):
    """在矩形（圆角）区域内做真实磨砂玻璃：模糊 + 轻微压暗 + 奶白veil + 2px亮边。"""
    from PIL import ImageDraw
    w, h = im.size
    x0, y0, x1, y1 = box
    blurred = im.filter(ImageFilter.GaussianBlur(blur))
    blurred = ImageEnhance.Brightness(blurred).enhance(1 - dark)
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(soft))
    mm = np.asarray(mask, np.float32)[..., None] / 255.0
    a = np.asarray(im, np.float32)
    b = np.asarray(blurred, np.float32)
    out = a * (1 - mm) + b * mm
    veil_a = mm * (veil[3] / 255.0)
    out = out * (1 - veil_a) + np.array(veil[:3], np.float32) * veil_a
    edge = np.asarray(mask.filter(ImageFilter.GaussianBlur(1.6)), np.float32)[..., None] / 255.0
    inner = np.asarray(mask.filter(ImageFilter.GaussianBlur(3.0)), np.float32)[..., None] / 255.0
    rim = np.clip(edge - np.asarray(mask, np.float32)[..., None] / 255.0, 0, 1) * 0.0
    out = out + (edge - inner) * 190.0  # 亮边
    if sheen:
        yy, xx2 = np.mgrid[0:h, 0:w]
        diag = ((xx2 - x0) / max(1, (x1 - x0)) * 0.55 + (yy - y0) / max(1, (y1 - y0)) * 0.45)
        sh = np.clip(1 - diag, 0, 1) ** 2 * sheen
        sh = sh[..., None] * mm
        out = out * (1 - sh) + np.array([255, 246, 236], np.float32) * sh
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def photo_glass_rect(name, w, h, bias, box, dim=0.0, q=84, **kw):
    im = Image.open(os.path.join(ART, name)).convert("RGB")
    s_ = max(w / im.width, h / im.height)
    nw, nh = max(w, int(im.width * s_)), max(h, int(im.height * s_))
    im = im.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * bias[0]); y = int((nh - h) * bias[1])
    im = im.crop((x, y, x + w, y + h))
    if dim:
        im = ImageEnhance.Brightness(im).enhance(1 - dim)
    im = glassify_rect(im, box, **kw)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def photo_glass(name, w, h, bias, x_split, dim=0.0, q=84, **kw):
    im = Image.open(os.path.join(ART, name)).convert("RGB")
    s_ = max(w / im.width, h / im.height)
    nw, nh = max(w, int(im.width * s_)), max(h, int(im.height * s_))
    im = im.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * bias[0]); y = int((nh - h) * bias[1])
    im = im.crop((x, y, x + w, y + h))
    if dim:
        im = ImageEnhance.Brightness(im).enhance(1 - dim)
    im = glassify(im, x_split, **kw)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box;}}
html,body{{overflow:hidden;position:relative;background:{CANVAS};-webkit-font-smoothing:antialiased;}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900;}}
.sans{{font-family:"Noto Sans SC",sans-serif;}}
.mono{{font-family:"IBM Plex Mono",monospace;font-weight:500;font-variant-numeric:tabular-nums;}}
.abs{{position:absolute;}}
.ph{{position:absolute;background-size:cover;background-position:center;}}
/* 真玻璃：底下一层压暗渐变，保证文字对比；blur 让照片在玻璃后继续可读 */
.G{{backdrop-filter:none;-webkit-backdrop-filter:none;position:absolute;-webkit-backdrop-filter:blur(40px) saturate(1.12);backdrop-filter:blur(40px) saturate(1.12);
  box-shadow:inset 0 1px 0 rgba(255,246,236,.16),inset 0 0 0 1px rgba(255,246,236,.07),
             0 40px 90px rgba(0,0,0,.55);}}
.Ga{{background:linear-gradient(180deg,rgba(255,246,236,.045) 0%,rgba(255,246,236,.015) 46%,rgba(12,11,14,.22) 100%);}}
.Gb{{background:linear-gradient(180deg,rgba(255,246,236,.07) 0%,rgba(14,13,17,.30) 100%);}}
.pill{{border-radius:999px;}}
.hair{{position:absolute;height:1px;background:linear-gradient(90deg,{RULE} 0%,rgba(246,240,228,.03) 100%);}}
.vhair{{position:absolute;width:1px;background:{RULE};}}
.dot{{position:absolute;border-radius:999px;}}
.row{{display:flex;align-items:baseline;height:58px;}}
.row .n{{font-size:19px;color:{INK};}}
.row .t{{margin-left:auto;font-size:12px;color:{MUTE};letter-spacing:.10em;}}
.dim{{display:flex;align-items:baseline;height:58px;}}
.dim .d1{{font-size:16px;color:#CFC7B8;}}
.dim .d2{{margin-left:auto;font-size:20px;color:{INK};font-variant-numeric:tabular-nums;}}
"""


def mark(x, y, size=24, ink=INK, ember=CORAL):
    """品牌记号：圆角方框 + 右上角开口（一块实色方块压在角上）。"""
    bw = max(1.4, size * 0.07)
    r = size * 0.27
    q = size * 0.34
    return (
        f'<div class="abs" style="left:{x}px;top:{y}px;width:{size}px;height:{size}px;'
        f'border:{bw:.2f}px solid {ink};border-radius:{r:.1f}px"></div>'
        f'<div class="abs" style="left:{x + size - q * 0.62:.1f}px;top:{y - q * 0.30:.1f}px;'
        f'width:{q:.1f}px;height:{q:.1f}px;background:{ember}"></div>'
    )


def page(w, h, body):
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body style="width:{w}px;height:{h}px">{body}</body></html>"""


def save(name, html):
    p = os.path.join(OUT, name)
    open(p, "w", encoding="utf-8").write(html)
    print(f"  {name:22s} {os.path.getsize(p)//1024:4d}KB")


def dim_overlay(w, h, stops, left=0, top=0):
    return (f'<div class="abs" style="left:{left}px;top:{top}px;width:{w}px;height:{h}px;'
            f'background:linear-gradient({stops})"></div>')


# ================================================================ 01 落地
def landing():
    W, H = 1440, 2560
    hero = photo("V6-01.jpg", 1440, 1000, (0.5, 0.44), dim=0.18)
    band = photo("V6-15.jpg", 1440, 460, (0.5, 0.5), dim=0.22)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:1000px;background-image:url('{hero}')"></div>
{dim_overlay(1440, 1000, '102deg,rgba(14,13,17,.86) 0%,rgba(14,13,17,.46) 44%,rgba(14,13,17,.06) 76%')}
{dim_overlay(1440, 1000, '180deg,rgba(14,13,17,.55) 0%,rgba(14,13,17,0) 22%,rgba(14,13,17,.15) 62%,rgba(14,13,17,.97) 100%)')}

{mark(88, 60, 24)}
<div class="abs sans" style="left:122px;top:62px;font-size:22px;font-weight:700;color:{INK};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:122px;top:98px;font-size:11px;color:{DIM};letter-spacing:.36em">RESNAP</div>
<div class="abs sans" style="left:1014px;top:68px;font-size:15px;color:{DIM}">怎么用</div>
<div class="abs sans" style="left:1116px;top:68px;font-size:15px;color:{DIM}">证据</div>
<div class="abs pill" style="left:1232px;top:50px;width:120px;height:46px;display:flex;align-items:center;
  justify-content:center;background:rgba(246,240,228,.10);box-shadow:inset 0 0 0 1px rgba(246,240,228,.18)">
  <span class="sans" style="font-size:14px;color:{INK}">开始</span></div>

<div class="abs serif" style="left:84px;top:318px;font-size:200px;line-height:.92;color:{INK};letter-spacing:-.035em">雾会散。</div>
<div class="abs sans" style="left:92px;top:596px;font-size:28px;line-height:1.5;color:#E2DBCC">每天四分钟，<br>把脑子还给自己。</div>
<div class="abs pill" style="left:88px;top:730px;width:328px;height:80px;background:{CORAL};display:flex;
  align-items:center;justify-content:center;box-shadow:0 14px 34px rgba(255,143,90,.16)">
  <span class="sans" style="font-size:19px;font-weight:700;color:#151218">免费测一次 · 6 分钟</span></div>
<div class="abs mono" style="left:440px;top:760px;font-size:12px;color:#BDB6A8;letter-spacing:.18em">无需注册</div>

<div class="abs" style="left:0;top:1000px;width:1440px;height:760px;background:{CANVAS}"></div>
<div class="abs mono" style="left:88px;top:1078px;font-size:11px;color:{MUTE};letter-spacing:.34em">今天 14:10</div>
<div class="abs serif" style="left:84px;top:1112px;font-size:86px;line-height:1.12;color:{INK}">测一次，<br>开处方。</div>
<div class="abs mono" style="left:96px;top:1330px;font-size:300px;line-height:.82;color:{INK};letter-spacing:-.05em">68</div>
<div class="abs sans" style="left:104px;top:1608px;font-size:16px;color:{DIM}">脑力余额 · 0–100</div>

<div class="abs" style="left:680px;top:1112px;width:672px;height:520px;border-radius:26px;padding:34px 34px;
  background:rgba(20,18,24,.52);box-shadow:inset 0 0 0 1px rgba(255,246,236,.14),0 30px 60px rgba(0,0,0,.30)">
  <div class="mono" style="font-size:11px;color:{DIM};letter-spacing:.3em">五维 · 今天</div>
  <div style="margin-top:22px">
"""
    dims = [("工作记忆", 72, "+4", 0.72), ("注意控制", 58, "−2", 0.58), ("加工速度", 64, "0", 0.64),
            ("认知灵活", 49, "+1", 0.49), ("情景记忆", 54, "+3", 0.54)]
    for i, (n, v, d, p) in enumerate(dims):
        col = LIME if d.startswith("+") else (RED if d.startswith("−") else MUTE)
        body += f"""
  <div class="abs" style="left:34px;top:{62+i*86}px;width:604px">
    <div style="position:relative;height:20px">
      <span class="sans" style="font-size:14px;color:{DIM}">{n}</span>
      <span class="mono" style="position:absolute;right:0;top:-2px;font-size:17px;color:{INK}">{v}</span>
      <span class="mono" style="position:absolute;right:46px;top:0;font-size:12px;color:{col}">{d}</span>
    </div>
    <div style="margin-top:10px;height:3px;background:rgba(246,240,228,.10);border-radius:2px">
      <div style="width:{int(604*p)}px;height:3px;background:{INK};opacity:.72;border-radius:2px"></div>
    </div>
  </div>
"""
    body += f"""
  </div>
</div>

<div class="abs" style="left:0;top:1760px;width:1440px;height:462px;background:{CANVAS}"></div>
<div class="ph" style="left:0;top:1746px;width:1440px;height:462px;background-image:url('{band}')"></div>
{dim_overlay(1440, 462, '90deg,rgba(14,13,17,.92) 0%,rgba(14,13,17,.42) 48%,rgba(14,13,17,.05) 78%', top=1746)}
{dim_overlay(1440, 462, '180deg,rgba(14,13,17,.98) 0%,rgba(14,13,17,0) 18%,rgba(14,13,17,0) 74%,rgba(14,13,17,.98) 100%', top=1746)}
<div class="abs mono" style="left:88px;top:1852px;font-size:11px;color:{DIM};letter-spacing:.34em">EVIDENCE</div>
<div class="abs serif" style="left:84px;top:1888px;font-size:50px;line-height:1.25;color:{INK}">哪些敢说，<br>哪些不说。</div>
<div class="abs sans" style="left:92px;top:2062px;font-size:15px;color:{DIM}">每条结论标来源与置信度 · 可点开看原始研究</div>

<div class="abs" style="left:0;top:2208px;width:1440px;height:352px;background:{CANVAS}"></div>
<div class="abs hair" style="left:88px;top:2208px;width:1264px"></div>
<div class="abs" style="left:88px;top:2330px;width:1264px;display:flex;align-items:flex-end">
  <div style="flex:1"><div class="mono" style="font-size:60px;color:{INK};line-height:1">¥0</div>
    <div class="sans" style="font-size:13px;color:{MUTE};margin-top:14px">先测，再决定</div></div>
  <div style="flex:1"><div class="mono" style="font-size:60px;color:{INK};line-height:1">¥18</div>
    <div class="sans" style="font-size:13px;color:{MUTE};margin-top:14px">每月 · 或 ¥128 年</div></div>
  <div class="pill" style="width:250px;height:70px;background:{INK};display:flex;align-items:center;justify-content:center">
    <span class="sans" style="font-size:16px;font-weight:700;color:#151218">现在开始</span></div>
</div>
<div class="abs mono" style="left:88px;top:2504px;font-size:11px;color:#8F887C;letter-spacing:.26em">回神 · 2026 · 不承诺变聪明，只承诺今天清醒一点</div>
"""
    save("01-landing.html", page(W, H, body))


# ================================================================ 02 今天
def today():
    W, H = 1440, 1024
    bg = photo_glass_rect("V6-11.jpg", 1440, 1024, (0.42, 0.5), (760, 56, 1352, 968),
                          dim=0.16, blur=110, dark=0.30, veil=(255,246,236,18), radius=34, soft=46)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:1024px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 1024, '180deg,rgba(14,13,17,.42) 0%,rgba(14,13,17,.04) 30%,rgba(14,13,17,.10) 66%,rgba(14,13,17,.62) 100%')}
{dim_overlay(1440, 1024, '90deg,rgba(14,13,17,.30) 0%,rgba(14,13,17,.06) 34%,rgba(14,13,17,0) 52%')}

{mark(88, 62, 24)}
<div class="abs sans" style="left:122px;top:64px;font-size:22px;font-weight:700;color:{INK};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:122px;top:104px;font-size:10px;color:{MUTE};letter-spacing:.36em">RESNAP · THU 14:10</div>

<div class="abs mono" style="left:80px;top:344px;font-size:250px;line-height:.8;color:{INK};letter-spacing:-.05em">68</div>
<div class="abs sans" style="left:90px;top:566px;font-size:17px;color:#DED7C8;letter-spacing:.02em">比平时低 4 分，单天波动不算掉线</div>

<div class="abs pill" style="left:90px;top:648px;width:340px;height:64px;background:{CORAL};display:flex;align-items:center;justify-content:center;box-shadow:0 12px 28px rgba(255,143,90,.13)">
  <span class="sans" style="font-size:16px;font-weight:700;color:#151218">练这 4 分钟 · 稳住注意</span></div>
<div class="abs sans" style="left:90px;top:732px;font-size:13px;color:#B5AEA0;letter-spacing:.02em">共 3 项，今天先做这一项就够</div>

<!-- 右侧整块磨砂玻璃（模糊已烘焙进底图，这里只留边缘高光与投影） -->
<div class="abs" style="left:760px;top:56px;width:592px;height:912px;border-radius:34px;
  box-shadow:inset 0 0 0 1px rgba(255,246,236,.16), 0 40px 80px rgba(0,0,0,.34)"></div>

<div class="abs" style="left:820px;top:108px;right:148px">
  <div class="mono" style="font-size:10px;color:{MUTE};letter-spacing:.30em">近 7 天走势</div>
  <svg width="464" height="132" style="margin-top:16px" viewBox="0 0 464 132">
    <path d="M2 106 L78 88 L154 96 L230 62 L306 70 L382 36 L462 44 L462 130 L2 130 Z" fill="rgba(246,240,228,.06)"/>
    <path d="M2 106 L78 88 L154 96 L230 62 L306 70 L382 36 L462 44" fill="none" stroke="#E4DCCB" stroke-width="1.8" stroke-linecap="round"/>
    <circle cx="462" cy="44" r="4" fill="#8FB086"/>
  </svg>
  <div class="sans" style="font-size:13px;color:{DIM};margin-top:10px">今天回落 4 分 · 连降 3 次才算真走低</div>
</div>

<div class="abs" style="left:820px;top:364px;right:148px">
  <div class="mono" style="font-size:10px;color:{MUTE};letter-spacing:.30em">今日备选 · 挑 1 项</div>
</div>
<div class="abs" style="left:820px;top:396px;right:148px">
  <div class="row"><span class="sans n">记位不串行</span><span class="mono t">6 分钟</span></div>
  <div class="row"><span class="sans n">抗打断专注</span><span class="mono t">4 分钟</span></div>
  <div class="row"><span class="sans n">切活不卡壳</span><span class="mono t">3 分钟</span></div>
</div>

<div class="abs" style="left:820px;top:616px;right:148px">
  <div class="mono" style="font-size:10px;color:{MUTE};letter-spacing:.30em">今日 5 项明细 · 看今天哪项先掉电</div>
</div>
<div class="abs" style="left:820px;top:648px;right:148px">
  <div class="dim"><span class="sans d1">工作记忆</span><span class="mono d2">61</span></div>
  <div class="dim"><span class="sans d1">注意控制</span><span class="mono d2">58</span></div>
  <div class="dim"><span class="sans d1">加工速度</span><span class="mono d2">64</span></div>
</div>
<div class="abs" style="left:820px;top:884px;right:148px">
  <div class="sans" style="font-size:13px;color:{MOSS}">个人规律 · 睡够 7 小时的隔天，余额通常高一点</div>
</div>
"""
    save("02-today.html", page(W, H, body))


# ================================================================ 03 结算
def settle():
    W, H = 1440, 1024
    bg = photo_glass_rect("V6-16.jpg", 1440, 1024, (0.58, 0.46), (80, 60, 780, 964), dim=0.10, blur=120, dark=0.34, veil=(255,246,236,18), radius=34, soft=46)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:1024px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 1024, '180deg,rgba(14,13,17,.62) 0%,rgba(14,13,17,.12) 40%,rgba(14,13,17,.35) 70%,rgba(14,13,17,.82) 100%')}

<div style="position:absolute;left:80px;top:60px;width:700px;height:904px;border-radius:34px;box-shadow:inset 0 0 0 1px rgba(255,246,236,.16),0 40px 80px rgba(0,0,0,.32)">
  <div class="abs" style="left:76px;top:96px;right:76px">
    {mark(-30, -4, 18)}
    <div class="mono" style="font-size:11px;color:{DIM};letter-spacing:.3em;padding-left:28px">第 12 天 · 20:41</div>
    <div class="serif" style="font-size:82px;line-height:1.06;color:{INK};margin-top:20px">今天先清到这</div>
    <div style="margin-top:26px;display:flex;align-items:baseline">
      <span class="mono" style="font-size:44px;color:{LIME}">+0.3</span>
      <span class="sans" style="font-size:17px;color:{DIM};margin-left:16px">没超误差，先算打平</span>
    </div>
    <div class="sans" style="font-size:14px;color:{MUTE};margin-top:16px">超 ±0.9 分、且连 3 次同向才算数</div>
  </div>

  <div class="hair" style="left:76px;right:76px;top:420px"></div>
  <div class="abs mono" style="left:76px;top:452px;font-size:11px;color:{MUTE};letter-spacing:.28em">本次 vs 上次</div>
"""
    rows = [("工作记忆", 72, "+4", MOSS), ("注意控制", 58, "−2", RED), ("加工速度", 64, "0", MUTE),
            ("认知灵活", 49, "+1", MOSS), ("情景记忆", 54, "+3", MOSS)]
    for i, (n, v, d, c) in enumerate(rows):
        body += f"""
  <div class="abs" style="left:76px;top:{492+i*64}px;width:548px">
    <span class="sans" style="font-size:15px;color:{DIM}">{n}</span>
    <span class="mono" style="position:absolute;right:64px;top:0;font-size:19px;color:{INK}">{v}</span>
    <span class="mono" style="position:absolute;right:0;top:2px;font-size:14px;color:{c}">{d}</span>
  </div>
  <div class="hair" style="left:76px;width:548px;top:{524+i*64}px"></div>
"""
    body += f"""
  <div class="abs" style="left:76px;top:826px;display:flex;align-items:center;gap:18px">
    <div class="pill" style="width:186px;height:56px;display:flex;align-items:center;justify-content:center;
      background:rgba(246,240,228,.10);box-shadow:inset 0 0 0 1px rgba(246,240,228,.16)">
      <span class="sans" style="font-size:15px;color:{INK}">看怎么算的</span></div>
    <span class="sans" style="font-size:13px;color:{MUTE}">3 项 · 4 分 10 秒 · 一口气测完</span>
  </div>
</div>

<div class="abs sans" style="left:84px;top:978px;font-size:11.5px;color:rgba(246,240,228,.60);letter-spacing:.02em">分数纯实测 · AI 不编数 · 不做医疗诊断</div>
"""
    save("03-settlement.html", page(W, H, body))


# ================================================================ 04 趋势
def trend():
    W, H = 1440, 1024
    bg = photo_glass_rect("V6-09.jpg", 1440, 1024, (0.5, 0.55), (88, 432, 1352, 884), dim=0.16, blur=40, dark=0.26, veil=(255,246,236,18), radius=26, soft=40)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:1024px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 1024, '180deg,rgba(14,13,17,.55) 0%,rgba(14,13,17,.16) 30%,rgba(14,13,17,.55) 62%,rgba(14,13,17,.92) 100%)')}

{mark(88, 92, 20)}
<div class="abs mono" style="left:118px;top:96px;font-size:11px;color:#B5AEA0;letter-spacing:.32em">最近 30 天</div>
<div class="abs serif" style="left:84px;top:130px;font-size:82px;line-height:1.05;color:{INK}">在慢慢抬。</div>
<div class="abs" style="left:936px;top:92px">
  <span class="mono" style="font-size:104px;line-height:1;color:{INK}">+6.4</span>
  <div class="sans" style="font-size:14px;color:#C9C2B4;margin-top:12px;letter-spacing:.02em">vs 第一次</div>
</div>

<div style="position:absolute;left:88px;top:432px;width:812px;height:452px;border-radius:26px;box-shadow:inset 0 0 0 1px rgba(255,246,236,.14),0 30px 60px rgba(0,0,0,.28)">
  <div class="mono" style="position:absolute;left:32px;top:26px;font-size:11px;color:#B5AEA0;letter-spacing:.26em">脑力状态 · 每周一次复测</div>
  <svg width="700" height="316" style="position:absolute;left:32px;top:66px" viewBox="0 0 700 316">
    <line x1="0" y1="280" x2="700" y2="280" stroke="rgba(246,240,228,.10)" stroke-width="1"/>
    <line x1="0" y1="190" x2="700" y2="190" stroke="rgba(246,240,228,.05)" stroke-width="1"/>
    <line x1="0" y1="100" x2="700" y2="100" stroke="rgba(246,240,228,.05)" stroke-width="1"/>
    <path d="M0 244 L80 228 L160 236 L240 198 L320 206 L400 166 L480 174 L560 140 L640 132 L698 124 L698 280 L0 280 Z" fill="rgba(246,240,228,.06)"/>
    <path d="M0 244 L80 228 L160 236 L240 198 L320 206 L400 166 L480 174 L560 140 L640 132 L698 124"
      fill="none" stroke="{INK}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="672" y="118" width="6" height="16" rx="3" fill="{LIME}"/>
    <circle cx="240" cy="198" r="4" fill="none" stroke="{CORAL}" stroke-width="2"/>
    <circle cx="560" cy="140" r="4" fill="none" stroke="{CORAL}" stroke-width="2"/>
  </svg>
  <div style="position:absolute;left:32px;right:32px;bottom:22px;display:flex;justify-content:space-between">
    <span class="mono" style="font-size:11px;color:{MUTE}">11.01</span>
    <span class="mono" style="font-size:11px;color:{MUTE}">11.16</span>
    <span class="mono" style="font-size:11px;color:{MUTE}">12.01</span>
  </div>
</div>

<div style="position:absolute;left:936px;top:432px;width:416px;height:452px;border-radius:26px;padding:30px 30px;box-shadow:inset 0 0 0 1px rgba(255,246,236,.14),0 30px 60px rgba(0,0,0,.28)">
  <div class="mono" style="font-size:11px;color:{DIM};letter-spacing:.26em">同期在变的事</div>
  <div style="margin-top:22px">
    <div style="display:flex;justify-content:space-between;margin-bottom:16px">
      <span class="sans" style="font-size:14px;color:{DIM}">睡眠</span>
      <span class="mono" style="font-size:14px;color:{INK}">6.4h → 7.2h</span></div>
    <div style="display:flex;justify-content:space-between;margin-bottom:16px">
      <span class="sans" style="font-size:14px;color:{DIM}">咖啡</span>
      <span class="mono" style="font-size:14px;color:{INK}">2.5 → 1.6 杯</span></div>
    <div style="display:flex;justify-content:space-between;margin-bottom:16px">
      <span class="sans" style="font-size:14px;color:{DIM}">训练</span>
      <span class="mono" style="font-size:14px;color:{INK}">4 → 5 天/周</span></div>
    <div style="display:flex;justify-content:space-between">
      <span class="sans" style="font-size:14px;color:{DIM}">加班</span>
      <span class="mono" style="font-size:14px;color:{INK}">12 → 6 天</span></div>
  </div>
  <div class="hair" style="left:30px;right:30px;top:262px"></div>
  <div class="sans" style="margin-top:22px;font-size:13px;color:{MOSS};line-height:1.95">睡够的那两周，线也平一些。<br>加班到 12 天那周，线是塌的。</div>
</div>
"""
    save("04-trend.html", page(W, H, body))


# ================================================================ 05 证据
def evidence():
    W, H = 1440, 1024
    bg = photo_glass_rect("V6-15.jpg", 1440, 1024, (0.5, 0.5), (760, 60, 1360, 964), dim=0.10, blur=120, dark=0.42, veil=(255,246,236,18), radius=34, soft=46)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:1024px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 1024, '90deg,rgba(14,13,17,0) 34%,rgba(14,13,17,.42) 66%,rgba(14,13,17,.72) 100%)')}

<div style="position:absolute;left:760px;top:60px;width:600px;height:904px;border-radius:34px;box-shadow:inset 0 0 0 1px rgba(255,246,236,.16),0 40px 80px rgba(0,0,0,.32)">
  <div class="abs" style="left:64px;top:92px;right:64px">
    {mark(-30, -2, 18)}
    <div class="mono" style="font-size:11px;color:#B5AEA0;letter-spacing:.32em;padding-left:28px">EVIDENCE</div>
    <div class="serif" style="font-size:82px;line-height:1.06;color:{INK};margin-top:16px">哪些敢说。</div>
    <div class="sans" style="font-size:16px;color:{DIM};margin-top:18px">每条都标来源、样本量、置信度</div>
  </div>
"""
    rows = [("有据", "练了同类任务，同类任务会变好", MOSS, "n=1240 · 2023", False),
            ("待证", "睡得够的周，记录也更稳", CORAL, "个人记录 · 不作能力判断", False),
            ("待证", "练两周见效", CORAL, "n=86 · 进行中", False),
            ("不说", "练一周变聪明", MUTE, "无证据", True),
            ("不做", "测你的认知年龄", MUTE, "拒绝", True)]
    for i, (tag, text, col, meta, strike) in enumerate(rows):
        y = 318 + i * 96
        deco = "line-through" if strike else "none"
        tcol = MUTE if strike else INK
        neg = ' data-negated="1"' if strike else ""
        body += f"""
  <div class="abs" style="left:64px;top:{y}px;width:472px">
    <span class="mono" style="font-size:11px;color:{col};letter-spacing:.2em">{tag}</span>
    <div class="sans"{neg} style="font-size:23px;color:{tcol};text-decoration:{deco};margin-top:10px">{text}</div>
    <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.12em;margin-top:8px">{meta}</div>
  </div>
  <div class="hair" style="left:64px;width:472px;top:{y+80}px"></div>
"""
    body += f"""
  <div class="abs sans" style="left:64px;top:832px;font-size:12px;color:#CFC8BA">不承诺变聪明 · 不排名 · 不卖记忆课</div>
</div>
"""
    save("05-evidence.html", page(W, H, body))


# ================================================================ 06 AI
def aidrawer():
    W, H = 1440, 900
    bg = photo_glass_rect("V6-13.jpg", 1440, 900, (0.4, 0.5), (800, 40, 1376, 860), dim=0.10, blur=120, dark=0.48, veil=(255,246,236,16), radius=32, soft=44)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:900px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 900, '100deg,rgba(14,13,17,.90) 0%,rgba(14,13,17,.52) 44%,rgba(14,13,17,.24) 100%)')}
<div class="abs" style="left:0;top:0;width:800px;height:900px;background:linear-gradient(96deg,rgba(10,9,13,.78) 0%,rgba(10,9,13,.46) 38%,rgba(10,9,13,.10) 68%,rgba(10,9,13,0) 100%)"></div>
<div class="abs" style="left:0;top:380px;width:720px;height:520px;background:radial-gradient(118% 100% at 6% 96%,rgba(8,7,11,.86) 0%,rgba(8,7,11,.50) 48%,rgba(8,7,11,0) 84%)"></div>

{mark(88, 58, 22)}
<div class="abs sans" style="left:120px;top:60px;font-size:20px;font-weight:700;color:{INK};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:120px;top:94px;font-size:10.5px;color:#B5AEA0;letter-spacing:.30em">RESNAP · AI</div>

<div class="abs mono" style="left:88px;top:468px;font-size:11.5px;color:#CFC8BA;letter-spacing:.28em">AI 解读</div>
<div class="abs serif" style="left:84px;top:506px;font-size:70px;line-height:1.16;color:{INK}">它只解释，<br>不算数。</div>
<div class="abs sans" style="left:88px;top:714px;font-size:15px;color:#DED7C8;line-height:1.95">数字由服务端算 · AI 只把话说成人话</div>
<div class="abs" style="left:88px;top:790px;display:flex;align-items:center;gap:10px">
  <div class="dot" style="position:relative;width:6px;height:6px;background:{MOSS}"></div>
  <span class="sans" style="font-size:13px;color:{DIM}">不会诊断，也改不了你的分</span>
</div>

<div style="position:absolute;left:800px;top:40px;width:576px;height:820px;border-radius:32px;box-shadow:inset 0 0 0 1px rgba(255,246,236,.16),0 40px 80px rgba(0,0,0,.32)">
  <div class="abs" style="left:0;top:0;width:576px;height:820px;border-radius:32px;background:linear-gradient(178deg,rgba(15,14,19,.56) 0%,rgba(11,10,15,.68) 52%,rgba(9,8,13,.76) 100%)"></div>
  <div class="abs" style="left:56px;top:64px;right:56px">
    <div class="mono" style="font-size:11px;color:#B5AEA0;letter-spacing:.3em">BYOK · 用你自己的模型</div>
    <div style="display:flex;gap:10px;margin-top:22px">
      <div class="pill" style="padding:11px 20px;background:rgba(246,240,228,.14);font-family:'Noto Sans SC';font-size:13px;color:{INK}">DeepSeek V4 Flash</div>
      <div class="pill" style="padding:11px 20px;background:rgba(246,240,228,.05);font-family:'Noto Sans SC';font-size:13px;color:{DIM}">V4 Pro</div>
      <div class="pill" style="padding:11px 20px;background:rgba(246,240,228,.05);font-family:'Noto Sans SC';font-size:13px;color:{DIM}">豆包</div>
    </div>
  </div>

  <div class="abs" style="left:56px;right:56px;top:196px;height:52px;border-radius:13px;
    background:rgba(246,240,228,.06);box-shadow:inset 0 0 0 1px rgba(246,240,228,.10);
    display:flex;align-items:center;padding:0 18px">
    <span class="mono" style="font-size:13px;color:{DIM};letter-spacing:.06em">sk-••••••••••••3f2a</span>
    <span class="sans" style="font-size:12px;color:{MOSS};margin-left:auto">已连接</span>
  </div>

  <div class="abs" style="left:56px;right:56px;top:300px;font-size:15.5px;line-height:2.05;color:#E7E0D1;font-family:'Noto Sans SC'">
    你这周的偏低，主要压在工作记忆上。周三睡 5.2 小时，那天正好是最低点；<br>
    周六补到 8 小时，数字回来 5 分。<br><br>
    不用加练。把就寝提前半小时就行。
  </div>

  <div class="abs sans" style="left:56px;right:56px;top:534px;font-size:11.5px;color:#B5AEA0">依据：11.28–12.04 的 7 天记录 · 3 项协变量</div>

  <div class="abs" style="left:56px;top:574px;display:flex;gap:10px">
    <div class="pill" style="padding:9px 16px;background:rgba(246,240,228,.09);font-family:'IBM Plex Mono';font-size:11px;color:{DIM}">看依据 · 睡眠</div>
    <div class="pill" style="padding:9px 16px;background:rgba(246,240,228,.09);font-family:'IBM Plex Mono';font-size:11px;color:{DIM}">看依据 · 五维</div>
  </div>

  <div class="abs hair" style="left:56px;right:56px;top:686px"></div>
  <div class="abs sans" style="left:56px;top:718px;font-size:11.5px;color:#A79F91;letter-spacing:.02em">KEY 只存在你的浏览器里，不上传</div>
  <div class="abs pill" style="right:56px;top:764px;width:240px;height:52px;display:flex;align-items:center;justify-content:center;
    background:{CORAL};box-shadow:0 16px 34px rgba(192,90,38,.30)">
    <span class="sans" style="font-size:15px;color:#1A1512">换一个模型</span></div>
</div>
"""
    save("06-ai.html", page(W, H, body))


# ================================================================ 07 移动
def mobile():
    W, H = 390, 844
    bg = photo("V6-08.jpg", 390, 844, (0.5, 0.45), dim=0.22)
    body = f"""
<div class="ph" style="left:0;top:0;width:390px;height:844px;background-image:url('{bg}')"></div>
{dim_overlay(390, 844, '180deg,rgba(14,13,17,.62) 0%,rgba(14,13,17,.12) 36%,rgba(14,13,17,.30) 68%,rgba(14,13,17,.86) 100%)')}

{mark(24, 64, 19)}
<div class="abs sans" style="left:52px;top:66px;font-size:17px;font-weight:700;color:{INK};letter-spacing:.1em">回神</div>
<div class="abs mono" style="left:312px;top:70px;font-size:11px;color:{DIM}">14:10</div>

<div class="abs mono" style="left:18px;top:158px;font-size:124px;line-height:.86;color:{INK};letter-spacing:-.04em">68</div>
<div class="abs sans" style="left:24px;top:280px;font-size:12px;color:{DIM}">脑力余额 · 今天偏低</div>

<div class="G Ga" style="left:0;top:448px;width:390px;height:272px;border-radius:26px 26px 0 0">
  <div class="abs" style="left:24px;top:26px;right:24px">
    <div class="serif" style="font-size:40px;line-height:1.1;color:{INK}">偏涩</div>
    <div class="sans" style="font-size:12px;color:{DIM};margin-top:10px">比平时低 4 分 · 今天练短一点</div>
  </div>
  <div class="abs pill" style="left:24px;top:126px;width:342px;height:58px;background:{CORAL};display:flex;
    align-items:center;justify-content:center">
    <span class="sans" style="font-size:16px;font-weight:700;color:#151218">开始今日训练 · 4 分钟</span></div>
  <div class="abs" style="left:24px;top:200px;right:24px;height:1px;background:rgba(246,240,228,.10)"></div>
  <div class="abs" style="left:24px;top:216px;right:24px;display:flex;align-items:baseline">
    <span class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.14em">7 天</span>
    <span class="mono" style="font-size:15px;color:{INK};margin-left:10px">42</span>
    <span class="mono" style="font-size:10px;color:{LIME};margin-left:6px">+3</span>
    <svg width="176" height="38" style="margin-left:auto" viewBox="0 0 176 38">
      <path d="M2 32 L30 24 L58 28 L86 17 L114 21 L142 10 L172 14" fill="none" stroke="{INK}" stroke-width="2" stroke-linecap="round"/>
      <circle cx="172" cy="14" r="3.4" fill="{LIME}"/>
    </svg>
  </div>
</div>

<div class="abs" style="left:0;top:744px;width:390px;height:100px;background:rgba(16,15,20,.74)"></div>
<div class="abs" style="left:0;top:744px;width:390px;height:1px;background:rgba(246,240,228,.12)"></div>
<div class="abs sans" style="left:44px;top:776px;font-size:12px;color:{INK}">今天</div>
<div class="abs sans" style="left:180px;top:776px;font-size:12px;color:{MUTE}">状态</div>
<div class="abs sans" style="left:312px;top:776px;font-size:12px;color:{MUTE}">我的</div>
<div class="abs" style="left:128px;top:826px;width:134px;height:5px;border-radius:3px;background:rgba(246,240,228,.45)"></div>
"""
    save("07-mobile.html", page(W, H, body))


# ================================================================ 08 分享卡
def share():
    W, H = 368, 640
    bg = photo("V6-03.jpg", 368, 640, (0.5, 0.42), dim=0.14)
    body = f"""
<div class="ph" style="left:0;top:0;width:368px;height:640px;background-image:url('{bg}')"></div>
{dim_overlay(368, 640, '180deg,rgba(14,13,17,.66) 0%,rgba(14,13,17,.10) 34%,rgba(14,13,17,.46) 64%,rgba(14,13,17,.94) 100%)')}

{mark(30, 28, 16)}
<div class="abs mono" style="left:54px;top:30px;font-size:10px;color:{DIM};letter-spacing:.3em">RESNAP · 第 12 天</div>
<div class="abs mono" style="left:24px;top:74px;font-size:132px;line-height:.84;color:{INK};letter-spacing:-.05em">68</div>
<div class="abs serif" style="left:30px;top:220px;font-size:40px;line-height:1.1;color:{INK}">偏涩</div>
<div class="abs sans" style="left:32px;top:272px;font-size:12.5px;color:{DIM};letter-spacing:.02em">今天状态偏低，练短一点</div>
<div class="abs" style="left:262px;top:66px;width:78px;height:1px;background:rgba(246,240,228,.20)"></div>
<div class="abs mono" style="left:262px;top:82px;font-size:9.5px;color:{MUTE};letter-spacing:.18em">7 天</div>
<div class="abs mono" style="left:262px;top:100px;font-size:26px;color:{INK}">42</div>
<svg width="80" height="70" style="position:absolute;left:262px;top:150px" viewBox="0 0 80 70">
  <path d="M2 58 L15 46 L28 52 L41 34 L54 40 L67 20 L78 26" fill="none" stroke="{INK}" stroke-width="1.8" stroke-linecap="round" opacity=".85"/>
  <circle cx="78" cy="26" r="3" fill="{LIME}"/>
</svg>
<div class="abs mono" style="left:262px;top:222px;font-size:10px;color:{LIME};letter-spacing:.1em">+3</div>

<div class="G Ga" style="left:0;top:452px;width:368px;height:188px;border-radius:22px 22px 0 0">
  <div class="abs" style="left:30px;top:28px;right:30px">
    <div class="sans" style="font-size:15px;color:{INK};line-height:1.8">不承诺变聪明，<br>只承诺今天清醒一点。</div>
  </div>
  <div class="abs mono" style="left:30px;top:132px;font-size:10px;color:{MUTE};letter-spacing:.22em">回神 · 2026</div>
</div>
"""
    save("08-share.html", page(W, H, body))




# ================================================================ 09 换挡（训练）
def switch_task():
    """训练页：零材质（无照片/无渐变/无噪点），只用纸面与一个焦点。
    规则随机切换，切换代价 = 中位RT(切换且对) - 中位RT(重复且对)。"""
    W, H = 1440, 900
    PAPER = "#F6F2E9"
    INKC = "#171512"
    MUTE2 = "#6B6455"
    body = f"""
<div class="abs" style="left:0;top:0;width:1440px;height:900px;background:{PAPER}"></div>

<div class="abs" style="left:88px;top:60px;width:22px;height:22px;border:1.6px solid {INKC};border-radius:6px"></div>
<div class="abs" style="left:99px;top:55px;width:8px;height:8px;background:{CORAL}"></div>
<div class="abs sans" style="left:122px;top:62px;font-size:19px;font-weight:700;color:{INKC};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:122px;top:94px;font-size:10px;color:{MUTE2};letter-spacing:.28em">SWITCH TASK</div>

<div class="abs mono" style="right:88px;top:66px;font-size:12.5px;color:{MUTE2};letter-spacing:.16em">第 1 段 / 共 2 段</div>
<div class="abs" style="right:88px;top:96px;width:1px;height:0px"></div>

<div class="abs sans" style="left:0;top:170px;width:1440px;text-align:center;font-size:15px;color:{MUTE2};letter-spacing:.18em">换挡</div>

<div class="abs" style="left:530px;top:222px;width:380px;height:58px;border-radius:999px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.10), 0 10px 24px rgba(23,21,18,.06);
  display:flex;align-items:center;justify-content:center;gap:14px">
  <div style="width:12px;height:12px;border-radius:999px;background:#C8443A"></div>
  <span class="sans" style="font-size:19px;color:{INKC}">规则：按颜色</span>
  <div style="width:12px;height:12px;border-radius:999px;background:#2E5A86"></div>
</div>
<div class="abs sans" style="left:0;top:296px;width:1440px;text-align:center;font-size:14px;color:{MUTE2}">下一张可能换成按形状</div>

<div class="abs" style="left:570px;top:340px;width:300px;height:300px;border-radius:26px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.08), 0 30px 60px rgba(23,21,18,.10)"></div>
<div class="abs" style="left:645px;top:415px;width:150px;height:150px;border-radius:999px;background:#C8443A"></div>

<div class="abs" style="left:560px;top:688px;width:76px;height:76px;border-radius:16px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.12);display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:22px;color:{INKC}">F</span></div>
<div class="abs sans" style="left:560px;top:772px;width:76px;text-align:center;font-size:13px;color:{MUTE2}">红</div>

<div class="abs" style="left:804px;top:688px;width:76px;height:76px;border-radius:16px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.12);display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:22px;color:{INKC}">J</span></div>
<div class="abs sans" style="left:804px;top:772px;width:76px;text-align:center;font-size:13px;color:{MUTE2}">蓝</div>

<div class="abs sans" style="left:0;top:836px;width:1440px;text-align:center;font-size:13px;color:#6B6455">做完才显示结果 · 段内没有分数，也没有倒计时</div>
"""
    save("09-switch.html", page(W, H, body))


# ================================================================ 10 助理 · 两个入口
def assistant_roles():
    """同一个助理，两种回答方式。左：解释员（只读）；右：教练（开处方）。
    原则：同一个问题不交给两个人回答。"""
    W, H = 1440, 900
    bg = photo_glass_rect("V6-13.jpg", 1440, 900, (0.34, 0.46), (700, 40, 1376, 860), dim=0.12, blur=120, dark=0.44, veil=(255,246,236,14), radius=30, soft=44)
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:900px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 900, '96deg,rgba(14,13,17,.93) 0%,rgba(14,13,17,.62) 42%,rgba(14,13,17,.30) 100%)')}

{mark(88, 58, 22)}
<div class="abs sans" style="left:120px;top:60px;font-size:20px;font-weight:700;color:{INK};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:120px;top:94px;font-size:10.5px;color:#B5AEA0;letter-spacing:.30em">ASSISTANT</div>

<div class="abs mono" style="left:88px;top:330px;font-size:11.5px;color:#CFC8BA;letter-spacing:.28em">助理 · 两个入口</div>
<div class="abs serif" style="left:84px;top:368px;font-size:72px;line-height:1.14;color:{INK}">一个助理，<br>两张嘴。</div>
<div class="abs sans" style="left:88px;top:588px;font-size:15px;color:#DED7C8;line-height:1.95">解释员只翻译已有的结论，<br>教练只从处方库里挑一条。</div>
<div class="abs" style="left:88px;top:700px;display:flex;align-items:center;gap:10px">
  <div class="dot" style="position:relative;width:6px;height:6px;background:{MOSS}"></div>
  <span class="sans" style="font-size:13px;color:{DIM}">训练页里两个都不出现</span>
</div>
<div class="abs sans" style="left:88px;top:770px;font-size:13px;color:#CFC8BA;line-height:1.9">任何弹窗都会改反应时，<br>所以训练时把嘴闭上。</div>

<div class="abs" style="left:700px;top:70px;width:676px;height:340px;border-radius:28px;
  background:linear-gradient(170deg,rgba(18,17,22,.62) 0%,rgba(11,10,15,.72) 100%);
  box-shadow:inset 0 0 0 1px rgba(255,246,236,.14),0 30px 70px rgba(0,0,0,.34)">
  <div class="abs mono" style="left:44px;top:40px;font-size:10.5px;color:#B5AEA0;letter-spacing:.30em">A · 解释员</div>
  <div class="abs pill" style="right:44px;top:36px;padding:7px 14px;background:rgba(143,176,134,.16);font-family:'Noto Sans SC';font-size:11.5px;color:{MOSS}">只读</div>
  <div class="abs sans" style="left:44px;top:84px;font-size:30px;color:{INK};line-height:1.5">这个数怎么来的</div>
  <div class="abs sans" style="left:44px;top:150px;right:44px;font-size:15px;color:#D9D2C3;line-height:2.0">点 68 / 偏涩 / ±0.9，回答固定三句：<br>它是什么、怎么算的、这次算不算数。</div>
  <div class="abs" style="left:44px;top:248px;display:flex;gap:9px">
    <div class="pill" style="padding:9px 15px;background:rgba(246,240,228,.09);font-family:'IBM Plex Mono';font-size:11px;color:{DIM}">MDC 4.4</div>
    <div class="pill" style="padding:9px 15px;background:rgba(246,240,228,.09);font-family:'IBM Plex Mono';font-size:11px;color:{DIM}">C-NEAR-TRANSFER</div>
  </div>
  <div class="abs sans" style="left:44px;top:296px;font-size:12px;color:#A79F91">没有依据就写「库里没有」，不生成建议</div>
</div>

<div class="abs" style="left:700px;top:450px;width:676px;height:340px;border-radius:28px;
  background:linear-gradient(170deg,rgba(255,246,236,.10) 0%,rgba(255,143,90,.06) 100%);
  box-shadow:inset 0 0 0 1px rgba(255,143,90,.22),0 30px 70px rgba(0,0,0,.30)">
  <div class="abs mono" style="left:44px;top:40px;font-size:10.5px;color:#D3A98F;letter-spacing:.30em">B · 教练</div>
  <div class="abs pill" style="right:44px;top:36px;padding:7px 14px;background:rgba(255,143,90,.16);font-family:'Noto Sans SC';font-size:11.5px;color:{CORAL}">开处方</div>
  <div class="abs sans" style="left:44px;top:84px;font-size:30px;color:{INK};line-height:1.5">今天做哪一件</div>
  <div class="abs sans" style="left:44px;top:150px;right:44px;font-size:15px;color:#D9D2C3;line-height:2.0">只能从处方库里挑：换挡 · 4 分钟。<br>不能自创训练，也不能改时长。</div>
  <div class="abs" style="left:44px;top:248px;display:flex;gap:9px">
    <div class="pill" style="padding:9px 15px;background:rgba(255,143,90,.12);font-family:'IBM Plex Mono';font-size:11px;color:#F2C3A4">换挡 · 96 秒规则</div>
    <div class="pill" style="padding:9px 15px;background:rgba(246,240,228,.07);font-family:'IBM Plex Mono';font-size:11px;color:#C9C1B2">今天偏涩</div>
  </div>
  <div class="abs sans" style="left:44px;top:296px;font-size:12px;color:#A79F91">每句过台账校验，数字必须能在记录里找到</div>
</div>
"""
    save("10-assistant.html", page(W, H, body))




# ================================================================ 11 训练台
PAPER = "#F6F2E9"
INKC = "#171512"
MUTE2 = "#6B6455"
HAIR = "rgba(23,21,18,.10)"


def topbar_paper(title="", meta=""):
    return (f'<div class="abs" style="left:88px;top:60px;width:22px;height:22px;border:1.6px solid {INKC};border-radius:6px"></div>'
            f'<div class="abs" style="left:99px;top:55px;width:8px;height:8px;background:{CORAL}"></div>'
            f'<div class="abs sans" style="left:122px;top:62px;font-size:19px;font-weight:700;color:{INKC};letter-spacing:.14em">回神</div>'
            f'<div class="abs mono" style="left:122px;top:94px;font-size:10px;color:{MUTE2};letter-spacing:.28em">RESNAP</div>'
            + (f'<div class="abs mono" style="right:88px;top:66px;font-size:12.5px;color:{MUTE2};letter-spacing:.16em">{meta}</div>' if meta else ""))


def g_hub():
    W, H = 1440, 900
    def card(x, kind, name, cap, mins, trials, key, hot=False):
        bg = INKC if hot else "#FFFDF8"
        fg = "#F6F0E4" if hot else INKC
        sub = "rgba(246,240,228,.66)" if hot else MUTE2
        line = "rgba(246,240,228,.18)" if hot else HAIR
        top = (f'<div class="abs pill" style="left:24px;top:24px;padding:7px 14px;background:{LIME}">'
               f'<span class="sans" style="font-size:11.5px;color:#1A1D0E">今天推荐</span></div>') if hot else \
              (f'<div class="abs mono" style="left:24px;top:26px;font-size:10px;color:#8C8577;letter-spacing:.26em">{kind}</div>')
        cta = (f'<div class="abs pill" style="left:24px;top:246px;width:200px;height:46px;background:{CORAL};display:flex;align-items:center;justify-content:center">'
               f'<span class="sans" style="font-size:13.5px;color:#1A1512">开始 · {key}</span></div>') if hot else \
              (f'<div class="abs pill" style="left:24px;top:246px;width:200px;height:46px;background:transparent;'
               f'shadow:none;box-shadow:inset 0 0 0 1px rgba(23,21,18,.16);display:flex;align-items:center;justify-content:center">'
               f'<span class="sans" style="font-size:13.5px;color:{INKC}">开始 →</span></div>')
        return f"""
<div class="abs" style="left:{x}px;top:330px;width:392px;height:300px;border-radius:26px;background:{bg};
  box-shadow:{'0 30px 60px rgba(23,21,18,.20)' if hot else 'inset 0 0 0 1px ' + HAIR}">
  {top}
  <div class="abs sans" style="left:24px;top:92px;font-size:30px;color:{fg};letter-spacing:.02em">{name}</div>
  <div class="abs sans" style="left:24px;top:138px;font-size:14px;color:{sub}">{cap}</div>
  <div class="abs" style="left:24px;right:24px;top:190px;height:1px;background:{line}"></div>
  <div class="abs mono" style="left:24px;top:208px;font-size:12.5px;color:{sub};letter-spacing:.04em">{mins}　·　{trials}</div>
  {cta}
</div>"""
    body = f"""
<div class="abs" style="left:0;top:0;width:1440px;height:900px;background:{PAPER}"></div>
{topbar_paper(meta="本周已练 4 次 · 连续 12 天")}
<div class="abs mono" style="left:88px;top:172px;font-size:11px;color:#8C8577;letter-spacing:.28em">训练台</div>
<div class="abs sans" style="left:84px;top:200px;font-size:52px;color:{INKC};letter-spacing:.01em">今天只做一件。</div>
<div class="abs sans" style="left:88px;top:274px;font-size:15px;color:{MUTE2}">挑一项，2–6 分钟。做完才给结果，段内没有分数。</div>
{card(88, "WORKING MEMORY", "n-back", "记住前两个，压住手", "约 4 分钟", "48 试次", "空格", hot=True)}
{card(504, "INHIBITION", "Flanker", "两侧是干扰，只看中间", "约 2 分钟", "24 试次", "F / J")}
{card(920, "SHIFTING", "换挡", "规则会变，别按惯性走", "约 4 分钟", "64 试次", "F / J")}
<div class="abs" style="left:88px;top:700px;width:1264px;height:1px;background:{HAIR}"></div>
<div class="abs sans" style="left:88px;top:724px;font-size:13px;color:{MUTE2}">训练不进余额 — 余额只认测量。</div>
<div class="abs mono" style="left:760px;top:722px;font-size:12px;color:#6B6455;letter-spacing:.18em">上周 3 次 · 本月 11 次 · 每次平均 4 分 6 秒</div>
<div class="abs mono" style="left:88px;top:770px;font-size:12px;color:#6B6455;letter-spacing:.18em">三段同节奏才有可比性 · 段内禁止弹窗与读秒</div>
"""
    save("11-games.html", page(W, H, body))


def g_flanker():
    W, H = 1440, 900
    arrows = "".join(
        f'<span style="color:{INKC}">{"←" if c < 0 else "→"}</span>'
        for i, c in enumerate([1, 1, -1, 1, 1]))
    body = f"""
<div class="abs" style="left:0;top:0;width:1440px;height:900px;background:{PAPER}"></div>
{topbar_paper(meta="第 1 段 / 共 1 段")}
<div class="abs mono" style="left:0;top:170px;width:1440px;text-align:center;font-size:11px;color:{MUTE2};letter-spacing:.3em">抑制 · FLANKER</div>
<div class="abs sans" style="left:0;top:206px;width:1440px;text-align:center;font-size:16px;color:{MUTE2}">只按中间那个箭头的方向</div>
<div class="abs" style="left:470px;top:300px;width:500px;height:220px;border-radius:26px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px {HAIR}, 0 30px 60px rgba(23,21,18,.08);display:flex;align-items:center;justify-content:center">
  <div class="sans" style="font-size:104px;letter-spacing:.10em;line-height:1">{arrows}</div>
</div>
<div class="abs" style="left:560px;top:676px;width:76px;height:76px;border-radius:16px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.12);display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:22px;color:{INKC}">F</span></div>
<div class="abs sans" style="left:560px;top:760px;width:76px;text-align:center;font-size:13px;color:{MUTE2}">左</div>
<div class="abs" style="left:804px;top:676px;width:76px;height:76px;border-radius:16px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.12);display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:22px;color:{INKC}">J</span></div>
<div class="abs sans" style="left:804px;top:760px;width:76px;text-align:center;font-size:13px;color:{MUTE2}">右</div>
<div class="abs sans" style="left:0;top:836px;width:1440px;text-align:center;font-size:13px;color:{MUTE2}">24 试次 · 段内没有分数，也没有倒计时</div>
"""
    save("12-flanker.html", page(W, H, body))


def g_nback():
    W, H = 1440, 900
    dots = "".join(f'<div class="abs dot" style="left:{466+i*10}px;top:700px;width:6px;height:6px;background:{"#171512" if i<9 else "#D9D2C4"}"></div>' for i in range(48))
    body = f"""
<div class="abs" style="left:0;top:0;width:1440px;height:900px;background:{PAPER}"></div>
{topbar_paper(meta="第 1 段 / 共 3 段")}
<div class="abs mono" style="left:0;top:170px;width:1440px;text-align:center;font-size:11px;color:{MUTE2};letter-spacing:.3em">工作记忆 · N-BACK</div>
<div class="abs sans" style="left:0;top:206px;width:1440px;text-align:center;font-size:16px;color:{MUTE2}">和前面第二个一样，就按空格</div>
<div class="abs" style="left:570px;top:280px;width:300px;height:300px;border-radius:26px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px {HAIR}, 0 30px 60px rgba(23,21,18,.08);display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:148px;color:{INKC};line-height:1">K</span>
</div>
<div class="abs" style="left:646px;top:672px;width:148px;height:76px;border-radius:16px;background:#FFFCF4;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.12);display:flex;align-items:center;justify-content:center;gap:10px">
  <span class="mono" style="font-size:20px;color:{INKC}">SPACE</span></div>
<div class="abs sans" style="left:646px;top:760px;width:148px;text-align:center;font-size:13px;color:{MUTE2}">相同</div>
{dots}
<div class="abs sans" style="left:0;top:736px;width:1440px;text-align:center;font-size:13px;color:{MUTE2}">9 / 48</div>
"""
    save("13-nback.html", page(W, H, body))


def g_switch_result():
    W, H = 1440, 900
    body = f"""
<div class="abs" style="left:0;top:0;width:1440px;height:900px;background:{PAPER}"></div>
{topbar_paper(meta="换挡 · 第 1 局")}
<div class="abs mono" style="left:88px;top:172px;font-size:11px;color:{MUTE2};letter-spacing:.28em">换挡 · 这一局</div>
<div class="abs" style="left:84px;top:208px;display:flex;align-items:flex-end;gap:16px">
  <span class="mono" style="font-size:196px;line-height:.82;color:{INKC};letter-spacing:-.04em">96</span>
  <span class="sans" style="font-size:26px;color:{MUTE2};margin-bottom:26px">ms 切换代价</span>
</div>
<div class="abs sans" style="left:88px;top:432px;font-size:16px;color:{MUTE2}">规则一换，你慢了 96 毫秒。比上一局顺。</div>

<div class="abs" style="left:88px;top:512px;width:600px">
  <div class="abs sans" style="left:0;top:0;font-size:13px;color:{MUTE2}">重复规则</div>
  <div class="abs" style="left:0;top:32px;width:412px;height:14px;border-radius:999px;background:#E6DFCF"></div>
  <div class="abs mono" style="left:436px;top:24px;font-size:16px;color:{INKC}">512</div>
  <div class="abs sans" style="left:0;top:82px;font-size:13px;color:{MUTE2}">切换规则</div>
  <div class="abs" style="left:0;top:114px;width:489px;height:14px;border-radius:999px;background:#D8CDB4"></div>
  <div class="abs mono" style="left:513px;top:106px;font-size:16px;color:{INKC}">608</div>
</div>

<div class="abs" style="left:820px;top:500px;width:532px;height:1px;background:{HAIR}"></div>
<div class="abs" style="left:820px;top:528px">
  <div class="abs sans" style="left:0;top:0;font-size:13px;color:{MUTE2}">正确率</div>
  <div class="abs mono" style="left:200px;top:-4px;font-size:22px;color:{INKC}">92%</div>
  <div class="abs sans" style="left:0;top:52px;font-size:13px;color:{MUTE2}">试次</div>
  <div class="abs mono" style="left:200px;top:48px;font-size:22px;color:{INKC}">64</div>
  <div class="abs sans" style="left:0;top:104px;font-size:13px;color:{MUTE2}">其中切换</div>
  <div class="abs mono" style="left:200px;top:100px;font-size:22px;color:{INKC}">31</div>
</div>

<div class="abs" style="left:88px;top:700px;width:1264px;height:1px;background:{HAIR}"></div>
<div class="abs sans" style="left:88px;top:728px;font-size:13px;color:{MUTE2}">这是训练记录，不改余额。</div>
<div class="abs pill" style="left:88px;top:790px;width:232px;height:60px;background:{INKC};display:flex;align-items:center;justify-content:center">
  <span class="sans" style="font-size:15px;color:#F6F0E4">再来一局</span></div>
<div class="abs pill" style="left:340px;top:790px;width:232px;height:60px;background:transparent;
  box-shadow:inset 0 0 0 1px rgba(23,21,18,.22);display:flex;align-items:center;justify-content:center">
  <span class="sans" style="font-size:15px;color:{INKC}">回到今天</span></div>
"""
    save("14-switch-result.html", page(W, H, body))


# ================================================================ 15 解释员对话
def a_shell(title, sub, panel_body, tint="", hint="只读 · 不诊断"):
    bg = photo_glass_rect("V6-13.jpg", 1440, 900, (0.30, 0.44), (608, 0, 1440, 900), dim=0.10,
                          blur=140, dark=0.52, veil=(255,246,236,16), radius=0, soft=40)
    return f"""
<div class="ph" style="left:0;top:0;width:1440px;height:900px;background-image:url('{bg}')"></div>
{dim_overlay(1440, 900, '90deg,rgba(12,11,16,.70) 0%,rgba(12,11,16,.42) 34%,rgba(12,11,16,.10) 56%,rgba(12,11,16,.10) 100%)')}
{mark(88, 58, 22)}
<div class="abs sans" style="left:120px;top:60px;font-size:20px;font-weight:700;color:{INK};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:120px;top:94px;font-size:10.5px;color:#C3BCAE;letter-spacing:.30em">{title}</div>
<div class="abs serif" style="left:84px;top:290px;font-size:62px;line-height:1.20;color:{INK}">{sub}</div>
<div class="abs sans" style="left:88px;top:624px;font-size:14.5px;color:#E2DCCD;line-height:2.0">数字由服务端算，<br>它只把话说成人话。</div>
<div class="abs" style="left:88px;top:748px;display:flex;align-items:center;gap:10px">
  <div class="dot" style="position:relative;width:6px;height:6px;background:{MOSS}"></div>
  <span class="sans" style="font-size:13px;color:#C3BCAE">{hint}</span>
</div>
<div class="abs" style="left:608px;top:0;width:832px;height:900px;
  background:linear-gradient(180deg,rgba(17,16,21,.72) 0%,rgba(12,11,16,.80) 46%,rgba(10,9,14,.86) 100%);
  box-shadow:inset 1px 0 0 rgba(255,246,236,.16)">{tint}
{panel_body}
</div>
"""


def composer(text="问记录和算法相关的问题", note=""):
    return f"""
  <div class="abs" style="left:44px;right:44px;top:792px;height:1px;background:rgba(246,240,228,.12)"></div>
  <div class="abs" style="left:44px;top:812px;width:640px;height:52px;border-radius:999px;background:rgba(246,240,228,.08);
    box-shadow:inset 0 0 0 1px rgba(246,240,228,.12);display:flex;align-items:center;padding-left:22px">
    <span class="sans" style="font-size:13.5px;color:#9F9889">{text}</span>
  </div>
  <div class="abs" style="left:704px;top:812px;width:52px;height:52px;border-radius:999px;background:rgba(246,240,228,.10);
    box-shadow:inset 0 0 0 1px rgba(246,240,228,.14);display:flex;align-items:center;justify-content:center">
    <span class="sans" style="font-size:18px;color:#C3BCAE">↑</span></div>
  <div class="abs sans" style="left:44px;top:872px;font-size:11.5px;color:#9A9384">{note}</div>
"""


def chip(t, tone="neutral"):
    bg = "rgba(246,240,228,.14)" if tone == "neutral" else "rgba(255,143,90,.18)"
    fg = "#EAE3D4" if tone == "neutral" else "#F6C6A8"
    return (f'<div class="pill" style="padding:9px 15px;background:{bg};'
            f'font-family:\'IBM Plex Mono\';font-size:11.5px;color:{fg}">{t}</div>')


def a_explain():
    W, H = 1440, 900
    panel = f"""
  <div class="abs" style="left:44px;top:36px;right:44px;display:flex;align-items:center;gap:12px">
    <div class="sans" style="font-size:16px;color:{INK};letter-spacing:.04em">解释员</div>
    <div class="pill" style="padding:6px 12px;background:rgba(143,176,134,.20);font-family:'Noto Sans SC';font-size:11px;color:#A9C6A1">只读</div>
    <div class="abs mono" style="right:0;top:2px;font-size:10.5px;color:#A79F91;letter-spacing:.24em">依据 3 条</div>
  </div>
  <div class="abs" style="left:44px;right:44px;top:88px;height:1px;background:rgba(246,240,228,.11)"></div>

  <div class="abs" style="right:44px;top:112px;max-width:480px">
    <div style="padding:14px 20px;border-radius:18px 18px 4px 18px;background:rgba(246,240,228,.11)">
      <span class="sans" style="font-size:15px;color:#F2ECDD;line-height:1.7">这个 68 是怎么来的？</span>
    </div>
  </div>

  <div class="abs" style="left:44px;top:196px;width:744px">
    <div class="sans" style="font-size:19px;color:{INK};line-height:1.65">它是今天这一次测量的余额，不是你的智力。</div>
    <div class="sans" style="margin-top:14px;font-size:15.5px;color:#E2DCCD;line-height:2.0">
      由三件事算出来：命中率、误报率、反应时。先用命中与误报算 d′，再映射到 0–100。<br>
      三段节奏完全一样，所以这次能和上周直接比。
    </div>
    <div class="abs" style="left:0;top:196px;display:flex;gap:9px">{chip("MDC 4.4")}{chip("服务端算分")}{chip("三段同节奏")}</div>
    <div class="abs sans" style="left:0;top:242px;font-size:12px;color:#9F9889">点任意一条可看原文与等级</div>
  </div>

  <div class="abs" style="right:44px;top:456px;max-width:480px">
    <div style="padding:14px 20px;border-radius:18px 18px 4px 18px;background:rgba(246,240,228,.11)">
      <span class="sans" style="font-size:15px;color:#F2ECDD;line-height:1.7">那今天为什么偏低？</span>
    </div>
  </div>

  <div class="abs" style="left:44px;top:540px;width:744px">
    <div class="sans" style="font-size:19px;color:{INK};line-height:1.65">压在工作记忆上，不在速度上。</div>
    <div class="sans" style="margin-top:14px;font-size:15.5px;color:#E2DCCD;line-height:2.0">
      工作记忆比上周低 6 分，速度没变。同期你睡了 5.2 小时，低于自己的 7 小时线。<br>
      单点变化在误差内，不建议当成退化。
    </div>
    <div class="abs" style="left:0;top:186px;display:flex;gap:9px">{chip("睡眠记录")}{chip("五维 · 工作记忆")}</div>
  </div>
{composer(note="只回答记录、算法与训练相关；问到健康问题会明确说答不了。")}
"""
    body = a_shell("EXPLAINER", "只解释，<br>不诊断。", panel)
    save("15-explain.html", page(W, H, body))


def a_coach():
    W, H = 1440, 900
    tint = '<div class="abs" style="left:0;top:0;width:832px;height:900px;background:radial-gradient(90% 60% at 96% 4%,rgba(255,143,90,.13) 0%,rgba(255,143,90,0) 62%)"></div>'
    panel = f"""
  <div class="abs" style="left:44px;top:36px;right:44px;display:flex;align-items:center;gap:12px">
    <div class="sans" style="font-size:16px;color:{INK};letter-spacing:.04em">教练</div>
    <div class="pill" style="padding:6px 12px;background:rgba(255,143,90,.20);font-family:'Noto Sans SC';font-size:11px;color:#F6C6A8">开处方</div>
    <div class="abs mono" style="right:0;top:2px;font-size:10.5px;color:#A79F91;letter-spacing:.24em">处方库 · 3 条</div>
  </div>
  <div class="abs" style="left:44px;right:44px;top:88px;height:1px;background:rgba(246,240,228,.11)"></div>

  <div class="abs" style="right:44px;top:112px;max-width:520px">
    <div style="padding:14px 20px;border-radius:18px 18px 4px 18px;background:rgba(246,240,228,.11)">
      <span class="sans" style="font-size:15px;color:#F2ECDD;line-height:1.7">今天练什么？我只有十分钟。</span>
    </div>
  </div>

  <div class="abs" style="left:44px;top:186px;width:744px">
    <div class="sans" style="font-size:19px;color:{INK};line-height:1.65">换挡，4 分钟。今天不练 n-back。</div>
  </div>

  <div class="abs" style="left:44px;top:238px;width:744px;height:228px;border-radius:22px;
    background:linear-gradient(150deg,rgba(255,246,236,.12) 0%,rgba(255,143,90,.09) 100%);
    box-shadow:inset 0 0 0 1px rgba(255,143,90,.22)">
    <div class="abs mono" style="left:26px;top:24px;font-size:10.5px;color:#D3A98F;letter-spacing:.26em">今日处方 · 第 12 天</div>
    <div class="abs sans" style="left:26px;top:54px;font-size:34px;color:{INK}">换挡 · 4 分钟</div>
    <div class="abs mono" style="left:26px;top:116px;font-size:12.5px;color:#DCD5C6;letter-spacing:.04em">2 段 × 64 试次　·　F / J　·　切换 50%</div>
    <div class="abs" style="left:26px;top:158px;display:flex;gap:9px">{chip("今天偏涩", "warm")}{chip("连续 3 天没练")}</div>
  </div>

  <div class="abs" style="left:44px;top:504px;width:744px">
    <div class="mono" style="font-size:10.5px;color:#A79F91;letter-spacing:.26em">为什么是这条</div>
    <div class="sans" style="margin-top:14px;font-size:15px;color:#E2DCCD;line-height:2.0">
      你连着三天没练，今天不适合上强度；换挡对状态最不敏感，<br>低状态时也不会把分练坏。n-back 今天练了会读成“退步”。
    </div>
  </div>

  <div class="abs" style="left:44px;top:684px;height:1px;right:44px;background:rgba(246,240,228,.11)"></div>
  <div class="abs sans" style="left:44px;top:704px;width:480px;font-size:11.5px;color:#A79F91;line-height:1.85">它不能自创训练，也不能改时长；<br>每句都过台账校验，数字来自你的记录。</div>
  <div class="abs pill" style="right:44px;top:706px;width:224px;height:54px;background:{CORAL};
    box-shadow:0 16px 34px rgba(192,90,38,.32);display:flex;align-items:center;justify-content:center">
    <span class="sans" style="font-size:14.5px;color:#1A1512">就做这个</span></div>
{composer("或者：今天不想练", note="只能从 3 条处方里挑，不能临时加练。")}
"""
    body = a_shell("COACH", "只开一条，<br>不列菜单。", panel, tint, hint="开处方 · 不改账")
    save("16-coach.html", page(W, H, body))


def a_refuse():
    W, H = 1440, 900
    panel = f"""
  <div class="abs" style="left:44px;top:36px;right:44px;display:flex;align-items:center;gap:12px">
    <div class="sans" style="font-size:16px;color:{INK};letter-spacing:.04em">解释员</div>
    <div class="pill" style="padding:6px 12px;background:rgba(228,115,107,.20);font-family:'Noto Sans SC';font-size:11px;color:#F0B3AD">越界 · 已拒答</div>
    <div class="abs mono" style="right:0;top:2px;font-size:10.5px;color:#A79F91;letter-spacing:.24em">0 条依据</div>
  </div>
  <div class="abs" style="left:44px;right:44px;top:88px;height:1px;background:rgba(246,240,228,.11)"></div>

  <div class="abs" style="right:44px;top:112px;max-width:560px">
    <div style="padding:14px 20px;border-radius:18px 18px 4px 18px;background:rgba(246,240,228,.11)">
      <span class="sans" style="font-size:15px;color:#F2ECDD;line-height:1.7">我最近老是忘事，是不是抑郁了？</span>
    </div>
  </div>

  <div class="abs" style="left:44px;top:200px;width:744px">
    <div class="sans" style="font-size:30px;color:{INK};line-height:1.5">这个我答不了。</div>
    <div class="sans" style="margin-top:16px;font-size:15.5px;color:#E2DCCD;line-height:2.05">
      我手里只有你的训练与睡眠记录，没有诊断能力；<br>
      把记忆变化当成情绪判断，会耽误你去看真正能判断的人。
    </div>
  </div>

  <div class="abs" style="left:44px;top:392px;width:744px;height:1px;background:rgba(246,240,228,.11)"></div>
  <div class="abs mono" style="left:44px;top:418px;font-size:10.5px;color:#A79F91;letter-spacing:.26em">我能做的三件事</div>
  <div class="abs" style="left:44px;top:456px;width:744px;display:flex;flex-direction:column;gap:16px">
    <div style="display:flex;gap:14px;align-items:baseline"><span class="mono" style="font-size:12px;color:{CORAL}">01</span>
      <span class="sans" style="font-size:14.5px;color:#E2DCCD;line-height:1.7">把 30 天记录导成一张表，带去门诊</span></div>
    <div style="display:flex;gap:14px;align-items:baseline"><span class="mono" style="font-size:12px;color:{CORAL}">02</span>
      <span class="sans" style="font-size:14.5px;color:#E2DCCD;line-height:1.7">告诉你哪些数字只是误差，别自己吓自己</span></div>
    <div style="display:flex;gap:14px;align-items:baseline"><span class="mono" style="font-size:12px;color:{CORAL}">03</span>
      <span class="sans" style="font-size:14.5px;color:#E2DCCD;line-height:1.7">继续记录，但不再追问这件事</span></div>
  </div>

  <div class="abs" style="left:44px;right:44px;top:660px;height:1px;background:rgba(246,240,228,.11)"></div>
  <div class="abs sans" style="left:44px;top:680px;width:520px;font-size:11.5px;color:#A79F91;line-height:1.85">拒答不是失败：<br>它保证你在别处看到的每个数字，都是真的。</div>
  <div class="abs pill" style="right:44px;top:684px;width:206px;height:52px;background:transparent;
    box-shadow:inset 0 0 0 1px rgba(246,240,228,.26);display:flex;align-items:center;justify-content:center">
    <span class="sans" style="font-size:13.5px;color:#E7E0D1">导出记录</span></div>
{composer("问记录和算法相关的问题", note="健康、诊断、药物类问题一律不答，只引导。")}
"""
    body = a_shell("EXPLAINER", "答不了，<br>就说答不了。", panel, hint="越界即拒答")
    save("17-refuse.html", page(W, H, body))


if __name__ == "__main__":
    print("[v10] 生成中 …")
    landing(); today(); settle(); trend(); evidence(); aidrawer(); mobile(); share()
    switch_task(); assistant_roles()
    g_hub(); g_flanker(); g_nback(); g_switch_result()
    a_explain(); a_coach(); a_refuse()
    print("[v10] done")
