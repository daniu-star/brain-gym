# 09 · 证据审计（认知科学视角）

> 审计对象：`kb/db/kb_meta.sqlite3`（constants 7 / claims 10 / claim_sources 6）与 `kb/db/kb_public.sqlite3`（doc 312 / chunk 10503 / parent 3634）。
> 方式：只读。未联网。DOI 除标注者外均未复核，入库前必须逐条用 DOI 反查标题。
> 结论先说：**库的门禁能挡住「乱说话」，挡不住「引错话」。** 10 条 claim 里 4 条是 A 级，其中 3 条的来源是别人论文的引言转述，不是一手证据。

---

## 0. 两条先修的硬伤

这两条不是分类问题，是**数据本身错了**。任何证据等级讨论在它们修好之前都无意义。

| # | 现象 | 证据 | 后果 |
|---|---|---|---|
| H1 | 一篇 A 级文献的正文被换成了流感病毒论文 | doc `01M953K9E24709B0V2HG` 声称是 Sala 2019 *Collabra* 二阶元分析（doi 10.1525/collabra.203），实际全文是 *Advanced Science* 10.1002/advs.202309477（NEP 蛋白磷酸化）。`parse_note=epmc:PMC11727112`，XML 内 DOI 已核。该 doc 全库词频：NEP 142、ATM 60、cognitive 1 | A 级池里唯一一篇「干净可引」的迁移元分析，**整篇作废** |
| H2 | 另一篇全文被换成毒理论文 | doc `01M953X44AV321ZS725X`（iJIM 移动认知训练应用）实际是 *Toxicol Rep* 10.1016/j.toxrep.2026.102330（尼古丁类似物）。`parse_note=epmc:PMC13520916` | 该 doc 的 201 个 chunk 全是毒理内容 |

根因：`kb/fetch.py` 的 `epmc_fulltext(doi, title)` 先按 DOI 搜，搜不到就用标题模糊搜，然后 `for r in resultList` 取**第一个**有 PMC id 的结果，全程不校验返回文章的 DOI/标题是否与请求一致。53 篇全文里 24 篇是 XML、29 篇是 PDF 原件；只比对出这 2 篇错配，但两篇都落进了「full + lic1」的可引用池。

**建议**：入库时断言 `abs(returned_doi - requested_doi) == 0`，不等就标 failed。这条比任何 NLI 都重要——NLI 校验的是「出处是否支持这句话」，前提是出处真的是那篇。

---

## 1. 库况：证据分布

| 维度 | 数字 | 读法 |
|---|---|---|
| doc | 312 | full 53 / abstract_only 160 / failed 99 |
| 证据等级 | L1 10 / L2 23 / L3 129 / L4 150 | 真正的 L1 = 7 篇 meta + 3 篇 systematic review |
| 许可 | lic1 120 / lic2 71 / lic3 121 | 可外引（<2）的只有 120 篇，其中 59 篇是 failed |
| 年份 | 2026 年 158 篇（51%） | 一半语料是当年文献，其中 7 篇 meta 有 5 篇 0 引用 |
| 研究类型 | opinion 150 / cross-sectional 129 / review 13 / rct 10 | opinion 与 cross-sectional 占 89% |
| 有 chunk 的 doc | 92 篇挂了 claim 来源；49 篇 0 chunk | L1 里有 3 篇是「0 chunk 的 A 级」——等级高但拿不到正文 |

**A 级 10 篇的实况**： Psych Bull 2018 unity/diversity（failed，0 chunk，810 引用）· 2017 PBR n-back 元分析（lic2，被门禁挡在外）· 2019 Collabra 二阶元分析（正文污染，H1）· 2026 老年 CCT 元分析（lic1，人群是老年人）· 2026 Brain Imaging & Behavior 综述（lic1，C-FAR 来源，0 引用）· 2026 即兴教学元分析（主题偏）· 2026 甲基苯丙胺 + 2026 运动 ALE 元分析（人群不对）· 2026 精神分裂症 QoL 综述（主题无关）· 2026 儿童音乐教育（failed，lic2）。

