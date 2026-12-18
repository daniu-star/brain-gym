# -*- coding: utf-8 -*-
"""回神 Resnap · v9「照片块」版
原则：照片是照片（原生分辨率、不压暗、不糊），文字在暗场画布上。
不再用椭圆晕影压字（那会在照片上留下可见的深色椭圆）。
"""
import base64, io, os
from PIL import Image

ART = r"D:\健脑\docs\design\v6\art-sd"
OUT = r"D:\健脑\docs\design\html-v9"
os.makedirs(OUT, exist_ok=True)

CANVAS = "#0E0D11"
INK = "#F5EFE3"
DIM = "#B7AFA2"
MUTE = "#837C71"
CORAL = "#FF8F5A"
LIME = "#D6F25F"
MOSS = "#8FB086"
LINE = "rgba(245,239,227,.13)"


def photo(name, w, h, bias=(0.5, 0.5), q=86, dark=0.0):
    """裁剪到目标尺寸（不放大），返回 data URI。"""
    im = Image.open(os.path.join(ART, name)).convert("RGB")
    s = max(w / im.width, h / im.height)
    nw, nh = max(w, int(im.width * s)), max(h, int(im.height * s))
    im = im.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * bias[0]); y = int((nh - h) * bias[1])
    im = im.crop((x, y, x + w, y + h))
    if dark:
        from PIL import ImageEnhance
        im = ImageEnhance.Brightness(im).enhance(1 - dark)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box;}}
html,body{{overflow:hidden;position:relative;background:{CANVAS};
  -webkit-font-smoothing:antialiased;text-rendering:geometricPrecision;}}
.serif{{font-family:"Noto Serif SC",serif;font-weight:900;}}
.sans{{font-family:"Noto Sans SC",sans-serif;}}
.mono{{font-family:"IBM Plex Mono",monospace;font-weight:500;font-variant-numeric:tabular-nums;}}
.abs{{position:absolute;}}
.ph{{position:absolute;background-size:cover;background-position:center;}}
.fade-b:after{{content:"";position:absolute;left:0;right:0;bottom:0;height:42%;
  background:linear-gradient(180deg,rgba(14,13,17,0) 0%,rgba(14,13,17,.55) 55%,{CANVAS} 100%);}}
.fade-t:after{{content:"";position:absolute;left:0;right:0;top:0;height:34%;
  background:linear-gradient(0deg,rgba(14,13,17,0) 0%,rgba(14,13,17,.55) 55%,{CANVAS} 100%);}}
.fade-r:after{{content:"";position:absolute;top:0;bottom:0;right:0;width:46%;
  background:linear-gradient(90deg,rgba(14,13,17,0) 0%,rgba(14,13,17,.6) 60%,{CANVAS} 100%);}}
.fade-l:after{{content:"";position:absolute;top:0;bottom:0;left:0;width:46%;
  background:linear-gradient(270deg,rgba(14,13,17,0) 0%,rgba(14,13,17,.6) 60%,{CANVAS} 100%);}}
.glass{{background:rgba(20,18,24,.42);
  -webkit-backdrop-filter:blur(26px) saturate(1.3);backdrop-filter:blur(26px) saturate(1.3);
  box-shadow:inset 0 1px 0 rgba(255,246,236,.26),inset 0 0 0 1px rgba(255,246,236,.09),
             0 24px 60px rgba(0,0,0,.45);}}
.pill{{border-radius:999px;}}
.hair{{position:absolute;height:1px;background:{LINE};}}
"""


def page(w, h, body):
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body style="width:{w}px;height:{h}px">{body}</body></html>"""


def save(name, html):
    p = os.path.join(OUT, name)
    open(p, "w", encoding="utf-8").write(html)
    print(f"  {name:22s} {os.path.getsize(p)//1024:4d}KB")


