#!/usr/bin/env python3
"""v5：治「空洞」。不是加字，是加结构。
02 今天（浅，照片纸） / 04 结算（深，雾散）
输出 docs/design/html-v5/*.html + index.html
"""
import base64, os
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
D = os.path.dirname(ROOT)
V5 = os.path.join(D, "html-v5")
os.makedirs(V5, exist_ok=True)

INK, INK2, INK3 = "#171512", "#5A554B", "#726D60"
CREAM, CREAM2, CREAM3 = "#EFE9DC", "#B5AEA0", "#8C8577"
VERM, GLOW, LIME, FOG, MOSS = "#B0491D", "#FF8F5A", "#D6F25F", "#2E7A6F", "#3F6550"
LINE_L, LINE_D = "#DFD8C8", "#3A373E"


def uri(p):
    return "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()


BG_T = uri(os.path.join(D, "v4", "bg-today-1440x1024.jpg"))
BG_S = uri(os.path.join(D, "v4", "bg-settle-1440x1024.jpg"))

# ---------------------------------------------------------------- 图标
def ic(path, color, size=26, sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'style="display:block"><path d="{path}" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round"/></svg>')

I_BRAIN = "M9 4c-2.2 0-4 1.8-4 4v1c0 1-.4 1.6-1 2.3 1.5.9 2.4 2.3 2.4 4.1 0 2.6 2 4.6 4.6 4.6h1.9M15 4c2.2 0 4 1.8 4 4v1c0 1 .4 1.6 1 2.3-1.5.9-2.4 2.3-2.4 4.1 0 2.6-2 4.6-4.6 4.6h-1.9M12 3v18"
I_TARGET = "M12 12m0 0a6 6 0 1 0 0 .01M12 3v3M12 18v3M3 12h3M18 12h3"
I_CLOCK = "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2"
I_MOON = "M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"


def spark(W=380, H=180):
    import numpy as np
    rng = np.random.default_rng(11)
    n = 7
    xs = [8 + i * (W - 16) / (n - 1) for i in range(n)]
    v = [58, 64, 61, 66, 72, 69, 68]
    lo, hi = min(v) - 5, max(v) + 5
    ys = [H - 12 - (y - lo) / (hi - lo) * (H - 30) for y in v]
    band = [f"{x:.0f},{y - 16:.0f}" for x, y in zip(xs, ys)]
    band2 = [f"{x:.0f},{y + 16:.0f}" for x, y in zip(xs, ys)][::-1]
    poly = " ".join(f"{x:.0f},{y:.0f}" for x, y in zip(xs, ys))
    return f"""<svg width="{W}" height="{H}" style="display:block">
<defs><linearGradient id="bd" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{GLOW}" stop-opacity=".28"/>
<stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></linearGradient></defs>
<polygon points="{' '.join(band + band2)}" fill="url(#bd)"/>
<line x1="8" y1="{H*0.68:.0f}" x2="{W-8}" y2="{H*0.68:.0f}" stroke="{INK3}" stroke-width="1" stroke-dasharray="3 6" opacity=".5"/>
<polyline points="{poly}" fill="none" stroke="{INK}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
{''.join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="3" fill="{INK}" opacity=".35"/>' for x, y in zip(xs, ys))}
<circle cx="{xs[-1]:.0f}" cy="{ys[-1]:.0f}" r="6" fill="{VERM}"/>
</svg>"""


def dots(n, on, color):
    return "".join(f'<span style="display:inline-block;width:5px;height:5px;border-radius:50%;'
                   f'background:{color if i < on else "rgba(23,21,18,.18)"};margin-right:5px"></span>'
                   for i in range(n))


# ---------------------------------------------------------------- 02 今天
DIM = [("工作记忆", .72), ("注意控制", .58), ("加工速度", .64), ("认知灵活", .46), ("情景记忆", .51)]
dim_html = "".join(
    f"""<div style="width:196px">
      <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:10px">
        <span style="font-size:12px;color:{INK2}">{n}</span>
        <span class="mono" style="font-size:12px;color:{INK3}">{int(p*100)}</span>
      </div>
      <div style="position:relative;height:2px;background:{LINE_L};border-radius:1px">
        <div style="position:absolute;left:0;top:0;height:2px;width:{p*100:.0f}%;background:{INK};border-radius:1px"></div>
        <div style="position:absolute;left:{p*100:.0f}%;top:-4px;width:10px;height:10px;border-radius:50%;background:{VERM};transform:translateX(-5px)"></div>
      </div>
    </div>""" for n, p in DIM)