→ **同时满足「健康成人 + 认知训练 + 全文干净 + 可外引」的 L1：0 篇。** 目前撑门面的那一篇是 2026 年、0 引用、且引文本身是三手转述。

另外，`evidence_level` 不是评出来的，是**标题字符串匹配**出来的（`kb/ingest.py:75` `_classify`）：含 meta-analysis→1，含 systematic review→1，含 randomized/rct→2，含 review→2，其余 article→3。所以出现：

- 「Authors' reply to *Comment on* Prospective randomized clinical trial…」（2026，*Am Heart J Plus*）被判 `rct` / L2；
- Friedman & Miyake 2016 *Cortex*（构念核心综述）被判 `opinion` / L4；
- narrative review、scoping review、critical review 一律 L2，与 RCT 同级。

等级字段目前**不能作为对外声明的依据**，只能当排序权重。

---

## 2. 常量：nature 分类与取值

| 常量 | 值 | 现 nature | 判断 | 理由 |
|---|---|---|---|---|
| `SE_SINGLE` | 1.6 | derived | **错，应改 product_choice** | `formula_ref` 原文就带问号：「SE = SD_TIMES_SCORE / sqrt(k)?  待定：当前按五维 T 分（mean50/SD10）估计」。k 未定、复测 ICC 无出处、公式带问号 = 不是推导值。且按 T 分 SD=10 反推：SEM/SD=0.16 → 复测 ICC=0.974，常识复测 r 在 0.7–0.9（SEM 应为 3.2–5.5 T 分）。**1.6 是从「想要的精度」倒推的，不是文献值** |
| `MDC95` | 4.4 | derived | 分类可留，但**输入没有登记** | 数学链路成立：1.96×√2×1.6 = 4.43。问题是输入 1.6 本身是假设。且 PRD-v2.0 §118 写「MDC95 4.4 按 se_d≈0.5、τ²=0.6 推」——按 se=0.5 算出来是 **1.39 不是 4.4**。同一个 4.4 被两个不同输入解释，其中一个是算错的 |
| `LAMBDA` | 0.71 | derived | 可留，但 τ²=0.6 是设定值 | 公式 lambda = τ²/(τ²+se²)，se=0.5、τ²=0.6 → 0.706。**τ² 无出处**。同一张表里 se=0.5（LAMBDA）与 se=1.6（MDC95）并存，差 3.2 倍。分类不改进 note，但要在常量表里加一列 `input_basis`（literature / assumption / product_choice），否则「4.4 是推导的」这句话会被当成「4.4 有文献支撑」 |
| `Z80` | 1.28 | derived | 对，但**名字会害人** | note 自己写着「展示用 80% CI，不是 80% power（后者约 2.8）」。名字叫 Z80 又没有单位，下一个读代码的人一定会当 power 用。建议改 `Z_80CI`，或在 ledger 里加断言：任何用 Z80 的地方必须同时出现 `CI` 字样 |
| `TARGET_ACCURACY` | 0.80 | product_choice | 对，但**单值站不住** | `formula_ref` 里塞的是 p(1-p) 论证（这是解释，不是公式）。note 自己列了三条反例：SART 需约 0.9 GO、SDMT 不可自适应、PAL 有天花板。一个常量对至少 3 个任务不成立 → 应拆成 per-task，或降级为「默认目标值，任务可覆盖」 |
| `TIMING_BUDGET_MS` | 16.7 | engineering | 对，但**名字与 note 矛盾** | note 说「非端到端误差上限（另含 10–30ms）」。叫 BUDGET 却是单帧节拍，端到端预算应是 16.7+30 ≈ 45ms 量级。属命名问题，不是 nature 问题 |
| `WEIGHTS` | .25/.25/.20/.15/.15 | product_choice | 对 | note「文献无认知权重定论，不得引外部文献」写得对 |

**系统性缺陷**：表里只有 `derived / literature / product_choice / engineering`，**没有 `assumption`**。而实际语义里最需要单独一档的恰恰是「从假设推出来的数」（1.6 → 4.4、0.5 → 0.71）。缺这一档的直接后果是：`ledger.py:210` 的交叉检查只在 `nature=='product_choice'` 时触发，**把假设填成 derived 就能绕过「A/B 级不能挂产品自选」这条规则**。

