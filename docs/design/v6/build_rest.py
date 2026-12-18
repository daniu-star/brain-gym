# -*- coding: utf-8 -*-
"""把 03/04/05/06/07/09 重做：每屏 25–35 个结构元素，功能一眼可辨；文字仍然少。"""
import base64, os
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))       # docs/design
UI = os.path.join(D, "v6", "art-sd", "ui")
OUT = os.path.join(D, "html-v6")
os.makedirs(OUT, exist_ok=True)

def b64(n):
    return "data:image/jpeg;base64," + base64.b64encode(open(os.path.join(UI, n), "rb").read()).decode()

PAPER, RAISE, NIGHT = "#F6F2E9", "#FFFCF6", "#121114"
INK, INK2, INK3, LINE = "#171512", "#5A554B", "#726D60", "#DFD8C8"
VERM, GLOW, LIME, MOSS = "#B0491D", "#FF8F5A", "#D6F25F", "#3F6550"
CREAM, CREAM2, CREAM3 = "#EFE9DC", "#B5AEA0", "#8C8577"
SANS = '"Noto Sans SC","PingFang SC",sans-serif'
SERIF = '"Noto Serif SC",serif'
MONO = '"IBM Plex Mono",monospace'

CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:__W__px;height:__H__px;overflow:hidden;background:__BG__;font-family:{SANS};
 -webkit-font-smoothing:antialiased;position:relative;color:{INK}}}
.serif{{font-family:{SERIF};font-weight:900;letter-spacing:-.02em}}
.mono{{font-family:{MONO};font-variant-numeric:tabular-nums}}
.card{{background:rgba(255,252,246,.86);border:1px solid rgba(255,255,255,.95);border-radius:18px;
 box-shadow:0 1px 2px rgba(23,21,18,.05),0 18px 40px rgba(23,21,18,.08)}}
.glass{{background:rgba(255,252,246,.52);border:1px solid rgba(255,255,255,.7);border-radius:18px;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.55),0 24px 48px rgba(23,21,18,.10);backdrop-filter:blur(28px) saturate(1.3)}}
.dcard{{background:rgba(255,252,246,.07);border:1px solid rgba(239,233,220,.16);border-radius:18px;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.09),0 24px 48px rgba(0,0,0,.35)}}
.pill{{border-radius:999px;display:inline-flex;align-items:center;gap:6px}}
"""

def page(w, h, bg, body):
    return ('<!doctype html><html><head><meta charset="utf-8"><style>'
            + CSS.replace("__W__", str(w)).replace("__H__", str(h)).replace("__BG__", bg)
            + '</style></head><body>' + body + '</body></html>')

def write(name, html):
    p = os.path.join(OUT, name)
    open(p, "w", encoding="utf-8").write(html)
    print(f"{name:24} {os.path.getsize(p)//1024:5d}KB")

def dots(n=3, cur=1, col=INK):
    return "".join(f'<span style="width:7px;height:7px;border-radius:50%;margin-right:8px;'
                   f'background:{col if i<=cur else "rgba(23,21,18,.16)"}"></span>' for i in range(n))

def dimrow(n, p, prev, col=VERM, wbar=300):
    return f"""<div style="display:flex;align-items:center;gap:14px;padding:11px 0;border-bottom:1px solid {LINE}">
 <span style="width:${wbar}px;font-size:13px;color:{INK2}">{n}</span>
 <div style="position:relative;flex:1;height:6px;background:#E6DFD0;border-radius:3px">
  <div style="position:absolute;left:0;top:0;height:6px;width:{p*100:.0f}%;background:{INK};border-radius:3px"></div>
  <div style="position:absolute;left:{prev*100:.0f}%;top:-4px;width:2px;height:14px;background:{INK3}"></div>
  <div style="position:absolute;left:{p*100:.0f}%;top:-5px;width:16px;height:16px;border-radius:50%;
   background:{col};transform:translateX(-8px)"></div></div>
 <span class="mono" style="width:44px;text-align:right;font-size:12px;color:{INK3}">{int(p*100)}</span></div>"""

# ---------------------------------------------------------------- 03 训练中
grid = "".join(
    f'<div style="position:absolute;left:{(i%3)*104}px;top:{(i//3)*104}px;width:88px;height:88px;'
    f'border-radius:8px;background:{INK if i==4 else "rgba(23,21,18,.04)"};'
    f'{"" if i==4 else "border:1px solid rgba(23,21,18,.10)"}"></div>' for i in range(9))
body03 = f"""<div style="position:absolute;left:0;top:0;width:1440px;height:2px;background:#E6DFD0"></div>
<div style="position:absolute;left:0;top:0;height:2px;width:{1440*2/3:.0f}px;background:{INK}"></div>
<div style="position:absolute;left:88px;top:44px;display:flex;align-items:center;gap:20px">
 <div style="display:flex;align-items:center">{dots(3,1)}</div>
 <span class="mono" style="font-size:12px;letter-spacing:.18em;color:{INK3}">第 2 段 / 共 3 段</span>
 <span class="mono" style="font-size:12px;color:{INK3};margin-left:8px">14 / 24</span></div>
