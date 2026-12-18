# 02 · 设计总监评审

评审对象 `docs/design/v16/` 12 屏 ｜ 基线 `docs/design/html-v10/` ｜ `[实测]` = Playwright 1440×900 + PIL 像素统计；`[源码]` = 文件行号。

## 判定（一句话）

v16 把 v10 的「暗底 + 13 张照片 + 61 处投影 + 34 块玻璃」拆成一张平纸，只补 3 层纸质地；字阶、间距、栅格三个 token 系统全部只声明、不执行。四感因此同时缺席，剩下的规整网格即 AI 味的本体。

## A. 客观体检表

五道硬门全过：bleed 0、overlap 0、small_cjk 0、节点 814、文本 380 —— 只证明「没坏」。后三列是另算：实装 **10 档**字号（78px 见 `src/pages/01-landing.html:96`，264px 见 `src/pages/02-today.html:43`，均未进 token）；13px 占 51.1%、≤13px 占 70.8%，16px 正文只剩 8.7%。留白 81.9–97.1% 是「四周空、中间挤」：13-nback 留白最高却最闷，因其块间间隙 0px。

| 屏 | 节点 | 字号种数 | 最大 fs | 中位 fs | **体量差** | small | small_cjk | bleed | overlap | **留白率** |
|---|---|---|---|---|---|---|---|---|---|---|
| 00-cover | 24 | 5 | 176 | 13 | **13.54** | 3 | 0 | 0 | 0 | 94.23% |
| 01-landing | 170 | **9** | 176 | 13 | **13.54** | 16 | 0 | 0 | 0 | 94.29% |
| 02-today | 104 | 5 | **264** | 13 | **20.31** | 14 | 0 | 0 | 0 | 91.78% |
| 03-trend | 78 | 5 | 132 | 13 | 10.15 | 11 | 0 | 0 | 0 | 93.65% |
| 04-evidence | 83 | 5 | 48 | 13 | 3.69 | 2 | 0 | 0 | 0 | 94.40% |
| 05-ai | 62 | 5 | 48 | 13 | 3.69 | 8 | 0 | 0 | 0 | 95.31% |
| 07-mobile | 43 | 6 | 132 | 13 | 10.15 | 4 | 0 | 0 | 0 | 89.18% |
| 08-switch | 38 | 3 | 22 | 13 | **1.69** | 3 | 0 | 0 | 0 | 96.00% |
| 11-train | 77 | 6 | 48 | 13 | 3.69 | 6 | 0 | 0 | 0 | 81.90% |
| 12-flanker | 39 | 5 | 132 | 22 | 6.00 | 3 | 0 | 0 | 0 | **96.99%** |
| 13-nback | 30 | 5 | 176 | 13 | **13.54** | 2 | 0 | 0 | 0 | **97.14%** |
| 14-settle | 66 | 6 | 132 | 13 | 10.15 | 3 | 0 | 0 | 0 | 93.62% |

「体量差」= 最大 ÷ 中位字号，健康 3–8：**4 屏超 10，08-switch 仅 1.69**。「字号种数」即层级数，上限 6，01-landing 9 档破线。

复跑命令（三列附加量全在其中）：

```bash
cd docs/design/v16
# 表 1 前 10 列 + 体量差 + 层级数
python - <<'PY'
import json
d=json.load(open("audit/report.json",encoding="utf-8"))
for k,v in d.items():
    fs={float(a):n for a,n in v["fs"].items()}; tot=sum(fs.values())
    cum=0; med=None
    for f in sorted(fs):
        cum+=fs[f]
        if cum>=tot/2: med=f; break
    print(f"{k:12s} 节点{v['n_nodes']:4d} 种数{len(fs)} 最大{max(fs):5.0f} 中位{med:4.0f} "
          f"体量差{max(fs)/med:6.2f} small{v['small']:3d} small_cjk{len(v['small_cjk'])} "
          f"bleed{len(v['bleed'])} overlap{len(v['overlap'])}")
PY

# 表 1 末列：留白率（背景取众数色，任一通道差 >14 记着墨）
python - <<'PY'
from PIL import Image; from collections import Counter; import glob
for f in sorted(glob.glob("shots/*.png")):
    im=Image.open(f).convert("RGB"); w,h=im.size; px=im.load()
    bg=Counter(im.getdata()).most_common(1)[0][0]
    ink=sum(1 for y in range(h) for x in range(w)
            if max(abs(px[x,y][i]-bg[i]) for i in range(3))>14)
    print(f"{f:22s} {w}x{h} 留白 {100*(1-ink/(w*h)):5.2f}%")
PY
# 11-train 整屏含 3 张墨底卡，众数法会误取墨色 rgb(23,21,18)；
# 该屏须固定 bg=(241,237,228) 重算，得 81.90%。
```

