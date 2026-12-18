# 08 · 语料补库计划（回神 Resnap）

> 状态：规划稿，只做只读网络验证，未写数据库、未改 `kb/` 代码。
> 编写时间：2026-12-07。所有数字均可在本文档「复现命令」段落下重跑。
> 上游依据：`docs/kb/01-SPEC.md`（A/B/C 分层与许可映射）、`docs/kb/05-LEDGER.md`（常量门禁）、`docs/kb/04-STATUS.md`（G1 全文覆盖缺口）。

## 0. 一句话结论

现有 312 篇文档里，**能进引用池的（license_rank=1 且 evidence_level≤2）只有 24 篇，其中只有 22 篇有全文**（`kb_public.sqlite3` 实测）。所以补库的主要矛盾不是「文档不够多」，而是**「可外引的 CC-BY 全文不够多」**。本次验证的 31 个候选 DOI 里，28 篇库里没有，其中 15 篇是确认的 CC-BY——这一批就能把可外引池从 22 篇拉到 37 篇（+68%），成本约 25 分钟机器时间。

另有两个**必须先修的数据缺陷**，不修则新增代码会继续把错误正文写进 `full`（见 §3）。

---

## 1. 复现方式（先读这段，否则数字对不上）

所有联网请求统一用这套头部与参数；下文每条检索式都给了可直接 `curl` 的 URL 参数。

```bash
UA="ResnapKB-probe/1.0 (mailto:resnap.kb@gmail.com)"   # 所有请求的 User-Agent
MAILTO="resnap.kb@gmail.com"                          # OpenAlex / Unpaywall 必带
```

| 端点 | 用途 | 实测状态 | 速率约束（实测/文档） |
|---|---|---|---|
| `api.openalex.org/works` | 主力检索 | 可用，**有硬配额** | 见 §1.1 |
| `www.ebi.ac.uk/europepmc/webservices/rest/search` | 补 PMC 全文与摘要 | 可用 | ≤8 req/s，脚本里用 0.5 s 间隔 |
| `api.unpaywall.org/v2/{doi}?email=` | 核许可与 OA 位置 | 8/8 成功 | 建议 0.6 s 间隔，必须真实邮箱 |
| `api.crossref.org` | 核 DOI 元数据（本次未用上） | 可用 | 3 req/s |
| `export.arxiv.org` | 认知类预印本（本次未用上） | 可用 | — |

### 1.1 OpenAlex 配额与任务书里的「1000 请求/日」不符（必须更正）

未带 `api_key` 时，每次响应的 `meta` 里都有这段原文（2026-12-07 实测）：

> `"notice": "No API key, so this request shares one free daily budget ($0.10) with everyone on your network's IP address. The mailto parameter doesn't raise this limit. Get a free key with its own $1/day at https://openalex.org/settings/api and add api_key=YOUR_KEY to your requests. An AI agent can get one for its user in one call: POST https://api.openalex.org/api-keys with {"email": "<your user's email>"}; we email them a link, and the key works once they click it."`
> `"cost_usd": 0.001`

推算：**$0.10 / $0.001 = 约 100 次请求/日**，且与同一出口 IP 的所有人共享。任务书写的「约 1000 请求/日」只在**领了免费 key**（自带 $1/日）之后成立。另外 `mailto=` **不提高**额度（原文明确写了）。

结论：**开跑前必须让用户点一次 OpenAlex 的邮件领 key**，否则一批 30 条检索式就要吃掉三成日额度，多跑几轮当天就熄火。领取动作本身是一次 POST，但 key 需要用户在邮件里点一下才生效。

### 1.2 三条 400/403 实测（照抄任务书里的旧写法会直接报错）

| 写法 | 结果 | 正确写法 |
|---|---|---|
| `select=...,license,...` | HTTP 400，`"license is not a valid select field"` | 许可读 `primary_location.license`，或直接走 Unpaywall |
| `from_created_date:2024-01-01` | HTTP 403，`"The \"from_created_date\" filter is part of daily sync, which comes with the Member+ and Partner plans."` | 用 `from_publication_date:` |
| `display_name.search:sustained attention to response task reliability` | count=0（该字段是「**所有词都要在标题里**」的 AND 语义） | 用 `abstract.search:` / `title_and_abstract.search:` + **引号短语**；或 `is_oa:true,from_publication_date:...,type:article` 组合 |

补充：`title.search` 已废弃，`display_name.search` 仍可用但语义是严格 AND；`abstract.search:"commission error" "sustained attention"` 这种**多短语并列**才是可用的宽召回写法（实测 count=2977 → 加年份与类型过滤后 77–92）。

