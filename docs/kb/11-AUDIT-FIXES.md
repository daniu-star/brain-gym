# 体检报告的处置记录（09-EVIDENCE-AUDIT → 已修 / 未修）

> 输入：`docs/kb/09-EVIDENCE-AUDIT.md`（脑科学专家，242 行）。
> 本文件只记「哪条意见变成了什么改动、怎么验证的」；没改的逐条写理由，不假装已解决。
> 全部验证命令都可在仓库根目录复跑。

## 0. 一句话结论

三条最危险的问题里，**两条已经在代码层修掉并能被门禁复现（抓错文、strength 虚高）**，
**第三条（误差尺子三套并存、SE_SINGLE 不自洽）是产品数值决策，我只把矛盾摆到台面上，没有替产品组拍板**。
数据侧代价：四条 A 级 claim 现在只剩一条 A（`C-FAR-TRANSFER`），其余按来源实际等级降到 B/C——
这是把「虚的 A」换成「实的 C」，不是退步。

## 1. 抓错文（最危险，已修 + 存量已清）

### 1.1 防未来：`kb/fetch.py`
- 新增 `_norm_doi()` / `_title_tokens()` / `article_matches(xml, doi, title) -> (bool, str)`。
- `epmc_fulltext()` 不再「取第一个带 PMC id 的结果就返回」，改为逐个结果校验：
  1. JATS 内 `<article-id pub-id-type="doi">` 与请求 DOI 归一后相等 → 通过；
  2. 缺失 DOI 时退回标题词重叠 ≥ 0.5；
  3. 都不匹配就 `continue` 试下一个（并打印 `skip: 标题/DOI 不匹配 PMCxxxx`）。
- 顺带补了 `article-type="advert"`、根元素非 `<article>`、正文字符数下限三条既有校验。

### 1.2 清存量：`kb/verify_fulltext.py`（新增）
判据不是「标题词召回」——实测**错抓那篇的词召回是 1.00**（标题里的 near/second/order/analysis
在流感论文里全都出现），根本分不开。改用 PMCID 反查：

```
stored title  ←Jaccard→  Europe PMC 里 PMCID:PMCxxxx 的元数据标题
判可疑：jaccard < 0.35
```

`--apply` 不删数据：chunk 打 `retired_at`、doc 置 `fulltext_status='failed'`、
`parse_note='wrong_article:<jaccard>;…'`，可随时撤销。

实测结果（`python -m kb.verify_fulltext --apply`）：

| doc | 声称 | PMC 实际 | jaccard |
|---|---|---|---|
| `01M953K9E24709B0V2HG` | Sala 2019, *Collabra*, 迁移二阶元分析 | 流感病毒 NEP 蛋白磷酸化 | **0.000** |
| `01M953X44AV321ZS725X` | iJIM 移动认知训练应用 | Nixodine-S 毒理与药效 | **0.091** |
| 其余 50 篇 | — | 一致 | ≥0.35 |

复核：`PMCID:PMC11727112` 的元数据标题确为
「Phosphorylation of S-S-S Motif in Nuclear Export Protein (NEP)…」；
`PMCID:PMC5025487` 与库内 SART 论文标题一致（正常样本，未误杀）。

清理后 `kb.ledger check` **仍然通过**——说明两篇的 chunk 没有被任何 claim 引用过，
门禁的「已退役 chunk」检查也没被触发（该分支由自测用例 2 覆盖）。

## 2. 门禁查不出虚高的 strength（已修，8/8 自测）

### 2.1 `kb/ledger.py` 新增三条规则
| 规则 | 拦什么 | 出处 |
|---|---|---|
| A `strength` ≤ 来源等级 | 来源只是 C 级却标 A | 体检 §2 |
| B 二手不能单独撑 A/B | direct 来源全是 `is_secondhand=1` | 体检 §2 |
| C A 级需 ≥2 篇独立来源或 1 篇 A 级 | 同一 doc 多条来源按 1 篇算 | 体检 §8 |

实现要点：
- `doc.evidence_level` 是 **INTEGER（1–4）**，`claims.strength` 是 **字母（A–D）**。
  两者必须先归一（`_LVL` + `_LETTER` + `str(...).strip()`）再比，
  否则 `"A"` 与 `1` 永不可比（我第一版就写错了，被门禁自己报出来）。
- 每条来源都带 `doc_uid`，独立来源数按 set 去重——「同一篇的摘要块 + 正文块」只算 1 篇。

### 2.2 规则立刻抓出了体检报告说的三处虚高
第一次跑新门禁（未改数据）：

```
[claim] C-NEAR-TRANSFER strength=A 高于来源证据等级 C
[claim] C-MDC           strength=A 高于来源证据等级 C
[claim] C-NBACK-FAR     strength=A 高于来源证据等级 B
```

### 2.3 处置：降级，不补话术
| claim | 原 | 现 | 理由 |
|---|---|---|---|
| `C-NEAR-TRANSFER` | A | **C** | 唯一来源是讲座/综述里的**二手转述**（Schwaighofer 2015 原文不在库） |
| `C-MDC` | A | **C** | 来源是横断面论文里的方法学一句话；应补 Weir 2005 / Lexell 2005 |
| `C-NBACK-FAR` | A | **C** | 唯一 direct 来源是 Introduction 的二手转述（含 `[6–8, 10,12]` 数字引文），且**该文自己的结论是 null**（"we set ourselves up for null findings"） |
| `C-FAR-TRANSFER` | A | A | 来源是作者自己的限定性结论（"limited evidence of far transfer"），A 级单篇文献，规则 C 放行 |

产品含义（必须让产品组知道）：证据页现在只有 **1 条 A 级**。
想恢复 A 级，只能把 A 级原文（Sala & Gobet 2019 *TiCS*、Melby-Lervåg 2016、
Schwaighofer 2015、Simons 2016）真正抓进库并跑 NLI，不能靠改 `strength` 字段。

