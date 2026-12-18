# -*- coding: utf-8 -*-
"""v4 画板生成：把合成好的底图 base64 内联进极简 HTML，再交给 html_to_ardot。
文字预算：落地≤18 处、今天≤10 处、结算≤9 处、移动≤8 处、分享≤5 处。
"""
import base64, io, os

V4 = "docs/design/v4"
OUT = "docs/design/html-v6"
os.makedirs(OUT, exist_ok=True)


def b64(name):
    with open(os.path.join(V4, name), "rb") as f:
        return base64.b64encode(f.read()).decode()


# ---------- 公共 CSS ----------
COMMON = """
*{margin:0;padding:0;box-sizing:border-box;}
html,body{width:__W__px;height:__H__px;overflow:hidden;position:relative;
  -webkit-font-smoothing:antialiased;}
.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;}
.serif{font-family:"Noto Serif SC",serif;font-weight:900;letter-spacing:0;}
.sans{font-family:"Noto Sans SC",sans-serif;}
.mono{font-family:"IBM Plex Mono",monospace;font-weight:500;font-variant-numeric:tabular-nums;}
.abs{position:absolute;}
.glass{background:rgba(255,252,246,.46);
  -webkit-backdrop-filter:blur(28px) saturate(1.3);
  backdrop-filter:blur(28px) saturate(1.3);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.55),
             inset 0 0 0 1px rgba(255,255,255,.12),
             0 1px 2px rgba(23,21,18,.06), 0 24px 48px rgba(23,21,18,.10);}
.glassDark{background:rgba(18,22,26,.34);
  -webkit-backdrop-filter:blur(28px) saturate(1.25);
  backdrop-filter:blur(28px) saturate(1.25);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.22),
             inset 0 0 0 1px rgba(255,255,255,.08),
             0 2px 4px rgba(0,0,0,.40), 0 40px 80px rgba(0,0,0,.55);}
.dot{border-radius:999px;}
"""


def page(w, h, body, bg):
    css = COMMON.replace("__W__", str(w)).replace("__H__", str(h))
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>
{css}
</style></head><body>
<img class="bg" src="data:image/jpeg;base64,{bg}">
{body}
</body></html>"""


# ============================ 01 落地页 ============================
L = __import__("base64").b64encode(open("docs/design/v6/art-sd/ui/landing-art.jpg","rb").read()).decode()
landing = f"""
<div class="abs sans" style="left:88px;top:40px;font-size:20px;font-weight:600;color:#F2ECE0;">回神</div>
<div class="abs sans" style="left:1108px;top:44px;font-size:15px;color:#B5AEA0;">证据</div>
<div class="abs sans" style="left:1186px;top:44px;font-size:15px;color:#B5AEA0;">定价</div>
<div class="abs sans glass dot" style="left:1258px;top:34px;width:94px;height:38px;font-size:14px;color:#F2ECE0;display:flex;align-items:center;justify-content:center;">打开</div>

<div class="abs serif" style="left:84px;top:500px;font-size:172px;line-height:0.92;color:#F6F1E6;">雾会散。</div>
<div class="abs sans" style="left:90px;top:760px;font-size:26px;color:#C9BFAC;">4 分钟，一天一次。</div>
<div class="abs sans dot" style="left:88px;top:842px;width:332px;height:76px;background:#FF8F5A;color:#121114;font-size:20px;font-weight:600;display:flex;align-items:center;justify-content:center;">先测一次</div>

<div class="abs glassDark" style="left:960px;top:470px;width:392px;height:452px;border-radius:18px;">
  <div class="abs mono" style="left:40px;top:64px;font-size:15px;letter-spacing:2px;color:#9FB3AE;">今天</div>
  <div class="abs mono" style="left:36px;top:96px;font-size:172px;line-height:1;color:#F2ECE0;">68</div>
  <div class="abs sans" style="left:42px;top:292px;font-size:17px;color:#C9BFAC;">偏涩</div>
  <div class="abs" style="left:40px;top:340px;width:312px;height:1px;background:rgba(255,255,255,.14);"></div>
  <div class="abs sans" style="left:40px;top:368px;font-size:15px;color:#9FB3AE;">比平时低 4 分</div>
</div>

<div class="abs serif" style="left:88px;top:1230px;font-size:76px;color:#F6F1E6;">测一次，开处方。</div>
<div class="abs mono" style="left:80px;top:1360px;font-size:360px;line-height:0.82;color:rgba(242,236,224,.92);">68</div>
<div class="abs sans" style="left:830px;top:1560px;width:480px;font-size:20px;line-height:1.6;color:#B5AEA0;">今天练什么，<br>这个数说了算。</div>
<div class="abs" style="left:830px;top:1686px;width:120px;height:1px;background:rgba(255,255,255,.22);"></div>

