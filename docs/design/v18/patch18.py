#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v18 页面改造 v2：三层空间 + 非正交元素 + 图形层。可重复执行（已插入则跳过）。"""
import io, os, re

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "pages")

def rd(n): return io.open(os.path.join(P, n), encoding="utf-8").read()
def wr(n, s): io.open(os.path.join(P, n), "w", encoding="utf-8").write(s)

def ins(html, anchor, block, where="before", tag="", required=True):
    if tag and tag in html: return html, "skip"
    c = html.count(anchor)
    if c != 1:
        if required: print("  [FAIL] anchor %r count=%d" % (anchor[:44], c))
        return html, "fail"
    return html.replace(anchor, (block + anchor) if where == "before" else (anchor + block)), "ok"

ICON = {
 "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="8.2"/><path d="M12 9.4v4.2l2.9 1.8"/><path d="M9.4 3.2h5.2"/></svg>',
 "wave":  '<svg viewBox="0 0 24 24"><path d="M2.6 14.6l3.5-5.4 3.1 7.8 3.6-9.6 3.3 8.1 3.1-5.1"/></svg>',
 "eye":   '<svg viewBox="0 0 24 24"><path d="M2.6 12.2c3-4.6 6.1-6.8 9.4-6.8s6.4 2.2 9.4 6.8c-3 4.4-6.1 6.6-9.4 6.6S5.6 16.6 2.6 12.2z"/><circle cx="12" cy="12.2" r="2.5"/></svg>',
 "key":   '<svg viewBox="0 0 24 24"><path d="M3.6 8.4h16.8v7.2H3.6z"/><path d="M7 12h.01M10.3 12h.01M13.6 12h.01M16.9 12h.01"/></svg>',
 "bars":  '<svg viewBox="0 0 24 24"><path d="M4.4 19.2v-4.4M9 19.2v-8.3M13.6 19.2v-6M18.2 19.2V8.2"/><path d="M3 20.4h18"/></svg>',
 "seal":  '<svg viewBox="0 0 24 24"><path d="M5.4 4.8h13.2v14.4H5.4z"/><path d="M8.6 9.4h6.8M8.6 12.6h6.8M9.9 15.8h4.2"/></svg>',
}

def icons(*pairs, abs_pos=None, dark=False):
    its = "".join('<span class="it"><span class="ico">%s</span>%s</span>' % (ICON[n], w) for n, w in pairs)
    style = ""
    if abs_pos: style = ' style="position:absolute;left:' + abs_pos[0] + ';top:' + abs_pos[1] + ';z-index:4"'

    cls = "icons dark" if dark else "icons"
    return '<div class="%s"%s>%s</div>' % (cls, style, its)

HAND_PATHS = {
 "sweep": "M4 30c26-14 52-20 78-14 26 6 48 20 62 38",
 "hook":  "M4 8c18 2 30 12 33 24 1 6-2 11-7 12-6 1-10-5-8-10 1-4 5-6 9-5",
 "curl":  "M3 44c8-12 8-26 2-36-3-5-9-3-9 3 0 4 4 7 8 5",
 "wave":  "M2 22c14-9 26 9 40 0 14-9 26 9 40 0",
}

def hand(pos, size=(140, 60), path="sweep", klass="ink", z=5):
    w, h = size; l, t = pos
    return ('<svg class="hand" style="left:%s;top:%s;z-index:%d" width="%d" height="%d" viewBox="0 0 %d %d" aria-hidden="true">'
            '<path class="%s" d="%s"/></svg>' % (l, t, z, w, h, w, h, klass, HAND_PATHS[path]))

def annot(pos, txt, w=186, flip=False, z=6):
    l, t = pos
    d = "M62 6c-22 2-40 8-54 22-4 4-7 9-9 15" if flip else "M4 6c22 2 40 8 54 22 4 4 7 9 9 15"
    return ('<div class="annot" style="left:%s;top:%s;z-index:%d" aria-hidden="true">'
            '<svg class="a-line" width="%d" height="48" viewBox="0 0 %d 48"><path d="%s"/></svg>'
            '<div class="a-txt">%s</div></div>' % (l, t, z, w, w, d, txt))

def heat(mini=False, now=None):
    cols = 15 if mini else 10
    n = 30
    cells = []
    for i in range(n):
        if i in (0, 3, 6, 9, 13, 17, 21, 24, 27, 29): c = "hc void"
        elif i in (8, 15, 22): c = "hc l2"
        elif i % 3 == 0: c = "hc l1"
        else: c = "hc"
        if i == 23: c = "hc l3"
        if now is not None and i == now: c = "hc now"
        cells.append('<span class="%s"></span>' % c)
    cls = "chart-heat mini" if mini else "chart-heat"
    return '<div class="%s"><div class="hw">%s</div></div>' % (cls, "".join(cells))

