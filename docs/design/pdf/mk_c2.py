"""Build C2 'breath' style pack: 4 pages, 1440x1024."""
import base64, os, random

A = "D:/健脑/docs/design/pdf/assets"
OUT_HTML = "D:/健脑/docs/design/pdf/style-c2.html"

BG1 = open(f"{A}/c2-landing.b64").read().strip()
BG2 = open(f"{A}/c2-today.b64").read().strip()

CREAM = "#F2ECDE"
CREAM_2 = "rgba(242,236,222,.86)"
CREAM_3 = "rgba(236,231,219,.60)"
TEAL = "rgba(202,236,229,.86)"
SERIF = '"Noto Serif SC","Songti SC",serif'
SANS = '"Noto Sans SC","PingFang SC",sans-serif'
MONO = '"IBM Plex Mono",monospace'

rng = random.Random(20261204)
DUST = "".join(
    f'<i style="left:{rng.uniform(0,1440):.0f}px;top:{rng.uniform(0,1024):.0f}px;'
    f'width:{rng.choice([1,1,2,2,3])}px;height:{rng.choice([1,1,2,2,3])}px;'
    f'opacity:{rng.uniform(.10,.42):.2f};'
    f'background:{"#FFD9B4" if rng.random()<.6 else "#BFE6DE"}"></i>'
    for _ in range(34)
)

BASE_CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0B0A0C;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.page{{position:relative;width:1440px;height:1024px;overflow:hidden;
  font-family:{SANS};color:{CREAM};page-break-after:always}}
.bg{{position:absolute;inset:0;width:1440px;height:1024px;object-fit:cover}}
.serif{{font-family:{SERIF}}}
.mono{{font-family:{MONO}}}
.dust i{{position:absolute;border-radius:50%;filter:blur(.4px)}}
.streak{{position:absolute;height:1px;transform-origin:left center;
  background:linear-gradient(90deg,transparent,rgba(255,206,168,.55),transparent);
  filter:blur(1.6px)}}
.glow{{position:absolute;border-radius:50%;filter:blur(46px);pointer-events:none}}
.ghost{{position:absolute;color:rgba(255,246,236,.09)}}
.fact b{{display:block;font-family:{MONO};font-size:11px;letter-spacing:2.2px;
  color:{TEAL};font-weight:400;margin-bottom:10px;text-transform:uppercase}}
.fact span{{font-size:16px;color:rgba(242,236,222,.82);font-weight:300}}
/* ---------- glass ---------- */
.glass{{position:absolute;border-radius:46px;overflow:hidden;
  box-shadow:0 60px 120px rgba(0,0,0,.46),0 10px 28px rgba(0,0,0,.34),
    inset 0 1px 0 rgba(255,255,255,.26),inset 0 -60px 80px rgba(8,10,12,.26)}}
.glass .refr{{position:absolute;filter:blur(13px) saturate(1.18) brightness(1.04);
  opacity:.44;transform:scale(1.05)}}
.glass .tint{{position:absolute;inset:0;
  background:linear-gradient(148deg,rgba(26,24,28,.20),rgba(26,24,28,.10) 46%,rgba(26,24,28,.18))}}
.glass .lit{{position:absolute;left:0;top:0;width:100%;height:1px;
  background:linear-gradient(90deg,rgba(255,255,255,.05),rgba(255,255,255,.58) 18%,rgba(255,255,255,.10) 62%,transparent)}}
.glass .lit2{{position:absolute;left:0;top:0;height:100%;width:1px;
  background:linear-gradient(180deg,rgba(255,255,255,.42),rgba(255,255,255,.06) 46%,transparent)}}
.glass .cool{{position:absolute;right:0;bottom:0;width:64%;height:1px;
  background:linear-gradient(90deg,transparent,rgba(150,214,204,.30))}}
