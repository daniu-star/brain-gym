# 04 · 前端组：去机械化 + 加层次的工程配方

口径：我不看图，只把 `_pack.md`、`_metrics.md` 的结论译成数值。`[复算]`＝重算现稿，`[模拟]`＝新配方叠加真实照片直方图后重算。

## 0 指标复算

重算 12 张 png：`L=0.2126R+0.7152G+0.0722B`，16 档、>1% 计一档 → 与发布值 7/10/13/8/5/7/6/14/6/15/11/6 一致 `[复算]`。正交边（sobel >2.0、方向比 3:1）均值 63.4%，换个阈值就差 5pp。

硬结论：**一档 = 16 个 L 单位**。11 阶要有 ≥11 个互不重叠的亮度段、每段 ≥1% 面积；04/11/14 只 5–6 阶，缺的是中间调与深调的大块面积，只加纹理不会动台阶。

## 1 六条配方

### ① 纸：三周期纤维 + 两层低频污渍 + 边缘压痕

`[复算]` `.paper-tex` 只有一层 3.5px 帘纹（base.css:91–95），1× 截图被采样成 7.0–7.2px 次级周期：14-settle 行向 FFT 主峰 3.5px 占高频能量 9.2%、次峰 2.34px 占 7.7%；04-evidence 三峰合计 20.6%。VLM 的"等距 6px 直线阵列"就是这处拍频。

整段替换 `base.css:89–98`：

```css
.paper-tex{ /* 三层皆在空 div 上，不与文字同层 → 无文字模糊风险 */
  position:absolute; inset:0; pointer-events:none; z-index:0;
  background-image:
    repeating-linear-gradient(90.6deg, rgba(120,100,64,.028) 0 .4px, transparent .4px 2.4px),
    repeating-linear-gradient(91.4deg, rgba(120,100,64,.019) 0 .5px, transparent .5px 3.7px),
    repeating-linear-gradient(89.3deg, rgba(96,84,58,.014) 0 .5px, transparent .5px 5.9px);
}
/* 两层低频污渍：低频＝大半径 + 极低不透明度，靠 multiply 咬进纸里 */
.paper-tex::before{
  content:""; position:absolute; inset:-6%; pointer-events:none;
  background:
    radial-gradient(46% 38% at 21% 17%, rgba(122,98,58,.055), rgba(122,98,58,0) 70%),
    radial-gradient(40% 32% at 79% 72%, rgba(96,88,66,.042), rgba(96,88,66,0) 72%);
  mix-blend-mode:multiply;
}
/* 边缘压痕：1px 深线 + 44px 内阴影 + 上唇高光 + 下唇暗线 */
.paper-tex::after{
  content:""; position:absolute; inset:0; pointer-events:none;
  box-shadow:
    inset 0 0 0 1px rgba(31,29,24,.085),
    inset 0 0 44px rgba(31,29,24,.040),
    inset 0 1px 0 rgba(255,255,255,.55),
    inset 0 -1px 0 rgba(31,29,24,.06);
}
```

颗粒（base.css:111–115）改三个数：`baseFrequency 0.82→0.46`、`numOctaves 3→4`、`opacity .30→.24`，加 `.paper-grain{opacity:.34;filter:saturate(.65)}`。全 12 页零 HTML 改动。预期：能量峰 9.2%→≤5%、台阶 +0~1、正交边 −1~2pp（羽化压到阈值下，是变软不是擦掉）`[模拟]`。

### ② 墨：一条墨的三个浓度

现稿 `--ink:#171512` 16.31:1，但 R−B 只 +5，是屏幕黑。换同族暖棕黑，R−B 随变淡递减（铁胆墨变薄即如此）：

| 档 | hex | L | /纸242.2 | /中场196.7 | /深场21 | R−B |
|---|---|---|---|---|---|---|
| 墨一 陈述 | `#1E1B15` | 27.2 | **15.37** | 9.93 | 1.08 | +9 |
| 墨二 次级 | `#453E32` | 62.6 | **9.45** | 6.11 | 1.76 | +19 |
| 墨三 说明 | `#655C4D` | 92.8 | **5.89** | 3.81 | 2.82 | +24 |
| 墨三b 中场专用 | `#4E4740` | 72.0 | 8.17 | **5.28** | 2.03 | +14 |
| 微标专用 | `#585149` | — | 6.99 | **4.52** | 1.94 | +20 |