<div style="position:absolute;right:88px;top:36px;display:flex;align-items:center;gap:12px">
 <span class="mono" style="font-size:12px;color:{INK3}">01:42</span>
 <div style="width:34px;height:34px;border-radius:999px;border:1px solid {LINE};display:flex;align-items:center;justify-content:center">
  <svg width="14" height="14" viewBox="0 0 24 24"><path d="M9 6v12M15 6v12" stroke="{INK2}" stroke-width="2" stroke-linecap="round"/></svg></div></div>
<div style="position:absolute;left:720px;top:512px;width:8px;height:8px;border-radius:50%;background:{INK};transform:translate(-4px,-4px)"></div>
<div style="position:absolute;left:568px;top:216px;width:280px;height:280px">{grid}</div>
<div style="position:absolute;left:88px;top:520px;width:400px">
 <div style="font-size:15px;line-height:1.75;color:{INK2}">看到闪过的方块，按它出现的位置。<br>做不准没关系，做太快会失真。</div></div>
<div style="position:absolute;left:88px;bottom:64px;display:flex;align-items:center;gap:14px">
 <span class="mono" style="font-size:10px;letter-spacing:.14em;color:{INK3}">F</span>
 <div style="width:38px;height:38px;border-radius:8px;border:1px solid {LINE};background:{RAISE};display:flex;align-items:center;justify-content:center;font-size:11px;color:{INK3}">左</div>
 <span class="mono" style="font-size:10px;letter-spacing:.14em;color:{INK3}">J</span>
 <div style="width:38px;height:38px;border-radius:8px;border:1px solid {LINE};background:{RAISE};display:flex;align-items:center;justify-content:center;font-size:11px;color:{INK3}">右</div>
 <span style="font-size:12px;color:{INK3};margin-left:10px">触屏直接点</span></div>
