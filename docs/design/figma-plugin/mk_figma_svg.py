# -*- coding: utf-8 -*-
"""把 C2 的 8 屏写成一个大 SVG，拖进 Figma 即得到可编辑图层。
文案全部是占位（图层名 copy/xxx），由用户替换。
"""
import os

W, H = 1440, 1024
GAP = 140
# 深场底：近黑 + 三团光
BASE = "#0C0B0E"
CREAM = "#F2ECDE"
CREAM2 = "#E9E2D4"
TEAL = "#CAECE5"
VERM = "#C05A26"
LIME = "#D6F25F"
MONO = "IBM Plex Mono"
SERIF = "Noto Serif SC"
SANS = "Noto Sans SC"

out = []
def raw(s): out.append(s)

def defs():
    raw(f'''<defs>
    <radialGradient id="glowWarm" cx="0.16" cy="0.08" r="0.85">
      <stop offset="0%" stop-color="#FFB27A" stop-opacity="0.34"/>
      <stop offset="46%" stop-color="#FF8F5A" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#FF8F5A" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowCool" cx="0.92" cy="0.88" r="0.72">
      <stop offset="0%" stop-color="#7FD4C6" stop-opacity="0.16"/>
      <stop offset="60%" stop-color="#2E7A6F" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#2E7A6F" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="scrimV" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{BASE}" stop-opacity="0.10"/>
      <stop offset="46%" stop-color="{BASE}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{BASE}" stop-opacity="0.86"/>
    </linearGradient>
    <linearGradient id="scrimL" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{BASE}" stop-opacity="0.90"/>
      <stop offset="62%" stop-color="{BASE}" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="{BASE}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="litTop" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="coolEdge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7FD4C6" stop-opacity="0"/>
      <stop offset="100%" stop-color="#7FD4C6" stop-opacity="0.34"/>
    </linearGradient>
    <linearGradient id="cta" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFC79E"/>
      <stop offset="100%" stop-color="#FF8F5A"/>
    </linearGradient>
    <linearGradient id="marker" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{LIME}" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="{LIME}" stop-opacity="0.55"/>
    </linearGradient>
  </defs>''')

def txt(x, y, s, size, fill=CREAM, font=SANS, weight="400", ls=0, op=1.0, name="copy"):
    raw(f'''<text id="{name}" x="{x}" y="{y}" font-family="{font}" font-size="{size}px" font-weight="{weight}" letter-spacing="{ls}px" fill="{fill}" opacity="{op}">{s}</text>''')

def stage(x, y, w=W, h=H, bgfill=None, warm=True, cool=True):
    raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{bgfill or BASE}"/>')
    if warm:
        raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#glowWarm)"/>')
    if cool:
        raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#glowCool)"/>')

def glass(x, y, w, h, r=46, tint=0.42, lit=True, cool=True):
    raw(f'''<g id="glass">
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="#1A181C" opacity="{tint}"/>
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="none" stroke="#FFF6EC" stroke-opacity="0.22" stroke-width="1"/>''')
    if lit:
        raw(f'<rect x="{x+1}" y="{y+1}" width="{w-2}" height="2.4" fill="url(#litTop)" rx="1.2"/>')
    if cool:
        raw(f'<rect x="{x+w*0.38}" y="{y+h-2}" width="{w*0.62}" height="2" fill="url(#coolEdge)"/>')
    raw('</g>')

def cta(x, y, label, w=268, h=62):
    raw(f'''<g id="cta">
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="url(#cta)"/>
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="none" stroke="#FFE3CE" stroke-opacity="0.35" stroke-width="1"/>
    </g>''')
    txt(x + 44, y + h/2 + 10, label, 19, "#20130C", SANS, "600", 0.5, name="copy/cta")

def eyebrow(x, y, s):
    txt(x, y, s, 16, CREAM2, SANS, "500", 3.2, 0.72, name="copy/eyebrow")

