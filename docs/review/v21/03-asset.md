# 03 · 素材层问题清单（v21 / asset）

> 结论先说：**素材层现在是"1× 板的死图层"** —— 11 屏底图全部按 1440×900（手机屏 390×844）导出，屏幕只要放大 1.6×（1440p 显示器）叠加 DPR2 就变成 3.2× 重采样；而真正的素材源头（v17 plate）最宽也只有 2400 px，连 2× 板（2880）的 83% 都不到。所以这不是"某张图糊"，是**整个素材链在 2× 目标下先天不合格**，且 98.2% 的部署体积从不被请求，出处链断在两份自相矛盾的 manifest 上。

**口径说明（必须承认的限制）**：本环境无视觉能力 —— `describe_image` 返回 `HTTP 402 Insufficient Balance`，`modlens_read_image` 返回 "no pixel detail"（与 v17 rejects.md 记录的 E6 同因）。所以本清单里**没有任何一条来自"看图"**：语义判断来自 ①`docs/design/v17/00-manifest.md` 里对 12 张 plate 的画面文字描述、②`prep20.py` 的 SLOTS 映射表、③对像素本身做的可复现数值测量（尺寸/字节/块网格梯度/平坦块占比/FFT 高频能量/NCC 互相关）。凡是"这图像在讲什么"的结论，都在条目里写明了推理链，请按数值复核。

**测量脚本**：`C:\Users\13067\AppData\Local\Temp\probe_asset{,2,3,4,5,6,9,12}.py`，原始输出已落盘在 `docs/review/v21/_probe_asset{,2,3,4,5,6,7,8,9,10,11,12}.txt`，可逐条复算。

---

## 0. 现状总表（逐屏实测）

> 先记一个口径错位：项目口径是"**11 屏 1:1 还原**"，但 `assets/bg/` 里有 **12 张** webp、`assets/ref/` 里只有 **11 张** —— 多出来的正是 `04-evidence`（回执屏，`src/views/evidence.js` 有独立实现，v20 也有 `copy/out-04-evidence.md`）。也就是说 04-evidence **有素材、有实现、有文案，却没有设计定稿图**（详见第 16 条）。下表 12 行全部实测。

| 屏 | 板（CSS px） | bg webp 实际像素 | 字节 | B/px | 1× 板放大 | DPR2 放大 | 2×+1.6 舞台放大 | 64px 平坦块占比 |
|---|---|---|---|---|---|---|---|---|
| 00-cover | 1440×900 | 1440×900 | 19,252 | 0.0149 | 1.00× | 2.00× | **3.20×** | 0.0% |
| 01-landing | 1440×2010 | 1440×2010 | 20,214 | 0.0070 | 1.00× | 2.00× | **3.20×** | **43.7%** |
| 02-today | 1440×900 | 1440×900 | 21,376 | 0.0165 | 1.00× | 2.00× | 3.20× | 2.3% |
| 03-trend | 1440×900 | 1440×900 | 16,494 | 0.0127 | 1.00× | 2.00× | 3.20× | 6.2% |
| 04-evidence | 1440×900 | 1440×900 | 10,172 | 0.0078 | 1.00× | 2.00× | 3.20× | 23.1% |
| 05-ai | 1440×900 | 1440×900 | 15,944 | 0.0123 | 1.00× | 2.00× | 3.20× | 6.8% |
| 07-mobile | 390×844 | 390×844 | 6,578 | 0.0200 | 1.00× | 2.00× | 3.20× | 1.3% |
| 08-switch | 1440×900 | 1440×900 | 17,546 | 0.0135 | 1.00× | 2.00× | 3.20× | 26.3% |
| 11-train | 1440×900 | 1440×900 | 13,104 | 0.0101 | 1.00× | 2.00× | 3.20× | 4.2% |
| 12-flanker | 1440×900 | 1440×900 | **72,314** | **0.0558** | 1.00× | 2.00× | 3.20× | 25.3% |
| 13-nback | 1440×900 | 1440×900 | 20,558 | 0.0159 | 1.00× | 2.00× | 3.20× | 4.5% |
| 14-settle | 1440×900 | 1440×900 | 14,354 | 0.0111 | 1.00× | 2.00× | 3.20× | 15.3% |
| **合计** | | | **247,906 B（242.1 KB）** | | | | | |

舞台放大倍数的来源：`apps/web/src/main.js` `fitStage()` 里 `s = refstate ? 1 : Math.min(scale, 1.6)`，非窄屏 `scale = min(innerWidth/1440, innerHeight/900)`；`apps/web/styles/base.css:104-107` `.stage { transform: scale(var(--stage-scale,1)) }`。1920×1080 屏 → 1.2×；2560×1440 → **1.6×**（封顶）；再乘 DPR2 = 3.2×。

---

## A. 分辨率：素材链在 2× 目标下先天不足

### 1【P0】全部 12 张底图都是 1× 板尺寸，屏幕上必然被放大
**现象**｜12 张底图逐张都是板尺寸本身（1440×900，手机屏 390×844），没有任何 2× 版本；而 2× 屏（DPR2）要求 2880×1800。1× 源在 DPR2 下按定义就是 2.0× 重采样，1440p 显示器叠加 DPR2 时到 **3.2×**。
**证据**｜`PIL.Image.open(...).size` 实测：00-cover/01-landing/02-today/03-trend/04-evidence/05-ai/08-switch/11-train/12-flanker/13-nback/14-settle = 1440×900（01-landing 为 1440×2010），07-mobile = 390×844；没有一个文件宽 ≥1440×1.5。放大倍数 = 2880/1440 = 2.00（DPR2）、2880×1.6/1440 = 3.20（1.6 舞台 + DPR2）。生成方式见 `tools/gen_bg.py`：直接从 Ardot 导出帧 `C:/tmp/v20/frame/<id>.png`（device_scale_factor=1）读入后 `save(WebP, quality=82, method=6)`，**链路里没有任何一处做过 2× 导出**。
**建议修法**｜①`gen_bg.py` 增加 `BG_SCALE=2`，从 Ardot 以 2× 导出帧，输出 `bg/<screen>@2x.webp`，`render.css` 用 `image-set()`/`<picture>` 按 DPR 选图；②短期折中：把 `fitStage` 的 1.6 封顶改为 1.0 并要求 2× 图 —— 3.2× 重采样是"糊"的主因，先砍掉它比换图成本低；③给 `assets/bg` 加一条断言：`size.width >= board_w * 2`（DPR<2 时至少 ×1.5）。