<div style="position:absolute;right:88px;bottom:64px;display:flex;align-items:center;gap:24px">
 <div style="text-align:right"><div class="mono" style="font-size:28px;color:{INK}">82%</div>
  <div style="font-size:11px;color:{INK3};letter-spacing:.08em;margin-top:2px">本次目标 80%</div></div>
 <div style="width:150px;height:44px;border-radius:999px;border:1px solid {LINE};display:flex;align-items:center;justify-content:center;font-size:13px;color:{INK2}">退出本次</div></div>"""

strip03 = (
  '<div style="position:absolute;left:88px;right:88px;top:604px;height:96px;border:1px solid ' + LINE + ';'
  'border-radius:14px;background:' + RAISE + ';display:flex;align-items:center;padding:0 24px;gap:14px">'
  '<span class="mono" style="font-size:10px;letter-spacing:.2em;color:' + INK3 + '">最近 5 试</span>'
  + "".join('<span class="pill" style="padding:5px 10px;font-size:11px;background:' + ('rgba(63,101,80,.12)' if ok else 'rgba(176,73,29,.12)') + ';color:' + ('#3F6550' if ok else '#B0491D') + '">' + t + '</span>' for ok,t in [(1,'✓ 412ms'),(0,'✗ 386ms'),(1,'✓ 391ms'),(1,'✓ 428ms'),(1,'✓ 404ms')])
  + '<div style="margin-left:auto;display:flex;align-items:center;gap:16px">'
  '<span style="font-size:11px;color:' + INK3 + '">平均反应 404ms</span>'
  '<span style="width:1px;height:18px;background:' + LINE + '"></span>'
  '<span style="font-size:11px;color:' + INK2 + '">按错不要撤，系统按首次反应计时</span></div></div>'
)
extra03 = (
  '<div style="position:absolute;left:88px;top:300px;width:380px">'
  '<div class="mono" style="font-size:10px;letter-spacing:.22em;color:' + INK3 + '">本次任务</div>'
  '<div style="margin-top:12px;padding:18px 20px;border:1px solid ' + LINE + ';border-radius:14px;background:' + RAISE + '">'
  '<div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid ' + LINE + '">'
  '<span style="font-size:12px;color:' + INK2 + '">范式</span><span style="font-size:13px;color:' + INK + '">空间位置 n-back</span></div>'
  '<div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid ' + LINE + '">'
  '<span style="font-size:12px;color:' + INK2 + '">难度</span><span class="mono" style="font-size:13px;color:' + INK + '">n = 2</span></div>'
  '<div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid ' + LINE + '">'
  '<span style="font-size:12px;color:' + INK2 + '">试次</span><span class="mono" style="font-size:13px;color:' + INK + '">14 / 24</span></div>'
  '<div style="display:flex;justify-content:space-between;padding:9px 0">'
  '<span style="font-size:12px;color:' + INK2 + '">已用</span><span class="mono" style="font-size:13px;color:' + INK + '">01:42</span></div></div></div>'
  '<div style="position:absolute;left:568px;bottom:150px;width:280px;text-align:center">'
  '<div style="font-size:12px;color:' + INK3 + '">目标正确率 80%　·　本次达标线 76%</div>'
  '<div style="margin-top:14px;height:3px;background:#E6DFD0;border-radius:2px;position:relative">'
  '<div style="position:absolute;left:0;top:0;height:3px;width:68%;background:' + INK + ';border-radius:2px"></div>'
  '<div style="position:absolute;left:80%;top:-5px;width:2px;height:13px;background:' + VERM + '"></div>'
  '<div style="position:absolute;left:76%;top:-5px;width:2px;height:13px;background:' + INK3 + ';opacity:.6"></div></div>'
  '<div style="margin-top:10px;font-size:11px;color:' + INK3 + '">做对 68% · 还差 8 个正确</div></div>'
  '<div style="position:absolute;right:88px;top:300px;width:240px;text-align:right">'
  '<div class="mono" style="font-size:10px;letter-spacing:.2em;color:' + INK3 + '">提示</div>'
  '<div style="margin-top:10px;font-size:12px;line-height:1.9;color:' + INK2 + '">按错不要撤，撤不了。<br>系统按首次反应计时。</div></div>'
  '<div style="position:absolute;left:88px;right:88px;bottom:120px;height:1px;background:' + LINE + '"></div>'
)
write("03-training.html", page(1440, 1024, PAPER, body03 + extra03 + strip03))

# ---------------------------------------------------------------- 04 结算
rows04 = "".join(f"""<div style="display:flex;align-items:center;gap:16px;padding:13px 0;border-bottom:1px solid rgba(239,233,220,.14)">
 <span style="font-size:13px;color:{CREAM2};width:150px">{n}</span>
 <span class="mono" style="font-size:12px;color:{CREAM3};width:70px">{t}</span>
 <span class="mono" style="font-size:12px;color:{CREAM3};width:60px">{a}</span>
 <span class="pill" style="padding:3px 10px;font-size:11px;background:rgba(214,242,95,.14);color:{LIME}">进分</span>
 <span style="margin-left:auto;font-size:11px;color:{CREAM3}">{w}</span></div>"""
 for n,t,a,w in [("空间位置 n-back","4′","82%","首次难度 3"),("抗干扰 SART","2′","76%","已连做 5 天"),
                 ("任务切换","3′","71%","今日唯一灵活项")])
body04 = f"""<div style="position:absolute;inset:0;background:url('{b64("ART-14.jpg")}') center/cover no-repeat"></div>
<div style="position:absolute;inset:0;background:radial-gradient(1200px 700px at 22% 18%, rgba(255,143,90,.14), transparent 70%)"></div>
<div style="position:absolute;left:88px;top:72px"><span class="mono" style="font-size:12px;letter-spacing:.32em;color:{CREAM3}">第 12 天 · 周四 14:26</span></div>
<div style="position:absolute;left:88px;top:150px">
 <div class="serif" style="font-size:132px;line-height:.92;color:{CREAM}">清了一次</div>
 <div style="display:flex;align-items:baseline;gap:16px;margin-top:18px">
  <span class="mono" style="font-size:34px;color:{LIME}">+0.3</span>
  <span style="font-size:14px;color:{CREAM2}">±0.9，还在误差里</span></div>
 <div style="margin-top:26px;font-size:14px;line-height:1.8;color:{CREAM2};width:520px">
  三个模块做完了，睡眠只有 6.1 小时。<br>这次不算进步，只是没退。</div></div>
<div style="position:absolute;left:88px;top:470px;width:640px">
 <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px">
  <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{CREAM3}">今天做的</span>
  <span style="font-size:11px;color:{CREAM3}">4′10″ · 3 模块</span></div>{rows04}</div>
<div style="position:absolute;left:88px;top:648px;width:640px">
 <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:9px">
  <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{CREAM3}">记一句</span>
  <span class="mono" style="font-size:10px;color:{CREAM3}">0 / 140</span></div>
 <div style="height:72px;border-radius:14px;border:1px solid rgba(239,233,220,.26);background:rgba(239,233,220,.05);
  padding:16px 20px;display:flex;align-items:flex-start">
  <span style="font-size:14px;color:{CREAM3}">今天为什么是这个分数？一句话就够。</span></div>
 <div style="display:flex;align-items:center;gap:10px;margin-top:11px">
  <span class="pill" style="height:34px;padding:0 14px;border:1px solid rgba(239,233,220,.22)">
   <span style="font-size:11px;color:{CREAM2}">存进周报</span></span>
  <span style="font-size:11px;color:{CREAM3}">攒够 7 条，周末自动合成本周小结</span></div></div>
<div style="position:absolute;left:88px;bottom:64px;display:flex;align-items:center;gap:16px">
 <div class="pill" style="height:62px;padding:0 40px;background:{GLOW};box-shadow:0 14px 34px rgba(0,0,0,.35)">
  <span style="font-size:16px;font-weight:600;color:{NIGHT}">明天接着练</span></div>
 <div class="pill" style="height:62px;padding:0 32px;border:1px solid rgba(239,233,220,.28)">
  <span style="font-size:14px;color:{CREAM2}">看依据</span></div></div>
