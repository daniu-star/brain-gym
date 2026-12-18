# RAG 架构：三层语料 + 父子切分（v2）

> 状态：已落地。`kb/parents.py` 建 parent 层，`kb/search.py` 检索 child，`kb/answer.py` 做「兄弟补齐 / 同篇补齐 / 术语覆盖窗口」。
> 这份文档解释**为什么是这三层**、每一层在哪一步被用到、以及它在什么情况下会失效。

---

## 0. 数字口径

下表与正文的计数**不要手写成结论**，以 `python -m kb.status` 为准（最后核对：2026-12-09，doc 312 / live chunk 15940 / parent 3634）。
写这份文档时就吃过一次亏：v2 重建后 child 9783、glossary 47 一直留在纸上，与实际差了 4000 块和 15 条术语。

## 1. 一句话

**用 child 检索、用 parent 解释、用 doc 定位。** 三层各管一件事，混成一层就会在某个环节崩。

| 层 | 粒度 | 数量（当前） | 承担什么 | 谁用它 |
|---|---|---|---|---|
| doc | 一篇文献 | 312 | 元数据、许可、证据等级、撤稿状态 | 引用卡片、台账 |
| parent | 一个连续小节（≤1400 字） | 3634（其中 2946 个含正文块） | **可读的上下文** | 答案生成、证据展开 |
| child | 200–400 字（英文 120–250 词） | 14137（另有 1803 条 `kind='ref'` 不进池） | **检索单元**（向量 + FTS + 重排） | 召回、打分、引用定位 |

为什么 child 不能直接当答案：一句话拎出来常常缺主语。实测 `SART 的 commission error 算不算稳定指标` 召回的是「Go 刺激比例会影响 commission error」这一句，它本身是对的，但读者需要前一句才知道「commission error 是什么」。

为什么 parent 不能直接检索：parent 平均 1418 字，向量会被摊薄成主题词；一个 parent 里可能同时讲背景、方法、结果，重排分不出哪句是结论。

---

## 2. 切分规则（`kb/chunk.py` + `kb/parents.py`）

### 2.1 child
- 单元 = 段落；>600 字按句切；相邻 <180 字且同小节合并
- 中文目标 200–400 字，英文 120–250 词；**不做字符重叠**（重叠会让引用定位重复计分）
- 不跨小节；`References / 致谢 / 参考文献` 单独成块，`kind='ref'`，**不进检索池**
- 每块存 `sent_spans`（句在块内的字符偏移），供 claim 级定位与高亮

### 2.2 parent
- 按 `(doc_uid, sec_path)` 分组，同组内按 `ord` 顺序累加，**超过 1400 字就断开**，不足 200 字并入下一个
- 不重新切正文，只在现有 child 之上补一层（所以重建成本是秒级，不是重跑解析）
- 回填 `chunk.parent_uid`；`parent.kind` 跟随首块
- 建库命令：`python -m kb.parents build --snapshot bootstrap`（幂等，`--no-reset` 可增量）

### 2.3 为什么上限是 1400 字
- 小：<600 字 一个 parent 塞不下「背景 + 结果 + 限定」三件套，等于没解决上下文问题
- 大：>2000 字 会让一个 parent 覆盖多个论证，答案生成时无法判断该引哪一句
- 1418 字是实测均值（受论文章节长度支配），不是精心调出来的魔法数

---

## 3. 检索流水线

```
query
 ├─ 变体：原句 / 去口语 / 术语英译（glossary 62 条，不调 LLM）
 ├─ FTS5（短语整匹配 + 正文加权）        ┐
 ├─ dense（bge-m3, dim 1024）           ├─ RRF k=60 → 候选 16 条
 ├─ rerank（bge-reranker-base, CE）      ┘
 ├─ 同 parent 去重（保留最高分 child）
 ├─ 兄弟补齐  _sibling_fill   ← 同一 parent 里换到含术语的那块
 ├─ 同篇补齐  _same_doc_fill  ← 同一篇文献里跨小节把含稀有术语的块补进来
 ├─ 术语覆盖窗口 _quote       ← 一个窗口尽量盖住最多查询术语
 ├─ 抽句（CE 只排序、不设门槛）
 └─ NLI 矛盾检测（≥2 句且跨 ≥2 篇才跑）
```

### 3.1 每个补丁解决哪一类失效

