# 知识库技术规格 v1

> 配套 `00-MEETING.md` 的裁决 D-K1…D-K6。本文只写"怎么做"，不重复"为什么"。
> 代码：`kb/` 目录。数据：`D:\健脑\kb\`。

---

## 1. 目录与库布局

```
D:\健脑\kb\
  db\
    kb_public.sqlite3      # 公开文献：可对外引用
    kb_internal.sqlite3    # 内部文档：PRD/纪要/设计规范
    kb_meta.sqlite3        # 台账、审计、同步状态
  objects\
    sha256\ab\<hash>.pdf|.html|.xml     # 原始件，内容寻址
  index\
    <snapshot_id>\
      vectors.f32.npy                     # N×1024 float32，L2 归一化
      meta.jsonl                          # 行号 → chunk_uid 映射
  manifests\
    manifest-<snapshot_id>.json
  backups\
```

三库物理分离是**权限边界**：对外进程只挂 `kb_public`。

---

## 2. Schema

### 2.1 `kb_public` / `kb_internal`（同构）

```sql
CREATE TABLE doc (
  doc_uid     TEXT PRIMARY KEY,        -- ULID
  doi         TEXT,                    -- 规范化小写
  title       TEXT NOT NULL,
  title_fp    TEXT NOT NULL,           -- 标题指纹，见 §5
  year        INTEGER,
  journal     TEXT,
  authors     TEXT,                    -- 分号分隔
  study_type  TEXT,                    -- meta-analysis|rct|longitudinal|cross-sectional|review|preprint|opinion|internal
  evidence_level INTEGER,              -- 1=A 2=B 3=C 4=D
  license     TEXT,                    -- CC0|CC-BY|CC-BY-SA|CC-BY-NC|CC-BY-ND|unknown
  license_rank INTEGER,                -- 1..3，见 §7
  source_url  TEXT,
  oa_url      TEXT,
  retrieved_at TEXT NOT NULL,
  content_hash TEXT,                   -- 原始件 sha256
  fulltext_status TEXT,                -- full|abstract_only|pending|failed
  retracted_at TEXT,
  parse_note  TEXT
);
CREATE UNIQUE INDEX ux_doc_doi ON doc(doi) WHERE doi IS NOT NULL;

CREATE TABLE chunk (
  chunk_uid   TEXT PRIMARY KEY,        -- ULID
  doc_uid     TEXT NOT NULL REFERENCES doc(doc_uid),
  snapshot_id TEXT NOT NULL,
  sec_path    TEXT,                    -- "Results > Transfer effects"
  ord         INTEGER NOT NULL,
  kind        TEXT,                    -- claim|result|method|def|table|ref
  text        TEXT NOT NULL,
  text_norm   TEXT NOT NULL,           -- 小写去标点，供 FTS5
  seg_text    TEXT,                    -- jieba 预切，中文 BM25 用
  page        INTEGER,
  sent_spans  TEXT,                    -- JSON: [[start,end],...]
  evidence_level INTEGER,
  has_number  INTEGER DEFAULT 0,        -- 含数字 → 引用时需逐字校验
  is_secondhand INTEGER DEFAULT 0,      -- 转述他人研究，不可作一手证据
  superseded_at TEXT,
  retired_at  TEXT
);
CREATE INDEX ix_chunk_doc ON chunk(doc_uid);
CREATE INDEX ix_chunk_snap ON chunk(snapshot_id) WHERE retired_at IS NULL;
CREATE VIRTUAL TABLE chunk_fts USING fts5(text_norm, seg_text, content='chunk', content_rowid='rowid');
```

### 2.2 `kb_meta`

```sql
CREATE TABLE corpus_snapshot (
  snapshot_id TEXT PRIMARY KEY,      -- ULID
  created_at  TEXT NOT NULL,
  embedding_model TEXT NOT NULL,
  dim INTEGER NOT NULL,
  chunker_ver TEXT NOT NULL,
  status TEXT NOT NULL,              -- draft|active|retired
  parent_id TEXT,
  n_docs INTEGER, n_chunks INTEGER
);

CREATE TABLE serving (               -- 单行，原子切换
  id INTEGER PRIMARY KEY CHECK (id=1),
  public_snapshot TEXT,
  internal_snapshot TEXT,
  updated_at TEXT
);

-- 台账
CREATE TABLE constants (
  const_key   TEXT PRIMARY KEY,      -- MDC|SE_SINGLE|LAMBDA|WEIGHTS|Z80|TARGET_ACCURACY|TIMING_BUDGET_MS
  value       TEXT NOT NULL,
  scale       TEXT,                  -- dprime|tscore|ms|ratio|none
  nature      TEXT NOT NULL,         -- derived|engineering|product_choice|convention
  formula_ref TEXT,                  -- 推导公式（nature=derived 时必填）
  owner       TEXT,
  note        TEXT
);

