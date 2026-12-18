# -*- coding: utf-8 -*-
"""C4：在 C2 的视觉语言上做增量——页 1/2 原样保留，新增 6 页把内容做满。"""
import random
import mk_c2 as C

A = C.A
CREAM, CREAM_2, CREAM_3, TEAL = C.CREAM, C.CREAM_2, C.CREAM_3, C.TEAL
SERIF, SANS, MONO = C.SERIF, C.SANS, C.MONO
DUST = C.DUST

ASSETS = f"{A}"
BG1 = C.BG1
BG2 = C.BG2
BG3 = open(f"{ASSETS}/c4-settle.b64").read().strip()      # 窗台水汽
BG4 = open(f"{ASSETS}/c4-trend.b64").read().strip()       # 四盆植物
BG5 = open(f"{ASSETS}/c4-evidence.b64").read().strip()    # 桌上焦散
BG6 = open(f"{ASSETS}/c4-share.b64").read().strip()       # 纸卡与钢笔

EXTRA_CSS = f"""
.page.lit-page .bg{{opacity:1}}
.scr{{position:absolute;inset:0}}
.scr.left{{background:linear-gradient(96deg,rgba(9,8,11,.86) 0%,rgba(9,8,11,.62) 34%,rgba(9,8,11,.12) 62%,transparent 78%)}}
.scr.top{{background:linear-gradient(180deg,rgba(9,8,11,.66),rgba(9,8,11,.10) 30%,transparent 52%)}}
.scr.bot{{background:linear-gradient(0deg,rgba(8,7,10,.90),rgba(8,7,10,.34) 26%,transparent 52%)}}
.row{{display:flex;align-items:baseline;justify-content:space-between}}
.hair{{height:1px;background:linear-gradient(90deg,rgba(255,255,255,.14),rgba(255,255,255,.02));margin:18px 0}}
.card{{position:absolute;border-radius:26px;background:rgba(20,19,23,.46);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.10),0 26px 60px rgba(0,0,0,.36)}}
.dim{{font-family:{MONO};font-size:12px;letter-spacing:2.4px;color:rgba(226,241,238,.72)}}
.val{{font-family:{MONO};font-size:26px;color:{CREAM}}}
.tag{{display:inline-block;font-family:{MONO};font-size:10px;letter-spacing:2px;
  padding:5px 10px;border-radius:999px;border:1px solid rgba(255,255,255,.16);color:rgba(226,241,238,.82)}}
.phone{{position:absolute;width:390px;height:844px;border-radius:44px;overflow:hidden;
  box-shadow:0 40px 90px rgba(0,0,0,.55),inset 0 0 0 1px rgba(255,255,255,.10)}}
"""

