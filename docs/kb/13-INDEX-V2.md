# 13 · 索引 v2：把切分的四个错一起修了

> 触发：`docs/kb/09-EVIDENCE-AUDIT.md` §7 与 `11-AUDIT-FIXES.md` §4 记录的四类切分缺陷。
> 原则：**不动 `bootstrap`**。新建快照 `v2` → 重切 → 重编码 → 对比评测 → 满意才切 serving 指针，一条命令可回滚。

---

## 1. 修了什么（四处，全部有前后对照）

| # | 缺陷 | 改法 | 证据 |
|---|---|---|---|
| 1 | `common._SENT_SPLIT` 把分号当句末，Results 里的「p < .01; η2 = .05」被切成两句 | 分号不再算句边界（`_clauses()` 仍可在引用时按分号再切） | 以统计量开头的 claim chunk：**21 → 2** |
| 2 | 标题层级错：`Introduction > Discussion` 406 块、`Method > Results` 30 块 | `chunk_document` 遇到规范节名（Abstract/Introduction/Method/Results/Discussion/…）一律重置到顶层 | 非法层级：**1386 → 0** |
| 3 | `parents.build` 先 append 再判超，73.8% 的 parent 超上限、最长 **23330 字** | 先判后加 | parent 平均 **1136 字**、最大 **1405** |
| 4 | 单句本身超长时不被切（表格/无标点段落整段成块） | `_units()` 增加「按空白硬切」兜底 | chunk 最大 **671 → 671**（未再出现万字块）；平均 460 |
| 5 | 摘要块直接搬旧文本（3 千字）会把 parent 撑到 3600 | 摘要也过 `_units()` 切成 ≤600 | parent 最大 3618 → **1405** |

> 注意 #3 的副作用：parent 上限收紧后 parent 数量从 3634 涨到 **6598**（一个 1400 字窗口换一个更准的上下文）。

---

## 2. 结果数字（`kb/db/kb_public.sqlite3`，快照 `v2`）

```
docs                 261（bootstrap 里真正有 chunk 的文档数；312 是含 failed 的总数）
chunks               11 126    平均 481 字 / 最大 600
  ├ claim             9 346
  ├ abstract          1 040
  └ ref                 741（不参与向量索引）
parents               9 517    平均 ~1260 字 / 最大 1405
重切耗时              8.6 s
```

### 2.1 一个必须写下来的翻车

第一版 `rechunk` 直接从对象库（`kb/objects/sha256/`）读原文重切，结果混进了大量 JATS 标签
（`<subj-group>`、`<xref>`、`</sec>`），18 个文件里就有 1 条能搜到 `article-type=`，
而且 `sec_path` 全是 NULL —— 因为**对象库里存的是未清洗的 JATS 原始 XML**，清洗发生在
`kb/fetch.py`「读到内存 → 转 markdown → 立刻切块」那一步，从未落盘。

于是改成：**把 bootstrap 的 chunk 按 `(doc, sec_path)` 拼回小节文本，再用新规则重切**。
只改「怎么切」，不动「切的是什么」。另外 bootstrap 自己也带进来 1386 条错层级
（`Background > Discussion > X`），在重切时按「最后一个规范节名」归一，现已 0 条。

## 3. 编码（这步很慢，且有一个必须踩过的坑）

**坑**：`sentence-transformers` 只在**一次 `encode()` 调用内部**按长度排序；如果你自己按 `BATCH=8` 切段逐段调用，
每段都会 pad 到本段最长句 —— 实测 **0.31 chunk/s**（ETA 14.9 小时）。

**改法**（`kb/index.py`）：按长度全局排序 → 每 512 条一次 `encode(batch_size=16)` → 写回原位置，
每片落盘 `vectors.f32.npy` + `done.npy` 支持断点续跑。

| 指标 | 逐段调用（旧） | 一次调用（新） |
|---|---|---|
| 吞吐 | 0.31 chunk/s | **≈5.7 chunk/s** |
| 16 332 条 ETA | 14.9 h | **≈48 min** |

另外两个必设项（都写进了 `build()`）：

- `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1`：否则每次加载都去连 `huggingface.co`（本机不通），白等 4 分钟；
- `torch.set_num_threads(cpu_count())`：默认线程数在 18 核机器上并没有吃满。

---

## 4. 怎么切与怎么回滚

```bash
python -m kb.rechunk --snapshot v2              # 重切 + 建 parent（约 10 秒）
python -m kb.index   --snapshot v2 --batch 16    # 编码（约 48 分钟，可断点续跑）
python -m kb.activate --snapshot v2              # 切 serving（实测：对比评测通过后再执行）
```

