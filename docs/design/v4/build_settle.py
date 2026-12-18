#!/usr/bin/env python3
"""v5.1 结算页 —— 治「空洞」：加一段趋势卡、加三张小结卡，仍不加字。
输出 docs/design/html-v5/04-settlement.html
"""
import base64, os

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V5 = os.path.join(D, "html-v5")
os.makedirs(V5, exist_ok=True)

CREAM, CREAM2, CREAM3 = "#EFE9DC", "#B5AEA0", "#8C8577"
LIME, GLOW, MOSS, VERM = "#D6F25F", "#FF8F5A", "#8FB086", "#FF8F5A"
LINE = "#3A373E"
BG = "data:image/jpeg;base64," + base64.b64encode(
    open(os.path.join(D, "v4", "bg-settle-1440x1024.jpg"), "rb").read()).decode()


def ic(path, color, size=20, sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" style="display:block">'
            f'<path d="{path}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round"/></svg>')


I_CLOCK = "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.5 2"
I_MOON = "M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"
I_LAYER = "M12 3l8 4.5-8 4.5-8-4.5L12 3zM4 12l8 4.5 8-4.5M4 16.5L12 21l8-4.5"


def spark(W=340, H=116):
    n = 7
    v = [58, 64, 61, 66, 72, 69, 68]
    lo, hi = min(v) - 5, max(v) + 5
    xs = [8 + i * (W - 16) / (n - 1) for i in range(n)]
    ys = [H - 16 - (y - lo) / (hi - lo) * (H - 34) for y in v]
    poly = " ".join(f"{x:.0f},{y:.0f}" for x, y in zip(xs, ys))
    return f"""<svg width="{W}" height="{H}" style="display:block">
<line x1="8" y1="{H*0.68:.0f}" x2="{W-8}" y2="{H*0.68:.0f}" stroke="{CREAM3}" stroke-width="1" stroke-dasharray="3 6" opacity=".5"/>
<polyline points="{poly}" fill="none" stroke="{CREAM}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity=".75"/>
{''.join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="2.4" fill="{CREAM}" opacity=".3"/>' for x, y in zip(xs, ys))}
<circle cx="{xs[-1]:.0f}" cy="{ys[-1]:.0f}" r="5.5" fill="{LIME}"/></svg>"""


DIM = [("工作记忆", .72, .68), ("注意控制", .58, .54), ("加工速度", .64, .61),
       ("认知灵活", .46, .44), ("情景记忆", .51, .47)]
rows = "".join(f"""<div style="display:flex;align-items:center;gap:24px;padding:19px 0;border-bottom:1px solid {LINE}">
  <span style="width:86px;font-size:13px;color:{CREAM2}">{n}</span>
  <div style="position:relative;width:384px;height:2px;background:#2C2A2F;border-radius:1px">
    <div style="position:absolute;left:0;top:0;height:2px;width:{p*100:.0f}%;background:{CREAM};border-radius:1px;opacity:.45"></div>
    <div style="position:absolute;left:{q*100:.0f}%;top:-5px;width:1px;height:12px;background:{CREAM3}"></div>
    <div style="position:absolute;left:{p*100:.0f}%;top:-5px;width:11px;height:11px;border-radius:50%;
      background:{LIME};transform:translateX(-5.5px)"></div>
  </div>
  <span class="mono" style="width:54px;font-size:11px;color:{CREAM3}">{p*100:.0f}→{q*100:.0f}</span>
</div>""" for n, p, q in DIM)

MODS = [("工作记忆 · 空间位置", "1′30″", 1.0), ("注意控制 · 抗干扰", "1′20″", .88),
        ("加工速度 · 快速替换", "40″", 1.0), ("认知灵活 · 任务切换", "30″", .92)]
mods = "".join(f"""<div style="display:flex;align-items:center;gap:14px;padding:13px 0;border-bottom:1px solid {LINE}">
  <div style="width:6px;height:6px;border-radius:50%;background:{MOSS};opacity:.8"></div>
  <span style="width:280px;font-size:13px;color:{CREAM2}">{n}</span>
  <span class="mono" style="font-size:11px;color:{CREAM3}">{t}</span>
  <div style="width:150px;height:2px;background:#2C2A2F;border-radius:1px;margin-left:auto">
    <div style="height:2px;width:{c*100:.0f}%;background:{CREAM};opacity:.45;border-radius:1px"></div>
  </div></div>""" for n, t, c in MODS)

SUMMARY = [("下次快速测", "明天 09:00 · 90 秒", I_CLOCK, LIME),
           ("明天练什么", "同样三块，量再少 20%", I_LAYER, CREAM2),
           ("今晚要留意", "23:30 前睡，别再咖啡", I_MOON, MOSS)]