.glass .spec{{position:absolute;left:-60px;top:-40px;width:520px;height:2px;transform:rotate(22deg);
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.55) 42%,transparent);filter:blur(2.4px)}}
.gc{{position:absolute;inset:0;padding:46px 46px 40px;display:flex;flex-direction:column}}
.klabel{{font-family:{MONO};font-size:11.5px;letter-spacing:3px;color:rgba(226,241,238,.84)}}
/* ---------- buttons ---------- */
.cta{{position:absolute;display:flex;align-items:center;justify-content:center;
  border-radius:999px;font-weight:600;font-size:17px;color:#20140E;
  background:linear-gradient(133deg,#FFC79E,#FF925F 74%);
  box-shadow:0 20px 46px rgba(255,143,90,.24),0 4px 12px rgba(0,0,0,.26)}}
.cta.ghostb{{background:none;color:{CREAM};font-weight:400;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.16)}}
"""


def page1():
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG1}">
  <div class="dust">{DUST}</div>
  <div class="streak" style="left:-120px;top:250px;width:900px;transform:rotate(-13deg);opacity:.10"></div>
  <div class="streak" style="left:-60px;top:600px;width:760px;transform:rotate(-9deg);opacity:.055"></div>
  <div class="streak" style="left:420px;top:120px;width:900px;transform:rotate(-17deg);opacity:.045"></div>
  <div class="glow" style="left:120px;top:250px;width:760px;height:420px;background:radial-gradient(closest-side,rgba(255,168,120,.16),transparent)"></div>

  <div style="position:absolute;left:96px;top:64px;">
    <div class="serif" style="font-size:21px;letter-spacing:.5px">回神</div><div class="mono" style="font-size:10px;letter-spacing:3.2px;color:rgba(226,241,238,.60);margin-top:7px">RESNAP</div>
  </div>

  <div class="ghost serif" style="left:99px;top:290px;font-size:168px;line-height:.95;letter-spacing:-4px">雾会散。</div>
  <div class="serif" style="position:absolute;left:96px;top:288px;font-size:168px;line-height:.95;letter-spacing:-4px;color:{CREAM}">雾会散。</div>

  <div style="position:absolute;left:100px;top:478px;font-size:27px;line-height:1.62;color:{CREAM_2};font-weight:300">
    不承诺变聪明。<br>只承诺今天比昨天清醒一点。
  </div>
  <div class="mono" style="position:absolute;left:100px;top:592px;font-size:12px;letter-spacing:2.3px;color:rgba(226,241,238,.78)">
    网页版 · 免下载 · 6 分钟测一次
  </div>
  <div class="cta" style="left:100px;top:648px;width:268px;height:62px">开始测一次</div>

  <div style="position:absolute;left:100px;top:846px;display:flex;gap:118px">
    <div class="fact"><b>变聪明</b><span>这句话我们不说</span></div>
    <div class="fact"><b>4 分钟</b><span>一天一次，够了</span></div>
    <div class="fact"><b>±0.9</b><span>误差说清楚</span></div>
  </div>

  <div class="glass" style="left:848px;top:132px;width:512px;height:612px">
    <img class="refr" src="data:image/jpeg;base64,{BG1}" style="left:-848px;top:-132px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc">
      <div class="klabel">此刻</div>
      <div class="serif" style="font-size:58px;line-height:1.1;margin-top:14px;letter-spacing:-1px">偏涩</div>
      <div style="font-size:14px;color:{CREAM_3};margin-top:10px;font-weight:300">比平时低一点</div>
      <div style="display:flex;flex-direction:column;gap:30px;margin-top:54px">
        <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.80)">记忆</div>
             <div class="mono" style="font-size:29px;color:{CREAM};margin-top:5px">58–72</div></div>
        <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.80)">注意</div>
             <div class="mono" style="font-size:29px;color:{CREAM};margin-top:5px">46–61</div></div>
        <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.80)">速度</div>
             <div class="mono" style="font-size:29px;color:{CREAM};margin-top:5px">42–49</div></div>
      </div>
      <div style="margin-top:auto;font-size:13px;color:rgba(242,236,222,.86)">更细的看 →</div>
    </div>
  </div>
</section>"""


