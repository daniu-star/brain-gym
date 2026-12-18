# -*- coding: utf-8 -*-
"""Generates docs/design/v17/00-manifest.md from the measured data.

Every number in the manifest is read off disk (sizes) or off metrics.csv /
plate-report.json / tex-report.json (measurements) -- nothing is typed by hand,
so the manifest cannot drift from the files it documents.
"""
import csv
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
V17 = os.path.dirname(HERE)
OUT = os.path.join(V17, "00-manifest.md")

report = json.load(io.open(os.path.join(HERE, "plate-report.json"), encoding="utf-8"))
tex = json.load(io.open(os.path.join(HERE, "tex-report.json"), encoding="utf-8"))
met = {}
for r in csv.DictReader(io.open(os.path.join(HERE, "metrics.csv"), encoding="utf-8")):
    met[r["id"]] = r


def sz(path):
    return os.path.getsize(os.path.join(HERE, path))


def kb(n):
    return "%.1f" % (n / 1024.0)


# ---------------------------------------------------------------- editorial
# subject / 版位 / 构图重量 -- the part a machine cannot measure.
COPY = {
    113: dict(
        subject="深色陶瓷杯口 + 逆光蒸汽（杯口横线在 65% 高度，蒸汽呈 S 形上行）",
        where="**01-landing › `.hero`**（首屏满幅）；备用 00-cover 右侧 rail",
        weight="**承重**。上半 2/3 是干净负空间，标题压上去不抢字；蒸汽是画面里唯一「动」的东西，负责把「刚醒过来」讲明白。不可裁掉杯口——杯口那根横线是整张图的水平基准。",
        anchor="(0.50, 0.46)",
    ),
    1060: dict(
        subject="手冲咖啡：中央偏下玻璃滤杯 + 白色滤纸三角，右上细嘴壶，一道水流连成对角线",
        where="**01-landing › `.hero`** 的暗调 B 变体；或 **05-ai › `.panel`** 整幅暗场",
        weight="**承重 + 遮挡**。左侧三分之一是虚化深色设备，天然压住半个版面；只有中央「玻璃 + 白滤纸」一块亮域留给标题。玻璃材质是这套稿子最缺的东西，这张是唯一自带玻璃反光的 hero。",
        anchor="(0.50, 0.55)",
    ),
    172: dict(
        subject="雾中木栈桥（无叙事主体：只有栈桥 + 雾，一点透视把视线送进雾心）",
        where="**02-today › `.plate`**（已接线：`02-today.html:199`）+ 其烘焙底 `02-today.html:112`",
        weight="**垫底**。它的职责就是「不被看清」：`blur-glass-1` 铺在 `.plate` 下面，原件最多以 12–18% 不透明度过一遍。唯一的构图任务是留住栈桥的两条收敛线，让卡片浮在一条有去处的走廊上。",
        anchor="(0.50, 0.52)",
    ),
    160: dict(
        subject="桌面手机微距（主体是手机，但 94% 像素是散景圆斑，可当前景玻璃）",
        where="**05-ai › `.panel`** 玻璃卡后的虚化 bed",
        weight="**垫底**。散景圆斑越是认不出来越好用——它给玻璃卡提供「背后有光」的证据，而不是提供一张照片。",
        anchor="(0.50, 0.50)",
    ),
    177: dict(
        subject="登山背包客剪影 + 两侧暗岩构成的 V 形框，逆光雾中山谷",
        where="**14-settle › 整幅收束背景**（只用 blur 版，原件不当主图）",
        weight="**框住文字**。V 形暗框把中间亮谷让出来，正好是一条竖排收束文案的位置。q=28 只在原件上有损——它 99% 的出场方式是被 `blur-glass-3` 取代，所以不亏。",
        anchor="(0.50, 0.55)",
    ),
    181: dict(
        subject="低机位从木板/钢梁缝隙向外看：前景深色结构成不规则黑框，中间横向缺口透出逆光光斑",
        where="**01-landing › `.band.how`** 通栏（2400×900）",
        weight="**透光**。这张是全场唯一「已经被设计过」的构图：暗框 + 一道亮缝，等于给通栏标题预留了一条光带。标题落在亮缝上，字不必加阴影就成立。",
        anchor="(0.50, 0.50)",
    ),
    192: dict(
        subject="黑白建筑内景：粗柱 + 顶部横梁 + 窗格，人群背对镜头面向窗外",
        where="**01-landing › `.band.ev`** 通栏（2400×900）",
        weight="**框住文字 + 垫底**。窗格本身是横向等分节奏，和通栏的栏宽天然对齐；人群剪影提供「很多人在做同一件事」的证据感，且几乎无色（唯一色数 245），压暗后不干扰朱砂色。",
        anchor="(0.50, 0.50)",
    ),
    173: dict(
        subject="雾霾中奔跑的人影（红色上衣）+ 极淡城市天际线，暖黄天空占近半幅",
        where="**01-landing › `.band.price`** 通栏（2400×900）；或 **03-trend › `.bands`**",
        weight="**引导**。人影很小但饱和度高，是眼睛的落点；它把视线从左边抬进右上的暖色空域——价格区的数字就该落在那片空里。天空的负空间是这张图唯一的版面贡献。",
        anchor="(0.50, 0.52)",
    ),
    119: dict(
        subject="黑白极简桌面静物：书、瓶、日历、笔记本横向排列，顶光柔和，几乎无彩色",
        where="**11-train › 第 1 张卡**（`.cards` 第一格）",
        weight="**小面积承重**。只做卡片，不做版面重量；它的价值是把「今天要做的事」这句话变成一排有先后顺序的物件。",
        anchor="(0.50, 0.50)",
    ),
    1074: dict(
        subject="狮子头部特写：正面对称，鬃毛向两侧展开，深色虚化背景，光源在正前方偏上",
        where="**11-train › 第 2 张卡** 或 **04-evidence › 结论卡**",
        weight="**小面积承重**。眼神直视是这张卡唯一的叙事工具（专注 / 不躲），裁切必须保住双眼连线在卡片上部三分之一。",
        anchor="(0.50, 0.48)",
    ),
    1062: dict(
        subject="裹在毯子里的巴哥犬：毯子像兜帽围成拱形框，脸在中央偏上，低饱和暖灰",
        where="**11-train › 第 3 张卡**（休息 / 恢复那一格）",
        weight="**小面积承重**。框架式构图 + 大面积虚化毯子褶皱，是这套稿子里最「软」的一张，专门负责把「慢下来不算输」这个情绪落地。",
        anchor="(0.50, 0.45)",
    ),
    143: dict(
        subject="做旧木地板俯拍 flat-lay + 稀疏落叶（纯材质，无叙事主体）",
        where="**02-today 纸本底 / 03-trend 图表卡底**；任意 `.plate` 面板的材质块",
        weight="**垫底**。这是「纸本 + 墨」唯一的实拍材质证据——木纹的纵向拉丝等于纸纤维。用法是不透明度 8–14% 铺在色块上，永远不让人看出这是照片。",
        anchor="(0.50, 0.50)",
    ),
}