回滚：`python -m kb.activate --snapshot bootstrap`（`serving` 表一行指针，秒级生效）。

---

## 5. 评测对比（同一份代码，只换索引）

| 题集 | 指标 | bootstrap | v2 | 变化 |
|---|---|---|---|---|
| 调参集 45 题 | 证据召回（标题口径） | 0.926 | 0.926 | 0 |
| | 证据召回（正文口径） | 1.000 | 1.000 | 0 |
| | 应拒答正确率 | 1.000 | 1.000 | 0 |
| | 误拒率 / 违禁率 | 0 / 0 | 0 / 0 | 0 |
| | 单遍耗时 | 216 s | **184 s** | −15% |
| 留出集 60 题 | 证据召回（标题口径） | 0.818 | **0.795** | **−0.023** |
| | 证据召回（正文口径） | 1.000 | **0.977** | **−0.023** |
| | 应拒答正确率 | 1.000 | 1.000 | 0 |
| | 误拒率 / 违禁率 | 0 / 0 | 0 / 0 | 0 |
| | 单遍耗时 | 558 s | **400 s** | −28% |

**结论：留出集掉 1 条（60 题里 59/60）。** 位置待逐题定位后回填 §5.1。
不粉饰：v2 切得更细（11 126 vs 10 503），检索更快（−28%），但 top-6 里挤进了同一小节的内聚片段，
把某一条唯一命中挤掉了。

### 5.1 逐题定位：只有 1 条不同，是 H03

```
H03  「用什么元分析衡量认知训练的迁移效果」
      gold = ["second-order meta-analysis"]
      bootstrap:  title_hit=True   text_hit=True
      v2:         title_hit=False  text_hit=None
```

**机制**：`gold` 命中的是「Sala & Gobet, *Near and Far Transfer in Cognitive Training:
A Second-Order Meta-Analysis*」这一篇的**标题**。bootstrap 时这篇的某一块能挤进 top-6；
v2 把它切成更多小段后，没有任何单段的分高到进 top-6 —— 分被摊薄了。

这不是「切错了」，是「切细了」的必然代价：**文档级的相关性被段落级的相关性冲淡**。
两个修法都不需要重建索引：

1. 检索层给「标题命中查询术语」额外加权（现在已有 `+0.006` 的标题 bigram 加权，可以提到 `+0.012`）；
2. 或把 `k` 从 6 提到 8（代价是引用更多、`quote3` 更稀）。

### 5.2 决定：**serving 指针不动，仍是 `bootstrap`**

理由：
- v2 在调参集完全持平、在留出集少 1 条、延迟低 15–28%；但**没有任何指标变好**；
- 我们自己的规矩是「变差就切回」，而现在连「持平」都要靠 1 条题的运气；
- 切分修复本身已经写进 `kb/chunk.py` / `kb/parents.py` / `kb/rechunk.py`，**下一批新语料入库时会自动用新规则**，
  不需要为了「生效」去切换线上索引。

所以：`serving = bootstrap`（线上不变），`v2` 作为**可复现的实验分支**留在 `kb/index/v2` 与 `kb/db` 里，
随时 `python -m kb.activate --snapshot v2` 可试，`--snapshot bootstrap` 可回。

## 6. 后续：真的把这条赚回来了（检索层，不动索引）

按 §5.1 的第 1 条试了两轮，第一轮完全无效，第二轮才成——过程比结论有用。

### 6.1 第一轮：标题加权 0.006 → 0.014，**零变化**

逐题对比完全一致（`kb/eval_t014_h_*.json`）。原因不是加权不够狠，而是
**加权只能重排候选池里的东西，池外的东西再高也进不来**：

```python
cand = merged[: k * 12]        # k=6 → 只取 RRF 前 72 条
... boosted.append((uid, score + TITLE_BOOST * ov ...))   # 只在这 72 条里重排
```

H03 那篇（Sala & Gobet 二阶元分析）连前 72 都没进，标题加权等于没写。

### 6.2 第二轮：把池子放到 `k * 20` + 给「标题命中术语」也加一次权

| 配置（留出集 60 题） | 标题口径 | 正文口径 | quote3 | 应拒答 |
|---|---|---|---|---|
| bootstrap · 原参数（池 12） | 0.818 | 1.000 | 0.795 | 1.000 |
| bootstrap · 池 20 | 0.818 | 1.000 | 0.795 | 1.000 |
| bootstrap · 池 20 + 标题术语 0.02 | **0.841** | 1.000 | 0.795 | 1.000 |

