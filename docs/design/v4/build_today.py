#!/usr/bin/env python3
"""v5.1 今天页 —— 治「空洞」：把版面做成网格，用结构填空，不加字。
左状态 + 右趋势卡 → 四张模块卡铺满 → 五维 + 恢复卡。
输出 docs/design/html-v5/02-today.html
"""
import base64, os
from PIL import Image

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V5 = os.path.join(D, "html-v5")
os.makedirs(V5, exist_ok=True)

INK, INK2, INK3 = "#171512", "#5A554B", "#726D60"
VERM, GLOW, LIME, MOSS, LINE = "#B0491D", "#FF8F5A", "#D6F25F", "#3F6550", "#DFD8C8"
BG = "data:image/jpeg;base64," + base64.b64encode(
    open(os.path.join(D, "v4", "bg-today-1440x1024.jpg"), "rb").read()).decode()

W_PAD = 1264


def ic(path, color, size=24, sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" style="display:block">'
            f'<path d="{path}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round"/></svg>')


I_MEM = "M12 3v18M9 4c-2.2 0-4 1.8-4 4v1c0 1-.4 1.6-1 2.3 1.5.9 2.4 2.3 2.4 4.1 0 2.6 2 4.6 4.6 4.6h1.9M15 4c2.2 0 4 1.8 4 4v1c0 1 .4 1.6 1 2.3-1.5.9-2.4 2.3-2.4 4.1 0 2.6-2 4.6-4.6 4.6h-1.9"
I_ATT = "M12 12m-6 0a6 6 0 1 0 12 0 6 6 0 1 0-12 0M12 3v3M12 18v3M3 12h3M18 12h3"
I_SPD = "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.5 2"
I_FLEX = "M4 7h7M4 17h7M15 7h5M15 17h5M11 4v6M11 14v6M18 4v6"
I_MOON = "M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"


def spark(W=420, H=232):
    n = 7
    v = [58, 64, 61, 66, 72, 69, 68]
    lo, hi = min(v) - 5, max(v) + 5
    xs = [10 + i * (W - 20) / (n - 1) for i in range(n)]
    ys = [H - 26 - (y - lo) / (hi - lo) * (H - 56) for y in v]
    top = [f"{x:.0f},{y - 17:.0f}" for x, y in zip(xs, ys)]
    bot = [f"{x:.0f},{y + 17:.0f}" for x, y in zip(xs, ys)][::-1]
    poly = " ".join(f"{x:.0f},{y:.0f}" for x, y in zip(xs, ys))
    curve = f"""
<rect x="0" y="{H*0.70:.0f}" width="{W}" height="{H*0.30:.0f}" fill="{GLOW}" opacity=".05"/>
<line x1="10" y1="{H*0.70:.0f}" x2="{W-10}" y2="{H*0.70:.0f}" stroke="{INK3}" stroke-width="1" stroke-dasharray="3 6" opacity=".45"/>
<polygon points="{' '.join(top + bot)}" fill="url(#bd)"/>
<polyline points="{poly}" fill="none" stroke="{INK}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
{''.join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="2.6" fill="{INK}" opacity=".35"/>' for x, y in zip(xs, ys))}
<circle cx="{xs[-1]:.0f}" cy="{ys[-1]:.0f}" r="6" fill="{VERM}"/>"""
    return f"""<svg width="{W}" height="{H}" style="display:block">
<defs><linearGradient id="bd" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{GLOW}" stop-opacity=".30"/>
<stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></linearGradient></defs>{curve}</svg>"""


DIM = [("工作记忆", .72, "72"), ("注意控制", .58, "58"), ("加工速度", .64, "64"),
       ("认知灵活", .46, "46"), ("情景记忆", .51, "51")]
dim_html = "".join(f"""<div style="width:158px">
  <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:9px">
    <span style="font-size:12px;color:{INK2}">{n}</span>
    <span class="mono" style="font-size:12px;color:{INK3}">{v}</span></div>
  <div style="position:relative;height:3px;background:#E6DFD0;border-radius:2px">
    <div style="position:absolute;left:0;top:0;height:3px;width:{p*100:.0f}%;background:{INK};border-radius:2px"></div>
    <div style="position:absolute;left:{p*100:.0f}%;top:-4px;width:11px;height:11px;border-radius:50%;
      background:{VERM};transform:translateX(-5.5px);box-shadow:0 2px 6px rgba(176,73,29,.30)"></div>
  </div></div>""" for n, p, v in DIM)