SCATTER = """
<svg viewBox="0 0 1120 198" preserveAspectRatio="none" aria-hidden="true">
  <defs><linearGradient id="gband" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#8B8578" stop-opacity=".20"/>
    <stop offset="1" stop-color="#8B8578" stop-opacity=".04"/></linearGradient></defs>
  <path d="M0 138 L93 131 186 136 279 124 372 128 465 116 558 119 651 108 744 112 837 100 930 96 1023 92 1120 88
           L1120 60 1023 64 930 68 837 72 744 84 651 80 558 91 465 88 372 100 279 96 186 108 93 103 0 110 Z"
        fill="url(#gband)"/>
  <polyline fill="none" stroke="#171512" stroke-width="1.4" stroke-linejoin="round"
        points="0,120 93,115 186,122 279,110 372,114 465,102 558,105 651,94 744,98 837,86 930,82 1023,78 1120,74"/>
  <path d="M0 196h1120" stroke="rgba(31,29,24,.16)" stroke-width=".5" fill="none"/>
</svg>
""" + "".join(
    '<i style="position:absolute;left:%s%%;top:%spx;width:7px;height:7px;border-radius:50%%;background:%s;box-shadow:0 0 0 2px rgba(246,242,233,.6)"></i>'
    % (round(100 * i / 12, 2), y, "#B0491D" if i == 12 else ("#171512" if i % 2 == 0 else "transparent"))
    for i, y in enumerate([120, 115, 122, 110, 114, 102, 105, 94, 98, 86, 82, 78, 74])
)

COVER = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>回神 Resnap · 纸本第一版</title>
<style>/*__BASE__*/
html,body{margin:0;padding:0}
</style></head>
<body>
<div class="cover" data-frame="1440x900" style="position:relative;width:1440px;height:900px;overflow:hidden;background:var(--paper)">

  <div class="deep" style="position:absolute;left:0;top:0;width:638px;height:900px">
    <div class="deep-plate" style="background-image:url('../assets/plate/plate-band-1.jpg');background-position:32% 50%"></div>
    <div class="deep-wash"></div>
    <div class="deep-grain"></div>
    <div style="position:relative;z-index:3;padding:54px 0 0 64px">
      <div style="font-family:var(--serif);font-size:20px;letter-spacing:.16em;color:rgba(251,247,239,.74)">回 神</div>
      <div style="margin-top:6px;font-family:var(--mono);font-size:12px;letter-spacing:.2em;color:rgba(251,247,239,.42)">RESNAP PAPER EDITION</div>
    </div>
    <div style="position:absolute;left:64px;bottom:76px;z-index:3;max-width:470px">
      <div style="font-family:var(--serif);font-size:48px;line-height:1.3;color:#FBF7EF">每天四分钟，<br>量一次今天的脑力。</div>
      <div style="margin-top:20px;max-width:430px;font-size:16px;line-height:1.75;color:rgba(251,247,239,.76)">它不做诊断，不承诺变聪明。<br>只把今天量到的那个数，跟昨天的你自己比。</div>
      """ + icons(("clock", "四分钟"), ("wave", "n-back"), ("eye", "只读不判断"), dark=True) + """
    </div>
    <div class="seal-tilt" style="left:470px;bottom:214px" aria-hidden="true"><span>神</span></div>
    """ + hand((470, 500), (128, 58), "hook", "thin") + """
  </div>

  <div style="position:absolute;left:638px;top:0;width:802px;height:900px;padding:56px 76px 0">
    <div style="display:flex;justify-content:space-between;align-items:baseline;border-bottom:.5px solid var(--rule-hard);padding-bottom:14px">
      <span style="font-family:var(--mono);font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--ink-4)">INDEX · 12 SCREENS</span>
      <span style="font-family:var(--mono);font-size:12px;letter-spacing:.12em;color:var(--ink-4)">2026.12</span>
    </div>

    <div style="margin-top:36px;font-family:var(--serif);font-weight:600;font-size:48px;line-height:1.16;letter-spacing:.01em;color:var(--ink)">雾在退之前，<br>先知道它在。</div>

    <div style="margin-top:20px;font-size:16px;line-height:1.75;color:var(--ink-3);max-width:560px">
      一个只做一件事的产品：给你一个数，和一条今天的训练处方。<br>
      数只跟你自己比，处方只按今天的余额开。
    </div>

    <div style="margin-top:38px;display:grid;grid-template-columns:1fr 1fr;column-gap:30px">
      <div>
        <div style="font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--ink-4)">TODAY</div>
        <div style="margin-top:10px;display:flex;align-items:baseline;gap:14px">
          <span style="font-family:var(--mono);font-size:var(--fs-d2);line-height:.9;letter-spacing:-.02em;color:var(--ink)">57</span>
          <span style="font-family:var(--serif);font-size:var(--fs-h2);color:var(--cinnabar)">发闷</span>
        </div>
        <div style="margin-top:8px;font-size:13px;color:var(--ink-3)">比上次高 1 · 门槛 4.4 · 不算变化</div>
      </div>
      <div>
        <div style="font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--ink-4)">LAST 30 DAYS</div>
        <div style="margin-top:12px">""" + heat(now=23) + """</div>
      </div>
    </div>

    <div style="margin-top:42px;border-top:.5px solid var(--rule);padding-top:20px">
      <div style="font-family:var(--mono);font-size:12px;letter-spacing:.12em;color:var(--ink-4);text-transform:uppercase">INSIDE</div>
      <div style="margin-top:12px;display:grid;grid-template-columns:repeat(4,1fr);gap:6px 18px;font-size:13px;line-height:2;color:var(--ink-3)">
        <span>01 落地</span><span>02 今天</span><span>03 趋势</span><span>04 依据</span>
        <span>05 解读</span><span>07 移动</span><span>08 换挡</span><span>11 训练台</span>
        <span>12 Flanker</span><span>13 n-back</span><span>14 结算</span><span>—</span>
      </div>
    </div>

    <div style="position:absolute;left:76px;right:76px;bottom:44px;display:flex;justify-content:space-between;align-items:baseline;border-top:.5px solid var(--rule);padding-top:16px">
      <span style="font-family:var(--serif);font-size:13px;color:var(--ink-3)">不承诺变聪明 · 不排名 · 不做医疗诊断</span>
      <span style="font-family:var(--mono);font-size:11px;letter-spacing:.12em;color:var(--ink-4)">1440 × 900</span>
    </div>
  </div>

  """ + hand((690, 92), (150, 54), "wave", "thin") + """