# ---------- P3 结算 ----------
def page3():
    dims = [("工作记忆", "63–76", "+3", 0.72, 0.62), ("持续注意", "48–63", "+2", 0.56, 0.48),
            ("加工速度", "44–52", "+1", 0.48, 0.44), ("认知灵活", "39–47", "0", 0.42, 0.42),
            ("情景记忆", "41–53", "+2", 0.46, 0.40)]
    rows = "".join(f"""
        <div style="margin-top:26px">
          <div class="row"><div class="dim">{n}</div><div class="val">{v}</div></div>
          <div style="position:relative;height:4px;margin-top:12px;border-radius:2px;background:rgba(255,255,255,.10)">
            <div style="position:absolute;left:0;top:0;height:4px;border-radius:2px;width:{int(prev*100)}%;
              background:linear-gradient(90deg,rgba(255,255,255,.22),rgba(255,255,255,.36))"></div>
            <div style="position:absolute;left:{int(cur*100)-3}px;top:-4px;width:10px;height:12px;border-radius:3px;
              background:{TEAL};box-shadow:0 0 14px rgba(202,236,229,.55)"></div>
          </div>
          <div class="mono" style="font-size:10.5px;letter-spacing:1.6px;color:rgba(226,241,238,.52);margin-top:7px">上次 {int(prev*100)} · 本次 {d}</div>
        </div>""" for n, v, d, cur, prev in dims)
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG3}">
  <div class="scr left"></div><div class="scr top"></div><div class="scr bot"></div>
  <div class="dust">{DUST}</div>
  <div class="glow" style="left:40px;top:120px;width:620px;height:420px;background:radial-gradient(closest-side,rgba(255,170,122,.14),transparent)"></div>

  <div class="mono" style="position:absolute;left:96px;top:76px;font-size:11px;letter-spacing:3px;color:rgba(226,241,238,.72)">第 12 天 · 20:41 · 3 个模块 · 4 分 12 秒</div>
  <div class="serif" style="position:absolute;left:92px;top:150px;font-size:128px;line-height:.94;letter-spacing:-4px">清了一次</div>
  <div style="position:absolute;left:96px;top:330px;font-size:23px;line-height:1.6;color:{CREAM_2};font-weight:300;width:600px">
    比上次高 0.3。<span style="color:rgba(226,241,238,.62)">还在测量误差里，先记一笔。</span>
  </div>

  <div style="position:absolute;left:96px;top:430px;display:flex;gap:14px">
    <div class="tag">区间 58–72</div><div class="tag">误差 ±0.9</div><div class="tag">样本 n=14</div>
  </div>

  <div style="position:absolute;left:96px;top:520px;width:620px">
    <div class="hair"></div>
    <div class="row" style="margin-top:16px">
      <div style="font-size:15px;color:{CREAM_2};font-weight:300">今天三个模块</div>
      <div class="mono" style="font-size:11.5px;letter-spacing:2px;color:rgba(226,241,238,.62)">全对 78%</div>
    </div>
    {"".join(f'''<div class="row" style="margin-top:18px">
      <div style="font-size:14.5px;color:rgba(242,236,222,.78);font-weight:300">{a}</div>
      <div class="mono" style="font-size:11.5px;letter-spacing:1.4px;color:rgba(226,241,238,.56)">{b}</div>
    </div>''' for a, b in [("01 位置 n-back · 24 试", "进分"), ("02 持续注意 · 60 试", "进分"),
                          ("03 任务切换 · 48 试", "不计分 · 反应时波动")])}
    <div class="hair"></div>
    <div style="display:flex;align-items:center;gap:14px;margin-top:20px">
      <div style="width:6px;height:6px;border-radius:50%;background:#8FB086;box-shadow:0 0 12px #8FB086"></div>
      <div style="font-size:14.5px;color:rgba(226,241,238,.86);font-weight:300">明天把第二个模块缩短到 3 分钟，先保住你要的那件事。</div>
    </div>
  </div>

  <div class="glass" style="left:812px;top:96px;width:532px;height:832px">
    <img class="refr" src="data:image/jpeg;base64,{BG3}" style="left:-812px;top:-96px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc">
      <div class="row"><div class="klabel">五个维度 · 与上次比</div><div class="mono" style="font-size:10.5px;letter-spacing:2px;color:rgba(226,241,238,.52)">80% CI</div></div>
      {rows}
      <div style="margin-top:auto;font-size:13px;color:rgba(242,236,222,.84)">点只代表今天这一次，别把它当成绩单 →</div>
    </div>
  </div>

  <div class="card" style="left:96px;top:846px;width:660px;height:104px;padding:26px 28px">
    <div class="row"><div style="font-size:14.5px;color:{CREAM_2};font-weight:300">一句话记下来</div>
      <div class="mono" style="font-size:11px;letter-spacing:2px;color:rgba(226,241,238,.56)">0 / 140</div></div>
    <div style="margin-top:12px;height:1px;background:rgba(255,255,255,.14)"></div>
  </div>