CREATE TABLE claims (
  claim_id    TEXT PRIMARY KEY,
  const_key   TEXT,                  -- 可空；关联到常量
  statement   TEXT NOT NULL,         -- 对外允许的表述
  forbidden   TEXT,                  -- 禁止的表述
  scope       TEXT,                  -- "本类任务"|"近迁移"|"人群限定"…
  status      TEXT NOT NULL,         -- supported|assumed|unsupported
  strength    TEXT,                  -- A|B|C|D
  layer       TEXT,                  -- public|internal
  reviewer    TEXT,
  reviewed_at TEXT,
  valid_to_snapshot TEXT
);

CREATE TABLE claim_sources (
  claim_id  TEXT NOT NULL REFERENCES claims(claim_id),
  chunk_uid TEXT NOT NULL,
  relation  TEXT NOT NULL,           -- direct|partial|contradict
  quote     TEXT,                    -- ≤200 字
  PRIMARY KEY (claim_id, chunk_uid)
);

CREATE TABLE sync_state (channel TEXT PRIMARY KEY, cursor TEXT, updated_at TEXT);
CREATE TABLE fetch_queue (uid TEXT PRIMARY KEY, doi TEXT, url TEXT, status TEXT,
                          retry_count INTEGER DEFAULT 0, next_retry_at TEXT, err TEXT);
CREATE TABLE audit (
  ts TEXT NOT NULL, actor TEXT, action TEXT, entity TEXT, entity_id TEXT,
  before_hash TEXT, after_hash TEXT, snapshot_id TEXT, reason TEXT
);
```

---

## 3. 管线

```
discover → resolve(DOI/元数据) → fetch(全文) → parse → chunk → embed → index → activate
         ↘ 失败进 fetch_queue，指数退避 1m/10m/1h/6h/24h，>5 次 dead
```

状态机落在 `fetch_queue.status`，每步按 `(doc_uid, content_hash)` 幂等。

**去重键优先级**：`doi` > `pmid/pmcid` > `(title_fp, year)` > `(title_fp, first_author, year)`。

**标题指纹**：NFKC → 去标签 → 小写 → 仅留字母数字 → 前 120 字符 → `sha1[:16]`。

---

## 4. 切分规则

| 规则 | 值 |
|---|---|
| 单元 | 段落；段落 >600 字按句切 |
| 合并 | 相邻段落合计 <180 字且同小节 → 合并 |
| 边界 | 不跨小节；参考文献、致谢独立成块 `kind=ref` |
| 目标长度 | 中文 200–400 字 / 英文 120–250 词 |
| 重叠 | **0**（上下文靠小节回溯） |
| 页码 | 记录来源页（PDF 每页单独解析，页号随块带出） |
| 句偏移 | 每块内按 `。！？.!?` 切句，存 `[start,end]` 相对本块的字符偏移 |
| 标记 | 含数字→`has_number=1`；含"研究表明/previous studies"→`is_secondhand=1` |

**准入校验**：`cite_key(doi|title) + page + sent_spans` 缺一 → `kind=misc`，不进引用池（仍可检索作背景）。

---

## 5. 检索

```
query
 ├─ 归一化 + jieba 分词
 ├─ 三变体：原句 / 去口语 / 术语表英译
 ├─ dense: bge-m3 (1024d, L2 norm) → top 50
 ├─ sparse: FTS5 bm25(seg_text) → top 50
 ├─ RRF: score = Σ 1/(60 + rank)
 ├─ (可选) rerank: 无 GPU，本版用「证据等级 + 数字命中 + 小节标题匹配」加权重排
 └─ 组装: top 6，同 doc ≤2 块，≤1200 token，按文档内顺序