<div style="position:absolute;right:88px;top:120px;width:520px">
 <div class="dcard" style="padding:26px 28px">
  <div style="display:flex;justify-content:space-between;align-items:baseline">
   <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{CREAM3}">五维 · 与昨天</span>
   <span style="font-size:11px;color:{CREAM3}">点 = 今天　竖线 = 昨天</span></div>
  <div style="margin-top:14px">"""
for n,p,q in [("工作记忆",.76,.72),("注意控制",.61,.58),("加工速度",.67,.64),("认知灵活",.49,.46),("情景记忆",.54,.51)]:
    body04 += f"""<div style="padding:10px 0">
   <div style="display:flex;justify-content:space-between;margin-bottom:7px">
    <span style="font-size:12px;color:{CREAM2}">{n}</span>
    <span class="mono" style="font-size:11px;color:{CREAM3}">{int(p*100)}　{'+' if p>q else ''}{int((p-q)*100)}</span></div>
   <div style="position:relative;height:4px;background:rgba(239,233,220,.14);border-radius:2px">
    <div style="position:absolute;left:0;top:0;height:4px;width:{p*100:.0f}%;background:{CREAM};border-radius:2px;opacity:.55"></div>
    <div style="position:absolute;left:{q*100:.0f}%;top:-5px;width:2px;height:14px;background:{CREAM3};opacity:.8"></div>
    <div style="position:absolute;left:{p*100:.0f}%;top:-5px;width:14px;height:14px;border-radius:50%;background:{LIME};transform:translateX(-7px)"></div></div></div>"""
body04 += f"""</div></div>
 <div class="dcard" style="margin-top:20px;padding:22px 26px;display:flex;gap:18px">
  <div style="flex:1"><div class="mono" style="font-size:10px;letter-spacing:.2em;color:{CREAM3}">累计</div>
   <div style="margin-top:8px;display:flex;align-items:baseline;gap:8px"><span class="mono" style="font-size:38px;color:{CREAM}">7</span>
    <span style="font-size:12px;color:{CREAM2}">次有效训练</span></div></div>
  <div style="width:1px;background:rgba(239,233,220,.14)"></div>
  <div style="flex:1"><div class="mono" style="font-size:10px;letter-spacing:.2em;color:{CREAM3}">连续</div>
   <div style="margin-top:8px;display:flex;align-items:baseline;gap:8px"><span class="mono" style="font-size:38px;color:{CREAM}">3</span>
    <span style="font-size:12px;color:{CREAM2}">天没断</span></div></div></div>
 <div class="pill" style="margin-top:20px;height:52px;padding:0 24px;background:rgba(63,101,80,.20);
  border:1px solid rgba(143,176,134,.28)"><span style="font-size:13px;color:#8FB086">今天最值钱的动作是睡够。</span></div></div>"""
write("04-settlement.html", page(1440, 1024, NIGHT, body04))

# ---------------------------------------------------------------- 05 趋势
xs = [i*(880/29) for i in range(30)]
vals = [58,60,59,63,62,61,64,66,65,63,62,65,67,66,64,63,65,68,67,66,64,66,69,70,68,67,69,72,70,68]
body05 = f"""<div style="position:absolute;left:88px;top:52px;width:1264px;display:flex;justify-content:space-between;align-items:baseline">
 <span class="serif" style="font-size:24px;color:{INK}">趋势</span>
 <div style="display:flex;align-items:center;gap:18px">
  <div style="display:flex;gap:4px;padding:3px;border-radius:999px;background:#EDE7DA">
   <span class="pill" style="height:28px;padding:0 14px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">7 天</span></span>
   <span class="pill" style="height:28px;padding:0 14px;background:{INK}"><span style="font-size:11px;color:{CREAM}">30 天</span></span>
   <span class="pill" style="height:28px;padding:0 14px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">90 天</span></span></div>
  <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">每次都是你</span></div></div>
<div style="position:absolute;left:88px;top:132px;width:340px">
 <div class="mono" style="font-size:10px;letter-spacing:.3em;color:{INK3}">本周</div>
 <div class="mono" style="font-size:150px;line-height:.9;letter-spacing:-.05em;color:{INK}">68</div>
 <div style="display:flex;align-items:baseline;gap:10px;margin-top:8px">
  <span class="mono" style="font-size:13px;color:{VERM}">+3</span><span style="font-size:12px;color:{INK3}">较上周</span></div>
 <div style="margin-top:34px;padding-top:18px;border-top:1px solid {LINE}">
"""
for n,v in [("基线（第 1 天）","62"),("上周","65"),("有效训练","7 次"),("断签","0")]:
    body05 += f"""<div style="display:flex;justify-content:space-between;padding:11px 0;border-bottom:1px solid {LINE}">
  <span style="font-size:12px;color:{INK2}">{n}</span><span class="mono" style="font-size:13px;color:{INK}">{v}</span></div>"""