# ---------------------------------------------------------------- 01 落地
def landing():
    W, H = 1440, 2600
    hero = photo("V6-01.jpg", 1440, 900, (0.5, 0.42))
    band = photo("V6-15.jpg", 1440, 420, (0.5, 0.5))
    body = f"""
<div class="ph" style="left:0;top:0;width:1440px;height:900px;background-image:url('{hero}')"></div>
<div class="ph fade-b" style="left:0;top:0;width:1440px;height:900px;background:none"></div>
<div class="abs" style="left:0;top:0;width:1440px;height:760px;
  background:linear-gradient(105deg,rgba(14,13,17,.78) 0%,rgba(14,13,17,.42) 42%,rgba(14,13,17,0) 74%)"></div>

<div class="abs sans" style="left:88px;top:60px;font-size:22px;font-weight:700;color:{INK};letter-spacing:.14em">回神</div>
<div class="abs mono" style="left:88px;top:96px;font-size:11px;color:{DIM};letter-spacing:.36em">RESNAP</div>
<div class="abs sans" style="left:1010px;top:66px;font-size:15px;color:{DIM}">怎么用</div>
<div class="abs sans" style="left:1112px;top:66px;font-size:15px;color:{DIM}">证据</div>
<div class="abs sans glass pill" style="left:1224px;top:48px;width:128px;height:46px;display:flex;
  align-items:center;justify-content:center;font-size:15px;color:{INK}">开始</div>

<div class="abs serif" style="left:84px;top:330px;font-size:196px;line-height:.94;color:{INK};letter-spacing:-.03em">雾会散。</div>
<div class="abs sans" style="left:90px;top:600px;font-size:27px;line-height:1.55;color:#DCD5C7">每天四分钟，<br>把脑子还给自己。</div>
<div class="abs pill" style="left:88px;top:724px;width:320px;height:78px;background:{CORAL};display:flex;
  align-items:center;justify-content:center;box-shadow:0 20px 50px rgba(255,143,90,.30)">
  <span class="sans" style="font-size:19px;font-weight:700;color:#141216">免费测一次 · 6 分钟</span></div>
<div class="abs mono" style="left:432px;top:752px;font-size:12px;color:#A9A296;letter-spacing:.18em">无需注册</div>

<div class="abs mono" style="left:88px;top:1010px;font-size:12px;color:{MUTE};letter-spacing:.3em">今天 14:10</div>
<div class="abs serif" style="left:84px;top:1050px;font-size:88px;line-height:1.1;color:{INK}">测一次，<br>开处方。</div>
<div class="abs mono" style="left:712px;top:1010px;font-size:372px;line-height:.82;color:{INK};letter-spacing:-.05em">68</div>
<div class="abs sans" style="left:716px;top:1332px;font-size:17px;color:{DIM}">脑力余额 · 0–100</div>
<div class="abs sans glass" style="left:1078px;top:1010px;width:274px;height:300px;border-radius:24px;padding:30px 26px">
  <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.3em">WORKING MEMORY</div>
  <div class="mono" style="font-size:88px;line-height:1;color:{INK};margin-top:12px">72</div>
  <div class="sans" style="font-size:14px;color:{LIME};margin-top:8px">+4 本周</div>
  <div style="height:1px;background:{LINE};margin:22px 0 18px"></div>
  <div class="sans" style="font-size:13px;color:{DIM};line-height:1.9">睡得够<br>练得稳</div>
</div>

<div class="abs" style="left:88px;top:1470px;width:1264px;height:1px;background:{LINE}"></div>
<div class="abs serif" style="left:84px;top:1560px;font-size:52px;line-height:1.35;color:{INK}">不是让你变聪明。<br>是让你今天清醒一点。</div>
<div class="abs sans" style="left:820px;top:1580px;font-size:16px;line-height:2.1;color:{DIM}">不排名<br>不催打卡<br>不卖记忆课</div>

<div class="ph" style="left:0;top:1830px;width:1440px;height:420px;background-image:url('{band}')"></div>
<div class="abs" style="left:0;top:1830px;width:1440px;height:420px;
  background:linear-gradient(90deg,rgba(14,13,17,.86) 0%,rgba(14,13,17,.30) 46%,rgba(14,13,17,0) 72%)"></div>
<div class="abs mono" style="left:88px;top:1916px;font-size:11px;color:{MUTE};letter-spacing:.34em">EVIDENCE</div>
<div class="abs serif" style="left:84px;top:1956px;font-size:46px;color:{INK}">哪些敢说，哪些不说。</div>
<div class="abs sans" style="left:92px;top:2060px;font-size:16px;color:{DIM}">每条结论都标来源与置信度 · 点开看原始研究</div>

<div class="abs" style="left:88px;top:2310px;width:1264px;height:1px;background:{LINE}"></div>
<div class="abs mono" style="left:88px;top:2360px;font-size:64px;color:{INK}">¥0</div>
<div class="abs sans" style="left:88px;top:2448px;font-size:14px;color:{MUTE}">先测，再决定</div>
<div class="abs mono" style="left:700px;top:2360px;font-size:64px;color:{INK}">¥18</div>
<div class="abs sans" style="left:700px;top:2448px;font-size:14px;color:{MUTE}">每月 · 或 ¥128 年</div>
<div class="abs pill" style="left:1080px;top:2352px;width:272px;height:70px;background:{INK};display:flex;
  align-items:center;justify-content:center"><span class="sans" style="font-size:17px;font-weight:700;color:#141216">现在开始</span></div>
"""
    save("01-landing.html", page(W, H, body))


