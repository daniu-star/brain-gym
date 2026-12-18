"""生成三版风格确认稿 HTML（7 页：A×2 / B×2 / C×2 / 对比页）"""
import pathlib

ROOT = pathlib.Path("D:/健脑")
PDF = ROOT / "docs/design/pdf"
A = PDF / "assets"

tpl = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>回神 Resnap · 风格确认稿 v1</title>
<style>
@page{size:1440px 1024px;margin:0}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:"PingFang SC","Microsoft YaHei","Noto Sans SC",sans-serif;background:#fff;
 -webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{width:1440px;height:1024px;position:relative;overflow:hidden;page-break-after:always;break-after:page}
.serif{font-family:"Songti SC","SimSun","Noto Serif SC",serif;font-weight:700}
.mono{font-family:Consolas,"IBM Plex Mono",monospace;font-variant-numeric:tabular-nums;letter-spacing:.08em}
.tag{position:absolute;left:40px;bottom:28px;font-size:11px;letter-spacing:.24em;text-transform:uppercase}
.hl{position:absolute;height:6px;border-radius:3px;background:#D6F25F}

/* ---------- A 纸质日常 ---------- */
.vA{background:#F6F2E9;color:#171512}
.vA .glow{position:absolute;width:900px;height:760px;left:-220px;top:-240px;
 background:radial-gradient(circle at center,rgba(255,143,90,.26) 0%,rgba(255,143,90,.09) 42%,rgba(255,143,90,0) 70%)}
.vA nav{position:absolute;left:88px;right:88px;top:44px;height:52px;display:flex;align-items:center}
.vA .brand{font-size:23px;letter-spacing:.02em}
.vA .brand em{font-style:normal;font-size:10px;letter-spacing:.34em;margin-left:12px;color:#726D60}
.vA .links{margin-left:96px;display:flex;gap:38px;font-size:14px;color:#726D60}
.vA .navr{margin-left:auto;display:flex;align-items:center;gap:26px;font-size:14px;color:#5A554B}
.vA .navbtn{background:#B0491D;color:#fff;padding:0 24px;height:44px;line-height:44px;border-radius:999px;font-size:14px}
.vA h1{position:absolute;left:88px;top:172px;font-size:78px;line-height:1.06;letter-spacing:-.02em}
.vA .sub{position:absolute;left:88px;top:436px;width:470px;font-size:19px;line-height:1.75;color:#5A554B}
.vA .cta{position:absolute;left:88px;top:556px;display:flex;align-items:center;gap:28px}
.vA .btn{background:#B0491D;color:#fff;height:64px;line-height:64px;padding:0 36px;border-radius:999px;font-size:19px}
.vA .link{font-size:16px;color:#5A554B;border-bottom:1px solid #C9C2B2;padding-bottom:3px}
.vA .facts{position:absolute;left:88px;top:682px;display:flex;gap:56px;font-size:12px;color:#726D60}
.vA .photo{position:absolute;left:768px;top:120px;width:584px;height:404px;border-radius:18px;overflow:hidden;
 box-shadow:0 24px 48px rgba(23,21,18,.10)}
.vA .photo img{width:100%;height:100%;object-fit:cover;display:block}
.vA .chip{position:absolute;left:768px;top:452px;width:340px;padding:26px 28px;border-radius:18px;
 background:rgba(255,252,246,.86);box-shadow:0 18px 40px rgba(23,21,18,.10)}
.vA .chip .st{font-size:44px}
.vA .chip .ex{font-size:14px;color:#5A554B;margin-top:8px}
.vA .load{display:flex;gap:5px;margin-top:16px}
.vA .load i{display:block;width:34px;height:6px;border-radius:3px;background:#E6DFD0}
.vA .load i.on{background:#B0491D}
.vA .band{position:absolute;left:88px;right:88px;top:772px;border-top:1px solid #DFD8C8;padding-top:26px;
 display:flex;gap:0}
.vA .ev{flex:1;padding-right:40px}
.vA .ev .k{font-size:12px;color:#726D60;letter-spacing:.06em}
.vA .ev .v{font-size:26px;margin-top:10px}
.vA .ev .d{font-size:13px;color:#5A554B;margin-top:8px}

/* ---------- B 编辑排版 ---------- */
.vB{background:#FCFBF7;color:#16150F}
.vB .rule{position:absolute;left:88px;right:88px;height:1px;background:#DED9CD}
.vB h1{position:absolute;left:88px;top:150px;font-size:96px;line-height:1.0;letter-spacing:-.03em}
.vB .lead{position:absolute;left:88px;top:596px;width:560px;font-size:17px;line-height:1.8;color:#5A554B}
.vB .photo{position:absolute;left:1040px;top:120px;width:312px;height:208px;overflow:hidden}
.vB .photo img{width:100%;height:100%;object-fit:cover;display:block;filter:grayscale(1) contrast(.92)}
.vB .meta{position:absolute;left:1040px;top:352px;width:312px}
.vB .meta .row{display:flex;justify-content:space-between;padding:12px 0;border-bottom:1px solid #DED9CD;font-size:13px;color:#5A554B}
.vB .meta .row b{font-weight:400;color:#16150F}
.vB .band{position:absolute;left:88px;right:88px;top:760px;border-top:1px solid #DED9CD;padding-top:30px;display:flex;gap:90px}
.vB .ev .k{font-size:11px;letter-spacing:.2em;color:#726D60}
.vB .ev .v{font-size:30px;margin-top:14px}
.vB .cta{position:absolute;left:88px;top:900px;font-size:19px;border-bottom:2px solid #16150F;padding-bottom:6px}
.vB .mark{position:absolute;left:646px;top:308px;width:180px;height:14px;background:#D6F25F;opacity:.85;transform:rotate(-1.2deg)}

/* ---------- C 夜光实验 ---------- */
.vC{background:#0E0D10;color:#EFE9DC}
.vC .bg{position:absolute;inset:0}
.vC .bg img{width:100%;height:100%;object-fit:cover;display:block;opacity:.86}
.vC .vig{position:absolute;inset:0;background:
 radial-gradient(720px 520px at 26% 22%,rgba(255,143,90,.22),rgba(255,143,90,0) 62%),
 radial-gradient(680px 640px at 78% 88%,rgba(46,122,111,.24),rgba(46,122,111,0) 66%),
 linear-gradient(180deg,rgba(14,13,16,.34),rgba(14,13,16,.72))}
.vC nav{position:absolute;left:64px;right:64px;top:40px;display:flex;align-items:center;font-size:12px;color:rgba(239,233,220,.72)}
.vC .brand{font-size:20px;color:#EFE9DC;letter-spacing:.04em}
.vC .brand em{font-style:normal;font-size:10px;letter-spacing:.32em;margin-left:12px;color:rgba(239,233,220,.5)}
.vC .navr{margin-left:auto;display:flex;gap:30px}
.vC h1{position:absolute;left:96px;top:286px;font-size:172px;line-height:.98;letter-spacing:-.04em}
.vC .hl{left:100px;top:520px;width:250px;opacity:.92}
.vC .sub{position:absolute;left:100px;top:568px;width:520px;font-size:20px;line-height:1.8;color:rgba(239,233,220,.78)}
.vC .cta{position:absolute;left:96px;top:686px;display:flex;align-items:center;gap:26px}
.vC .btn{background:#FF8F5A;color:#121114;height:68px;line-height:68px;padding:0 40px;border-radius:999px;font-size:20px}
.vC .link{font-size:15px;color:rgba(239,233,220,.7);border-bottom:1px solid rgba(239,233,220,.3);padding-bottom:3px}
.vC .facts{position:absolute;left:96px;top:812px;display:flex;gap:44px;font-size:11px;color:rgba(239,233,220,.5);letter-spacing:.1em}
.vC .glass{position:absolute;left:892px;top:186px;width:412px;padding:38px 36px 32px;border-radius:26px;
 background:rgba(255,250,244,.12);border:1px solid rgba(255,255,255,.20);backdrop-filter:blur(20px) saturate(1.2);
 -webkit-backdrop-filter:blur(20px) saturate(1.2);box-shadow:0 30px 60px rgba(0,0,0,.35)}
.vC .glass .st{font-size:62px}
.vC .glass .ex{font-size:14px;color:rgba(239,233,220,.72);margin-top:10px}
.vC .load{display:flex;gap:5px;margin-top:18px}
.vC .load i{display:block;width:30px;height:6px;border-radius:3px;background:rgba(239,233,220,.18)}
.vC .load i.on{background:#FF8F5A}
.vC .dims{margin-top:26px;border-top:1px solid rgba(239,233,220,.16);padding-top:18px}
.vC .dim{display:flex;align-items:center;font-size:13px;padding:9px 0;color:rgba(239,233,220,.8)}
.vC .dim span{width:96px}
.vC .dim b{margin-left:auto;font-weight:400;color:#EFE9DC}
.vC .dim .rail{width:150px;height:4px;border-radius:2px;background:rgba(239,233,220,.16);margin-left:18px;position:relative}
.vC .dim .rail i{position:absolute;top:-3px;width:10px;height:10px;border-radius:50%;background:#FF8F5A}
.vC .sm{font-size:11px}

/* ---------- A/C 第二页共用 ---------- */
.today{position:absolute;inset:0}
.today .ph{position:absolute;left:0;top:0;width:560px;height:1024px}
.today .ph img{width:100%;height:100%;object-fit:cover;display:block}
.today .scrim{position:absolute;left:0;top:0;width:560px;height:1024px}
.today .topbar{position:absolute;left:88px;right:88px;top:44px;display:flex;align-items:center;font-size:13px}
.today .topr{margin-left:auto;display:flex;gap:24px}
.today .st{position:absolute;left:96px;top:392px;font-size:120px;line-height:1}
.today .ex{position:absolute;left:100px;top:536px;width:420px;font-size:19px;line-height:1.7}
.today .load{position:absolute;left:100px;top:640px;display:flex;gap:6px}
.today .load i{display:block;width:40px;height:7px;border-radius:4px}
.today .btn2{position:absolute;left:100px;top:714px;height:66px;line-height:66px;padding:0 38px;border-radius:999px;font-size:19px}
.today .right{position:absolute;left:640px;top:44px;width:712px}
.today .h2{font-size:15px;color:#726D60;letter-spacing:.1em;margin-bottom:18px}
.today .card{width:712px;border-radius:18px;padding:26px 28px;margin-bottom:18px}
.today .card h4{font-size:22px;font-weight:400;margin-bottom:8px}
.today .card p{font-size:13px;line-height:1.7}
.today .dims{margin-top:14px}
.today .dim{display:flex;align-items:center;font-size:13px;padding:8px 0}
.today .dim span{width:110px}
.today .dim .rail{flex:1;height:5px;border-radius:3px;background:#E6DFD0;margin:0 18px;position:relative}
.today .dim .rail i{position:absolute;top:-3px;width:11px;height:11px;border-radius:50%;background:#171512}
.today .dim b{width:74px;text-align:right;font-weight:400}

/* C2 专用 */
.vC .c2 .ph{width:560px}
.vC .c2 .st{color:#EFE9DC}
.vC .c2 .right{left:620px;width:756px}
.vC .c2 .card{background:rgba(255,250,244,.10);border:1px solid rgba(255,255,255,.16);color:#EFE9DC}
.vC .c2 .h2{color:rgba(239,233,220,.55)}
.vC .c2 .dim{color:rgba(239,233,220,.8)}
.vC .c2 .dim .rail{background:rgba(239,233,220,.16)}
.vC .c2 .dim .rail i{background:#D6F25F}

/* ---------- 对比页 ---------- */
.vX{background:#FFFFFF;color:#16150F;padding:80px 88px}
.vX h2{font-size:44px}
.vX .sub{font-size:15px;color:#5A554B;margin-top:14px}
.vX table{width:100%;margin-top:44px;border-collapse:collapse;font-size:14px}
.vX th{text-align:left;font-weight:400;font-size:12px;letter-spacing:.16em;color:#726D60;padding:0 0 14px;border-bottom:1px solid #16150F}
.vX td{padding:16px 12px 16px 0;border-bottom:1px solid #E5E1D6;vertical-align:top;line-height:1.65}
.vX td.k{width:150px;color:#726D60}
.vX .sw{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:6px;vertical-align:-2px}
.vX .rec{margin-top:40px;padding:26px 30px;background:#F6F2E9;border-radius:14px;font-size:15px;line-height:1.85}
</style></head><body>

<!-- ========== A1 落地 ========== -->
<section class="page vA">
 <div class="glow"></div>
 <nav><div class="brand serif">回神<em>RESNAP</em></div>
  <div class="links"><span>测一次</span><span>它怎么算</span><span>证据</span><span>定价</span></div>
  <div class="navr"><span>登录</span><span class="navbtn">免费测一次</span></div>
 </nav>
 <h1 class="serif">不承诺变聪明。<br>只承诺今天<br>比昨天清醒一点。</h1>
 <div class="sub">四分钟。一次五维基线，一份今天的处方，一句它到底有没有用的解释。<br>不做医学诊断。</div>
 <div class="cta"><span class="btn">免费测一次 · 6 分钟</span><span class="link">看它怎么算的 →</span></div>
 <div class="facts mono"><span>五维基线 6 分钟</span><span>每日处方 4 分钟</span><span>免注册可测</span></div>
 <div class="photo"><img src="data:image/jpeg;base64,{{A1}}"></div>
 <div class="chip"><div class="st serif">偏涩</div><div class="ex">比平时钝一点。今天练短一点。</div>
   <div class="load"><i class="on"></i><i class="on"></i><i></i></div></div>
 <div class="band">
  <div class="ev"><div class="k mono">变聪明</div><div class="v serif">不说。</div><div class="d">没有证据的承诺，一句也不给。</div></div>
  <div class="ev"><div class="k mono">练两周见效</div><div class="v serif">待证。</div><div class="d">我们在做对照实验，结果出来再讲。</div></div>
  <div class="ev"><div class="k mono">熬夜后更清醒</div><div class="v serif">有据。</div><div class="d">睡眠与当日表现的关系，我们测到了。</div></div>
 </div>
 <div class="tag mono">版本 A · 纸质日常 · 1440×1024</div>
</section>

<!-- ========== A2 今天 ========== -->
<section class="page vA">
 <div class="today">
  <div class="ph"><img src="data:image/jpeg;base64,{{A2}}"></div>
  <div class="scrim" style="background:linear-gradient(180deg,rgba(18,17,20,.52) 0%,rgba(18,17,20,.12) 26%,rgba(18,17,20,.34) 52%,rgba(18,17,20,.80) 88%)"></div>
  <div class="topbar" style="color:#F2ECDE"><span class="serif" style="font-size:18px">回神</span><span class="topr mono" style="color:rgba(242,236,222,.7)"><span>周四 · 14:10</span><span>本周 3/3</span></span></div>
  <div class="st serif" style="color:#F2ECDE">偏涩</div>
  <div class="ex" style="color:rgba(242,236,222,.82)">比平时钝一点。今天练短一点，先补 30 分钟觉。</div>
  <div class="load"><i style="background:#FF8F5A"></i><i style="background:#FF8F5A"></i><i style="background:rgba(242,236,222,.28)"></i></div>
  <div class="btn2" style="background:#FF8F5A;color:#121114">开始今日训练 · 3 分钟</div>
  <div class="right">
   <div class="h2 mono">今日处方 · 三件事</div>
   <div class="card" style="background:rgba(255,252,246,.92);box-shadow:0 18px 40px rgba(23,21,18,.10)">
     <h4 class="serif">工作记忆 · n=2</h4><p style="color:#5A554B">24 试次 · 约 80 秒 · 目标正确率 80%</p></div>
   <div class="card" style="background:rgba(255,252,246,.92);box-shadow:0 18px 40px rgba(23,21,18,.10)">
     <h4 class="serif">注意控制 · SART</h4><p style="color:#5A554B">60 试次 · 约 70 秒 · 抑制反应</p></div>
   <div class="card" style="background:rgba(23,21,18,.92);color:#EFE9DC">
     <h4 class="serif">恢复 · 呼吸 90 秒</h4><p style="color:rgba(239,233,220,.66)">今天状态偏低，加一段恢复</p></div>
   <div class="dims">
    <div class="h2 mono" style="margin-top:22px">五维 · 区间</div>
    <div class="dim"><span>工作记忆</span><div class="rail"><i style="left:62%"></i></div><b class="mono">58–72</b></div>
    <div class="dim"><span>注意控制</span><div class="rail"><i style="left:44%"></i></div><b class="mono">46–61</b></div>
    <div class="dim"><span>加工速度</span><div class="rail"><i style="left:52%"></i></div><b class="mono">57–67</b></div>
    <div class="dim"><span>认知灵活</span><div class="rail"><i style="left:36%"></i></div><b class="mono">42–49</b></div>
    <div class="dim"><span>情景记忆</span><div class="rail"><i style="left:41%"></i></div><b class="mono">47–54</b></div>
   </div>
  </div>
 </div>
 <div class="tag mono" style="color:rgba(242,236,222,.5)">版本 A · 纸质日常 · 今天</div>
</section>

<!-- ========== B1 落地 ========== -->
<section class="page vB">
 <div class="rule" style="top:104px"></div>
 <div class="mono" style="position:absolute;left:88px;top:44px;font-size:11px;letter-spacing:.22em;color:#726D60">RESNAP · 回神 · 四分钟</div>
 <div class="mono" style="position:absolute;right:88px;top:44px;font-size:11px;letter-spacing:.22em;color:#726D60">不用注册也能测</div>
 <h1 class="serif">不承诺<br>变聪明。<br>只承诺今天<br>比昨天清醒。</h1>
 <div class="mark"></div>
 <div class="lead">一次五维基线，一份今天的处方，一句它到底有没有用的解释。<br>不做医学诊断，不替代医生。</div>
 <div class="photo"><img src="data:image/jpeg;base64,{{B3}}"></div>
 <div class="meta">
  <div class="row"><span class="mono">状态</span><b class="serif" style="font-size:24px">偏涩</b></div>
  <div class="row"><span class="mono">睡眠</span><b class="mono">6.4 h</b></div>
  <div class="row"><span class="mono">五维区间</span><b class="mono">58–72</b></div>
  <div class="row"><span class="mono">今日</span><b class="mono">3 模块 · 4 分钟</b></div>
 </div>
 <div class="band">
  <div class="ev"><div class="k mono">变聪明</div><div class="v serif">不说。</div></div>
  <div class="ev"><div class="k mono">练两周见效</div><div class="v serif">待证。</div></div>
  <div class="ev"><div class="k mono">熬夜后更清醒</div><div class="v serif">有据。</div></div>
 </div>
 <div class="cta">免费测一次，6 分钟 →</div>
 <div class="tag mono">版本 B · 编辑排版 · 1440×1024</div>
</section>

<!-- ========== B2 今天 ========== -->
<section class="page vB">
 <div class="rule" style="top:104px"></div>
 <div class="mono" style="position:absolute;left:88px;top:44px;font-size:11px;letter-spacing:.22em;color:#726D60">今天 · 周四 14:10 · 本周 3/3</div>
 <div class="mono" style="position:absolute;right:88px;top:44px;font-size:11px;letter-spacing:.22em;color:#726D60">回神 RESNAP</div>
 <div class="serif" style="position:absolute;left:88px;top:150px;font-size:132px;line-height:1">偏涩</div>
 <div style="position:absolute;left:92px;top:320px;font-size:19px;color:#5A554B;width:520px;line-height:1.8">比平时钝一点。今天练短一点，先补 30 分钟觉。<br>训练量已下调 30%。</div>
 <div class="rule" style="top:472px"></div>
 <div class="mono" style="position:absolute;left:88px;top:500px;font-size:11px;letter-spacing:.2em;color:#726D60">今日处方 · 三件事</div>
 <div style="position:absolute;left:88px;top:534px;width:660px">
  <div style="display:flex;padding:20px 0;border-bottom:1px solid #DED9CD"><span class="mono" style="width:52px;color:#726D60">01</span><div style="flex:1"><div class="serif" style="font-size:26px">工作记忆 · n=2</div><div style="font-size:13px;color:#5A554B;margin-top:6px">24 试次 · 约 80 秒</div></div><span class="mono" style="font-size:12px;color:#726D60">目标 80%</span></div>
  <div style="display:flex;padding:20px 0;border-bottom:1px solid #DED9CD"><span class="mono" style="width:52px;color:#726D60">02</span><div style="flex:1"><div class="serif" style="font-size:26px">注意控制 · SART</div><div style="font-size:13px;color:#5A554B;margin-top:6px">60 试次 · 约 70 秒</div></div><span class="mono" style="font-size:12px;color:#726D60">目标 80%</span></div>
  <div style="display:flex;padding:20px 0;border-bottom:1px solid #DED9CD"><span class="mono" style="width:52px;color:#726D60">03</span><div style="flex:1"><div class="serif" style="font-size:26px">恢复 · 呼吸 90 秒</div><div style="font-size:13px;color:#5A554B;margin-top:6px">状态偏低，加一段恢复</div></div><span class="mono" style="font-size:12px;color:#726D60">不算分</span></div>
 </div>
 <div style="position:absolute;left:88px;top:842px;font-size:22px;border-bottom:2px solid #16150F;padding-bottom:6px">开始今日训练 · 3 分钟 →</div>
 <div class="mono" style="position:absolute;left:1040px;top:500px;font-size:11px;letter-spacing:.2em;color:#726D60">五维 · 区间</div>
 <div class="meta" style="left:1040px;top:534px;width:312px"><div class="row"><span>工作记忆</span><b class="mono">58–72</b></div><div class="row"><span>注意控制</span><b class="mono">46–61</b></div><div class="row"><span>加工速度</span><b class="mono">57–67</b></div><div class="row"><span>认知灵活</span><b class="mono">42–49</b></div><div class="row"><span>情景记忆</span><b class="mono">47–54</b></div>
 </div>
 <div class="photo" style="left:1040px;top:150px;width:312px;height:208px"><img src="data:image/jpeg;base64,{{B1}}"></div>
 <div class="tag mono">版本 B · 编辑排版 · 今天</div>
</section>

<!-- ========== C1 落地 ========== -->
<section class="page vC">
 <div class="bg"><img src="data:image/jpeg;base64,{{C1}}"></div>
 <div class="vig"></div>
 <nav><div class="brand serif">回神<em>RESNAP</em></div>
  <div class="navr mono"><span>测一次</span><span>证据</span><span>定价</span><span>登录</span></div></nav>
 <h1 class="serif">雾会散。</h1>
 <div class="hl"></div>
 <div class="sub">每天四分钟，把脑子还给自己。<br>不承诺变聪明，只承诺今天比昨天清醒一点。</div>
 <div class="cta"><span class="btn">免费测一次 · 6 分钟</span><span class="link">看它怎么算的 →</span></div>
 <div class="facts mono"><span>五维基线</span><span>每日处方</span><span>不做医学诊断</span></div>
 <div class="glass">
  <div class="st serif">偏涩</div>
  <div class="ex">比平时钝一点。今天练短一点。</div>
  <div class="load"><i class="on"></i><i class="on"></i><i></i></div>
  <div class="dims">
   <div class="dim"><span>工作记忆</span><div class="rail"><i style="left:62%"></i></div><b class="mono">58–72</b></div>
   <div class="dim"><span>注意控制</span><div class="rail"><i style="left:44%"></i></div><b class="mono">46–61</b></div>
   <div class="dim"><span>加工速度</span><div class="rail"><i style="left:52%"></i></div><b class="mono">57–67</b></div>
   <div class="dim"><span>认知灵活</span><div class="rail"><i style="left:36%"></i></div><b class="mono">42–49</b></div>
   <div class="dim"><span>情景记忆</span><div class="rail"><i style="left:41%"></i></div><b class="mono">47–54</b></div>
  </div>
 </div>
 <div class="tag mono" style="color:rgba(239,233,220,.45)">版本 C · 夜光实验 · 1440×1024</div>
</section>

<!-- ========== C2 今天 ========== -->
<section class="page vC">
 <div class="bg"><img src="data:image/jpeg;base64,{{C2}}"></div>
 <div class="vig"></div>
 <div class="today c2">
  <div class="scrim" style="background:linear-gradient(90deg,rgba(14,13,16,.15),rgba(14,13,16,.55) 78%,rgba(14,13,16,.92))"></div>
  <div class="topbar" style="color:rgba(239,233,220,.7)"><span class="serif" style="font-size:18px;color:#EFE9DC">回神</span><span class="topr mono"><span>周四 · 14:10</span><span>本周 3/3</span></span></div>
  <div class="st serif">偏涩</div>
  <div class="ex" style="color:rgba(239,233,220,.82)">比平时钝一点。今天练短一点。</div>
  <div class="load"><i style="background:#FF8F5A"></i><i style="background:#FF8F5A"></i><i style="background:rgba(239,233,220,.22)"></i></div>
  <div class="btn2" style="background:#FF8F5A;color:#121114">开始今日训练 · 3 分钟</div>
  <div class="right">
   <div class="h2 mono">今日处方 · 三件事</div>
   <div class="card" style="background:rgba(255,250,244,.12);border:1px solid rgba(255,255,255,.18);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px)">
     <h4 class="serif">工作记忆 · n=2</h4><p style="color:rgba(239,233,220,.66)">24 试次 · 约 80 秒 · 目标 80%</p></div>
   <div class="card" style="background:rgba(255,250,244,.12);border:1px solid rgba(255,255,255,.18);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px)">
     <h4 class="serif">注意控制 · SART</h4><p style="color:rgba(239,233,220,.66)">60 试次 · 约 70 秒 · 抑制反应</p></div>
   <div class="card" style="background:rgba(214,242,95,.14);border:1px solid rgba(214,242,95,.34)">
     <h4 class="serif">恢复 · 呼吸 90 秒</h4><p style="color:rgba(239,233,220,.7)">状态偏低，加一段恢复 · 不算分</p></div>
   <div class="dims">
    <div class="h2 mono" style="margin-top:22px">五维 · 区间</div>
    <div class="dim"><span>工作记忆</span><div class="rail"><i style="left:62%"></i></div><b class="mono">58–72</b></div>
    <div class="dim"><span>注意控制</span><div class="rail"><i style="left:44%"></i></div><b class="mono">46–61</b></div>
    <div class="dim"><span>加工速度</span><div class="rail"><i style="left:52%"></i></div><b class="mono">57–67</b></div>
    <div class="dim"><span>认知灵活</span><div class="rail"><i style="left:36%"></i></div><b class="mono">42–49</b></div>
    <div class="dim"><span>情景记忆</span><div class="rail"><i style="left:41%"></i></div><b class="mono">47–54</b></div>
   </div>
  </div>
 </div>
 <div class="tag mono" style="color:rgba(239,233,220,.45)">版本 C · 夜光实验 · 今天</div>
</section>

<!-- ========== 对比页 ========== -->
<section class="page vX">
 <h2 class="serif">三版风格 · 请确认</h2>
 <div class="sub">同一套信息，三种审美。差别只在“底色 / 字体 / 照片 / 材质 / 气质”，功能与文案一字不改。</div>
 <table>
  <tr><th>维度</th><th>版本 A · 纸质日常</th><th>版本 B · 编辑排版</th><th>版本 C · 夜光实验</th></tr>
  <tr><td class="k">底色</td>
    <td><span class="sw" style="background:#F6F2E9"></span>暖纸 #F6F2E9</td>
    <td><span class="sw" style="background:#FCFBF7"></span>近白纸 #FCFBF7</td>
    <td><span class="sw" style="background:#0E0D10"></span>夜底 #0E0D10</td></tr>
  <tr><td class="k">字体</td>
    <td>宋体标题 + 雅黑正文，标题 78px</td>
    <td>宋体超大标题 96px，四行断句，大量留白</td>
    <td>宋体 172px 单句 + 等宽数字，反差最大</td></tr>
  <tr><td class="k">照片</td>
    <td>真照片做右侧大图卡（暖色、有光）</td>
    <td>单张黑白小图，克制、像杂志插图</td>
    <td>整幅暗调照片做背景，光晕压在照片上</td></tr>
  <tr><td class="k">材质</td>
    <td>纸感 + 一层暖光，几乎不用玻璃</td>
    <td>无材质：只有 1px 细线、留白、记号笔</td>
    <td>玻璃卡 + 径向光晕 + 青柠点缀</td></tr>
  <tr><td class="k">气质</td>
    <td>温和、可信、像一本记录册</td>
    <td>冷静、编辑感、像一份报告</td>
    <td>年轻、有戏剧性、像夜间实验</td></tr>
  <tr><td class="k">风险</td>
    <td>容易显“素”，需要照片撑住</td>
    <td>信息密度低，第一天可能觉得“空”</td>
    <td>玻璃与暗色对训练页不可用（训练必须转纸面）</td></tr>
 </table>
 <div class="rec"><b>我的建议</b>：主用 <b>版本 A</b>（可信、耐看、能承载数据），把 <b>C 的夜光语言</b>只放进「落地首屏 / 结算 / 分享卡」三个时刻（也就是现在 v6 已经在做的事），<b>B 的排版纪律</b>（细线、留白、超大标题）吸收为 A 的落地页规则。<br>
 若你想“一眼记住”，选 C 做主视觉；若你想“敢说自己做不到什么”，选 A；若你想“像一份专业报告”，选 B。</div>
 <div class="tag mono">风格确认稿 v1 · 2026-12-04 · 请圈选一版</div>
</section>

</body></html>
"""


def main():
    html = tpl
    for key, fname in (("A1", "a1.b64"), ("A2", "a2.b64"), ("B1", "b1.b64"),
                       ("B3", "b3.b64"), ("C1", "c1.b64"), ("C2", "c2.b64")):
        html = html.replace("{{" + key + "}}", (A / fname).read_text().strip())
    (PDF / "style-pack.html").write_text(html, encoding="utf-8")
    kb = len(html.encode("utf-8")) // 1024
    left = html.count("{{")
    print("style-pack.html", kb, "KB; 未替换占位:", left)


if __name__ == "__main__":
    main()