`[复算]` 查到两处真缺陷：`--ink-4 #9A9387` 只 2.73:1（纸）/1.76:1（中场），却当 13px 微标字色；`--ink-3` 压中场纸 3.34:1。换墨必须带上面两个例外。

```css
:root{
  --ink:#1E1B15; --ink-2:#453E32; --ink-3:#655C4D;
  --ink-3-mid:#4E4740;   /* 中场纸上承载正文级灰字，替换 ink-3 的三处用法 */
  --ink-4:#585149;       /* 13px 微标用它；原 #9A9387 只许画 0.5px 线 */
  --ink-5:#BEB4A2;       /* 描边与空格专用，不承载文字 */
}
.mid .k, .mid .lb, .chart-panel .cp-k{ color:var(--ink-3-mid); }
```

正文 16.31→15.37、次级 10.74→9.45 仍 AAA；最小文字对比 2.73→4.52。

### ③ 图与纸：40px 羽化 + 1px 压痕 + 渗边

照片右缘现在 1px 硬直线（00-cover x=490、02-today x≈660）。把"切"改成"压进纸"：

```css
.plate-edge{ position:relative; }
.plate-edge > img, .plate-edge > .ph{
  display:block; width:100%; height:100%; object-fit:cover;
  -webkit-mask-image:linear-gradient(90deg,#000 0,#000 calc(100% - 40px),transparent 100%);
          mask-image:linear-gradient(90deg,#000 0,#000 calc(100% - 40px),transparent 100%);
}
/* 压痕：1px 暗线 + 1px 亮唇，比纯描边更像纸被压过 */
.plate-edge::before{
  content:""; position:absolute; top:0; bottom:0; right:40px; width:1px; pointer-events:none;
  background:rgba(31,29,24,.14); box-shadow:1px 0 0 rgba(255,255,255,.72);
}
/* 渗边：同图 3px 模糊、压饱和，只出现在最后 56px，乘在纸上 */
.plate-edge::after{
  content:""; position:absolute; top:0; bottom:0; right:0; width:56px; pointer-events:none;
  background-image:var(--plate); background-size:cover; background-position:center right;
  filter:blur(3px) saturate(.55) brightness(1.04);
  opacity:.18; mix-blend-mode:multiply;
  -webkit-mask-image:linear-gradient(90deg,transparent,#000 55%);
          mask-image:linear-gradient(90deg,transparent,#000 55%);
}
```

HTML 只加一个类与一个变量：`<figure class="plate-edge" style="--plate:url(../assets/plate/plate-texture-1.jpg)">`。

预期：交界 40px 带内 `max|dL/dx|` ≥20→≤2.5 `[推算]`；正交占比只掉 0.3pp（900px 硬边在 1.296M 像素里就这点），这条例改用梯度验收。不模糊：mask 只挂 `img` 与 `::after`。

### ④ 层次：三档亮度 + "照片当亮度垫"的选图规则

`[模拟]` 按线性渐变排段（纸 252→236、中场 210→176、实拍 172→104、深锚 30/46）得 11 阶、p50 190；换真实照片直方图只剩 9 阶——照片 tone 集中，`plate-band-3` 在 .72 下双峰 23/126/149/159/166，不铺中间调。

选图规则：**亮度垫照片 p1–p95 横跨 ≥6 个 16 单位档、面积 ≥13%**。全库只 `plate-texture-1`（.72 下 2/29/68/97/122/147/164 连续无峰）合格。三屏重算：

| 屏 | 纸 | 中场材料 | 亮度垫 texture-1 @.72 | 深锚 | 5→预测 | p50 | 深区 |
|---|---|---|---|---|---|---|---|
| 04-evidence | 248→236 全幅 | 204→178 占 35% | 右列 608×550（26%×72%） | `#1B1913` 3% + `#2A2721` 4% | 5→**13** | 193 | 9.9% |
| 11-train | 248→234 全幅 | 206→180 横带 90px 10% | 主卡 420×470 14% | 深页脚 70→130 11% | 6→**12** | 230 | 4.0% |
| 14-settle | 250→238 全幅 | 214→188 轨道区 14% | 图表面板 678×250 13% | 深按钮 1% + 顶栏 | 6→**12** | 240 | 4.0% |

