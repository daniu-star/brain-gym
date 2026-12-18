# -*- coding: utf-8 -*-
"""补齐 PRD 缺口：F1 基线（介绍 + 结果）、F10 D14 报告。"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from build_rest import write, b64, INK, INK2, INK3, LINE, PAPER, RAISE, VERM, GLOW, LIME, MOSS, CREAM, CREAM2, CREAM3, MONO, SANS, page

# ---------------------------------------------------------------- 11 基线 · 介绍
SEG = [("01", "工作记忆", "90 秒", "记住位置，再认出来", "将开始"),
       ("02", "注意控制", "2 分钟", "看到该按的才按", "待开始"),
       ("03", "加工速度", "30 秒", "30 秒状态探针", "待开始"),
       ("04", "认知灵活", "90 秒", "在规则之间换手", "待开始"),
       ("05", "情景记忆", "2 分钟", "把名字和脸对上", "待开始")]
rows11 = "".join(f'''<div style="display:flex;align-items:center;gap:18px;padding:15px 0;border-bottom:1px solid {LINE}">
 <span class="mono" style="font-size:11px;color:{INK3};width:24px">{i}</span>
 <span style="font-size:15px;color:{INK};width:112px">{n}</span>
 <span class="mono" style="font-size:12px;color:{INK2};width:74px">{t}</span>
 <span style="font-size:13px;color:{INK2};flex:1">{d}</span>
 <span class="pill" style="height:26px;padding:0 11px;background:{VERM if s=="将开始" else "transparent"};border:1px solid {VERM if s=="将开始" else LINE}">
  <span style="font-size:10px;color:{CREAM if s=="将开始" else INK3}">{s}</span></span></div>'''
 for i, n, t, d, s in SEG)

body11 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">第一步 · 基线 · 只做一次</span></div>
<div style="position:absolute;left:88px;top:132px;width:700px">
 <div class="serif" style="font-size:88px;line-height:.98;color:{INK}">先测一次，<br>再谈努力。</div>
 <div style="margin-top:26px;font-size:16px;line-height:1.9;color:{INK2};width:560px">
  五个小测试，六到八分钟。<br>分数不重要，重要的是你今天的起点在哪。</div></div>
<div style="position:absolute;left:88px;top:462px;width:700px">{rows11}</div>
<div style="position:absolute;left:88px;bottom:56px;display:flex;align-items:center;gap:14px">
 <span class="mono" style="font-size:11px;color:{INK3}">中途可以停 · 回来接着做</span></div>
<div style="position:absolute;right:88px;top:132px;width:500px">
 <div class="card" style="padding:30px 32px">
  <div style="display:flex;justify-content:space-between;align-items:baseline">
   <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3}">进度</span>
   <span class="mono" style="font-size:11px;color:{INK3}">1 / 5</span></div>
  <div style="display:flex;gap:6px;margin-top:16px">'''
for k in range(5):
    body11 += f'<div style="flex:1;height:4px;border-radius:2px;background:{VERM if k==0 else LINE}"></div>'
body11 += f'''</div>
  <div style="margin-top:26px;font-size:22px;color:{INK}">工作记忆 · 空间位置</div>
  <div style="margin-top:10px;font-size:13px;line-height:1.8;color:{INK2}">屏幕会依次亮起方块，记住顺序，再按回放的位置。</div>
  <div style="display:flex;align-items:baseline;gap:10px;margin-top:22px">
   <span class="mono" style="font-size:40px;color:{INK}">90</span><span style="font-size:13px;color:{INK3}">秒 · 24 试</span></div>
  <div class="pill" style="margin-top:26px;height:58px;padding:0 28px;background:{VERM};justify-content:center">
   <span style="font-size:15px;font-weight:600;color:{CREAM}">开始第 1 段</span></div>
  <div style="margin-top:14px;font-size:11px;line-height:1.7;color:{INK3}">开始后请把鼠标放下，只用键盘。<br>本机计时误差 ±12ms，已计入结果。</div></div>
 <div class="glass" style="margin-top:20px;padding:24px 26px">
  <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">测完你会得到</div>
  <div style="margin-top:12px;font-size:13px;line-height:2.0;color:{INK2}">
   五个维度各自的<b style="color:{INK}">区间</b>，不是一个总分<br>
   一句「今天适合练什么」<br>
   以及，怎么说清这个数能信到哪</div></div></div>'''
write("11-baseline.html", page(1440, 1024, PAPER, body11))

# ---------------------------------------------------------------- 12 基线 · 结果
DIMS = [("工作记忆", .58, .72, "58–72"), ("注意控制", .46, .61, "46–61"),
        ("加工速度", .62, .74, "62–74"), ("认知灵活", .40, .54, "40–54"),
        ("情景记忆", .44, .59, "44–59")]
rows12 = ""
for n, a, b, lab in DIMS:
    rows12 += f'''<div style="padding:15px 0;border-bottom:1px solid {LINE}">
 <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:9px">
  <span style="font-size:14px;color:{INK}">{n}</span>
  <span class="mono" style="font-size:15px;color:{INK}">{lab}</span></div>
 <div style="position:relative;height:10px;border-radius:5px;background:#EDE7DA">
  <div style="position:absolute;left:{a*100:.0f}%;width:{(b-a)*100:.0f}%;top:0;height:10px;border-radius:5px;background:{VERM};opacity:.32"></div>
  <div style="position:absolute;left:{(a+b)/2*100:.0f}%;top:-4px;width:2px;height:18px;background:{VERM}"></div></div></div>'''
body12 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">基线结果 · 第 1 天</span></div>
<div style="position:absolute;left:88px;top:132px;width:760px">
 <div class="serif" style="font-size:72px;line-height:1.0;color:{INK}">你的起点。</div>
 <div style="margin-top:18px;font-size:15px;color:{INK2};line-height:1.9;width:560px">不是分数，是区间。区间比点更诚实——同一个人隔一天再测，本来就会晃这么多。</div></div>
<div style="position:absolute;left:88px;top:352px;width:760px">{rows12}</div>
<div style="position:absolute;left:88px;bottom:56px;display:flex;align-items:center;gap:14px">
 <div class="pill" style="height:58px;padding:0 32px;background:{VERM}"><span style="font-size:15px;font-weight:600;color:{CREAM}">进入今天</span></div>
 <span style="font-size:12px;color:{INK3}">复测建议 7 天后 · 同一台设备、同一时段</span></div>
<div style="position:absolute;right:88px;top:132px;width:440px">
 <div class="card" style="padding:28px 30px">
  <div class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3}">这份结果能信到哪</div>
  <div style="margin-top:16px;display:flex;gap:12px;align-items:flex-start">
   <span style="width:6px;height:6px;border-radius:50%;background:{MOSS};margin-top:8px"></span>
   <div style="font-size:13px;line-height:1.8;color:{INK2}"><b style="color:{INK}">测了</b>：今天这五类任务上的表现</div></div>
  <div style="margin-top:12px;display:flex;gap:12px;align-items:flex-start">
   <span style="width:6px;height:6px;border-radius:50%;background:{VERM};margin-top:8px"></span>
   <div style="font-size:13px;line-height:1.8;color:{INK2}"><b style="color:{INK}">没测</b>：智商、记忆容量上限、你以后会怎样</div></div>
  <div style="margin-top:12px;display:flex;gap:12px;align-items:flex-start">
   <span style="width:6px;height:6px;border-radius:50%;background:{INK3};margin-top:8px"></span>
   <div style="font-size:13px;line-height:1.8;color:{INK2}"><b style="color:{INK}">下次</b>：14 天后才有第二次可比</div></div></div>
 <div class="glass" style="margin-top:20px;padding:22px 26px">
  <div style="font-size:13px;line-height:1.9;color:{INK2}">睡眠少于 6 小时，注意控制这一项平均掉 4 分。这不是能力，是状态。</div></div></div>'''
write("12-baseline-result.html", page(1440, 1024, PAPER, body12))

# ---------------------------------------------------------------- 13 D14 报告
CARDS = [("区间变了多少", "工作记忆从 58–72 到 63–76。抬了，但仍在误差带里。", "看区间"),
         ("你自己觉得呢", "你说过 3 次「下午脑子糊」。D7 起有 2 次没再提。", "看自评"),
         ("也得说反例", "第 9 天你睡 4.5 小时，分数掉了 6 分。那次不是训练救回来的。", "看反例"),
         ("用得上吗", "「记住三个待办」任务：第 1 次 1/3，昨天 3/3。", "看迁移")]
grid13 = ""
for i, (t, d, tag) in enumerate(CARDS):
    grid13 += f'''<div class="card" style="padding:26px 28px;{'margin-left:20px' if i%2 else ''}">
 <div style="display:flex;justify-content:space-between;align-items:baseline">
  <span class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">0{i+1}</span>
  <span class="pill" style="height:24px;padding:0 10px;border:1px solid {LINE}"><span style="font-size:10px;color:{INK3}">{tag}</span></span></div>
 <div style="margin-top:16px;font-size:22px;color:{INK}">{t}</div>
 <div style="margin-top:12px;font-size:13px;line-height:1.9;color:{INK2}">{d}</div></div>'''
body13 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">第 14 天 · 对照报告</span></div>
<div style="position:absolute;left:88px;top:118px;width:900px">
 <div class="serif" style="font-size:96px;line-height:.98;color:{INK}">两周到了。</div>
 <div style="margin-top:20px;font-size:17px;line-height:1.9;color:{INK2};width:660px">下面四张卡，一张说变化，一张说你自己怎么感觉，一张说反例，一张说能不能用得上。看完你再决定要不要继续。</div></div>
<div style="position:absolute;left:88px;top:404px;width:1264px;display:flex;">
 <div style="width:622px">{grid13.split('</div>\n')[0]}</div></div>'''
# 直接按 2×2 排，避免拆分字符串
body13 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">第 14 天 · 对照报告</span></div>
<div style="position:absolute;left:88px;top:120px;width:1000px">
 <div class="serif" style="font-size:96px;line-height:.98;color:{INK}">两周到了。</div>
 <div style="margin-top:20px;font-size:17px;line-height:1.9;color:{INK2};width:700px">四张卡：变化、你自己的感觉、反例、能不能用得上。看完再决定要不要继续。</div></div>
<div style="position:absolute;left:88px;top:396px;width:1264px;display:flex;gap:20px">'''
for i in range(0, 4, 2):
    body13 += '<div style="flex:1;display:flex;flex-direction:column;gap:20px">'
    for j in (i, i+1):
        t, d, tag = CARDS[j]
        body13 += f'''<div class="card" style="padding:26px 28px">
  <div style="display:flex;justify-content:space-between;align-items:baseline">
   <span class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">0{j+1}</span>
   <span class="pill" style="height:24px;padding:0 10px;border:1px solid {LINE}"><span style="font-size:10px;color:{INK3}">{tag}</span></span></div>
  <div style="margin-top:14px;font-size:21px;color:{INK}">{t}</div>
  <div style="margin-top:10px;font-size:13px;line-height:1.85;color:{INK2}">{d}</div></div>'''
    body13 += "</div>"
body13 += f'''</div>
<div style="position:absolute;left:88px;bottom:76px;display:flex;align-items:center;gap:16px">
 <div class="pill" style="height:58px;padding:0 32px;background:{VERM}"><span style="font-size:15px;font-weight:600;color:{CREAM}">继续练</span></div>
 <div class="pill" style="height:58px;padding:0 26px;border:1px solid {LINE}"><span style="font-size:14px;color:{INK2}">先停两周</span></div>
 <span style="font-size:12px;color:{INK3}">停练不删数据，回来接着看</span></div>'''
write("13-d14-report.html", page(1440, 1024, PAPER, body13))
print("ok")