<div class="abs serif" style="left:88px;top:1960px;font-size:76px;color:#F6F1E6;">哪些敢说。</div>
<div class="abs sans" style="left:88px;top:2120px;font-size:22px;color:#C9BFAC;">变聪明</div>
<div class="abs sans dot" style="left:520px;top:2118px;padding:0 18px;height:30px;line-height:30px;font-size:14px;color:#F2ECE0;background:rgba(176,73,29,.55);">不说</div>
<div class="abs" style="left:88px;top:2180px;width:1264px;height:1px;background:rgba(255,255,255,.10);"></div>
<div class="abs sans" style="left:88px;top:2208px;font-size:22px;color:#C9BFAC;">熬夜后更清醒</div>
<div class="abs sans dot" style="left:520px;top:2206px;padding:0 18px;height:30px;line-height:30px;font-size:14px;color:#121114;background:#D6F25F;">有据</div>
<div class="abs" style="left:88px;top:2268px;width:1264px;height:1px;background:rgba(255,255,255,.10);"></div>
<div class="abs sans" style="left:88px;top:2296px;font-size:22px;color:#C9BFAC;">练两周见效</div>
<div class="abs sans dot" style="left:520px;top:2294px;padding:0 18px;height:30px;line-height:30px;font-size:14px;color:#C9BFAC;background:rgba(255,255,255,.10);">待证</div>

<div class="abs mono" style="left:88px;top:2430px;font-size:64px;color:#F6F1E6;">¥0</div>
<div class="abs sans" style="left:92px;top:2512px;font-size:15px;color:#8C8577;">测一次</div>
<div class="abs mono" style="left:420px;top:2430px;font-size:64px;color:#F6F1E6;">¥18</div>
<div class="abs sans" style="left:424px;top:2512px;font-size:15px;color:#8C8577;">每月</div>
<div class="abs mono" style="left:88px;top:2632px;font-size:13px;letter-spacing:2px;color:#6E6A5F;">回神 · 2026</div>
"""

# ============================ 02 今天 ============================
T = b64("bg-today-1440x1024.jpg")
today = f"""
<div class="abs sans" style="left:88px;top:64px;font-size:20px;font-weight:600;color:#171512;">回神</div>
<div class="abs sans" style="left:1274px;top:68px;font-size:15px;color:#726D60;">今天</div>

<div class="abs mono" style="left:80px;top:236px;font-size:280px;line-height:1;color:#171512;">68</div>
<div class="abs sans" style="left:92px;top:560px;font-size:16px;color:#5A554B;">偏涩</div>
<div class="abs sans" style="left:92px;top:600px;font-size:17px;color:#8A8375;">比平时低 4 分</div>
<div class="abs sans dot" style="left:88px;top:700px;width:268px;height:76px;background:#B0491D;color:#FFFCF6;font-size:20px;font-weight:600;display:flex;align-items:center;justify-content:center;">开始</div>
<div class="abs sans" style="left:380px;top:730px;font-size:14px;color:#726D60;">4 分钟</div>

<div class="abs glass" style="left:900px;top:150px;width:452px;height:404px;border-radius:18px;">
  <div class="abs mono" style="left:36px;top:36px;font-size:13px;letter-spacing:2px;color:#6E6A5F;">五维</div>
  <div class="abs dot" style="left:40px;top:158px;width:14px;height:14px;background:#B0491D;"></div>
  <div class="abs dot" style="left:118px;top:158px;width:14px;height:14px;background:#B0491D;"></div>
  <div class="abs dot" style="left:196px;top:158px;width:14px;height:14px;background:#B0491D;"></div>
  <div class="abs dot" style="left:274px;top:158px;width:14px;height:14px;background:#B0491D;"></div>
  <div class="abs dot" style="left:352px;top:158px;width:14px;height:14px;background:#B0491D;"></div>
  <div class="abs" style="left:40px;top:164px;width:326px;height:1px;background:rgba(23,21,18,.18);"></div>
  <div class="abs dot" style="left:112px;top:126px;width:26px;height:26px;background:#171512;box-shadow:0 0 0 6px rgba(255,252,246,.55);"></div>
  <div class="abs sans" style="left:36px;top:300px;font-size:15px;color:#5A554B;">注意控制</div>
  <div class="abs mono" style="left:150px;top:294px;font-size:34px;color:#171512;">58</div>