body05 += f"""</div>
 <div class="pill" style="margin-top:22px;height:48px;padding:0 18px;background:rgba(63,101,80,.10);border:1px solid rgba(63,101,80,.18)">
  <span style="font-size:12px;color:{MOSS}">睡够的那周，明显在抬</span></div></div>
<div class="card" style="position:absolute;left:470px;top:132px;width:882px;height:512px;padding:26px 30px">
 <div style="display:flex;justify-content:space-between;align-items:baseline">
  <span class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3}">脑力状态分 · 含 80% 区间</span>
  <div style="display:flex;align-items:center;gap:18px;font-size:11px;color:{INK3}">
   <span style="display:flex;align-items:center;gap:5px"><span style="width:14px;height:2px;background:{INK}"></span>中位</span>
   <span style="display:flex;align-items:center;gap:5px"><span style="width:10px;height:10px;border-radius:50%;background:{VERM}"></span>复测</span></div></div>
 <svg width="820" height="392" style="display:block;margin-top:18px">"""
sx = lambda i: 20 + xs[i]
sy = lambda v: 340 - (v-52)/(76-52)*300
body05 += f'<defs><linearGradient id="gb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{VERM}" stop-opacity=".18"/><stop offset="1" stop-color="{VERM}" stop-opacity="0"/></linearGradient></defs>'
body05 += f'<rect x="20" y="40" width="800" height="300" fill="none"/>'
body05 += f'<line x1="20" y1="{sy(62):.0f}" x2="820" y2="{sy(62):.0f}" stroke="{INK3}" stroke-width="1" stroke-dasharray="4 8" opacity=".6"/>'
up = " ".join(f"{sx(i):.0f},{sy(v)-16:.0f}" for i,v in enumerate(vals))
dn = " ".join(f"{sx(i):.0f},{sy(v)+16:.0f}" for i,v in enumerate(vals[::-1]))
body05 += f'<polygon points="{up} {dn}" fill="url(#gb)"/>'
body05 += f'<polyline points="{" ".join(f"{sx(i):.0f},{sy(v):.0f}" for i,v in enumerate(vals))}" fill="none" stroke="{INK}" stroke-width="2.4" stroke-linejoin="round"/>'
for i in (4,11,18,25):
    body05 += f'<circle cx="{sx(i):.0f}" cy="{sy(vals[i]):.0f}" r="5" fill="{VERM}"/>'
for i in range(0,30,7):
    body05 += f'<text x="{sx(i):.0f}" y="372" font-family="{MONO}" font-size="10" fill="{INK3}">11.{i+1:02d}</text>'
body05 += f'<text x="{sx(22):.0f}" y="{sy(vals[22])-22:.0f}" font-family="{SANS}" font-size="12" fill="{INK2}">连着一周睡够 7 小时</text></svg></div>'
body05 += f"""<div style="position:absolute;left:470px;top:676px;width:882px;display:flex;gap:20px">"""
for n,v,u,col in [("睡眠","6.1","小时/夜",INK),("咖啡","2","杯/天",INK),("训练","5","天/周",INK),("就寝","00:40","平均",INK)]:
    body05 += f"""<div class="card" style="flex:1;padding:18px 20px">
  <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">{n}</div>
  <div style="display:flex;align-items:baseline;gap:6px;margin-top:6px">
   <span class="mono" style="font-size:26px;color:{col}">{v}</span>
   <span style="font-size:11px;color:{INK3}">{u}</span></div></div>"""
body05 += f"""</div>
<div style="position:absolute;left:88px;top:770px;width:882px;display:flex;align-items:center;gap:14px;
 padding:14px 20px;border-radius:16px;background:{RAISE};border:1px solid {LINE}">
 <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">补今天的实况</span>
 <div style="display:flex;gap:8px">
  <span class="pill" style="height:34px;padding:0 13px;background:{INK}"><span style="font-size:11px;color:{CREAM}">睡 6h</span></span>
  <span class="pill" style="height:34px;padding:0 13px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">7h</span></span>
  <span class="pill" style="height:34px;padding:0 13px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">8h+</span></span></div>
 <div style="width:1px;height:22px;background:{LINE}"></div>
 <div style="display:flex;gap:8px">
  <span class="pill" style="height:34px;padding:0 13px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">无咖啡</span></span>
  <span class="pill" style="height:34px;padding:0 13px;background:{INK}"><span style="font-size:11px;color:{CREAM}">2 杯</span></span></div>
 <div style="width:1px;height:22px;background:{LINE}"></div>
 <div style="display:flex;gap:8px">
  <span class="pill" style="height:34px;padding:0 13px;background:{INK}"><span style="font-size:11px;color:{CREAM}">动了</span></span>
  <span class="pill" style="height:34px;padding:0 13px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">没动</span></span></div>
 <span style="margin-left:auto;font-size:11px;color:{INK3}">3 秒，下次自动带上</span></div>
<div style="position:absolute;left:88px;bottom:56px;width:1264px;display:flex;align-items:center;gap:16px;
 padding:20px 24px;border-radius:18px;background:{RAISE};border:1px solid {LINE}">
 <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">这说明</span>
 <span style="font-size:14px;color:{INK2}">分数抬升集中在睡眠 ≥7h 的那 6 天。把睡眠补上，比多练两次更值。</span>
 <span class="pill" style="margin-left:auto;height:34px;padding:0 16px;background:{INK}">
  <span style="font-size:12px;color:{CREAM}">看依据</span></span></div>"""
