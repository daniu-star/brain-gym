# v20 素材 · 选片决策书

> 角色：素材收集师（Asset Scout）。本文件**不是**成品清单，而是给入库执行者（主 agent）的**选片规则 + 已核验候选**。
> 现状：`tex/` 4 张已生成但超 40KB 上限（见 §7）；下载器 `fetch.py` / `fetch_lead.py` 已就位。成品入库由主 agent 执行，`plate/` `glass/` 落盘与文件命名以主 agent 的 `manifest.json` 为准（当前实际使用 `plate-00-cover` … `plate-15-effects` 的页面位序号命名）。
> 本轮我未产出成品，全部卡在下载闸门（HTTP 429 限流），非选片标准问题 —— 归因见 `rejects.md`。
>
> **版位名映射**（本文件的 6 个抽象版位 → 实际页面位，供入库时对号）：
> `hero` → 00-cover / 01-landing；`today-win` → 02-today；`today-card` → 03-trend / 04-evidence / 05-ai；
> `train` → 11-train / 12-flanker / 13-nback；`settle` → 14-settle / 15-effects；`band` → 07-mobile / 08-switch 的通栏材质带。

## 1. 版位与几何约束

目标宽高比决定「源图宽高比可行区间」。裁切算法保留梯度最强窗口，故只要源图 ar 落在 `[目标×0.65, 目标÷0.65]` 内，`crop_ratio ≤ 0.35` 可保证达成 —— 这是**入库前第一道可算的筛子**，比主观判断更硬。

| 版位 | 目标尺寸 | 目标 ar | 允许源 ar 区间 | 该版位要承担的页面职能 |
|---|---|---|---|---|
| `hero` | 1440×900 | 1.600 | 1.04 – 2.46 | 首页地子。压大字、压标题，必须同时有亮部和暗部 |
| `today-win` | 720×900 | 0.800 | 0.52 – 1.23 | 「今天」页竖向窗。玻璃杯/水/蒸汽/逆光，暖光方向明确 |
| `today-card` | 560×760 | 0.737 | 0.48 – 1.13 | 账本卡底。俯拍纸面/桌面，浅景深，安静不抢数字 |
| `train` | 1440×620 | 2.323 | 1.51 – 3.57 | 训练台通栏。桌面 + 键盘/笔/台灯，暗示「正在做一件事」 |
| `settle` | 900×900 | 1.000 | 0.65 – 1.54 | 结算。一张纸/一份记录压在桌上，笔/印/信封，有「留痕」感 |
| `band` | 1440×320 | 4.500 | 2.93 – 6.92 | 纯材质带。只要明暗与纹理梯度，**不要可指认主体** |

## 2. 六个版位的检索词与判定标准

统一加 `filemime:jpeg` 算子（关键：不加则大量命中 DjVu 书页扫描）。实测通过数（`原始命中→过门槛数`）见括号。

### hero — 1440×900
- 检索词 ①：`morning light room window filemime:jpeg`（40→16）
- 检索词 ②：`light through blinds filemime:jpeg`（40→11）
- 备选：`curtain window sunlight filemime:jpeg`(40→2)、`sunbeam interior room filemime:jpeg`(40→1)
- **要**：室内窗/百叶/窗帘被斜光切开，画面能指认「一扇窗」；亮部必须在画面上部或侧上部（下部留给标题），暗部占比 ≥25%。
- **拒**：纯户外雾景/森林/湖泊（那是风景明信片，无窗、无材质，压不住大字）；只有雾没有光源方向；一张图里出现 3 个以上窗格导致构图碎；Poly Haven 一类 `Backplate` 资产库图（来源类别不是静物摄影）。

### today-win — 720×900
- 检索词 ①：`glass of water table filemime:jpeg`（40→11）
- 检索词 ②：`water glass window light filemime:jpeg`（40→9）
- 备选：`glass water sunlight filemime:jpeg`(40→7)、`water glass shadow light filemime:jpeg`(40→1)
- **要**：竖向构图；玻璃杯嘴部/水面有高光或焦散；逆光能看出液体厚度；背景暗且虚。
- **拒**：`steam cup backlit`（实测 0 通过）、手持杯、餐桌全景带碗筷、含人物。/ 只有静物没有光的行为（平光棚拍）。

### today-card — 560×760
- 检索词 ①：`writing notebook filemime:jpeg`（40→7）
- 检索词 ②：`notebook desk filemime:jpeg`（40→4）
- 备选：`letter paper closeup filemime:jpeg`(40→4)、`open notebook desk`(40→1)
- **要**：俯拍或近 45°；纸纤维/本子脊/笔尖可辨；景深只留一条带在焦内。
- **拒**：`desk notebook top view` 裸词（实测 40 条里 0 张位图，全是书页扫描）；桌面摆满文具的「平铺陈列」；带可读文字/表格数字的纸面（会干扰 0–100 余额的读数语境）。