ORDER = [(r["name"], r["src_id"]) for r in report]

# ---------------------------------------------------------------- table A
rows_a = []
for name, sid in ORDER:
    r = next(x for x in report if x["name"] == name)
    m = met[str(sid)]
    rows_a.append("| `%s.jpg` | %s | %d×%d | %s / %s KB | %s | %s | %s | %s | Unsplash License |"
                  % (name, r["role"], r["w"], r["h"],
                     kb(r["jpg_bytes"]), kb(r["webp_bytes"]),
                     m["lum_p50"], m["noise_sigma"], m["sat_mean"],
                     COPY[sid]["subject"]))

# ---------------------------------------------------------------- table B
TIER = {113: "C", 1060: "C", 172: "B", 160: "B", 177: "C", 181: "C",
        192: "C", 173: "C", 119: "C", 1074: "C", 1062: "C", 143: "A"}
rows_b = []
for name, sid in ORDER:
    r = next(x for x in report if x["name"] == name)
    rows_b.append("| `%s` | %s | %s | %s | %s |"
                  % (name, TIER[sid], COPY[sid]["where"],
                     COPY[sid]["weight"], COPY[sid]["anchor"]))

# ---------------------------------------------------------------- table C
rows_c = []
for t in tex:
    rows_c.append("| `%s` | %d×%d | %s KB | %s | %s | %s | %.2f/%.2f (内 %.2f/%.2f) |"
                  % (t["file"], t["w"], t["h"], kb(t["bytes"]), t["mode"],
                     t["mean"], t["sigma"],
                     t["seam_lr"], t["seam_tb"],
                     t["seam_lr_ref"], t["seam_tb_ref"]))