# ---------------------------------------------------------------- 02 今天
def today():
    W, H = 1440, 1024
    ph = photo("V6-11.jpg", 620, 1024, (0.45, 0.5))
    body = f"""
<div class="ph fade-r" style="left:0;top:0;width:620px;height:1024px;background-image:url('{ph}')"></div>
<div class="abs" style="left:0;top:0;width:620px;height:1024px;
  background:linear-gradient(180deg,rgba(14,13,17,.46) 0%,rgba(14,13,17,0) 30%,rgba(14,13,17,0) 62%,rgba(14,13,17,.72) 100%)"></div>

<div class="abs sans" style="left:64px;top:56px;font-size:21px;font-weight:700;color:{INK};letter-spacing:.13em">回神</div>
<div class="abs mono" style="left:64px;top:90px;font-size:11px;color:{DIM};letter-spacing:.34em">RESNAP</div>

<div class="abs mono" style="left:60px;top:626px;font-size:300px;line-height:.84;color:{INK};letter-spacing:-.05em">68</div>
<div class="abs sans" style="left:66px;top:888px;font-size:17px;color:#D9D2C4">脑力余额 · 今天偏低</div>

<div class="abs mono" style="left:700px;top:56px;font-size:11px;color:{MUTE};letter-spacing:.3em">THU 14:10</div>
<div class="abs serif" style="left:696px;top:88px;font-size:96px;line-height:1;color:{INK}">偏涩</div>
<div class="abs sans" style="left:700px;top:206px;font-size:17px;color:{DIM}">比平时低 4 分 · 今天练短一点</div>

<div class="abs glass" style="left:700px;top:268px;width:664px;height:118px;border-radius:22px;
  display:flex;align-items:center;padding:0 34px">
  <div style="flex:1">
    <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.28em">TODAY</div>
    <div class="sans" style="font-size:20px;color:{INK};margin-top:8px">4 分钟 · 3 个模块</div>
  </div>
  <div class="pill" style="width:200px;height:58px;background:{CORAL};display:flex;align-items:center;justify-content:center">
    <span class="sans" style="font-size:16px;font-weight:700;color:#141216">开始训练</span></div>
</div>

<div class="abs glass" style="left:700px;top:410px;width:324px;height:230px;border-radius:22px;padding:28px 26px">
  <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.26em">7 天</div>
  <svg width="272" height="120" style="margin-top:14px" viewBox="0 0 272 120">
    <path d="M4 96 L48 78 L92 84 L136 56 L180 62 L224 34 L266 40" fill="none" stroke="{INK}" stroke-width="2.2" stroke-linecap="round"/>
    <circle cx="266" cy="40" r="4.5" fill="{LIME}"/>
    <path d="M4 96 L48 78 L92 84 L136 56 L180 62 L224 34 L266 40 L266 118 L4 118 Z" fill="rgba(245,239,227,.06)"/>
  </svg>
  <div class="sans" style="font-size:13px;color:{DIM};margin-top:10px">整体在抬，今天回落</div>
</div>

<div class="glass" style="position:absolute;left:1052px;top:410px;width:312px;height:230px;border-radius:22px;padding:28px 26px">
  <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.26em">五维</div>
  <div class="sans" style="font-size:13px;color:{DIM};line-height:2.5;margin-top:8px">工作记忆<br>注意控制<br>加工速度</div>
  <div class="mono" style="position:absolute;right:26px;top:66px;font-size:13px;color:{INK};line-height:2.5;text-align:right">72<br>58<br>64</div>
</div>

<div class="abs glass" style="left:700px;top:668px;width:664px;height:290px;border-radius:22px;padding:30px 34px">
  <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.28em">今天练什么</div>
  <div class="sans" style="font-size:17px;color:{INK};margin-top:16px;line-height:2.3">空间 n-back · 6 分钟<br>抗干扰注意 · 4 分钟<br>切换任务 · 3 分钟</div>
  <div class="abs" style="right:34px;top:104px;text-align:right">
    <div class="mono" style="font-size:44px;color:{LIME};line-height:1">82</div>
    <div class="sans" style="font-size:12px;color:{MUTE};margin-top:6px">预测正确率</div>
  </div>
</div>
"""
    save("02-today.html", page(W, H, body))