---

## 3. claims：证据等级与措辞

`claims` 表没有 `evidence_level` 列（等级只在 doc/chunk 上），claim 用 `strength A/B/C/D`。这就是问题的形状：**strength 可以随手写，没有任何字段跟来源等级挂钩。** 6 条 `claim_sources` 的实际等级如下：

| claim | 现等级 | 来源 doc 等级 | 来源性质 | 应改 | 一句话理由 |
|---|---|---|---|---|---|
| C-MDC | supported **A** | L3（2018 *Front Hum Neurosci*，cross-sectional） | 教材级「定义句」 | **B** | 「SEM/MDC 可区分真实变化」是定义，定义能支持「可用」，不能支持「我们算对了」。A 级来源是 C 级论文 |
| C-NEAR-TRANSFER | supported **A** | L3（2020 *Exp Brain Res*，cross-sectional） | Introduction>Discussion 里转述 Schwaighofer 2015 元分析 | **B，且 is_secondhand=1** | 挂的是二手转述。原文自己在做文献综述。该引的是一手元分析 |
| C-NBACK-FAR | supported **A** | L2（2016 *PLoS ONE*，rct） | Introduction 引文 | **B/C，且二手** | 引的是 Introduction 里「Studies reporting … suggest」，同一段下一句就转去讲远迁移——引它支持「只承诺近迁移」逻辑不严 |
| C-FAR-TRANSFER | supported **A** | L1（2026 review，0 引用） | 「Previous syntheses characterized…」 | **A 可留，但标三手** | 方向安全（否定性声明），但引文转述的是更早的 synthesis。真正该引 Simons 2016 / Sala & Gobet 2019 |
| C-SART-INDEX | assumed C | L3（2016 *Exp Brain Res*） | 2 条 partial，**同一篇 doc** | **应改 unsupported 或重写** | 两条来源是同一篇的 Abstract 与正文重复块 → 独立来源=1。更糟：原文结论是「SART 作为持续注意测量的效用受质疑、更像反应策略」，方向与 claim 相反 |
| C-PRACTICE-EFFECT | assumed C | 无来源 | — | 保留 | 合理。但 C 级意味着「不能说」，而页面已经在用 |
| C-TIMING | assumed C | 无来源 | — | 保留 | 合理 |
| C-LAMBDA | assumed D | internal | — | 保留 | 与常量 nature=derived 不自洽，属表述问题 |
| C-WEIGHTS | assumed D | internal | — | 保留 | 正确 |
| C-DIAGNOSIS | unsupported D | 无 | — | 保留 | statement 为空、只有 forbidden，是对的。但页面仍出现「开处方」 |

补充三条结构问题：

1. **`is_secondhand` 形同虚设。** `kb/chunk.py:24`（`_SECONDHAND`）的正则只认 `previous studies / prior work / earlier research / according to / as reported by`。漏掉了认知论文最常用的三种转述句式：`A meta-analysis (X et al. 2015) showed`、`Previous syntheses characterized`、`Studies reporting … suggest`。实测：含在文引用（(Author, 20xx) / et al. 20xx）但 `is_secondhand=0` 的 chunk **1747 条**，标 1 的只有 71 条。
2. **门禁没有跨表规则。** `kb/ledger.py:160 errors()` 只查三件事：常量缺 value / nature 非法 / derived 缺 formula；supported claim 必须有 1 条 direct 且来源 lic<2；product_choice 的 A/B 级不能 supported。**没有**「claim.strength 不得高于来源 evidence_level」、**没有** is_secondhand 检查、**没有** retracted_at 检查、**没有** valid_to_snapshot 检查（该列全为 NULL，等于没有）。
3. **同一篇论文被算成两条独立来源。** 44 篇 doc 的摘要句在正文块里重复出现（同一篇被切两遍）。C-SART-INDEX 的两条 partial 就是这种。去重前，「多条来源互证」这个数字都是虚高的。