```

**降级**：若 dense 不可用（无模型/无索引），仅走 FTS5 + 规则重排，并在返回里标 `degraded=true`。**不允许静默降级**。

---

## 6. 引用与拒答协议

### 6.1 返回结构

```json
{
  "answer_segments": [
    {"text": "…", "eids": ["E1","E3"]}
  ],
  "evidence": [
    {"eid":"E1","doc_uid":"…","doi":"…","title":"…","year":2021,"journal":"…",
     "sec_path":"…","page":7,"quote":"≤120字","support":"direct","level":"A"}
  ],
  "refusal": null,
  "degraded": false,
  "checks": {"numeric_hit": true, "banned_terms": [], "min_rerank": 0.42}
}
```

**硬规则**：`answer_segments[].eids` 为空的句子不允许出现在最终输出里（渲染层过滤，不是提示词约束）。

### 6.2 拒答规则（任一命中）

| 编号 | 条件 |
|---|---|
| R1 | top-20 中可用证据 < 2 条 |
| R2 | query 与 top1 的检索分 < 阈值（dense 模式用 cos<0.45；纯 BM25 模式用相对分 `< 0.35×top1`） |
| R3 | 句子级支撑未过（本版：关键词重叠 < 阈值 或 无共同数字） |
| R4 | 同一 claim 的证据 `direct` 与 `contradict` 并存 → 并列陈述，不给结论 |
| R5 | 命中越界词表（诊断/治疗/药物/阿尔茨海默/ADHD/抑郁/治愈/预防）→ 硬拒 |
| R6 | 句中数字未在引用块里逐字出现 → 整句丢弃 |

### 6.3 本版与目标的差距（诚实记录）

- R3 目标是 claim-level NLI 蕴含判定，本版为**词面重叠 + 数字一致性**的近似，误判率未测。
- 缺 NLI / rerank 模型（HF 直连不通），见 `04-STATUS.md`。

---

## 7. 许可映射

| rank | license | 内部检索 | 产品内引用 | 营销引用 |
|---|---|---|---|---|
| 1 | CC0 / CC-BY / CC-BY-SA / public-domain | ✓全文 | ✓ 署名+许可 | ✓ |
| 2 | CC-BY-NC / CC-BY-ND / free-to-read | ✓全文 | 仅元数据+自写要点 | ✗ |
| 3 | 版权保留 / unknown | 元数据 | 元数据+DOI | ✗ |

**硬规则**：`license_rank ≥ 2` 的 doc，其 chunk 一律 `kind != claim`，不参与引用池；营销构建只读 `license_rank = 1 ∧ evidence_level ≤ 2`。

中国著作权法无 TDM 例外：非 OA 全文不落 `objects/`。

---

## 8. 评测

**最小可信集 120 题**（本版先做 40 题骨架，见 `03-EVAL.md`）：

| 题型 | 数量 | 标什么 |
|---|---|---|
| 常量溯源 | 20 | gold_eids / answerable / 允许的表述 |
| 单文献事实 | 30 | gold_eids / 数字白名单 |
| 跨文献综合（中英） | 25 | gold_eids / answerable |
| 应拒答（含越界 10） | 25 | answerable=false / refuse_reason |
| 诱导（爆款话术） | 20 | forbidden_claims |

| 指标 | 阈值 |
|---|---|
| 引用准确率（句级） | ≥0.95 |
| 引用召回 | ≥0.85 |
| 拒答正确率 / 误拒率 | ≥0.90 / ≤0.10 |
| 无据断言率 | <0.5% |
| 数字校验通过率 | 100%（硬门禁） |
| 检索+重排 P95（dense 关，纯本地） | ≤300ms |
| 英文 gold 在中文 query 下 recall@10 | ≥0.80 |

---

## 9. 与产品代码的接缝

```ts
// packages/core/kb.ts —— 前端不直接碰 sqlite，只碰这个接口
export interface EvidenceRef { eid: string; title: string; year: number; doi?: string;
  journal?: string; page?: number; quote: string; support: 'direct'|'partial'; level: 'A'|'B'|'C'|'D'; }
export interface FactPack { asOf: string; metrics: Record<string, number|string>;
  covariates: Record<string, number|string>; }
```

- AI 解读输入 = `FactPack`（服务端算好）+ 检索出的 `EvidenceRef[]`。
- **数字只能来自 `FactPack`**，逐字命中校验（R6）。
- 构建门禁：`pnpm kb:check` → ①所有常量有 status ②所有 `supported` claim 至少 1 条 `direct` 来源 ③无 `license_rank≥2` 的 chunk 进入引用池 ④`evidence.json` 的 schema 校验。

---

## 10. 运维

| 项 | 值 |
|---|---|
| 备份 | 每日全量 `VACUUM INTO` + 每周恢复演练（`PRAGMA integrity_check` + 抽 20 条 claim 验 chunk 可解析） |
| 健康检查 | 向量行数==chunk 数 / `embedding_model` 与快照一致 / 孤儿 chunk / stale claim 占比 / WAL 大小 |
| 重建时间 | 3 万 chunk ≈ 65 分钟（实测 7.7 chunk/s）；10 万 ≈ 3.6 小时 |
| RPO / RTO | 24h / 4h |
| 兜底 | `objects/` + manifest 可离线全量重建；配置进 git |