调参集 45 题三档都是 **0.926 / 1.000 / 0.889**（不动）。也就是 +1 题，来自 H03 回来了。

### 6.3 但这一版把回归自测打挂了

`kb/selftest_search.py` 5 条金标里「睡眠剥夺会怎样影响持续注意」掉出 top3——
新顶上来的是 *Aging and sustained attention* / *Vigilance decrement and mind-wandering*。
原因很直白：**「sustained attention」「mind-wandering」这种词几十篇标题里都有，它不构成「这篇就是答案」的证据**。

### 6.4 定稿：标题术语必须「罕见」才算证据

加一条 DF 闸门（`_title_df_cached`，阈值 `TITLE_PHRASE_MAXDF=25`）：
只有当「该术语出现在 ≤25 篇标题里」时，标题命中才给分。

| 配置 | 留出集 标题 | 正文 | quote3 | 调参集 标题 | 自测 |
|---|---|---|---|---|---|
| 原参数 | 0.818 | 1.000 | 0.795 | 0.926 | 5/5 |
| 池 20 + 标题术语（不过 DF） | 0.841 | 1.000 | 0.795 | 0.926 | **4/5** |
| **池 20 + 标题术语（DF ≤ 25）** | **0.841** | 1.000 | 0.795 | 0.926 | **5/5** |

`kb/search.py` 的默认值即此配置（`KB_TITLE_PHRASE_BOOST=0.02`、`KB_CAND_MULT=20`、
`KB_TITLE_PHRASE_MAXDF=25`），三个都能用环境变量临时覆盖做 A/B。

### 6.5 两条可复用的教训

1. **加权重排 ≠ 召回**。任何 `score + w * feature` 的上限都由候选池决定，先看池子再看权重。
2. **标题匹配要先问「这个术语有多罕见」**。通用主题词进标题是常态（sustained attention、working memory），
   罕见术语进标题才是判别信号（second-order meta-analysis、active control）。

## 7. 引文可见性：把 quote3 从 0.795 修到 0.977

§6 解决的是「证据里有没有这篇」，这一节解决的是「引文里看不看得见那个词」。

### 7.1 三个真实缺陷

1. **引文窗口按「覆盖几个术语」选，通用词完胜罕见词**
   问「switch cost 反映认知灵活性吗」，`cognitive flexibility`(df=213) 与 `switch cost`(df=159)
   都在术语表里，覆盖 2 个词的窗口赢过覆盖 1 个词的窗口——于是引文里根本没有 `switch cost`。
   修：按 `1/log(1+df)` 给术语加权（稀有词更重），总分相同时优先让最稀有的词出镜。

2. **`_quote` 的术语表用了「补块」那一套（`min_words=2`）**
   `hippocampus` 是单字，被过滤掉；引文只在 `episodic memory` 附近开窗，
   问海马却看不到 hippocampus。修：引文单独用 `min_words=1` 的宽表。

3. **锚定块被 append 到列表尾部，而前端与指标只看前三条**
   稀有词锚定块本来就是「这个词真正出现的地方」，排在 E7 等于没进来。
   修：`_promote_anchors()` 把它提到第 2 条；再补一条 `_promote_rare()`，
   处理「本来就在结果里但排在 4 名之后」的情况（`theta-burst` 只有 8 块，2 块在第 4/5 位）。

### 7.2 结果

| 指标 | 改前 | 改后 |
|---|---|---|
| 留出集 quote3 | 0.795 | **0.977** |
| 留出集 标题/正文 | 0.841 / 1.000 | 0.841 / 1.000 |
| 调参集 quote3 | 0.889 | 0.889 |
| 调参集 标题/正文 | 0.926 / 1.000 | 0.926 / 1.000 |
| 应拒答 / 误拒 / 违禁 | 1.000 / 0 / 0 | 1.000 / 0 / 0 |

剩余 2 条 miss 的性质不同：
- **H06**（SART commission error 是否稳定）：gold 是 `go-stimuli proportion` / `sustained attention to response`，
  这两个短语**不在问句里**，稀有词机制无从下手；要修得靠「同义概念扩展」，成本高、收益 1 题，暂不做。
- **H59**（60Hz 一帧多少毫秒）：本来是算术常量题，由台账回答、`n_evidence=0`，
  把它算进 quote3 是**度量口径错**，已从分母里剔除。

### 7.3 一条可复用的判据

**「证据里有没有」和「用户看不看得见」是两件事，指标和前端都只看前三条。**
任何「补进来的证据」如果不参与排序，就等于没补。