def page2():
    return f"""
<section class="page">
  <img class="bg" src="data:image/jpeg;base64,{BG2}">
  <div class="dust">{DUST}</div>
  <div class="streak" style="left:-80px;top:180px;width:820px;transform:rotate(-11deg);opacity:.085"></div>
  <div class="glow" style="left:60px;top:170px;width:700px;height:420px;background:radial-gradient(closest-side,rgba(255,170,124,.15),transparent)"></div>

  <div style="position:absolute;left:96px;top:70px;display:flex;align-items:baseline;gap:20px">
    <div class="serif" style="font-size:20px;letter-spacing:.6px">回神</div>
    <div class="mono" style="font-size:12px;letter-spacing:2.2px;color:rgba(238,236,226,.92)">第 12 天</div>
  </div>

  <div class="ghost serif" style="left:99px;top:196px;font-size:132px;letter-spacing:-3px;line-height:1">偏涩</div>
  <div class="serif" style="position:absolute;left:96px;top:194px;font-size:132px;letter-spacing:-3px;line-height:1">偏涩</div>

  <div style="position:absolute;left:100px;top:362px;font-size:25px;line-height:1.6;color:{CREAM_2};font-weight:300">
    比平时低一点。今天练短一点。
  </div>
  <div class="cta" style="left:100px;top:448px;width:300px;height:60px">开始今日训练</div>
  <div class="mono" style="position:absolute;left:424px;top:470px;font-size:12.5px;color:rgba(238,236,226,.86)">4 分钟 · 3 件</div>

  <div class="mono" style="position:absolute;left:100px;top:560px;display:flex;gap:46px;font-size:13px;color:rgba(236,231,219,.68)">
    <span>睡眠 5.4h</span><span>咖啡 2 杯</span><span>就寝 01:37</span>
  </div>

  <div class="glass" style="left:744px;top:168px;width:600px;height:600px">
    <img class="refr" src="data:image/jpeg;base64,{BG2}" style="left:-744px;top:-168px;width:1440px;height:1024px">
    <div class="tint"></div><div class="lit"></div><div class="lit2"></div><div class="cool"></div><div class="spec"></div>
    <div class="gc">
      <div class="klabel">今天三件</div>
      <div style="display:flex;flex-direction:column;gap:52px;margin-top:44px">
        <div style="display:flex;align-items:flex-end;justify-content:space-between">
          <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.90)">01</div>
               <div style="font-size:23px;margin-top:6px">位置记忆</div></div>
          <div style="display:flex;align-items:center;gap:14px">
            <div class="mono" style="font-size:12px;color:rgba(235,233,224,.80)">4 分钟</div>
            <div style="display:flex;gap:5px">
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,199,158,.9)"></i>
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,.22)"></i>
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,.22)"></i>
            </div>
          </div>
        </div>
        <div style="display:flex;align-items:flex-end;justify-content:space-between">
          <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.90)">02</div>
               <div style="font-size:23px;margin-top:6px">持续注意</div></div>
          <div style="display:flex;align-items:center;gap:14px">
            <div class="mono" style="font-size:12px;color:rgba(235,233,224,.80)">5 分钟</div>
            <div style="display:flex;gap:5px">
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,199,158,.9)"></i>
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,199,158,.55)"></i>
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,.22)"></i>
            </div>
          </div>
        </div>
        <div style="display:flex;align-items:flex-end;justify-content:space-between">
          <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.90)">03</div>
               <div style="font-size:23px;margin-top:6px">任务切换</div></div>
          <div style="display:flex;align-items:center;gap:14px">
            <div class="mono" style="font-size:12px;color:rgba(235,233,224,.80)">3 分钟</div>
            <div style="display:flex;gap:5px">
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,199,158,.9)"></i>
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,.22)"></i>
              <i style="width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,.22)"></i>
            </div>
          </div>
        </div>
      </div>
      <div style="margin-top:auto;display:flex;justify-content:space-between;align-items:center">
        <div style="font-size:13px;color:rgba(242,236,222,.88)">换一批 →</div>
        <div class="mono" style="font-size:12px;color:rgba(226,241,238,.72)">共 14 分钟</div>
      </div>
    </div>
  </div>

  <div style="position:absolute;left:0;top:806px;width:1440px;height:96px;
    background:linear-gradient(90deg,rgba(255,186,140,.055),rgba(255,186,140,.012) 42%,transparent 70%)"></div>
  <div style="position:absolute;left:96px;top:838px;display:flex;gap:56px">
    <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.80)">记忆</div>
         <div class="mono" style="font-size:16px;margin-top:6px;color:{CREAM}">58–72</div></div>
    <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.80)">注意</div>
         <div class="mono" style="font-size:16px;margin-top:6px;color:{CREAM}">46–61</div></div>
    <div><div class="mono" style="font-size:11px;letter-spacing:2.3px;color:rgba(226,241,238,.80)">速度</div>
         <div class="mono" style="font-size:16px;margin-top:6px;color:{CREAM}">42–49</div></div>
  </div>
  <div style="position:absolute;left:1216px;top:856px;font-size:13px;color:rgba(242,236,222,.86)">趋势 →</div>
</section>"""