</section>"""


# ---------- P4 趋势 ----------
def page4():
    import numpy as np
    xs = np.linspace(70, 700, 30)
    base = 0.52 + 0.10 * np.sin(np.linspace(0, 3.1, 30))
    ys = [470 - (b + np.random.RandomState(7).normal(0, .022)) * 260 for b in base]
    pts = " ".join(f"{x:.0f},{y:.0f}" for x, y in zip(xs, ys))
    up = "".join(f"{x:.0f},{y-46:.0f} " for x, y in zip(xs, ys))
    dn = "".join(f"{x:.0f},{y+46:.0f} " for x, y in zip(xs[::-1], ys[::-1]))
    marks = [(70, 512), (250, 470), (430, 442), (700, 404)]
    mk = "".join(f'<circle cx="{x}" cy="{y}" r="5.5" fill="{CREAM}" stroke="rgba(9,8,11,.7)" stroke-width="2"/>' for x, y in marks)
    mk += "".join(f'<circle cx="{x}" cy="{y}" r="12" fill="none" stroke="rgba(202,236,229,.42)" stroke-width="1"/>' for x, y in marks)
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG4}">
  <div class="scr left"></div><div class="scr top"></div>
  <div class="dust">{DUST}</div>
  <div class="glow" style="left:80px;top:200px;width:560px;height:400px;background:radial-gradient(closest-side,rgba(255,172,126,.13),transparent)"></div>

  <div class="mono" style="position:absolute;left:96px;top:76px;font-size:11px;letter-spacing:3px;color:rgba(226,241,238,.72)">状态 · 最近 30 天</div>
  <div class="mono" style="position:absolute;left:92px;top:126px;font-size:150px;line-height:.9;letter-spacing:-6px;color:{CREAM}">68</div>
  <div class="mono" style="position:absolute;left:98px;top:300px;font-size:12px;letter-spacing:2.6px;color:rgba(226,241,238,.66)">80% 区间 58–72 · 误差 ±0.9</div>
  <div style="position:absolute;left:98px;top:344px;font-size:22px;line-height:1.6;color:{CREAM_2};font-weight:300;width:520px">
    比上月高 3 分。<span style="color:rgba(226,241,238,.60)">刚过最小可测变化，算“在变”。</span>
  </div>

  <div style="position:absolute;left:96px;top:470px;width:560px;display:grid;grid-template-columns:1fr 1fr;gap:22px 34px">
    {"".join(f'''<div><div class="dim" style="font-size:11px">{k}</div>
      <div class="mono" style="font-size:23px;color:{CREAM};margin-top:6px">{v}</div></div>''' for k, v in
      [("本周练了", "5 次"), ("平均时长", "4 分 10 秒"), ("复测", "2 次"), ("断签", "0 天")])}
  </div>

  <div style="position:absolute;left:96px;top:640px;width:520px">
    <div class="hair"></div>
    <div style="font-size:15px;line-height:1.75;color:rgba(242,236,222,.82);font-weight:300;margin-top:18px">
      抬升集中在睡眠 ≥7 小时的 6 天。相关性，不等于因果 —— 但值得你先睡够。
    </div>
  </div>

  <div class="glass" style="left:700px;top:96px;width:644px;height:500px">
    <img class="refr" src="data:image/jpeg;base64,{BG4}" style="left:-700px;top:-96px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc" style="padding:40px 40px 34px">
      <div class="row"><div class="klabel">30 天曲线</div><div class="mono" style="font-size:10.5px;letter-spacing:2px;color:rgba(226,241,238,.52)">±80% 带 · 虚线 = 基线</div></div>
      <svg width="564" height="380" style="margin-top:12px">
        <defs><linearGradient id="gb4" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#CAECE5" stop-opacity=".22"/><stop offset="1" stop-color="#CAECE5" stop-opacity="0"/>
        </linearGradient></defs>
        <polygon points="{up}{dn}" fill="url(#gb4)"/>
        <line x1="60" y1="486" x2="716" y2="486" stroke="rgba(255,255,255,.16)" stroke-dasharray="5 7" stroke-width="1"/>
        <polyline points="{pts}" fill="none" stroke="rgba(242,236,222,.92)" stroke-width="1.8" stroke-linejoin="round"/>
        {mk}
        {"".join(f'<text x="{x}" y="520" fill="rgba(226,241,238,.50)" font-family="IBM Plex Mono" font-size="10">{t}</text>' for x, t in [(60,"10-05"),(230,"10-15"),(400,"10-25"),(640,"11-04")])}
      </svg>
    </div>
  </div>

  <div style="position:absolute;left:700px;top:626px;display:flex;gap:18px">
    {"".join(f'''<div class="card" style="position:relative;left:0;top:0;width:202px;height:150px;padding:24px 22px;background:rgba(20,19,23,.40);border-radius:22px">
      <div class="dim" style="font-size:10.5px">{t}</div>
      <div class="mono" style="font-size:20px;color:{CREAM};margin-top:10px">{v}</div>
      <div style="font-size:12.5px;color:rgba(226,241,238,.56);margin-top:10px;font-weight:300">{s}</div>
    </div>''' for t, v, s in [("睡眠", "6.6 h", "偏短 4 天"), ("咖啡", "2 杯/日", "下午后 1 杯"), ("运动", "3 次/周", "多在晚间")])}
  </div>

  <div style="position:absolute;left:700px;top:806px;width:644px;display:flex;align-items:center;gap:14px">
    <div style="width:5px;height:5px;border-radius:50%;background:#8FB086"></div>
    <div style="font-size:14px;color:rgba(226,241,238,.82);font-weight:300">点开任意一天，能看到那天的三个协变量与一句备注。</div>
  </div>
</section>"""