```css
:root{
  --mat-mid-hi:#CCC1AB;  /* L 195 */
  --mat-mid-lo:#B2A385;  /* L 161 */
  --mat-deep:#2A2721;    /* L 39  */
  --mat-ink:#1B1913;     /* L 25  */
}
.band-mid{
  position:relative;
  background:linear-gradient(178deg,var(--mat-mid-hi) 0%,#C0B69E 48%,var(--mat-mid-lo) 100%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.42), inset 0 -1px 0 rgba(31,29,24,.10);
}
/* 交接桥 24px：208–224 一段空档会让台阶卡在 10 */
.band-mid::after{
  content:""; position:absolute; left:0; right:0; bottom:-24px; height:24px;
  background:linear-gradient(180deg,var(--mat-mid-lo),rgba(246,242,233,0));
}
.band-plate{
  position:relative; overflow:hidden;
  background-image:var(--plate); background-size:cover; background-position:center;
  filter:brightness(.72) saturate(.86);
}
/* 亮度垫下缘必须化进纸，否则就是一块贴纸 */
.band-plate::after{
  content:""; position:absolute; inset:0;
  background:linear-gradient(180deg,rgba(246,242,233,0) 58%,rgba(246,242,233,.94) 100%);
}
```

三屏均非 `data-measure`，`filter` 不参与时序。

### ⑤ 破正交：三种不靠手绘

```css
/* 1 斜切：10px 落差 / 320px 宽 ≈ 1.8°，刚好看得出不齐 */
.cut{ clip-path:polygon(0 10px,100% 0,100% calc(100% - 10px),0 100%); }
/* 2 非均匀圆角：四角各异，同族共用一套 */
.card-lean{ border-radius:3px 14px 3px 14px / 14px 3px 14px 3px; }
/* 3 压印：模糊留给容器，文字影子必须 0 blur */
.deboss{
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,.85),
    inset 0 -1px 0 rgba(31,29,24,.16),
    inset 0 2px 6px -2px rgba(31,29,24,.18);
}
.deboss .t{ text-shadow:0 1px 0 rgba(255,255,255,.60); }
```

模糊判定三条不同：斜切是矢量裁切、不重采样，字形不糊，但斜边穿文字会切缺口 → 只裁材质层、文字内缩 ≥12px；非均匀圆角同为路径裁切，但 0.5px 描边沿弧线因 DPR 取整会跳 0.5–1px → 半径 ≥8px；压印 `box-shadow` 只作用于容器背景，而 `text-shadow` blur >1px 会在 13px 中文糊出 >0.5px 灰边，**判模糊，只许 1px 位移**。

### ⑥ 反 AI 装饰：装饰换成承载数据

**(a) 02-today 七天柱**（257–263 行硬编码 2/44/46/2/58/56/60px，`void` 用 2px 假装空格）：无标尺、平不平靠手加 `.flat`、缺口与 0 分同形。改数据驱动：

```html
<div class="week" data-week='{"lo":30,"hi":70,"flat":4.4,"unit":"分",
  "days":[["04",null],["05",44],["06",46],["07",null],["08",58],["09",56],["10",60]]}'>
  <div class="d"><span class="bar"></span><span class="lb">04</span></div>
  <!-- 其余 6 个同构，柱高由脚本写 -->
</div>
```

```js
/* 一次性渲染，不挂 rAF、不挂事件，追加到 motion.js 末尾 */
document.querySelectorAll('[data-week]').forEach(function(el){
  var d=JSON.parse(el.dataset.week), track=60, prev=null;
  el.querySelectorAll('.d').forEach(function(cell,i){
    var bar=cell.querySelector('.bar'), v=d.days[i][1], name=d.days[i][0];
    if(v==null){
      cell.className='d void'; bar.style.height='0px'; cell.title=name+' · 未测'; return;
    }
    bar.style.height=Math.max(3,Math.round((v-d.lo)/(d.hi-d.lo)*track))+'px';
    var t=name+' · '+v+d.unit;
    if(prev!=null){
      var delta=v-prev, sg='+';
      if(delta<0) sg='−';
      t+=' · Δ'+sg+Math.abs(delta).toFixed(1);
      if(Math.abs(delta)<d.flat){ cell.classList.add('flat'); t+='（画平）'; }
    }
    cell.title=t; prev=v;
  });
  el.dataset.axis=d.lo+' 分 ── '+d.hi+' 分';
});
```