def frame(x, t, glow, panel_op, panel_scale, text_op, label, cap):
    return f"""
  <div style="position:absolute;left:{x}px;top:250px;width:402px;height:618px;border-radius:26px;overflow:hidden;
       box-shadow:0 40px 90px rgba(0,0,0,.5)">
    <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-500px;top:-160px;width:1440px;height:1024px;opacity:.9">
    <div style="position:absolute;inset:0;background:rgba(9,8,11,{0.44 - glow * 0.26:.2f})"></div>
    <div style="position:absolute;left:-90px;top:-120px;width:520px;height:520px;border-radius:50%;
         background:radial-gradient(closest-side,rgba(255,172,124,{0.30 * glow:.2f}),transparent);filter:blur(40px)"></div>
    <div style="position:absolute;left:26px;top:250px;opacity:{text_op:.2f}">
      <div class="serif" style="font-size:48px;letter-spacing:-1.4px;line-height:1">雾会散。</div>
      <div style="font-size:13px;color:{CREAM_3};margin-top:14px;font-weight:300">今天比昨天清醒一点</div>
    </div>
    <div style="position:absolute;left:214px;top:186px;width:158px;height:230px;border-radius:20px;overflow:hidden;
         opacity:{panel_op:.2f};transform:scale({panel_scale:.2f});transform-origin:center;
         box-shadow:0 26px 50px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.24);
         background:linear-gradient(148deg,rgba(255,250,244,.14),rgba(255,250,244,.05))">
      <div style="position:absolute;left:18px;top:20px;font-family:{MONO};font-size:10px;letter-spacing:1.8px;color:rgba(226,241,238,.68)">此刻</div>
      <div class="serif" style="position:absolute;left:18px;top:36px;font-size:30px;letter-spacing:-.6px">偏涩</div>
      <div style="position:absolute;left:18px;top:92px;font-family:{MONO};font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.62)">记忆</div>
      <div style="position:absolute;left:18px;top:106px;font-family:{MONO};font-size:16px">58–72</div>
      <div style="position:absolute;left:18px;top:142px;font-family:{MONO};font-size:10px;letter-spacing:1.6px;color:rgba(226,241,238,.62)">注意</div>
      <div style="position:absolute;left:18px;top:156px;font-family:{MONO};font-size:16px">46–61</div>
    </div>
    <div class="mono" style="position:absolute;left:26px;top:576px;font-size:11px;letter-spacing:1.9px;color:rgba(226,241,238,.72)">{label}</div>
  </div>
  <div style="position:absolute;left:{x}px;top:892px;width:402px">
    <div class="mono" style="font-size:11px;letter-spacing:2.0px;color:rgba(226,241,238,.68)">{t}</div>
    <div style="font-size:13px;color:rgba(242,236,222,.80);margin-top:8px;font-weight:300;line-height:1.6">{cap}</div>
  </div>"""