# ---------- P5 证据 ----------
def page5():
    rows = [("有据", "近迁移：练过的任务上变快、变稳", "3 条 RCT · 健康成人", 0.86),
            ("待证", "两周内让你更“聪明”", "样本不足 · 效应量未知", 0.42),
            ("不说", "预防认知衰退、治疗注意力问题", "医疗器械边界", 0.0),
            ("不做", "脑年龄、认知年龄这类单一数字", "无法可靠测量", 0.0)]
    html_rows = "".join(f"""
      <div style="margin-top:30px">
        <div class="row">
          <div style="display:flex;align-items:baseline;gap:18px">
            <div class="mono" style="font-size:10.5px;letter-spacing:2.6px;color:rgba(226,241,238,.56)">{i:02d}</div>
            <div class="serif" style="font-size:30px;letter-spacing:1px;color:{'#8FB086' if lv=='有据' else ('rgba(242,236,222,.92)' if lv=='待证' else 'rgba(226,241,238,.44)')}">{lv}</div>
            <div style="font-size:16.5px;color:rgba(242,236,222,.80);font-weight:300">{t}</div>
          </div>
          <div class="mono" style="font-size:10.5px;letter-spacing:1.6px;color:rgba(226,241,238,.50);white-space:nowrap">{s}</div>
        </div>
        <div style="height:2px;margin-top:16px;background:rgba(255,255,255,.07)">
          <div style="height:2px;width:{int(max(w,0.03)*100)}%;background:linear-gradient(90deg,{'#8FB086' if w>.5 else 'rgba(242,236,222,.42)'},transparent)"></div>
        </div>
      </div>""" for i, (lv, t, s, w) in enumerate(rows, 1))
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG5}">
  <div class="scr left"></div><div class="scr top"></div><div class="scr bot"></div>
  <div class="dust">{DUST}</div>
  <div class="glow" style="left:520px;top:80px;width:700px;height:420px;background:radial-gradient(closest-side,rgba(255,182,132,.16),transparent)"></div>

  <div class="mono" style="position:absolute;left:96px;top:76px;font-size:11px;letter-spacing:3px;color:rgba(226,241,238,.72)">证据 · 我们只写查得到的</div>
  <div class="serif" style="position:absolute;left:92px;top:126px;font-size:96px;line-height:1.02;letter-spacing:-3px;width:760px">我们只卖<br>练得对。</div>
  <div style="position:absolute;left:96px;top:410px;font-size:21px;line-height:1.7;color:{CREAM_2};font-weight:300;width:640px">
    每条主张后面都标了它的证据等级。等级低的那条，我们把它写小、写清楚，而不是删掉。
  </div>

  <div style="position:absolute;left:96px;top:530px;width:900px">{html_rows}</div>

  <div style="position:absolute;left:96px;top:930px;font-size:13.5px;color:rgba(226,241,238,.62);font-weight:300">
    近迁移稳，远迁移有争议 —— 这是我们愿意被检验的地方。
  </div>

  <div class="glass" style="left:1046px;top:150px;width:298px;height:640px">
    <img class="refr" src="data:image/jpeg;base64,{BG5}" style="left:-1046px;top:-150px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc" style="padding:34px 30px 30px">
      <div class="klabel">样本</div>
      <div class="mono" style="font-size:34px;color:{CREAM};margin-top:14px">3 / 12</div>
      <div style="font-size:13px;color:rgba(226,241,238,.60);margin-top:8px;font-weight:300">3 条有据 · 12 条待证</div>
      <div style="margin-top:34px" class="dim">来源</div>
      <div style="font-size:12.5px;line-height:1.9;color:rgba(242,236,222,.72);margin-top:10px;font-weight:300">
        Owen et al. 2010<br>Jaeggi et al. 2008<br>Melby-Lervåg 2013<br>Simons 2016（综述）
      </div>
      <div style="margin-top:auto;font-size:12px;color:rgba(226,241,238,.56)">点开可看摘要与限制 →</div>
    </div>
  </div>