### 2【P0】源片本身也到不了 2×：最宽 2400 px，只够 1.67× 板宽
**现象**｜就算把导出链改成 2×，v17 原片也提供不了 2880 px 宽：2400 / 2880 = **83.3%**，即源头仍是 1.2× 放大。11-train 更差，它在**生成时就已经被放大 1.2×**。
**证据**｜`docs/design/v17/assets/plate/` 实测：`band-1/2/3` 2400×900、`glass-1/2/3` 2400×1600、`hero-1/2` 2400×1350、`card-1/2/3` 1200×1200、`texture-1` 1600×1067。`prep20.py` SLOTS 里 `11-train → plate-card-1, target 1440×900`：1200×1200 → 1440×900，裁切窗口宽 1200 拉不到 1440，实际是 **1.20× 上采样**（`v20/assets/plate/11-train.png` 实测 1440×900 / 65,082 B）。12-flanker 也一样：`texture-1` 1600×1067 → 1440×620 尚可，但它是唯一以 grain 为主体的一屏（见第 7 条）。
**建议修法**｜①对 11-train、12-flanker 这两条"源宽 < 目标宽"的槽位，直接从 4K 原图重新裁切（若原图只有 1200，则视为**必须换图**，检索词见第 29 条）；②`prep20.py` 的 `sal_crop()` 加断言：`src_w < tw` 时报警并记录 `upscale_ratio`，把"生成期上采样"变成可审计字段；③SLOTS 增加 `min_src_w` 列（= target_w × 2），不满足就拒绝出图。

### 3【P1】"板"和"图"的 DPR 语义在代码里是隐式的，没有任何一处声明
**现象**｜CSS 没有任何 `image-set()`、`srcset`、`@media (min-resolution: 2dppx)`；`bg` 是 `background-image: url(...)` 写死单文件。于是"这张图该以几个物理像素显示"完全取决于运行时缩放，浏览器只能线性插值。
**证据**｜`apps/web/src/core/render.js:93-94` 只有 `bg.style.backgroundImage = 'url("./assets/bg/'+BGS[name]+'.webp")'`；`apps/web/src/views/evidence.js:43` 直接写死 `'url("./assets/bg/04-evidence.webp")'`；`grep -r "image-set\|srcset\|min-resolution" apps/web` 无结果。
**建议修法**｜底图改为 `<img>` 或 `image-set()` 双档（1x/2x），并在 `tokens.css` 里加 `--bg-dpr` 供 JS 选择；`evidence.js:43` 的硬编码合并进 `BGS` 表，避免第二处真相。

---

## B. 体积与预算：门禁量的不是首屏，预算的口径也没人执行

### 4【P0】"首屏 ≤120 KB"这条预算，现行门禁根本不量首屏
**现象**｜用户口径的 120 KB 首屏预算，与 `PERF_GATES` 里的 180 KB 不是同一个数；更要紧的是 `perf.py` 量的**不是首屏**，而是 `/today` 一屏在 DPR1 下的 HTML 传输量，且明确排除 `assets/ref/`。
**证据**｜`packages/core/constants.py:94` `PERF_GATES = {"js_gzip_kb": 80, "first_screen_kb": 180, "route_chunk_kb": 300, "lcp_ms": 2500, "task_start_ms": 800, "frame_p95_ms": 4.0}`；`tools/gates/perf.py` 的 `first_screen_kb` = 单次加载 `?refstate=1#/today` 时所有响应 `content-length` 之和，且跳过 URL 含 `/assets/ref/` 的资源；`device_scale_factor=1`。
**建议修法**｜①把被测路由改成 `?refstate=1#/00-cover`（真首屏）并**跑 DPR1 与 DPR2 两遍**；②阈值拆成 `first_screen_dpr1_kb` / `first_screen_dpr2_kb` 两条，后者按 120 KB 口径；③体积项里显式计入 `.webp`（现在只看 content-length，压缩后图不计成本是隐性漏洞）。

### 5【P1】按实测，首屏 1× 是 115–116 KB（勉强过 120），2× 会到 171.7–175.5 KB
**现象**｜1× 下首屏刚好压线通过；一旦按第 1 条补 2× 图，首屏立刻超 120 KB 预算 **43%–46%**，却又"恰好"低于 180 KB 门禁 —— 也就是说这个预算冲突会被现有门禁静默放过。
**证据**｜部署实测（gzip -9）：`js 67,400 B + css 10,906 B + index.html 601 B + 3 个子集 woff2 19,908 B` = 98,815 B；00-cover 首屏 = 98,815 + 19,252 = **118,067 B（115.3 KB）**；01-landing = 98,815 + 20,214 = **119,029 B（116.2 KB）**。按同 B/px 推算 2880 宽 2× 版：00-cover ≈77,008 B → 175,823 B（171.7 KB）；01-landing ≈80,856 B → 179,671 B（**175.5 KB**，距 180 KB 门禁只差 4.5 KB）。
**建议修法**｜①先把"底图从背景里拆出来"：现在 11 屏的图都被压到 mean L 33–73（见第 10 条），说明照片不透明度极低，**用一张 1/2 尺寸的图 + CSS 渐变/噪点叠加**就能保住观感，2× 也只花 1/4 字节；②把首屏图的 quality 从 82 降到 76~78 并改用 `-sharp_yuv`，先要回 15%–20% 字节，再谈 2×。