### train — 1440×620
- 检索词 ①：`desk keyboard lamp filemime:jpeg`（21→3）
- 检索词 ②：`hand writing paper closeup filemime:jpeg`（27→3）
- 备选：`desk lamp paper night filemime:jpeg`(3→1)、`desk keyboard lamp`(21→3)
- **要**：超宽构图；桌面横向展开，有一处人工物（键盘/笔/台灯）+ 一束局部光；允许手入画，但不得露正脸。
- **拒**：`desk lamp paper night`、`hand writing desk lamp`、`work desk evening` 裸词（实测 0–1 通过）；键盘/显示器上的品牌 logo 可读；整屏截图或 UI 画面。

### settle — 900×900
- 检索词 ①：`paper document desk filemime:jpeg`（40→23）
- 检索词 ②：`letter paper pen filemime:jpeg`（40→19）
- 备选：`old paper ink pen filemime:jpeg`(40→10)、`notebook pen table`(40→4)
- **要**：方形；一张纸/一封信/一个盒压在桌面上，边界清楚；有「被写下/被盖上」的物证（笔、印、封蜡、折痕）。
- **拒**：画作翻拍（油画/版画/肖像 —— 实测混进来 Brueghel、Bezborodko）；博物馆展陈照（有展签、玻璃反光、护栏）；可读的合同/票据文字。

### band — 1440×320
- 检索词 ①：`panorama mist field filemime:jpeg`（40→10）
- 检索词 ②：`panoramic fog lake filemime:jpeg`（26→4）
- 备选：`panorama wall texture filemime:jpeg`(24→2)
- **要**：超宽全景，或能从任意大图横切一条「无主体带」；只看亮度梯度与颗粒，越无物越好。
- **拒**：`linen texture` / `frosted glass` / `fog texture` / `fabric texture closeup` / `water surface texture` 裸词（实测通过 0–1，全被 crop>0.35 打死 —— 4.5:1 太极端，纹理词命中的源图几乎都是 1:1 或 4:3）；任何带地平线主建筑、船只、人物的全景。
- **结论**：band 是本轮唯一「关键词策略失效」的版位（133/215 死于裁切比）。入库时优先从**其它版位裁剩的大图**横切一条，或直接用 `tex/` 程序化纹理，不要再耗检索预算。

## 3. 已核验候选（12 张，每版位 2 张）

以下标题、授权、摄影师、尺寸、crop_ratio 均来自 Commons API `imageinfo` + `extmetadata` 实测，可直接入库。**未做视觉核验**（本环境无视觉能力），入库后请人工过一眼内容。

| 版位 | 文件（Commons） | 授权 | 摄影师 | 原始尺寸 | 预估 crop |
|---|---|---|---|---|---|
| hero-1 | `File:Vertical blinds at noon.jpg` | CC BY 2.0 | Anderson Mancini | 3844×2372 | 0.013 |
| hero-2 | `File:2014-365-104 Light Between the Lines (13865146603).jpg` | CC0 | cogdogblog | 5184×3456 | 0.062 |
| win-1 | `File:Glass of water with sunlight reflection - 2021 - 001.jpg` | CC BY-SA 4.0 | Adam S. Keck | 3024×4032 | 0.062 |
| win-2 | `File:Sunlight dispersed by glass of water.jpg` | CC BY-SA 4.0 | Aris K | 2927×3090 | 0.155 |
| card-1 | `File:DCW TaW notebook with pen.jpg` | CC0 | Vanshiikaa | 3072×4080 | 0.021 |
| card-2 | `File:Red Spiral-Bound Notebook.jpg` | CC BY-SA 4.0 | Zohasheikh | 3072×4080 | 0.021 |
| train-1 | `File:Camera zoom burst on a Microsoft computer keyboard in Tuntorp 9.jpg` | CC BY-SA 4.0 | W.carter | 5024×2592 | 0.165 |
| train-2 | `File:Buntstifte -- 2021 -- 9148.jpg` | CC BY-SA 4.0 | Dietmar Rabich | 6720×3780 | 0.235 |
| settle-1 | `File:Rocco Navigato, Letter Box, 1940, NGA 25815.jpg` | CC0 | Rocco Navigato | 3483×4311 | 0.192 |
| settle-2 | `File:Hutchinson Letter 4.jpg` | Public domain | Alfred Bergen Hutchinson | 1272×1600 | 0.205 |
| band-1 | `File:Ganoga Lake panorama.jpg` | CC BY-SA 4.0 | Ruhrfisch | 8585×1927 | 0.010 |
| band-2 | `File:Mist rolling in - Flickr - Edwin van Buuringen.jpg` | CC BY 2.0 | Edwin van Buuringen | 8192×1856 | 0.019 |