</section>"""


# ---------- P6 AI 抽屉 ----------
def page6():
    chat = [("你", "这周为什么比上周低？", "me"), ("AI 说", "这周你有 3 天睡眠不足 6 小时，其中 2 天正好在训练日。先睡够，比多练两次更值。", "ai"),
            ("你", "那我今天练什么？", "me"),
            ("AI 说", "你今天的注意控制掉得最多。已经把今天的流程缩到 3 分钟，只留那一段。", "ai")]
    bubbles = "".join(f"""
      <div style="margin-top:{'22px' if k=='ai' else '18px'};align-self:{'flex-end' if k=='me' else 'flex-start'};max-width:84%">
        <div class="mono" style="font-size:9.5px;letter-spacing:2px;color:rgba(226,241,238,.46);margin-bottom:7px;text-align:{'right' if k=='me' else 'left'}">{who}</div>
        <div style="font-size:14px;line-height:1.72;font-weight:300;padding:13px 16px;border-radius:16px;
          {'background:rgba(255,180,136,.16);color:rgba(255,246,236,.94)' if k=='me' else 'background:rgba(255,255,255,.07);color:rgba(242,236,222,.86)'}">{t}</div>
      </div>""" for who, t, k in chat)
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG4}">
  <div class="scr left"></div><div class="scr top"></div>
  <div class="dust">{DUST}</div>
  <div style="position:absolute;inset:0;background:rgba(8,7,10,.52)"></div>

  <div class="mono" style="position:absolute;left:96px;top:76px;font-size:11px;letter-spacing:3px;color:rgba(226,241,238,.72)">AI 解读 · 只当解说员</div>
  <div class="serif" style="position:absolute;left:92px;top:128px;font-size:76px;line-height:1.06;letter-spacing:-2px;width:640px">它不替你<br>下结论。</div>
  <div style="position:absolute;left:96px;top:346px;font-size:19px;line-height:1.72;color:{CREAM_2};font-weight:300;width:600px">
    所有数字都由服务端算好，AI 只负责把它讲成人话。它不可以编数字，也不可以做诊断。
  </div>

  <div style="position:absolute;left:96px;top:470px;display:flex;gap:14px">
    <div class="tag">数字只来自事实包</div><div class="tag">不生成诊断</div><div class="tag">Key 只在本机</div>
  </div>

  <div class="glass" style="left:96px;top:560px;width:640px;height:392px">
    <img class="refr" src="data:image/jpeg;base64,{BG4}" style="left:-96px;top:-560px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div>
    <div class="gc" style="padding:32px 34px">
      <div class="row"><div class="klabel">事实包 · 服务端生成</div><div class="mono" style="font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.50)">7 条 · 2026-12-04</div></div>
      <div style="margin-top:22px;display:grid;grid-template-columns:1fr 1fr;gap:16px 24px">
        {"".join(f'''<div><div class="mono" style="font-size:10px;letter-spacing:1.8px;color:rgba(226,241,238,.52)">{k}</div>
          <div class="mono" style="font-size:16px;color:{CREAM};margin-top:5px">{v}</div></div>''' for k, v in
          [("BS", "68 ±0.9"), ("Δ vs 上周", "+3"), ("睡眠 <6h", "3 天"), ("训练日重合", "2 天"),
           ("最低维", "注意控制"), ("复测", "2 次"), ("样本", "n=30")])}
      </div>
    </div>
  </div>

  <div class="glass" style="left:788px;top:56px;width:560px;height:912px">
    <img class="refr" src="data:image/jpeg;base64,{BG4}" style="left:-788px;top:-56px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc" style="padding:34px 32px 26px">
      <div class="row"><div class="serif" style="font-size:22px">解读</div><div class="mono" style="font-size:10.5px;letter-spacing:2px;color:rgba(226,241,238,.56)">CLOSE</div></div>
      <div style="display:flex;gap:9px;margin-top:18px">
        {"".join(f'<div class="tag" style="{"border-color:rgba(202,236,229,.55);color:#CAECE5" if i==0 else ""}">{n}</div>' for i, n in enumerate(["DeepSeek Flash", "DeepSeek Pro", "豆包", "自定义"]))}
      </div>
      <div style="margin-top:16px;display:flex;align-items:center;justify-content:space-between;
        padding:11px 14px;border-radius:12px;background:rgba(255,255,255,.05)">
        <div class="mono" style="font-size:11.5px;letter-spacing:1.2px;color:rgba(226,241,238,.72)">sk-••••••••••••3f2a</div>
        <div class="mono" style="font-size:9.5px;letter-spacing:1.6px;color:#8FB086">已验证</div>
      </div>
      <div style="display:flex;flex-direction:column;margin-top:8px">{bubbles}</div>
      <div style="margin-top:auto;display:flex;flex-direction:column;gap:10px">
        <div style="font-size:11.5px;line-height:1.6;color:rgba(226,241,238,.54);font-weight:300">
          AI 输出仅作解释，不构成建议；关键数字请看「依据」。
        </div>
        <div style="height:46px;border-radius:999px;background:rgba(255,255,255,.06);
          box-shadow:inset 0 0 0 1px rgba(255,255,255,.10);display:flex;align-items:center;padding:0 18px">
          <span style="font-size:13.5px;color:rgba(226,241,238,.46);font-weight:300">问它点什么…</span>
        </div>
      </div>
    </div>
  </div>
</section>"""