</div>
</body></html>
"""

DEEP_BAND = """
<section class="band" style="padding:0 0 84px">
  <div class="deep" style="height:392px;border-radius:32px">
    <div class="deep-plate" style="background-image:url('../assets/plate/plate-band-1.jpg');background-position:44% 46%"></div>
    <div class="deep-wash"></div>
    <div class="deep-grain"></div>
    <div class="deep-inner">
      <div class="dk">WHY FOUR MINUTES</div>
      <div class="dh">长了就做不完，<br>做不完就明天再测。</div>
      <div class="dbody">48 试次是 n-back 的有效剂量。再长的后半段，正确率会掉进噪声，量出来的数也不能用。</div>
      """ + icons(("clock", "四分钟一条"), ("bars", "48 试次"), ("seal", "只认测量"), dark=True) + """
    </div>
    """ + hand((1092, 104), (150, 60), "curl", "thin") + annot((1010, 72), "这一段不发光", 168) + """
    <div class="tex-glass" aria-hidden="true"></div>
  </div>
</section>
"""

CHART_PANEL = """<div class="chart-panel">
  <div class="cp-h">
    <div><div class="cp-k">BALANCE · 30 DAYS</div></div>
    <div style="text-align:right">
      <div class="cp-v">+6.4</div>
      <div style="margin-top:4px;font-size:13px;color:var(--ink-3)">门槛 4.4 · 只有 4 次算真变化</div>
    </div>
  </div>
  <div class="cp-body">""" + SCATTER + """</div>
</div>

"""

STRIP = """<div class="fig-panel chart-panel" style="padding:22px 28px 18px">
  <div class="cp-h"><div class="cp-k">SAME RULER</div>
  <div style="font-size:13px;color:var(--ink-3)">两次都落在 ±2.2 里</div></div>
  <div style="position:relative;z-index:2;margin-top:16px;height:74px">
  <svg viewBox="0 0 1200 74" preserveAspectRatio="none" aria-hidden="true">
    <path d="M0 60h1200" stroke="rgba(31,29,24,.16)" stroke-width=".5"/>
    <path d="M446 40h16" stroke="rgba(31,29,24,.30)" stroke-width="1" stroke-dasharray="2 3"/>
    <circle cx="446" cy="40" r="4" fill="transparent" stroke="#171512" stroke-width="1.2"/>
    <circle cx="462" cy="28" r="5" fill="#B0491D"/>
  </svg></div></div>