CARD = [("工作记忆", "空间位置", 3, 3, I_BRAIN, VERM),
        ("注意控制", "抗干扰", 3, 2, I_TARGET, INK),
        ("加工速度", "快速替换", 2, 2, I_CLOCK, INK)]

cards = "".join(f"""<div style="width:300px;height:196px;border-radius:18px;padding:24px 24px 20px;
  background:rgba(255,252,246,.72);backdrop-filter:blur(24px) saturate(1.15);
  border:1px solid rgba(255,255,255,.7);box-shadow:0 1px 2px rgba(23,21,18,.05),0 18px 40px rgba(23,21,18,.07);
  position:relative;{'background:#171512;border-color:#171512' if i == 0 else ''}">
  <div style="position:absolute;left:0;top:24px;width:3px;height:40px;background:{c};border-radius:0 3px 3px 0"></div>
  <div style="display:flex;justify-content:space-between;align-items:flex-start">
    <div>{ic(p, '#D6F25F' if i == 0 else INK2, 24)}</div>
    <div>{dots(3, d, '#D6F25F' if i == 0 else INK3)}</div>
  </div>
  <div style="margin-top:26px;font-size:21px;font-weight:600;color:{'#EFE9DC' if i == 0 else INK}">{n}</div>
  <div style="margin-top:6px;font-size:13px;color:{'#B5AEA0' if i == 0 else INK3}">{s} · {m} 分钟</div>
</div>""" for i, (n, s, d, m, p, c) in enumerate(CARD))

today = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;
background:#F6F2E9 url('{BG_T}') center/cover no-repeat;-webkit-font-smoothing:antialiased;
font-family:"Noto Sans SC","PingFang SC",sans-serif}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900}}
.pad{{position:absolute;left:88px;right:88px}}
</style></head><body>

<!-- 顶栏 -->
<div class="pad" style="top:52px;display:flex;justify-content:space-between;align-items:center;width:1264px">
  <div style="display:flex;align-items:center;gap:16px">
    <span class="serif" style="font-size:24px;color:{INK};letter-spacing:.02em">回神</span>
    <span style="height:1px;width:20px;background:{LINE_L}"></span>
    <span style="display:flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;
      background:rgba(255,252,246,.8);border:1px solid rgba(255,255,255,.9);font-size:12px;color:{INK2}">
      <span style="width:5px;height:5px;border-radius:50%;background:{VERM}"></span>连续 12 天</span>
  </div>
  <div style="display:flex;align-items:center;gap:18px">
    <span class="mono" style="font-size:12px;letter-spacing:.02em;color:{INK3}">周四 14:10</span>
    <span style="width:34px;height:34px;border-radius:50%;background:#E6DFD0;border:1px solid rgba(255,255,255,.9)"></span>
  </div>
</div>

<div class="pad" style="top:66px;width:1264px;height:1px;background:{LINE_L};opacity:.7"></div>

<!-- 主区：左状态 / 右趋势卡 -->
<div class="pad" style="top:132px;width:1264px;display:flex;justify-content:space-between">

  <div style="width:640px">
    <div class="mono" style="font-size:11px;letter-spacing:.34em;color:{INK3};text-transform:uppercase">脑力余额</div>
    <div style="display:flex;align-items:flex-end;gap:24px;margin-top:10px">
      <span class="mono" style="font-size:200px;line-height:.92;letter-spacing:-.05em;color:{INK}">68</span>
      <div style="padding-bottom:24px">
        <div class="serif" style="font-size:34px;line-height:1.1;color:{INK}">偏涩</div>
        <div style="margin-top:10px;font-size:14px;color:{INK2}">比平时低 4 分</div>
      </div>
    </div>
    <div style="margin-top:22px;font-size:18px;line-height:1.6;color:{INK2};max-width:520px">
      睡眠连着第三天不足 6.5 小时。今天练短一点。
    </div>
    <div style="margin-top:36px;display:flex;align-items:center;gap:20px">
      <div style="display:flex;align-items:center;justify-content:center;width:320px;height:68px;border-radius:999px;
        background:{VERM};box-shadow:0 10px 28px rgba(176,73,29,.28)">
        <span style="font-size:17px;font-weight:600;color:#FFFCF6;letter-spacing:.02em">开始今日训练</span>
        <span class="mono" style="margin-left:14px;font-size:12px;color:#F6C9B4">4 分钟 →</span>
      </div>
      <span style="font-size:13px;color:{INK3}">3 个模块 · 可在任何一段暂停</span>
    </div>
  </div>

  <!-- 右侧趋势玻璃卡 -->
  <div style="width:428px;height:392px;border-radius:18px;padding:26px 26px 22px;
    background:rgba(255,252,246,.72);backdrop-filter:blur(24px) saturate(1.15);
    border:1px solid rgba(255,255,255,.75);box-shadow:0 1px 2px rgba(23,21,18,.05),0 20px 44px rgba(23,21,18,.08)">
    <div style="display:flex;justify-content:space-between;align-items:baseline">
      <span class="mono" style="font-size:11px;letter-spacing:.28em;color:{INK3};text-transform:uppercase">最近 7 天</span>
      <span style="font-size:12px;color:{INK2};display:flex;align-items:center;gap:6px">
        <span style="width:6px;height:6px;border-radius:1px;background:{GLOW}"></span>80% 区间</span>
    </div>
    <div style="margin-top:18px">{spark(376, 190)}</div>
    <div style="margin-top:14px;padding-top:16px;border-top:1px solid {LINE_L};display:flex;justify-content:space-between">
      <div><div class="mono" style="font-size:11px;color:{INK3}">睡眠</div>
           <div class="mono" style="font-size:17px;color:{INK};margin-top:4px">6.4 h</div></div>
      <div><div class="mono" style="font-size:11px;color:{INK3}">咖啡</div>
           <div class="mono" style="font-size:17px;color:{INK};margin-top:4px">2 杯</div></div>
      <div><div class="mono" style="font-size:11px;color:{INK3}">训练</div>
           <div class="mono" style="font-size:17px;color:{INK};margin-top:4px">12 次</div></div>
    </div>
  </div>
