#!/usr/bin/env python3
"""v6 今天页 —— 图像主导：左整幅照片 + 右纸面四卡（卡内带照片缩略）。
目的：用素材丰满页面，而不是用线条。
输出 docs/design/html-v6/02-today.html + docs/design/assets/v6/*.jpg
"""
import base64, os
from PIL import Image, ImageDraw, ImageFilter

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V6 = os.path.join(D, "html-v6")
A6 = os.path.join(D, "assets", "v6")
os.makedirs(V6, exist_ok=True)
os.makedirs(A6, exist_ok=True)

RAW = os.path.join(D, "assets", "raw")

# ---------- 1. 左整幅：竖切 560x1024 + 暗角 ----------
def panel(src, out, w=560, h=1024, focus=0.46):
    im = Image.open(os.path.join(RAW, src)).convert("RGB")
    sw, sh = im.size
    target = w / h
    cw = int(sh * target)
    if cw > sw:
        oh = int(sw / target)
        im = im.crop((0, (sh - oh) // 2, sw, (sh + oh) // 2)).resize((w, h), Image.LANCZOS)
    else:
        x0 = int((sw - cw) * focus)
        im = im.crop((x0, 0, x0 + cw, sh)).resize((w, h), Image.LANCZOS)
    # 上下渐变压暗，保证奶白字可读
    ov = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(ov)
    for y in range(h):
        t = y / h
        bottom = 0.62 * max(0, (t - 0.42) / 0.58) ** 1.35
        top = 0.74 * max(0, (0.27 - t) / 0.27) ** 1.0
        a = int(255 * min(0.86, 0.08 + bottom + top))
        dr.line([(0, y), (w, y)], fill=a)
    dark = Image.new("RGB", (w, h), (18, 17, 20))
    im = Image.composite(dark, im, ov)
    im.save(os.path.join(A6, out), quality=88)
    return im


def thumb(src, out, w=236, h=368):
    im = Image.open(os.path.join(RAW, src)).convert("RGB")
    sw, sh = im.size
    target = w / h
    cw = int(sh * target)
    if cw > sw:
        im = im.resize((w, h), Image.LANCZOS)
    else:
        x0 = (sw - cw) // 2
        im = im.crop((x0, 0, x0 + cw, sh)).resize((w, h), Image.LANCZOS)
    # 统一偏暖，避免色相乱
    im = im.filter(ImageFilter.GaussianBlur(0.4))
    im.save(os.path.join(A6, out), quality=84)


panel("fog-lake-dawn-01.jpg", "left-panel.jpg")
thumb("dew-leaf-01.jpg", "t1.jpg")
thumb("glass-caustics-02.jpg", "t2.jpg")
thumb("water-ripple-glitter-01.jpg", "t3.jpg")
thumb("light-shaft-window-01.jpg", "t4.jpg")


def b64(p):
    return "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()


UI = os.path.join("docs/design/v6/art-sd/ui")
LEFT = b64(os.path.join(UI, "ART-04.jpg"))
TH = [b64(os.path.join(UI, f"ART-0{i}.jpg")) for i in (5, 6, 7, 8)]

INK, INK2, INK3 = "#171512", "#5A554B", "#726D60"
CREAM, CREAM2 = "#F2ECDE", "#C9C1B2"
GLOW, LIME, MOSS, VERM, LINE = "#FF8F5A", "#D6F25F", "#3F6550", "#B0491D", "#DFD8C8"


def ic(path, color, size=20, sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" style="display:block">'
            f'<path d="{path}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round"/></svg>')


I_MEM = "M12 3v18M9 4c-2.2 0-4 1.8-4 4v1c0 1-.4 1.6-1 2.3 1.5.9 2.4 2.3 2.4 4.1 0 2.6 2 4.6 4.6 4.6h1.9M15 4c2.2 0 4 1.8 4 4v1c0 1 .4 1.6 1 2.3-1.5.9-2.4 2.3-2.4 4.1 0 2.6-2 4.6-4.6 4.6h-1.9"
I_ATT = "M12 12m-6 0a6 6 0 1 0 12 0 6 6 0 1 0-12 0M12 3v3M12 18v3M3 12h3M18 12h3"
I_SPD = "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.5 2"
I_FLEX = "M4 7h7M4 17h7M15 7h5M15 17h5M11 4v6M11 14v6M18 4v6"
I_MOON = "M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"

CARD = [("工作记忆", "空间位置", 3, I_MEM, VERM), ("注意控制", "抗干扰", 2, I_ATT, INK),
        ("加工速度", "快速替换", 2, I_SPD, INK), ("认知灵活", "任务切换", 1, I_FLEX, INK)]


def card(i, n, s, d, path, ac):
    dots = "".join(f'<span style="display:inline-block;width:5px;height:5px;border-radius:50%;'
                   f'background:{ac if k < d else "rgba(23,21,18,.15)"};margin-right:4px"></span>'
                   for k in range(3))
    return f"""<div style="width:380px;height:184px;border-radius:18px;overflow:hidden;display:flex;
  background:rgba(255,252,246,.82);border:1px solid rgba(255,255,255,.9);
  box-shadow:0 1px 2px rgba(23,21,18,.05),0 16px 36px rgba(23,21,18,.07)">
  <div style="width:118px;height:184px;flex:none;background-image:url('{TH[i]}');background-size:cover;
    background-position:center;position:relative">
    <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(23,21,18,.06),rgba(23,21,18,.34))"></div>
  </div>
  <div style="flex:1;padding:20px 20px 18px 18px;display:flex;flex-direction:column;justify-content:space-between">
    <div style="display:flex;justify-content:space-between;align-items:flex-start">
      <div>{ic(path, INK2, 20)}</div><div style="margin-top:4px">{dots}</div>
    </div>
    <div>
      <div style="font-size:17px;font-weight:600;color:{INK}">{n}</div>
      <div style="margin-top:6px;font-size:12px;color:{INK3}">{s}</div>
    </div>
  </div></div>"""


cards = "".join(card(i, *c) for i, c in enumerate(CARD))

DIM = [("工作记忆", .72), ("注意控制", .58), ("加工速度", .64), ("认知灵活", .46), ("情景记忆", .51)]
dims = "".join(f"""<div style="width:148px">
  <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px">
    <span style="font-size:11px;color:{INK2}">{n}</span><span class="mono" style="font-size:11px;color:{INK3}">{int(p*100)}</span></div>
  <div style="position:relative;height:3px;background:#E6DFD0;border-radius:2px">
    <div style="position:absolute;left:0;top:0;height:3px;width:{p*100:.0f}%;background:{INK};border-radius:2px"></div>
    <div style="position:absolute;left:{p*100:.0f}%;top:-4px;width:11px;height:11px;border-radius:50%;
      background:{VERM};transform:translateX(-5.5px)"></div></div></div>""" for n, p in DIM)

def spark(W=508, H=116):
    n, v = 7, [58, 64, 61, 66, 72, 69, 68]
    lo, hi = min(v) - 5, max(v) + 5
    xs = [4 + i * (W - 8) / (n - 1) for i in range(n)]
    ys = [H - 20 - (y - lo) / (hi - lo) * (H - 40) for y in v]
    top = [f"{x:.0f},{y - 12:.0f}" for x, y in zip(xs, ys)]
    bot = [f"{x:.0f},{y + 12:.0f}" for x, y in zip(xs, ys)][::-1]
    poly = " ".join(f"{x:.0f},{y:.0f}" for x, y in zip(xs, ys))
    return f"""<svg width="{W}" height="{H}" style="display:block">
<defs><linearGradient id="g6" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{GLOW}" stop-opacity=".26"/><stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></linearGradient></defs>
<polygon points="{' '.join(top + bot)}" fill="url(#g6)"/>
<polyline points="{poly}" fill="none" stroke="{INK}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
{''.join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="2.4" fill="{INK}" opacity=".28"/>' for x, y in zip(xs, ys))}
<circle cx="{xs[-1]:.0f}" cy="{ys[-1]:.0f}" r="5.5" fill="{VERM}"/></svg>"""


html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;background:#F6F2E9;
  -webkit-font-smoothing:antialiased;font-family:"Noto Sans SC","PingFang SC",sans-serif}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900}}
