# -*- coding: utf-8 -*-
"""C5：把「小字」全部去掉——文本下限 15px（移动 14px），每屏 ≤15 条，删优先于缩。"""
import mk_c4 as M
import mk_c2 as C

CREAM, CREAM_2, CREAM_3, TEAL = C.CREAM, C.CREAM_2, C.CREAM_3, C.TEAL
CREAM_A = "rgba(242,236,222,.94)"
SERIF, SANS, MONO = C.SERIF, C.SANS, C.MONO
BG1, BG2, BG3, BG4, BG5, BG6 = M.BG1, M.BG2, M.BG3, M.BG4, M.BG5, M.BG6
DUST = C.DUST

# 只在 C4 基础上补几条 C5 需要的类
CSS5 = f"""
.h1{{font-family:{SERIF};letter-spacing:-4px;line-height:.94}}
.eyebrow{{font-family:{SANS};font-size:16px;letter-spacing:.5px;color:rgba(226,241,238,.78)}}
.lead{{font-size:22px;line-height:1.62;color:{CREAM_2};font-weight:300}}
.lbl{{font-size:15px;color:rgba(226,241,238,.80)}}
.num{{font-family:{MONO};color:{CREAM}}}
.action{{font-size:17px;color:rgba(242,236,222,.94)}}
"""

def meta(x, y, t):
    return f'<div class="eyebrow" style="position:absolute;left:{x}px;top:{y}px">{t}</div>'

# ---------------- P1 落地 ----------------
def p1():
    row = "".join(f"""
      <div style="display:flex;align-items:baseline;justify-content:space-between;margin-top:26px">
        <div class="lbl">{n}</div><div class="num" style="font-size:32px">{v}</div>
      </div>""" for n, v in [("记忆", "58–72"), ("注意", "46–61"), ("速度", "42–49")])
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG1}">
  <div class="dust">{DUST}</div>
  <div class="streak" style="left:-120px;top:250px;width:900px;transform:rotate(-13deg);opacity:.10"></div>
  <div class="glow" style="left:120px;top:250px;width:760px;height:420px;background:radial-gradient(closest-side,rgba(255,168,120,.16),transparent)"></div>

  <div class="serif" style="position:absolute;left:96px;top:66px;font-size:24px">回神</div>

  <div class="ghost h1" style="position:absolute;left:99px;top:286px;font-size:168px;color:rgba(255,246,236,.09)">雾会散。</div>
  <div class="h1" style="position:absolute;left:96px;top:284px;font-size:168px;color:{CREAM}">雾会散。</div>

  <div class="lead" style="position:absolute;left:100px;top:492px;width:620px;font-size:26px">
    不承诺变聪明。<br>只承诺今天比昨天清醒一点。
  </div>

  <div class="cta" style="left:100px;top:668px;width:288px;height:66px;font-size:19px">开始测一次</div>

  <div style="position:absolute;left:100px;top:830px;font-size:17px;color:rgba(242,236,222,.78);letter-spacing:.4px">
    6 分钟 · 免下载 · 说完误差再谈进步
  </div>

  <div class="glass" style="left:848px;top:132px;width:512px;height:640px">
    <img class="refr" src="data:image/jpeg;base64,{BG1}" style="left:-848px;top:-132px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc">
      <div class="serif" style="font-size:64px;line-height:1.1;letter-spacing:-1px">偏涩</div>
      <div style="font-size:19px;color:{CREAM_3};margin-top:12px;font-weight:300">比平时低一点</div>
      {row}
      <div style="margin-top:auto;font-size:17px;color:{CREAM_A}">看细一点</div>
    </div>
  </div>
