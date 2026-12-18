# -*- coding: utf-8 -*-
"""v8 美术版：真彩色摄影 + 分区压暗 + 玻璃 + 大字阶。

与 v4 的根本差别（v4 的病）：
  v4 把照片 duotone 成 灰(110,104,98)，再全局 scrim 压到 mean 0.15 —— 照片变成灰泥，页面「平」。
  v8 保留照片颜色（中间调提饱和），只在文字区做椭圆形压暗（二分搜索最小遮蔽），
  并用 split-tone 把暗部往墨、亮部往暖纸推，得到「有颜色的暗场」而不是「灰场」。

输出：docs/design/v8/bg-*.jpg 与 docs/design/html-v8/*.html
"""
import base64, io, json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # docs/design
assert os.path.isdir(os.path.join(D, "v6", "art-sd", "ui")), D
ART = os.path.join(D, "v6", "art-sd", "ui")
V8 = os.path.join(D, "v8")
OUT = os.path.join(D, "html-v8")
os.makedirs(V8, exist_ok=True); os.makedirs(OUT, exist_ok=True)

PAPER = (246, 242, 233)
INK = (23, 21, 18)
CREAM = (239, 233, 220)
CREAM2 = (181, 174, 160)
VERM = (176, 73, 29)
GLOW = (255, 143, 90)
LIME = (214, 242, 95)
FOG = (46, 122, 111)
MOSS = (143, 176, 134)