</style></head><body>

<!-- 左：整幅照片 -->
<div style="position:absolute;left:0;top:0;width:560px;height:1024px;
  background:url('{LEFT}') center/cover no-repeat">
  <div style="position:absolute;inset:0;background:radial-gradient(120% 90% at 18% 12%,rgba(255,143,90,.16),transparent 62%)"></div>
  <div style="position:absolute;left:48px;top:52px;display:flex;align-items:center;gap:14px">
    <span class="serif" style="font-size:22px;color:{CREAM};letter-spacing:.03em">回神</span>
    <span style="height:1px;width:16px;background:rgba(242,236,222,.35)"></span>
    <span style="display:flex;align-items:center;gap:6px;padding:5px 11px;border-radius:999px;
      background:rgba(242,236,222,.12);border:1px solid rgba(242,236,222,.22);font-size:11px;color:{CREAM2}">
      <span style="width:4px;height:4px;border-radius:50%;background:{GLOW}"></span>连续 12 天</span>
  </div>
  <div style="position:absolute;left:48px;bottom:64px;width:464px">
    <div class="mono" style="font-size:11px;letter-spacing:.3em;color:{CREAM2};text-transform:uppercase">脑力余额</div>
    <div style="display:flex;align-items:flex-end;gap:18px;margin-top:4px">
      <span class="mono" style="font-size:236px;line-height:.86;letter-spacing:-.06em;color:{CREAM}">68</span>
      <div style="padding-bottom:22px">
        <div class="serif" style="font-size:30px;line-height:1.1;color:{CREAM}">偏涩</div>
        <div style="margin-top:8px;font-size:13px;color:{CREAM2}">低 4 分</div>
      </div>
    </div>
    <div style="margin-top:20px;font-size:15px;line-height:1.65;color:{CREAM2};width:400px">
      睡眠连着第三天不足 6.5 小时。今天练短一点。
    </div>
    <div style="margin-top:26px;display:flex;align-items:center;justify-content:center;width:300px;height:62px;
      border-radius:999px;background:{GLOW};box-shadow:0 14px 34px rgba(0,0,0,.35)">
      <span style="font-size:16px;font-weight:600;color:#121114">开始今日训练</span>
      <span class="mono" style="margin-left:12px;font-size:12px;color:rgba(18,17,20,.62)">4′ →</span>
    </div>
  </div>