### 6【P1】部署体积 14.66 MB，98.2% 从不被请求，且同目录躺着 14.66 MB 的同名 PNG
**现象**｜`apps/web/assets/` 里真正会被请求的只有 12 张 webp（242 KB）+ 3 个子集字体（19.4 KB）；其余是 12 张全尺寸 PNG、13 张 glass 派生图、3 个完整字体，全部躺在静态站根下。
**证据**｜`assets/bg/*.png` = 14,663,557 B（13.98 MB），`assets/glass/` 13 个文件 = 383,944 B，`assets/fonts/*.woff2` 完整版 3 个 = 45,504 B；合计未引用 **15,093,005 B**，占 `apps/web/assets` 总计 15,370,819 B 的 **98.19%**。且 png 与 webp **同名同目录**（`00-cover.png` / `00-cover.webp` 并存），任何 CDN/缓存策略按扩展名或按 basename 匹配都会踩到；其中 `01-landing.png` 尺寸为 **1440×3905**，与 webp 的 2010 差 1.943× —— 是另一次烘焙的残留。
**建议修法**｜①`bg/*.png` 移出 `apps/web/`，指令级备份到 `docs/design/v21/backup/`（它们对线上零价值，对复现是唯一原件，别删）；②`assets/glass/` 整体移出（见第 25 条）；③加一条构建断言：`apps/web/assets` 下不允许出现未被 `src/**` 或 `styles/**` 引用的文件（可对 `dist` 做 per-file 引用扫描）。

### 7【P1】12-flanker 一张图吃掉 29.2% 的底图预算：是全图像素级颗粒直接烘进了位图
**现象**｜12-flanker 单张 72,314 B，是其余 10 张中位数（0.0125 B/px）的 **4.5 倍**、是最大的 07-mobile（0.0200 B/px）的 2.8 倍。原因不是画面复杂，而是**全图铺了满强度的噪点颗粒**：它在黑色底上，颗粒让 webp 无处可省。
**证据**｜① 12-flanker 72,314 B / 1,296,000 px = **0.0558 B/px**；② 高频残差（3×3 盒低通相减）`hf_absmean = 2.423`，其余屏 0.30–0.70（次高 07-mobile 0.994），是次高的 2.4 倍；③ FFT 能量在 0.25–0.5 cyc/px 区间占 **5.30%**，而 00-cover 0.20%、02-today 0.34%（26 倍）；④ 自相关峰很弱（列 p=70 时 r=0.138、p=52 时 r=0.119）→ 是**宽带噪声，不是有规律的网点**；⑤ 原图均值 L=33.49、36.0% 像素落在 0–15、27.9% 在 16–31，典型"黑底 + 颗粒"；⑥ 同一张图 y=120..143 / x=120..143 是纯 22 的平块，说明颗粒只铺在有内容的那片区域。
**建议修法**｜①颗粒从位图里**拿掉**，改由 `fx` 层用一张 512×512 可平铺的 grain PNG（`docs/design/v20/assets/textures/tex-grain.png` 现成，164,025 B，但可裁到 ~8 KB）叠加 —— 这是 `DEPTH_LAYERS` 里本来就写了的 `"grain"` 层；②若必须留在位图里，把该屏 quality 降到 62~68（颗粒场景 cwebp 对 quality 极不敏感，视觉几乎不变，预计降到 35–40 KB）；③12-flanker 是训练屏，底图颗粒会与实时动画抢注意力，本来就该更安静。

---

## C. 压缩痕：坏块是 webp 编码引入的（png 对照只有 1.0）

**测量方法**：对每张图算"块网格梯度比" = 沿 8/16 像素整数倍行列的相邻像素平均 |ΔL| ÷ 非整数倍行列的平均 |ΔL|。1.0 = 干净；>2 = 肉眼可见的块边界；>4 = 明显坏块。同一指标同时算 png 与 webp，就能把"块效应"归因到编码而不是原图。

### 8【P1】04-evidence / 14-settle / 03-trend / 05-ai 四张有明显 webp 坏块，且全部由编码引入
**现象**｜4 张图的 16 网格梯度比在 png 上 ≈1.0，转成 webp 后飙到 3.4–9.5，说明坏块不是设计里的结构线，是 `quality=82` 的产物。
**证据**｜g16 比值（png → webp）：**04-evidence 3.01 → 9.53**、**14-settle 1.92 → 4.05**、**03-trend 0.99 → 3.92**、**05-ai 1.70 → 3.43**、01-landing 1.24 → 2.89、00-cover 0.96 → 1.77、13-nback 0.86 → 1.37、11-train 1.10 → 1.89；只有 08-switch（0.84 → 1.07）和 12-flanker（0.98 → 1.21，颗粒掩盖）算干净。g8 同向：04-evidence 1.94 → 5.27。
**建议修法**｜①这 4 张单独提到 `quality=90`（体积增量对 04-evidence 这种 10 KB 的图可以忽略）；②更根本的是**别让 webp 编码大面积平坦渐变**：04-evidence/14-settle 的大片纸面/暗场应该用 CSS 渐变重绘，把 webp 只留给"有纹理的那一小块"；③`gen_bg.py` 里加 `-sharp_yuv -partition_limit 0 -segments 4` 之类参数并回归跑一次 g16 指标，把它固化成门禁。

### 9【P1】大面积渐变的 dither 被 webp 抹平：01-landing 从 3.53 级降到 2.41 级，条带更明显
**现象**｜设计稿本身是"2×2 级阶跃"的极浅渐变，PNG 里靠 dither 撑住过渡；webp q82 把 dither 当噪声压掉，只剩 2.4 级，条带直接暴露。
**证据**｜平坦 64×64 块内的平均唯一亮度级数，ref(设计 png) / bg png / bg webp：01-landing **267 块 × 2.22 级 / 833 块 × 3.53 / 333 块 × 2.41**；08-switch 106×11.98 / 137×13.34 / **166×9.31**；04-evidence 无 ref / 94×12.83 / 117×8.09。01-landing 竖直方向上 2009 个行差里有 **1483 行（73.8%）正好为 0**，最长连续零梯度 311 段（≥3 行），列带内最大 |ΔL| 203.55。
**建议修法**｜①这类"大面积低对比渐变"根本不该进位图：改成 CSS `linear-gradient` + 一层 CSS 噪点（`background-image: url(grain)` 或 `repeating-conic-gradient`），彻底消灭条带且体积更小；②若保留位图，webp 必须 `-dither 100`（cwebp 支持）并提到 q90；③门禁加一条"平坦块级数不得低于 png 的 70%"。

