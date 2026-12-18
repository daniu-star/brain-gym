# -*- coding: utf-8 -*-
"""F3 断线续训态"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from build_rest import write, INK, INK2, INK3, LINE, PAPER, RAISE, VERM, GLOW, LIME, MOSS, CREAM, CREAM2, CREAM3, MONO, SANS, page

# 左：训练页中断态（620×760 迷你）
panel = f'''<div style="position:absolute;left:0;top:0;width:620px;height:760px;border-radius:22px;background:{PAPER};border:1px solid {LINE};overflow:hidden">
 <div style="height:2px;background:#E6DFD0;position:relative"><div style="position:absolute;left:0;top:0;height:2px;width:54%;background:{INK}"></div></div>
 <div style="display:flex;justify-content:space-between;padding:16px 26px 0">
  <span class="mono" style="font-size:11px;color:{INK3}">13 / 24</span>
  <span class="mono" style="font-size:11px;color:{INK3}">01:38 / 03:00</span></div>
 <div style="position:absolute;left:0;right:0;top:300px;display:flex;justify-content:center">
  <div style="width:26px;height:26px;border-radius:3px;background:{INK}"></div></div>
 <div style="position:absolute;left:0;right:0;top:470px;display:flex;justify-content:center">
  <div style="width:8px;height:8px;border-radius:4px;background:{INK}"></div></div>
 <div style="position:absolute;inset:0;background:rgba(246,242,233,.72);backdrop-filter:blur(10px)"></div>
 <div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:420px;background:{RAISE};
  border:1px solid {LINE};border-radius:18px;padding:28px 30px;box-shadow:0 24px 48px rgba(23,21,18,.10)">
  <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{VERM}">断线 12 秒</div>
  <div style="margin-top:14px;font-size:24px;color:{INK};line-height:1.35">你停在 13 / 24。</div>
  <div style="margin-top:10px;font-size:13px;line-height:1.85;color:{INK2}">已经做完的 12 个试次都算数，剩 1 分 22 秒。</div>
  <div style="margin-top:20px;display:flex;gap:12px;align-items:center">
   <div class="pill" style="height:52px;padding:0 26px;background:{VERM}"><span style="font-size:14px;font-weight:600;color:{CREAM}">接着做</span></div>
   <div class="pill" style="height:52px;padding:0 22px;border:1px solid {LINE}"><span style="font-size:13px;color:{INK2}">这次重来</span></div></div>
  <div style="margin-top:14px;font-size:11px;color:{INK3}">重来不扣分，也不影响连续天数</div></div></div>'''

body17 = f'''<div style="position:absolute;left:88px;top:52px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">训练中断 · 恢复</span></div>
<div style="position:absolute;left:88px;top:118px;width:700px">
 <div class="serif" style="font-size:52px;line-height:1.06;color:{INK}">断了，就接着做。</div>
 <div style="margin-top:14px;font-size:14px;line-height:1.85;color:{INK2};width:560px">计时会停，已做的试次保留。你不用重新开始，也不会因为网差被扣掉一天。</div></div>
<div style="position:absolute;left:88px;top:264px">{panel}</div>
<div style="position:absolute;left:748px;top:264px;width:604px">
 <div class="card" style="padding:26px 30px">
  <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">断线时我们做什么</div>'''
for i, (t, d) in enumerate([("计时立刻暂停", "网络断开的 300ms 内停止计时，不让延迟污染反应时"),
                            ("已完成的试次全部保留", "按 sequence_hash 校验，重连后从第 13 试继续"),
                            ("30 秒内重连自动接上", "不需要点任何东西，回到页面就在原处"),
                            ("超过 10 分钟判定本次作废", "作废不进分数，但**不扣连续天数**")]):
    body17 += f'''<div style="display:flex;gap:14px;margin-top:16px">
  <span class="mono" style="font-size:10px;color:{VERM};margin-top:3px">0{i+1}</span>
  <div><div style="font-size:14px;color:{INK}">{t}</div>
   <div style="margin-top:5px;font-size:12px;line-height:1.75;color:{INK3}">{d}</div></div></div>'''
body17 += f'''</div>
 <div class="glass" style="margin-top:20px;padding:24px 28px">
  <div style="font-size:13px;line-height:1.9;color:{INK2}">训练是零材质的，恢复卡是唯一允许出现的浮层。<br>它出现时，背景压到 72% 白，不叠任何渐变。</div></div>
 <div style="margin-top:20px;display:flex;gap:14px">
  <div class="card" style="flex:1;padding:18px 20px"><div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">常见于</div>
   <div style="margin-top:8px;font-size:12px;line-height:1.8;color:{INK2}">地铁过隧道<br>笔记本合盖<br>切到了别的 tab</div></div>
  <div class="card" style="flex:1;padding:18px 20px"><div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">不会发生</div>
   <div style="margin-top:8px;font-size:12px;line-height:1.8;color:{INK2}">分数清零<br>连续天数归零<br>要你重新做一遍</div></div></div></div>'''
write("17-resume.html", page(1440, 1024, PAPER, body17))
print("ok")