"""

def main():
    log = []
    wr("00-cover.html", COVER); log.append(("00-cover", "rewrite", "ok"))

    s = rd("01-landing.html")
    s, r = ins(s, '<section class="band how">', DEEP_BAND, "before", tag='WHY FOUR MINUTES')
    wr("01-landing.html", s); log.append(("01-landing", "deep-band", r))

    s = rd("02-today.html")
    s, r1 = ins(s, '<div class="window">', '\n    <div class="tex-glass" aria-hidden="true"></div>' + annot((676, 232), "一个数就够了", 176, True), "after", tag='一个数就够了')
    s, r2 = ins(s, '<p class="week-note">差值不到 4.4 的点，画平。<br>连续 3 次同向，才连成一段。</p>',
                '\n          <div style="margin-top:14px">' + heat(mini=True, now=23) + '</div>', "after", tag='chart-heat')
    wr("02-today.html", s); log.append(("02-today", "tex+annot+heat", "%s/%s" % (r1, r2)))

    s = rd("03-trend.html")
    i0 = s.find('<div class="chart">'); i1 = s.find('<div class="xax">')
    if i0 > 0 and i1 > i0 and 'chart-panel' not in s:
        s = s[:i0] + CHART_PANEL + s[i1:]
        log.append(("03-trend", "chart replace", "ok"))
    else:
        log.append(("03-trend", "chart replace", "fail/skip"))
    wr("03-trend.html", s)

    s = rd("04-evidence.html")
    s, r1 = ins(s, '<div class="tblwrap">', '<div class="tex-cloth" aria-hidden="true"></div>\n  ', "before", tag='tex-cloth')
    s, r2 = ins(s, '<div class="n num">4 / 11</div>', '\n      <div style="margin-top:14px">' + heat(mini=True, now=23) + '</div>', "after", tag='chart-heat')
    wr("04-evidence.html", s); log.append(("04-evidence", "cloth+heat", "%s/%s" % (r1, r2)))

    s = rd("05-ai.html")
    s, r1 = ins(s, '<div class="cols">', icons(("eye", "只解释"), ("seal", "不算数"), ("key", "换模型"), abs_pos=("120px","796px")), "before", tag='class="icons"')
    wr("05-ai.html", s); log.append(("05-ai", "icons-abs", r1))

    s = rd("07-mobile.html")
    s, r1 = ins(s, '<div class="mbody">', '<div class="tex-glass" aria-hidden="true"></div>\n  ', "before", tag='tex-glass')
    s, r2 = ins(s, '<div class="msay">', icons(("clock", "四分钟"), abs_pos=("30px","664px")), "before", tag='class="icons"')
    wr("07-mobile.html", s); log.append(("07-mobile", "glass+icons", "%s/%s" % (r1, r2)))

    for n, pl in (("08-switch.html", "plate-glass-2.jpg"), ("12-flanker.html", "plate-glass-3.jpg"), ("13-nback.html", "plate-band-2.jpg")):
        s = rd(n)
        s, r = ins(s, '<div class="arena">',
                   '<div class="deep-plate" style="background-image:url(\'../assets/plate/%s\')"></div><div class="deep-wash"></div><div class="deep-grain"></div>' % pl,
                   "after", tag='deep-plate')
        if r == "ok":
            s = s.replace('<div class="arena">', '<div class="arena deep">', 1)
        wr(n, s); log.append((n, "deep-arena", r))

    s = rd("11-train.html")
    s, r1 = ins(s, '<div class="cards">', icons(("clock", "2–6 分钟"), ("key", "空格开始"), ("bars", "做完才出数")) + '\n  ', "before", tag='class="icons"')
    s, r2 = ins(s, '<div class="head">', '<div class="tex-cloth" aria-hidden="true"></div>\n  ', "before", tag='tex-cloth')
    wr("11-train.html", s); log.append(("11-train", "icons+cloth", "%s/%s" % (r1, r2)))

    s = rd("14-settle.html")
    s, r = ins(s, '<div class="tracks">', STRIP, "before", tag='SAME RULER')
    wr("14-settle.html", s); log.append(("14-settle", "strip", r))

    for a, b, c in log: print("%-13s %-14s %s" % (a, b, c))

if __name__ == "__main__":
    main()