write("05-trend.html", page(1440, 1024, PAPER, body05))

# ---------------------------------------------------------------- 06 证据
tiers = [("变聪明","不说","这不成立，也不承诺",CREAM3),("记忆力提升","限定","仅限训练过的这类任务",GLOW),
         ("练两周见效","待证","RCT 未完成，等我们的数据",GLOW),("熬夜后更清醒","有据","睡眠不足人群，近迁移有效",MOSS)]
rows06 = "".join(f"""<div style="display:flex;align-items:center;gap:18px;padding:22px 0;border-bottom:1px solid {LINE}">
 <span style="font-size:17px;font-weight:600;color:{INK};width:210px">{a}</span>
 <span class="pill" style="padding:4px 12px;font-size:11px;background:{('rgba(63,101,80,.12)' if c==MOSS else 'rgba(255,143,90,.14)' if c==GLOW else 'rgba(23,21,18,.06)')};
  color:{c}">{b}</span>
 <span style="font-size:13px;color:{INK2};flex:1">{d}</span>
 <span class="mono" style="font-size:11px;color:{INK3}">↗</span></div>""" for a,b,d,c in tiers)
body06 = f"""<div style="position:absolute;left:88px;top:52px;width:1264px;display:flex;justify-content:space-between;align-items:baseline">
 <span class="serif" style="font-size:24px;color:{INK}">哪些敢说</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">四条 · 逐条有出处</span></div>
<div style="position:absolute;left:88px;top:150px;width:1264px">
 <div class="serif" style="font-size:76px;line-height:1.04;color:{INK};letter-spacing:-.03em">我们只卖<br>练得对。</div></div>
<div style="position:absolute;left:88px;top:330px;width:700px">{rows06}</div>
<div style="position:absolute;left:88px;bottom:56px;width:700px;display:flex;gap:14px">
 <div class="card" style="flex:1;padding:20px">
  <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">不做的事</div>
  <div style="margin-top:8px;font-size:12px;line-height:1.9;color:{INK2}">不测智商 · 不预测疾病 · 不排名</div></div>
 <div class="card" style="flex:1;padding:20px">
  <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">方法</div>
  <div style="margin-top:8px;font-size:12px;line-height:1.9;color:{INK2}">平行版本 + 未训练材料复测</div></div></div>
<div style="position:absolute;right:88px;top:132px;width:520px;height:560px;border-radius:18px;overflow:hidden;
 background:url('{b64("ART-02.jpg")}') center/cover no-repeat">
 <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(18,17,20,.10) 30%,rgba(18,17,20,.72))"></div>
 <div style="position:absolute;left:28px;right:28px;bottom:28px">
  <div class="serif" style="font-size:30px;line-height:1.3;color:{CREAM}">近迁移稳，<br>远迁移有争议。</div>
  <div style="margin-top:10px;font-size:12px;color:{CREAM2}">这是整个行业最常被过度外推的一句。</div></div></div>
<div class="card" style="position:absolute;right:88px;top:726px;width:520px;padding:22px 24px">
 <div style="display:flex;justify-content:space-between;align-items:baseline">
  <span class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">证据等级</span>
  <span style="font-size:11px;color:{INK3}">3 条有据 / 2 条待证 / 1 条不说</span></div>
 <div style="display:flex;align-items:flex-end;gap:10px;margin-top:12px">"""
for h,col in [(46,MOSS),(72,MOSS),(38,GLOW),(26,GLOW),(12,"rgba(23,21,18,.12)")]:
    body06 += f'<div style="width:60px;height:{h}px;border-radius:8px 8px 0 0;background:{col};opacity:.9"></div>'
body06 += f"""<span style="margin-left:auto;font-size:11px;color:{INK3};padding-bottom:4px">强 → 弱</span></div></div>"""
write("06-evidence.html", page(1440, 1024, PAPER, body06))

# ---------------------------------------------------------------- 07 AI 解读
msg = [
    ("你", "为什么这两周分数没怎么动？", False),
    ("AI", "两件事：睡眠 6.1h 的 11 天里，分数平均低 4.2；训练完成率只有 68%。先补睡眠，别加练。", True),
    ("你", "那今天还练吗？", False),
    ("AI", "练，短一点。今天处方已经裁到 4 分钟、2 个模块。", True),
]
bubbles = ""
for who, txt, ai in msg:
    if ai:
        bubbles += f"""<div style="display:flex;gap:10px;margin-bottom:14px">
 <span style="width:26px;height:26px;border-radius:50%;background:{INK};flex:none;display:flex;align-items:center;justify-content:center">
  <span class="mono" style="font-size:10px;color:{LIME}">AI</span></span>
 <div style="background:{RAISE};border:1px solid {LINE};border-radius:14px;padding:12px 14px;max-width:400px">
  <div style="font-size:13px;line-height:1.7;color:{INK}">{txt}</div>
  <div style="display:flex;gap:6px;margin-top:10px">
   <span class="pill" style="padding:3px 9px;font-size:10px;background:rgba(176,73,29,.10);color:{VERM}">依据：睡眠协变量</span>
   <span class="pill" style="padding:3px 9px;font-size:10px;background:rgba(176,73,29,.10);color:{VERM}">依据：完成率</span></div></div></div>"""
    else:
        bubbles += f"""<div style="display:flex;justify-content:flex-end;gap:10px;margin-bottom:14px">
 <div style="background:{INK};border-radius:14px;padding:12px 14px;max-width:360px">
  <div style="font-size:13px;line-height:1.7;color:{CREAM}">{txt}</div></div></div>"""