```css
.week{ position:relative; }
.week::before{ /* 基线：柱不再是浮空装饰 */
  content:""; position:absolute; left:0; right:0; bottom:14px; height:1px;
  background:rgba(31,29,24,.22);
}
.week::after{ /* 量程 */
  content:attr(data-axis); position:absolute; right:0; top:-1.1em;
  font-family:var(--mono); font-size:11px; letter-spacing:.06em; color:var(--ink-4);
}
```

**(b) 30 格灰度点阵**（同一份 span 复制在 00-cover:51、02-today:266、04-evidence:99，`l1/l2/l3` 只是三档灰度）：改成"一格＝一个门槛"：

```html
<div class="chart-heat" data-heat='{"step":4.4,"median":56.5,
  "cells":[["11-01",55],["11-02",null],["11-03",61]]}'><div class="hw"></div></div>
```

```js
document.querySelectorAll('[data-heat]').forEach(function(el){
  var d=JSON.parse(el.dataset.heat), hw=el.querySelector('.hw');
  d.cells.forEach(function(c){
    var v=c[1], s=document.createElement('span');
    if(v==null){ s.className='hc void'; s.title=c[0]+' · 未测'; }
    else {
      var k=Math.round((v-d.median)/d.step);
      if(k>2) k=2;
      if(k<-2) k=-2;
      var sg='+', dd=v-d.median;
      if(dd<0) sg='−';
      s.className='hc k'+k;
      s.title=c[0]+' · '+v+'（Δ'+sg+Math.abs(dd).toFixed(1)+'，'+k+' 档）';
    }
    hw.appendChild(s);
  });
});
```

```css
.chart-heat .hc.k-2{ background:rgba(70,96,104,.30); }   /* 低于中位 2 个门槛 */
.chart-heat .hc.k-1{ background:rgba(70,96,104,.16); }
.chart-heat .hc.k0 { background:rgba(31,29,24,.07); }
.chart-heat .hc.k1 { background:rgba(176,73,29,.18); }
.chart-heat .hc.k2 { background:rgba(176,73,29,.38); }   /* 高于中位 2 个门槛 */
```

灰阶＝门槛整数倍、冷热两向、每格 `title` 可查；一次写入、无计时器。

## 2 改造成本表

| 配方 | 文件 · 行数 | build.py | RT 精度 |
|---|---|---|---|
| ① 纸 | base.css 89–98 换 15 行、111–115 改 1、新增 18；12 页零 HTML | 否，重跑 | 否 |
| ② 墨 | base.css 14–18 改 4 值 + 2 行；v18.css 加 1 覆盖 | 否 | 否 |
| ③ 过渡 | extra.css 新增 22 行；00/01/02/03/05/13 各 1 容器加 class 与 `--plate` | 否 | 否（不碰 08/12/13） |
| ④ 三层 | extra.css 新增 26 行；04/11/14 各加 1–2 个材料带 div | 否 | 否（非测量屏） |
| ⑤ 破正交 | v18.css 3 条 + extra.css 2 条（18 行）；11-train、07-mobile、12/13 各 1 处 class | 否 | 否（静态裁切） |
| ⑥ 反装饰 | motion.js 追加 40 行；00-cover:51、02-today:257–266、04-evidence:99 各换 1 div | 否（另起 chart.js 才 +3 行） | 否（一次写入、无 rAF） |

合计 ~180 行 CSS + 40 行 JS、≤18 处 HTML 小改，`build.py` 不动，时间花在重跑截图。

## 3 风险：指标变好、画面变差

