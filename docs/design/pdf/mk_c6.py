# -*- coding: utf-8 -*-
"""C6：C5 语言下补齐剩余流程 10 页。规则：文本 ≥15px、每页 ≤18 条、删优先于缩。"""
import mk_c4 as M
import mk_c5 as T
import mk_c2 as C

CREAM, CREAM_2, CREAM_3, TEAL = C.CREAM, C.CREAM_2, C.CREAM_3, C.TEAL
SERIF, SANS, MONO = C.SERIF, C.SANS, C.MONO
DUST = C.DUST
BG1, BG2, BG3, BG4, BG5, BG6 = M.BG1, M.BG2, M.BG3, M.BG4, M.BG5, M.BG6

PAPER = "#F6F2E9"
INK = "#171512"
INK2 = "#4B463C"
LINE = "#D8D1C1"

CSS6 = f"""
.panel{{position:absolute;border-radius:40px;overflow:hidden;
  background:linear-gradient(150deg,rgba(20,19,23,.46),rgba(20,19,23,.24) 55%,rgba(20,19,23,.40));
  backdrop-filter:blur(26px) saturate(1.15);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.22), inset 0 -30px 60px rgba(6,8,10,.22),
    0 40px 90px rgba(0,0,0,.42)}}
.pl{{padding:44px 44px 38px}}
.eyebrow{{font-family:{MONO};font-size:16px;letter-spacing:.10em;color:rgba(242,236,222,.92)}}
.h1{{font-family:{SERIF};font-weight:700;color:{CREAM};line-height:1.02}}
.lead{{font-family:{SANS};font-size:22px;line-height:1.62;color:{CREAM_2}}}
.lbl{{font-family:{SANS};font-size:17px;line-height:1.5;color:{CREAM_2}}}
.num{{font-family:{MONO};font-size:22px;color:{CREAM}}}
.cta{{position:static;display:inline-flex;align-items:center;justify-content:center;height:62px;padding:0 40px;
  border-radius:999px;font-size:18px;font-weight:600;color:#2A1408;
  background:linear-gradient(135deg,#FFC79E,#FF925F);box-shadow:0 18px 40px rgba(255,146,95,.26)}}
.ghostb{{border:1px solid rgba(255,246,236,.26);color:{CREAM_2};background:transparent;box-shadow:none}}
.rowline{{display:flex;justify-content:space-between;align-items:baseline}}
.bar{{height:10px;border-radius:999px;background:rgba(242,236,222,.14);overflow:hidden}}
.bar i{{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,#FFD9B4,#FF9E6D)}}
.pp{{background:{PAPER};color:{INK}}}
.pp .h1{{color:{INK}}}
.pp .lead{{color:{INK2}}}
.pp .lbl{{color:{INK2}}}
.pp .eyebrow{{color:#726D60}}
.pp .num{{color:{INK}}}
.card-l{{position:absolute;border-radius:26px;background:rgba(255,255,255,.62);
  border:1px solid rgba(23,21,18,.10);padding:26px 28px}}
.pill{{display:inline-flex;align-items:center;height:40px;padding:0 20px;border-radius:999px;
  font-size:16px;background:rgba(23,21,18,.06);color:{INK2}}}
.dot7 i{{display:inline-block;width:14px;height:14px;border-radius:50%;margin-right:10px;
  background:rgba(242,236,222,.30)}}
.dot7 i.on{{background:linear-gradient(135deg,#FFC79E,#FF9E6D)}}
.grid9{{display:grid;grid-template-columns:repeat(3,108px);grid-gap:14px}}
.grid9 b{{display:block;width:108px;height:108px;border-radius:10px;background:{INK}}}
.grid9 s{{display:block;width:108px;height:108px;border-radius:10px;
  background:rgba(23,21,18,.07);text-decoration:none}}
.notif{{position:relative;border-radius:24px;padding:20px 24px;background:rgba(255,255,255,.72);
  border:1px solid rgba(23,21,18,.10)}}
.notif b{{font-size:17px;color:{INK}}}
.notif p{{margin-top:6px;font-size:15px;line-height:1.55;color:{INK2}}}
.tbl{{width:100%;border-collapse:collapse}}
.tbl th{{font-family:{MONO};font-size:15px;letter-spacing:.06em;color:#726D60;text-align:left;
  padding:0 0 12px}}
.tbl td{{font-size:16px;color:{INK};padding:13px 0;border-top:1px solid {LINE}}}
.tbl td.n{{font-family:{MONO};font-size:16px}}
"""