---

## 4. 对外页面最危险的三句话

按「被告 > 被打脸 > 自相矛盾」排序。

### 危险 1（合规/被告）：「测一次，开处方。」

- 出处：`docs/design/html-v8/01-landing.html`（仍然在首页），同页还有「脑力余额 · 0–100」。
- 问题：`docs/PRD-v2.0.md:68` 已经裁决改成「测一次，看看今天该怎么用脑子。」，理由是「用户代表最大的劝退点：处方两字以为卖疗程」；`:429` 禁用词表也明确禁「处方」。**PRD 改了，页面没改。**
- 会被怎么打：「处方」+「脑力余额」+「偏涩/平/清」状态分级 + 「今晚早 40 分钟」行为建议 = 在监管口径里构成**评估 + 干预建议**的组合，最容易被认定为医疗/健康测评类产品。而 `C-DIAGNOSIS` 是 unsupported。
- 替代：「测一次，看看今天该怎么用脑子。」（照 PRD 原文）。「脑力余额」→「今日状态分，参照是你自己的历史」。全站常驻「非医学检测，不替代诊断。」（`:430` 要求 20 屏常驻，现在 0 屏）。

### 危险 2（学术/被打脸）：「真正动的是「注意控制」：58，是最近五次最低。」

- 出处：`docs/design/html-v8/06-ai.html`；配套 `02-today.html` 的「72·68 / 58·54 / 64·63 / 46·44 / 51·49」。
- 问题一（构念）：库内标题含 `attention control` 的文献 **0 篇**。产品测的是 SART 类持续注意任务，而库内唯一一篇 SART 方法学论文的结论是「SART 更像反应策略、作为持续注意测量的效用受质疑」。把 SART 抑制失败率叫「注意控制」，是**把一个有争议的任务指标升格成一个能力维度**。
- 问题二（信度）：`03-settlement.html` 显示当日只练「注意控制 1 组」。「单组 4 分钟 → 维度分位次（最近五次最低）」这个推断，需要单次测量的复测信度足够高。而这正是认知测量最著名的坑（Hedge/Powell/Sumner 2018 的 reliability paradox：群体效应稳健，个体差异信度很差；Enkavi 2019 实测多数任务级 r < 0.5）。**用一次测量去排位次，排出来的是噪声的位次。**
- 会被怎么打：随便一个认知测量方向的审稿人拿自己实验室的复测数据就能反驳。这是「学术打脸」里最便宜的一种。
- 替代：「今天这一项比你的历史区间低，但单项测量误差大，不足以判断是哪个维度在变。」——把「哪个维度动了」降级成「整体在区间下方」，并明确单项不可归因。

### 危险 3（自相矛盾，最容易被自己的门禁打死）：「偏涩 · 比平时低 4 分」与「还在误差里（±0.9）」与 `MDC95 = 4.4` 同库并存。

- 出处：`01-landing.html`「偏涩 · 比平时低 4 分」；`03-settlement.html`「还在误差里（±0.9）」；`02-today.html`「7 天 66 / 区间 62–71」；台账 `MDC95=4.4`；PRD `:118` 的 4.4。
- 问题：三套误差尺子同时对外。
  - 按 `SE_SINGLE=1.6`，配对 Δ 的 80% CI 是 ±2.9，MDC95 是 ±4.4；
  - 按 `LAMBDA` 的 se=0.5，配对 80% CI 是 ±0.9，MDC95 是 ±1.39；
  - 三个数（0.9 / 1.6 / 4.4）差 4.9 倍。
  - 而页面一边说「还在误差里（±0.9）」，一边把 **−4 分**叫「比平时低」（按自己写的 MDC95=4.4，−4 仍在误差内，不该叫状态变化），同时 02 页把 4/4/1/2/2 的分差全部当成当前值 vs 基线展示。
- 会被怎么打：不需要外部证据。把自己三个页面的数字放一起，就是自我否证。
- 替代：**先定死一个尺度，再定死一个门槛，全站只用一个。** 建议：所有对外 Δ 只报配对 80% CI，且门槛统一写成「需超过 ±X（当前 X 待定，见 05-LEDGER）」；`MDC95` 在常量表里补 `input_basis`，页面不许出现未经登记的数字。