脚本：`.tmp/kbplan/probe2.py`（19 条正式检索式）、`.tmp/kbplan/probe3.py`（12 条收紧版 + 8 个 DOI 的 Unpaywall 核验）、`.tmp/kbplan/check_doi.py`（库内去重）；结果 `.tmp/kbplan/final.json`、`.tmp/kbplan/refine.json`。

---

## 2. 实测基线（不是估计）

### 2.1 文档与全文状态（`kb/db/kb_public.sqlite3`）

| 状态 | 篇数 | 占比 | 含义（依 `kb/fetch.py:411-428`） |
|---|---|---|---|
| full | 53 | 17% | 解析成功、已切分 |
| abstract_only | 160 | 51% | 元数据+摘要入库，**从未尝试抓全文** |
| failed | 99 | 32% | **尝试过并失败**（75 s 超时或解析为空） |
| 合计 doc | 312 | — | chunk 10503 |

**由此可算出真实抓取成功率**（`failed` 只在尝试后写入，故分母 = full + failed）：

| license_rank | 尝试抓取 | 成功 full | 失败 failed | 成功率 |
|---|---|---|---|---|
| 1（CC0/CC-BY/CC-BY-SA/PD） | 42 | 39 | 3 | **92.9%** |
| 2（CC-BY-NC/ND、free-to-read、OA 但许可未知） | 32 | 13 | 19 | 40.6% |
| 3（closed） | 78 | 1 | 77 | **1.3%** |
| 合计 | 152 | 53 | 99 | 34.9% |

这张表是后面「执行顺序」里失败率经验值的唯一依据。它说明：**抓 rank1 几乎不亏（7% 失败），抓 rank3 纯属浪费（98.7% 失败）**。

### 2.2 可外引池（真正的瓶颈）

`license_rank=1 AND evidence_level<=2` → **24 篇**，其中全文 22 篇。

| | level 1 | level 2 | level 3 | level 4 |
|---|---|---|---|---|
| rank 1 | 7 | 17 | 19 | 77 |
| rank 2 | 2 | 5 | 28 | 36 |
| rank 3 | 1 | 1 | 82 | 37 |

### 2.3 关键词覆盖（title 命中 / chunk 命中）

SART **2 / 187**；sustained attention 36 / 185；theta **2 / 24**；gamif **1 / 43**；sleep 3 / 167；practice effect **1 / 64**；**active control 0 / 214**；meta-analysis 7 / 232；reliability 25 / 373；**browser 0 / 0**；timing 3 / 127；commission **0 / 123**；go-stimuli 1 / 82。

- `chunk` 侧 `theta burst` 与 `theta-burst` **都是 0 命中**（只有裸 `theta` 24），说明正文里连字符词被断成两个词，检索侧写连字符也命中不了——双向漏。
- `active control` 在 chunk 里 214 次、标题 0 次：**正文里有讨论，但没有一篇是以它为主题的**，这正是 `04-STATUS.md` §3.7 缺口的来源。

---

## 3. 两个先修缺陷（不修则补库白做）

### 3.1 【严重】两篇 `full` 文档的正文与标题完全无关

| doc_uid | DOI | 标称标题 | 实际正文 |
|---|---|---|---|
| `01M953K9E24709B0V2HG` | `10.1525/collabra.203` | Near and Far Transfer in Cognitive Training: A Second-Order Meta-Analysis（2019, Collabra, CC-BY） | **流感病毒 NEP 蛋白磷酸化**论文（"The phosphorylation of three highly conserved serine residues S23, S24, and S25"） |
| `01M953X44AV321ZS725X` | —（2023） | Evaluation of a Mobile Application for Cognitive Training in Healthy Adults | 与标题零重合 |

第一篇 `parse_note` 为 `epmc:PMC11727112;chunks=200`，190 个 claim chunk 中含 "second-order" 的 **0 个**。EPMC 全文接口按 PMID/PMCID 取文时取错了文章（PMCID 与 DOI 不对应）。

**影响**：`C-NEAR-TRANSFER` / `C-FAR-TRANSFER` 若挂在这篇上，等于引用流感论文。这也解释了 `04-STATUS.md` §3.8.3 里 H03「二阶元分析术语只出现在参考文献标题里」的真实根因——不是术语问题，是**抓错文**。

**修法**：`kb/fetch.py:116 epmc_fulltext()` 只校验根元素 `<article` 与 `article-type="advert"`，不校验内容。需要在返回前加一致性检查：正文前 3000 字与 `title` 的实词重合率 < 阈值即标 `failed`（本轮已用「标题关键词在 chunk 中出现数」验证过该判据可行）。

### 3.2 连字符词归一

`chunk` 里 `theta burst` 0 命中、`go stimuli` 55 命中、`go-stimuli` 1 命中。`chunk.text_norm` 未做 `-` → 空格/去连字符的统一，导致 gold（写连字符）与正文（被断词）双向不命中。修法：入库时同时生成 `text_norm` 的去连字符版本。