# ---------------------------------------------------------------- 03 结算
def settle():
    W, H = 1440, 1024
    ph = photo("V6-16.jpg", 620, 1024, (0.55, 0.5))
    body = f"""
<div class="ph fade-l" style="left:820px;top:0;width:620px;height:1024px;background-image:url('{ph}')"></div>
<div class="abs" style="left:820px;top:0;width:620px;height:1024px;
  background:linear-gradient(180deg,rgba(14,13,17,.5) 0%,rgba(14,13,17,0) 34%,rgba(14,13,17,.78) 100%)"></div>

<div class="abs mono" style="left:88px;top:96px;font-size:11px;color:{MUTE};letter-spacing:.32em">第 12 天 · 20:41</div>
<div class="abs serif" style="left:84px;top:140px;font-size:132px;line-height:1;color:{INK}">清了一次</div>
<div class="abs" style="left:88px;top:300px;width:520px;height:72px">
  <span class="mono" style="font-size:36px;color:{LIME}">+0.3</span>
  <span class="sans" style="font-size:19px;color:{DIM};margin-left:18px">还在误差范围内</span>
</div>
<div class="abs sans" style="left:90px;top:392px;font-size:16px;color:{MUTE}">80% 区间 ±0.9 · 需要连续 3 次同向才算数</div>

<div class="abs" style="left:88px;top:470px;width:660px;height:1px;background:{LINE}"></div>
<div class="mono" style="position:absolute;left:88px;top:510px;font-size:11px;color:{MUTE};letter-spacing:.28em">本次 vs 上次</div>
"""
    rows = [("工作记忆", "72", "+4"), ("注意控制", "58", "−2"), ("加工速度", "64", "0"), ("认知灵活", "49", "+1"), ("情景记忆", "54", "+3")]
    y = 560
    for name, v, dd in rows:
        col = LIME if dd.startswith("+") else ("#E4736B" if dd.startswith("−") else MUTE)
        body += f"""
<div class="abs sans" style="left:88px;top:{y}px;font-size:16px;color:{DIM}">{name}</div>
<div class="abs mono" style="left:520px;top:{y-4}px;font-size:22px;color:{INK}">{v}</div>
<div class="abs mono" style="left:610px;top:{y-2}px;font-size:16px;color:{col}">{dd}</div>
"""
        y += 62
    body += f"""
<div class="abs" style="left:88px;top:900px;width:660px;height:1px;background:{LINE}"></div>
<div class="abs glass" style="left:88px;top:838px;width:196px;height:56px;border-radius:999px;
  display:flex;align-items:center;justify-content:center"><span class="sans" style="font-size:15px;color:{INK}">看依据</span></div>
<div class="abs sans" style="left:312px;top:858px;font-size:14px;color:{MUTE}">3 个模块 · 4 分 10 秒 · 无中断</div>
"""
    save("03-settlement.html", page(W, H, body))


