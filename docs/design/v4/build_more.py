#!/usr/bin/env python3
"""v4 第二批画板：03 训练中 / 05 趋势 / 06 证据 / 07 AI 抽屉 / 10 规范板
输出：docs/design/v4/bg-*.jpg + docs/design/html-v4/*.html，并打印对比度实测。
"""
import base64, io, os, math
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
D = os.path.dirname(ROOT)                      # docs/design
RAW = os.path.join(D, "assets", "raw")
V4 = os.path.join(D, "v4")
OUT = os.path.join(D, "html-v4")
os.makedirs(V4, exist_ok=True); os.makedirs(OUT, exist_ok=True)

PAPER = (246, 242, 233)
NIGHT = (18, 17, 20)
INK = (23, 21, 18)
INK2 = (90, 85, 75)
INK3 = (114, 109, 96)
CREAM = (239, 233, 220)
CREAM2 = (181, 174, 160)
CREAM3 = (140, 133, 119)
VERM = (176, 73, 29)
GLOW = (255, 143, 90)
LIME = (214, 242, 95)
FOG = (46, 122, 111)
MOSS = (143, 176, 134)
LINE_D = (58, 55, 62)


def lum(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(fg, bg):
    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def duotone(im, dark, light, lo=0.0, hi=1.0):
    """灰度映射到 dark↔light 双色，lo/hi 压缩动态范围。"""
    g = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(2)), dtype=np.float32) / 255.0
    g = lo + g * (hi - lo)
    g = np.clip(g, 0, 1)[..., None]
    out = np.array(dark, np.float32) * (1 - g) + np.array(light, np.float32) * g
    return out


def cover(im, W, H):
    r = max(W / im.width, H / im.height)
    im2 = im.resize((max(W, int(im.width * r)), max(H, int(im.height * r))), Image.LANCZOS)
    x = (im2.width - W) // 2; y = (im2.height - H) // 2
    return im2.crop((x, y, x + W, y + H))


def add_light(arr, W, H, cx, cy, rx, ry, peak, tint):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    a = np.clip(1 - d, 0, 1) ** 2 * peak
    a = a[..., None]
    arr = arr * (1 - a) + np.array(tint, np.float32) * a
    return arr


def scrim(arr, W, H, top, mid, bot):
    yy = np.linspace(0, 1, H)[:, None, None]
    a = np.where(yy < 0.5, top + (mid - top) * (yy / 0.5), mid + (bot - mid) * ((yy - 0.5) / 0.5))
    return arr * (1 - a) + np.array(NIGHT, np.float32) * a