**附：还有三处「敢说有据」站不住**（不在前三，但都在对外页）

| 原句 | 位置 | 问题 |
|---|---|---|
| 「睡得够的周更好 · 有据」 | 01-landing | 库内 `sleep` 标题 **3 篇全是 L4 opinion，各 1 个 chunk**，无健康成人睡眠→认知表现的因果证据。标「有据」是硬伤 |
| 「昨晚只睡 5 小时 40 分。这比多练一组更能解释今天。」 | 06-ai | 单夜、N=1、无对照的因果归因。库内 0 篇支撑 |
| 「有据 = 近迁移：在同类任务上可测的提升」 | 05-evidence | 方向对，但 C-NEAR-TRANSFER 的来源是二手转述 + L3 论文。这句话本身没错，**它背后那条 claim 撑不住 A** |

---

## 5. 五维：能声称 / 不能声称

前提：维度名先对齐。库里的证据支持的是「任务表现」，不是「能力维度」。下表左列是产品现用名，括号内是我建议的公开口径。

| 维度 | 能声称（一句） | 不能声称（一句） | 库况 |
|---|---|---|---|
| 工作记忆 | 在这类未训练但结构相同的任务上，训练后可检出小幅即时提升。 | 不能声称提升智力、提升日常记忆，也不能声称「每日 4 分钟」有剂量效应（库内无剂量研究）。 | 21 篇。唯一干净可引的是 2016 *PLoS ONE* RCT（L2）与 2021 横断面；核心元分析 lic2 被门禁挡在外 |
| 注意控制（建议改「持续注意」） | 我们测的是持续注意任务上的抑制失败率与反应时波动。 | 不能声称这是一个单一能力维度，也不能用单次成绩判断「注意力变好/变差」。 | 标题含 `attention control` 0 篇；持续注意 36 篇多为 L3 横断面，且 SART 效度本身有争议 |
| 加工速度 | 在符号—数字类任务上，速度指标可测、且随年龄下降（横断面证据）。 | 不能声称训练能提升加工速度并迁移到日常，也不能把速度慢解释成「脑龄」。 | 15 篇，多为病人群（SDMT 是 MS 临床试验终点，L3），健康成人证据薄 |
| 认知灵活（切换） | 任务切换任务测的是切换代价，切换代价是可测的。 | 不能声称「灵活 = 能适应生活变化」，也不能声称游戏化训练迁移到日常（库内一篇 preschool 研究明确 no far transfer）。 | 标题 4 篇，仅 1 篇有正文（2017 game-based，L1 lic1） |
| 情景记忆 | 目前只能声称「本产品不测情景记忆」。 | 任何「记忆力提升」「练了记得更牢」的表述都不成立。 | 标题 0 篇。唯一训练证据是 2026 chatbot RCT（老年人群，PAL 测验），其摘要明确写其余认知结局含记忆**均无显著变化** |

两条给文案的硬规则：

1. 五维的对外名必须是「任务名」，不是「能力名」。可以说「切换任务上的代价」，不能说「你的认知灵活性」。
2. 任何维度都**只允许**出现「你在这项任务上的表现」，不允许出现「你的 X 能力」。这条规则可以直接写成 NLI 之外的一个正则门禁：页面上出现「你的 + 能力/力/智力/记忆」即拒。

---

## 6. 父子切分：认知科学文本特有的三个陷阱

`kb/parents.py`：`PARENT_MAX=1400`（`:23`），`PARENT_MIN=200`（`:24`，**从未被引用，死常量**），flush 里唯一的下限是 `if len(body) < 40`（`:81`），上限判断是 `if size >= PARENT_MAX` **先 append 再判**（`:103`）→ parent 必然超上限。实测 parent 3634 个，平均 1418 字，73.8% 超 1400，最长 23330 字（一篇阿拉伯语论文的三个巨型 chunk 没切开）。平均 2.69 个 child。