# ---------------------------------------------------------------- 04 趋势
def trend():
    W, H = 1440, 1024
    ph = photo("V6-09.jpg", 1440, 380, (0.5, 0.62))
    body = f"""
<div class="ph fade-b" style="left:0;top:0;width:1440px;height:380px;background-image:url('{ph}')"></div>
<div class="abs" style="left:0;top:0;width:1440px;height:380px;
  background:linear-gradient(90deg,rgba(14,13,17,.82) 0%,rgba(14,13,17,.34) 50%,rgba(14,13,17,0) 78%)"></div>
<div class="abs mono" style="left:88px;top:64px;font-size:11px;color:{DIM};letter-spacing:.32em">30 天</div>
<div class="abs serif" style="left:84px;top:100px;font-size:76px;line-height:1.1;color:{INK}">在慢慢抬。</div>
<div class="abs mono" style="left:88px;top:250px;font-size:96px;line-height:1;color:{INK}">+6.4</div>
<div class="abs sans" style="left:320px;top:300px;font-size:16px;color:{DIM}">vs 第一次</div>

<div class="abs glass" style="left:88px;top:430px;width:864px;height:470px;border-radius:24px;padding:34px 36px">
  <svg width="792" height="330" viewBox="0 0 792 330">
    <line x1="0" y1="290" x2="792" y2="290" stroke="{LINE}" stroke-width="1"/>
    <line x1="0" y1="200" x2="792" y2="200" stroke="rgba(245,239,227,.06)" stroke-width="1"/>
    <line x1="0" y1="110" x2="792" y2="110" stroke="rgba(245,239,227,.06)" stroke-width="1"/>
    <path d="M0 250 L90 236 L180 242 L270 208 L360 214 L450 176 L540 182 L630 150 L720 144 L792 132 L792 290 L0 290 Z" fill="rgba(245,239,227,.07)"/>
    <path d="M0 250 L90 236 L180 242 L270 208 L360 214 L450 176 L540 182 L630 150 L720 144 L792 132"
      fill="none" stroke="{INK}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="792" cy="132" r="5" fill="{LIME}"/>
    <circle cx="270" cy="208" r="4" fill="none" stroke="{CORAL}" stroke-width="2"/>
    <circle cx="630" cy="150" r="4" fill="none" stroke="{CORAL}" stroke-width="2"/>
  </svg>
  <div class="abs" style="left:36px;top:404px;width:792px;display:flex;justify-content:space-between">
    <span class="mono" style="font-size:11px;color:{MUTE}">11.01</span>
    <span class="mono" style="font-size:11px;color:{MUTE}">11.16</span>
    <span class="mono" style="font-size:11px;color:{MUTE}">12.01</span>
  </div>
</div>

<div class="abs glass" style="left:988px;top:430px;width:376px;height:470px;border-radius:24px;padding:34px 30px">
  <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.28em">同期在变的事</div>
  <div class="sans" style="font-size:15px;color:{DIM};line-height:2.6;margin-top:18px">睡眠 6.4h → 7.2h<br>咖啡 2.5 → 1.6 杯<br>训练 4 → 5 天/周<br>加班 12 → 6 天</div>
  <div style="height:1px;background:{LINE};margin:22px 0 18px"></div>
  <div class="sans" style="font-size:13px;color:{MOSS};line-height:1.8">睡够的那两周，线明显更直</div>
</div>
"""
    save("04-trend.html", page(W, H, body))


# ---------------------------------------------------------------- 05 证据
def evidence():
    W, H = 1440, 1024
    ph = photo("V6-15.jpg", 560, 1024, (0.5, 0.5))
    body = f"""
<div class="ph fade-l" style="left:880px;top:0;width:560px;height:1024px;background-image:url('{ph}')"></div>
<div class="abs" style="left:880px;top:0;width:560px;height:1024px;
  background:linear-gradient(180deg,rgba(14,13,17,.55) 0%,rgba(14,13,17,0) 30%,rgba(14,13,17,.82) 100%)"></div>

<div class="abs mono" style="left:88px;top:96px;font-size:11px;color:{MUTE};letter-spacing:.32em">EVIDENCE</div>
<div class="abs serif" style="left:84px;top:136px;font-size:92px;line-height:1.05;color:{INK}">哪些敢说。</div>
<div class="abs sans" style="left:90px;top:272px;font-size:17px;color:{DIM}">每条都标来源、样本量、置信度</div>
"""
    rows = [("有据", "熬夜后更清醒", MOSS, "n=1240 · 2023"),
            ("有据", "睡得够的周更好", MOSS, "n=860 · 2024"),
            ("待证", "练两周见效", CORAL, "n=86 · 进行中"),
            ("不说", "练一周变聪明", MUTE, "无证据"),
            ("不做", "测你的认知年龄", MUTE, "拒绝")]
    y = 370
    for tag, text, col, meta in rows:
        deco = "line-through" if tag == "不说" else "none"
        body += f"""
<div class="abs" style="left:88px;top:{y}px;width:700px;height:1px;background:{LINE}"></div>
<div class="abs mono" style="left:88px;top:{y+30}px;font-size:12px;color:{col};letter-spacing:.2em">{tag}</div>
<div class="abs sans" style="left:190px;top:{y+24}px;font-size:21px;color:{INK if tag!='不说' else MUTE};text-decoration:{deco}">{text}</div>
<div class="abs mono" style="left:190px;top:{y+62}px;font-size:11px;color:{MUTE};letter-spacing:.14em">{meta}</div>
"""
        y += 108
    body += f"""
<div class="abs" style="left:88px;top:928px;width:700px;height:1px;background:{LINE}"></div>
<div class="abs sans" style="left:90px;top:952px;font-size:13px;color:{MUTE}">不承诺变聪明 · 不排名 · 不卖记忆课</div>
"""
    save("05-evidence.html", page(W, H, body))