def page(bg, body, cls=""):
    b = f'<img class="bg" src="data:image/jpeg;base64,{bg}">' if bg else ""
    return f'<section class="page {cls}">{b}{body}</section>'


# ── 1 基线开场 ────────────────────────────────────────────────
def p1():
    return page(BG1, f"""
<div class="glow" style="left:-120px;top:-140px;width:760px;height:760px;background:rgba(255,168,116,.16)"></div>
<div class="streak" style="left:-60px;top:300px;width:700px;transform:rotate(-6deg)"></div>
<div style="position:absolute;left:96px;top:150px;width:700px">
  <div class="eyebrow">第一次来 · 6 分 20 秒</div>
  <div class="h1" style="margin-top:26px;font-size:96px">先测一次，<br>再谈努力。</div>
  <div class="lead" style="margin-top:30px;width:600px">五段，每段 60 到 90 秒。测的是五件不同的能力，不是一张卷子。</div>
  <div class="lbl" style="margin-top:34px">中途可以停。回来接着从断的地方开始。</div>
  <div style="margin-top:46px;display:flex;align-items:center;gap:18px">
    <div class="cta">开始 · 6 分 20 秒</div>
    <div class="cta ghostb" style="height:62px;background:rgba(16,15,18,.46);border-color:rgba(255,246,236,.30)">先看它怎么算</div>
  </div>
</div>
<div class="panel pl" style="left:846px;top:150px;width:512px;height:600px">
  <div class="eyebrow">五段</div>
  <div style="margin-top:36px">
    {"".join(f'''<div style="margin-bottom:30px">
      <div class="rowline"><div class="lbl" style="color:{CREAM}">{n}</div><div class="num" style="font-size:16px;color:rgba(242,236,222,.66)">{t}</div></div>
      <div class="bar" style="margin-top:12px"><i style="width:{w}%"></i></div></div>'''
      for n, t, w in [("工作记忆", "90 秒", 92), ("注意控制", "90 秒", 78), ("加工速度", "60 秒", 100),
                      ("认知灵活", "80 秒", 66), ("情景记忆", "90 秒", 84)])}
  </div>
  <div class="lbl" style="position:absolute;left:44px;bottom:40px;color:rgba(242,236,222,.62)">每段之间能歇 30 秒。</div>
</div>""")


# ── 2 测评中（测量面：零照片零玻璃）────────────────────────────
def p2():
    return page(None, f"""
<div style="position:absolute;inset:0;background:{PAPER}"></div>
<div style="position:absolute;left:0;top:0;width:1440px;height:3px;background:rgba(23,21,18,.10)">
  <div style="width:576px;height:3px;background:{INK}"></div></div>
<div style="position:absolute;left:88px;top:60px;width:600px;font-size:18px;color:{INK}">第 3 段 · 共 5 段</div>
<div class="mono" style="position:absolute;right:88px;top:60px;font-size:18px;color:{INK2}">还剩 1 分 40 秒</div>
<div style="position:absolute;left:0;top:330px;width:1440px;display:flex;justify-content:center">
  <div class="grid9">
    <s></s><b></b><s></s><s></s><s></s><s></s><s></s><s></s><s></s>
  </div></div>
<div style="position:absolute;left:0;top:742px;width:1440px;text-align:center;font-size:22px;color:{INK}">
  看到亮块，轻触它出现的位置。</div>
<div style="position:absolute;left:88px;bottom:70px;font-size:17px;color:{INK2}">随时可以停，回来接着这一段。</div>
<div style="position:absolute;right:88px;bottom:70px;font-size:17px;color:{INK2}">暂停</div>""")