### 3.3 `kb/ingest.py:184-195` 的检索字段选错

当前 `search_openalex()` 用 `filter=f"display_name.search:{query},type:article|review"`，即 §1.2 里那条 count=0 的写法。这是 18 个 SEEDS 都召回不足的直接原因。建议改成 `abstract.search:` 或 `title_and_abstract.search:`，并显式加 `is_oa:true` 与 `from_publication_date:`。

---

## 4. 缺口表（核心）

层级含义（依 `01-SPEC.md:106`）：A = 元分析/系统综述/大样本预注册 RCT；B = 单项 RCT/纵向；C = 横断面/小样本/预印本；D = 观点/科普。
许可含义（依 `01-SPEC.md:236-244`）：rank1 可全文可营销；rank2 仅「元数据 + 自写要点」、**不可外引**；rank3 仅元数据。
「库内」= 该 DOI 是否已在 `kb_public.sqlite3`（`check_doi.py` 实测，31 个里 3 个已存在）。

### 4.A `C-SART-INDEX`：SART commission error 能否当稳定个体差异指标

**台账锚点**：`05-LEDGER.md:43-45`，目前 assumed。库里两篇 Go-stimuli proportion（2016，partial×2）只说「commission error 随 Go 比例上升、受策略影响」，**没有一句说它是主要指标**；那句真正的措辞在 `A methodological note…` 里，但那是 rank2。

| # | 检索式（原文，可直接 curl） | 实测 count | 已验证命中（前 5，标 OA/许可） | 库内 |
|---|---|---|---|---|
| A1 | `is_oa:true,abstract.search:"commission error" "sustained attention",from_publication_date:2012-01-01,type:article` | **92** | ① A methodological note on evaluating performance in a SART（2012）`10.3758/s13428-012-0266-1` OA **bronze/无 CC** → 不可外引；② Reliability and validity of the Conners' CPT（2019）`10.1080/23279095.2019.1570199` 许可待核；③ Go-stimuli proportion influences response strategy in a SART（2016）`10.1007/s00221-016-4701-x` **cc-by**；④ Unraveling the Anxious Mind（2013）`10.1093/cercor/bht248` cc-by-nc；⑤ — | ①③ 已有 |
| A2 | `is_oa:true,title_and_abstract.search:"sustained attention to response task" reliability,from_publication_date:2010-01-01,type:article` | 9 | ① Test-retest reliability of four cognitive tasks in a not so WEIRD sample（2020, 预印本）`10.31234/osf.io/e2kr7` **cc-by-nc**；②–⑤ 见 `final.json` | 缺 |
| A3 | EPMC `(TITLE:"sustained attention to response task") AND (ABSTRACT:"test-retest" OR ABSTRACT:"reliability" OR ABSTRACT:"intraclass") AND SRC:MED` | 2 | 见 `final.json` | — |
| A4 | `is_oa:true,title_and_abstract.search:"sustained attention" "test-retest",from_publication_date:2010-01-01,type:article` | 32 | ① Test-retest reliability for common tasks in vision science（2019）`10.1167/19.10.86d` cc-by-nc-nd；② Test-retest reliability of four cognitive tasks…（2020）`10.31234/osf.io/e2kr7` cc-by-nc | 缺 |
| A5 | EPMC `(ABSTRACT:"sustained attention to response task" OR ABSTRACT:"SART") AND (ABSTRACT:"test-retest" OR ABSTRACT:"intraclass correlation" OR ABSTRACT:"internal consistency") AND SRC:MED` | 4 | On the relationship between mind wandering and mindfulness（2022, PMC9095883）`10.1038/s41598-022-11594-x` **cc by** | 缺 |

**建议层级 / 预估**：A/B，**新增 3 篇**（A2 那篇预印本 + A5 那篇 + A4 的 vision science 任务信度）。A1 的 92 条里 CC-BY 部分可再取 2 篇做 Go 比例-策略的旁证。

**诚实结论**：**这一条大概率补不上**。全球 OA 文献里没有一篇直接说「commission error 是持续注意的主要/稳定指标」。台账现在那个 assumed 是对的。要升 supported 只能**改口径**，例如改成可被 2016 两篇支撑的表述「SART commission error 受 Go 刺激比例与反应策略影响，跨个体比较需固定 Go 比例」——这是证据真能撑住的版本，而不是硬找一篇并不存在的文献。

---

### 4.B `C-PRACTICE-EFFECT`：重复测评的练习效应