</section>"""


# ---------------- P2 今天 ----------------
def p2():
    mods = "".join(f"""
      <div style="display:flex;align-items:baseline;justify-content:space-between;margin-top:30px">
        <div style="font-size:24px;color:{CREAM}">{a}</div>
        <div class="num" style="font-size:17px;color:rgba(226,241,238,.72)">{b}</div>
      </div>""" for a, b in [("位置记忆", "4 分钟"), ("持续注意", "5 分钟"), ("任务切换", "3 分钟")])
    dims = "".join(f"""
      <div style="margin-right:34px"><div class="lbl">{n}</div>
        <div class="num" style="font-size:20px;margin-top:6px">{v}</div></div>"""
      for n, v in [("记忆", "58–72"), ("注意", "46–61"), ("速度", "42–49")])
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG2}">
  <div class="dust">{DUST}</div>
  <div class="streak" style="left:-80px;top:420px;width:820px;transform:rotate(-8deg);opacity:.07"></div>

  <div class="serif" style="position:absolute;left:96px;top:66px;font-size:24px">回神</div>
  <div style="position:absolute;right:96px;top:72px;font-size:17px;color:rgba(226,241,238,.72)">第 12 天</div>

  <div class="ghost h1" style="position:absolute;left:99px;top:200px;font-size:132px;color:rgba(255,246,236,.09)">偏涩</div>
  <div class="h1" style="position:absolute;left:96px;top:198px;font-size:132px;letter-spacing:-5px;color:{CREAM}">偏涩</div>

  <div class="lead" style="position:absolute;left:100px;top:398px;width:520px;font-size:26px">比平时低一点，今天练短一点。</div>

  <div class="cta" style="left:100px;top:512px;width:320px;height:66px;font-size:19px">开始今日训练</div>

  <div style="position:absolute;left:100px;top:622px;font-size:17px;color:rgba(242,236,222,.78)">睡眠 5.4h · 咖啡 2 杯 · 就寝 01:37</div>

  <div style="position:absolute;left:100px;top:760px;display:flex">{dims}</div>
  <div style="position:absolute;right:96px;top:768px;font-size:17px;color:{CREAM_A}">看趋势</div>

  <div class="glass" style="left:744px;top:168px;width:600px;height:640px">
    <img class="refr" src="data:image/jpeg;base64,{BG2}" style="left:-744px;top:-168px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc">
      <div style="font-size:17px;color:rgba(226,241,238,.78);letter-spacing:2px">今天三件</div>
      {mods}
      <div style="margin-top:auto;font-size:17px;color:{CREAM_A}">换一批</div>
    </div>
  </div>
</section>"""


# ---------------- P3 结算 ----------------
def p3():
    dims = [("工作记忆", "63–76", .70, .58), ("持续注意", "48–63", .56, .48),
            ("加工速度", "44–52", .48, .44), ("认知灵活", "39–47", .42, .42),
            ("情景记忆", "41–53", .46, .40)]
    rows = "".join(f"""
      <div style="margin-top:30px">
        <div style="display:flex;align-items:baseline;justify-content:space-between">
          <div style="font-size:18px;color:rgba(242,236,222,.90)">{n}</div>
          <div class="num" style="font-size:30px">{v}</div></div>
        <div style="position:relative;height:5px;margin-top:14px;border-radius:3px;background:rgba(255,255,255,.11)">
          <div style="position:absolute;left:0;top:0;height:5px;border-radius:3px;width:{int(prev*100)}%;
            background:linear-gradient(90deg,rgba(255,255,255,.26),rgba(255,255,255,.40))"></div>
          <div style="position:absolute;left:{int(cur*100)-3}px;top:-5px;width:11px;height:15px;border-radius:4px;
            background:{TEAL};box-shadow:0 0 16px rgba(202,236,229,.55)"></div></div>
      </div>""" for n, v, cur, prev in dims)
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG3}">
  <div class="scr left"></div><div class="scr top"></div><div class="scr bot"></div>
  <div class="dust">{DUST}</div>
  <div class="glow" style="left:40px;top:120px;width:620px;height:420px;background:radial-gradient(closest-side,rgba(255,170,122,.14),transparent)"></div>

  {meta(96, 78, "第 12 天 · 3 个模块")}
  <div class="h1" style="position:absolute;left:92px;top:150px;font-size:128px;letter-spacing:-4px;color:{CREAM}">清了一次</div>
  <div class="lead" style="position:absolute;left:96px;top:336px;width:600px;font-size:24px">
    比上次高 0.3。<span style="color:rgba(226,241,238,.66)">还在误差里。</span>
  </div>
  <div style="position:absolute;left:96px;top:430px;font-size:18px;color:rgba(226,241,238,.78);letter-spacing:.4px">
    区间 58–72 · 误差 ±0.9
  </div>

  <div style="position:absolute;left:96px;top:498px;width:600px">
    <div class="hair"></div>
    {"".join(f'''<div style="display:flex;align-items:baseline;justify-content:space-between;margin-top:26px">
      <div style="font-size:19px;color:rgba(242,236,222,.88)">{a}</div>
      <div class="num" style="font-size:18px;color:rgba(226,241,238,.62)">{b}</div></div>'''
      for a, b in [("位置记忆", "进分"), ("持续注意", "进分"), ("任务切换", "不计分")])}
    <div class="hair" style="margin-top:28px"></div>
    <div style="display:flex;align-items:center;gap:16px;margin-top:26px">
      <div style="width:7px;height:7px;border-radius:50%;background:#8FB086;box-shadow:0 0 14px #8FB086"></div>
      <div style="font-size:19px;color:rgba(226,241,238,.90)">明天把第二个模块缩短到 3 分钟。</div>
    </div>
  </div>

  <div class="glass" style="left:812px;top:96px;width:532px;height:832px">
    <img class="refr" src="data:image/jpeg;base64,{BG3}" style="left:-812px;top:-96px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc">
      <div style="font-size:17px;color:rgba(226,241,238,.78);letter-spacing:2px">与上次比</div>
      {rows}
      <div style="margin-top:auto;font-size:17px;color:{CREAM_A}">看依据</div>
    </div>
  </div>