</div>

<!-- 处方区 -->
<div class="pad" style="top:592px;width:1264px">
  <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:20px">
    <span class="serif" style="font-size:26px;color:{INK};letter-spacing:-.01em">今天练什么</span>
    <span class="mono" style="font-size:11px;letter-spacing:.24em;color:{INK3}">3 个模块 · 4 分钟</span>
  </div>
  <div style="display:flex;gap:20px">{cards}</div>
</div>

<!-- 五维 -->
<div class="pad" style="top:862px;width:1264px">
  <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:16px">
    <span class="mono" style="font-size:11px;letter-spacing:.28em;color:{INK3};text-transform:uppercase">五维 · 与 30 天区间对比</span>
  </div>
  <div style="display:flex;gap:20px">{dim_html}</div>
</div>

<!-- 底部恢复条 -->
<div class="pad" style="top:950px;width:1264px;height:52px;border-radius:12px;
  background:rgba(63,101,80,.10);border:1px solid rgba(63,101,80,.18);
  display:flex;align-items:center;gap:14px;padding:0 22px">
  <div>{ic(I_MOON, MOSS, 20)}</div>
  <span style="font-size:14px;color:{MOSS}">今天最值钱的动作是睡够，不是多练。</span>
  <span style="margin-left:auto;font-size:13px;color:{INK3}">已自动把训练量下调 30%</span>
</div>

</body></html>"""

# ---------------------------------------------------------------- 04 结算
DIM2 = [("工作记忆", .72, .68), ("注意控制", .58, .54), ("加工速度", .64, .61), ("认知灵活", .46, .44), ("情景记忆", .51, .47)]
rows = "".join(f"""<div style="display:flex;align-items:center;gap:28px;padding:20px 0;border-bottom:1px solid {LINE_D}">
  <span style="width:88px;font-size:13px;color:{CREAM2}">{n}</span>
  <div style="position:relative;width:420px;height:2px;background:#2C2A2F;border-radius:1px">
    <div style="position:absolute;left:0;top:0;height:2px;width:{p*100:.0f}%;background:{CREAM};border-radius:1px;opacity:.55"></div>
    <div style="position:absolute;left:{q*100:.0f}%;top:-5px;width:1px;height:12px;background:{CREAM3}"></div>
    <div style="position:absolute;left:{p*100:.0f}%;top:-5px;width:12px;height:12px;border-radius:50%;background:{LIME};transform:translateX(-6px)"></div>
  </div>
  <span class="mono" style="width:58px;font-size:12px;color:{CREAM3}">{p*100:.0f}→{q*100:.0f}</span>
</div>""" for n, p, q in DIM2)

MODS = [("工作记忆 · 空间位置", "3′12″", 1.0), ("注意控制 · 抗干扰", "3′40″", .86), ("加工速度 · 快速替换", "2′48″", 1.0)]
mods = "".join(f"""<div style="display:flex;align-items:center;gap:16px;padding:14px 0;border-bottom:1px solid {LINE_D}">
  <div style="width:6px;height:6px;border-radius:50%;background:{MOSS}"></div>
  <span style="width:300px;font-size:13px;color:{CREAM2}">{n}</span>
  <span class="mono" style="font-size:12px;color:{CREAM3}">{t}</span>
  <div style="width:160px;height:2px;background:#2C2A2F;border-radius:1px;margin-left:auto">
    <div style="height:2px;width:{c*100:.0f}%;background:{CREAM};opacity:.5;border-radius:1px"></div>
  </div>