# ---------------------------------------------------------------- 06 AI
def aidrawer():
    W, H = 1440, 900
    ph = photo("V6-13.jpg", 640, 900, (0.5, 0.5))
    body = f"""
<div class="ph fade-r" style="left:0;top:0;width:640px;height:900px;background-image:url('{ph}')"></div>
<div class="abs" style="left:0;top:0;width:640px;height:900px;
  background:linear-gradient(180deg,rgba(14,13,17,.55) 0%,rgba(14,13,17,0) 34%,rgba(14,13,17,.7) 100%)"></div>
<div class="abs mono" style="left:80px;top:80px;font-size:11px;color:{DIM};letter-spacing:.32em">AI 解读</div>
<div class="abs serif" style="left:76px;top:120px;font-size:64px;line-height:1.2;color:{INK}">它只解释，<br>不算数。</div>
<div class="abs sans" style="left:80px;top:330px;font-size:15px;color:{DIM};line-height:2">数字由服务端算<br>AI 只把它说成人话</div>

<div class="glass" style="position:absolute;left:760px;top:0;width:680px;height:900px;
  border-radius:0;padding:52px 54px">
  <div class="mono" style="font-size:11px;color:{MUTE};letter-spacing:.3em">BYOK · 用你自己的模型</div>
  <div style="display:flex;gap:12px;margin-top:24px">
    <div class="pill" style="padding:10px 20px;background:rgba(245,239,227,.12);font-family:'Noto Sans SC';font-size:13px;color:{INK}">DeepSeek V4 Flash</div>
    <div class="pill" style="padding:10px 20px;background:rgba(245,239,227,.05);font-family:'Noto Sans SC';font-size:13px;color:{DIM}">V4 Pro</div>
    <div class="pill" style="padding:10px 20px;background:rgba(245,239,227,.05);font-family:'Noto Sans SC';font-size:13px;color:{DIM}">豆包</div>
  </div>
  <div class="abs" style="left:54px;top:190px;right:54px;height:52px;border-radius:14px;
    background:rgba(245,239,227,.06);box-shadow:inset 0 0 0 1px rgba(245,239,227,.10);
    display:flex;align-items:center;padding:0 18px">
    <span class="mono" style="font-size:13px;color:{DIM};letter-spacing:.06em">sk-••••••••••••3f2a</span>
    <span class="sans" style="font-size:12px;color:{MOSS};margin-left:auto">已连接</span>
  </div>
  <div class="abs" style="left:54px;top:290px;right:54px;font-size:15px;line-height:2.05;color:#E4DDCE;font-family:'Noto Sans SC'">
  你这周的偏低，主要压在工作记忆上。周三睡 5.2 小时，那天正好是最低点；<br>
  周六补到 8 小时，数字回来了 5 分。<br><br>
  不用加练，把就寝提前半小时就行。
  </div>
  <div class="abs" style="left:54px;top:640px;display:flex;gap:10px">
    <div class="pill" style="padding:8px 16px;background:rgba(245,239,227,.08);font-family:'IBM Plex Mono';font-size:11px;color:{DIM}">看依据 · 睡眠</div>
    <div class="pill" style="padding:8px 16px;background:rgba(245,239,227,.08);font-family:'IBM Plex Mono';font-size:11px;color:{DIM}">看依据 · 5 维</div>
  </div>
  <div class="abs" style="left:54px;bottom:54px;font-size:12px;color:{MUTE};font-family:'Noto Sans SC'">AI 不生成数字，也不做诊断。</div>
</div>
"""
    save("06-ai.html", page(W, H, body))