</section>"""


# ---------------- P4 趋势 ----------------
def p4():
    import numpy as np
    xs = np.linspace(70, 700, 30)
    base = 0.52 + 0.10 * np.sin(np.linspace(0, 3.1, 30))
    ys = [470 - (b + np.random.RandomState(7).normal(0, .022)) * 260 for b in base]
    pts = " ".join(f"{x:.0f},{y:.0f}" for x, y in zip(xs, ys))
    up = "".join(f"{x:.0f},{y-46:.0f} " for x, y in zip(xs, ys))
    dn = "".join(f"{x:.0f},{y+46:.0f} " for x, y in zip(xs[::-1], ys[::-1]))
    marks = [(70, 512), (250, 470), (430, 442), (700, 404)]
    mk = "".join(f'<circle cx="{x}" cy="{y}" r="6" fill="{CREAM}" stroke="rgba(9,8,11,.7)" stroke-width="2"/>' for x, y in marks)
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG4}">
  <div class="scr left"></div><div class="scr top"></div>
  <div class="dust">{DUST}</div>
  <div class="glow" style="left:80px;top:200px;width:560px;height:400px;background:radial-gradient(closest-side,rgba(255,172,126,.13),transparent)"></div>

  {meta(96, 78, "最近 30 天")}
  <div class="num" style="position:absolute;left:92px;top:124px;font-size:150px;line-height:.9;letter-spacing:-6px">68</div>
  <div class="lead" style="position:absolute;left:100px;top:330px;width:520px;font-size:24px">
    比上月高 3 分。<span style="color:rgba(226,241,238,.64)">刚过最小可测变化。</span>
  </div>
  <div style="position:absolute;left:100px;top:430px;font-size:18px;color:rgba(226,241,238,.78)">区间 58–72 · 误差 ±0.9</div>

  <div style="position:absolute;left:96px;top:512px;width:560px">
    {"".join(f'''<div style="margin-top:34px"><div class="lbl">{k}</div>
      <div class="num" style="font-size:30px;margin-top:8px">{v}</div></div>''' for k, v in
      [("本周练了", "5 次"), ("平均时长", "4 分 10 秒"), ("复测", "2 次")])}
  </div>

  <div style="position:absolute;left:96px;top:830px;width:520px;font-size:19px;line-height:1.7;color:rgba(242,236,222,.86);font-weight:300">
    抬升集中在睡够的 6 天。相关不等于因果，但值得先睡够。
  </div>

  <div class="glass" style="left:700px;top:96px;width:644px;height:520px">
    <img class="refr" src="data:image/jpeg;base64,{BG4}" style="left:-700px;top:-96px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc" style="padding:40px">
      <div style="font-size:17px;color:rgba(226,241,238,.78);letter-spacing:2px">30 天</div>
      <svg width="564" height="404" style="margin-top:10px">
        <defs><linearGradient id="gb5" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#CAECE5" stop-opacity=".22"/><stop offset="1" stop-color="#CAECE5" stop-opacity="0"/></linearGradient></defs>
        <polygon points="{up}{dn}" fill="url(#gb5)"/>
        <line x1="60" y1="486" x2="716" y2="486" stroke="rgba(255,255,255,.18)" stroke-dasharray="6 8"/>
        <polyline points="{pts}" fill="none" stroke="rgba(242,236,222,.92)" stroke-width="2" stroke-linejoin="round"/>
        {mk}
      </svg>
    </div>
  </div>

  <div style="position:absolute;left:700px;top:660px;display:flex;gap:20px">
    {"".join(f'''<div style="width:200px;height:158px;border-radius:24px;background:rgba(20,19,23,.42);
      box-shadow:inset 0 1px 0 rgba(255,255,255,.10);padding:26px 22px">
      <div class="lbl">{t}</div>
      <div class="num" style="font-size:24px;margin-top:12px">{v}</div></div>''' for t, v in
      [("睡眠", "6.6 h"), ("咖啡", "2 杯/日"), ("运动", "3 次/周")])}
  </div>
</section>"""