def screen_landing(x, y):
    stage(x, y)
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimL)"/>')
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimV)" opacity="0.7"/>')
    eyebrow(x+96, y+150, "RESNAP / 01")
    txt(x+92, y+352, "标题位", 168, CREAM, SERIF, "900", -6, name="copy/h1")
    txt(x+96, y+424, "副标题位 · 一句话说清它给你什么", 27, CREAM2, SANS, "400", 0, 0.86, name="copy/sub")
    cta(x+96, y+486, "主按钮")
    raw(f'<rect x="{x+96}" y="{y+586}" width="150" height="9" rx="4.5" fill="url(#marker)" transform="rotate(-1.4 {x+96} {y+590})"/>')
    # right panel
    px, py, pw, ph = x+840, y+150, 520, 700
    glass(px, py, pw, ph)
    eyebrow(px+52, py+70, "此刻")
    txt(px+48, py+214, "状态词", 96, CREAM, SERIF, "700", -2, name="copy/state")
    for i, lab in enumerate(["维度一", "维度二", "维度三"]):
        yy = py + 300 + i*96
        txt(px+52, yy, lab, 18, CREAM2, SANS, "400", 1, 0.7)
        txt(px+300, yy, "区间位", 34, CREAM, MONO, "500", 0)
        raw(f'<rect x="{px+52}" y="{yy+22}" width="{pw-104}" height="1" fill="#FFF6EC" opacity="0.10"/>')
    txt(px+52, py+ph-52, "入口位", 17, TEAL, SANS, "500", 1, 0.9)
    # photo slot
    raw(f'<g id="photo-slot"><rect x="{x+840}" y="{y+150}" width="0" height="0"/></g>')

def screen_today(x, y):
    stage(x, y)
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimV)" opacity="0.55"/>')
    eyebrow(x+88, y+120, "今天 · 周四 14:10")
    txt(x+84, y+330, "状态词位", 132, CREAM, SERIF, "900", -3, name="copy/state")
    txt(x+88, y+392, "一句解释位", 26, CREAM2, SANS, "400", 0, 0.86, name="copy/sub")
    cta(x+88, y+452, "开始今日训练", 300, 64)
    txt(x+88, y+556, "时长位 · 模块位数", 18, CREAM2, SANS, "400", 1, 0.62, name="copy/meta")
    # cards
    for i in range(4):
        cx = x + 806 + (i % 2) * 352
        cy = y + 140 + (i // 2) * 232
        glass(cx, cy, 320, 208, r=26, tint=0.34)
        eyebrow(cx+30, cy+58, f"0{i+1}")
        txt(cx+28, cy+112, "模块名", 26, CREAM, SANS, "600", 0.5, name="copy/module")
        txt(cx+28, cy+150, "参数位", 16, CREAM2, SANS, "400", 0, 0.6)
        txt(cx+28, cy+188, "时长位", 15, TEAL, MONO, "400", 1, 0.85)
    # dims row
    dx, dy = x+806, y+640
    glass(dx, dy, 704, 216, r=26, tint=0.32)
    for i in range(5):
        bx = dx + 44 + i*136
        txt(bx, dy+56, f"维{i+1}", 16, CREAM2, SANS, "500", 1, 0.6)
        raw(f'<rect x="{bx}" y="{dy+78}" width="6" height="96" rx="3" fill="#FFF6EC" opacity="0.14"/>')
        raw(f'<rect x="{bx}" y="{dy+78}" width="6" height="{46+i*9}" rx="3" fill="{CREAM}" opacity="0.9"/>')
        txt(bx, dy+196, "值位", 15, CREAM2, MONO, "400", 0)
    txt(x+88, y+952, "底部一条：恢复建议位", 17, "#8FB086", SANS, "500", 0.8, 0.95, name="copy/note")

def screen_settle(x, y):
    stage(x, y)
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimV)" opacity="0.6"/>')
    eyebrow(x+88, y+150, "结算 · 第 12 天")
    txt(x+84, y+420, "结果位", 132, CREAM, SERIF, "900", -3, name="copy/result")
    txt(x+88, y+470, "算数了吗", 26, CREAM2, SANS, "400", 1, 0.9, name="copy/verdict")
    raw(f'<rect x="{x+88}" y="{y+500}" width="120" height="10" rx="5" fill="url(#marker)" transform="rotate(-1.2 {x+88} {y+505})"/>')
    # left list
    for i, lab in enumerate(["模块一", "模块二", "模块三"]):
        yy = y + 604 + i*72
        txt(x+88, yy, lab, 22, CREAM2, SANS, "500", 0.5)
        txt(x+520, yy, "数据位", 22, CREAM, MONO, "400", 0)
        raw(f'<rect x="{x+88}" y="{yy+22}" width="600" height="1" fill="#FFF6EC" opacity="0.10"/>')
    # right glass: dims
    px, py, pw, ph = x+800, y+150, 560, 700
    glass(px, py, pw, ph)
    eyebrow(px+48, py+64, "五维 · 本次 vs 上次")
    for i in range(5):
        yy = py + 140 + i*112
        txt(px+48, yy, f"维度{i+1}", 17, CREAM2, SANS, "400", 1, 0.66)
        raw(f'<rect x="{px+48}" y="{yy+18}" width="{pw-96}" height="8" rx="4" fill="#FFF6EC" opacity="0.10"/>')
        raw(f'<rect x="{px+48}" y="{yy+18}" width="{int((pw-96)*(0.42+i*0.1))}" height="8" rx="4" fill="{CREAM}" opacity="0.86"/>')
        txt(px+48, yy+52, "区间位", 15, CREAM2, MONO, "400", 0, 0.6)
    cta(px+48, py+ph-104, "下一步", 220, 56)