## B. 呼吸感：缺在哪

缺的不是「小」，是**没有门第**。① 块数 2–7：01-landing 4 块，08/12/13 各 6 块。② 间隙值：纵向 **28 种**（93 处，26px×13、14px×8、10px×7），横向 **24 种**；`var(--s2)` 只用 1 次，`--s1/--s3/--s4` 各 0 次，72% 的值挤在 8–30px 同属一级。③ 边数：横边长线 01=12、11=10、04=9，含阴影 DOM 横边 01=**25**、02=19。④ 边距：00/02=8px、01=**11px**；02-today 19 条横边有 11 条落在 389px 内，均 35px。

**改法**：间隙只留 8 / 24 / 64 / 152 四档，删其余 24 个值；横边长线 ≤ 3、DOM 横边 ≤ 6；**内部间隙合计 ≥ 216px**（屏高 24%），现 6 屏为 0px。

## C. 渐变感：缺在哪

v10 有 `linear-gradient` 75 处、`radial-gradient` 3 处；v16 只剩 **14 处**（linear 1 / radial 9 / repeating 4），全在 `src/base.css:93,96,102,107,120,189,190,191` 与 `src/pages/01-landing.html:77-79,87-89`，**承载数据的 0 处** —— `src/pages/03-trend.html:141` 折线是纯色 `stroke="#171512"`。实测纸面 236.2→248.0 L*（+11.8，8bit 仅 19 级灰阶），色相 23°→55°（32°）。判：14 处是**纤维**不是**光**，v16 无曲面。

| 该有但缺的渐变 | 面积占比 | 色相跨度 | 亮度跨度 | 层数 | 随滚动 |
|---|---|---|---|---|---|
| ① 01-landing hero 侧光池（移到 30% 20%） | 51%→68% | 23°→42° | +11.8→**+26** L* | 2（宽池+收窄高光） | 是，−60px |
| ② 02-today 264px 数字后 8px 朱砂晕 | 6% | 12°→28° | +9 L* | 1 | 否 |
| ③ 03-trend 折线下方面积填充 | 18% | 18°→30° | −14 L* | 2（填充+0.5px 顶边光） | 否 |
| ④ 11-train 墨底卡内部光 | 4% | 20°→34° | +12 L* | 1 | 否 |
| ⑤ 页脚天地头改双向 | 100%×96px | 24°→40° | ±7 L* | 1 | 否 |
| ⑥ 08/12/13 竞技场轴向压暗 | 100% | 无（只压） | 0 | 1 | 否 |
| ⑦ 14-settle 132px 数字后径向 | 12% | 16°→30° | +11 L* | 1 | 否 |
| ⑧ 07-mobile 底 tab 上沿压暗 | 8% | 22°→34° | −5 L* | 1 | 否 |

## D. 玻璃感：两个配方

`backdrop-filter`：v10 **34 块**（grep 68 = 34 块 + 34 条 `none` 降级），v16 **0**；`box-shadow` 61→**5**；`<img>` 13→**0**。五条同时成立才叫玻璃：