### 10【P1】01-landing 的 43.7% 面积是纯色死区：20 KB 只买到一条 52 行高的亮带
**现象**｜落地页底图 1440×2010 里 298/682 个 64px 块（43.7%）的标准差 <1.0，就是纯色；竖直扫描在 y≈700–1400 连续 700 行恒为 L=12，1500–1800 恒为 29。整张图真正"有像素内容"的只有顶部 ~450 行和底部一条亮带。
**证据**｜平坦块 298/682 = **43.7%**（1.22 Mpix / 2.89 Mpix）；列带 x=360..400 的行均：y=700→12.00，y=900→10.00，y=1000–1400 全 12.00，y=1500–1800 全 29.00，y=1900 局部 223.60（该行全宽均值仅 62）；亮带边缘在 y=1887/1888（ΔL=58.45）、1939/1940（ΔL=41.77）—— 是一条约 52 行高的实体块。另有 y=700、1478、1973 三处单行 ΔL 29.8/28.0/22.8 的全宽 1px 亮线被烘进位图。
**建议修法**｜①底部亮带单独裁成小图（约 1440×120，几 KB）＋背景交给 CSS 纯色，落地页图从 20.2 KB 降到 ~5 KB；②`y=1888/1940/700/1478/1973` 这些 1px 全宽线必须改成 CSS `border-top`，否则 1.6× 缩放时会被重采样成 1.6px 灰线、3.2× 时变 3.2px，两端永远不均匀。

---

## D. 语义匹配：11 屏实际是"同一片灰雾"，图不再承担语义

### 11【P1】宣称的照片在 8/12 屏里已经不可辨识，只剩色调氛围
**现象**｜把每张 bg 与它声明的源 plate 做 64×64 亮度 NCC 互相关，最高 0.652、11-train 只有 **0.053** —— 也就是说 11-train 的图上你已经无法从像素里认出"它来自哪张照片"。照片被叠加层压到了不可辨的程度。
**证据**｜bg vs 声明源 NCC：00-cover 0.636、01-landing 0.176、02-today 0.378、**03-trend 0.652**、04-evidence 0.217、05-ai 0.312、07-mobile 0.129、08-switch 0.292、**11-train 0.053**、12-flanker 0.103、**13-nback 0.642**、14-settle 0.318。对照：bg 与设计定稿图 `assets/ref/<screen>.png` 的 NCC 是 0.896–0.997、MAE 1.98–4.83（残差就是被擦掉的文字墨迹能量），说明 bg 与定稿是一致的 —— 不一致的是"照片还在不在"。
**建议修法**｜①先做决策：要照片（就把不透明度提到照片可辨，代价是文字对比度）还是要氛围（就删掉照片、改用渐变+噪点，省掉全部版权成本）；②现在这个中间态是**最差解**：既付了照片的字节和授权成本，又拿不到照片的任何视觉价值；③把 `bg_vs_source_ncc` 加进生成脚本输出，低于 0.35 时报警。

### 12【P1】03-trend「三十天趋势」这一屏，是全站最"像照片"的一屏，但那张照片在讲"在雾霾里跑步"
**现象**｜语义上"三十天趋势"应该让人看到"数据在变好/时间在累积"，而这一屏的底图恰恰是唯一还看得清主体的图之一（NCC 0.652，与 glass-1 更是 0.717）；按 v17 manifest 的文字描述，plate-band-3 是"雾霾中奔跑的人影（红色上衣）+ 极淡城市天际线"，plate-glass-1 是"雾中木栈桥"。这两者说的都是"人在路上、看不清前方"，与"趋势上升"是相反的情绪。
**证据**｜03-trend bg：mean L=**36.69**、max **130**、全图强边缘占比 **0.0000**（没有任何 >40 的边缘）→ 画面无结构、只有雾；而 NCC 显示主体仍可辨（0.652/0.717，远高于 11-train 0.053）。同时该屏被 `erase_trend.py` 在 470–830 行做过 min-filter 重建，擦除区 std 13.09 vs 区外 21.78，**中间那块比周围"更平"**。
**建议修法**｜①这一屏最该换成"可读的累积意象"（见第 26 条检索词：晨光里的窗棂/年轮/逐级上升的台阶），或干脆做成纯数据视觉（把趋势图本身做成背景主体）；②擦除区与区外的 std 差 8.7（13.09 vs 21.78）必须抹平，否则屏幕上会看到一个"被洗白的长方形"；③`erase_trend.py` 的 BAND=(110,470,1340,830) 与图表实际包围盒对不上时应有断言。

### 13【P1】00-cover / 03-trend / 13-nback 三屏之间互相关 0.70–0.86，高于它们各自与自己源片的 0.64
**现象**｜三张"不同来源"的图，彼此相似度反而比"和自己原图"更高 —— 说明叠加层（暗角+雾+灰）已经把画面压成了同一个色调模板，屏幕身份不再由背景区分。
**证据**｜bg 两两 NCC 前五：**00-cover ~ 03-trend 0.857**、03-trend ~ 13-nback 0.747、00-cover ~ 13-nback 0.700、12-flanker ~ 13-nback 0.682、03-trend ~ 05-ai 0.662；而它们与各自声明源片的 NCC 只有 0.636 / 0.652 / 0.642。全图亮度也高度同构：00-cover mean 52.8/p50 50、03-trend 36.7/35、13-nback 39.0/37、05-ai 43.4/38、11-train 51.3/49。
**建议修法**｜①承认"同一种雾=同一个世界"这个设定的话，就**不要再用 12 张不同照片**去凑它 —— 一张 512×512 可平铺的雾+噪点图 + 每屏不同的 CSS 渐变就够，字节从 242 KB 降到 <30 KB，版权和出处问题一并消失；②若要保留照片的辨识度，就必须逐屏差异化（不同时段/不同色温），并把不透明度提到可辨阈值以上。

---

## E. 裁切与复用

### 14【P1】锚点是死代码：12 个"构图锚点"从未生效，主体被切无法归因
**现象**｜`prep20.py` 的 SLOTS 表为每个槽位声明了 anchor（如 00-cover 的 `(0.50,0.54)`），想让主体落在指定位置；但 `sal_crop()` 只在"梯度最优点算不出来"时才用 anchor，正常情况永远取**梯度能量最大的窗口** = 永远切在纹理最碎的地方，人脸/地平线/主体位置完全不受控。
**证据**｜`docs/design/v20/assets/prep20.py` `sal_crop(im, tw, th, anchor)`：`bx, by = _best_window(...)`；`if bx is None: ... anchor ...` —— 即 anchor 只在 `bx is None` 分支被读。因此 12 个槽位的 anchor 数值全部无效。产物尺寸与 SLOTS 完全一致（见第 25 条）说明裁切确实执行了，但没有一次用的是声明锚点。
**建议修法**｜①要么把 anchor 变成**硬约束**（先按 anchor 定位，再做少量像素搜索），要么删掉该字段避免误导；②`prep20.py` 输出一张 `crop_report.json`（src_w/h、target_w/h、框位置、是否上采样），让"主体被切"可以事后复核；③对含主体的 plate（glass-3 背包客、band-2 人群、card-2 狮子）单独加 `keep_region` 手动框。