body07 = f"""<div style="position:absolute;left:0;top:0;width:920px;height:1024px;background:{PAPER};overflow:hidden">
 <div style="position:absolute;left:0;top:0;width:560px;height:1024px;
  background:url('{b64("ART-04.jpg")}') center/cover no-repeat">
  <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(18,17,20,.55) 0%,rgba(18,17,20,.14) 30%,rgba(18,17,20,.35) 70%,rgba(18,17,20,.86) 100%)"></div>
  <div style="position:absolute;left:44px;bottom:64px;width:440px">
   <div class="mono" style="font-size:11px;letter-spacing:.3em;color:{CREAM2}">脑力余额</div>
   <div style="display:flex;align-items:flex-end;gap:16px;margin-top:2px">
    <span class="mono" style="font-size:168px;line-height:.86;letter-spacing:-.06em;color:{CREAM}">68</span>
    <div style="padding-bottom:18px"><div class="serif" style="font-size:26px;color:{CREAM}">偏涩</div>
     <div style="margin-top:6px;font-size:12px;color:{CREAM2}">低 4 分</div></div></div>
   <div style="margin-top:18px;font-size:13px;line-height:1.7;color:{CREAM2};width:380px">睡眠连着第三天不足 6.5 小时。今天练短一点。</div></div></div>
 <div style="position:absolute;left:600px;top:56px;width:280px">
  <div class="serif" style="font-size:26px;color:{INK};line-height:1.3">AI 只解释<br>已有的数字。</div>
  <div style="margin-top:12px;font-size:12px;line-height:1.8;color:{INK2}">不预测效果，不诊断，不做建议之外的判断。</div></div>
 <div style="position:absolute;left:600px;top:200px;width:280px">"""
for n, p, q in [("工作记忆",.72,.70),("注意控制",.58,.60),("加工速度",.64,.63),("认知灵活",.46,.47),("情景记忆",.51,.50)]:
    body07 += f"""<div style="margin-bottom:14px">
  <div style="display:flex;justify-content:space-between;margin-bottom:5px">
   <span style="font-size:11px;color:{INK2}">{n}</span>
   <span class="mono" style="font-size:11px;color:{INK3}">{int(p*100)}</span></div>
  <div style="position:relative;height:3px;background:#E6DFD0;border-radius:2px">
   <div style="position:absolute;left:0;top:0;height:3px;width:{p*100:.0f}%;background:{INK};border-radius:2px"></div>
   <div style="position:absolute;left:{p*100:.0f}%;top:-5px;width:13px;height:13px;border-radius:50%;background:{VERM};transform:translateX(-6.5px)"></div></div></div>"""
body07 += f"""</div>
 <div style="position:absolute;left:600px;bottom:56px;width:280px;font-size:11px;line-height:1.8;color:{INK3}">
  数据由服务端计算，AI 不参与打分。<br>Key 只存在你这台设备上。</div></div>
<div class="glass" style="position:absolute;right:0;top:0;width:520px;height:1024px;border-radius:0;
 background:rgba(255,252,246,.78);border-left:1px solid rgba(255,255,255,.9);backdrop-filter:blur(28px) saturate(1.25)">
 <div style="padding:28px 32px 0">
  <div style="display:flex;justify-content:space-between;align-items:flex-start">
   <div><div class="mono" style="font-size:10px;letter-spacing:.24em;color:{INK3}">AI 解读 · 你的数据</div>
    <div class="serif" style="font-size:28px;color:{INK};margin-top:6px">问它，别问玄学</div></div>
   <div style="width:32px;height:32px;border-radius:999px;border:1px solid {LINE};display:flex;align-items:center;justify-content:center">
    <svg width="12" height="12" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" stroke="{INK2}" stroke-width="1.6"/></svg></div></div>
  <div style="display:flex;gap:8px;margin-top:18px">
   <span class="pill" style="padding:6px 12px;font-size:11px;background:{INK};color:{CREAM}">DeepSeek V4.1 Flash</span>
   <span class="pill" style="padding:6px 12px;font-size:11px;border:1px solid {LINE};color:{INK2}">V4 Pro</span>
   <span class="pill" style="padding:6px 12px;font-size:11px;border:1px solid {LINE};color:{INK2}">豆包</span></div>
  <div style="margin-top:12px;display:flex;align-items:center;gap:10px;padding:10px 14px;border:1px solid {LINE};border-radius:12px;background:{RAISE}">
   <svg width="13" height="13" viewBox="0 0 24 24"><path d="M15 7a4 4 0 1 0 0 10 4 4 0 0 0 0-10zM3 21l5-5" stroke="{INK3}" stroke-width="1.6"/></svg>
   <span class="mono" style="font-size:12px;color:{INK2}">sk-••••••••••••3f2a</span>
   <span class="pill" style="margin-left:auto;padding:3px 9px;font-size:10px;background:rgba(63,101,80,.12);color:{MOSS}">已验证</span></div></div>
 <div style="margin-top:18px;padding:0 32px;height:600px;overflow:hidden">{bubbles}</div>
 <div style="position:absolute;left:32px;right:32px;bottom:88px;display:flex;align-items:center;gap:12px;
  padding:0 16px;height:52px;border-radius:14px;background:{RAISE};border:1px solid {LINE}">
  <span style="font-size:13px;color:{INK3}">问关于你的数据…</span>
  <span class="pill" style="margin-left:auto;width:34px;height:34px;background:{VERM};justify-content:center">
   <svg width="14" height="14" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6" stroke="{RAISE}" stroke-width="2" stroke-linecap="round"/></svg></span></div>
 <div style="position:absolute;left:32px;right:32px;bottom:48px;font-size:11px;line-height:1.6;color:{INK3}">
  AI 只解释已有数字，不预测效果、不诊断。所有结论都可点「看依据」回溯。</div></div>"""