### 陷阱 1：分号被当句末，Results 的一句话被切成三段（最严重）

`kb/common.py:134`：

```python
_SENT_SPLIT = re.compile(r"(?<=[。！？!?；;])\s*|(?<=\.)\s+(?=[A-Z\u4e00-\u9fff])")
```

**分号 `;` 被当作句子边界。** 而认知论文的 Results 恰恰用分号串一串统计量：

> `…with greater sensitivity to interference in the older group; condition (F(1,158) = 25.3; p < .001; η² = 0.138) …`

实例：doc `01M953X3H0AWXZSM8V9K`（2014，226 块）的 ord=131 块**开头就是 `p < .01;η 2  = 0.05)，with greater sensitivity…`**——因变量名和 F 值留在上一块，这一块单独拿出来不可判读，而它进了 claim 来源池。同一块前面还夹着 `【表】【图表】` 标记插在句中。

实测规模：以统计量开头（`p<`、`F(`、`M=`、`d=`、`η`、`χ`、`Q_M`）的 chunk **33 条**，小写字母开头 **356 条**；sec_path 含 `Result` 的块 1939 个，其中以统计量或 `This difference / The interaction / Neither / There was no / Post hoc` 开头 **56 条**。

**为什么这是认知科学特有**：教育、临床、工程的 Results 也写统计量，但认知论文几乎每个段落都在报「条件 × 组别」的交互，一个交互就是 3–5 个分号项。切在分号上，等于把「谁比谁」和「差多少」分家。

### 陷阱 2：parent 边界把 Discussion 的限定条件切走，留下一个无条件结论

167 条 chunk 以 `However / Although / Moreover / Therefore / Critically` 开头，且切分点就落在**同一个 sec_path 内部**——即它们是被 parent 的 1400 字边界，而不是小节边界切开的。全库以连接词开头的 chunk 约 657 条。

认知论文的 Discussion 是「先给结论，再给三条限定」（仅限健康成人 / 仅限年轻人 / 效应仅在 n>X 时出现）。`PARENT_MAX` 从中间一断，结论块进一个 parent，`However, this effect was only observed in younger adults` 进下一个。检索时命中结论块，NLI 判 SUPPORTS，限定条件永远没进上下文。

`PARENT_MIN=200` 这个「短于此数与下一段合并」的保护本来该缓解它，但它是死常量。

### 陷阱 3：sec_path 层级解析错，Results 和 Discussion 被合并成一个 parent

`kb/chunk.py` 只认 `##`–`####` 行做标题，heading stack 用 `stack[:lvl-1]+[title]`。XML 里的多层小节一错位，`sec_path` 就荒唐了。实测 900 个不同 sec_path，885 个两层以上，顶级小节互嵌套 11 种共 612 块：

| sec_path | chunk 数 |
|---|---|
| `Introduction > Discussion` | 406 |
| `Introduction > Conclusion` | 45 |
| `Method > Discussion` | 43 |
| `Method > Results` | 30 |
| `Introduction > Results` | 23 |
| `Abstract > Discussion` / `Abstract > Methods` / `Abstract > Introduction` | 20 / 19 / 9 |

典型：PBR 2017 n-back 元分析（doc `01M953X335XW97TSKP8N`）前 50 块 `sec_path=None`，之后全部挂在 `Method` 下（`Method`、`Method > Results`、`Method > Discussion`、`Method > References`）——**全文的 Results 与 Discussion 都被标成 Method 的子节**。2020 *Exp Brain Res* 与 2016 SART 论文的 Results 挂在 `Introduction` 下。

而 `parents.py` 是**按 sec_path 字符串分组**的（`:103` 前的小节变化判断），所以 `Method > Results` 与 `Method > Discussion` 会被并进不同 parent 但共享同一个父名；若同一 doc 两种解析层级并存，还会出现同名父节分裂。parent 的 `sec_path / kind / page` 全取 `group[0]`，一个 parent 的元数据由第一个 child 决定。