# ── 3 基线结果 ────────────────────────────────────────────────
def p3():
    rows = [("工作记忆", "58–72", 64), ("注意控制", "46–61", 52), ("加工速度", "61–77", 70),
            ("认知灵活", "44–59", 49), ("情景记忆", "50–66", 58)]
    return page(BG4, f"""
<div class="scr left" style="position:absolute;inset:0;background:linear-gradient(90deg,rgba(9,8,11,.72),rgba(9,8,11,.28) 58%,rgba(9,8,11,.06))"></div>
<div style="position:absolute;left:96px;top:130px;width:620px">
  <div class="eyebrow">你的基线 · 2026-12-04</div>
  <div class="h1" style="margin-top:24px;font-size:92px">五条区间，<br>不是一个分数。</div>
  <div class="lead" style="margin-top:28px;width:540px">区间是 80% 的把握。越窄，说明测得越准。</div>
</div>
<div class="panel pl" style="left:790px;top:120px;width:566px;height:788px">
  <div class="eyebrow">五项</div>
  <div style="margin-top:34px">
    {"".join(f'''<div style="margin-bottom:32px">
      <div class="rowline"><div class="lbl" style="color:{CREAM}">{n}</div><div class="num">{r}</div></div>
      <div class="bar" style="margin-top:12px"><i style="width:{v}%"></i></div></div>''' for n, r, v in rows)}
  </div>
  <div class="lbl" style="position:absolute;left:44px;bottom:42px;width:470px;color:rgba(242,236,222,.66)">
    今天起，每一次练完都会告诉你：动了，还是没动。</div>
</div>
<div style="position:absolute;left:96px;top:800px"><div class="cta">开始今天的 4 分钟</div></div>""")


# ── 4 第 7 天 ────────────────────────────────────────────────
def p4():
    return page(BG4, f"""
<div style="position:absolute;inset:0;background:linear-gradient(90deg,rgba(9,8,11,.80),rgba(9,8,11,.34) 56%,rgba(9,8,11,.10))"></div>
<div style="position:absolute;left:96px;top:150px;width:700px">
  <div class="eyebrow">第 7 天</div>
  <div class="h1" style="margin-top:26px;font-size:112px">先别急着<br>下结论。</div>
  <div style="margin-top:44px;display:flex;gap:56px">
    <div><div class="mono" style="font-size:34px;color:{CREAM}">偏涩</div>
      <div class="lbl" style="margin-top:8px;color:rgba(242,236,222,.62)">今天的状态</div></div>
    <div><div class="mono" style="font-size:34px;color:{CREAM}">±0.9</div>
      <div class="lbl" style="margin-top:8px;color:rgba(242,236,222,.62)">测量误差</div></div>
  </div>
  <div class="dot7" style="margin-top:52px">
    {"".join('<i class="on"></i>' for _ in range(5))}{"".join('<i></i>' for _ in range(2))}
  </div>
</div>
<div class="panel pl" style="left:846px;top:150px;width:512px;height:640px">
  <div class="lbl" style="color:{CREAM};font-size:19px">为什么不是七天</div>
  <div style="margin-top:34px">
    {"".join(f'''<div style="margin-bottom:30px">
      <div class="num" style="font-size:16px;color:rgba(242,236,222,.56)">{i}</div>
      <div class="lbl" style="margin-top:8px;color:{CREAM_2}">{t}</div></div>'''
      for i, t in [("01", "分数本来就有 ±6 的天然晃动。"),
                   ("02", "一周的进步，大多还没超过这个幅度。"),
                   ("03", "睡得少的那两天，比练得多更影响它。")])}
  </div>
</div>""")