def screen_trend(x, y):
    stage(x, y)
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimV)" opacity="0.5"/>')
    eyebrow(x+88, y+124, "趋势 · 30 天")
    txt(x+80, y+400, "68", 200, CREAM, MONO, "500", -6, name="copy/number")
    txt(x+88, y+448, "一句结论位", 24, CREAM2, SANS, "400", 0.5, 0.88, name="copy/sub")
    # chart panel
    px, py, pw, ph = x+620, y+120, 740, 520
    glass(px, py, pw, ph, r=32, tint=0.36)
    eyebrow(px+44, py+62, "区间与复测")
    cx0, cy0, cw, ch = px+44, py+120, pw-88, ph-190
    # baseline
    raw(f'<line x1="{cx0}" y1="{cy0+ch*0.55}" x2="{cx0+cw}" y2="{cy0+ch*0.55}" stroke="#FFF6EC" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="6 8"/>')
    # line
    pts = [(i/9, 0.62 - i*0.028 + (0.03 if i % 3 == 1 else -0.02 if i % 3 == 2 else 0)) for i in range(10)]
    d = " ".join(f"{cx0+cw*p:.1f},{cy0+ch*(1-q):.1f}" for p, q in pts)
    raw(f'<polyline points="{d}" fill="none" stroke="{CREAM}" stroke-opacity="0.92" stroke-width="2.5"/>')
    for p, q in pts:
        raw(f'<circle cx="{cx0+cw*p:.1f}" cy="{cy0+ch*(1-q):.1f}" r="3" fill="{CREAM}" opacity="0.9"/>')
    # covariates
    for i, lab in enumerate(["协变量一", "协变量二", "协变量三"]):
        bx = x+88 + i*300
        raw(f'<rect x="{bx}" y="{y+700}" width="272" height="168" rx="22" fill="#16151A" opacity="0.6"/>')
        raw(f'<rect x="{bx}" y="{y+700}" width="272" height="168" rx="22" fill="none" stroke="#FFF6EC" stroke-opacity="0.12" stroke-width="1"/>')
        txt(bx+26, y+748, lab, 17, CREAM2, SANS, "500", 1, 0.7)
        txt(bx+26, y+806, "数值位", 34, CREAM, MONO, "500", 0)
        txt(bx+26, y+846, "说明位", 15, CREAM2, SANS, "400", 0, 0.55)
    txt(x+88, y+952, "一句洞察位", 19, "#8FB086", SANS, "500", 0.8, 0.95, name="copy/insight")

def screen_evidence(x, y):
    stage(x, y)
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimV)" opacity="0.62"/>')
    eyebrow(x+88, y+150, "证据")
    txt(x+84, y+310, "主张位", 76, CREAM, SERIF, "900", -1, name="copy/h1")
    rows = [("不该说", 0.34, "#C05A26"), ("待证", 0.56, "#FF8F5A"), ("有据", 0.86, "#8FB086"), ("不做", 0.26, "#7FD4C6")]
    for i, (lab, lvl, col) in enumerate(rows):
        yy = y + 420 + i*132
        txt(x+88, yy, lab, 30, CREAM, SANS, "600", 1)
        raw(f'<rect x="{x+280}" y="{yy-24}" width="420" height="10" rx="5" fill="#FFF6EC" opacity="0.10"/>')
        raw(f'<rect x="{x+280}" y="{yy-24}" width="{int(420*lvl)}" height="10" rx="5" fill="{col}" opacity="0.9"/>')
        txt(x+88, yy+44, "这句为什么只能这么说", 16, CREAM2, SANS, "400", 0, 0.55)
        raw(f'<rect x="{x+88}" y="{yy+66}" width="1280" height="1" fill="#FFF6EC" opacity="0.10"/>')
    glass(x+1080, y+180, 268, 640, r=32, tint=0.3)
    eyebrow(x+1112, y+240, "来源")
    for i in range(3):
        txt(x+1112, y+320+i*120, "条目位", 17, CREAM2, SANS, "400", 0.5, 0.8)