def page3():
    return f"""
<section class="page" style="background:#0B0A0C">
  <div class="glow" style="left:-200px;top:-260px;width:1100px;height:900px;background:radial-gradient(closest-side,rgba(255,158,110,.10),transparent)"></div>
  <div class="dust">{DUST}</div>
  <div class="serif" style="position:absolute;left:84px;top:92px;font-size:82px;letter-spacing:-2.5px">开灯</div>
  <div style="position:absolute;left:88px;top:190px;font-size:17px;color:{CREAM_3};font-weight:300">
    620 毫秒。雾退一层，光进来一点，然后你才开始。
  </div>
  <div class="mono" style="position:absolute;left:1188px;top:110px;font-size:10px;letter-spacing:2.6px;color:rgba(226,241,238,.54);text-align:right">
    过场 · 仅在进入训练前播放一次<br>reduced-motion 时降为 120ms 淡入
  </div>
  {frame(84, "0 ms", 0.0, 0.68, 0.98, 0.62, "未开灯 · 准备中", "画面是灰的，面板没有光。用户此刻在等。")}
  {frame(522, "300 ms", 0.55, 0.88, 1.00, 0.88, "光在扩", "左上光池半径长到 70%，面板折射出背后的光。")}
  {frame(960, "620 ms", 1.0, 1.0, 1.02, 1.0, "落定", "文字连同呼吸带稳定，第一题可交互。")}
  <div class="mono" style="position:absolute;left:84px;top:978px;font-size:11px;letter-spacing:2.2px;color:rgba(226,241,238,.50)">
    只动 transform 与 opacity · 不阻断开场计时 · 首题出现前 0 帧抖动
  </div>
</section>"""



