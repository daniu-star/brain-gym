# v20 素材 · 本轮拒收归因（60 条）

## 0. 一句话结论

**60 条拒收全部是环境性失败（下载闸门 HTTP 429 限流），没有一条是「看完图判内容不合」而被弃的。**
内容层面的不合，是对同一批 60 条做的**事后分诊**（只凭标题 / 分类 / extmetadata，本环境无视觉能力），用途是回答「限流解除后哪 10 张可以直接入库」。

## 1. 漏斗（先给比例，再看原因）

| 阶段 | 数量 | 说明 |
|---|---|---|
| Commons 原始命中（27 组检索词，gsrlimit=40，去重后） | 930 | 6 个版位池：hero 200 / win 113 / card 151 / train 138 / settle 113 / band 215 |
| 前置门槛淘汰 | 858 | 明细见 §3 |
| 通过前置门槛 | 72 | 授权、尺寸、crop、标题合规均通过 |
| 其中排入下载队列 | 60 | 实际跑完的是 hero 52 + today-win 3 + today-card 5；**全部被拒（429）**，记入 `manifest.json.rejected` |
| 未排入队列 | 12 | train 3 / settle 8 / band 1，元数据已核验但脚本在进入下载阶段前中断，作为候选池保留；其中 3 条（hero-1 / win-1 / win-2）与上排 60 重叠、也已试下载并失败 |
| 真正拿到像素 | **0** | — |
| API 检索调用 | 27 次：成功 26 / 失败 1（HTTPError） | 失败发生在 `settle` 池某次查询，重试即恢复；另在调参阶段 `frosted glass`、`fog texture`、`fabric texture closeup` 三个词首次调用也抛过 HTTPError，重试后未再计入 |

## 2. 环境性失败 vs 内容不合（必须分开记的两本账）

### 2.1 环境性失败（与图片内容无关）

| # | 现象 | 命中条数 | 精确原因 | 是否已解决 |
|---|---|---|---|---|
| E1 | 下载直链 `upload.wikimedia.org` 返回 **HTTP 429**，body:「Too many requests - please contact noc@wikimedia.org … or instead use thumbnail images in sizes listed on https://w.wiki/GHai」，响应头 `retry-after: 600` | **60 / 60** | Wikimedia 对无缩略图尺寸的原始大图做限流；不是 404、不是 403 | **否**。等价旁路已验证：`https://commons.wikimedia.org/wiki/Special:FilePath/<文件名>?width=1920` → 200 / 463336 B / image/jpeg |
| E2 | 早期 `SSLCertVerificationError: certificate verify failed: certificate has expired` | 影响首轮全部调用 | **不是时钟问题**。系统时钟 2026-12-11，`upload.wikimedia.org` 证书有效期 Oct 10 2026 – Jan 8 2027、`commons.wikimedia.org` Dec 3 2026 – Mar 3 2027，均在有效期内；真实原因是默认 CA bundle 路径与 Python 3.14 装的位置不一致，显式传 `cafile=certifi.where()` 后即消除 | 是（代码内固定 `ssl.create_default_context(cafile=certifi.where())`） |
| E3 | 用 `ssl._create_unverified_context()` 验证「是不是证书问题」 | — | 关掉校验后**仍是 429**，反证 E2 与 E1 是两回事：限流才是当前唯一阻塞 | 是（已证伪） |
| E4 | 自伤 bug：`iiprop` 漏写 `mime`，代码读 `c["mime"]==''` 后把 100% 候选当非位图丢掉 | 首轮全部候选（一次全灭） | 工程缺陷，非环境也非内容 | 是（改为按 URL 后缀判类型） |
| E5 | 控制台 GBK，`print` 非 ASCII 文件名抛 `UnicodeEncodeError` | 影响 7 张中文标题的 CC0 酒店窗景 | Windows 控制台编码 | 是（print 只走 ASCII，落盘一律 `encoding='utf-8'`） |
| E6 | `read_image` 不可用（当前模型未声明图像输入）；`modlens_read_image` 供应商配置错误 | 全部 | 本环境**无视觉能力**，任何「看图判内容」都做不了 | 否（改为按标题 + extmetadata 判定） |

**合并口径**：E1 命中 60 条，即拒收表 100%；E2/E4 发生在 E1 之前的首轮，未产生 rejected 记录；E5 只影响日志；E6 是判定手段的限制，不是拒收原因。

### 2.2 内容不合（事后分诊，同一批 60 条）