cards = "".join(f"""<div style="width:404px;height:132px;border-radius:14px;padding:22px 24px;position:relative;
  background:rgba(255,252,246,.055);border:1px solid {LINE};display:flex;gap:18px;align-items:center">
  <div>{ic(p, c, 22)}</div>
  <div>
    <div style="font-size:13px;color:{CREAM3};letter-spacing:.04em">{t}</div>
    <div style="font-size:16px;color:{CREAM};margin-top:7px">{s}</div>
  </div></div>""" for t, s, p, c in SUMMARY)

html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1440px;height:1024px;overflow:hidden;position:relative;
  background:#121114 url('{BG}') center/cover no-repeat;-webkit-font-smoothing:antialiased;
  font-family:"Noto Sans SC","PingFang SC",sans-serif}}
.mono{{font-family:"IBM Plex Mono",monospace}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900}}
.pad{{position:absolute;left:88px;width:1264px}}
</style></head><body>

<div class="pad" style="top:62px;display:flex;justify-content:space-between;align-items:center">
  <span class="mono" style="font-size:11px;letter-spacing:.32em;color:{CREAM3};text-transform:uppercase">第 12 天 · 已完成</span>
  <span class="mono" style="font-size:12px;color:{CREAM3}">4′10″ · 3 个模块</span>
</div>

<!-- hero 左 + 趋势小卡右 -->
<div class="pad" style="top:104px;display:flex;justify-content:space-between">
  <div style="width:768px">
    <div style="display:flex;align-items:baseline;gap:18px">
      <span class="serif" style="font-size:132px;line-height:1;letter-spacing:-.03em;color:{CREAM}">清了一次</span>
      <span class="mono" style="font-size:32px;color:{LIME}">+0.3</span>
    </div>
    <div style="margin-top:16px;font-size:15px;color:{CREAM2}">80% 区间 ±0.9，这个差值还在误差里。</div>
    <div style="margin-top:44px;display:flex;gap:12px">
      <span style="padding:8px 14px;border-radius:999px;background:rgba(214,242,95,.12);
        border:1px solid rgba(214,242,95,.28);font-size:12px;color:{LIME}">状态：偏涩</span>
      <span style="padding:8px 14px;border-radius:999px;background:rgba(255,252,246,.06);
        border:1px solid {LINE};font-size:12px;color:{CREAM2}">训练量 −30%</span>
      <span style="padding:8px 14px;border-radius:999px;background:rgba(255,252,246,.06);
        border:1px solid {LINE};font-size:12px;color:{CREAM2}">连击 12</span>
    </div>
  </div>
  <div style="width:436px;height:244px;border-radius:18px;padding:22px 24px;
    background:rgba(255,252,246,.055);border:1px solid {LINE}">
    <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:14px">
      <span class="mono" style="font-size:11px;letter-spacing:.24em;color:{CREAM3};text-transform:uppercase">最近 7 天</span>
      <span class="mono" style="font-size:11px;color:{CREAM3}">68</span>
    </div>
    {spark(388, 150)}
  </div>
</div>

<!-- 中段：五维 + 明细 -->
<div class="pad" style="top:392px;display:flex;justify-content:space-between">
  <div style="width:648px">
    <div class="mono" style="font-size:11px;letter-spacing:.26em;color:{CREAM3};text-transform:uppercase;margin-bottom:6px">五维 · 本次 vs 上次</div>
    {rows}
  </div>
  <div style="width:556px">
    <div class="mono" style="font-size:11px;letter-spacing:.26em;color:{CREAM3};text-transform:uppercase;margin-bottom:6px">模块明细</div>
    {mods}
    <div style="margin-top:18px;padding:18px 20px;border-radius:12px;background:rgba(63,101,80,.14);
      border:1px solid rgba(143,176,134,.22);display:flex;gap:12px;align-items:center">
      <div>{ic(I_MOON, MOSS, 18)}</div>
      <span style="font-size:13px;color:{MOSS};line-height:1.55">这次是低载下的成绩，别拿它当上限。</span>
    </div>
  </div>
</div>

<!-- 底段：三张小结 + 按钮 -->
<div class="pad" style="top:752px;display:flex;justify-content:space-between">{cards}</div>

<div class="pad" style="top:912px;display:flex;align-items:center;gap:14px">
  <div style="display:flex;align-items:center;justify-content:center;width:172px;height:56px;border-radius:999px;
    border:1px solid {LINE};background:rgba(255,252,246,.06)">
    <span style="font-size:15px;color:{CREAM}">看依据</span></div>
  <div style="display:flex;align-items:center;justify-content:center;width:188px;height:56px;border-radius:999px;
    border:1px solid {LINE};background:rgba(255,252,246,.06)">
    <span style="font-size:15px;color:{CREAM}">明天见</span></div>
  <span style="margin-left:auto;font-size:12px;color:{CREAM3};max-width:520px;line-height:1.7">
    一次测量，不代表一次训练能让人变聪明。</span>
</div>

</body></html>"""

open(os.path.join(V5, "04-settlement.html"), "w", encoding="utf-8").write(html)
print("04-settlement.html", os.path.getsize(os.path.join(V5, "04-settlement.html")) // 1024, "KB")