**后果**：C-NEAR-TRANSFER 的来源 chunk 的 sec_path 就是 `Introduction > Discussion`——引言里的一句文献回顾，被挂在了 Discussion 名下。审计时看 sec_path 会误判「这是作者自己的结论」。

### 补充两条（不是认知特有，但在这里放大）

- **同一摘要被切两遍**：44 篇 doc 的摘要句在正文块里重复。C-SART-INDEX 的两条 partial 就是这么来的，「两篇互证」实际是一篇。
- **Method 的量表条目被当正文段落**：64 个 `(1)(2)(3)`/`1 = never / 0 = not at all` 型条目块 < 900 字。认知论文的 Method 常有信度、计分、trial 数这些**决定测量精度**的信息，被切成碎片后不参与任何 claim，于是「SE=1.6 从哪来」永远查不到。

---

## 7. 建议补的 10 篇

选取标准：每条都能直接约束我们**已有的**一句话或一个常量。库里目前 0 篇（已用作者名在 doc 表检索确认：Melby 0 / Simons 0 / Salthouse 0 / Warm 0 / Weir 0 / Karbach 0 / Schwaighofer 0 / Roediger 0 / Unsworth 0 / Redick 0；Sala 1、Miyake 2 但都是 failed 或 abstract_only）。

| # | 文献 | 为什么关键 | 卡住哪一句/哪个常量 | DOI |
|---|---|---|---|---|
| 1 | Hedge, Powell & Sumner 2018, *Psychological Bulletin*, "The reliability paradox: Why robust cognitive tasks do not produce reliable individual differences" | 认知任务的核心矛盾：群体效应稳健 ≠ 个体差异可信。**这是本产品的命门**——我们做的是个体测量，不是组间比较 | 「±0.9」「58 是最近五次最低」全部基于个体差异信度；`SE_SINGLE=1.6`（ICC 0.974）在文献里不成立 | 需检索确认 |
| 2 | Enkavi et al. 2019, *PNAS*, "Large-scale analysis of test–retest reliabilities of self-regulation measures" | 大样本实测：多数任务级复测 r < 0.5，要达可用信度需远超常规的试次数 | 「一次 4 分钟出五维分数」；也解释了为什么 4 分钟测量下 Δ 的分辨率不可能到 ±0.9 | 需检索确认 |
| 3 | Simons et al. 2016, *Perspectives on Psychological Science*, "Do 'brain-training' programs work?" | 行业共识声明，被告时对方最先引的一篇。正面处理「脑训练」类声明的边界 | 「有据 / 待证 / 不说」三栏的整个框架；首页文案 | 未联网复核 |
| 4 | Sala & Gobet 2019, *Trends in Cognitive Sciences*, "Cognitive training does not enhance general cognition" | 三阶元分析视角：连「二阶元分析的平均效应」都被质疑 | `C-FAR-TRANSFER` 的 A 级来源（现在引的是一篇 0 引用 2026 综述的三手转述）；库里只有被污染的 2019 Collabra | 未联网复核 |
| 5 | Melby-Lervåg, Redick & Hulme 2016, *Perspectives on Psychological Science*, "Working memory training does not improve performance on measures of intelligence or other measures of 'far transfer'" | 直接对上「n-back 训练能否提升流体智力」这个问题，是 `C-NBACK-FAR` 的 forbidden 那条的正面证据 | `C-NBACK-FAR`（现挂 2016 *PLoS ONE* 的引言）、`C-FAR-TRANSFER` | 未联网复核 |
| 6 | Melby-Lervåg & Hulme 2013, *Developmental Psychology*, "Is working memory training effective? A meta-analytic review" | 近迁移效应量的原始估计与**衰减**（即时 vs 追踪）。`C-NEAR-TRANSFER` 里「持续的效果」四个字就靠它 | `C-NEAR-TRANSFER` 的「即时且持续」——现在无一手证据 | 10.1037/a0028228（未联网复核） |
| 7 | Miyake et al. 2000, *Cognitive Psychology*, "The unity and diversity of executive functions and their contributions to complex 'frontal lobe' tasks" | 「抑制 / 更新 / 切换」三维结构的原始出处。没有它，五维划分在文献上无根 | 五维本身的合法性；「注意控制」与「认知灵活」的边界 | 10.1006/cogp.1999.0734（库内已有该条，但 0 chunk） |
| 8 | Salthouse 1996, *Psychological Review*, "The processing-speed theory of adult age differences in cognition" | 加工速度维度的理论出处，也解释速度与其它维度的共变（为什么五维不独立） | 「加工速度」维度；`WEIGHTS` 为什么不能声称独立权重 | 10.1037/0033-295X.103.3.403（未联网复核） |
| 9 | Warm, Parasuraman & Matthews 2008, *Human Factors*, "Vigilance requires hard mental work and is stressful" | 持续注意随任务时长下降（vigilance decrement）的经典综述，直接关系「4 分钟够不够测」和「状态」判断 | 「注意控制」维度；`TARGET_ACCURACY=0.80` 与 SART 需 0.9 GO 的冲突 | 需检索确认 |
| 10 | Van Dongen et al. 2003, *Sleep*, "The cumulative cost of additional wakefulness: dose-response effects on neurobehavioral functions…" | 慢性睡眠限制的剂量—反应与「主观觉知滞后于客观损伤」。是「昨晚睡 5h40」类归因唯一可靠的依据 | 「睡得够的周更好 · 有据」「这比多练一组更能解释今天」；库内 3 篇 sleep 全是 L4 opinion | 需检索确认 |