### 15【P1】同一张原图被两屏复用，且没有任何"复用/不重复"的记录
**现象**｜SLOTS 里 `plate-card-1` 同时供 04-evidence 与 11-train，`plate-glass-2` 同时供 07-mobile 与 14-settle，`plate-texture-1` 同时供 12-flanker 与 15-effects。三组复用，没有任何 manifest 记录"这两屏共享同一张照片"。
**证据**｜`prep20.py` SLOTS：`("04-evidence","plate-card-1",900,900)` 与 `("11-train","plate-card-1",1440,900)`；`("07-mobile","plate-glass-2",390,844)` 与 `("14-settle","plate-glass-2",900,900)`；`("12-flanker","plate-texture-1",1440,620)` 与 `("15-effects","plate-texture-1",1440,900)`。逐像素比对：bg 两两之间没有 <0.55 之外的重复（dhash-16 最小汉明距离 46/256，04-evidence~14-settle），说明复用发生在**源头**而非产物，屏幕上看不出来 —— 但授权/署名成本是 2 倍。
**建议修法**｜①SLOTS 增加 `reuse_note`，并在 `docs/design/v21/00-manifest` 里为每张源图记录"被哪几屏使用"；②复用同一张图的两屏至少在色温/裁切/不透明度上拉开差异，否则等于同一张壁纸出现两次；③若走第 13 条的"雾+噪点"路线，复用问题自动消解。

### 16【P1】04-evidence 有一张底图，但不在"11 屏 1:1"清单里，也没有设计定稿图 —— 素材口径与验收口径对不上
**现象**｜`assets/bg/` 12 张 webp，`assets/ref/` 11 张 png；缺的那张正好是 04-evidence。而 04-evidence 不是死文件：它有独立视图（`src/views/evidence.js`）、独立文案（`docs/design/v20/copy/out-04-evidence.md`）、独立底图（10,172 B），且这张底图的 **67.7% 是纸白** —— 是全站唯一"底图里装着内容"的屏。于是"1:1 还原"的验收范围（11 屏）与素材/实现范围（12 屏）不一致，04-evidence 永远不被比对。
**证据**｜`sorted(os.listdir('apps/web/assets/ref'))` = 11 个（00-cover/01-landing/02-today/03-trend/05-ai/07-mobile/08-switch/11-train/12-flanker/13-nback/14-settle，无 04）；`sorted(os.listdir('apps/web/assets/bg'))` 含 `04-evidence.png` + `04-evidence.webp`。`Image.open(bg/04-evidence.webp)`：L>200 的像素占 **67.7%**，白区 bbox **x 80..1359 / y 96..795（1280×700）**，中心均值 224.6，四边外侧均值 31.2/17.2/51.2/41.3（上下左右皆暗）→ 纸面是烘焙在位图里的 1280×700 白色矩形，纸外暗场也是。该图还能通过 `render.js` 的 `BGS` 表访问吗？不能 —— `evidence.js:43` 是**硬编码** `'url("./assets/bg/04-evidence.webp")'`，它是唯一绕过 `BGS` 表的屏。
**建议修法**｜①先定范围：要么把 04-evidence 纳入 1:1（补 `ref/04-evidence.png`），要么明确它是"清单外屏"并把它从 `bg/` 移走 —— 现在这种"半个屏"状态最糟；②纸面内容属**有信息量**的图，不该用 background 位图承载（见第 28 条）：纸面改 CSS 白盒 + 阴影、文字走 DOM，DPR2/缩放都不会糊，也读屏可读；③顺手把 `evidence.js:43` 的硬编码并回 `BGS` 表，避免第二处真相。

---

## F. 授权与出处：两份 manifest 互相矛盾，且都绑不到成品文件

### 17【P0】12 张源图只写了"Unsplash License"四个字，没有 photo id、没有作者、没有 URL
**现象**｜v17 的 manifest 把 12 张 plate 的许可列全部填成 "Unsplash License"，但既没有 Unsplash 的 photo id，也没有作者名与链接 —— 按 Unsplash License 的要求，这不构成可用的授权记录；商用尽调时无法定位任何一张图。
**证据**｜`docs/design/v17/00-manifest.md:17-28`：12 行表格，列只有"文件/字节/亮度 p50/噪声 σ/饱和度 + 画面文字描述"，许可列统一 "Unsplash License"，无 id/author/url。对照 `docs/design/assets/v14/manifest.json`：同样一个项目里，v14 每张图都有 `source_url`（如 `https://www.pexels.com/photo/28518971/`）、`author`（Elina Volkova / Lisa Fotios / Eva Bronzini …）、`license`（Pexels License）、`download_url`、`caption`、`source_w/h`、裁切 note —— **证明这个项目本来具备完整的出处记录能力，是在 v17 退化的**。
**建议修法**｜①补一张 `docs/design/v21/00-assets-source.md`，逐文件填 `photo_id / author / license / source_url / 下载日期 / 原图尺寸`；②在拿到 id 之前，这 12 张图**不得进入商业发布**（Unsplash License 不需署名但需可追溯来源，缺失记录等于无法证明来源）；③把"许可字段非空 + 含 URL"做成出图前置断言，宁可出图失败也不要出无出处的图。