**台账锚点**：`05-LEDGER.md:43-45`，库里唯一明确讲练习效应的是评论回复（rank2）与儿童 WM 训练（rank3）。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| B1 | `is_oa:true,abstract.search:"practice effect" "test-retest" cognitive,from_publication_date:2010-01-01,type:article` | 22 | 前 5 多为痴呆/精神分裂/癫痫人群，非健康人 | — |
| B2 | EPMC `(TITLE:"practice effect" OR TITLE:"retest effect") AND ABSTRACT:"cognitive" AND (ABSTRACT:"healthy" OR ABSTRACT:"reliability") AND SRC:MED` | **10** | ① The practice effect of smartphone-derived cognitive processing speed assessments（2026）`10.1007/s00415-026-13835-9` **cc by**；② Three-month Practice Effect of the NIH Toolbox Cognition Battery（2023）`10.1017/cjn.2022.273` **cc by**；③ Practice effect associated with the serial administration of the switch task（2020）`10.1080/13803395.2020.1828836` 许可待核 | 缺 |
| B3 | EPMC `TITLE:"test-retest reliability" AND ABSTRACT:"computerized cognitive" AND ABSTRACT:"healthy adults" AND SRC:MED` | **0** | 弃用（过严） | — |
| B4 | `is_oa:true,title_and_abstract.search:"practice effect" cognitive,from_publication_date:2010-01-01,type:article` | **172** | ① Practice Effect of Repeated Cognitive Tests Among Older Adults（2022）`10.3389/fnagi.2022.909614` **cc-by**；② 同 B2① 的 2026 smartphone 篇 | 缺 |

**建议层级 / 预估**：A + B，**新增 4 篇**（B2 三篇 + B4 老年篇）。**这一条能关掉**：B2 命中率高、许可干净、且直接给「重复测评的漂移量级」，可以支撑「纵向个体内比较必须计入练习效应」这类产品级表述。

---

### 4.C `C-TIMING`：浏览器计时精度

**台账锚点**：`05-LEDGER.md:43-45`，库里浏览器计时精度文献**一篇都没采到**（`browser` 在 title 与 chunk 里都是 0）。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| C1 | `is_oa:true,abstract.search:"web-based" "reaction time" validity,from_publication_date:2012-01-01,type:article` | 22 | 偏弱，多为应用研究而非方法学 | — |
| C2 | EPMC `(ABSTRACT:"browser-based" OR ABSTRACT:"web-based") AND ABSTRACT:"reaction time" AND (ABSTRACT:"precision" OR ABSTRACT:"validity" OR ABSTRACT:"millisecond") AND SRC:MED` | 9 | ① Timing precision of the IDLaS-NL test battery（2025）`10.3389/fnhum.2025.1625756` **cc by**；② Ecological Momentary Assessment of Cognition…Reliability（2023）`10.2196/45028` cc by；③ The Survey for Memory, Attention, and Reaction Time (SMART)（2021, PMC8494835）`10.1159/000514871` 许可待核 | 缺 |
| C3 | EPMC `ABSTRACT:"JavaScript" AND ABSTRACT:"reaction time" AND (ABSTRACT:"accuracy" OR ABSTRACT:"timing") AND SRC:MED` | **2** | ① Gorilla in our midst: An online behavioral experiment builder（2020）`10.3758/s13428-019-01237-x` **cc-by**；② QRTEngine: An easy solution for running online reaction time experiments using Qualtrics（2015）`10.3758/s13428-014-0530-7` **cc-by** | 缺 |
| C4 | EPMC `(TITLE:"timing" OR TITLE:"precision" OR TITLE:"millisecond") AND (ABSTRACT:"online" OR ABSTRACT:"web") AND ABSTRACT:"reaction time" AND ABSTRACT:"browser" AND SRC:MED` | **0** | 弃用（`TITLE` 与 `browser` 同时收太窄） | — |
| C5 | `is_oa:true,title_and_abstract.search:"online" "reaction time" "timing accuracy",from_publication_date:2013-01-01,type:article` | **2** | 命中 C3 的 QRTEngine 与 C2 的 IDLaS-NL | 缺 |

**建议层级 / 预估**：A（Gorilla 与 QRTEngine 是方法学基准文献，高被引）+ B（IDLaS-NL 2025），**新增 4 篇**（C3 两篇 + C2 的 IDLaS-NL + SMART）。C3 只有 2 条命中且都是 CC-BY，是本轮**性价比最高的一条**——两篇把「浏览器计时精度可做到毫秒级、但有系统偏差」讲清楚，`C-TIMING` 可从「工程推理」升级为有据。

---

### 4.D 二阶元分析（近迁移/远迁移）