# ---------- P7 移动三屏 ----------
def page7():
    def phone(x, title, body):
        return f"""
    <div class="phone" style="left:{x}px;top:92px;background:#0F0E12">
      <img class="bg" style="height:844px;opacity:.5" src="data:image/jpeg;base64,{BG2}">
      <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(9,8,11,.55),rgba(9,8,11,.30) 40%,rgba(9,8,11,.86))"></div>
      <div style="position:absolute;left:26px;top:34px;right:26px">
        <div class="row"><div class="mono" style="font-size:10px;letter-spacing:2.4px;color:rgba(226,241,238,.62)">回神</div>
          <div class="mono" style="font-size:10px;letter-spacing:1.8px;color:rgba(226,241,238,.52)">{title}</div></div>
      </div>
      <div style="position:absolute;left:26px;top:92px;right:26px;bottom:26px">{body}</div>
    </div>"""

    p1 = phone(96, "今天 · 14:10", f"""
      <div class="mono" style="font-size:9.5px;letter-spacing:2.4px;color:rgba(226,241,238,.56)">脑力余额</div>
      <div class="serif" style="font-size:74px;line-height:1;margin-top:8px;letter-spacing:-2px">偏涩</div>
      <div style="font-size:12.5px;color:rgba(242,236,222,.72);margin-top:8px;font-weight:300">比平时低一点，今天练短一点。</div>
      <div style="margin-top:26px;display:flex;flex-direction:column;gap:16px">
        {"".join(f'''<div><div class="row"><div class="mono" style="font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.62)">{n}</div>
          <div class="mono" style="font-size:11px;color:rgba(242,236,222,.82)">{v}</div></div>
          <div style="height:3px;margin-top:8px;border-radius:2px;background:rgba(255,255,255,.10);position:relative">
            <div style="position:absolute;left:0;top:0;height:3px;border-radius:2px;width:{p}%;background:rgba(202,236,229,.72)"></div></div></div>'''
          for n, v, p in [("工作记忆","58–72",66),("持续注意","46–61",52),("加工速度","42–49",44),("认知灵活","39–47",40),("情景记忆","41–53",46)])}
      </div>
      <div style="position:absolute;left:0;right:0;bottom:0">
        <div style="height:52px;border-radius:999px;display:flex;align-items:center;justify-content:center;
          background:linear-gradient(133deg,#FFC79E,#FF925F 74%);color:#20140E;font-weight:600;font-size:14.5px">开始今日训练 · 4 分钟</div>
      </div>""")

    p2 = phone(528, "训练中 · 12 / 24", f"""
      <div style="position:relative;height:2px;background:rgba(255,255,255,.12);border-radius:1px">
        <div style="position:absolute;left:0;top:0;height:2px;width:50%;background:#F2ECDE;border-radius:1px"></div>
      </div>
      <div style="margin-top:14px;display:flex;align-items:center;justify-content:space-between">
        <div class="mono" style="font-size:10px;letter-spacing:2px;color:rgba(226,241,238,.66)">位置 n-back · n=2</div>
        <div class="mono" style="font-size:10px;letter-spacing:2px;color:rgba(226,241,238,.52)">24 试</div>
      </div>
      <div style="position:absolute;left:50%;top:250px;transform:translate(-50%,-50%);width:250px;height:250px">
        <div style="position:absolute;inset:0;border-radius:18px;background:rgba(255,255,255,.05);box-shadow:inset 0 0 0 1px rgba(255,255,255,.10)"></div>
        {"".join(f'<i style="position:absolute;left:{c*76+26}px;top:{r*76+26}px;width:20px;height:20px;border-radius:4px;background:rgba(242,236,222,.14)"></i>' for r in range(3) for c in range(3))}
        <i style="position:absolute;left:112px;top:112px;width:26px;height:26px;border-radius:5px;background:#F2ECDE;box-shadow:0 0 22px rgba(242,236,222,.42)"></i>
      </div>
      <div style="position:absolute;left:0;right:0;top:404px;text-align:center">
        <div style="font-size:12.5px;color:rgba(242,236,222,.78);font-weight:300">它和两格前一样吗？</div>
        <div style="margin-top:22px;display:flex;gap:12px">
          <div style="flex:1;height:50px;border-radius:14px;display:flex;align-items:center;justify-content:center;font-size:14px;
            background:rgba(255,255,255,.07);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)">不同</div>
          <div style="flex:1;height:50px;border-radius:14px;display:flex;align-items:center;justify-content:center;font-size:14px;
            background:rgba(255,255,255,.07);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)">相同</div>
        </div>
      </div>
      <div style="position:absolute;left:0;right:0;bottom:0" class="mono">
        <div style="font-size:9.5px;letter-spacing:1.8px;color:rgba(226,241,238,.52)">最近 5 试 · 平均 404ms</div>
        <div style="margin-top:12px;display:flex;gap:6px">
          {"".join(f'<div style="flex:1;height:3px;border-radius:2px;background:{c}"></div>' for c in
            ["rgba(202,236,229,.72)","rgba(242,236,222,.30)","rgba(202,236,229,.72)","rgba(202,236,229,.72)","rgba(242,236,222,.30)"])}
        </div>
      </div>""")

    p3 = phone(960, "结算 · 第 12 天", f"""
      <div class="mono" style="font-size:9.5px;letter-spacing:2.4px;color:rgba(226,241,238,.56)">今天</div>
      <div class="serif" style="font-size:62px;line-height:1;margin-top:10px;letter-spacing:-2px">清了一次</div>
      <div style="font-size:12.5px;color:rgba(242,236,222,.76);margin-top:10px;font-weight:300">比上次高 0.3，还在误差里。</div>
      <div style="margin-top:22px;display:flex;gap:8px">
        <div class="tag" style="font-size:9px">58–72</div><div class="tag" style="font-size:9px">±0.9</div><div class="tag" style="font-size:9px">n=14</div>
      </div>
      <div style="margin-top:26px;display:flex;flex-direction:column;gap:14px">
        {"".join(f'''<div class="row"><div style="font-size:12.5px;color:rgba(242,236,222,.78);font-weight:300">{a}</div>
          <div class="mono" style="font-size:10px;letter-spacing:1.2px;color:rgba(226,241,238,.56)">{b}</div></div>'''
          for a, b in [("01 位置记忆","进分"),("02 持续注意","进分"),("03 任务切换","不计分")])}
      </div>
      <div style="margin-top:22px;height:1px;background:rgba(255,255,255,.12)"></div>
      <div style="margin-top:18px;display:flex;gap:10px;align-items:flex-start">
        <div style="width:5px;height:5px;border-radius:50%;background:#8FB086;margin-top:7px"></div>
        <div style="font-size:12px;line-height:1.7;color:rgba(226,241,238,.78);font-weight:300">明天把第二个模块缩短到 3 分钟。</div>
      </div>
      <div style="position:absolute;left:0;right:0;bottom:0;display:flex;gap:10px">
        <div style="flex:1;height:48px;border-radius:999px;display:flex;align-items:center;justify-content:center;font-size:13.5px;
          background:rgba(255,255,255,.07);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)">看依据</div>
        <div style="flex:1;height:48px;border-radius:999px;display:flex;align-items:center;justify-content:center;font-size:13.5px;
          background:linear-gradient(133deg,#FFC79E,#FF925F 74%);color:#20140E;font-weight:600">明天再来</div>
      </div>""")

    return f"""
<section class="page" style="background:#0B0A0C">
  <div class="glow" style="left:300px;top:120px;width:900px;height:520px;background:radial-gradient(closest-side,rgba(255,158,112,.13),transparent)"></div>
  <div class="dust">{DUST}</div>
  <div class="mono" style="position:absolute;left:96px;top:34px;font-size:10.5px;letter-spacing:3px;color:rgba(226,241,238,.56)">移动 · 同一套语言，换一种密度</div>
  {p1}{p2}{p3}
  <div class="mono" style="position:absolute;left:96px;top:964px;font-size:10.5px;letter-spacing:2.2px;color:rgba(226,241,238,.42)">390 × 844 · 底部三 tab：今天 / 趋势 / 我的</div>
</section>"""