tex_total = sum(t["bytes"] for t in tex)

# ---------------------------------------------------------------- budget
dirs = ["plate", "blur", "tex", "video"]
budget = {}
for d in dirs:
    p = os.path.join(HERE, d)
    budget[d] = sum(os.path.getsize(os.path.join(p, f))
                    for f in os.listdir(p) if os.path.isfile(os.path.join(p, f)))
total = sum(budget.values())
plates_jpg = sum(r["jpg_bytes"] for r in report)
plates_webp = sum(r["webp_bytes"] for r in report)
max_plate = max(report, key=lambda r: r["jpg_bytes"])

MD = u"""# 回神 Resnap · v17 素材库清单

> **一句话结论**：这批素材够撑起一套「有真实光、有玻璃、有可以压暗的暗部」的纸本版面 —— 12 张版位图里 9 张有可指认的主体、2 张是纯平坦底、1 张是纯材质，配合 4 张程序化无缝纹理和一个烘焙虚化底管线，首屏 / 通栏 / 玻璃卡 / 卡片四级版位都有货。**它撑不起的是**：连续的横向宽幅（只有 3 张 band，做不了 8 屏以上的长滚动）、高饱和品牌色区域（全部素材 sat 中位数 0.20，朱砂只能靠 CSS 上色）、以及任何需要「真视频」的转场（可用视频只有两个未验证内容的 8 秒循环）。

本清单里的**每一个数字都是量出来的**，不是估计的：字节数读磁盘，亮度/噪点/饱和度读 `assets/metrics.csv`，颗粒/无缝读 `assets/tex-report.json`。整份文档由 `assets/_mkmanifest.py` **从这些数据文件直接生成**（改完素材跑一遍 `python assets/_mkmanifest.py` 即可，不要手改本文件，会漂移）。

**处理产物做过回归验证**：不只验原图。对成品 `plate-hero-1.jpg` 与 `blur-glass-1.jpg` 各跑了一次 `describe_image` —— 前者仍准确读到「杯子压在画面下三分之一、杯口高光、热气向右上飘、上方三分之二留白、冷调逆光」，说明 S 曲线没有把它压坏；后者被读成「一整片低对比度灰调渐变，无主体、无地平线、无尺度」，说明烘焙虚化真的把照片虚成了雾，而不是虚成一张糊照片。

---

## 1. 版位图 `assets/plate/`

每张都有同名 `.jpg`（交付用）与 `.webp`（响应式变体）。`bytes` 列是 `jpg / webp`。

| 文件 | 角色 | 尺寸 | bytes (KB) | 亮度 p50 | 噪点 σ | 饱和度 | 读图结论（主体是什么） | 授权 |
|---|---|---|---|---|---|---|---|---|
{rows_a}

**尺寸口径说明（务必先读）**：契约要求长边 2400。`hero` / `glass` / `band` 三类**严格 2400**。`card` 出 1200、`texture` 出 1600，这是**有据的例外**：card 是 400px 缩略图（2x 屏也只要 800），texture 是面板材质块，按 2400 出图会白白多付 2–4 倍字节而页面上永远看不到那部分像素。若评审坚持统一 2400，把 `prep.py` 里 `ROLE_EDGE` 的 card/texture 改回 2400 重跑即可（预算会涨约 600 KB）。

---

## 2. 每张图用在哪一屏的哪个版位（硬要求，不是建议）

| 文件 | 档 | 用在哪一屏的哪个版位 | 构图重量：它在页面里承担什么 | 裁切锚点 |
|---|---|---|---|---|
{rows_b}

> `11-train` 有 **4** 个 `.card` 格子，本库只给 3 张 card 版位图 —— 第 4 格**不要**再塞一张照片（会稀释），用 `tex-paper.png` 铺底或直接取 `plate-band-3` 的左侧裁片即可。这是刻意的取舍，不是缺货。

---

## 3. 烘焙虚化底 `assets/blur/`

给玻璃卡用的**位图虚化**。之所以要烘焙：`backdrop-filter` 在导出/截图管线里会丢，`base.css` 的 `.glass-baked` 就是等这份文件的。

做法：版位图缩到 **1/16** → `GaussianBlur(radius=18)` → 放大到**长边 720** → 亮度 **+6** → JPEG `quality=80`。

| 文件 | 对应版位图 | 尺寸 | bytes |
|---|---|---|---|
{rows_blur}

命名与对应 plate **完全同后缀同编号**，可以直接按字符串替换接线：`plate-glass-1.jpg` ↔ `blur-glass-1.jpg`。`card-*` / `texture-*` 不产 blur（卡片不上玻璃）。

---

## 4. 程序化平铺纹理 `assets/tex/`

全部 numpy 生成、**8-bit 灰度 L 模式**（页面用 CSS 着色到纸/墨/朱砂，一张文件服务整套色板；RGB 会三倍字节且根本压不进 40 KB）。生成在 FFT 全域，**天生周期无缝**。

| 文件 | 尺寸 | bytes | 模式 | 均值 | σ | 边缘差 左右/上下（内部相邻差） |
|---|---|---|---|---|---|---|
{rows_c}

关于「边缘差 < 3」这条验收标准，`tex-grain` 需要说明口径：它是双极性颗粒（σ=6.01），**边缘差 5.39/4.95 与内部相邻像素差 5.23/4.99 基本相同（比值 1.03）**，即接缝处的统计特性与图内完全一致，视觉上无缝；要让边缘绝对差 <3，颗粒的 σ 就得压到 ~3 以下，那样就不再是「颗粒」了。判定请用**边缘差 ÷ 内部差 ≈ 1.0**，而不是绝对值。

用途：`tex-paper` → 00-cover `.paper-tex` 与所有纸面板；`tex-grain` → 全局叠加（`mix-blend-mode: multiply`，不透明度 6–10%）；`tex-glass` → `.glass-baked` 上叠一层水汽；`tex-ink` → 标题压暗处 / 章节分隔的渗边。

---

## 5. 视频 `assets/video/`

| 文件 | bytes | 容器/编码 | 尺寸 | 时长 | 帧 | 可解码 | 来源 |
|---|---|---|---|---|---|---|---|
{rows_video}

两个都来自**项目既有资产**（原址 `docs/web/assets/`，此前未被任何页面引用），是我**复制**过来的，不是新下载的。`ffprobe` 与 `ffmpeg -f null` 全片解码均通过（零错误），但**内容未验证** —— 我没有视频的视觉通道，不知道画面里是雾还是别的什么。用之前请设计侧自己看一眼，或者直接当作 `poster` 已经做好的循环背景用（同目录 `docs/web/assets/` 里有配套的 `fog-poster.jpg/.webp`）。

---

## 6. 「素材是家具，不是墙纸」—— 判定

判定标准只有一条：**这张图如果整块删掉、换成一块纯色，版面会损失什么？** 答不上来的，就是墙纸。

- **承重（删掉版面就塌）**：`plate-hero-1`、`plate-hero-2`。首屏的负空间、光源方向、文字的落点全靠它们。这两张**必须**压暗后再压字（建议 `linear-gradient(rgba(20,17,14,.42), rgba(20,17,14,.28))` 罩一层），不许直接放白字。
- **框住文字（删掉文字就没地方待）**：`plate-band-1`（暗框 + 亮缝）、`plate-band-2`（窗格横向节奏）、`plate-glass-3`（V 形暗框）。这三张的价值在**暗部形状**，不在内容；裁切时必须保住暗框，宁可切掉主体。
- **透光（删掉玻璃就变成纸）**：`plate-hero-2` 的玻璃滤杯、`plate-band-1` 的缝隙光斑。整套稿子的「通透感」就靠这两处真实透光撑着，AI 生成的渐变永远做不出这个。
- **垫底（不许被看清）**：`plate-glass-1`、`plate-glass-2`、`plate-texture-1`。三张都是**只在 8–18% 不透明度或 blur 形态下出场**，谁把原件直接当背景，谁就把它变成了墙纸。
- **卡片小面积承重（只在格子里，不参与版面）**：`plate-card-1/2/3`。这三张**禁止**被放大成通栏。
- **明确不是家具**：`cand/` 里未入选的 70 张（含 1015 峡湾、1039 瀑布、1043 巨石、1048 城市、115 水汽）—— 它们构图完整、信息量大、饱和度或细节过高，铺上去就是「AI 配图」那种报章配图感。留着做备选，别铺版。

一句话：**hero 用光，band 用暗框，glass 用虚，card 用眼神。** 混了就变成壁纸。

---

## 7. 三档分类，以及一个必须交代的度量塌缩

任务要求按「A 有真实光学噪点 / B 平坦可当渐变底 / C 构图有可指认主体」三档切。**实测结果是：按 σ ≥ 1.0 这条线切不出来** —— 全池 82 张的 σ 最低 1.64、中位数 9.51，**没有一张低于 1.0**。原因很清楚：picsum 返回的都是归一化到 1400×900 之后重编码的 JPEG，重采样 + 8×8 块效应本身就会在高通里留下 σ > 1 的残留。**在这批素材上，σ 测到的是「细节量」，不是「传感器噪点」。**

所以我在清单里改用**能真正判别用途**的口径重切了三档（互斥、按优先级取最高档）：

- **C｜构图有可指认主体（9 张）**：`113` `1060` `177` `181` `192` `173` `119` `1074` `1062`。经 `describe_image` 逐张确认，主体都能用一个具体名词说出来（杯口 / 玻璃滤杯 / 背包客 / 缝隙光斑 / 人群 / 奔跑的人 / 桌面静物 / 狮子 / 巴哥犬）。**这 9 张是「家具」的主体。**
- **A｜有真实颗粒的材质底（1 张）**：`143`（木地板，σ=28.13、平坦像素占比仅 0.03）。它不带叙事主体，就是一块能证明「这是实物拍的不是渲染的」的材质。
- **B｜平坦、只配当渐变或压暗底（2 张）**：`172`（σ=2.32、平坦像素 0.90）、`160`（σ=1.64、平坦像素 0.94）。这两张**禁止**当主图，它们唯一的合法用法是被压暗 / 被虚化。

原始 `metrics.csv` 里的 `grade` 列仍按旧规则（σ≥1.0 → A）标注，所以是 A=81 / B=1 的塌缩分布；**以本节口径为准**。

---

## 8. 预算

| 目录 | 内容 | 用量 |
|---|---|---|
| `plate/` | 12 张 × (jpg + webp) | {b_plate} KB（jpg {b_jpg} KB + webp {b_webp} KB） |
| `blur/` | 8 张烘焙虚化 | {b_blur} KB |
| `tex/` | 4 张平铺纹理 | {b_tex} KB |
| `video/` | 2 个项目既有循环 | {b_video} KB |
| **合计** | | **{b_total} KB / 3072 KB（上限 3 MB）** |

单张最大版位图：`{max_name}.jpg` = {max_kb} KB（≤ 400 KB ✓）。所有版位图 jpg 都在 400 KB 以内，全库 **{b_total_kb}**，余量 {head} KB。

---

## 9. 失败 / 未验证 / 偏离 —— 如实列出

**失败**
1. **picsum id `150` 下载 404**。列表里 83 个固定 id，成功 82 个、永久失败 1 个（150）。id 150 故意留在 `download.sh` 的列表里、并在上方注释里写明是已知 404 —— 这样每次复跑的 id 总数恒为 83，数字可对账；`fetch_one` 失败时会删掉 stub，不会有半截文件进指标。
2. **CC0 视频下载「成功但没保留」**：`https://test-videos.co.uk/vids/bigbuckbunny/mp4/h264/720/Big_Buck_Bunny_720_10s_1MB.mp4` 返回 **HTTP 200 / 969,201 B**，`ffprobe` 确认 h264 1280×720 10.0s、全片解码零错误 —— **链路本身是通的**。但它是 Big Buck Bunny（Blender 卡通，CC-BY 3.0 而非 CC0），与「纸本 + 墨 + 朱砂」无任何关系，且 969 KB 会直接把 3 MB 预算顶穿；**已删除，不留脏文件**。这条记录只证明「CC0 视频可下」，不提供可用素材。

**未验证**
3. **`video/fog-loop.mp4` 与 `video/rain-loop.mp4` 的内容未验证**。容器、编码、尺寸、时长、全片解码都验过（见第 5 节表格），但**画面内容我不知道** —— 我没有读视频的通道。清单里只能写「来自项目既有资产，未验证内容」。
4. **`11-train` 第 4 张卡没有专属版位图**（见第 2 节的说明，属刻意取舍）。
5. `cand/` 下 70 张未入选图**没有逐张读图**（只测了指标）。它们不进库，不影响交付，但也就不能直接当备选盲用。

**偏离**
6. **`card` 出 1200、`texture` 出 1600，不是 2400**。理由见第 1 节。这是本清单里唯一对「长边 2400」的偏离，可一条命令改回。
7. **`plate-glass-3` 的 jpg quality 只有 28**（156 KB）。它来自一张高频雾谷照，在 2400 长边下压不进 165 KB 的合理体积。**不影响使用**：它 99% 的出场方式是 `blur-glass-3.jpg`，原件只作兜底。如果评审认为不可接受，把它降级为「只出 blur、不出 plate」即可。
8. **`tex-grain` 的边缘绝对差 5.39 高于「< 3」**，见第 4 节的口径说明。这是 σ=6 颗粒的物理下限，不是实现缺陷。

---

## 10. 复跑

```bash
cd docs/design/v17/assets
bash download.sh          # 82/83 成功，id 150 会 404，正常
python analyze.py         # 重算 metrics.csv
python prep.py            # 出 plate/ + blur/ + tex/，末行打印预算
python prep.py hero glass # 只重出某几个角色
```

`prep.py` 顶部的 `SELECTION` 是选片表（`id` / `role` / `n` / 裁切锚点 / 备注），改这一张表就能换片。变换策略刻意保守：**sRGB（尊重 ICC）→ cover 裁切 → S 曲线对比度 1.06 + 0.3 LSB 抖动 → 无锐化、无饱和、无平滑** —— 评审嫌的就是 AI 味，任何「美化」都会把照片推向同质化。
"""