# ---------------- P5 证据 ----------------
def p5():
    rows = [("有据", "练过的任务上变快变稳", "#8FB086", .92),
            ("待证", "两周内让你更聪明", "rgba(242,236,222,.92)", .44),
            ("不说", "预防衰退、治疗注意力", "rgba(226,241,238,.50)", .10),
            ("不做", "脑年龄、认知年龄", "rgba(226,241,238,.50)", .10)]
    html_rows = "".join(f"""
      <div style="margin-top:38px">
        <div style="display:flex;align-items:baseline;gap:22px">
          <div style="font-family:{SERIF};font-size:34px;letter-spacing:1px;color:{col};min-width:96px">{lv}</div>
          <div style="font-size:21px;color:rgba(242,236,222,.86);font-weight:300">{t}</div>
        </div>
        <div style="height:2px;margin-top:18px;background:rgba(255,255,255,.08)">
          <div style="height:2px;width:{int(max(p,0.03)*100)}%;background:linear-gradient(90deg,{col},transparent)"></div></div>
      </div>""" for lv, t, col, p in rows)
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG5}">
  <div class="scr left"></div><div class="scr top"></div><div class="scr bot"></div>
  <div class="dust">{DUST}</div>
  <div class="glow" style="left:520px;top:80px;width:700px;height:420px;background:radial-gradient(closest-side,rgba(255,182,132,.16),transparent)"></div>

  {meta(96, 78, "证据")}
  <div class="h1" style="position:absolute;left:92px;top:126px;font-size:96px;line-height:1.02;letter-spacing:-3px;color:{CREAM}">我们只卖<br>练得对。</div>
  <div class="lead" style="position:absolute;left:96px;top:404px;width:720px;font-size:22px">
    每条主张都标了证据等级。等级低的写小，但不删。
  </div>

  <div style="position:absolute;left:96px;top:522px;width:880px">{html_rows}</div>

  <div style="position:absolute;left:96px;top:918px;font-size:18px;color:rgba(226,241,238,.72)">
    近迁移稳，远迁移有争议。
  </div>

  <div class="glass" style="left:1046px;top:150px;width:298px;height:640px">
    <img class="refr" src="data:image/jpeg;base64,{BG5}" style="left:-1046px;top:-150px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc" style="padding:36px 30px 30px">
      <div style="font-size:17px;color:rgba(226,241,238,.78);letter-spacing:2px">样本</div>
      <div class="num" style="font-size:44px;margin-top:16px">3 / 12</div>
      <div style="font-size:17px;color:rgba(226,241,238,.66);margin-top:12px;line-height:1.6">3 条有据<br>12 条待证</div>
      <div style="margin-top:auto;font-size:16px;color:rgba(226,241,238,.62);line-height:1.9">
        Owen 2010<br>Jaeggi 2008<br>Simons 2016
      </div>
    </div>
  </div>