### 2.4 自测：`kb/selftest_gate.py` 5 → 8 个用例，全 PASS
新增三个用例分别只制造一种违规（干净副本仍通过，证明不是「永远报错」）：

```
PASS strength 高于来源等级会被拦
PASS 二手来源单独支撑 B 级会被拦
PASS A 级但独立来源仅 1 篇会被拦
```

## 3. `is_secondhand` 几乎全漏（已修）

体检：1747 条带在文引用的 chunk 被标 `is_secondhand=0`，标 1 的只有 71 条。
根因是 `_SECONDHAND` 只有 5 个英文短语。重写为四类句式：
① 作者-年份 `(Smith et al., 2019)` / `Smith et al. (2019)`
② 被动态 `has been shown` / `have been reported`
③ 综述性归因 `studies have shown` / `meta-analyses suggest` / `for a review`
④ 数字引文标记 `[6–8, 10,12]`

新增 `kb/reflag_secondhand.py`（只 UPDATE 这一列，**不动 text，因此不需要重建索引**）。
实测：`claim chunk 9525 → 新标二手 2361`，全库 `is_secondhand=1` 从 318 → **2706**。

副作用是好的：规则 B 立刻生效，把 `C-NBACK-FAR` 的 B 级拦了下来 → 触发 2.3 的降级。

## 4. 切分与层级问题（承认，但本轮不改）

体检 §6 的三条都成立，我核对了代码：

| 问题 | 位置 | 现状 |
|---|---|---|
| **分号被当句末**，`p < .01; η² = .05)` 被切成两块（全库 33 条以统计量开头） | `kb/common.py:134` `_SENT_SPLIT` | 未改 |
| **parent 1400 字边界把限定条件切走**（167 条 chunk 以 However/Although 开头） | `kb/parents.py` 先 append 再判超 → 73.8% 超 1400，最长 23330 | 未改 |
| **`sec_path` 层级解析错**（`Introduction > Discussion` 406 块、`Method > Results` 30 块） | `kb/chunk.py` 的 heading 压栈 | 未改 |
| `PARENT_MIN=200` 是死常量 | `kb/parents.py` | 未改 |

**为什么不改**：这三处任何一处改动都会改变 chunk 边界，必须
**重切分 + 重编码**（10503 段，bge-m3 CPU 实测 7879s ≈ 2.2 小时），
且会让当前所有评测数字失去可比性。正确做法是排进一次「索引 v2」窗口，
同时做：分号切分修正、parent 硬上限、`sec_path` 压栈修正、`PARENT_MIN` 生效或删除。
本轮只记账，不半途改一半。

## 5. 误差尺子（不归我拍板，已把矛盾写明）

- `SE_SINGLE=1.6` 标 `derived`，但 `formula_ref` 里还留着「? 待定」；
  按 T 分 SD=10 反推 ICC=0.974，与文献常见的 0.7–0.9（→SEM 3.2–5.5）不符。
- `MDC95=4.4` 按 SE=1.6 算算术正确（1.96×√2×1.6=4.43），
  但 `PRD-v2.0` §118 写「按 se_d≈0.5、τ²=0.6 推」→ 那算出来是 1.39。
  同一个 4.4 被两套输入解释，其中一套算错。
- 结果页同时出现 ±0.9 / ±2.9 / ±4.4；首页「偏涩 · 比平时低 4 分」按自家 MDC95=4.4 仍在误差内。

我把这三条写进 `docs/kb/05-LEDGER.md` §9（待决策），没有改数值——
因为选 SE 尺度（T 分 / d′ / 个体内 z）会改变整套展示口径，
属于算法组与产品组共同拍板的事，且必须连带改 PRD 与前端文案。

**另外两条产品侧文案**（不是知识库能改的）：
- 首页仍写「**测一次，开处方。**」——PRD:68 已裁决改为「测一次，看看今天该怎么用脑子。」，
  PRD:429 禁用词表也禁「处方」。
- 首页状态词把 −4 分说成「偏涩」，与 MDC95=4.4 自相矛盾（见上）。

## 6. 评测与回归（本轮全部重跑）

| 项 | 结果 |
|---|---|
| `python -m kb.ledger check` | **通过**（降级后） |
| `python -m kb.selftest_gate` | **8/8 PASS** |
| `python -m kb.selftest_search` | **5/5 PASS** |
| 调参集 45 题（`--json kb/eval_v20.json`） | 标题 0.926 / 正文 1.000 / quote3 0.889 / 拒答 1.000 / 误拒 0 / 违禁 0 |
| 留出集 60 题（`kb/eval_heldout_v20.json`） | 标题 0.818 / 正文 1.000 / quote3 0.795 / 拒答 1.000 / 误拒 0 / 违禁 0 |

清理两篇错文后评测数字**没有变化**——说明它们本来就没被这几道题用到
（也说明「错文没污染评测」这句话只能说这一次，不能说以后）。

## 7. 还没做的（按优先级）

1. **索引 v2**：§4 四条一起改，重切分重编码（约 2.2 小时 + 重跑评测）。
2. **补 A 级原文**：按 `08-CORPUS-PLAN.md` 的 31 个 DOI 补库（其中 15 篇 CC-BY），
   目标先把可外引池从 22 篇推到 37 篇，再谈恢复 A 级。
3. **`check_claims_nli` 挂门禁**：现在能跑、能返回退出码，还没接进 `pnpm`/CI。
4. **误差尺度拍板**：见 §5，需产品组 + 算法组共同决定。
5. **abstract_only 的 160 篇**没做逐篇比对（理论上同样可能张冠李戴，风险低于全文但存在）。