# ---------- P8 分享卡 + 开灯 ----------
def page8():
    def frame(x, glow, label, cap, scale=1.0):
        return f"""
    <div style="position:absolute;left:{x}px;top:300px;width:236px;height:372px;border-radius:26px;overflow:hidden;
      box-shadow:0 40px 80px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.10)">
      <img src="data:image/jpeg;base64,{BG1}" style="width:236px;height:372px;object-fit:cover;opacity:{0.42+0.29*glow}">
      <div style="position:absolute;inset:0;background:rgba(9,8,11,{0.62-0.30*glow})"></div>
      <div style="position:absolute;left:20px;top:26px">
        <div class="mono" style="font-size:8.5px;letter-spacing:2px;color:rgba(226,241,238,{0.40+0.44*glow})">回神 · 第 12 天</div>
        <div class="serif" style="font-size:26px;margin-top:10px;line-height:1.2;opacity:{0.50+0.50*glow}">今天<br>清一点</div>
        <div class="mono" style="font-size:9px;letter-spacing:1.4px;margin-top:14px;color:rgba(226,241,238,{0.34+0.46*glow})">58–72</div>
      </div>
      <div class="mono" style="position:absolute;left:20px;bottom:18px;font-size:8px;letter-spacing:1.6px;color:rgba(226,241,238,{0.28+0.40*glow})">{label}</div>
    </div>
    <div class="mono" style="position:absolute;left:{x}px;top:700px;width:236px;text-align:center;font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.52)">{cap}</div>"""

    return f"""
<section class="page" style="background:#0B0A0C">
  <div class="glow" style="left:700px;top:100px;width:760px;height:520px;background:radial-gradient(closest-side,rgba(255,164,118,.15),transparent)"></div>
  <div class="dust">{DUST}</div>

  <div class="mono" style="position:absolute;left:96px;top:96px;font-size:11px;letter-spacing:3px;color:rgba(226,241,238,.66)">分享 · 一张卡，不晒分</div>
  <div class="serif" style="position:absolute;left:92px;top:140px;font-size:64px;line-height:1.08;letter-spacing:-2px">晒那一天，<br>不晒分数。</div>
  <div style="position:absolute;left:96px;top:352px;font-size:17px;line-height:1.75;color:{CREAM_2};font-weight:300;width:520px">
    分数会被设备、睡眠、时段污染，跨人不可比。所以卡面只放一句人话，和那天的区间。
  </div>

  <div style="position:absolute;left:96px;top:486px;width:368px;height:452px;border-radius:22px;overflow:hidden;
    box-shadow:0 40px 90px rgba(0,0,0,.55),inset 0 0 0 1px rgba(255,255,255,.10)">
    <img src="data:image/jpeg;base64,{BG6}" style="width:368px;height:452px;object-fit:cover;opacity:.62">
    <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(9,8,11,.35),rgba(9,8,11,.20) 40%,rgba(9,8,11,.88))"></div>
    <div style="position:absolute;left:26px;top:28px">
      <div class="mono" style="font-size:9px;letter-spacing:2.2px;color:rgba(226,241,238,.66)">回神 · 12 月 4 日 · 第 12 天</div>
      <div class="serif" style="font-size:34px;line-height:1.24;margin-top:14px">今天清了一点。<br>因为昨晚睡够了。</div>
    </div>
    <div style="position:absolute;left:26px;right:26px;bottom:26px">
      <div style="display:flex;justify-content:space-between;align-items:baseline">
        <div class="mono" style="font-size:10px;letter-spacing:1.8px;color:rgba(226,241,238,.62)">58–72 · 80% CI</div>
        <div class="mono" style="font-size:9px;letter-spacing:1.4px;color:rgba(226,241,238,.46)">resnap.app</div>
      </div>
      <div style="height:1px;background:rgba(255,255,255,.16);margin-top:12px"></div>
      <div class="mono" style="font-size:8.5px;letter-spacing:1.4px;color:rgba(226,241,238,.40);margin-top:10px">不是医学检测，不构成建议</div>
    </div>
  </div>

  <div class="mono" style="position:absolute;left:512px;top:492px;font-size:10.5px;letter-spacing:2.4px;color:rgba(226,241,238,.56)">开灯 · 620ms</div>
  {frame(512, 0.0, "0ms · 未开灯", "黑纱 0.62")}
  {frame(774, 0.5, "300ms · 光开始走", "黑纱 0.46")}
  {frame(1036, 1.0, "620ms · 开满", "黑纱 0.32")}
  <div style="position:absolute;left:512px;top:754px;width:760px;font-size:13px;line-height:1.8;color:rgba(226,241,238,.62);font-weight:300">
    开灯不是装饰：它是从「今天」进入训练前的一次瞳孔适应，用 620 毫秒把亮度压下来，避免第一帧刺激过亮。
  </div>
</section>"""


def main():
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>回神 Resnap · 风格 C4 · 增量版</title><style>{C.BASE_CSS}{EXTRA_CSS}</style></head><body>
{C.page1()}{C.page2()}{page3()}{page4()}{page5()}{page6()}{page7()}{page8()}
</body></html>"""
    out = "D:/健脑/docs/design/pdf/style-c4.html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("wrote", out, len(html.encode()) // 1024, "KB")


if __name__ == "__main__":
    main()