| 补丁 | 失效现象 | 机制 |
|---|---|---|
| 同 parent 去重 | 同一小节被切成 3 块，3 块都进 top-8，占满证据位 | 每 parent 只留最高分 child |
| `_sibling_fill` | 「背景段被召回、结果段没召回」 | 命中块不含术语 → 在同 parent 的兄弟块里找含术语的替换 |
| `_same_doc_fill` | 术语出现在同一篇的**另一小节** | 对 top-3 文档按术语 LIKE 查块补入 |
| `_quote` 术语覆盖 | 术语在块里第 300 字，quote 只截前 120 字 | 按「窗口覆盖术语数」选窗口 |
| `_anchor_evidence` | 稀有术语（`hippocampus` 全库 21 块）压根没被召回 | 按文档频率判稀有（≤120），FTS 短语补 1–2 块 |

### 3.2 短语匹配，不要拆词
`主动对照` → `active control` 必须整短语进 FTS。拆成 `active OR control` 会让两个高频词稀释权重，实测「为什么设 active control」的 top-1 会掉到无关的 `active aging`。

### 3.3 术语表的作用被低估
`glossary_terms()` 不只是翻译：它决定了 FTS 用哪些短语、`_quote` 优先展示哪些词、锚定判断哪些词算稀有。加两条词（`迁移→transfer`、`海马→hippocampus`）就让两条一直判错的题恢复正常——**因为之前它们连「该找什么词」都不知道**。

---

## 4. 引用契约

```json
{
  "answer_segments": [{"text": "...", "eids": ["E2"], "support": "direct"}],
  "evidence": [{
    "eid": "E2",
    "chunk_uid": "01M9...",
    "parent_uid": "01M9...",
    "quote": "用户能读到的那 220 字",
    "title": "...", "doi": "...", "year": 2019, "sec_path": "Results > Transfer",
    "page": 7, "support": "direct"
  }]
}
```

三条硬规则：
1. **每个句子必须挂 eid**，没有 eid 的句子不许出现（`ungrounded_seg` 计数器盯这个）
2. **quote 必须是被引用块的子串**（台账 `quote 不是原文子串` 会拦住手打的近似话）
3. **parent 只用于展示上下文，不用于支撑**——支撑永远落在 child 上，否则无法定位到页与句

---

## 5. 索引与存储

| 数据 | 位置 | 说明 |
|---|---|---|
| child 向量 | `kb/index/<snapshot>/{vectors.f32.npy, meta.jsonl, index.json}` | 9783 × 1024 float32 ≈ 40MB |
| parent 向量 | **不建** | 检索不用 parent；建了只会让「该引哪句」更难 |
| FTS5 | `kb/db/kb_public.sqlite3` 的 `chunk_fts` | 中文查询靠术语英译 + dense，FTS 只对英文有效 |
| parent 文本 | 同库 `parent` 表 | 3634 行，均 1418 字 |

快照：`corpus_snapshot` + `serving.public_snapshot` 单行指针，切指针即上线，回滚秒级。

---

## 6. 成本与延迟（本机 CPU，实测）

| 环节 | 冷启 | 热态 |
|---|---|---|
| 加载 bge-m3 + reranker | 27.5s | — |
| 检索（含 rerank 16 条） | — | 3.0–3.9s |
| 抽句 + NLI 矛盾检测 | — | +0.6–1.2s |
| 单对 NLI | — | <1s |

P95 ≤800ms 的 spec 达不到，这是技术债不是疏忽：把 rerank 池从 16 降到 8 可到 ~2s，但证据召回会掉（v10 的 rerank 池 16 是把 0.821 拉到 0.893 的关键）。

---

## 7. 已知失效模式（按发生频率）

1. **同一概念换说法**：证据写 `transfer beyond trained processes`，金标写 `far transfer`。token 级检索救不了，只能靠同义词表或 NLI 做蕴含。
2. **跨小节粒度错位**：`hippocampus` 在 Results，召回的是 Introduction。`_same_doc_fill` 只对 top-3 文档生效，文档没进候选就补不到。
3. **中文问英文语料**：FTS 全空，只剩 dense 一条腿；glossary 没覆盖的词（如「二阶元分析」）直接掉。
4. **块尾半句**：抽句要求句末标点，块被截断时整句丢掉。缓解是 `k=max(k,8)` 多取块。
5. **复合陈述**：NLI 对「A 且但 B」判中立，必须先切原子句（台账已做，回答侧还没做）。

---

## 8. 下一步（按优先级）

1. **parent 级召回兜底**：当 child 证据的 quote 都不含查询术语时，直接把 parent 文本作为「上下文卡」附在证据后（不参与支撑，只参与阅读）。
2. **回答侧原子句化**：把 NLI 的原子句处理从台账搬到 answer，减少「中性≠矛盾」的漏判。
3. **同义词表**：从 NLI 的高频 neutral 对里挖，人工确认后入表（不要自动写入，会漂移）。
4. **父块向量**：等 1 落地后再评估，现在建了也没用。