</section>"""


# ---------------- P6 AI ----------------
def p6():
    chat = [("这周为什么比上周低？", "me"),
            ("你有 3 天睡眠不足 6 小时，其中 2 天在训练日。先睡够，比多练一次更值。", "ai"),
            ("那我今天练什么？", "me"),
            ("注意控制掉得最多。今天缩到 3 分钟，只留那一段。", "ai")]
    bubbles = "".join(f"""
      <div style="margin-top:{'26px' if k=='ai' else '22px'};align-self:{'flex-end' if k=='me' else 'flex-start'};max-width:86%">
        <div style="font-size:17px;line-height:1.72;font-weight:400;padding:15px 18px;border-radius:18px;
          {'background:rgba(255,180,136,.20);color:rgba(255,246,236,.96)' if k=='me' else 'background:rgba(255,255,255,.09);color:rgba(242,236,222,.92)'}">{t}</div>
      </div>""" for t, k in chat)
    facts = "".join(f"""
      <div style="margin-top:26px"><div class="lbl">{k}</div>
        <div class="num" style="font-size:22px;margin-top:8px">{v}</div></div>"""
      for k, v in [("状态分", "68 ±0.9"), ("比上周", "+3"), ("最低维", "注意控制")])
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG4}">
  <div class="scr left"></div><div class="scr top"></div>
  <div class="dust">{DUST}</div>
  <div style="position:absolute;inset:0;background:rgba(8,7,10,.52)"></div>

  {meta(96, 78, "AI 解读")}
  <div class="h1" style="position:absolute;left:92px;top:128px;font-size:76px;line-height:1.06;letter-spacing:-2px;color:{CREAM}">它不替你<br>下结论。</div>
  <div class="lead" style="position:absolute;left:96px;top:352px;width:600px;font-size:20px">
    数字都由服务端算好，它只负责讲成人话。
  </div>

  <div class="glass" style="left:96px;top:470px;width:600px;height:482px">
    <img class="refr" src="data:image/jpeg;base64,{BG4}" style="left:-96px;top:-470px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div>
    <div class="gc" style="padding:38px 40px">
      <div style="font-size:17px;color:rgba(226,241,238,.78);letter-spacing:2px">事实包</div>
      {facts}
    </div>
  </div>

  <div class="glass" style="left:788px;top:56px;width:560px;height:912px">
    <img class="refr" src="data:image/jpeg;base64,{BG4}" style="left:-788px;top:-56px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc" style="padding:36px 34px 28px">
      <div style="display:flex;align-items:baseline;justify-content:space-between">
        <div class="serif" style="font-size:26px">解读</div>
        <div style="font-size:16px;color:rgba(226,241,238,.62)">关</div></div>

      <div style="display:flex;gap:10px;margin-top:24px">
        {"".join(f'<div style="font-size:15px;padding:9px 14px;border-radius:999px;border:1px solid {"rgba(202,236,229,.55)" if i==0 else "rgba(255,255,255,.18)"};color:{"#CAECE5" if i==0 else "rgba(226,241,238,.82)"}">{n}</div>' for i, n in enumerate(["DeepSeek", "豆包", "自定义"]))}
      </div>

      <div style="display:flex;flex-direction:column;margin-top:10px">{bubbles}</div>

      <div style="margin-top:auto">
        <div style="font-size:16px;line-height:1.6;color:rgba(226,241,238,.60)">只作解释，不构成建议。</div>
        <div style="margin-top:14px;height:56px;border-radius:999px;background:rgba(255,255,255,.07);
          box-shadow:inset 0 0 0 1px rgba(255,255,255,.12);display:flex;align-items:center;padding:0 22px;
          font-size:18px;color:rgba(226,241,238,.52)">问它点什么</div>
      </div>
    </div>
  </div>
</section>"""