| 类别 | 条数 | 占比 | 定义与实例 |
|---|---|---|---|
| C1 户外雾景 / 风景明信片 | **34** | 56.7% | 森林、湖泊、河谷、公路雾景，画面里没有窗、没有可指认材质，压不住大字。实例：`Morning fog over Keravanjoki river …`(5 张)、`Clearing mist over Bark Lake`(2)、`Cheow Lan Lake`、`Mortimer Forest morning fog`、`Genova's Fortress` |
| C2 3D 资产库 / 背板图 | **9** | 15.0% | Poly Haven 出品类：`Backplate • Old Room DSC 44xx`(8) + `Old room – Panorama (Sergej Majboroda via Poly Haven)`(1)。是给 3D 场景用的背板资产，违准入第 5 条（非 3D 渲染/资产） |
| C3 含人脸 / 以人物为主体 | **3** | 5.0% | `Gabriel waiting for a glass of water`、`Exhausted from work and exhausted from reading`、`Doctor talking on the phone … desk with notebook` |
| C4 绘画 / 版画 / 肖像翻拍 | **2** | 3.3% | `Pieter Brueghel the Elder - The Dutch Proverbs`、`A.A. Bezborodko after Lampi`。违准入第 5 条 |
| C5 品牌 / 商品 / 可读文字 | **1** | 1.7% | `Train the Trainer 2026 Swag Kit and Participant Merchandise …` |
| C6 主体与版位不符 | **1** | 1.7% | `Paneer with Chapati`（食物）→ 版位要的是纸/记录/笔 |
| **内容合格、仅卡环境** | **10** | 16.7% | 见 §4。这 10 条是 E1 解除后的直接入库池 |

校验：34+9+3+2+1+1+10 = 60。

## 3. 前置门槛淘汰明细（858 条，不在 60 之内）

| 原因 | 条数 |
|---|---|
| 非位图（DjVu 书页扫描 / SVG / TIF） | 561 |
| `crop_ratio > 0.35` | 205 |
| 长边 < 1600 | 45 |
| 标题含人脸 / 文字 / 徽标 | 30 |
| 授权不可用（非 CC0/PD/CC BY/CC BY-SA，或缺 LicenseShortName） | 17 |
| 缺摄影师署名（Artist 为空） | 0 |

两条结构性发现：
1. **`filemime:jpeg` 算子是必需品**。裸词 `desk notebook top view` 40 条命中里 0 张位图（全是书页扫描），加上算子后位图率接近 100%。561 条非位图绝大部分来自未加算子的早期检索。
2. **band 版位关键词策略失效**：215 条里 133 条死于 `crop_ratio > 0.35`。4.5:1 要求源图 ar ∈ [2.93, 6.92]，而 `linen texture` / `frosted glass` / `fog texture` / `water surface texture` 这类纹理词命中的几乎全是 1:1 或 4:3 方图，几何上不可能通过。改用 `panorama` 系词（`panorama mist field filemime:jpeg` 40→10）才打开局面。**结论：band 不要去「找纹理」，要去「找全景」或直接用程序化纹理横切。**

## 4. 被环境卡住的 10 张合格图（限流解除后可直接入库）

| # | Commons 文件 | 版位 | 授权 | 摄影师 | 尺寸 |
|---|---|---|---|---|---|
| 1 | `File:Vertical blinds at noon.jpg` | hero | CC BY 2.0 | Anderson Mancini | 3844×2372 |
| 2–8 | `File:GD … Light Era Hotel room window ….jpg`（7 张） | hero | CC0 | （extmetadata 中 4 张为空，需补） | 4000×3000 / 3264×2448 |
| 9 | `File:Glass of water with sunlight reflection - 2021 - 001.jpg` | win | CC BY-SA 4.0 | Adam S. Keck | 3024×4032 |
| 10 | `File:Sunlight dispersed by glass of water.jpg` | win | CC BY-SA 4.0 | Aris K | 2927×3090 |

注：候选表（`00-manifest.md` §3）的 12 张里，有 3 张与本表重叠（hero-1、win-1、win-2）——它们同样只卡在 E1，内容判定为合格。

## 5. 对「放宽标准」的回答

不放宽。本轮通过率 `10 / 60 = 16.7%`（内容口径）低于 40% 红线，但失效点已定位为 **E1 限流 + band 版位几何不成立**，不是标准过严：
- E1 有已验证旁路（`Special:FilePath?width=1920`），换下载路径即可，不必动标准；
- band 换关键词族（纹理词 → 全景词）后通过数从 0–1 升到 10–14，也不必动标准。
- 真正该改的是**检索策略**（加 `filemime:jpeg`、band 用 panorama 词），不是准入线。

## 6. 环境性失败与内容不合的记账规则（给后续轮次）

1. 只要「没拿到像素」，就记 `env:*`，**不得**计入内容淘汰率——否则会误判选图策略失效。
2. 内容判定只在拿到像素之后写；本轮所有内容分类显式标注为「仅凭元数据」，不得用于对外结论。
3. `crop_ratio`、`长边`、`授权` 是**可算的前置门槛**，与内容判断分开统计（§3 vs §2.2）。
4. 每次跑完必须记录 `api_ok / api_fail`，以及每个关键词的「原始命中 → 过门槛数」——band 的失败就是靠这个数字才定位到的。