def page4():
    def card(px, py, level, label, cap):
        if level == 0:
            inner = f"""
      <div style="position:absolute;left:46px;top:96px;width:308px;height:372px;border-radius:30px;
           background:rgba(255,250,244,.02)">
        <div style="position:absolute;left:0;top:0;width:308px;height:190px;background:linear-gradient(180deg,rgba(9,8,11,.60),rgba(9,8,11,.18) 62%,transparent)"></div>\n        <div class="serif" style="position:absolute;left:26px;top:26px;font-size:34px;letter-spacing:-.8px">偏涩</div>
        <div class="mono" style="position:absolute;left:26px;top:92px;font-size:14px;color:rgba(242,236,222,.86)">58–72</div>
      </div>"""
        elif level == 1:
            inner = f"""
      <div style="position:absolute;left:46px;top:96px;width:308px;height:372px;border-radius:30px;overflow:hidden;
           background:rgba(255,250,244,.09);backdrop-filter:blur(11px) saturate(1.1);
           box-shadow:inset 0 1px 0 rgba(255,255,255,.18)">
        <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-566px;top:-276px;width:1440px;height:1024px;
             filter:blur(11px) saturate(1.1);opacity:.55">
        <div style="position:absolute;left:0;top:0;width:308px;height:190px;background:linear-gradient(180deg,rgba(9,8,11,.60),rgba(9,8,11,.18) 62%,transparent)"></div>\n        <div class="serif" style="position:absolute;left:26px;top:26px;font-size:34px;letter-spacing:-.8px">偏涩</div>
        <div class="mono" style="position:absolute;left:26px;top:92px;font-size:14px;color:rgba(242,236,222,.86)">58–72</div>
      </div>"""
        else:
            inner = f"""
      <div style="position:absolute;left:46px;top:96px;width:308px;height:372px;border-radius:30px;overflow:hidden;
           box-shadow:0 30px 60px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.26),
             inset 0 -50px 70px rgba(8,10,12,.22)">
        <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-566px;top:-276px;width:1440px;height:1024px;
             filter:blur(26px) saturate(1.26) brightness(1.05);opacity:.52;transform:scale(1.04)">
        <div style="position:absolute;inset:0;background:linear-gradient(148deg,rgba(255,250,244,.14),rgba(255,250,244,.045) 46%,rgba(255,250,244,.09))"></div>
        <div style="position:absolute;left:0;top:0;width:100%;height:1px;
             background:linear-gradient(90deg,rgba(255,255,255,.06),rgba(255,255,255,.62) 20%,rgba(255,255,255,.12) 64%,transparent)"></div>
        <div style="position:absolute;left:0;top:0;height:100%;width:1px;
             background:linear-gradient(180deg,rgba(255,255,255,.44),rgba(255,255,255,.06) 48%,transparent)"></div>
        <div style="position:absolute;right:0;bottom:0;width:62%;height:1px;
             background:linear-gradient(90deg,transparent,rgba(150,214,204,.32))"></div>
        <div style="position:absolute;left:0;top:0;width:308px;height:190px;background:linear-gradient(180deg,rgba(9,8,11,.60),rgba(9,8,11,.18) 62%,transparent)"></div>\n        <div class="serif" style="position:absolute;left:26px;top:26px;font-size:34px;letter-spacing:-.8px">偏涩</div>
        <div class="mono" style="position:absolute;left:26px;top:92px;font-size:14px;color:rgba(242,236,222,.9)">58–72</div>
      </div>"""
        return f"""
  <div style="position:absolute;left:{px}px;top:232px;width:400px;height:560px;border-radius:26px;overflow:hidden;
       box-shadow:0 30px 70px rgba(0,0,0,.36)">
    <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-520px;top:-180px;width:1440px;height:1024px">
    <div style="position:absolute;inset:0;background:rgba(10,9,12,.10)"></div>
    {inner}
  </div>
  <div style="position:absolute;left:{px}px;top:816px;width:400px">
    <div class="mono" style="font-size:11px;letter-spacing:2.2px;color:rgba(226,241,238,.62)">{label}</div>
    <div style="font-size:13.5px;color:rgba(242,236,222,.84);margin-top:9px;font-weight:300;line-height:1.6">{cap}</div>
  </div>"""

    return f"""
<section class="page" style="background:#0C0B0E">
  <div class="glow" style="left:520px;top:-320px;width:1200px;height:900px;background:radial-gradient(closest-side,rgba(255,158,110,.09),transparent)"></div>
  <div class="serif" style="position:absolute;left:84px;top:84px;font-size:58px;letter-spacing:-1.6px">玻璃不是盒子</div>
  <div style="position:absolute;left:88px;top:172px;font-size:15.5px;color:rgba(242,236,222,.82);font-weight:300">
    同一张照片、同一个位置，只改折射强度。左到右：没有、模糊、折射。
  </div>
  {card(84, 232, 0, "0 层 · 直接压字", "文字贴在照片上。最清楚，也最像贴纸。")}
  {card(522, 232, 1, "1 层 · 只做模糊", "模糊抹平了边缘，卡也跟着糊掉了。")}
  {card(960, 232, 2, "3 层 · 折射", "光被折进卡里，边缘只剩受光的一条。")}
  <div class="mono" style="position:absolute;left:84px;top:944px;font-size:11px;letter-spacing:2.1px;color:rgba(226,241,238,.42)">
    实现口径：backdrop-filter blur 26px + 同源背景对齐缩放 1.04 + 1px 受光边（上 / 左）+ 右下青边
  </div>
</section>"""


def main():
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>回神 Resnap · 风格 C2 · 呼吸版</title><style>{BASE_CSS}</style></head><body>
{page1()}{page2()}{page3()}{page4()}
</body></html>"""
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print("wrote", OUT_HTML, len(html.encode()) // 1024, "KB")


if __name__ == "__main__":
    main()