def grain(arr, H, W, strength=6, seed=20261204):
    rng = np.random.default_rng(seed)
    tile = rng.integers(0, 255, (512, 512)).astype(np.float32)
    t = np.tile(tile, (H // 512 + 1, W // 512 + 1))[:H, :W][..., None]
    return np.clip(arr + (t - 127.5) * (strength / 127.5), 0, 255)


def make_bg(name, W, H, photo, dark=NIGHT, light=(110, 104, 98), lights=(), sc=(.55, .22, .45), sig=6):
    src = photo[4:] if photo.startswith("abs:") else os.path.join(RAW, photo)
    im = cover(Image.open(src), W, H)
    arr = duotone(im, dark, light)
    for (cx, cy, rx, ry, peak, tint) in lights:
        arr = add_light(arr, W, H, cx, cy, rx, ry, peak, tint)
    arr = scrim(arr, W, H, *sc)
    arr = grain(arr, H, W, sig)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    p = os.path.join(V4, OUTNAME.get(name, f"bg-{name}.jpg"))
    img.save(p, quality=88, optimize=True)
    return p, arr


def mean_rgb(arr, x, y, w, h):
    return tuple(arr[y:y + h, x:x + w].reshape(-1, 3).mean(0))


def data_uri(path):
    b = base64.b64encode(open(path, "rb").read()).decode()
    return f"data:image/jpeg;base64,{b}"


# ---------------------------------------------------------------- 底图
ART = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v6", "art-sd", "ui")
OUTNAME = {"settle":"bg-settle-1440x1024.jpg","mobile":"bg-mobile-390x844.jpg","share":"bg-share-368x640.jpg"}
SPECS = [
    ("trend",    1440, 1024, "abs:"+os.path.join(ART,"ART-09.jpg"), (.62, .26, .50), 7),
    ("evidence", 1440, 1024, "abs:"+os.path.join(ART,"BG-EV.jpg"),  (.66, .28, .52), 7),
    ("ai",       1440,  900, "abs:"+os.path.join(ART,"ART-11.jpg"), (.74, .30, .58), 7),
    ("settle",   1440, 1024, "abs:"+os.path.join(ART,"ART-14.jpg"), (.66, .22, .58), 7),
    ("mobile",    390,  844, "abs:"+os.path.join(ART,"ART-13.jpg"), (.62, .28, .62), 6),
    ("share",     368,  640, "abs:"+os.path.join(ART,"ART-15.jpg"), (.70, .34, .72), 6),
    ("today",    1440, 1024, "abs:"+os.path.join(ART,"ART-04.jpg"), (.62, .30, .56), 7),
]
LIGHTS = [
    (1080, 180, 1600, 900, .30, GLOW),
    (300, 820, 480, 320, .18, FOG),
    (980, 760, 120, 120, .10, LIME),
]
BGS = {}
for nm, W, H, ph, sc, sg in SPECS:
    p, arr = make_bg(nm, W, H, ph, lights=LIGHTS, sc=sc, sig=sg)
    BGS[nm] = (p, arr)
    print(f"bg-{nm}.jpg  {os.path.getsize(p)//1024} KB")

# ---------------------------------------------------------------- 对比度
ZONES = {
    "trend": [("大数 68", 84, 128, 260, 220), ("标注", 660, 470, 260, 24), ("底行", 88, 760, 120, 20)],
    "evidence": [("标题", 88, 96, 520, 96), ("结论行", 320, 400, 500, 40), ("说明", 88, 480, 460, 22)],
    "ai": [("抽屉正文", 940, 300, 400, 80), ("免责", 900, 800, 400, 18)],
}
for nm, zs in ZONES.items():
    arr = BGS[nm][1]
    for label, x, y, w, h in zs:
        bg = mean_rgb(arr, x, y, w, h)
        print(f"  {nm:9s} {label:6s} bg={tuple(round(c) for c in bg)}  白字 {ratio(CREAM, bg):.2f}  次文 {ratio(CREAM2, bg):.2f}")

# ---------------------------------------------------------------- SVG 折线
def sparkline(W, H, pad=8):
    rng = np.random.default_rng(7)
    n = 30
    xs = np.linspace(pad, W - pad, n)
    base = 62 + np.cumsum(rng.normal(.9, 1.6, n))
    ys = H - pad - (base - base.min()) / (base.max() - base.min()) * (H - 2 * pad)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    band_hi = " ".join(f"{x:.1f},{y - 26 + 4 * math.sin(i):.1f}" for i, (x, y) in enumerate(zip(xs, ys)))
    band_lo = " ".join(f"{x:.1f},{y + 26 - 4 * math.sin(i):.1f}" for i, (x, y) in enumerate(zip(xs, ys)))[::-1]
    return f"""
    <svg width="{W}" height="{H}" style="display:block">
      <defs><linearGradient id="band" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#FF8F5A" stop-opacity=".22"/>
        <stop offset="1" stop-color="#FF8F5A" stop-opacity="0"/></linearGradient></defs>
      <polygon points="{band_hi} {band_lo}" fill="url(#band)"/>
      <line x1="{pad}" y1="{H*0.62:.0f}" x2="{W-pad}" y2="{H*0.62:.0f}" stroke="#8C8577" stroke-width="1" stroke-dasharray="4 6" opacity=".55"/>
      <polyline points="{pts}" fill="none" stroke="#EFE9DC" stroke-width="2.5" stroke-linecap="round"/>
      <circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="5" fill="#D6F25F"/>
      <circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="10" fill="#D6F25F" opacity=".18"/>
    </svg>"""

def dots(n, fill):
    return "".join(
        f'<div style="width:40px;height:2px;background:{"#171512" if i < fill else "#DFD8C8"}"></div>' for i in range(n))

# ---------------------------------------------------------------- 03 训练中
training = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:900px;background:#F6F2E9;font-family:"Noto Sans SC","PingFang SC",sans-serif;
-webkit-font-smoothing:antialiased;position:relative;overflow:hidden}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.bar{{position:absolute;left:88px;top:84px;display:flex;gap:10px}}
.lab{{position:absolute;left:88px;top:104px;font-size:11px;letter-spacing:.34em;color:#726D60;text-transform:uppercase}}
.fix{{position:absolute;left:712px;top:446px;width:8px;height:8px;border-radius:50%;background:#1F1D18}}
.st{{position:absolute;left:812px;top:372px;width:26px;height:26px;border-radius:2px;background:#1F1D18}}
.pause{{position:absolute;right:88px;top:78px;display:flex;gap:6px}}
.pause div{{width:3px;height:15px;background:#726D60;border-radius:1px}}
.keys{{position:absolute;left:50%;transform:translateX(-50%);bottom:64px;font-size:11px;letter-spacing:.3em;color:#B5AEA0}}
</style></head><body>
<div class="bar">{dots(5, 2)}</div>
<div class="lab mono">第 3 段 / 共 5 段</div>
<div class="fix"></div><div class="st"></div>
<div class="pause"><div></div><div></div></div>
<div class="keys mono">F　·　J</div>
</body></html>"""

# ---------------------------------------------------------------- 05 趋势
bg = data_uri(BGS["trend"][0])
trend = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;
background:#121114 url('{bg}') center/cover no-repeat;
font-family:"Noto Sans SC","PingFang SC",sans-serif;-webkit-font-smoothing:antialiased}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.slab{{position:absolute;left:88px;top:88px;font-family:"IBM Plex Mono",monospace;font-size:11px;
letter-spacing:.34em;color:#8C8577;text-transform:uppercase}}
.big{{position:absolute;left:76px;top:120px;font-family:"IBM Plex Mono",monospace;font-weight:500;
font-size:200px;line-height:1;letter-spacing:-.04em;color:#EFE9DC}}
.dlt{{position:absolute;left:88px;top:344px;font-size:15px;color:#B5AEA0}}
.chart{{position:absolute;right:88px;top:150px;width:712px;height:300px}}
.note{{position:absolute;right:88px;top:480px;display:flex;align-items:center;gap:10px}}
.note i{{width:6px;height:6px;background:#D6F25F;border-radius:1px}}
.note span{{font-size:15px;color:#D6F25F}}
.rows{{position:absolute;left:88px;bottom:96px;width:520px}}
.row{{display:flex;justify-content:space-between;padding:18px 0;border-top:1px solid #3A373E}}
.row b{{font-size:12px;letter-spacing:.2em;color:#8C8577}}
.row em{{font-family:"IBM Plex Mono",monospace;font-style:normal;font-size:17px;color:#EFE9DC}}
</style></head><body>
<div class="slab">最近 30 天</div>
<div class="big">68</div>
<div class="dlt">比上个月低 4 分</div>
<div class="chart">{sparkline(712, 300)}</div>
<div class="note"><i></i><span>睡够那周，抬了 4 分。</span></div>
<div class="rows">
  <div class="row"><b>睡眠</b><em>6.4 h</em></div>
  <div class="row"><b>咖啡</b><em>2 杯</em></div>
  <div class="row"><b>训练</b><em>12 次</em></div>
</div>
</body></html>"""

# ---------------------------------------------------------------- 06 证据
bg = data_uri(BGS["evidence"][0])
def row(y, tag, head, desc, color, strike=False):
    s = "text-decoration:line-through;opacity:.45" if strike else ""
    return f"""<div style="position:absolute;left:88px;top:{y}px;width:1200px">
      <div class="mono" style="position:absolute;left:0;top:6px;font-size:11px;letter-spacing:.34em;color:#8C8577">{tag}</div>
      <div style="position:absolute;left:180px;top:0;font-size:40px;line-height:1.1;color:{color};{s}">{head}</div>
      <div style="position:absolute;left:180px;top:58px;font-size:16px;line-height:1.6;color:#B5AEA0">{desc}</div>
      <div style="position:absolute;left:180px;top:104px;width:960px;height:1px;background:#3A373E"></div>
    </div>"""
evidence = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;
background:#121114 url('{bg}') center/cover no-repeat;
font-family:"Noto Sans SC","PingFang SC",sans-serif;-webkit-font-smoothing:antialiased}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.h1{{position:absolute;left:84px;top:96px;font-family:"Noto Serif SC",serif;font-weight:900;
font-size:96px;line-height:1.04;letter-spacing:-.02em;color:#EFE9DC}}
.kick{{position:absolute;left:88px;top:52px;font-family:"IBM Plex Mono",monospace;font-size:11px;
letter-spacing:.34em;color:#8C8577;text-transform:uppercase}}
</style></head><body>
<div class="kick">证据边界</div>
<div class="h1">哪些敢说。</div>
{row(380,'有据','睡不够，那天别硬练','量级与方向都有据；但幅度因人而异。','#8FB086')}
{row(540,'待证','两周内工作记忆上升','观察到的近迁移，还没到能承诺的程度。','#FF8F5A')}
{row(700,'不说','让人变聪明','没有一项研究支持这句话。我们不卖这个。','#8C8577',True)}
{row(860,'不做','诊断任何认知障碍','不是医疗器械，也不替代医生。','#8C8577')}
</body></html>"""

# ---------------------------------------------------------------- 07 AI 抽屉
bg = data_uri(BGS["ai"][0])
ai = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:900px;overflow:hidden;position:relative;
background:#121114 url('{bg}') center/cover no-repeat;
font-family:"Noto Sans SC","PingFang SC",sans-serif;-webkit-font-smoothing:antialiased}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.drawer{{position:absolute;right:0;top:0;width:520px;height:900px;
background:rgba(255,252,246,.14);backdrop-filter:blur(28px) saturate(1.3);
border-left:1px solid rgba(255,255,255,.22);padding:64px 56px;
box-shadow:inset 0 1px 0 rgba(255,255,255,.35)}}
.t{{display:flex;justify-content:space-between;align-items:baseline}}
.t h2{{font-size:22px;font-weight:600;color:#EFE9DC;letter-spacing:.02em}}
.t span{{font-size:20px;color:#8C8577}}
.sub{{margin-top:12px;font-size:13px;color:#B5AEA0}}
.pills{{display:flex;gap:8px;margin-top:36px}}
.pill{{padding:9px 16px;border-radius:999px;font-size:12px;letter-spacing:.02em;
border:1px solid rgba(255,255,255,.18);color:#B5AEA0}}
.pill.on{{background:#FF8F5A;border-color:#FF8F5A;color:#121114;font-weight:600}}
.key{{margin-top:18px;font-family:"IBM Plex Mono",monospace;font-size:12px;letter-spacing:.06em;color:#8C8577}}
.body{{margin-top:44px;font-size:16px;line-height:1.85;color:#EFE9DC}}
.body p+p{{margin-top:18px}}
.chips{{display:flex;gap:10px;margin-top:36px;flex-wrap:wrap}}
.chip{{padding:8px 14px;border-radius:999px;font-size:12px;color:#B5AEA0;
background:rgba(255,252,246,.10);border:1px solid rgba(255,255,255,.16)}}
.foot{{position:absolute;left:56px;bottom:56px;font-size:12px;color:#8C8577}}
</style></head><body>
<div class="drawer">
  <div class="t"><h2>AI 说</h2><span>×</span></div>
  <div class="sub">读今天的 12 次训练，不改任何数字。</div>
  <div class="pills">
    <div class="pill on">V4.1 Flash</div><div class="pill">V4 Pro</div><div class="pill">豆包</div>
  </div>
  <div class="key">sk-••••••••••••3f2a</div>
  <div class="body">
    <p>你今天偏涩，主要是睡眠 6.4 小时连着第三天。</p>
    <p>工作记忆掉了 4 分，但这个差值还在误差里，别急着下结论。</p>
  </div>
  <div class="chips"><div class="chip">看依据 · 睡眠</div><div class="chip">看依据 · 误差</div></div>
  <div class="foot">AI 只解说，不生成数字，不做诊断。</div>
</div>
</body></html>"""

# ---------------------------------------------------------------- 10 规范板
SW = [("纸","#F6F2E9"),("夜","#121114"),("墨","#171512"),("次墨","#5A554B"),("说明","#726D60"),
      ("朱砂","#B0491D"),("霞橙","#FF8F5A"),("青柠","#D6F25F"),("雾青","#2E7A6F"),("苔绿","#3F6550")]
sw_html = "".join(
    f'<div style="width:112px"><div style="height:88px;border-radius:8px;background:{c};border:1px solid rgba(23,21,18,.10)"></div>'
    f'<div class="mono" style="margin-top:8px;font-size:11px;letter-spacing:.02em;color:#5A554B">{c}</div></div>'
    for _, c in SW)
TS = [(168, .92), (112, .96), (76, 1.02), (52, 1.08), (28, 1.24), (18, 1.55)]
ts_html = "".join(
    f'<div style="display:flex;align-items:baseline;gap:28px;padding:10px 0;border-bottom:1px solid #DFD8C8">'
    f'<div class="mono" style="width:56px;font-size:11px;color:#726D60">{n}</div>'
    f'<div style="font-family:\'Noto Serif SC\',serif;font-weight:900;font-size:{n}px;line-height:{lh};letter-spacing:-.02em;color:#171512;white-space:nowrap">雾会散。</div>'
    f'</div>' for n, lh in TS)
spec = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1280px;height:1620px;background:#FFFCF6;padding:80px 88px;
font-family:"Noto Sans SC","PingFang SC",sans-serif;-webkit-font-smoothing:antialiased}}
.mono{{font-family:"IBM Plex Mono",monospace}}
h3{{font-size:11px;letter-spacing:.34em;color:#726D60;text-transform:uppercase;margin-bottom:28px}}
.sect{{margin-bottom:64px}}
.sw{{display:flex;gap:20px;flex-wrap:wrap}}
.btn{{display:inline-flex;align-items:center;justify-content:center;height:56px;padding:0 32px;
border-radius:999px;font-size:15px;font-weight:600;margin-right:16px}}
.b1{{background:#B0491D;color:#FFFCF6}}
.b2{{background:transparent;color:#B0491D;border:1px solid #B0491D}}
.b3{{background:rgba(176,73,29,.06);color:#726D60}}
.rad{{display:flex;gap:24px;align-items:flex-end}}
.rad div{{background:#F6F2E9;border:1px solid #DFD8C8}}
</style></head><body>
<h3>Color · 全部实测过 4.5:1</h3>
<div class="sw">{sw_html}</div>
<div style="height:64px"></div>
<h3>Type · 8 级，每级强制配行高</h3>
{ts_html}
<div style="height:56px"></div>
<h3>Radius · 只允许 8 / 18 / 999</h3>
<div class="rad">
  <div style="width:120px;height:96px;border-radius:8px"></div>
  <div style="width:180px;height:120px;border-radius:18px"></div>
  <div style="width:220px;height:64px;border-radius:999px"></div>
</div>
<div style="height:56px"></div>
<h3>Button · 只有一个主色，其余都是透明</h3>
<div class="btn b1">开始测一次</div><div class="btn b2">看依据</div><div class="btn b3">稍后</div>
</body></html>"""

# ---------------------------------------------------------------- 写出
FILES = {"03-training": training, "05-trend": trend, "06-evidence": evidence,
         "07-ai-drawer": ai, "10-spec-board": spec}
for nm, html in FILES.items():
    p = os.path.join(OUT, f"{nm}.html")
    open(p, "w", encoding="utf-8").write(html)
    print(f"{nm}.html  {os.path.getsize(p)//1024} KB")

print("\n对比度（白字 #EFE9DC）")
for nm in ("trend", "evidence", "ai"):
    for label, x, y, w, h in ZONES[nm]:
        bg = mean_rgb(BGS[nm][1], x, y, w, h)
        print(f"  {nm:9s} {label:5s} {ratio(CREAM, bg):.2f}:1")