### 18【P0】v20 的素材 manifest 是空的，另一份 manifest 描述的是一批"从未下载到"的图
**现象**｜v20 `manifest.json` 的 `assets` 是空数组；同一目录的 `00-manifest.md` 却列了 12 个 Wikimedia Commons 候选（带作者与许可），但它自己的表头写明"本轮未产出成品，全部卡在下载闸门（HTTP 429）"、"真正拿到像素 = 0"。所以现存成品用的是 v17 的那 12 张（无出处），而带出处的 12 个候选**都不是文件里的图**。
**证据**｜`docs/design/v20/assets/manifest.json`：`"assets": []`，`generated_utc 2026-12-11T02:43:08Z`，`textures` 4 条（tex-grain 512×512 164,025 B、tex-paper 145,916、tex-glass 49,609、tex-ink 88,985）；`docs/design/v20/assets/00-manifest.md` 第 3 节候选表列出 Anderson Mancini (CC BY 2.0)、cogdogblog (CC0)、Adam S. Keck (CC BY-SA 4.0)、Rocco Navigato (CC0)、Alfred Bergen Hutchinson (PD) 等 12 条，表头写"真正拿到像素 = 0"；`rejects.md`：60/60 条拒绝均为 HTTP 429 环境失败，内容筛选只依据标题。
**建议修法**｜①把 `00-manifest.md` 的候选表明确标注为"计划/未采用"，避免下游把它当成授权台账（现在两份文档并排放在同一目录，极易被误读）；②空 `assets: []` 应加 `"status": "blocked"` 字段，而不是留空数组；③下一轮素材必须先解决下载通道（429 是环境问题，不是内容问题），再谈质量。

### 19【P1】出处记录连"声明源"都自证不了：8/12 的声明源不在相似度前三
**现象**｜用像素互相关反查"这张 bg 到底来自哪张 plate"，多数屏的最相似结果不是 manifest 声明的那个；01-landing 声明的 `plate-band-1` 连前三都进不去。
**证据**｜逐 bg 对 24 张 v17 plate 做 64×64 NCC 取 top3（括号内为 prep20 声明源）：**01-landing** → 0.421 glass-3 / 0.315 glass-1 / 0.308 hero-1（声明 band-1，**不在前三**）；**02-today** → 0.553 glass-1（声明 hero-1，不在前三）；**04-evidence** → 0.506 band-3（声明 card-1，不在前三）；**05-ai** → 0.482 band-3（声明 hero-2，不在前三）；**08-switch** → 0.431 hero-1（声明 band-2，不在前三）；**11-train** → 0.275 glass-1（声明 card-1，不在前三）；**12-flanker** → 0.400 band-3（声明 texture-1，不在前三）；**14-settle** → 0.463 card-2（声明 glass-2 仅 0.318）；仅 **13-nback** 命中（0.642 glass-1）、00-cover 基本命中（0.636 glass-3，第一是 band-3 0.641，差 0.005）。
**建议修法**｜①这条不能只当"记录错"处理：低 NCC 主要来自叠加层（见第 11 条），但也意味着**没有人能证明成品图来自哪张源图** —— 出处台账必须由构建产物反查（把 `source_file` 写进生成脚本的输出），而不是事后手填；②`gen_bg.py` 输出一个 `bg_provenance.json`：`{screen: {frame_id, plate, crop_box, opacity, generated_utc}}`，让每一张 webp 都能顺着链回到原图。

---

## G. 字体素材：中文全部裸奔，衬线在多数机器上换了"字类"

### 20【P1】1267 个中文字形没有一个被自托管，三种系统会看到三种字形
**现象**｜自托管的只有 IBM Plex Mono 的三个**子集**（每档仅 64 个码位），中文完全走系统栈。三平台分别落到 Noto Sans SC（部分 Android/Linux）、PingFang SC（macOS/iOS）、Microsoft YaHei（Windows），三者字面宽、字重、行高都不同 —— 1:1 还原在中文排版上不成立。
**证据**｜`apps/web/styles/tokens.css:72` `--sans: "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif`；`apps/web/assets/fonts/` 只有 6 个 Plex Mono 文件；`plex-mono-*-sub.woff2` 实测 cmap **各 64 个码位**（含 `¥ · × – — …` 等中文标点，但**没有任何 CJK 汉字**）。`src/core/layout.js` 里有 **1065 个 CJK 字符**、`evidence-layout.js` 202 个，合计 **1267**；`layout.js` 297 个文本节点中 185 个 `f:"sans"`、68 个 `f:"mono"`、44 个 `f:"serif"`，无一由 woff2 覆盖。
**建议修法**｜①至少自托管 **Noto Sans SC 的 1–2 个必需字重子集**（用 fonttools 按 1267 个字 + 标点做 subset，估计 50–90 KB/字重），并配 `font-display: swap`；②若坚持系统栈，就在定稿图比对时**只用同一台机器**，并在验收文档里写明"中文排版未锁定，跨平台不保证 1:1"；③`font-family` 建议补 `"Source Han Sans SC","Noto Sans CJK SC"` 覆盖 Android。

### 21【P1】44 个衬线节点（15%）在 Windows 上退到宋体、在 Android 上可能退成黑体
**现象**｜`--serif` 首选 `"Noto Serif SC"` —— 这个名字在 Windows 默认安装里**不存在**（Windows 只有 SimSun/宋体、Microsoft YaHei），在多数 Android 上也没有；于是层层退化：Windows → SimSun（点阵化严重的宋体，44px 下笔画发灰），macOS → Songti SC（华文宋体，比 Noto Serif 粗且方），Android → 泛型 `serif`，中文常落到 Noto Serif CJK，装不上时回 sans —— **衬线直接变黑体，是"字类"级别的还原失败**。
**证据**｜`apps/web/styles/tokens.css:73` `--serif: "Noto Serif SC","Songti SC","SimSun",serif;`；使用点 8 处：`styles/base.css:160 .t-serif`、`styles/pages.css:36 (.share__logo)`、`:47 (.share__status)`、`:77 (.report__logo)`、`:85 (.report__status)`、`:123 (.set__h1)`、`styles/render.css:43-44 .tx--serif`；设计数据里另有 **44 个 `"f":"serif"` 节点**（`src/core/layout.js` 出现于第 15/127/169/211/239/295/309/323/337/351/365/379/619/662/874/1042/1478/1618/1632/2054/2222/2236/2350/2364/2492/2604/2688/2702/2716/2730/2744/2758/3166/3194/3208/3266/3450/3604/3674… 行）。`styles/fonts.css:2` 注释写"Windows 已装 VF 版"—— 那是**开发者本机**的事实，不是用户侧保证。
**建议修法**｜①自托管 Noto Serif SC 的 headline 子集（44 个节点用到的字 + 标点，估计 30–60 KB）；②或改用确定存在的开源衬线并自托管（如 Source Han Serif / LXGW WenKai）—— 关键是**不能依赖一个默认不存在的字体名**；③退一步也要把 fallback 显式写成 `"Noto Serif SC","Source Han Serif SC","Noto Serif CJK SC","Songti SC",serif`，并接受"Windows 上换成宋体"的排印降级，同时更新 `fonts.css` 的注释（现在的注释会让后人误以为已经解决）。