</div>

<!-- 右：纸面 -->
<div style="position:absolute;left:560px;top:0;width:880px;height:1024px;background:#F6F2E9">
  <div style="position:absolute;left:48px;top:52px;width:784px;display:flex;justify-content:space-between;align-items:baseline">
    <span class="serif" style="font-size:24px;color:{INK};letter-spacing:-.01em">今天练什么</span>
    <span class="mono" style="font-size:11px;letter-spacing:.22em;color:{INK3}">按 68 裁了量 · 4′</span>
  </div>

  <div style="position:absolute;left:48px;top:108px;width:784px;display:flex;flex-wrap:wrap;gap:24px">
    {cards}
  </div>

  <div style="position:absolute;left:48px;top:524px;width:784px;height:184px;border-radius:18px;
    background:rgba(255,252,246,.86);border:1px solid rgba(255,255,255,.95);
    box-shadow:0 1px 2px rgba(23,21,18,.05),0 16px 36px rgba(23,21,18,.07);padding:22px 26px;
    display:flex;gap:32px">
    <div style="flex:1">
      <div style="display:flex;justify-content:space-between;align-items:baseline">
        <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3};text-transform:uppercase">最近 7 天</span>
        <span style="font-size:11px;color:{INK2};display:flex;align-items:center;gap:5px">
          <span style="width:5px;height:5px;border-radius:1px;background:{GLOW}"></span>80% 区间</span>
      </div>
      <div style="margin-top:14px">{spark(508,116)}</div>
    </div>
    <div style="width:210px;border-left:1px solid {LINE};padding-left:26px;display:flex;flex-direction:column;justify-content:space-between">
      <div><div class="mono" style="font-size:10px;color:{INK3}">睡眠</div><div class="mono" style="font-size:17px;color:{INK};margin-top:3px">6.4<span style="font-size:10px;color:{INK3}"> h</span></div></div>
      <div><div class="mono" style="font-size:10px;color:{INK3}">训练</div><div class="mono" style="font-size:17px;color:{INK};margin-top:3px">12<span style="font-size:10px;color:{INK3}"> 次</span></div></div>
    </div>
  </div>

  <div style="position:absolute;left:48px;top:736px;width:784px">
    <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:12px">
      <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3};text-transform:uppercase">五维 · 与 30 天区间</span>
      <span style="font-size:11px;color:{INK3}">看趋势 →</span>
    </div>
    <div style="display:flex;justify-content:space-between">{dims}</div>
  </div>

  <div style="position:absolute;left:48px;top:836px;width:784px;height:80px;border-radius:14px;
    background:rgba(63,101,80,.09);border:1px solid rgba(63,101,80,.16);
    display:flex;align-items:center;gap:12px;padding:0 22px">
    <div>{ic(I_MOON, MOSS, 18)}</div>
    <span style="font-size:13px;color:{MOSS}">今天最值钱的动作是睡够。</span>
    <span style="margin-left:auto;font-size:11px;color:{INK3}">训练量已下调 30%</span>
  </div>
</div>

</body></html>"""

out = os.path.join("docs/design/html-v6", "02-today.html")
open(out, "w", encoding="utf-8").write(html)
print("02-today.html", os.path.getsize(out) // 1024, "KB")