1. **后方高频** ≥ 12 条/屏、≥8 L* 边缘。v16 零图片、ΔL 11.8 且平滑 → 高频为 **0**；模糊平坦场得到的还是平坦场。
2. **模糊半径** `blur ≥ 12px` 且 `≤ 屏宽/90`（1440→16px）；v10 用 40px（`html-v10/01-landing.html:10`），纸面须 12–16。
3. **边缘亮度差** `ΔL* ≥ 6`：1px 顶亮边 α ≥ .16 加四边环。
4. **边界宽度 1px**：v16 用 `.5px`（`src/base.css` 界格、`src/pages/11-train.html:41`），1× 导出被抹平。
5. **透光率 0.18–0.42**：>0.5 是磨砂板，<0.15 等于实心。

**配方 1 · 纸面浅玻璃**（只给 11-train 卡片与 14-settle 结论条）

```css
.glass{
  position:relative; border-radius:10px;
  background:linear-gradient(180deg,rgba(255,253,247,.42),rgba(246,242,233,.22)); /* 透光 .42→.22 */
  -webkit-backdrop-filter:blur(16px) saturate(1.06) brightness(1.03);
          backdrop-filter:blur(16px) saturate(1.06) brightness(1.03);
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,.72),      /* 顶亮边 ΔL* 约 11 */
    inset 0 0 0 1px rgba(255,255,255,.28),    /* 四边环 */
    0 1px 0 rgba(31,29,24,.10),               /* 底接线 */
    0 24px 48px -18px rgba(31,29,24,.22);     /* 落地阴影 */
}
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){
  .glass{ background:linear-gradient(180deg,rgba(255,253,247,.78),rgba(246,242,233,.62)); }
}
/* 前提：玻璃下方必须先铺高频层，否则 blur 无对象 */
.glass-underlay{
  position:absolute; inset:-32px; border-radius:inherit; z-index:-1;
  background:repeating-linear-gradient(135deg,rgba(176,73,29,.10) 0 2px,transparent 2px 9px),
             radial-gradient(60% 50% at 22% 18%,rgba(255,210,164,.52),transparent 70%);
}
```

**配方 2 · 烘焙式玻璃**（导出会丢 `backdrop-filter`，必须同时落地）

```html
<div class="bake">
  <div class="bake-blur" style="background-image:url(shots/bake/11-underlay@2x.png)"></div>
  <div class="bake-tint"></div><div class="bake-rim"></div>
</div>
```

```css
.bake{ position:relative; overflow:hidden; border-radius:10px; }
.bake-blur{ position:absolute; inset:-24px;      /* ≥3×blur，避免边缘白边 */
  background-size:cover; background-position:center;
  filter:blur(16px) saturate(1.06) brightness(1.03); }
.bake-tint{ position:absolute; inset:0;
  background:linear-gradient(180deg,rgba(255,253,247,.46),rgba(246,242,233,.26)); }
.bake-rim{ position:absolute; inset:0; border-radius:inherit;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.72),inset 0 0 0 1px rgba(255,255,255,.28); }
```

```bash
# 烘焙流程：只截背景层 → 预先高斯，半径 = 16 CSS px × 2(dpr) = 32
python - <<'PY'
from PIL import Image, ImageFilter
im=Image.open("shots/bake/_underlay.png")
im.filter(ImageFilter.GaussianBlur(32)).save("shots/bake/11-underlay@2x.png")
PY
```

## E. AI 味签名 8 条

1. **中文 `letter-spacing ≥ .10em`** —— 最大 `.04em`（`src/pages/01-landing.html:44`）→ **未命中**
2. **`border-radius` 种类数 ≥ 7** —— 实装 **9 种**（50%×6 / 8px×5 / 3px×5 / 10px×3 / 16px / 2px / 1px / 0）→ **命中**
3. **等宽字体承载非微标** —— `mono_cjk=0`，但 `src/pages/07-mobile.html:30` 与 `src/pages/12-flanker.html:66` 用 mono 扛大数字 → **命中**
4. **卡片等宽等距网格** —— `repeat(3,1fr)` 等 gap 共 4 处：`src/pages/01-landing.html:195`、`11-train.html:35`、`03-trend.html:80`、`07-mobile.html:70` → **命中**
5. **中心对称 hero** —— 08/12/13 三屏 arena 中线与 `.axis` 竖线同在 x=720（`src/pages/08-switch.html:48`）→ **命中**
6. **三列特性区** —— `src/pages/01-landing.html:193` `.steps`、`11-train.html:35` `.cards` → **命中**
7. **纯装饰渐变** —— 14 处渐变 0 处承载数据 → **命中**
8. **无可指认光源** —— 声明 1 个（`src/base.css:102`，`6% -14%`）实装 2 个（`src/base.css:107`，`104% 108%` 冷灰）另有天地头；5 处投影光向不一 → **命中**