# ── 5 第 14 天报告 ────────────────────────────────────────────
def p5():
    cards = [("区间变化", "58–72 → 63–76", "下限抬了 5 分，这是真变化。"),
             ("你的判断", "你说“还是糊”", "和分数一致，说明你感觉得到。"),
             ("一个反例", "第 9 天 · 睡 4.5h", "掉了 6 分，但那不是退步。"),
             ("迁移", "1/3 → 3/3", "真实场景里，你开始用上了。")]
    return page(BG5, f"""
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(9,8,11,.74),rgba(9,8,11,.42) 42%,rgba(9,8,11,.80))"></div>
<div style="position:absolute;left:96px;top:104px;width:900px">
  <div class="eyebrow">第 14 天 · 两周</div>
  <div class="h1" style="margin-top:20px;font-size:88px">两周了。来看这四件事。</div>
</div>
<div style="position:absolute;left:96px;top:330px;width:1248px;display:grid;grid-template-columns:repeat(2,604px);grid-gap:28px">
  {"".join(f'''<div class="panel" style="position:relative;width:604px;height:236px;padding:34px 38px">
    <div class="eyebrow">{k}</div>
    <div class="mono" style="margin-top:14px;font-size:34px;color:{CREAM}">{v}</div>
    <div class="lbl" style="margin-top:14px;color:{CREAM_2}">{d}</div></div>''' for k, v, d in cards)}
</div>
<div class="lbl" style="position:absolute;left:96px;bottom:96px;width:1100px;color:rgba(242,236,222,.78)">
  还没写出结论，是因为两周的结论还不够硬。第 30 天再给一次。</div>""")


# ── 6 脑力拉伸 ───────────────────────────────────────────────
def p6():
    return page(BG3, f"""
<div style="position:absolute;inset:0;background:linear-gradient(90deg,rgba(9,8,11,.78),rgba(9,8,11,.30) 54%,rgba(9,8,11,.08))"></div>
<div style="position:absolute;left:96px;top:140px;width:660px">
  <div class="eyebrow">脑力拉伸 · 90 秒</div>
  <div class="h1" style="margin-top:24px;font-size:92px">把眼睛<br>从屏幕上拿开。</div>
  <div class="lead" style="margin-top:30px;width:560px">不是冥想。是三条能立刻做完的小动作。</div>
  <div style="margin-top:44px;display:flex;gap:18px">
    <div class="pill" style="background:rgba(242,236,222,.16);color:{CREAM}">20 秒</div>
    <div class="pill" style="background:rgba(242,236,222,.16);color:{CREAM}">40 秒</div>
    <div class="pill" style="background:rgba(242,236,222,.16);color:{CREAM}">30 秒</div>
  </div>
</div>
<div class="panel pl" style="left:828px;top:140px;width:530px;height:744px">
  <div class="eyebrow">现在做</div>
  <div class="h1" style="margin-top:26px;font-size:64px">00:34</div>
  <div class="lbl" style="margin-top:12px;color:{CREAM_2}">单侧呼吸 · 还剩 26 秒</div>
  <div style="margin-top:46px">
    {"".join(f'''<div style="margin-bottom:32px">
      <div class="rowline"><div class="lbl" style="color:{CREAM}">{n}</div><div class="num" style="font-size:16px;color:rgba(242,236,222,.56)">{t}</div></div>
      <div class="lbl" style="margin-top:10px;color:rgba(242,236,222,.66)">{d}</div></div>'''
      for n, t, d in [("看远处", "20 秒", "找一个 6 米外的点，别眨眼。"),
                      ("单侧呼吸", "40 秒", "按住右鼻，只用左鼻吸。"),
                      ("闭眼回想", "30 秒", "想起今天第一件事的开头。")])}
  </div>
</div>""")


