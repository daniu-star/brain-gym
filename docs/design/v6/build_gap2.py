# -*- coding: utf-8 -*-
"""补齐：F10 D7 预热卡、08 移动三 tab、F6 脑力拉伸、F12 通知。"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from build_rest import write, b64, INK, INK2, INK3, LINE, PAPER, RAISE, VERM, GLOW, LIME, MOSS, CREAM, CREAM2, CREAM3, MONO, SANS, page

MUT = "rgba(90,85,75,.55)"

# ---------------------------------------------------------------- 14 D7 预热卡
body14 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">第 7 天 · 预热</span></div>
<div style="position:absolute;left:88px;top:140px;width:720px">
 <div class="serif" style="font-size:96px;line-height:.98;color:{INK}">先别急着<br>下结论。</div>
 <div style="margin-top:28px;font-size:16px;line-height:1.95;color:{INK2};width:560px">
  七天的记录还不够判断有没有用。这不是敷衍你——<br>反复测同一个能力，本来就有 6 分的天然晃动，<br>七天里你睡了三晚不足六小时。</div></div>
<div style="position:absolute;left:88px;top:556px;width:720px">
 <div style="display:flex;gap:20px">'''
for n, v, u in [("练了", "5", "天"), ("有效", "4", "次进分"), ("复测还有", "7", "天")]:
    body14 += f'''<div class="card" style="width:216px;padding:22px 24px">
  <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">{n}</div>
  <div style="display:flex;align-items:baseline;gap:6px;margin-top:8px">
   <span class="mono" style="font-size:44px;color:{INK}">{v}</span><span style="font-size:12px;color:{INK3}">{u}</span></div></div>'''
body14 += f'''</div>
 <div style="margin-top:24px;font-size:13px;line-height:1.9;color:{INK3}">这天我们只给你看一个东西：你自己的记录。第 14 天才给对照。</div></div>
<div style="position:absolute;left:88px;bottom:64px;display:flex;align-items:center;gap:16px">
 <div class="pill" style="height:58px;padding:0 30px;background:{VERM}"><span style="font-size:15px;font-weight:600;color:{CREAM}">看我这几天的记录</span></div>
 <div class="pill" style="height:58px;padding:0 26px;border:1px solid {LINE}"><span style="font-size:14px;color:{INK2}">直接继续练</span></div></div>
<div style="position:absolute;right:88px;top:140px;width:468px">
 <div class="card" style="padding:30px 32px">
  <div class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3}">为什么不是七天下结论</div>
  <div style="margin-top:18px;display:flex;gap:12px;align-items:flex-start">
   <span class="mono" style="font-size:11px;color:{VERM};margin-top:2px">01</span>
   <div style="font-size:13px;line-height:1.85;color:{INK2}">同一套题隔一周再测，分数自然浮动 <b style="color:{INK}">±6</b>。七天的变化量通常还在这条线以内。</div></div>
  <div style="margin-top:14px;display:flex;gap:12px;align-items:flex-start">
   <span class="mono" style="font-size:11px;color:{VERM};margin-top:2px">02</span>
   <div style="font-size:13px;line-height:1.85;color:{INK2}">训练带来的真实变化，早期只有 <b style="color:{INK}">0.2–0.5 分/周</b>，要两周才够从噪声里冒出来。</div></div>
  <div style="margin-top:14px;display:flex;gap:12px;align-items:flex-start">
   <span class="mono" style="font-size:11px;color:{VERM};margin-top:2px">03</span>
   <div style="font-size:13px;line-height:1.85;color:{INK2}">七天的多数波动来自睡眠与时段，不是你的能力。</div></div></div>
 <div class="glass" style="margin-top:22px;padding:26px 28px">
  <div style="font-size:13px;line-height:1.9;color:{INK2}">第 7 天的正确用法：确认你还愿意来。<br>愿不愿意来，比有没有变强重要得多。</div></div></div>'''
body14 += f'''<div style="position:absolute;left:88px;top:720px;width:720px">
 <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">这 7 天</div>
 <div style="display:flex;gap:10px;margin-top:12px">'''
for d, ok in [("一",1),("二",1),("三",0),("四",1),("五",0),("六",1),("日",1)]:
    body14 += f'''<div style="width:84px;height:64px;border-radius:14px;background:{RAISE if ok else "transparent"};border:1px solid {LINE};display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px">
  <span style="font-size:11px;color:{INK3}">{d}</span>
  <span style="width:8px;height:8px;border-radius:4px;background:{VERM if ok else "#DFD8C8"}"></span></div>'''
body14 += f'''</div>
 <div style="margin-top:16px;font-size:12px;color:{INK3}">练了 5 天，缺的两次都在加班周。</div></div>
<div style="position:absolute;right:88px;top:724px;width:468px">
 <div class="card" style="padding:24px 26px">
  <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">第 14 天你会看到</div>
  <div style="margin-top:12px;font-size:13px;line-height:1.9;color:{INK2}">一个区间、一句你自己的判断、一条反例、一个能不能用上的证据。</div></div></div>'''
body14 += f'''<div style="position:absolute;left:88px;bottom:20px;width:1264px;display:flex;justify-content:space-between;align-items:center;border-top:1px solid {LINE};padding-top:16px">
 <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">回神 · 第 7 天</span>
 <span style="font-size:11px;color:{INK3}">下一条通知在第 13 天 20:00</span></div>'''
body14 += f'''<div style="position:absolute;left:88px;top:846px;width:720px;font-size:11px;color:{INK3}">缺的两天不用补。断层不超过 2 天，模型不算你断签。</div>'''
write("14-d7-card.html", page(1440, 1024, PAPER, body14))

# ---------------------------------------------------------------- 08 移动三 tab
def phone(x, title, inner, active):
    tabs = [("今日", "今日"), ("趋势", "趋势"), ("我", "我")]
    bar = "".join(f'''<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:4px">
   <div style="width:22px;height:22px;border-radius:7px;background:{INK if t==active else ("#E6DFD0" if True else "#000")};opacity:{1 if t==active else .55}"></div>
   <span style="font-size:10px;color:{INK if t==active else INK3}">{t}</span></div>''' for t, _ in tabs)
    return f'''<div style="position:absolute;left:{x}px;top:60px;width:380px;height:820px;border-radius:32px;background:{PAPER};
 border:1px solid rgba(23,21,18,.10);box-shadow:0 30px 60px rgba(23,21,18,.10);overflow:hidden">
 <div style="padding:14px 20px 0;display:flex;justify-content:space-between;align-items:center">
  <span class="mono" style="font-size:10px;color:{INK2}">14:10</span>
  <span class="mono" style="font-size:10px;color:{INK3}">●●●</span></div>
 <div style="padding:8px 22px 0;display:flex;justify-content:space-between;align-items:baseline">
  <span style="font-size:13px;color:{INK};font-weight:600">{title}</span>
  <span class="mono" style="font-size:10px;color:{INK3}">12 天</span></div>
 <div style="padding:10px 22px 0;height:700px;overflow:hidden">{inner}</div>
 <div style="position:absolute;left:0;right:0;bottom:0;height:66px;display:flex;align-items:center;border-top:1px solid {LINE};background:rgba(255,252,246,.96)">{bar}</div></div>'''

inner_today = f'''<div class="serif" style="font-size:86px;line-height:.9;color:{INK};margin-top:4px">68</div>
<span style="font-size:13px;color:{INK2}">偏涩 · 比平时低一点</span>
<div style="margin-top:16px;border-radius:18px;background:{RAISE};border:1px solid {LINE};padding:16px 18px">
 <div style="font-size:13px;color:{INK};font-weight:600">今天练这三件</div>
 <div style="margin-top:10px;display:flex;justify-content:space-between;font-size:12px;color:{INK2}"><span>空间位置</span><span class="mono">2′</span></div>
 <div style="margin-top:8px;display:flex;justify-content:space-between;font-size:12px;color:{INK2}"><span>抗干扰</span><span class="mono">2′</span></div></div>
<div style="margin-top:18px;height:54px;border-radius:999px;background:{VERM};display:flex;align-items:center;justify-content:center">
 <span style="font-size:14px;font-weight:600;color:{CREAM}">开始今日训练</span></div>
<div style="margin-top:14px;font-size:11px;color:{INK3}">4 分钟 · 3 个模块</div>'''

inner_trend = f'''<div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3};margin-top:6px">30 天</div>
<div class="mono" style="font-size:64px;line-height:.95;color:{INK}">68</div>
<svg width="336" height="120" style="margin-top:10px">
 <polyline points="0,86 34,80 68,84 102,70 136,66 170,72 204,54 238,48 272,56 306,36"
  fill="none" stroke="{INK}" stroke-width="2.2"/>
 <circle cx="306" cy="36" r="4" fill="{VERM}"/></svg>
<div style="display:flex;gap:10px;margin-top:8px">
 <div style="flex:1;border-radius:14px;background:{RAISE};border:1px solid {LINE};padding:12px 14px">
  <div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">睡眠</div><div class="mono" style="font-size:20px;color:{INK}">6.1<span style="font-size:10px">h</span></div></div>
 <div style="flex:1;border-radius:14px;background:{RAISE};border:1px solid {LINE};padding:12px 14px">
  <div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">训练</div><div class="mono" style="font-size:20px;color:{INK}">5<span style="font-size:10px">天</span></div></div></div>
<div style="margin-top:12px;border-radius:14px;background:rgba(63,101,80,.10);padding:12px 14px;font-size:11px;color:{MOSS}">睡够的那周，明显在抬</div>'''

inner_me = f'''<div style="display:flex;align-items:center;gap:12px;margin-top:6px">
 <div style="width:52px;height:52px;border-radius:26px;background:#E6DFD0"></div>
 <div><div style="font-size:14px;color:{INK}">林哲</div><div style="font-size:11px;color:{INK3}">138****6021</div></div></div>
<div style="margin-top:18px;border-radius:18px;background:{RAISE};border:1px solid {LINE};padding:16px 18px;display:flex;justify-content:space-between">
 <div><div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">连续</div><div class="mono" style="font-size:30px;color:{INK}">12<span style="font-size:11px">天</span></div></div>
 <div><div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">累计</div><div class="mono" style="font-size:30px;color:{INK}">41<span style="font-size:11px">次</span></div></div></div>'''
for n, on in [("每日提醒", True), ("周报", True), ("实验邀请", False)]:
    inner_me += f'''<div style="display:flex;justify-content:space-between;align-items:center;padding:13px 2px;border-bottom:1px solid {LINE}">
 <span style="font-size:13px;color:{INK2}">{n}</span>
 <span style="width:38px;height:22px;border-radius:11px;background:{VERM if on else LINE};position:relative">
  <span style="position:absolute;top:2px;{'right' if on else 'left'}:2px;width:18px;height:18px;border-radius:9px;background:{CREAM}"></span></span></div>'''

body08 = f'''<div style="position:absolute;left:88px;top:8px"><span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">08 移动 · 三个 tab</span></div>{phone(88,"今日",inner_today,"今日")}{phone(508,"趋势",inner_trend,"趋势")}{phone(928,"我",inner_me,"我")}'''
body08 += f'''<div style="position:absolute;left:88px;bottom:26px;width:1264px;display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(23,21,18,.12);padding-top:16px">
 <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">390 × 844 · iPhone 14</span>
 <span style="font-size:11px;color:{INK3}">底部 tab 常驻；训练与基线为全屏流程，不显示 tab</span></div>'''
write("08-mobile-tabs.html", page(1440, 1024, "#EDE7DA", body08))

# ---------------------------------------------------------------- 15 脑力拉伸 F6
body15 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">脑力拉伸 · 90 秒</span></div>
<div style="position:absolute;left:88px;top:132px;width:700px">
 <div class="serif" style="font-size:72px;line-height:1.02;color:{INK}">90 秒，<br>练一件真事。</div>
 <div style="margin-top:20px;font-size:15px;line-height:1.9;color:{INK2};width:560px">不是游戏题。是把刚练的东西，搬进今天真正要用的地方。</div></div>
<div style="position:absolute;left:88px;top:396px;width:700px">'''
TASKS = [("记住 3 个待办", "写三件今天必须记住的事，10 分钟后我叫你", "90 秒", "将开始"),
         ("会议要点压成 3 句", "散会后把内容外化，趁热", "90 秒", "待开始"),
         ("睡前回放一个片段", "今天哪件事最费脑子？写一句", "90 秒", "待开始")]
for t, d, s, st in TASKS:
    body15 += f'''<div class="card" style="padding:20px 24px;margin-bottom:14px;display:flex;align-items:center;gap:18px">
 <div style="flex:1"><div style="font-size:17px;color:{INK}">{t}</div>
  <div style="margin-top:6px;font-size:12px;color:{INK3}">{d}</div></div>
 <span class="mono" style="font-size:12px;color:{INK2}">{s}</span>
 <span class="pill" style="height:30px;padding:0 14px;background:{VERM if st=="将开始" else "transparent"};border:1px solid {VERM if st=="将开始" else LINE}">
  <span style="font-size:11px;color:{CREAM if st=="将开始" else INK3}">{st}</span></span></div>'''
body15 += f'''</div>
<div style="position:absolute;right:88px;top:132px;width:468px">
 <div class="card" style="padding:32px 34px">
  <div style="display:flex;justify-content:space-between;align-items:baseline">
   <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3}">正在做</span>
   <span class="mono" style="font-size:11px;color:{VERM}">01:12</span></div>
  <div style="margin-top:18px;font-size:22px;color:{INK};line-height:1.4">记住这三个待办</div>
  <div style="margin-top:16px">'''
for i, s in enumerate(["周五前把合同附件的第 3 版发出去", "下午 4 点和产品对一下埋点口径", "回家路上买电池"]):
    body15 += f'''<div style="display:flex;gap:12px;padding:9px 0;border-bottom:1px solid {LINE}">
   <span class="mono" style="font-size:11px;color:{INK3}">0{i+1}</span>
   <span style="font-size:13px;color:{INK2};line-height:1.6">{s}</span></div>'''
body15 += f'''</div>
  <div style="margin-top:20px;height:6px;border-radius:3px;background:#EDE7DA;position:relative">
   <div style="position:absolute;left:0;top:0;height:6px;width:20%;border-radius:3px;background:{VERM}"></div></div>
  <div style="margin-top:10px;font-size:11px;color:{INK3}">还剩 78 秒 · 到点我会提醒你</div></div>
 <div class="glass" style="margin-top:20px;padding:24px 26px">
  <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">为什么这算训练</div>
  <div style="margin-top:12px;font-size:13px;line-height:1.85;color:{INK2}">把记忆外化到真实任务上，才可能在生活里用出来。实验室的近迁移证据是稳的，远迁移还不好说。</div></div></div>'''
body15 += f'''<div style="position:absolute;left:88px;top:700px;width:700px">
 <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">做完会留下什么</div>
 <div style="display:flex;gap:14px;margin-top:12px">'''
for n, d in [("一条记录", "写下的三件事进了你的日志"), ("进周报", "周末合成本周小结"), ("可回看", "点开就能改、能划掉")]:
    body15 += f'''<div class="card" style="flex:1;padding:18px 20px">
  <div style="font-size:14px;color:{INK}">{n}</div>
  <div style="margin-top:8px;font-size:11px;line-height:1.7;color:{INK3}">{d}</div></div>'''
body15 += f'''</div></div>'''
body15 += f'''<div style="position:absolute;left:88px;bottom:56px;width:700px;display:flex;align-items:center;gap:16px">
 <div class="pill" style="height:56px;padding:0 28px;background:{VERM}"><span style="font-size:14px;font-weight:600;color:{CREAM}">开始第 1 个拉伸</span></div>
 <span style="font-size:12px;color:{INK3}">90 秒，做完就结束</span></div>
<div style="position:absolute;left:88px;bottom:16px;width:1264px;display:flex;justify-content:space-between;border-top:1px solid {LINE};padding-top:14px">
 <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">脑力拉伸 · 每天最多一个</span>
 <span style="font-size:11px;color:{INK3}">不做也不扣分</span></div>'''
body15 += f'''<div style="position:absolute;left:88px;top:840px;width:1264px;font-size:11px;color:{INK3}">90 秒这个长度不是拍的：短于 45 秒记不住，长于 2 分钟你会开始想别的事。</div>'''
write("15-library.html", page(1440, 1024, PAPER, body15))

# ---------------------------------------------------------------- 16 通知 F12
NOTES = [("D7 · 20:00", "第 7 天了。今晚只给你看一个东西：你自己的记录。", "看我这几天的记录"),
         ("D13 · 20:00", "明天就是第 14 天。十分钟，做完你会知道到底有没有用。", "明天提醒我"),
         ("周末 · 15:00", "猜你今天下午容易断电？", "记一笔"),
         ("第 3 天没来", "你上次说睡不够。今天只做 3 分钟，也算数。", "做 3 分钟")]
body16 = f'''<div style="position:absolute;left:88px;top:56px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">通知 · 每天最多一条</span></div>
<div style="position:absolute;left:88px;top:132px;width:760px">
 <div class="serif" style="font-size:64px;line-height:1.04;color:{INK}">只在真的有事<br>的时候叫你。</div>
 <div style="margin-top:18px;font-size:14px;line-height:1.9;color:{INK2};width:560px">四条通知，一年里最需要出现的那几次。其余日子我们不说话。</div></div>
<div style="position:absolute;right:88px;top:132px;width:440px">
 <div class="card" style="padding:26px 28px">
  <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">发送规则</div>
  <div style="margin-top:14px;font-size:13px;line-height:2.0;color:{INK2}">
   每天最多 <b style="color:{INK}">1</b> 条<br>
   按你的时区发，不按服务器时间<br>
   22:00–08:00 不发<br>
   连发两次没点开，自动停一周<br>
   随时在「我」里关掉，关掉不影响数据</div></div></div>'''
x = 88
for t, msg, cta in NOTES:
    body16 += f'''<div class="card" style="position:absolute;left:{x}px;top:388px;width:286px;padding:20px 22px;min-height:196px">
 <div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">{t}</div>
 <div style="margin-top:14px;font-size:13px;line-height:1.75;color:{INK}">{msg}</div>
 <div style="margin-top:16px;display:inline-flex;height:30px;padding:0 12px;border-radius:999px;background:{INK};align-items:center">
  <span style="font-size:11px;color:{CREAM}">{cta}</span></div></div>'''
    x += 306
body16 += f'''<div style="position:absolute;left:88px;bottom:60px;display:flex;align-items:center;gap:14px">
 <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">一条不发也算正常</span>
 <span style="font-size:12px;color:{INK3}">我们宁可少打扰，也不想被你静音。</span></div>'''
body16 += f'''<div style="position:absolute;left:88px;top:640px;width:950px">
 <div class="mono" style="font-size:10px;letter-spacing:.2em;color:{INK3}">这几条我们删掉了</div>
 <div style="display:flex;gap:16px;margin-top:12px">'''
for t, w in [("今天还没练哦～", "催命，把人推远"), ("连续 3 天打卡！", "打卡本身就是目的，会伪造行为"), ("你退步了 6 分", "单次变化在噪声内，等于吓人"), ("限时 5 折", "在数据焦虑上做转化")]:
    body16 += f'''<div style="flex:1;border-radius:14px;border:1px dashed #D8D0C0;padding:16px 18px;background:rgba(255,252,246,.5)">
  <div style="font-size:12px;color:{INK3};text-decoration:line-through">{t}</div>
  <div style="margin-top:8px;font-size:11px;line-height:1.6;color:{INK3}">{w}</div></div>'''
body16 += f'''</div></div>'''
body16 += f'''<div style="position:absolute;left:88px;bottom:60px;display:flex;align-items:center;gap:16px">
 <div class="pill" style="height:52px;padding:0 26px;background:{INK}"><span style="font-size:13px;color:{CREAM}">保留这四条</span></div>
 <div class="pill" style="height:52px;padding:0 22px;border:1px solid {LINE}"><span style="font-size:13px;color:{INK2}">全部关掉</span></div>
 <span style="font-size:12px;color:{INK3}">关掉之后，数据照常记录</span></div>'''
body16 += f'''<div style="position:absolute;left:88px;top:796px;width:1264px;padding:16px 20px;border-radius:14px;background:{RAISE};border:1px solid {LINE};font-size:12px;color:{INK2}">
 四条里只有前两条是「必须发」的；后两条看情况。判断标准不是转化率，是「这条如果不发，用户会不会真的错过什么」。</div>'''
write("16-notify.html", page(1440, 1024, PAPER, body16))
print("ok")