# ---------------- P7 移动 ----------------
def p7():
    def phone(x, head, body):
        return f"""
    <div class="phone" style="left:{x}px;top:92px;background:#0F0E12">
      <img class="bg" style="height:844px;opacity:.5" src="data:image/jpeg;base64,{BG2}">
      <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(9,8,11,.58),rgba(9,8,11,.34) 42%,rgba(9,8,11,.88))"></div>
      <div style="position:absolute;left:28px;top:38px;right:28px;display:flex;align-items:baseline;justify-content:space-between">
        <div class="serif" style="font-size:19px">回神</div>
        <div style="font-size:15px;color:rgba(226,241,238,.70)">{head}</div></div>
      <div style="position:absolute;left:28px;top:104px;right:28px;bottom:30px">{body}</div>
    </div>"""

    a = phone(96, "今天", f"""
      <div class="serif" style="font-size:78px;line-height:1;letter-spacing:-2px">偏涩</div>
      <div style="font-size:16px;color:rgba(242,236,222,.80);margin-top:14px;line-height:1.6">比平时低一点，今天练短一点。</div>
      <div style="margin-top:36px">
        {"".join(f'''<div style="margin-top:26px"><div style="font-size:15px;color:rgba(226,241,238,.76)">{n}</div>
          <div style="height:4px;margin-top:10px;border-radius:2px;background:rgba(255,255,255,.12);position:relative">
            <div style="position:absolute;left:0;top:0;height:4px;border-radius:2px;width:{p}%;background:rgba(202,236,229,.78)"></div></div></div>'''
          for n, p in [("工作记忆", 66), ("持续注意", 52), ("加工速度", 44), ("认知灵活", 40), ("情景记忆", 46)])}
      </div>
      <div style="position:absolute;left:0;right:0;bottom:0;height:60px;border-radius:999px;display:flex;
        align-items:center;justify-content:center;background:linear-gradient(133deg,#FFC79E,#FF925F 74%);
        color:#20140E;font-weight:600;font-size:17px">开始 · 4 分钟</div>""")

    b = phone(528, "第 12 / 24 试", f"""
      <div style="height:3px;background:rgba(255,255,255,.14);border-radius:2px;position:relative">
        <div style="position:absolute;left:0;top:0;height:3px;width:50%;background:#F2ECDE;border-radius:2px"></div></div>
      <div style="margin-top:22px;font-size:16px;color:rgba(226,241,238,.76)">位置 n-back</div>
      <div style="position:absolute;left:50%;top:300px;transform:translate(-50%,-50%);width:270px;height:270px">
        <div style="position:absolute;inset:0;border-radius:20px;background:rgba(255,255,255,.06);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)"></div>
        {"".join(f'<i style="position:absolute;left:{c*82+28}px;top:{r*82+28}px;width:22px;height:22px;border-radius:5px;background:rgba(242,236,222,.16)"></i>' for r in range(3) for c in range(3))}
        <i style="position:absolute;left:122px;top:122px;width:28px;height:28px;border-radius:6px;background:#F2ECDE;box-shadow:0 0 24px rgba(242,236,222,.45)"></i>
      </div>
      <div style="position:absolute;left:0;right:0;top:470px">
        <div style="font-size:19px;color:rgba(242,236,222,.90);text-align:center">它和两格前一样吗？</div>
        <div style="display:flex;gap:14px;margin-top:30px">
          <div style="flex:1;height:62px;border-radius:16px;display:flex;align-items:center;justify-content:center;
            font-size:18px;background:rgba(255,255,255,.08);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)">不同</div>
          <div style="flex:1;height:62px;border-radius:16px;display:flex;align-items:center;justify-content:center;
            font-size:18px;background:rgba(255,255,255,.08);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)">相同</div>
        </div>
      </div>""")

    c = phone(960, "第 12 天", f"""
      <div class="serif" style="font-size:64px;line-height:1;letter-spacing:-2px">清了一次</div>
      <div style="font-size:16px;color:rgba(242,236,222,.80);margin-top:16px;line-height:1.6">比上次高 0.3，还在误差里。</div>
      <div style="margin-top:34px;font-size:15px;color:rgba(226,241,238,.72)">区间 58–72 · ±0.9</div>
      <div style="margin-top:36px">
        {"".join(f'''<div style="display:flex;align-items:baseline;justify-content:space-between;margin-top:24px">
          <div style="font-size:16px;color:rgba(242,236,222,.86)">{n}</div>
          <div style="font-size:15px;color:rgba(226,241,238,.62)">{s}</div></div>'''
          for n, s in [("位置记忆", "进分"), ("持续注意", "进分"), ("任务切换", "不计分")])}
      </div>
      <div style="position:absolute;left:0;right:0;bottom:0;display:flex;gap:12px">
        <div style="flex:1;height:58px;border-radius:999px;display:flex;align-items:center;justify-content:center;
          font-size:16px;background:rgba(255,255,255,.08);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)">看依据</div>
        <div style="flex:1;height:58px;border-radius:999px;display:flex;align-items:center;justify-content:center;
          font-size:16px;background:linear-gradient(133deg,#FFC79E,#FF925F 74%);color:#20140E;font-weight:600">明天再来</div>
      </div>""")

    return f"""
<section class="page" style="background:#0B0A0C">
  <div class="glow" style="left:300px;top:120px;width:900px;height:520px;background:radial-gradient(closest-side,rgba(255,158,112,.13),transparent)"></div>
  <div class="dust">{DUST}</div>
  <div class="eyebrow" style="position:absolute;left:96px;top:40px">移动端</div>
  {a}{b}{c}
</section>"""