### 22【P2】mono 子集缺 9 个箭头 + 3 个中文单位，同一条标签里混排两种字体
**现象**｜Plex Mono 子集只收 64 个码位，而 mono 节点里实际用到了 `←`、`→`（共 9 处）和 `⌄`，以及带中文单位的 `1.6 杯`、`5 次`、`6 天` —— 缺字会**逐字回退**到 `ui-monospace`/系统字体：Windows 上箭头由 Segoe UI Symbol 提供、macOS 由 SF Mono/Apple Symbols 提供，同一句"→"在两端形状与宽度都不同；`杯/次/天` 则必然是"拉丁数字用 Plex Mono + 汉字用系统黑体"，基线不齐。
**证据**｜用 fontTools 读 `plex-mono-{400,500,600}-sub.woff2` 的 cmap：各 **64 个码位**，字符集为 `` ' %+-./0123456789:<=>ABCDEFGHIJKLMNOPRSTUVWYabcdehklnoprsvx¥·×–—… ``（无 U+2190/2192/2304/汉字）。从 `layout.js`+`evidence-layout.js` 抽出 **84 个 mono 节点 / 56 个唯一字符串**，其中 14 条缺字：`→`×7、`←`×1、`⌄`×1、`1.6 杯`、`5 次`、`6 天`。`fonts.css` 的 fallback 是 `"IBM Plex Mono","SF Mono",ui-monospace,monospace`。
**建议修法**｜①子集补 `← → ↑ ↓ ⌄ ⌃ ·` 等箭头码位（每字 <1 KB）；②`1.6 杯`/`5 次`/`6 天` 拆成两个 span（数字 mono、单位 sans）或统一改用 sans，不要让一条标签跨两个字体族；③把"子集必须覆盖全部 mono 文本字符"做成构建断言（现有 84 个字符串就是测试集）。

### 23【P2】3 个完整版 woff2（45.5 KB，是子集的 2.3 倍）躺在部署目录里，从未被引用
**现象**｜`assets/fonts/` 里每档字重都有 `-sub` 与完整版两份，CSS 只引用 `-sub`；完整版 45,504 B 永久占位且永不加载，还会让"字体到底多大"的核算失真。
**证据**｜`plex-mono-400.woff2` 14,812 B / `500` 14,988 / `600` 15,704（合计 **45,504 B**）vs 子集 6,364 / 6,416 / 7,128（合计 19,908 B，恰好是 3 档和首屏用的那 3 个）；`styles/fonts.css` 的 `src:` 只出现 `-sub.woff2`；cmap 对比：完整版 230 码位、子集 64 码位。
**建议修法**｜删掉（或移出 `apps/web/`）完整版；若担心未来扩字符，保留在 `docs/design/` 下并写明"子集由 fonttools 从这两份生成"。

### 24【P2】`font-display: block` 会让数字/拉丁在弱网下最长 3s 不可见，而中文又根本不用它
**现象**｜三个 `@font-face` 全用 `font-display: block`：首屏里 68 个 mono 节点（装订号、`4:00`、`01/MEASURE`、`MDC 4.4` 等）在字体到达前是**不可见**的，而占字数 85% 的中文压根不在这几个字体里 —— 等于用 3s 的 FOIT 只换到了 15% 的文字。
**证据**｜`apps/web/styles/fonts.css` 三个 `@font-face` 均 `font-display: block`；mono 节点 68（layout）+16（evidence）；首屏字体字节 19,908 B。
**建议修法**｜改 `font-display: swap`（mono 的度量差异远小于看不见 3s 的代价）；或对首屏关键数字用 `size-adjust` 做 fallback 对齐。

---

## H. 派生物一致性：三套派生图全都没用上，还有一份老 bug 的残留副本

### 25【P1】`plate/ -deep/ glass/` 三套派生图全部零引用，其中 13 张 glass 还部署进了静态站
**现象**｜prep20 花时间产出的三套派生（原始裁切 / 压暗 / 玻璃模糊）在 `apps/web` 里**没有任何一处引用**；而 `apps/web/assets/glass/` 下 13 个 JPG（375 KB）确实被部署出去了，是纯粹的静态站死重量。`DEPTH_LAYERS` 里写着 7 层（photo/grade/shaft/haze/glass/type/grain），实际物化出来的只有 1 层（bg.webp）。
**证据**｜`grep -r "assets/glass\|plate-\|-deep" apps/web/src apps/web/styles apps/web/index.html` 只命中 `constants.js:13 DEPTH_LAYERS` 的字面量、`names.js:211` 的注释、`tokens.css:66-67 --glass-blur/--glass-tint` —— **没有一个文件 URL**。目录实测：`apps/web/assets/glass/` 13 个文件（plate-00-cover-glass.jpg 33,071 … plate-15-effects-glass.jpg 34,156），合计 383,944 B。`DEPTH_LAYERS` 见 `apps/web/src/core/constants.js:13`。
**建议修法**｜①`assets/glass/` 整体移出部署目录（或删）；②要么把 glass 层真正做成 CSS `backdrop-filter: blur(var(--glass-blur))` + 独立图层（`--glass-blur: 22px`、`--glass-tint: 0.1` 已经在 tokens 里等着了，说明原计划就是 CSS 实现），要么把 `DEPTH_LAYERS` 降级为文档注释，别让"7 层景深"停留在口号上。