**背景**：`04-STATUS.md` §3.8.3 H03 指出「二阶元分析」术语只出现在参考文献标题里。真实原因见 §3.1——库里那篇 Collabra 的正文抓错了。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| D1 | `is_oa:true,abstract.search:"second-order meta-analysis" cognitive,from_publication_date:2015-01-01,type:article` | **2** | ① Near and Far Transfer in Cognitive Training: A Second-Order Meta-Analysis（2019, Collabra）`10.1525/collabra.203` **cc-by**；② Youth Interventions With and Without Supervised Practice: A Second-Order Meta-Analysis（2023）`10.1007/s10560-023-00921-4` 许可待核 | ① 已存在但**正文错**；② 缺 |
| D2 | EPMC `ABSTRACT:"second-order meta-analysis" AND (ABSTRACT:"cognitive training" OR ABSTRACT:"transfer") AND SRC:MED` | 1 | 不相关（患者教育），弃用 | — |
| D3 | `is_oa:true,title_and_abstract.search:"second-order" "meta-analysis" training,from_publication_date:2015-01-01,type:article` | 2 | 同 D1 | — |

**建议层级 / 预估**：A，**新增 1 篇 + 重抓 1 篇**。二阶元分析全球 OA 只有这两篇，说明**这一条不需要补量，只需要修 §3.1 那个抓取 bug**。修完 `C-NEAR-TRANSFER` 就能立刻从 assumed 升到 A 级有据。

---

### 4.E active control 设计

**背景**：`04-STATUS.md` §3.7，标题含 active control 的文档 **0 篇**；chunk 里 214 次提及，全是零散引用。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| E1 | `is_oa:true,abstract.search:"active control" "cognitive training" expectancy,from_publication_date:2012-01-01,type:article` | 6 | ① (Un)Great Expectations: The Role of Placebo Effects in Cognitive Training（2018）`10.1037/h0101826` OA **green/无 CC** → 不可外引；② Cognitive Flexibility Training: A Large-Scale Multimodal Adaptive Active-Control Intervention（2017）`10.3389/fnhum.2017.00529` **cc-by**；③ Working Memory, Reasoning, and Task Switching Training: Transfer Effects, Limitations（2015）`10.1371/journal.pone.0142169` **cc-by** | 缺 |
| E2 | EPMC `(TITLE:"active control" OR TITLE:"active-control") AND (ABSTRACT:"cognitive training" OR ABSTRACT:"working memory training") AND SRC:MED` | 5 | ① Short-term computerized cognitive training does not improve cognition compared to an active control（2020）`10.1017/s1041610219000267` cc-by-nc-nd；② Training executive functions using an adaptive procedure over 21 days（2021）`10.1177/17470218211002509` **cc by** | 缺 |

**建议层级 / 预估**：A（2017 那篇是大规模 active-control 设计）+ B，**新增 4 篇**（E1 的 ②③、E2 的 ②，再从 E1 的 6 条里补 1 篇 CC-BY）。E1 只有 6 条命中，就是这个主题 OA 文献的真实总量——**标题 0 篇是因为没人把它当主题写，不是采集漏了**。

---

### 4.F theta-burst

**边界提醒**：这一块**与「脑力训练产品」能力边界很远**。EPMC 里 theta-burst 的 78 条 meta/review 绝大多数是 OCD、抑郁、帕金森的临床刺激参数，跟健康人认知增强无关。建议只取健康人 + 认知结局，并在台账里写明「不做产品能力声称」。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| F1 | `is_oa:true,abstract.search:"theta-burst" "working memory",from_publication_date:2015-01-01,type:article` | 84 | 含临床与健康混杂，需按 F3/F4 过滤 | — |
| F2 | EPMC `(TITLE:"theta-burst" OR TITLE:"theta burst") AND (TITLE:"meta-analysis" OR TITLE:"systematic review") AND SRC:MED` | 78 | **几乎全是 OCD/抑郁/Parkinson 临床**，不要直接用 | — |
| F3 | `is_oa:true,abstract.search:"theta-burst" "healthy" cognitive,from_publication_date:2015-01-01,type:article` | **83** | ① Theta Burst Stimulation Enhances Connectivity of the Dorsal Attention Network（2018）`10.1155/2018/3106918` **cc-by**；② Enhancement of Working Memory and Task-Related Oscillatory Activity Following…（2015）`10.1093/cercor/bhv193` OA 无 CC；③ Hippocampal-targeted Theta-burst Stimulation Enhances Associative Memory（2018）`10.1162/jocn_a_01300` OA 无 CC | 缺 |
| F4 | EPMC `(TITLE:"theta-burst" OR TITLE:"theta burst") AND (ABSTRACT:"healthy" OR ABSTRACT:"healthy participants") AND ABSTRACT:"working memory" AND SRC:MED` | 30 | ① The Philadelphia Theta Burst Project（2026, PMC13641012）`10.1162/imag.a.1314` cc by；② Cerebellar Theta Burst Stimulation Impairs Working Memory（2024）`10.1007/s12311-024-01732-8` 非 OA | 缺 |