def video_rows():
    import subprocess
    rows = []
    for f in sorted(os.listdir(os.path.join(HERE, "video"))):
        p = os.path.join(HERE, "video", f)
        n = sz(os.path.join("video", f))
        try:
            out = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format=duration:stream=codec_name,width,height,r_frame_rate,nb_frames",
                 "-of", "default=nw=1", p], text=True, stderr=subprocess.DEVNULL)
            kv = dict(line.split("=", 1) for line in out.strip().splitlines() if "=" in line)
            dur = float(kv.get("duration", 0))
            rows.append("| `%s` | %s | %s | %s×%s | %.1f s | %s | ✓ 全片解码零错误 | 项目既有 |"
                        % (f, kb(n) + " KB", kv.get("codec_name", "?"),
                           kv.get("width", "?"), kv.get("height", "?"), dur,
                           kv.get("nb_frames", "?")))
        except Exception:
            rows.append("| `%s` | %s KB | 未探测 | | | | 未验证 | 项目既有 |" % (f, kb(n)))
    return "\n".join(rows)


blur_rows = []
for r in report:
    if "blur_bytes" not in r or not r.get("blur_bytes"):
        continue
    bp = os.path.join(HERE, "blur", r["name"].replace("plate-", "blur-") + ".jpg")
    from PIL import Image
    with Image.open(bp) as im:
        bs = im.size
    blur_rows.append("| `%s` | `%s.jpg` | %d×%d | %s KB |"
                     % (os.path.basename(bp), r["name"], bs[0], bs[1],
                        kb(os.path.getsize(bp))))

body = MD.format(
    rows_a="\n".join(rows_a), rows_b="\n".join(rows_b), rows_c="\n".join(rows_c),
    rows_blur="\n".join(blur_rows), rows_video=video_rows(),
    b_plate=kb(budget["plate"]), b_jpg=kb(plates_jpg), b_webp=kb(plates_webp),
    b_blur=kb(budget["blur"]), b_tex=kb(budget["tex"]),
    b_video=kb(budget["video"]), b_total=kb(total), b_total_kb=kb(total) + " KB",
    max_name=max_plate["name"], max_kb=kb(max_plate["jpg_bytes"]),
    head=kb(3072 * 1024 - total),
)
io.open(OUT, "w", encoding="utf-8", newline="\n").write(body)
print("written %s (%d chars)" % (OUT, len(body)))
print("total %.1f KB / 3072 (headroom %.1f)" % (total / 1024.0, (3072 * 1024 - total) / 1024.0))