1. **④ 三档亮度**：04 的 p50 207→193、深区 3%→9.9%。指标 5→13，但晨光纸会变阴天纸，14-settle 的清晨语义被吃掉。复核点：p50 ≥190、深区(<64) ≤18%、白底黑字 ≥12:1，三屏并排看一眼是否像同一张纸。
2. **⑤ 斜切**：正交占比的确降，但三卡三角度时从机械变三张裁坏的纸。复核点：全站只 1.8° 一档、每屏 ≤2 个斜切元素、斜边与内容轴同向；斜切后 `selfcheck.py` 的矩形相交失真，`overlap` 单独重跑。
3. **⑥ 灰阶＝门槛**：一周只测 2 次时 30 格有 28 格落 `k0`，heat 成纯灰阵，台阶数反因整块灰更好看，画面却空了。复核点：非零档 ≥3 种、`void` ≥15%、每屏同现 1 个 `k+2` 与 1 个 `k−2`，否则这批数据不该画 heat、该写一句话。

## 4 验收阈值

```python
# audit/assert_v18.py —— 台阶 + 正交边，一条命令跑完 12 张
import numpy as np, glob, os
from PIL import Image
def lum(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]
def steps(L):
    h=np.histogram(L,bins=16,range=(0,256))[0]/L.size
    return int((h>0.01).sum())
def ortho(L):
    gy,gx=np.gradient(L); mag=np.hypot(gx,gy); e=mag>2.0
    ax=(np.abs(gy)>3*np.abs(gx))|(np.abs(gx)>3*np.abs(gy))
    return (ax&e).sum()/max(e.sum(),1)
need={'04-evidence':11,'11-train':11,'14-settle':11}      # 三屏必须到 11
for f in sorted(glob.glob('shots/*.png')):
    n=os.path.basename(f)[:-4]
    L=lum(np.asarray(Image.open(f).convert('RGB'),dtype=np.float64))
    s,o=steps(L),ortho(L); tgt=need.get(n,9)
    print('%-12s steps=%2d (>=%2d) %s  ortho=%4.1f%% (<=60%%) %s'%(
        n,s,tgt,'OK' if s>=tgt else 'FAIL',o*100,'OK' if o<=0.60 else 'FAIL'))
```

| # | 验收项 | 阈值 | 现状 | 测法 |
|---|---|---|---|---|
| 1 | 亮度台阶 | 04/11/14 ≥11、全站 ≥9、均值 ≥10.0 | 5/6/6，均值 8.00 | 上脚本，16 档 >1% |
| 2 | 正交边 | 全帧 ≤60%、材质区（掩膜外）≤40% | 59.9–83.2%，均值 63.4% | 上脚本 + `selfcheck.py` 矩形当掩膜 |
| 3 | 对比度 | ≥13px 中文 ≥4.5:1、≥24px 或 fw≥600 ≥3.0 | `--ink-4` 2.73、`--ink-3`/中场 3.34，两处红 | playwright 取 computed color，采 bbox 外 8px 背板中位色 |
| 4 | 字号档 | px ≥5 档、相邻比 ≥1.23、无 <13px 中文 | 13/16/20/30/48/176 六档，尚可 | `selfcheck.py` fs 汇总，`small` 须为 0 |
| 5 | 触控 | 07-mobile 可点 ≥44×44、间距 ≥8；测量屏按钮 ≥48 高 | 四角零圆角、高 44 擦线 | playwright 遍历 `a,button,[data-tap]` rect |

## 5 我不接受的批评

**一、"正交边压到 45%" —— 不做。** 这口径把字形与 1px 分隔线也算机械感；全帧 63.4% 里横竖笔与表格线占绝大多数，不伤画面的达法只有擦虚或删字，正是 AI 味的反面。我接受全帧 ≤60%、材质区（掩膜外）≤40%，后者才度量结构是否只走正方向。

**二、"每屏元素种类 ≥9、深场必须垫实拍" —— 不做。** 可数指标的产物正是 00-cover 那半栏高糊墙面、05-ai 黑底上的统一滤镜遮罩：种类数上去了，画面更空。深场交给材质（墨、纸影、压印），实拍只在能讲故事时用；种类数不进验收表，换成"每屏至少一个承载数据的可读元素"。

---

成本最低、收益最高的一条：**② 三个墨值** —— `base.css:14–18` 改 4 个数、6 行 CSS、零 HTML 改动，同时修掉 2.73:1 与 3.34:1 两处真缺陷，并把屏幕黑换成有偏色的墨。