备选（若「认知灵活」升为主要卖点，第 1 优先补）：Karbach & Kray 2009, *Developmental Science*（切换训练的近/远迁移分离）；Enkavi 那篇若只要一个数，也可用 Lim & Dinges 2010, *Psychological Bulletin*（睡眠限制与认知的元分析）。

**入库顺序建议**：#1、#2 先入（它们决定「个体测量」这件事成不成立），#3、#4、#5 次之（对外声明的挡箭牌），#6–#10 补构念底座。全部要求 lic<2 且能拿到全文——按现在的抓取管线，必须先补上 DOI 断言（见 §0），否则第 3 篇就可能再被换成别的论文。

---

## 8. 三条可机器化的门禁（补 `ledger.py:160 errors()`）

1. `claim.strength` 与来源等级挂钩：`strength='A'` 要求至少 1 条 direct 来源的 `doc.evidence_level <= 2` 且 `is_secondhand=0`。现在 C-MDC（来源 L3 定义句）、C-NEAR-TRANSFER（来源 L3 二手）、C-NBACK-FAR（来源 L2 二手）三条会被直接拦下。
2. `is_secondhand=1` 的来源不得单独支撑 `strength A/B`，必须另有 secondhand=0 的来源。顺带把 `kb/chunk.py:24` 的正则补上 `(meta-analysis|synthesis|studies (reporting|suggest))`。
3. claim_sources 去重：同一 `doc_uid` 的多条来源，独立来源数按 1 计；并把「独立来源数」写成 claim 的必填字段。C-SART-INDEX 现在记 2 条 partial，实际 1 个来源，且方向相反。

---

## 9. 本次审计的局限

- 只读，未联网，未复核任何 DOI，未重跑 `ledger.py` 的门禁。
- 全文核验覆盖 53 篇 full 中的 24 篇 XML（逐篇比对 XML 内 DOI 与 doc.doi）+ 全部 53 篇的标题关键词覆盖率与分块抽查。**abstract_only 的 160 篇未逐篇比对**，理论上同样存在「摘要张冠李戴」的风险，但摘要无 XML 可比，需另建校验。
- 「应改 B / 应改 unsupported」是依据 `01-SPEC §7` 的等级定义 + 来源性质判断，不是重新做系统综述。等级调整建议需要产品/合规一起确认口径。
- 第 5 节的「能/不能声称」基于库内证据 + 领域共识方向；`§7` 的 10 篇入库后应重写这一节，而不是照抄。
- 「最危险三句」的排序按「被告 > 被打脸 > 自相矛盾」的风险类型，不是按修改成本。三句的改法成本都很低（改文案 + 统一一个误差尺子）。
