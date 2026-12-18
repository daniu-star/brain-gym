# -*- coding: utf-8 -*-
"""F11 内容后台 + S1–S4 系统态。"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from build_rest import write, INK, INK2, INK3, LINE, PAPER, RAISE, VERM, GLOW, LIME, MOSS, CREAM, CREAM2, CREAM3, MONO, SANS, page

# ---------------------------------------------------------------- 18 内容后台
rows = [("空间位置 n-back", "工作记忆", "v3", "启用", "平行卷 4 / 4", "灰度 100%"),
        ("面孔-名字 PAL", "情景记忆", "v2", "启用", "平行卷 5 / 6", "灰度 100%"),
        ("SART 抗干扰", "注意控制", "v3", "启用", "平行卷 3 / 3", "灰度 40%"),
        ("任务切换 CSI", "认知灵活", "v2", "草稿", "平行卷 2 / 4", "未发布"),
        ("符号替换 SDMT", "加工速度", "v1", "停用", "平行卷 0 / 6", "—")]
trs=""
for n,dom,ver,st,vol,g in rows:
    col = {"启用": MOSS, "草稿": INK3, "停用": VERM}[st]
    trs += f'''<div style="display:flex;align-items:center;gap:16px;padding:13px 0;border-bottom:1px solid {LINE}">
 <span style="font-size:13px;color:{INK};width:190px">{n}</span>
 <span style="font-size:12px;color:{INK3};width:96px">{dom}</span>
 <span class="mono" style="font-size:11px;color:{INK2};width:44px">{ver}</span>
 <span class="pill" style="height:24px;padding:0 10px;border:1px solid {col};width:56px;justify-content:center"><span style="font-size:10px;color:{col}">{st}</span></span>
 <span class="mono" style="font-size:11px;color:{INK2};width:96px">{vol}</span>
 <span class="mono" style="font-size:11px;color:{INK3};width:76px">{g}</span>
 <span style="margin-left:auto;font-size:11px;color:{INK3}">编辑 · 复制 · 下架</span></div>'''

body18 = f'''<div style="position:absolute;left:0;top:0;width:200px;height:1024px;background:{INK}"></div>
<div style="position:absolute;left:24px;top:36px"><span class="serif" style="font-size:20px;color:{CREAM}">回神</span>
 <div class="mono" style="font-size:9px;letter-spacing:.22em;color:{CREAM3};margin-top:6px">内部后台</div></div>'''
for i, (t, on) in enumerate([("模块", 1), ("平行卷", 0), ("实验", 0), ("用户", 0), ("埋点", 0)]):
    body18 += f'''<div style="position:absolute;left:20px;top:{132+i*44}px;width:160px;height:34px;border-radius:9px;
 background:{"rgba(239,233,220,.10)" if on else "transparent"};display:flex;align-items:center;padding:0 12px">
 <span style="font-size:12px;color:{CREAM if on else CREAM3}">{t}</span></div>'''
body18 += f'''<div style="position:absolute;left:248px;top:44px;width:1100px">
 <div style="display:flex;justify-content:space-between;align-items:baseline">
  <span class="serif" style="font-size:32px;color:{INK}">模块</span>
  <span class="mono" style="font-size:11px;color:{INK3}">12 个模块 · 4 个梯度</span></div>
 <div style="margin-top:22px;display:flex;align-items:center;gap:24px;padding-bottom:12px;border-bottom:1px solid {INK}">
  <span class="mono" style="font-size:10px;letter-spacing:.16em;color:{INK3};width:190px">名称</span>
  <span class="mono" style="font-size:10px;letter-spacing:.16em;color:{INK3};width:96px">维度</span>
  <span class="mono" style="font-size:10px;letter-spacing:.16em;color:{INK3};width:44px">版本</span>
  <span class="mono" style="font-size:10px;letter-spacing:.16em;color:{INK3};width:56px">状态</span>
  <span class="mono" style="font-size:10px;letter-spacing:.16em;color:{INK3};width:96px">平行卷</span>
  <span class="mono" style="font-size:10px;letter-spacing:.16em;color:{INK3};width:76px">灰度</span></div>
 {trs}
 <div style="margin-top:26px;display:flex;gap:18px">
  <div class="card" style="flex:1;padding:20px 22px">
   <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">平行卷轮换</div>
   <div style="margin-top:12px;display:flex;gap:6px">'''
for i in range(6):
    body18 += f'<div style="flex:1;height:34px;border-radius:7px;background:{VERM if i<4 else "#EDE7DA"};opacity:{1 if i<4 else .7}"></div>'
body18 += f'''</div><div style="margin-top:10px;font-size:11px;color:{INK3}">已用 4 / 6，剩 2 套；低于 1 套自动告警</div></div>
  <div class="card" style="flex:1;padding:20px 22px">
   <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">灰度</div>
   <div style="margin-top:14px;height:8px;border-radius:4px;background:#EDE7DA;position:relative">
    <div style="position:absolute;left:0;top:0;height:8px;width:40%;border-radius:4px;background:{VERM}"></div>
    <div style="position:absolute;left:40%;top:-4px;width:2px;height:16px;background:{INK}"></div></div>
   <div style="margin-top:10px;font-size:11px;color:{INK2}">当前 40% · 打开实验后按用户 ID 取模</div></div>
  <div class="card" style="flex:1;padding:20px 22px">
   <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">上线检查</div>
   <div style="margin-top:12px;font-size:11px;line-height:1.9;color:{INK2}">✓ 18 题种子已复核<br>✓ 序列哈希可复算<br>✓ 三条变异路线已标注</div></div></div>
 <div style="margin-top:22px;font-size:11px;color:{INK3}">改题只动内容，不动算法。任何一次改动都会生成新版本号，旧数据按旧版本解释。</div></div>'''
write("18-admin.html", page(1440, 1024, RAISE, body18))

# ---------------------------------------------------------------- 19 系统态
def state_card(x, title, tag, inner, tone):
    return f'''<div style="position:absolute;left:{x}px;top:0;width:300px;height:430px;border-radius:18px;background:{RAISE};border:1px solid {LINE};overflow:hidden">
 <div style="padding:16px 18px;border-bottom:1px solid {LINE};display:flex;justify-content:space-between;align-items:baseline">
  <span style="font-size:13px;color:{INK}">{title}</span>
  <span class="mono" style="font-size:9px;letter-spacing:.14em;color:{tone}">{tag}</span></div>
 <div style="padding:18px">{inner}</div></div>'''

empty = f'''<div style="display:flex;flex-direction:column;align-items:center;padding-top:48px">
 <div style="width:64px;height:64px;border-radius:32px;border:1px dashed #CFC7B6"></div>
 <div style="margin-top:18px;font-size:14px;color:{INK}">还没有记录</div>
 <div style="margin-top:8px;font-size:11px;color:{INK3};text-align:center;line-height:1.7">做完第一次训练，这里就有东西了</div>
 <div class="pill" style="margin-top:20px;height:40px;padding:0 20px;background:{VERM}"><span style="font-size:12px;color:{CREAM}">开始第一次</span></div></div>'''

skel = f'''<div style="padding-top:10px">'''
for w, h in [(120, 10), (200, 40), (260, 8), (260, 8), (180, 8), (260, 8)]:
    skel += f'<div style="width:{w}px;height:{h}px;border-radius:{4 if h<14 else 8}px;background:#E9E2D4;margin-bottom:{14 if h>20 else 10}px"></div>'
skel += f'''<div style="margin-top:16px;font-size:11px;color:{INK3}">骨架屏不用 shimmer：纸面上流动的高光最容易显假</div></div>'''

err = f'''<div style="padding-top:26px">
 <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{VERM}">错误 500</div>
 <div style="margin-top:14px;font-size:16px;color:{INK};line-height:1.5">分数没算出来。</div>
 <div style="margin-top:10px;font-size:11px;color:{INK3};line-height:1.8">这次的作答已保存，不会丢。稍后重试即可。</div>
 <div style="margin-top:18px;display:flex;gap:8px">
  <div class="pill" style="height:36px;padding:0 16px;background:{INK}"><span style="font-size:11px;color:{CREAM}">重试</span></div>
  <div class="pill" style="height:36px;padding:0 14px;border:1px solid {LINE}"><span style="font-size:11px;color:{INK2}">稍后</span></div></div>
 <div style="margin-top:18px;padding:12px 14px;border-radius:10px;background:rgba(63,101,80,.10);font-size:11px;color:{MOSS}">已自动重试 2 次</div></div>'''

off = f'''<div style="padding-top:22px">
 <div class="mono" style="font-size:10px;letter-spacing:.18em;color:{INK3}">离线</div>
 <div style="margin-top:14px;font-size:16px;color:{INK};line-height:1.5">你在没网的地方。</div>
 <div style="margin-top:10px;font-size:11px;color:{INK3};line-height:1.8">今天这次可以先做，联网后自动上传。</div>
 <div style="margin-top:16px;border-radius:12px;border:1px solid {LINE};padding:12px 14px">
  <div style="display:flex;justify-content:space-between;font-size:11px;color:{INK2}"><span>待同步</span><span class="mono">3 条</span></div>
  <div style="height:6px;border-radius:3px;background:#EDE7DA;margin-top:10px;position:relative">
   <div style="position:absolute;left:0;top:0;height:6px;width:66%;border-radius:3px;background:{MOSS}"></div></div></div>
 <div class="pill" style="margin-top:16px;height:36px;padding:0 16px;background:{VERM}"><span style="font-size:11px;color:{CREAM}">先做今天的</span></div></div>'''

body19 = f'''<div style="position:absolute;left:88px;top:52px;display:flex;justify-content:space-between;width:1264px;align-items:baseline">
 <span class="serif" style="font-size:22px;color:{INK}">回神</span>
 <span class="mono" style="font-size:11px;letter-spacing:.2em;color:{INK3}">系统态 · 四种</span></div>
<div style="position:absolute;left:88px;top:118px;width:700px">
 <div class="serif" style="font-size:52px;line-height:1.06;color:{INK}">坏了也别把人吓跑。</div>
 <div style="margin-top:14px;font-size:14px;line-height:1.85;color:{INK2};width:560px">四种系统态，每一张都要回答「我的东西还在不在」。</div></div>
<div style="position:absolute;left:88px;top:400px;display:flex;gap:20px">
 {state_card(0,"空 · 还没有记录","EMPTY",empty,INK3)}
 {state_card(320,"骨架 · 加载中","SKELETON",skel,INK3)}
 {state_card(640,"错误 · 服务端 500","ERROR",err,VERM)}
 {state_card(960,"离线 · 弱网","OFFLINE",off,INK3)}</div>
<div style="position:absolute;left:88px;top:868px;width:1264px;display:flex;gap:24px;padding-top:18px;border-top:1px solid {LINE}">
 <div style="flex:1"><div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">三条共用规则</div>
  <div style="margin-top:8px;font-size:12px;line-height:1.85;color:{INK2}">① 先说「你的东西还在」，再说出了什么事<br>② 每个态只有一个主动作<br>③ 不用插图，不用「哎呀」</div></div>
 <div style="flex:1"><div class="mono" style="font-size:9px;letter-spacing:.16em;color:{INK3}">不做什么</div>
  <div style="margin-top:8px;font-size:12px;line-height:1.85;color:{INK2}">不弹全屏插画<br>不写「网络开小差了」<br>不把重试做成红色</div></div></div>'''
write("19-states.html", page(1440, 1024, PAPER, body19))
print("ok")