# ---------------------------------------------------------------- 07 移动
def mobile():
    W, H = 390, 844
    ph = photo("V6-08.jpg", 390, 330, (0.5, 0.44))
    body = f"""
<div class="ph fade-b" style="left:0;top:0;width:390px;height:330px;background-image:url('{ph}')"></div>
<div class="abs" style="left:0;top:0;width:390px;height:330px;
  background:linear-gradient(180deg,rgba(14,13,17,.6) 0%,rgba(14,13,17,.05) 42%,rgba(14,13,17,.9) 100%)"></div>
<div class="abs sans" style="left:24px;top:40px;font-size:17px;font-weight:700;color:{INK};letter-spacing:.1em">回神</div>
<div class="abs mono" style="left:310px;top:44px;font-size:11px;color:{DIM}">14:10</div>

<div class="abs mono" style="left:18px;top:180px;font-size:112px;line-height:.86;color:{INK};letter-spacing:-.04em">68</div>
<div class="abs sans" style="left:24px;top:288px;font-size:13px;color:{DIM}">今天偏低</div>

<div class="abs serif" style="left:22px;top:352px;font-size:42px;line-height:1.1;color:{INK}">偏涩</div>
<div class="abs sans" style="left:24px;top:404px;font-size:13px;color:{DIM}">比平时低 4 分</div>

<div class="pill" style="position:absolute;left:24px;top:452px;width:342px;height:62px;background:{CORAL};
  display:flex;align-items:center;justify-content:center">
  <span class="sans" style="font-size:16px;font-weight:700;color:#141216">开始今日训练 · 4 分钟</span></div>

<div class="abs glass" style="left:24px;top:536px;width:342px;height:104px;border-radius:18px;padding:18px 20px">
  <div class="mono" style="font-size:10px;color:{MUTE};letter-spacing:.24em">7 天</div>
  <svg width="300" height="46" style="margin-top:6px" viewBox="0 0 300 46">
    <path d="M2 38 L52 30 L102 34 L152 20 L202 26 L252 12 L298 16" fill="none" stroke="{INK}" stroke-width="2" stroke-linecap="round"/>
    <circle cx="298" cy="16" r="3.6" fill="{LIME}"/>
  </svg>
</div>

<div class="abs sans" style="left:24px;top:666px;font-size:13px;color:{DIM}">今天练短一点。早半小时睡。</div>

<div class="abs" style="left:0;top:778px;width:390px;height:66px;background:rgba(20,18,24,.72)"></div>
<div class="abs" style="left:0;top:778px;width:390px;height:1px;background:{LINE}"></div>
<div class="abs sans" style="left:44px;top:804px;font-size:12px;color:{INK}">今天</div>
<div class="abs sans" style="left:180px;top:804px;font-size:12px;color:{MUTE}">状态</div>
<div class="abs sans" style="left:312px;top:804px;font-size:12px;color:{MUTE}">我的</div>
"""
    save("07-mobile.html", page(W, H, body))


# ---------------------------------------------------------------- 08 分享卡
def share():
    W, H = 368, 640
    ph = photo("V6-03.jpg", 368, 640, (0.5, 0.45))
    body = f"""
<div class="ph" style="left:0;top:0;width:368px;height:640px;background-image:url('{ph}')"></div>
<div class="abs" style="left:0;top:0;width:368px;height:640px;
  background:linear-gradient(180deg,rgba(14,13,17,.72) 0%,rgba(14,13,17,.10) 34%,rgba(14,13,17,.62) 66%,rgba(14,13,17,.95) 100%)"></div>
<div class="abs mono" style="left:30px;top:30px;font-size:10px;color:{DIM};letter-spacing:.3em">RESNAP · 第 12 天</div>
<div class="abs mono" style="left:26px;top:86px;font-size:128px;line-height:.84;color:{INK};letter-spacing:-.05em">68</div>
<div class="abs serif" style="left:30px;top:230px;font-size:44px;line-height:1.1;color:{INK}">偏涩</div>
<div class="abs sans" style="left:32px;top:288px;font-size:13px;color:{DIM}">今天状态偏低，练短一点</div>
<div class="abs" style="left:30px;top:470px;width:308px;height:1px;background:rgba(245,239,227,.18)"></div>
<div class="abs sans" style="left:30px;top:496px;font-size:14px;color:{INK}">不承诺变聪明</div>
<div class="abs sans" style="left:30px;top:524px;font-size:14px;color:{INK}">只承诺今天清醒一点</div>
<div class="abs mono" style="left:30px;top:588px;font-size:10px;color:{MUTE};letter-spacing:.22em">回神 · 2026</div>
"""
    save("08-share.html", page(W, H, body))


if __name__ == "__main__":
    print("[v9] 生成中 …")
    landing(); today(); settle(); trend(); evidence(); aidrawer(); mobile(); share()
    print("[v9] done")