**建议层级 / 预估**：B/C，**新增 3 篇**（F3 ① + F4 ① + 一篇健康人 iTBS 行为结局）。**只取摘要即可**（见 §5），理由是这一块只需要「方向性存在/不存在」的结论，不需要刺激参数细节。

---

### 4.G gamification 依从性

**背景**：`gamif` title 仅 1 篇、chunk 43 篇。依从性（adherence/dropout）**必须全文**才有数字。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| G1 | `is_oa:true,abstract.search:gamification adherence,from_publication_date:2014-01-01,type:article` | **367** | 太宽，多为健身/戒烟/健康 App，**必须加 cognitive**（见 G4） | — |
| G2 | EPMC `(TITLE:"gamification" OR TITLE:"gamified") AND (ABSTRACT:"cognitive training" OR ABSTRACT:"cognitive assessment") AND SRC:MED` | 36 | 见 `final.json` | — |
| G4 | `is_oa:true,title_and_abstract.search:gamification "cognitive training",from_publication_date:2014-01-01,type:article` | **47** | ① A Gamification Framework for Cognitive Assessment and Cognitive Training: Qualitative Study（2021）`10.2196/21900` **cc-by**；② Do-It-Yourself Gamified Cognitive Training: Viewpoint（2019）`10.2196/12130` cc-by；③ Gamification of cognitive assessment and cognitive training: A systematic review（2016）`10.3389/conf.fpubh.2016.01.00007` cc-by（**会议摘要**，只能 D 级） | 缺 |
| G5 | EPMC `(ABSTRACT:"gamification" OR ABSTRACT:"gamified") AND (ABSTRACT:"adherence" OR ABSTRACT:"dropout" OR ABSTRACT:"compliance") AND (ABSTRACT:"cognitive training" OR ABSTRACT:"cognitive intervention") AND SRC:MED` | **25** | ① Investigating the effects of a novel gamified cognitive training on adolescents（2025, PMC12225106）`10.1186/s13034-025-00917-1` **cc by**；② Acceptability and feasibility of digital gamified cognitive training interventions（2026, PMC13625391）`10.1186/s40359-026-05112-1` cc-by-nc-nd | 缺 |

**建议层级 / 预估**：A（G4①定性研究偏 B，G5①是 RCT 偏 A）+ B，**新增 4 篇**（G4 ①②、G5 ①②）。G1 的 367 条**不要直接用**，必须叠加 cognitive 限定，否则会把健身 App 拉进来污染。

---

### 4.H 睡眠剥夺剂量反应

**背景**：`sleep` title 仅 3 篇。剂量反应的核心文献（Van Dongen 系列）**恰好都是 OA 但无 CC 许可**——这是硬约束。

| # | 检索式 | 实测 count | 已验证命中 | 库内 |
|---|---|---|---|---|
| H1 | `is_oa:true,abstract.search:"sleep deprivation" "dose-response" cognitive,from_publication_date:2010-01-01,type:article` | 11 | 噪声大（含动物与临床） | — |
| H3 | `is_oa:true,abstract.search:"sleep restriction" "dose" cognitive,from_publication_date:2010-01-01,type:article` | **21** | ① Neurobehavioral Dynamics Following Chronic Sleep Restriction: Dose-Response Effects（2010）`10.1093/sleep/33.8.1013` OA **无 CC**（Van Dongen 经典）；② Connecting the Dots: Trait Vulnerability during Total Sleep Deprivation…（2012）`10.5665/sleep.1982` OA green **无 CC**；③ Sleep restriction increases reward sensitivity during sequential updating（2025）`10.1093/sleep/zsaf354` **cc-by** | 缺 |
| H2 | EPMC `TITLE:"sleep deprivation" AND (TITLE:"meta-analysis" OR TITLE:"systematic review") AND ABSTRACT:"cognitive" AND SRC:MED` | 19 | 多为动物/临床，可用率低 | — |
| H4 | EPMC `(ABSTRACT:"sleep deprivation" OR ABSTRACT:"sleep restriction") AND (ABSTRACT:"dose-response" OR ABSTRACT:"partial sleep deprivation" OR ABSTRACT:"hours of sleep") AND ABSTRACT:"cognitive performance" AND SRC:MED` | **43** | ① Effects of sleep restriction on cognitive and physical performance in elite karate（2026, PMC12991690）`10.1097/md.0000000000048064` cc-by-nc；② Effects of partial sleep deprivation on prefrontal cognitive functions in adolescents（2022, PMC10900015）`10.1007/s41105-022-00396-3` 非 OA | 缺 |