write("07-ai-drawer.html", page(1440, 1024, PAPER, body07))

# ---------------------------------------------------------------- 09 分享卡
body09 = f"""<div style="position:absolute;left:452px;top:190px;width:368px;height:640px;border-radius:18px;overflow:hidden;
 background:url('{b64("ART-15.jpg")}') center/cover no-repeat;box-shadow:0 30px 70px rgba(23,21,18,.28)">
 <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(18,17,20,.62) 0%,rgba(18,17,20,.18) 40%,rgba(18,17,20,.86) 100%)"></div>
 <div style="position:absolute;left:26px;top:24px;display:flex;justify-content:space-between;right:26px;align-items:center">
  <span class="serif" style="font-size:16px;color:{CREAM}">回神</span>
  <span class="mono" style="font-size:9px;letter-spacing:.22em;color:{CREAM2}">DAY 12</span></div>
 <div style="position:absolute;left:26px;top:92px;width:200px">
  <div class="mono" style="font-size:82px;line-height:.86;letter-spacing:-.06em;color:{CREAM}">68</div>
  <div class="serif" style="font-size:22px;color:{CREAM};margin-top:8px">偏涩</div>
  <div style="margin-top:10px;font-size:11px;line-height:1.7;color:{CREAM2}">睡不够的那几天，分数确实低。</div></div>
 <div style="position:absolute;left:26px;right:26px;bottom:96px">"""
for n, p in [("工作记忆",.76),("注意控制",.61),("加工速度",.67)]:
    body09 += f"""<div style="display:flex;align-items:center;gap:8px;margin-bottom:9px">
  <span style="font-size:10px;color:{CREAM2};width:52px">{n}</span>
  <div style="flex:1;height:3px;background:rgba(239,233,220,.20);border-radius:2px">
   <div style="height:3px;width:{p*100:.0f}%;background:{CREAM};border-radius:2px;opacity:.85"></div></div></div>"""
body09 += f"""</div>
 <div style="position:absolute;left:26px;right:26px;bottom:26px;display:flex;justify-content:space-between;align-items:flex-end">
  <span style="font-size:11px;color:{CREAM2}">不承诺变聪明。只承诺今天比昨天清醒一点。</span>
  <div style="width:44px;height:44px;background:rgba(239,233,220,.14);border-radius:6px"></div></div></div>
<div style="position:absolute;left:900px;top:210px;width:380px">
 <div class="mono" style="font-size:10px;letter-spacing:.22em;color:{INK3}">分享卡 · 368 × 640</div>
 <div class="serif" style="font-size:34px;line-height:1.28;color:{INK};margin-top:14px">不晒分，<br>晒那一天。</div>
 <div style="margin-top:20px;font-size:13px;line-height:1.9;color:{INK2}">
  卡上只有日期、状态词和三维；<br>不显示排名、不显示与他人比较；<br>右下角二维码跳你的邀请页。</div>
 <div style="margin-top:26px;display:flex;gap:10px">
  <span class="pill" style="padding:6px 12px;font-size:11px;border:1px solid {LINE};color:{INK2}">竖版 9:16</span>
  <span class="pill" style="padding:6px 12px;font-size:11px;border:1px solid {LINE};color:{INK2}">夜场</span>
  <span class="pill" style="padding:6px 12px;font-size:11px;border:1px solid {LINE};color:{INK2}">无分数榜</span></div></div>
<div style="position:absolute;left:452px;bottom:64px;width:368px;display:flex;justify-content:space-between;font-family:{MONO};font-size:10px;color:{INK3}">
 <span>右下留深 26%</span><span>上 34% 空</span></div>"""
write("09-share-card.html", page(1440, 1024, PAPER, body09))