def lum(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(fg, bg):
    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def cover(im, W, H, bias=(0.5, 0.46)):
    r = max(W / im.width, H / im.height)
    im2 = im.resize((max(W, int(im.width * r + .5)), max(H, int(im.height * r + .5))), Image.LANCZOS)
    x = int((im2.width - W) * bias[0]); y = int((im2.height - H) * bias[1])
    return im2.crop((x, y, x + W, y + H))


def grade(im, sat=1.22, warm=0.20):
    """保留颜色：中间调提饱和 → 暗部推墨 → 亮部推暖纸。"""
    arr = np.asarray(im.convert("RGB"), np.float32) / 255.0
    g = arr @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    # 中间调加权提饱和（暗部/亮部保持中性，避免脏边）
    w = np.clip(1.0 - np.abs(g - 0.45) / 0.55, 0, 1)[..., None]
    arr = g[..., None] + (arr - g[..., None]) * (1.0 + (sat - 1.0) * w)
    # split tone
    s = np.clip((g - 0.04) / 0.9, 0, 1)[..., None]
    dk = np.array([0.055, 0.052, 0.075], np.float32)      # 墨紫黑
    hl = np.array([1.0, 0.945, 0.875], np.float32)        # 暖纸高光
    arr = arr * (1 - 0.34 * (1 - s)) + dk * 0.34 * (1 - s)
    arr = arr * (1 - warm * s ** 2) + hl * (warm * s ** 2)
    # 柔和 S 曲线
    arr = np.clip(arr, 0, 1)
    arr = arr * arr * (3 - 2 * arr) * 0.35 + arr * 0.65
    return np.clip(arr * 255, 0, 255)


def add_light(arr, W, H, cx, cy, rx, ry, peak, tint, mode="screen"):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    a = (np.clip(1 - d, 0, 1) ** 2.2 * peak)[..., None]
    if mode == "screen":
        return 255 - (255 - arr) * (1 - a) - a * 0
    return arr * (1 - a) + np.array(tint, np.float32) * a


def glow_add(arr, W, H, cx, cy, rx, ry, peak, tint):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    a = (np.clip(1 - d, 0, 1) ** 2.4 * peak)[..., None]
    return arr + np.array(tint, np.float32) * a


def vignette(arr, W, H, strength=0.42):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    a = (np.clip((d - 0.55) / 0.9, 0, 1) ** 1.6 * strength)[..., None]
    return arr * (1 - a)


def grain(arr, H, W, strength=5, seed=20261205):
    rng = np.random.default_rng(seed)
    tile = rng.integers(0, 255, (512, 512)).astype(np.float32)
    t = np.tile(tile, (H // 512 + 1, W // 512 + 1))[:H, :W][..., None]
    return np.clip(arr + (t - 127.5) * (strength / 127.5), 0, 255)


def zone_alpha(H, W, zones, k, base=0.0):
    """椭圆晕影：每个文字区一个软椭圆，取 max；乘系数 k，再叠底噪。"""
    yy, xx = np.mgrid[0:H, 0:W]
    a = np.zeros((H, W), np.float32)
    for (x, y, w, h) in zones:
        cx, cy = x + w / 2, y + h / 2
        rx, ry = max(w * 0.72, 90), max(h * 0.95, 60)
        d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        a = np.maximum(a, np.clip(1 - d, 0, 1) ** 0.45)
    return np.clip(a * k + base, 0, 1)


def apply_scrim(arr, alpha):
    return arr * (1 - alpha[..., None]) + np.array([10, 9, 12], np.float32) * alpha[..., None]


def zone_max_lum(arr, zones):
    """每个文字区取 p96 亮度（最亮处决定对比度）。"""
    out = []
    for (x, y, w, h) in zones:
        sub = arr[max(0, y):y + h, max(0, x):x + w]
        if sub.size == 0:
            out.append(0.0); continue
        v = sub.reshape(-1, 3)
        l = (0.2126 * v[:, 0] + 0.7152 * v[:, 1] + 0.0722 * v[:, 2]) / 255.0
        out.append(float(np.percentile(l, 96)))
    return out


def converge(arr0, H, W, zones, fg, target=4.7, base=0.0, lo=0.0, hi=1.0):
    """二分搜索最小遮蔽系数 k，使所有文字区对比度达标。"""
    best = None
    for _ in range(18):
        mid = (lo + hi) / 2
        a = zone_alpha(H, W, zones, mid, base)
        arr = apply_scrim(arr0, a)
        ls = zone_max_lum(arr, zones)
        ok = all(ratio(fg, tuple([int(c) for c in arr0[0, 0]])) >= 0 for _ in [0])
        ratios = [ratio(fg, tuple(int(255 * l) for _ in range(3))) if False else None for l in ls]
        # 直接用亮度反解背景色（近似灰度）
        rr = []
        for l in ls:
            bg = int(round(l * 255))
            rr.append(ratio(fg, (bg, bg, bg)))
        if min(rr) >= target:
            best = (mid, min(rr), arr)
            hi = mid
        else:
            lo = mid
    if best is None:
        a = zone_alpha(H, W, zones, 1.0, base)
        arr = apply_scrim(arr0, a)
        rr = [ratio(fg, (int(round(l * 255)),) * 3) for l in zone_max_lum(arr, zones)]
        return 1.0, min(rr), arr
    return best


def build(name, W, H, photo, zones, lights, bias=(0.5, 0.46), sat=1.10, vig=0.30,
          base=0.0, grain_s=5, fg=CREAM, target=4.85, expo=0.88, gamma=0.98, bands=None):
    im = cover(Image.open(os.path.join(ART, photo)), W, H, bias)
    arr = grade(im, sat=sat)
    # 曝光下沉：把照片压回暗场（v8 的关键，否则整页发灰发白）
    arr = np.clip(arr / 255.0, 0, 1) ** gamma * expo * 255.0
    # 纵向照片带：给长页面补画面，羽化上下边
    for (y0, y1, ph, pb, al) in (bands or []):
        hh = y1 - y0
        band = cover(Image.open(os.path.join(ART, ph)), W, hh, pb)
        b = grade(band, sat=sat)
        b = np.clip(b / 255.0, 0, 1) ** gamma * expo * 255.0
        ramp = max(1, min(240, hh // 3))
        yy = np.arange(hh, dtype=np.float32)
        m = np.clip(yy / ramp, 0, 1)[:, None] * np.clip((hh - 1 - yy) / ramp, 0, 1)[:, None]
        m = (m * al)[..., None]
        arr[y0:y1] = arr[y0:y1] * (1 - m) + b * m
    for (cx, cy, rx, ry, peak, tint) in lights:
        arr = glow_add(arr, W, H, cx, cy, rx, ry, peak, tint)
    arr = vignette(arr, W, H, vig)
    arr = np.clip(arr, 0, 255)
    k, worst, arr2 = converge(arr, H, W, zones, fg, target=target, base=base)
    arr2 = grain(arr2, H, W, grain_s)
    img = Image.fromarray(np.clip(arr2, 0, 255).astype(np.uint8))
    p = os.path.join(V8, f"bg-{name}.jpg")
    img.save(p, quality=90, optimize=True)
    ls = zone_max_lum(arr2, zones)
    rr = [round(ratio(fg, (int(round(l * 255)),) * 3), 2) for l in ls]
    print(f"  bg-{name:9s} {os.path.getsize(p)//1024:4d}KB  k={k:.2f}  min={worst:.2f}  zones={rr}")
    return p


def b64(p):
    return base64.b64encode(open(p, "rb").read()).decode()


COMMON = """
*{margin:0;padding:0;box-sizing:border-box;}
html,body{overflow:hidden;position:relative;-webkit-font-smoothing:antialiased;
  text-rendering:geometricPrecision;}
.bg{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;}
.serif{font-family:"Noto Serif SC",serif;font-weight:900;}
.sans{font-family:"Noto Sans SC",sans-serif;}
.mono{font-family:"IBM Plex Mono",monospace;font-weight:500;font-variant-numeric:tabular-nums;}
.abs{position:absolute;}
.glass{background:rgba(24,22,28,.42);
  -webkit-backdrop-filter:blur(26px) saturate(1.35);
  backdrop-filter:blur(26px) saturate(1.35);
  box-shadow:inset 0 1px 0 rgba(255,246,236,.28),inset 0 0 0 1px rgba(255,246,236,.10),
             0 2px 6px rgba(0,0,0,.34),0 42px 84px rgba(0,0,0,.52);}
.glassLight{background:rgba(255,250,242,.30);
  -webkit-backdrop-filter:blur(26px) saturate(1.3);
  backdrop-filter:blur(26px) saturate(1.3);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.62),inset 0 0 0 1px rgba(255,255,255,.16),
             0 2px 6px rgba(23,21,18,.10),0 42px 84px rgba(23,21,18,.20);}
.pill{border-radius:999px;}
"""


def page(w, h, body, bg):
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>
{COMMON}
</style></head><body style="width:{w}px;height:{h}px">
<img class="bg" src="data:image/jpeg;base64,{bg}">
{body}
</body></html>"""


def save(name, html):
    p = os.path.join(OUT, name)
    open(p, "w", encoding="utf-8").write(html)
    print(f"  {name:26s} {os.path.getsize(p)//1024:4d}KB")
    return p


# ============================ 01 落地 ============================
def landing():
    W, H = 1440, 2716
    zones = [(88, 40, 120, 40),          # 品牌
             (88, 470, 700, 300),        # 主标题
             (88, 800, 620, 90),         # 副标
             (88, 930, 320, 80),         # CTA
             (88, 1240, 620, 120),       # 巨型 68 标题
             (88, 2000, 520, 140),       # 定价
             (960, 470, 400, 470)]       # 右侧玻璃卡
    lights = [(1080, 210, 1500, 900, 42, GLOW),
              (250, 760, 520, 360, 26, FOG),
              (1180, 640, 220, 220, 16, LIME)]
    bg = build("landing", W, H, "landing-art.jpg", zones, lights, bias=(0.5, 0.34), base=0.16, expo=0.95, gamma=1.00,
               bands=[(1080, 1780, "ART-09.jpg", (0.55, 0.35), 0.62),
                      (1700, 2300, "ART-11.jpg", (0.5, 0.4), 0.58),
                      (2240, 2716, "ART-06.jpg", (0.5, 0.5), 0.50)])
    B = b64(bg)
    body = f"""
<div class="abs sans" style="left:88px;top:40px;font-size:21px;font-weight:700;color:#F4EEE2;letter-spacing:.12em">回神</div>
<div class="abs mono" style="left:88px;top:72px;font-size:11px;color:#B5AEA0;letter-spacing:.34em">RESNAP</div>
<div class="abs sans" style="left:1050px;top:52px;font-size:15px;color:#C9C2B4">证据</div>
<div class="abs sans" style="left:1140px;top:52px;font-size:15px;color:#C9C2B4">定价</div>
<div class="abs sans glass pill" style="left:1232px;top:38px;width:120px;height:44px;display:flex;align-items:center;justify-content:center;font-size:14px;color:#F4EEE2">打开</div>

<div class="abs serif" style="left:88px;top:452px;font-size:184px;line-height:1;color:#F6F0E4;letter-spacing:-.02em">雾会散。</div>
<div class="abs sans" style="left:92px;top:800px;font-size:26px;line-height:1.5;color:#D8D1C3">每天四分钟，把脑子还给自己。</div>
<div class="abs pill" style="left:88px;top:930px;width:300px;height:76px;background:{'#FF8F5A'};display:flex;align-items:center;justify-content:center;box-shadow:0 18px 44px rgba(255,143,90,.32)">
  <span class="sans" style="font-size:19px;font-weight:700;color:#141216">免费测一次 · 6 分钟</span></div>
<div class="abs mono" style="left:412px;top:956px;font-size:12px;color:#A9A296;letter-spacing:.16em">无需注册</div>

<div class="abs glass" style="left:960px;top:470px;width:392px;height:470px;border-radius:26px;padding:38px 36px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.3em">TODAY</div>
  <div class="mono" style="font-size:132px;line-height:1;color:#F6F0E4;margin-top:14px">68</div>
  <div class="sans" style="font-size:15px;color:#C9C2B4;margin-top:-6px">偏涩 · 比平时低 4 分</div>
  <div style="height:1px;background:rgba(255,246,236,.14);margin:26px 0 20px"></div>
  <div class="sans" style="font-size:13px;color:#8F887C;line-height:2.1">工作记忆<br>注意控制<br>加工速度</div>
  <div class="mono" style="position:absolute;right:36px;top:302px;font-size:13px;color:#D8D1C3;line-height:2.1;text-align:right">72<br>58<br>64</div>
</div>

<div class="abs serif" style="left:88px;top:1240px;font-size:78px;line-height:1.12;color:#F6F0E4">测一次，<br>开处方。</div>
<div class="abs mono" style="left:640px;top:1240px;font-size:360px;line-height:.86;color:#F6F0E4;letter-spacing:-.03em">68</div>
<div class="abs mono" style="left:648px;top:1600px;font-size:12px;color:#8F887C;letter-spacing:.28em">脑力余额 · 0–100</div>

<div class="abs" style="left:88px;top:1810px;width:1264px;height:1px;background:rgba(255,246,236,.14)"></div>
<div class="abs serif" style="left:88px;top:1868px;font-size:34px;color:#EFE9DC">哪些敢说</div>
<div class="abs sans" style="left:88px;top:1952px;font-size:17px;color:#B5AEA0;text-decoration:line-through">练一周变聪明</div>
<div class="abs sans" style="left:88px;top:2002px;font-size:17px;color:#B5AEA0;text-decoration:line-through">提升 IQ</div>
<div class="abs sans" style="left:560px;top:1952px;font-size:17px;color:#D8D1C3">熬夜后更清醒 · 有据</div>
<div class="abs sans" style="left:560px;top:2002px;font-size:17px;color:#D8D1C3">睡得够的周更好 · 有据</div>
<div class="abs sans" style="left:1000px;top:1952px;font-size:17px;color:#FF8F5A">练两周见效 · 待证</div>

<div class="abs" style="left:88px;top:2120px;width:1264px;height:1px;background:rgba(255,246,236,.14)"></div>
<div class="abs mono" style="left:88px;top:2172px;font-size:72px;color:#F6F0E4">¥0</div>
<div class="abs sans" style="left:88px;top:2262px;font-size:14px;color:#8F887C">开始测</div>
<div class="abs mono" style="left:640px;top:2172px;font-size:72px;color:#F6F0E4">¥18</div>
<div class="abs sans" style="left:640px;top:2262px;font-size:14px;color:#8F887C">每月 / 或 ¥128 年</div>

<div class="abs" style="left:88px;top:2452px;width:1264px;height:1px;background:rgba(255,246,236,.14)"></div>
<div class="abs mono" style="left:88px;top:2500px;font-size:12px;color:#6E675C;letter-spacing:.24em">回神 · 2026</div>
"""
    return save("01-landing.html", page(W, H, body, B))


# ============================ 02 今天 ============================
def today():
    W, H = 1440, 1024
    zones = [(88, 120, 520, 120), (88, 250, 300, 210), (88, 470, 460, 60),
             (88, 560, 40, 26), (88, 600, 320, 30),
             (88, 680, 300, 76), (88, 800, 420, 40),
             (700, 96, 620, 60), (700, 170, 640, 290), (700, 500, 620, 120),
             (700, 640, 640, 200), (700, 880, 640, 90)]
    lights = [(420, 300, 900, 700, 34, GLOW), (1200, 820, 620, 420, 22, FOG), (1080, 180, 200, 200, 14, LIME)]
    bg = build("today", W, H, "ART-04.jpg", zones, lights, bias=(0.52, 0.40), base=0.08)
    B = b64(bg)
    body = f"""
<div class="abs sans" style="left:88px;top:52px;font-size:19px;font-weight:700;color:#F4EEE2;letter-spacing:.12em">回神</div>
<div class="abs mono" style="left:1200px;top:52px;font-size:13px;color:#B5AEA0">THU 14:10</div>
<div class="abs glass pill" style="left:1290px;top:42px;width:66px;height:34px;display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:12px;color:#D6F25F">12 天</span></div>

<div class="abs mono" style="left:88px;top:120px;font-size:11px;color:#8F887C;letter-spacing:.3em">BRAIN BALANCE</div>
<div class="abs mono" style="left:80px;top:246px;font-size:268px;line-height:.86;color:#F7F1E5;letter-spacing:-.04em">68</div>
<div class="abs serif" style="left:88px;top:468px;font-size:44px;line-height:1;color:#F0EADD">偏涩</div>
<div class="abs sans" style="left:88px;top:560px;font-size:17px;color:#C9C2B4">比平时低 4 分</div>
<div class="abs pill" style="left:88px;top:672px;width:308px;height:70px;background:#FF8F5A;display:flex;align-items:center;justify-content:center;box-shadow:0 16px 40px rgba(255,143,90,.30)">
  <span class="sans" style="font-size:19px;font-weight:700;color:#141216">开始今日训练</span></div>
<div class="abs mono" style="left:88px;top:770px;font-size:11px;color:#8F887C;letter-spacing:.2em">4 分钟 · 3 个模块</div>
<div class="abs sans" style="left:88px;top:830px;font-size:14px;color:#8FB086">今天练短一点，别硬扛。</div>

<div class="abs glass" style="left:700px;top:96px;width:652px;height:196px;border-radius:22px;padding:26px 30px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">7 天</div>
  <div class="mono" style="font-size:64px;line-height:1;color:#F6F0E4;margin-top:10px">66</div>
  <div class="sans" style="position:absolute;left:180px;top:52px;font-size:15px;color:#C9C2B4">区间 62–71 · 在误差内</div>
  <svg style="position:absolute;right:26px;top:30px" width="330" height="130" viewBox="0 0 330 130">
    <defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FF8F5A" stop-opacity=".38"/><stop offset="1" stop-color="#FF8F5A" stop-opacity="0"/></linearGradient></defs>
    <path d="M0,60 L47,54 L94,66 L141,48 L188,58 L235,40 L282,44 L330,36 L330,86 L282,90 L235,84 L188,96 L141,90 L94,104 L47,96 L0,92 Z" fill="url(#g1)"/>
    <path d="M0,76 L47,74 L94,84 L141,68 L188,77 L235,62 L282,67 L330,61" fill="none" stroke="#F2ECDE" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="330" cy="61" r="4.5" fill="#D6F25F"/>
  </svg>
</div>

<div class="abs glass" style="left:700px;top:320px;width:652px;height:300px;border-radius:22px;padding:30px 32px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">五维</div>
  <div class="sans" style="font-size:14px;color:#C9C2B4;line-height:2.5;margin-top:16px">
    工作记忆<br>注意控制<br>加工速度<br>认知灵活<br>情景记忆</div>
  <div class="mono" style="position:absolute;right:32px;top:56px;font-size:14px;color:#F6F0E4;line-height:2.5;text-align:right">
    72 &nbsp;·&nbsp; 68<br>58 &nbsp;·&nbsp; 54<br>64 &nbsp;·&nbsp; 63<br>46 &nbsp;·&nbsp; 44<br>51 &nbsp;·&nbsp; 49</div>
</div>

<div class="abs glass" style="left:700px;top:648px;width:652px;height:150px;border-radius:22px;padding:26px 32px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">今日处方</div>
  <div class="sans" style="font-size:17px;color:#EFE9DC;margin-top:14px">工作记忆 · 注意控制 · 轻切换</div>
  <div class="mono" style="position:absolute;right:32px;bottom:24px;font-size:12px;color:#8F887C;letter-spacing:.16em">难度自适应</div>
</div>

<div class="abs glass" style="left:700px;top:826px;width:652px;height:120px;border-radius:22px;padding:24px 32px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">恢复</div>
  <div class="sans" style="font-size:16px;color:#8FB086;margin-top:12px">昨晚睡了 5 小时 40 分 — 今晚早 40 分钟，比多练一组有用。</div>
</div>
"""
    return save("02-today.html", page(W, H, body, B))


# ============================ 03 结算 ============================
def settle():
    W, H = 1440, 1024
    zones = [(88, 120, 560, 60), (88, 190, 700, 170), (88, 380, 620, 60),
             (88, 470, 560, 250), (88, 780, 640, 120),
             (760, 120, 560, 260), (760, 470, 560, 300), (760, 800, 560, 120)]
    lights = [(380, 240, 900, 620, 34, GLOW), (1180, 200, 520, 380, 20, FOG)]
    bg = build("settle", W, H, "ART-14.jpg", zones, lights, bias=(0.5, 0.34), base=0.10)
    B = b64(bg)
    body = f"""
<div class="abs mono" style="left:88px;top:120px;font-size:11px;color:#8F887C;letter-spacing:.3em">第 12 天 · 4 分 10 秒</div>
<div class="abs serif" style="left:84px;top:186px;font-size:142px;line-height:1;color:#F8F2E6;letter-spacing:-.02em">清了一次</div>
<div class="abs mono" style="left:92px;top:372px;font-size:22px;color:#D6F25F">+0.3</div>
<div class="abs sans" style="left:150px;top:372px;font-size:20px;color:#C9C2B4">还在误差里（±0.9）</div>

<div class="abs glass" style="left:88px;top:470px;width:600px;height:270px;border-radius:22px;padding:30px 34px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">五维 · 本次 / 上次</div>
  <div class="sans" style="font-size:15px;color:#C9C2B4;line-height:2.35;margin-top:14px">工作记忆<br>注意控制<br>加工速度</div>
  <div class="mono" style="position:absolute;right:34px;top:52px;font-size:16px;color:#F6F0E4;line-height:2.35;text-align:right">72<br>58<br>64</div>
</div>

<div class="abs glass" style="left:88px;top:780px;width:600px;height:150px;border-radius:22px;padding:26px 34px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">这次练了</div>
  <div class="sans" style="font-size:16px;color:#EFE9DC;margin-top:12px">工作记忆 2 组 · 注意控制 1 组 · 轻切换 1 组</div>
</div>

<div class="abs glass" style="left:760px;top:120px;width:560px;height:270px;border-radius:22px;padding:28px 30px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">7 天</div>
  <svg style="margin-top:16px" width="500" height="180" viewBox="0 0 500 180">
    <defs><linearGradient id="g2" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FF8F5A" stop-opacity=".36"/><stop offset="1" stop-color="#FF8F5A" stop-opacity="0"/></linearGradient></defs>
    <path d="M0,70 L72,62 L143,78 L215,56 L286,66 L358,46 L429,52 L500,42 L500,120 L429,126 L358,116 L286,130 L215,124 L143,138 L72,128 L0,124 Z" fill="url(#g2)"/>
    <path d="M0,96 L72,94 L143,106 L215,88 L286,98 L358,80 L429,86 L500,78" fill="none" stroke="#F2ECDE" stroke-width="2.6" stroke-linecap="round"/>
    <circle cx="500" cy="78" r="5" fill="#D6F25F"/>
  </svg>
</div>

<div class="abs glass" style="left:760px;top:430px;width:560px;height:340px;border-radius:22px;padding:30px 34px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">下一步</div>
  <div class="sans" style="font-size:22px;color:#EFE9DC;line-height:1.75;margin-top:16px">明天换个时间练。<br>你最近三次都在 14:00 后。</div>
  <div class="abs" style="left:34px;bottom:34px;width:180px;height:56px;border-radius:999px;background:#FF8F5A;display:flex;align-items:center;justify-content:center">
    <span class="sans" style="font-size:16px;font-weight:700;color:#141216">看依据</span></div>
</div>

<div class="abs sans" style="left:760px;top:820px;font-size:14px;color:#8F887C">个体差异大，不作诊断。</div>
"""
    return save("03-settlement.html", page(W, H, body, B))


# ============================ 04 趋势 ============================
def trend():
    W, H = 1440, 1024
    zones = [(88, 96, 560, 60), (88, 160, 700, 230), (88, 430, 620, 60),
             (88, 520, 640, 380), (760, 96, 580, 60), (760, 160, 600, 240),
             (760, 430, 600, 300), (760, 770, 600, 130)]
    lights = [(980, 260, 1000, 640, 30, GLOW), (200, 840, 520, 340, 20, FOG)]
    bg = build("trend", W, H, "ART-09.jpg", zones, lights, bias=(0.5, 0.36), base=0.10)
    B = b64(bg)
    body = f"""
<div class="abs mono" style="left:88px;top:96px;font-size:11px;color:#8F887C;letter-spacing:.3em">30 天</div>
<div class="abs mono" style="left:80px;top:150px;font-size:250px;line-height:.86;color:#F8F2E6;letter-spacing:-.04em">68</div>
<div class="abs sans" style="left:92px;top:410px;font-size:20px;color:#C9C2B4">区间 62–71 · 基线 66</div>

<div class="abs glass" style="left:88px;top:520px;width:640px;height:380px;border-radius:22px;padding:28px 30px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">折线 · 区间带 · 复测点</div>
  <svg style="margin-top:20px" width="580" height="290" viewBox="0 0 580 290">
    <defs><linearGradient id="g3" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#7FD4C6" stop-opacity=".28"/><stop offset="1" stop-color="#7FD4C6" stop-opacity="0"/></linearGradient></defs>
    <path d="M0,96 L83,88 L166,104 L249,80 L332,90 L415,68 L498,74 L580,58 L580,150 L498,158 L415,148 L332,164 L249,156 L166,172 L83,162 L0,156 Z" fill="url(#g3)"/>
    <path d="M0,126 L83,124 L166,140 L249,118 L332,128 L415,106 L498,112 L580,102" fill="none" stroke="#F2ECDE" stroke-width="2.8" stroke-linecap="round"/>
    <line x1="0" y1="132" x2="580" y2="132" stroke="#8F887C" stroke-width="1" stroke-dasharray="5 7"/>
    <circle cx="415" cy="106" r="6" fill="#D6F25F" stroke="#141216" stroke-width="2"/>
  </svg>
</div>

<div class="abs glass" style="left:760px;top:160px;width:600px;height:250px;border-radius:22px;padding:30px 34px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">洞察</div>
  <div class="sans" style="font-size:24px;color:#EFE9DC;line-height:1.7;margin-top:14px">睡够的那周，<br>明显在抬。</div>
</div>

<div class="abs glass" style="left:760px;top:440px;width:600px;height:300px;border-radius:22px;padding:30px 34px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.28em">协变量</div>
  <div class="sans" style="font-size:15px;color:#C9C2B4;line-height:2.5;margin-top:12px">睡眠<br>咖啡<br>训练<br>就寝</div>
  <div class="mono" style="position:absolute;right:34px;top:56px;font-size:14px;color:#F6F0E4;line-height:2.5;text-align:right">
    7.2h<br>1.8 杯<br>11 次<br>00:40</div>
</div>

<div class="abs glass" style="left:760px;top:770px;width:600px;height:130px;border-radius:22px;padding:24px 34px">
  <div class="sans" style="font-size:15px;color:#8FB086;line-height:1.8">相关不是因果。这里只标出「一起变了」。</div>
</div>
"""
    return save("04-trend.html", page(W, H, body, B))


# ============================ 05 证据 ============================
def evidence():
    W, H = 1440, 1024
    zones = [(88, 96, 300, 60), (88, 160, 700, 140), (88, 340, 620, 60),
             (88, 430, 900, 90), (88, 540, 900, 90), (88, 650, 900, 90),
             (88, 760, 900, 90), (88, 880, 1100, 90)]
    lights = [(1150, 240, 720, 460, 26, GLOW), (300, 900, 620, 340, 18, FOG)]
    bg = build("evidence", W, H, "BG-EV.jpg", zones, lights, bias=(0.5, 0.40), base=0.12)
    B = b64(bg)
    body = f"""
<div class="abs mono" style="left:88px;top:96px;font-size:11px;color:#8F887C;letter-spacing:.3em">EVIDENCE</div>
<div class="abs serif" style="left:84px;top:152px;font-size:96px;line-height:1.1;color:#F8F2E6">哪些敢说。</div>
<div class="abs sans" style="left:92px;top:330px;font-size:16px;color:#8F887C">先说不能做的。</div>

<div class="abs" style="left:88px;top:404px;width:1264px;height:1px;background:rgba(255,246,236,.14)"></div>
<div class="abs mono" style="left:88px;top:430px;font-size:19px;color:#8FB086">有据</div>
<div class="abs sans" style="left:236px;top:428px;font-size:19px;color:#EFE9DC">这类任务上的表现会变好</div>
<div class="abs mono" style="left:88px;top:540px;font-size:19px;color:#FF8F5A">待证</div>
<div class="abs sans" style="left:236px;top:538px;font-size:19px;color:#EFE9DC">日常专注力是否跟着变好</div>

<div class="abs" style="left:88px;top:620px;width:1264px;height:1px;background:rgba(255,246,236,.10)"></div>
<div class="abs mono" style="left:88px;top:650px;font-size:19px;color:#8F887C">不说</div>
<div class="abs sans" style="left:236px;top:648px;font-size:19px;color:#8F887C;text-decoration:line-through">练一周变聪明</div>
<div class="abs mono" style="left:88px;top:760px;font-size:19px;color:#8F887C">不说</div>
<div class="abs sans" style="left:236px;top:758px;font-size:19px;color:#8F887C;text-decoration:line-through">提升 IQ / 认知年龄</div>

<div class="abs" style="left:88px;top:840px;width:1264px;height:1px;background:rgba(255,246,236,.14)"></div>
<div class="abs sans" style="left:88px;top:880px;font-size:16px;color:#8F887C;line-height:1.9">「有据」= 近迁移：在同类任务上可测的提升。<br>远迁移到真实生活，目前证据不足。</div>
<div class="abs mono" style="left:1180px;top:880px;font-size:11px;color:#6E675C;letter-spacing:.2em">V0.9</div>
"""
    return save("05-evidence.html", page(W, H, body, B))


# ============================ 06 AI 抽屉 ============================
def aidrawer():
    W, H = 1440, 900
    zones = [(88, 200, 620, 200), (88, 460, 560, 260), (88, 760, 500, 90),
             (900, 90, 480, 60), (900, 160, 480, 120), (900, 300, 480, 300),
             (900, 620, 480, 120), (900, 780, 480, 80)]
    lights = [(400, 300, 900, 620, 30, GLOW), (1200, 700, 500, 380, 18, FOG)]
    bg = build("ai", W, H, "ART-11.jpg", zones, lights, bias=(0.55, 0.38), base=0.12)
    B = b64(bg)
    body = f"""
<div class="abs serif" style="left:84px;top:196px;font-size:92px;line-height:1.1;color:#F8F2E6">它在<br>说什么。</div>
<div class="abs sans" style="left:92px;top:456px;font-size:17px;color:#B5AEA0;line-height:1.9">AI 只做解说。<br>数字都是算好的，它不能改。</div>
<div class="abs sans" style="left:92px;top:760px;font-size:13px;color:#6E675C">模型可换 · 用你自己的 key</div>

<div class="abs" style="left:760px;top:0;width:680px;height:900px;background:linear-gradient(90deg,rgba(10,9,12,0),rgba(10,9,12,.55))"></div>
<div class="abs glass" style="left:860px;top:0;width:580px;height:900px;border-radius:28px 0 0 28px;padding:44px 40px">
  <div class="mono" style="font-size:11px;color:#9C958A;letter-spacing:.3em">AI 解读</div>
  <div class="abs" style="left:40px;top:100px;display:flex;gap:10px">
    <div class="pill" style="padding:9px 18px;background:rgba(255,143,90,.16);border:1px solid rgba(255,143,90,.42)"><span class="mono" style="font-size:12px;color:#FFB98A">V4.1 Flash</span></div>
    <div class="pill" style="padding:9px 18px;border:1px solid rgba(255,246,236,.16)"><span class="mono" style="font-size:12px;color:#8F887C">V4 Pro</span></div>
    <div class="pill" style="padding:9px 18px;border:1px solid rgba(255,246,236,.16)"><span class="mono" style="font-size:12px;color:#8F887C">豆包</span></div>
  </div>
  <div class="abs" style="left:40px;top:180px;width:500px;height:1px;background:rgba(255,246,236,.12)"></div>
  <div class="sans" style="position:absolute;left:40px;top:220px;width:500px;font-size:18px;line-height:1.95;color:#EFE9DC">
    你这次 68，比上次高 0.3 —— 还在误差里，不算真变化。<br><br>
    真正动的是「注意控制」：58，是最近五次最低。<br><br>
    昨晚只睡 5 小时 40 分。这比多练一组更能解释今天。
  </div>
  <div class="abs" style="left:40px;top:600px;display:flex;gap:8px">
    <div class="pill" style="padding:7px 14px;border:1px solid rgba(255,246,236,.16)"><span class="mono" style="font-size:11px;color:#8F887C">看依据</span></div>
    <div class="pill" style="padding:7px 14px;border:1px solid rgba(255,246,236,.16)"><span class="mono" style="font-size:11px;color:#8F887C">睡眠</span></div>
    <div class="pill" style="padding:7px 14px;border:1px solid rgba(255,246,236,.16)"><span class="mono" style="font-size:11px;color:#8F887C">注意控制</span></div>
  </div>
  <div class="abs" style="left:40px;top:700px;width:500px;height:64px;border-radius:14px;background:rgba(10,9,12,.5);border:1px solid rgba(255,246,236,.10);display:flex;align-items:center;padding:0 20px">
    <span class="mono" style="font-size:12px;color:#6E675C">sk-••••••••••••3f2a</span></div>
  <div class="abs sans" style="left:40px;top:800px;width:500px;font-size:12px;color:#6E675C;line-height:1.7">AI 说，不作诊断。key 只存在你这台设备。</div>
</div>
"""
    return save("06-ai.html", page(W, H, body, B))


# ============================ 07 移动 ============================
def mobile():
    W, H = 390, 844
    zones = [(24, 40, 200, 40), (24, 120, 260, 110), (24, 250, 300, 40),
             (24, 330, 320, 160), (24, 520, 330, 120), (24, 660, 340, 90)]
    lights = [(120, 220, 420, 520, 30, GLOW), (330, 760, 340, 260, 16, FOG)]
    bg = build("mobile", W, H, "ART-13.jpg", zones, lights, bias=(0.5, 0.32), base=0.10, grain_s=4)
    B = b64(bg)
    body = f"""
<div class="abs sans" style="left:24px;top:40px;font-size:16px;font-weight:700;color:#F4EEE2;letter-spacing:.10em">回神</div>
<div class="abs mono" style="left:300px;top:44px;font-size:11px;color:#B5AEA0">14:10</div>
<div class="abs mono" style="left:20px;top:118px;font-size:112px;line-height:.86;color:#F7F1E5;letter-spacing:-.04em">68</div>
<div class="abs serif" style="left:24px;top:250px;font-size:30px;color:#F0EADD">偏涩</div>
<div class="abs sans" style="left:24px;top:296px;font-size:13px;color:#C9C2B4">比平时低 4 分</div>

<div class="abs glass" style="left:24px;top:340px;width:342px;height:160px;border-radius:20px;padding:20px 22px">
  <div class="mono" style="font-size:10px;color:#9C958A;letter-spacing:.26em">五维</div>
  <div class="sans" style="font-size:12px;color:#C9C2B4;line-height:2.2;margin-top:8px">工作记忆<br>注意控制<br>加工速度</div>
  <div class="mono" style="position:absolute;right:22px;top:42px;font-size:12px;color:#F6F0E4;line-height:2.2;text-align:right">72<br>58<br>64</div>
</div>

<div class="abs pill" style="left:24px;top:524px;width:342px;height:62px;background:#FF8F5A;display:flex;align-items:center;justify-content:center;box-shadow:0 14px 34px rgba(255,143,90,.32)">
  <span class="sans" style="font-size:17px;font-weight:700;color:#141216">开始今日训练</span></div>
<div class="abs mono" style="left:24px;top:602px;font-size:10px;color:#8F887C;letter-spacing:.18em">4 分钟 · 3 个模块</div>

<div class="abs sans" style="left:24px;top:660px;font-size:13px;color:#8FB086">今天练短一点。</div>

<div class="abs" style="left:0;top:778px;width:390px;height:66px;background:rgba(12,11,14,.55);border-top:1px solid rgba(255,246,236,.10)"></div>
<div class="abs mono" style="left:44px;top:802px;font-size:11px;color:#D6F25F">今天</div>
<div class="abs mono" style="left:180px;top:802px;font-size:11px;color:#6E675C">状态</div>
<div class="abs mono" style="left:312px;top:802px;font-size:11px;color:#6E675C">我的</div>
"""
    return save("07-mobile.html", page(W, H, body, B))


# ============================ 08 分享卡 ============================
def share():
    W, H = 368, 640
    zones = [(30, 30, 200, 40), (30, 90, 260, 120), (30, 230, 300, 40), (30, 420, 320, 60), (30, 570, 320, 50)]
    lights = [(110, 180, 400, 420, 30, GLOW), (330, 560, 260, 200, 16, FOG)]
    bg = build("share", W, H, "ART-15.jpg", zones, lights, bias=(0.5, 0.30), base=0.12, grain_s=4)
    B = b64(bg)
    body = f"""
<div class="abs mono" style="left:30px;top:30px;font-size:10px;color:#9C958A;letter-spacing:.3em">第 12 天</div>
<div class="abs mono" style="left:26px;top:84px;font-size:132px;line-height:.86;color:#F8F2E6;letter-spacing:-.04em">68</div>
<div class="abs serif" style="left:30px;top:226px;font-size:30px;color:#F0EADD">今天偏涩</div>
<div class="abs mono" style="left:30px;top:280px;font-size:11px;color:#8F887C">区间 62–71</div>

<div class="abs pill" style="left:30px;top:600px;width:308px;height:1px;background:rgba(255,246,236,.14)"></div>
<div class="abs pill" style="position:absolute;right:34px;top:300px;width:78px;height:26px;background:#D6F25F;transform:rotate(-6deg);display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:10px;font-weight:700;color:#141216">回神</span></div>
<div class="abs sans" style="left:30px;top:566px;font-size:12px;color:#8F887C">不承诺变聪明。只记录今天清醒一点。</div>
"""
    return save("08-share.html", page(W, H, body, B))


if __name__ == "__main__":
    print("[v8] 生成中 …")
    landing(); today(); settle(); trend(); evidence(); aidrawer(); mobile(); share()
    print("[v8] done")