**建议层级 / 预估**：A（H3①经典剂量反应）+ B，**新增 3 篇**（H3③ CC-BY 全文 + H3① 与 H4① 摘要级）。**H3① / H3② 按 §7 归 rank2（free-to-read）→ 只能「元数据 + 自写要点」，进不了引用池**，计划里必须写明，否则会误以为补齐了实际没有。

---

## 5. 哪些必须全文、哪些摘要即可

判定标准只有一条：**claim 里要不要出现具体数字**。要数字 → 必须全文；只要方向性结论 → 摘要够。

| 缺口 | 结论 | 理由 |
|---|---|---|
| `C-TIMING` | **必须全文** | 要「计时误差多少毫秒、系统偏差方向、浏览器与本地差异」这类量级数字，摘要里基本没有 |
| `C-PRACTICE-EFFECT` | **必须全文** | 要 ICC / 效应量 / 重测漂移的区间，摘要只给「有效应」 |
| gamification 依从性 | **必须全文** | 要 adherence % 与 dropout %，摘要通常只写「依从性良好」 |
| sleep 剂量反应 | **必须全文** | 要「每晚 X 小时持续 Y 天对应 Z% 下降」的曲线参数 |
| active control | **必须全文** | 要对照组的匹配方式与效应量，设计细节在 Methods |
| 二阶元分析 | **必须全文** | 要校正后的合并效应量与迁移系数 |
| `C-SART-INDEX` | 摘要可（要 ICC 的分支必须全文） | 只需「方向 + 是否稳定」的结论；若最终要写信度系数则升为必须全文 |
| theta-burst | **摘要即可** | 只需「健康人 iTBS 对 WM 有/无效应」，明确不做产品声称，不必花全文预算 |

按 rank1 92.9% 的成功率，需要全文的 6 个缺口合计约 19 篇，预计 18 篇能拿到。

---

## 6. 执行顺序

前提：先让用户点 OpenAlex 邮件领 key（§1.1），否则 30 条检索式就吃光日额度。

| 批次 | 内容 | 篇数 | 预计耗时 | 依 empirical 失败率 |
|---|---|---|---|---|
| **B0 修数据**（先做，半天人力） | §3.1 重抓 Collabra 那篇 + `epmc_fulltext` 加标题一致性校验；§3.2 连字符归一；`search_openalex` 换 `abstract.search` | 1 篇重抓 | 改码 + 抓取 ≈ 20–30 分钟 | — |
| **B1 C-TIMING**（最高性价比） | C3 两篇 + C2 的 IDLaS-NL + SMART，**4 条检索式 / 4 篇全文** | 4 | 元数据 1 分钟 + 全文 4×40 s ≈ **3 分钟** | rank1 7% 失败 → 预计 0 篇失败 |
| **B2 B 组练习效应** | B2 三篇 + B4 一篇，4 篇全文 | 4 | 元数据 1 分钟 + 全文 ≈ 3 分钟 | 预计 0–1 篇失败 |
| **B3 E 组 active control** | E1 ②③ + E2 ② + 补 1，4 篇全文 | 4 | ≈ 3–4 分钟 | 预计 0 篇失败 |
| **B4 G 组 gamification** | G4 ①② + G5 ①②，4 篇全文（依赖 G5 的 PMC 全文） | 4 | ≈ 4 分钟（PMC 接口偶发慢） | 预计 0–1 篇失败 |
| **B5 A 组 SART 信度** | A2 预印本 + A4 vision science + A5 + 2 篇 Go 比例旁证，5 篇（其中 2 篇需全文取 ICC） | 5 | ≈ 5 分钟 | 预印本走 OSF，失败率略高 |
| **B6 H 组睡眠** | H3③ 全文 + H3① H4① 摘要级（rank2 只入元数据，**不跑 fetch**） | 3（1 全文 + 2 摘要） | ≈ 2 分钟 | rank2 不抓全文 → 0 抓取风险 |
| **B7 D/F 组** | D1② 摘要级 + F3① F4① 摘要级（3 篇只入元数据） | 3 | ≈ 1 分钟 | 不抓全文 |
| 合计 | 8 条缺口，**31 条检索式**（A5+B4+C5+D3+E2+F4+G4+H4），**28 篇新增**（15 篇 rank1 + 9 篇 rank2 + 4 篇待核许可） | 28 | 元数据 ≈ 9 分钟，全文 ≈ 18–22 分钟，**合计约 30 分钟**（不含 cache/索引重建） | 全文段预期失败 2–3 篇 |

**失败率经验值（全部来自 §2.1 实测，不是拍的）**：