# ── 7 通知 ───────────────────────────────────────────────────
def p7():
    notes = [("08:10", "今天偏涩。", "三件里给你排了两件，四分钟。"),
             ("13:30", "午休。", "要不要来 90 秒，把眼睛拿开。"),
             ("22:40", "今天没练也没关系。", "补一条：昨晚睡了 5.4 小时。"),
             ("周日 20:00", "这周你来了 4 天。", "看看哪两天最清醒。")]
    return page(None, f"""
<div style="position:absolute;inset:0;background:{PAPER}"></div>
<div style="position:absolute;right:-40px;top:-40px;width:520px;height:520px;border-radius:50%;
  background:radial-gradient(circle,rgba(255,168,116,.24),rgba(255,168,116,0) 68%)"></div>
<div style="position:absolute;left:96px;top:120px;width:520px">
  <div class="eyebrow">通知 · 一周四条</div>
  <div class="h1" style="margin-top:22px;font-size:88px">只在你<br>需要的时候来。</div>
  <div class="lead" style="margin-top:28px;width:460px">其余时间不打扰。关掉也不会影响练。</div>
  <div style="margin-top:40px">
    {"".join(f'<div class="pill" style="margin:0 10px 10px 0">{t}</div>' for t in ["早上一条", "午休一条", "夜里不催", "周日一份周报"])}
  </div>
</div>
<div style="position:absolute;left:700px;top:120px;width:644px">
  {"".join(f'''<div class="notif" style="margin-bottom:18px">
    <div class="mono" style="font-size:15px;color:#6B6455">{t}</div>
    <b style="display:block;margin-top:8px">{h}</b><p>{d}</p></div>''' for t, h, d in notes)}
</div>""", cls="pp")


# ── 8 续训 ───────────────────────────────────────────────────
def p8():
    return page(None, f"""
<div style="position:absolute;inset:0;background:{PAPER}"></div>
<div style="position:absolute;left:0;top:0;width:1440px;height:3px;background:rgba(23,21,18,.10)">
  <div style="width:796px;height:3px;background:{INK}"></div></div>
<div style="position:absolute;left:88px;top:56px;font-size:18px;color:{INK}">第 13 / 24 试</div>
<div class="mono" style="position:absolute;right:88px;top:56px;font-size:18px;color:{INK2}">暂停中</div>
<div style="position:absolute;left:0;top:300px;width:1440px;display:flex;justify-content:center">
  <div class="grid9"><s></s><s></s><s></s><s></s><b></b><s></s><s></s><s></s><s></s></div></div>
<div style="position:absolute;left:0;top:740px;width:1440px;text-align:center;font-size:22px;color:{INK2}">
  你停在这里了。接着做，还是这段重新开始？</div>
<div style="position:absolute;left:0;top:0;width:1440px;height:1024px;background:rgba(246,242,233,.72)"></div>
<div class="card-l" style="left:470px;top:352px;width:500px;height:320px;text-align:center">
  <div class="h1" style="font-size:64px;color:{INK}">你停在 13 / 24。</div>
  <div class="lbl" style="margin-top:18px">停顿超过 30 秒会自动暂停，不会丢。</div>
  <div style="margin-top:34px;display:flex;gap:14px;justify-content:center">
    <div class="cta" style="height:56px;font-size:17px">接着做</div>
    <div class="pill" style="height:56px">这段重来</div>
  </div>
</div>
<div class="lbl" style="position:absolute;left:470px;top:712px;width:500px;text-align:center;color:{INK2}">
  十分钟没回来，这段就算没做，不算断签。</div>""", cls="pp")