```bash
cd docs/design/v16
grep -ohE 'letter-spacing:[[:space:]]*[.0-9]+em' src/base.css src/pages/*.html | sort -u   # 条1
grep -ohE 'border-radius:[[:space:]]*[^;]+' src/base.css src/pages/*.html | tr -d ' ' | sort -u  # 条2
grep -n 'mono' src/pages/07-mobile.html src/pages/12-flanker.html                          # 条3
grep -c 'repeat(3, *1fr)' src/pages/*.html                                                 # 条4/6
grep -n 'class="axis"' src/pages/08-switch.html src/pages/12-flanker.html                  # 条5
grep -c 'gradient' src/pages/03-trend.html                                                 # 条7
grep -n 'radial-gradient' src/base.css                                                     # 条8
```

## F. 五条设计决策

1. **间距 28 值收到 4 档**（8/24/64/152）｜依据：72% 落在 8–30px，光学同级｜生效：12 屏｜验收：纵向间距去重 ≤ 4；6 屏内部间隙 ≥ 152px；每屏合计 ≥ 216px。
2. **字阶 10 档收到 7 档**（132/48/30/22/16/13/12，删 176、264、78）｜依据：13px 占 51.1%，16px 只占 8.7%｜生效：12 屏｜验收：字号种数 ≤ 7；16px ≥ 25%；13px ≤ 35%。
3. **玻璃只回 2 处，走配方 2**｜依据：零图片、ΔL 11.8，无模糊对象｜生效：11-train、14-settle、01-landing｜验收：`backdrop-filter` ≥ 2；`box-shadow` ≥ 24；亮边 surface ≥ 8/屏。
4. **光源收成 token `--light`**（320deg / 6% -14%），删 `src/base.css:107` 第二个冷灰｜依据：声明 1 个、实装 3 处｜生效：12 屏｜验收：`radial-gradient` 方向 = 1；阴影 x/y 偏移比 ≈ −0.43。
5. **色值 53 收到 18 token**，墨的 8 种 α 并成 3 档，圆角 9 收到 4 档｜依据：39 个即席 rgba，界格权重 8 种｜生效：12 屏｜验收：hex ≤ 14；α ≤ 3 档；圆角 ≤ 4。

## 看不到的部分

- **12 屏一张也没看到**：`describe_image` 对 `shots/*.png` 全返回 `no text content`。构图有盲区。
- **状态与动效均判为「未设计」**：0 处 `:focus-visible`、0 处 hover 描边、0 项 `@keyframes`、0 项 scroll 绑定。
- **字体依赖本机**：未装则回落衬线，字宽有差。
- **v10 的 13 张照片是外链**，未取图，仅引源码参数。
- **`offgrid` 只读计数、未核轴向**。

**先改哪一屏**：`01-landing` —— 170 节点、9 档字号、25 条 DOM 横边、最小边距 11px、四段间隙 0px，五个数字不是最差即并列最差。

**呼吸感最缺**：`08-switch`、`12-flanker`、`13-nback` 并列，**差 216px**。三屏 900px 定高、6 块首尾相接（74/2/92/518/150/64），内部间隙 **0px**；按「≥ 屏高 24%」应达 216px。13-nback 的 arena 占 518px 只放一个 176px 字母，取 158px，再把 `.ask` 的 92px 收到 34px 即凑齐。