- 抓 rank1（CC-BY）**92.9% 成功**（39/42），即本批 15 篇 rank1 里预计 **14 篇能一次拿到**；
- 抓 rank2 **40.6% 成功**，这就是为什么 §6 里 rank2 一律只入摘要、不跑 fetch——跑也是浪费 75 s 超时；
- 抓 rank3 **1.3% 成功**，全库 99 篇 failed 里 77 篇是 rank3，**以后新批次直接跳过 rank3**；
- 单篇平均 **约 40 s**（152 次尝试分布在 `retrieved_at` 的 2026-12-06 07:xx–08:xx 两小时内），最坏 75 s（`kb/fetch.py:356 DOC_BUDGET_S`）+ 重试退避 `1.5*(i+1)` s；
- 索引重建另计：历史上 bge-m3 全量索引 **7879.8 s ≈ 2.2 小时**（`04-STATUS.md:34`），增量会短很多，但**预算里必须留**。

**跑完之后的验收**（这三条能直接对上 `04-STATUS.md` 的 G1）：

1. `license_rank=1 AND evidence_level<=2` 从 24 篇 → **≥36 篇**；
2. 全文覆盖率从 17% → **≥23%**（53 → 约 71 篇全文）；
3. `05-LEDGER.md` 三条 assumed 里，`C-PRACTICE-EFFECT` 与 `C-TIMING` 应能改判；`C-SART-INDEX` **预期仍为 assumed**（见 4.A 的诚实结论，这一条不靠补库解决）。

---

## 7. 附录 A · 弃用检索式（省下次的时间）

| 检索式 | count | 为什么弃用 |
|---|---|---|
| `display_name.search:sustained attention to response task reliability` | **0** | 该字段是严格 AND；长词串必死 |
| `display_name.search:browser based reaction time measurement validity millisecond precision` | **0** | 同上 |
| `is_oa:true,...select=license` | HTTP 400 | `license` 不是合法 select 字段 |
| `filter=from_created_date:2024-01-01` | HTTP 403 | 付费档字段 |
| EPMC `TITLE:"test-retest reliability" AND ABSTRACT:"computerized cognitive" AND ABSTRACT:"healthy adults"` | **0** | TITLE 短语 + 双 ABSTRACT 短语太窄 |
| EPMC `(TITLE:"timing" OR …) AND ABSTRACT:"browser"` | **0** | `browser` 在 EPMC 摘要里罕见，用 `browser-based`/`JavaScript` 才行 |
| EPMC `ABSTRACT:"second-order meta-analysis" AND (…transfer)` | 1（不相关） | 术语在 EPMC 里几乎不用，只能走 OpenAlex |
| `is_oa:true,abstract.search:gamification adherence` | 367 | 不加 `cognitive` 会混进健身/戒烟 App |

---

## 8. 附录 B · 31 个候选 DOI 的库内去重结果

`check_doi.py` 实测：**已存在 3 篇，缺失 28 篇**。

已存在的 3 篇（其中 2 篇有问题）：

| DOI | 状态 | 备注 |
|---|---|---|
| `10.3758/s13428-012-0266-1` | full, rank2, level3 | SART 方法论 note，bronze 无 CC → 台账降级正确 |
| `10.1007/s00221-016-4701-x` | full, rank1, level3 | Go-stimuli proportion，可用 |
| `10.1525/collabra.203` | full, rank1, level1 | **正文是流感论文，必须重抓（§3.1）** |

缺失的 28 篇按许可分：

- **确认 CC-BY（rank1，可外引）15 篇**：`10.1007/s00415-026-13835-9`、`10.1017/cjn.2022.273`、`10.3389/fnagi.2022.909614`、`10.3389/fnhum.2025.1625756`、`10.2196/45028`、`10.3758/s13428-019-01237-x`、`10.3758/s13428-014-0530-7`、`10.3389/fnhum.2017.00529`、`10.1371/journal.pone.0142169`、`10.1177/17470218211002509`、`10.1155/2018/3106918`、`10.2196/21900`、`10.2196/12130`、`10.1186/s13034-025-00917-1`、`10.1093/sleep/zsaf354`
- **确认 rank2（NC/ND 或 OA 无 CC）9 篇**：`10.1093/cercor/bht248`、`10.31234/osf.io/e2kr7`、`10.1167/19.10.86d`、`10.1017/s1041610219000267`、`10.1186/s40359-026-05112-1`、`10.1037/h0101826`、`10.1093/cercor/bhv193`、`10.1093/sleep/33.8.1013`、`10.5665/sleep.1982`
- **许可待核 4 篇**：`10.1080/23279095.2019.1570199`、`10.1080/13803395.2020.1828836`、`10.1159/000514871`、`10.1007/s10560-023-00921-4`（这 4 篇各跑一次 Unpaywall 即可定级，4 次请求）

复现：`python .tmp/kbplan/check_doi.py`