### 26【P1】老 bug 的残留副本还在：`docs/design/v20/assets/assets/{plate,glass}` 一整套 40 份重复文件
**现象**｜`prep20.py` 当年把 `assets/` 拼了两次，产出了 `assets/assets/plate/`、`assets/assets/glass/` 这样一份**完全独立的第二套**；bug 后来改掉了（现在的路径是 `assets/plate`、`assets/glass`），但旧目录没清 —— 现在磁盘上有两套同名同内容的派生图，任何人（包括本次审计之外的脚本）都可能改到错的那份。
**证据**｜`docs/design/v20/assets/assets/{plate,glass}/` 存在，且文件与 `docs/design/v20/assets/{plate,glass}/` 逐字节一致（同名同大小，如 `plate/12-flanker.png` 两边都是 333,040 B）。当前 `prep20.py` 的输出根已改为 `docs/design/v20/assets/`，故此目录必为历史残留。
**建议修法**｜①确认无引用后删除 `docs/design/v20/assets/assets/`；②`prep20.py` 里 `ROOT = Path(__file__).parent` 的属性做输出路径断言（`assert out.is_relative_to(docs)` 且不含重复 `assets/assets`）；③派生图加一个 `_generated.json` 记 hash，重复/错位目录一眼可查。

### 27【P2】派生链自身也有损：deep/glass 都基于已压缩 JPEG 再压一次，glass 还用 1/8 降采样冒充模糊
**现象**｜`-deep` 是在 JPEG(q82) 上做亮度/饱和调整后再存 JPEG(q82)，`-glass` 是把图缩到 1/8 → `GaussianBlur(3.2)` → 提亮 → 存 JPEG(q80)。两者都是"二次有损"，而 glass 的"模糊"＝小图放大，边缘会带马赛克感（如果将来真用起来）。
**证据**｜`prep20.py`：deep = `ImageEnhance.Brightness(0.62)` + `Color(0.86)` + `save(q=82)`；glass = `.resize((w//8, h//8))` → `GaussianBlur(3.2)` → `Brightness(1.06)` → `save(q=80)`。产物 `plate-12-flanker-glass.jpg` 23,146 B / `plate-12-flanker.png` 333,040 B（1/14）。
**建议修法**｜派生一律从 **PNG/TIFF 母版**出发，最后一步才编码；glass 若要真用，改用 CSS `backdrop-filter` 或对原始分辨率做真高斯（σ 随 DPR 变），不要用 1/8 缩略放大。

---

## I. alt / 可访问素材：全部是 background-image，读屏完全不可见

### 28【P2】0 个 `alt`、4 个 `aria-hidden`、底图图层无角色 —— 有信息量的图（纸面/手机框）对读屏是空白
**现象**｜所有图都是 CSS `background-image`（读屏一律忽略，连"这里有一张图"都不会播报）；`src` 下 `alt` 出现 **0 次**；`aria-hidden` 只有 4 处（且都在非图片元素上）。结果是：纯装饰图"该隐藏却没显式隐藏"，而 04-evidence 的纸面、07-mobile 的手机框这类**承载内容**的图"该描述却没有任何可读替代"。
**证据**｜`grep -c "alt=" apps/web/src/**` = 0；`aria-hidden` 4 处：`src/views/assess.js:23`、`src/views/train-nback.js:24`、`src/fx/index.js:122`、`src/core/chart.js:82`；底图层 `apps/web/styles/render.css:14-20 .screen__bg` 只有 `background-image/position/size`，无 `role`/`aria-label`；`render.js:106-107` 只会透传 `role|tabindex|ariaLabel` 三个 patch 字段，且没有任何屏为 bg 传过它们。
**建议修法**｜①装饰性 bg 显式 `aria-hidden="true"`（或 `role="presentation"`），把"装饰"与"内容"分开；②04-evidence 的纸面内容（回执编号、结论、日期）必须回到 DOM 文本，不能是位图；③若要保留 07-mobile 的手机框作为图，改成 `<img alt="回神在手机上的今日页：脑力指数 61，四分钟练习入口">`；④在 `render.js` 的 attrs 映射里给每屏 bg 强制写入 `aria-hidden`。

---

## J. 可替换性：哪几张换掉能立刻提升

### 29【P2】换图优先级与检索词（按"投入产出比"排序）
**现象**｜结合第 11–13 条的"照片不可辨"和第 8–10 条的"编码/条带问题"，真正值得换的只有 3 张，其余 9 张应该**改成非照片实现**（渐变+噪点），而不是找更好的照片。
**证据**｜照片仍可辨（NCC>0.6）的只有 00-cover 0.636、03-trend 0.652、13-nback 0.642；其余 9 屏 0.053–0.378，换图的视觉收益趋近于零。像素成本上，12-flanker 单张 72,314 B 占底图总预算 29.2%，是唯一"换掉就立刻省 30 KB"的图。
**建议修法**｜按此序执行：
1. **03-trend（趋势屏，语义错位最严重，第 12 条）** —— 换成"累积/上升"的可读意象，检索词：`ascending stone steps morning fog`、`sunrise through window blinds minimal`、`tree rings macro dark`、`long exposure light trails upward`。
2. **12-flanker（训练屏，颗粒烘焙，第 7 条）** —— 换成大面积纯暗场 + 极弱雾（把颗粒交给 fx 层），检索词：`dark empty studio wall texture`、`near black gradient backdrop`、`charcoal paper texture macro`；或直接不用照片，纯 `radial-gradient`。
3. **00-cover（首屏，唯一"照片讲得通"的一屏，但 3.2× 放大）** —— 保持构图（V 形山谷 + 逆光）+ 提高分辨率，检索词：`silhouette hiker mountain valley fog backlit`、`v-shaped valley mist dawn minimal`、`backpacker ridge fog wide`。
4. **01-landing（43.7% 死区，第 10 条）** —— 不换图：把底图拆成"顶部 1440×700 的雾带 + CSS 纯色"，能省 15 KB 且消灭条带。
5. 其余 8 屏 —— **不换图，改为 CSS 渐变 + 一张 512×512 grain 平铺图**；`docs/design/v20/assets/textures/tex-grain.png`（164,025 B）现成可用。
> 若最终走"全体去照片化"路线，则第 17/18 条的授权风险、第 11 条的"照片不可辨"、第 6 条的 14.66 MB 体积问题**一次全部消解** —— 这是本次审计里性价比最高的单一决策。

---

## 附：本次为取证而生成的临时文件（非交付物，可删）

`docs/review/v21/_probe_asset{,2,3,4,5,6,7,8,9,10,11,12}.txt` —— 逐条数值的原始输出，对应 `C:\Users\13067\AppData\Local\Temp\probe_asset{,2,3,4,5,6,9,12}.py`。（无视觉能力，所以没有生成任何"看图"产物；早期做过的拼图 PNG 已删，未参与任何结论。）