</div>""" for n, t, c in MODS)

settle = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;
background:#121114 url('{BG_S}') center/cover no-repeat;-webkit-font-smoothing:antialiased;
font-family:"Noto Sans SC","PingFang SC",sans-serif}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900}}
.pad{{position:absolute;left:88px;width:1264px}}
</style></head><body>

<div class="pad" style="top:64px;display:flex;justify-content:space-between;align-items:center">
  <span class="mono" style="font-size:11px;letter-spacing:.34em;color:{CREAM3};text-transform:uppercase">第 12 天 · 已完成</span>
  <span style="font-size:13px;color:{CREAM3}">4 分 10 秒</span>
</div>

<div class="pad" style="top:112px;display:flex;align-items:flex-start;gap:56px">
  <div>
    <div style="display:flex;align-items:baseline;gap:20px">
      <span class="serif" style="font-size:132px;line-height:1;letter-spacing:-.03em;color:{CREAM}">清了一次</span>
      <span class="mono" style="font-size:34px;color:{LIME}">+0.3</span>
    </div>
    <div style="margin-top:16px;display:flex;align-items:center;gap:12px">
      <span style="font-size:15px;color:{CREAM2}">80% 区间 ±0.9，这个差值还在误差里。</span>
      <span style="font-size:12px;color:{CREAM3}">不是变聪明了，是今天清醒了一点。</span>
    </div>
  </div>
</div>

<div class="pad" style="top:392px;display:flex;gap:72px">
  <div style="width:648px">
    <div class="mono" style="font-size:11px;letter-spacing:.28em;color:{CREAM3};text-transform:uppercase;margin-bottom:4px">五维 · 本次 vs 上次</div>
    {rows}
  </div>
  <div style="width:544px">
    <div class="mono" style="font-size:11px;letter-spacing:.28em;color:{CREAM3};text-transform:uppercase;margin-bottom:4px">模块明细</div>
    {mods}
  </div>
</div>

<div class="pad" style="top:760px;display:flex;align-items:center;gap:16px">
  <div style="display:flex;align-items:center;justify-content:center;width:180px;height:58px;border-radius:999px;
    border:1px solid {LINE_D};background:rgba(255,252,246,.06)">
    <span style="font-size:15px;color:{CREAM}">看依据</span>
  </div>
  <div style="display:flex;align-items:center;justify-content:center;width:200px;height:58px;border-radius:999px;
    border:1px solid {LINE_D};background:rgba(255,252,246,.06)">
    <span style="font-size:15px;color:{CREAM}">明天见</span>
  </div>
  <span style="margin-left:auto;font-size:12px;color:{CREAM3};max-width:520px;line-height:1.7">
    这是一次测量的结果。没有证据表明一次训练能让你变聪明。
  </span>
</div>

</body></html>"""

open(os.path.join(V5, "02-today.html"), "w", encoding="utf-8").write(today)
open(os.path.join(V5, "04-settlement.html"), "w", encoding="utf-8").write(settle)

# ---------------------------------------------------------------- 预览索引
idx = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0F0E12;color:#EFE9DC;font-family:system-ui,sans-serif;padding:40px}}
h1{{font-size:20px;font-weight:600;margin:0 0 24px;letter-spacing:.02em}}
a{{display:block;padding:18px 22px;margin-bottom:12px;border-radius:14px;text-decoration:none;
background:rgba(255,255,255,.06);color:#EFE9DC;border:1px solid rgba(255,255,255,.12)}}
a:hover{{background:rgba(255,255,255,.11)}}
a span{{color:#8C8577;font-size:13px;margin-left:12px}}
</style></head><body>
<h1>v5 · 治空洞（加结构，不加字）</h1>
<a href="02-today.html">02 今天 · 浅<span>68 / 趋势卡 / 三张模块卡 / 五维 / 恢复条</span></a>
<a href="04-settlement.html">04 结算 · 深<span>清了一次 / 五维对比 / 模块明细</span></a>
</body></html>"""
open(os.path.join(V5, "index.html"), "w", encoding="utf-8").write(idx)

for f in ("02-today.html", "04-settlement.html", "index.html"):
    print(f, os.path.getsize(os.path.join(V5, f)) // 1024, "KB")