def screen_ai(x, y):
    stage(x, y)
    raw(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" fill="url(#scrimV)" opacity="0.5"/>')
    eyebrow(x+88, y+130, "今天 · 周四")
    txt(x+84, y+360, "状态词", 132, CREAM, SERIF, "900", -3, name="copy/state")
    # drawer
    dx, dy, dw, dh = x+880, y+0, 520, 1024
    raw(f'<rect x="{dx}" y="{dy}" width="{dw}" height="{dh}" fill="#14131A" opacity="0.92"/>')
    raw(f'<rect x="{dx}" y="{dy}" width="1.6" height="{dh}" fill="url(#litTop)"/>')
    eyebrow(dx+48, dy+96, "AI 解读")
    for i, m in enumerate(["模型一", "模型二", "模型三"]):
        bx = dx + 48 + i*136
        raw(f'<rect x="{bx}" y="{dy+140}" width="124" height="44" rx="22" fill="#201E26" opacity="0.9"/>')
        raw(f'<rect x="{bx}" y="{dy+140}" width="124" height="44" rx="22" fill="none" stroke="#FFF6EC" stroke-opacity="0.12" stroke-width="1"/>')
        txt(bx+20, dy+169, m, 15, CREAM2, SANS, "500", 0.5)
    raw(f'<rect x="{dx+48}" y="{dy+208}" width="{dw-96}" height="56" rx="14" fill="#0F0E13" opacity="0.9"/>')
    txt(dx+66, dy+243, "Key 掩码位", 15, CREAM2, MONO, "400", 0, 0.7)
    # chat
    for i, hh in enumerate([120, 168, 96]):
        yy = dy + 300 + i*(hh+40)
        raw(f'<rect x="{dx+48}" y="{yy}" width="{dw-96}" height="{hh}" rx="18" fill="#1B1A22" opacity="0.85"/>')
        txt(dx+70, yy+40, "文字位", 17, CREAM2, SANS, "400", 0)
        txt(dx+70, yy+hh-22, "依据 · 依据", 15, TEAL, MONO, "400", 0.5, 0.8)
    cta(dx+48, dy+dh-132, "发送", dw-96, 56)
    txt(dx+48, dy+dh-62, "免责位", 16, CREAM2, SANS, "400", 0.5, 0.6)

def screen_mobile(x, y):
    """三台 390×844 并排"""
    for k in range(3):
        mx = x + k*520
        raw(f'<rect x="{mx}" y="{y}" width="390" height="844" rx="46" fill="{BASE}"/>')
        raw(f'<rect x="{mx}" y="{y}" width="390" height="844" rx="46" fill="url(#glowWarm)"/>')
        raw(f'<rect x="{mx}" y="{y}" width="390" height="844" rx="46" fill="none" stroke="#FFF6EC" stroke-opacity="0.18" stroke-width="1"/>')
        eyebrow(mx+32, y+96, f"0{k+1}")
        if k == 0:
            txt(mx+28, y+280, "状态词", 96, CREAM, SERIF, "900", -2, name="copy/state")
            txt(mx+32, y+330, "一句解释", 20, CREAM2, SANS, "400", 0, 0.8)
            cta(mx+32, y+400, "主按钮", 320, 64)
            for i in range(5):
                txt(mx+32, y+520+i*64, f"维{i+1}", 15, CREAM2, SANS, "400", 0.5, 0.6)
                raw(f'<rect x="{mx+140}" y="{y+510+i*64}" width="216" height="6" rx="3" fill="#FFF6EC" opacity="0.10"/>')
                raw(f'<rect x="{mx+140}" y="{y+510+i*64}" width="{int(216*(0.5+i*0.08))}" height="6" rx="3" fill="{CREAM}" opacity="0.86"/>')
        elif k == 1:
            raw(f'<rect x="{mx+32}" y="{y+150}" width="326" height="2" fill="#FFF6EC" opacity="0.22"/>')
            raw(f'<rect x="{mx+32}" y="{y+150}" width="214" height="2" fill="{CREAM}" opacity="0.9"/>')
            for r in range(3):
                for c in range(3):
                    if (r*3+c) % 4 == 1:
                        raw(f'<rect x="{mx+96+c*88}" y="{y+300+r*88}" width="26" height="26" rx="3" fill="{CREAM}"/>')
            raw(f'<circle cx="{mx+195}" cy="{y+544}" r="4" fill="{CREAM}" opacity="0.6"/>')
            txt(mx+120, y+780, "提示位", 15, CREAM2, MONO, "400", 5, 0.6)
        else:
            txt(mx+28, y+280, "结果位", 96, CREAM, SERIF, "900", -2, name="copy/result")
            txt(mx+32, y+340, "判断位", 20, CREAM2, SANS, "400", 1, 0.85)
            for i in range(5):
                txt(mx+32, y+430+i*60, f"维{i+1}", 15, CREAM2, SANS, "400", 0.5, 0.6)
                txt(mx+340, y+430+i*60, "值", 15, CREAM, MONO, "400", 0)
            cta(mx+32, y+740, "下一步", 326, 60)
        # tabbar
        raw(f'<rect x="{mx}" y="{y+844-88}" width="390" height="88" fill="#0A090C" opacity="0.6"/>')
        for t in range(3):
            txt(mx+70+t*130, y+844-46, f"tab{t+1}", 15, CREAM2, SANS, "400", 0.5, 0.7)

def screen_share(x, y):
    raw(f'<rect x="{x}" y="{y}" width="368" height="640" rx="28" fill="{BASE}"/>')
    raw(f'<rect x="{x}" y="{y}" width="368" height="640" rx="28" fill="url(#glowWarm)"/>')
    raw(f'<rect x="{x}" y="{y}" width="368" height="640" rx="28" fill="none" stroke="#FFF6EC" stroke-opacity="0.2" stroke-width="1"/>')
    eyebrow(x+36, y+84, "今日")
    txt(x+32, y+250, "状态词", 96, CREAM, SERIF, "900", -2, name="copy/state")
    raw(f'<rect x="{x+32}" y="{y+286}" width="96" height="9" rx="4.5" fill="url(#marker)" transform="rotate(-1.5 {x+32} {y+290})"/>')
    for i in range(5):
        txt(x+36, y+380+i*52, f"维{i+1}", 15, CREAM2, SANS, "400", 0.5, 0.6)
        txt(x+300, y+380+i*52, "值", 15, CREAM, MONO, "400", 0)
    txt(x+36, y+600, "一句话位", 17, CREAM2, SANS, "400", 0.5, 0.8)

SCREENS = [
    ("01 落地", screen_landing, W, H),
    ("02 今天", screen_today, W, H),
    ("03 结算", screen_settle, W, H),
    ("04 趋势", screen_trend, W, H),
    ("05 证据", screen_evidence, W, H),
    ("06 AI 解读", screen_ai, W, H),
    ("07 移动三屏", screen_mobile, 3*520+40, 844),
    ("08 分享卡", screen_share, 368, 640),
]

def main():
    # 网格排布
    pos = []
    col_w = [W, W, W, W]
    row_y = [0, H+GAP]
    x = 0
    for i, (name, fn, w, h) in enumerate(SCREENS):
        if i < 4:
            pos.append((i*0+ i*(W+GAP), 0, i, 0))
        elif i < 6:
            pos.append(((i-4)*(W+GAP), H+GAP, i-4, 1))
        else:
            break
    total = len(SCREENS)
    out_pos = []
    # 明确摆放：两行 4 列 + 第三行
    out_pos = [
        (0, 0),
        (W+GAP, 0),
        (2*(W+GAP), 0),
        (3*(W+GAP), 0),
        (0, H+GAP),
        (W+GAP, H+GAP),
        (2*(W+GAP), H+GAP),
        (2*(W+GAP), H+GAP+900),
    ]
    total_w = 4*W + 3*GAP
    total_h = 2*H + 2*GAP + 900
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" viewBox="0 0 {total_w} {total_h}">']
    raw_bak = out[:]
    out.clear()
    defs()
    for (name, fn, w, h), (px, py) in zip(SCREENS, out_pos):
        body_start = len(out)
        fn(px, py)
        out.insert(body_start, f'<g id="{name}">')
        out.append('</g>')
    svg.extend(out)
    svg.append('</svg>')
    html = "\n".join(svg)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deck.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print("wrote", path, round(len(html)/1024, 1), "KB", "canvas", total_w, "x", total_h)

if __name__ == "__main__":
    main()