**待复核项**：`train-1` 键盘上可能可读 Microsoft 标识，若可见须降级为备选；`settle-2` 长边恰 1600，是准入线边界值，不得再缩；`settle-1` 为 NGA 文物照，需确认无展签/玻璃反光。

另有 7 张 **CC0 中国酒店窗景**（`File:GD … Light Era Hotel room window ….jpg`，4000×3000 / 3264×2448，hero 位）已过全部前置门槛，标题含中文（GBK 控制台会抛 UnicodeEncodeError，脚本内一律 `encoding='utf-8'` + ASCII print），是 hero 的第三备选池。注意其中 4 张的 `Artist` 在 extmetadata 里为空，入库前必须先补署名，否则违准入第 1 条。

## 4. 准入标准（硬门，任一条不过即弃）

1. 授权可举证到摄影师与原始页：`LicenseShortName ∈ {CC0, Public domain, CC BY, CC BY-SA}`，且 `Artist` 非空；须记录 `Artist` / `LicenseShortName` / `LicenseUrl` / `https://commons.wikimedia.org/wiki/File:…`。
2. `crop_ratio ≤ 0.35`（裁掉面积 / 原面积）。
3. 导出的 `.jpg ≤ 400KB`。
4. 长边 ≥ 1600。
5. 非纯渐变 / 纯色 / 插画 / 3D 渲染 / 绘画翻拍。
6. 不含正脸人脸、可读文字招牌、品牌 logo。
7. 每张能说出在页面里承担什么（压暗做地 / 玻璃内部 / 材质带）；说不出的删掉，不许当装饰。
8. **可抽性**：抽掉任何一张图，页面上任何数字的含义不变（测量产品的诚实性要求）。
9. 单关键词通过率 <40% 时换词，**不放宽标准**。

## 5. 下载与校验路径（给入库执行者）

- 搜索：`https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch=<kw>%20filemime:jpeg&gsrlimit=40&gsrnamespace=6&prop=imageinfo&iiprop=url|size|mime|extmetadata&format=json&formatversion=2`
- 取 `imageinfo[0].url` 直链下载；`User-Agent: ResnapDesign/1.0 (local design study)` 必须带，否则 403。
- `upload.wikimedia.org` 会 429（`retry-after: 600`）。**稳定旁路**：`https://commons.wikimedia.org/wiki/Special:FilePath/<文件名>?width=1920` → 实测 200 / 463336 B / image/jpeg。不要用 `thumb.wikimedia.org`（返回 HTML 错误页）。
- 非 Commons 备选：`https://picsum.photos/id/<id>/2400/1350`（Unsplash License，manifest 只记 id，无摄影师字段）。
- 视频：**未采用**（无法通过内容确认）。

## 6. 派生物规则

- `plate/plate-<role>-<n>.jpg` + 同名 `.webp`；jpg `quality=84 subsampling=2`、sRGB、长边 ≤2400；webp `quality=80`。
- 裁切：灰度 160×160 → `numpy.gradient` 取模 → 窗口梯度总和最大处 → 在该处裁。
- `glass/plate-<role>-<n>-glass.jpg`：缩小 1/8 → `GaussianBlur(radius=3.2)` → 亮度 +6% → 放大回目标尺寸，`quality=80`，长边 ≤900。
- `plate/plate-<role>-<n>-deep.jpg`：`brightness=0.62`，仅当主体仍可辨认时生成。
- 指标：`w,h,bytes,ar,lum_p5/p50/p95`(0–255)、`sat_mean`、`flat_frac`(亮度标准差<2 的 8×8 块占比)、`unique_colors`(5bit/通道量化)、`has_subject`（`flat_frac<0.35 且 p95-p5>90` → C，否则 A/B）。

## 7. `tex/` 现状（需重生成）

四张均为 512×512/8bit 灰度，但**全部超出 40KB 上限**，原因是逐像素均匀高斯噪点在 PNG 里不可压缩：

| 文件 | 当前字节 | 处理建议 |
|---|---|---|
| `tex-grain.png` | 164025 | 在 192² 晶格上生成噪点再 NEAREST 放大到 512（≈38.0KB，σ≈6）；或 160²（≈28.4KB） |
| `tex-paper.png` | 145916 | FFT 生成后需降阶量化（8→4 bit）再 optimize |
| `tex-glass.png` | 49609 | 点密度略降即可压到 40KB 内 |
| `tex-ink.png` | 88985 | 稀疏化 + 降阶量化 |

`tex-grain` 参数（重生成时照此）：双极性噪点、均值 128、σ≈6、8-bit 灰度、可平铺。