</div>
"""

# ============================ 04 结算 ============================
S = b64("bg-settle-1440x1024.jpg")
settle = f"""
<div class="abs mono" style="left:92px;top:128px;font-size:13px;letter-spacing:3px;color:#8C8577;">第 12 天</div>
<div class="abs serif" style="left:84px;top:280px;font-size:132px;line-height:1;color:#F6F1E6;">清了一次</div>
<div class="abs sans" style="left:92px;top:452px;font-size:15px;color:#C9BFAC;">±0.9，在误差内</div>
<div class="abs mono" style="left:1216px;top:300px;font-size:26px;color:#D6F25F;">+0.3</div>

<div class="abs mono" style="left:92px;top:620px;font-size:13px;letter-spacing:2px;color:#8C8577;">五维</div>
<div class="abs dot" style="left:96px;top:678px;width:15px;height:15px;background:#F2ECE0;"></div>
<div class="abs dot" style="left:256px;top:678px;width:15px;height:15px;background:#F2ECE0;"></div>
<div class="abs dot" style="left:416px;top:678px;width:15px;height:15px;background:#F2ECE0;"></div>
<div class="abs dot" style="left:576px;top:678px;width:15px;height:15px;background:#F2ECE0;"></div>
<div class="abs dot" style="left:736px;top:678px;width:15px;height:15px;background:#F2ECE0;"></div>
<div class="abs" style="left:96px;top:685px;width:656px;height:1px;background:rgba(255,255,255,.20);"></div>

<div class="abs sans dot" style="left:88px;top:800px;width:300px;height:76px;background:#FF8F5A;color:#121114;font-size:20px;font-weight:600;display:flex;align-items:center;justify-content:center;">明天继续</div>
<div class="abs sans" style="left:92px;top:916px;font-size:13px;color:#8C8577;">分数只跟自己比</div>
"""

# ============================ 08 移动 + 09 分享 ============================
M = b64("bg-mobile-390x844.jpg")
HS = b64("bg-share-368x640.jpg")
mobile = f"""
<div class="abs sans" style="left:24px;top:44px;font-size:16px;font-weight:600;color:#F2ECE0;">回神</div>
<div class="abs sans" style="left:330px;top:46px;font-size:13px;color:#B5AEA0;">今天</div>
<div class="abs mono" style="left:18px;top:190px;font-size:140px;line-height:1;color:#F6F1E6;">68</div>
<div class="abs sans" style="left:26px;top:344px;font-size:13px;color:#C9BFAC;">偏涩</div>
<div class="abs sans" style="left:26px;top:370px;font-size:13px;color:#9FB3AE;">比平时低 4 分</div>
<div class="abs sans" style="left:26px;top:452px;font-size:13px;color:#9FB3AE;">注意控制 58</div>
<div class="abs sans dot" style="left:24px;top:664px;width:342px;height:62px;background:#FF8F5A;color:#121114;font-size:17px;font-weight:600;display:flex;align-items:center;justify-content:center;">开始</div>
<div class="abs sans" style="left:24px;top:756px;font-size:13px;color:#F2ECE0;">今天</div>
<div class="abs sans" style="left:86px;top:756px;font-size:13px;color:#8C8577;">状态</div>
<div class="abs" style="left:18px;top:750px;width:30px;height:2px;background:#FF8F5A;"></div>
"""
share = f"""
<div class="abs mono" style="left:28px;top:150px;font-size:104px;line-height:1;color:#F6F1E6;">68</div>
<div class="abs sans" style="left:34px;top:290px;font-size:14px;color:#C9BFAC;">偏涩</div>
<div class="abs" style="left:28px;top:340px;width:56px;height:4px;background:#D6F25F;border-radius:2px;"></div>
<div class="abs mono" style="left:28px;top:560px;font-size:12px;letter-spacing:2px;color:#B5AEA0;">回神 · 第 12 天</div>
<div class="abs" style="left:276px;top:528px;width:64px;height:64px;background:#F2ECE0;border-radius:6px;"></div>
"""

files = {
    "01-landing.html": page(1440, 2716, landing, L),
    "02-today.html": page(1440, 1024, today, T),
    "04-settlement.html": page(1440, 1024, settle, S),
    "08-mobile-share.html": page(390, 844, mobile, M),
    "09-share-card.html": page(368, 640, share, HS),
}
for name, html in files.items():
    p = os.path.join(OUT, name)
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"{name:24s} {os.path.getsize(p)//1024:5d} KB")