# ---------------- P8 分享 ----------------
def p8():
    def frame(x, glow, label):
        return f"""
    <div style="position:absolute;left:{x}px;top:330px;width:240px;height:378px;border-radius:26px;overflow:hidden;
      box-shadow:0 40px 80px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.10)">
      <img src="data:image/jpeg;base64,{BG1}" style="width:240px;height:378px;object-fit:cover;opacity:{0.42+0.29*glow}">
      <div style="position:absolute;inset:0;background:rgba(9,8,11,{0.62-0.30*glow})"></div>
      <div style="position:absolute;left:22px;top:28px">
        <div class="serif" style="font-size:30px;line-height:1.24;opacity:{0.52+0.48*glow}">今天<br>清一点</div>
        <div class="num" style="font-size:17px;margin-top:18px;opacity:{0.36+0.48*glow}">58–72</div>
      </div>
      <div style="position:absolute;left:22px;bottom:20px;font-size:15px;color:rgba(226,241,238,{0.30+0.42*glow})">{label}</div>
    </div>"""

    return f"""
<section class="page" style="background:#0B0A0C">
  <div class="glow" style="left:760px;top:140px;width:720px;height:500px;background:radial-gradient(closest-side,rgba(255,164,118,.15),transparent)"></div>
  <div class="dust">{DUST}</div>

  <div class="eyebrow" style="position:absolute;left:96px;top:78px">分享</div>
  <div class="h1" style="position:absolute;left:92px;top:122px;font-size:64px;line-height:1.08;letter-spacing:-2px;color:{CREAM}">晒那一天，<br>不晒分数。</div>
  <div class="lead" style="position:absolute;left:96px;top:350px;width:520px;font-size:19px">
    分数会被设备和睡眠污染。卡面只放一句人话。
  </div>

  <div style="position:absolute;left:96px;top:492px;width:372px;height:456px;border-radius:24px;overflow:hidden;
    box-shadow:0 40px 90px rgba(0,0,0,.55),inset 0 0 0 1px rgba(255,255,255,.10)">
    <img src="data:image/jpeg;base64,{BG6}" style="width:372px;height:456px;object-fit:cover;opacity:.62">
    <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(9,8,11,.38),rgba(9,8,11,.22) 40%,rgba(9,8,11,.90))"></div>
    <div style="position:absolute;left:28px;right:28px;top:32px">
      <div class="serif" style="font-size:36px;line-height:1.26">今天清了一点。<br>因为昨晚睡够了。</div>
    </div>
    <div style="position:absolute;left:28px;right:28px;bottom:30px">
      <div class="num" style="font-size:19px;color:rgba(242,236,222,.90)">58–72</div>
      <div style="height:1px;background:rgba(255,255,255,.18);margin-top:14px"></div>
      <div style="font-size:15px;color:rgba(226,241,238,.62);margin-top:12px">不是医学检测</div>
    </div>
  </div>

  <div class="eyebrow" style="position:absolute;left:512px;top:486px">开灯 620ms</div>
  {frame(512, 0.0, "0 ms")}
  {frame(786, 0.5, "300 ms")}
  {frame(1060, 1.0, "620 ms")}
  <div style="position:absolute;left:512px;top:790px;width:800px;font-size:19px;line-height:1.7;color:rgba(226,241,238,.80)">
    进训练前先把亮度压下来，620 毫秒，避免第一帧刺激过亮。
  </div>
</section>"""


def main():
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>回神 Resnap · 风格 C5 · 去小字</title><style>{C.BASE_CSS}{M.EXTRA_CSS}{CSS5}</style></head><body>
{p1()}{p2()}{p3()}{p4()}{p5()}{p6()}{p7()}{p8()}
</body></html>"""
    out = "D:/健脑/docs/design/pdf/style-c5.html"
    open(out, "w", encoding="utf-8").write(html)
    print("wrote", out, len(html.encode()) // 1024, "KB")


if __name__ == "__main__":
    main()