# ── 9 内容后台 ───────────────────────────────────────────────
def p9():
    rows = [("N-BACK · n=2", "3 个版本", "v14", "在跑"),
            ("SART · 分心块", "3 个版本", "v9", "在跑"),
            ("SDMT · 简易", "6 个版本", "v21", "灰度"),
            ("任务切换 · CSI", "4 个版本", "v11", "在跑"),
            ("PAL · 面孔名字", "6 个版本", "v7", "待审")]
    return page(None, f"""
<div style="position:absolute;inset:0;background:#FFFCF6"></div>
<div style="position:absolute;left:96px;top:96px">
  <div class="eyebrow">内容后台</div>
  <div class="h1" style="margin-top:18px;font-size:64px">上线之前，先过这三道。</div>
</div>
<div style="position:absolute;left:96px;top:300px;width:876px">
  <table class="tbl">
    <tr><th>模块</th><th>平行版本</th><th>当前</th><th>状态</th></tr>
    {"".join(f'<tr><td>{a}</td><td class="n">{b}</td><td class="n">{c}</td><td>{d}</td></tr>' for a, b, c, d in rows)}
  </table>
</div>
<div style="position:absolute;left:1040px;top:300px;width:320px">
  <div class="card-l" style="position:relative;width:320px;height:170px">
    <div class="lbl">灰度</div>
    <div class="num" style="margin-top:12px;font-size:44px;color:{INK}">40%</div>
    <div class="lbl" style="margin-top:8px">按设备桶，不是按人。</div>
  </div>
  <div class="card-l" style="position:relative;width:320px;height:260px;margin-top:24px">
    <div class="lbl">上线三查</div>
    <div class="lbl" style="margin-top:14px">① 序列可复算<br>② 锚题重叠 ≥40 人<br>③ 回滚开关已就位</div>
  </div>
</div>
<div class="lbl" style="position:absolute;left:96px;bottom:90px;color:{INK2}">今天没上线新内容，所以趋势不会突然断。</div>""", cls="pp")


# ── 10 系统态 ───────────────────────────────────────────────
def p10():
    cards = [("还没有记录", "第一次练完，这里就活了。", "去练今天", "#FFFCF6"),
             ("正在加载", "先给骨架，不给转圈。", "", "#FFFFFF"),
             ("出了点问题", "你的数据还在，刷新就行。", "重试", "#FFFFFF"),
             ("当前离线", "已存 2 段，一会儿自己传。", "", "#FFFCF6")]
    return page(None, f"""
<div style="position:absolute;inset:0;background:{PAPER}"></div>
<div style="position:absolute;left:96px;top:104px;width:900px">
  <div class="eyebrow">四种时刻</div>
  <div class="h1" style="margin-top:18px;font-size:72px">没数据的时候，也不慌。</div>
</div>
<div style="position:absolute;left:96px;top:330px;width:1248px;display:grid;grid-template-columns:repeat(2,604px);grid-gap:28px">
  {"".join(f'''<div style="position:relative;width:604px;height:240px;border-radius:26px;background:{bg};
    border:1px solid rgba(23,21,18,.10);padding:34px 38px">
    <div class="lbl" style="font-size:19px;color:{INK}">{t}</div>
    <div class="lbl" style="margin-top:14px;color:#4B463C">{d}</div>
    {f'<div class="pill" style="position:absolute;left:38px;bottom:30px">{a}</div>' if a else ''}
  </div>''' for t, d, a, bg in cards)}
</div>
<div class="lbl" style="position:absolute;left:96px;bottom:96px;color:#4B463C">
  四种状态用同一套版式，只换一句话。不说“哎呀”，不用插图。</div>""", cls="pp")


def main():
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>回神 Resnap · C6 · 剩余流程</title><style>{C.BASE_CSS}{M.EXTRA_CSS}{T.CSS5}{CSS6}</style></head>
<body>{p1()}{p2()}{p3()}{p4()}{p5()}{p6()}{p7()}{p8()}{p9()}{p10()}</body></html>"""
    out = "D:/健脑/docs/design/pdf/style-c6.html"
    open(out, "w", encoding="utf-8").write(html)
    print("wrote", out, len(html.encode()) // 1024, "KB")


if __name__ == "__main__":
    main()