CARD = [("工作记忆", "空间位置", "1′30″", 3, I_MEM, VERM, True),
        ("注意控制", "抗干扰", "1′20″", 2, I_ATT, INK, False),
        ("加工速度", "快速替换", "40″", 2, I_SPD, INK, False),
        ("认知灵活", "任务切换", "30″", 1, I_FLEX, INK, False)]


def dots(on, color, dark=False):
    return "".join(f'<span style="display:inline-block;width:5px;height:5px;border-radius:50%;'
                   f'background:{color if i < on else ("rgba(239,233,220,.22)" if dark else "rgba(23,21,18,.16)")};'
                   f'margin-right:4px"></span>' for i in range(3))


cards = "".join(f"""<div style="width:300px;height:196px;border-radius:18px;padding:22px 22px 20px;position:relative;
  background:{'#171512' if dark else 'rgba(255,252,246,.74)'};
  backdrop-filter:{'none' if dark else 'blur(24px) saturate(1.15)'};
  border:1px solid {'#171512' if dark else 'rgba(255,255,255,.75)'};
  box-shadow:0 1px 2px rgba(23,21,18,.05),0 18px 40px rgba(23,21,18,.07)">
  <div style="position:absolute;left:0;top:22px;width:3px;height:38px;background:{ac};border-radius:0 3px 3px 0"></div>
  <div style="display:flex;justify-content:space-between;align-items:flex-start">
    <div>{ic(p, LIME if dark else INK2, 22)}</div>
    <div style="margin-top:6px">{dots(d, LIME if dark else INK3, dark)}</div>
  </div>
  <div style="margin-top:30px;font-size:20px;font-weight:600;color:{'#EFE9DC' if dark else INK}">{n}</div>
  <div style="margin-top:7px;display:flex;justify-content:space-between;align-items:baseline">
    <span style="font-size:13px;color:{'#B5AEA0' if dark else INK3}">{s}</span>
    <span class="mono" style="font-size:13px;color:{'#EFE9DC' if dark else INK}">{t}</span>
  </div></div>""" for n, s, t, d, p, ac, dark in CARD)

html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;
  background:#F6F2E9 url('{BG}') center/cover no-repeat;-webkit-font-smoothing:antialiased;
  font-family:"Noto Sans SC","PingFang SC",sans-serif}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900}}
.pad{{position:absolute;left:88px;width:{W_PAD}px}}
</style></head><body>

<!-- 顶栏 -->
<div class="pad" style="top:50px;display:flex;justify-content:space-between;align-items:center">
  <div style="display:flex;align-items:center;gap:16px">
    <span class="serif" style="font-size:23px;color:{INK};letter-spacing:.02em">回神</span>
    <span style="height:1px;width:18px;background:{LINE}"></span>
    <span style="display:flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;
      background:rgba(255,252,246,.82);border:1px solid rgba(255,255,255,.9);font-size:12px;color:{INK2}">
      <span style="width:5px;height:5px;border-radius:50%;background:{VERM}"></span>连续 12 天</span>
  </div>
  <div style="display:flex;align-items:center;gap:18px">
    <span class="mono" style="font-size:12px;color:{INK3}">周四 14:10</span>
    <span style="width:34px;height:34px;border-radius:50%;background:#E6DFD0;border:1px solid rgba(255,255,255,.9)"></span>
  </div>
</div>
<div class="pad" style="top:97px;height:1px;background:{LINE};opacity:.75"></div>

<!-- 第一行：状态 + 趋势卡 -->
<div class="pad" style="top:124px;display:flex;justify-content:space-between">

  <div style="width:716px;padding-top:6px">
    <div class="mono" style="font-size:11px;letter-spacing:.34em;color:{INK3};text-transform:uppercase">脑力余额</div>
    <div style="display:flex;align-items:flex-end;gap:26px;margin-top:8px">
      <span class="mono" style="font-size:196px;line-height:.9;letter-spacing:-.055em;color:{INK}">68</span>
      <div style="padding-bottom:20px">
        <div class="serif" style="font-size:33px;line-height:1.1;color:{INK}">偏涩</div>
        <div style="margin-top:9px;font-size:14px;color:{INK2}">比平时低 4 分</div>
      </div>
    </div>
    <div style="margin-top:18px;font-size:17px;line-height:1.65;color:{INK2};width:470px">
      睡眠连着第三天不足 6.5 小时。今天练短一点。
    </div>
    <div style="margin-top:30px;display:flex;align-items:center;gap:18px">
      <div style="display:flex;align-items:center;justify-content:center;width:308px;height:66px;border-radius:999px;
        background:{VERM};box-shadow:0 12px 30px rgba(176,73,29,.26)">
        <span style="font-size:17px;font-weight:600;color:#FFFCF6;letter-spacing:.02em">开始今日训练</span>
        <span class="mono" style="margin-left:12px;font-size:12px;color:#F6C9B4">4′ →</span>
      </div>
      <span style="font-size:13px;color:{INK3};width:190px;line-height:1.5">3 个模块 · 可随时暂停</span>
    </div>
  </div>

  <div style="width:488px;height:436px;border-radius:18px;padding:24px 24px 20px;
    background:rgba(255,252,246,.74);backdrop-filter:blur(24px) saturate(1.15);
    border:1px solid rgba(255,255,255,.78);box-shadow:0 1px 2px rgba(23,21,18,.05),0 20px 44px rgba(23,21,18,.08)">
    <div style="display:flex;justify-content:space-between;align-items:baseline">
      <span class="mono" style="font-size:11px;letter-spacing:.26em;color:{INK3};text-transform:uppercase">最近 7 天</span>
      <span style="font-size:12px;color:{INK2};display:flex;align-items:center;gap:6px">
        <span style="width:6px;height:6px;border-radius:1px;background:{GLOW}"></span>80% 区间</span>
    </div>
    <div style="margin-top:14px">{spark(436, 248)}</div>
    <div style="margin-top:10px;padding-top:14px;border-top:1px solid {LINE};display:flex;justify-content:space-between">
      <div><div class="mono" style="font-size:11px;color:{INK3};margin-bottom:5px">睡眠</div>
        <div class="mono" style="font-size:18px;color:{INK}">6.4<span style="font-size:11px;color:{INK3}">h</span></div></div>
      <div><div class="mono" style="font-size:11px;color:{INK3};margin-bottom:5px">咖啡</div>
        <div class="mono" style="font-size:18px;color:{INK}">2<span style="font-size:11px;color:{INK3}">杯</span></div></div>
      <div><div class="mono" style="font-size:11px;color:{INK3};margin-bottom:5px">训练</div>
        <div class="mono" style="font-size:18px;color:{INK}">12<span style="font-size:11px;color:{INK3}">次</span></div></div>
      <div><div class="mono" style="font-size:11px;color:{INK3};margin-bottom:5px">就寝</div>
        <div class="mono" style="font-size:18px;color:{INK}">01<span style="font-size:11px;color:{INK3}">:10</span></div></div>
    </div>
  </div>
</div>

<!-- 第二行：处方四卡铺满 -->
<div class="pad" style="top:604px">
  <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:18px">
    <span class="serif" style="font-size:26px;color:{INK};letter-spacing:-.01em">今天练什么</span>
    <span class="mono" style="font-size:11px;letter-spacing:.24em;color:{INK3}">按 68 分裁了量</span>
  </div>
  <div style="display:flex;justify-content:space-between">{cards}</div>
</div>

<!-- 第三行：五维 + 恢复卡 -->
<div class="pad" style="top:872px;display:flex;justify-content:space-between">
  <div style="width:848px">
    <div class="mono" style="font-size:11px;letter-spacing:.26em;color:{INK3};text-transform:uppercase;margin-bottom:14px">五维 · 与 30 天区间</div>
    <div style="display:flex;justify-content:space-between">{dim_html}</div>
  </div>
  <div style="width:388px;height:92px;border-radius:14px;background:rgba(63,101,80,.10);
    border:1px solid rgba(63,101,80,.18);padding:16px 18px;display:flex;gap:12px;align-items:center">
    <div>{ic(I_MOON, MOSS, 20)}</div>
    <div>
      <div style="font-size:13px;color:{MOSS};line-height:1.5;font-weight:500">今天最值钱的动作是睡够。</div>
      <div style="font-size:11px;color:{INK3};margin-top:3px">训练量已自动下调 30%</div>
    </div>
  </div>
</div>

</body></html>"""

open(os.path.join(V5, "02-today.html"), "w", encoding="utf-8").write(html)
print("02-today.html", os.path.getsize(os.path.join(V5, "02-today.html")) // 1024, "KB")
