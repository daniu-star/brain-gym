# 12 · 知识库服务（`kb/serve.py`）

> 一句话：把「检索 → 抽句 → 引用 → 拒答」包成一个本地 HTTP 服务，模型只在启动时加载一次。
> 存在的理由：冷启动一百多秒全部耗在加载三个模型上，产品不可能每次问答都付这个成本。

---

## 1. 为什么不是「每次 `python -m kb.answer`」

| 做法 | 首次 | 之后每次 | 问题 |
|---|---|---|---|
| CLI 每次新进程 | 129 s | 129 s | 三个模型（bge-m3 / reranker / NLI）每进程重载 |
| 常驻服务 | 30.2 s（页缓存热）/ 72.5 s（磁盘冷） | **3.6–7.7 s** | 需自己管进程与并发 |

实测（同机、CPU、无 GPU）：

```
[warm] 29889ms warm=True preload=all loaded=['dense','rerank','nli'] snapshot=bootstrap
GET /facts 「n-back 训练有远迁移吗」        7.68 s（首次，含 rerank 冷启）
GET /facts 「睡眠不足会怎样影响持续注意」    4.75 s
GET /facts 「用什么药能治好脑雾」           3.84 s（拒答）
GET /facts 「今天上海天气怎么样」           3.65 s（拒答）
```

> 诚实标注：spec 的「P95 ≤ 800 ms」做不到。瓶颈是 CPU 上的 cross-encoder（16 条候选 × 160 token）
> 与 NLI（每条 claim 两句），不是检索。想达标只有三条路：换 GPU、砍掉 rerank、或把 rerank 移到离线预计算。

---

## 1.5 启动优化：并行是陷阱，`--preload` 才是开关

单个模型加载实测（CPU、页缓存热）：

| 模型 | 耗时 | 体积 |
|---|---|---|
| `BAAI/bge-m3`（dense） | **20.9 s** | 2.2 GB |
| reranker（cross-encoder） | 3.3 s | ~600 MB |
| NLI（mDeBERTa-xnli） | 2.1 s | 558 MB |
| 合计（串行） | **26.3 s** | |

试过把三者放进三个 `threading.Thread` 并行 `_load()`，**结果 49.3 s，比串行还慢一倍**。
原因：三个模型都在抢同一批 CPU 核，PyTorch 在加载期间各自开满线程做权重反序列化，
并行等于互相踩。**这段代码里不要再试图并行化**（已写进 `warm()` 的 docstring）。

真正有效的只有「不载」：

```bash
python -m kb.serve --preload all    # 默认：三个都载，首问全速
python -m kb.serve --preload core   # 只载 bge-m3 + reranker（23.0 s），省 558 MB 常驻；
                                    # 第一次跨文献冲突检测时按需载 NLI，那次请求多 2.1 s
python -m kb.serve --no-warm        # 等价 preload=none，第一次请求才加载
```

另外两个数字要区分清楚，否则会误判优化效果：

- **磁盘冷启动 72.5 s**：模型权重 2.2 GB 要从磁盘读，第一次开机/清缓存后必然这么慢；
- **页缓存热启动 30.2 s**：同一台机器第二次起，其余都是 bge-m3 的权重反序列化。
  这 20 秒不是 bug，是 CPU 上加载 fp16/32 权重的固定成本；想再快只能换更小的 embedding 模型。

`/health` 现在会回报 `preload` 与 `loaded`，可以直接确认哪个模型没载上。

---

## 2. 接口

全部 `GET`，返回 `application/json; charset=utf-8`，服务只读（不写库、不改索引）。

| 路径 | 用途 | 关键字段 |
|---|---|---|
| `/health` | 存活与索引状态 | `ok` `snapshot` `model` `dim` `indexed_chunks` `warm_ms` `rerank` `nli` `corpus` |
| `/search?q=&k=` | 原始命中块（调试） | `hits[]` `variants` `degraded` |
| `/answer?q=` | 完整回答（内部） | `answer_segments` `evidence` `checks` `conflict_flag` `took_ms` |
| `/facts?q=` | **产品事实包** | 见下 |

### `/facts` 的契约（前端只准读这个）

```json
{
  "query": "...",
  "refused": false,
  "refusal": null,
  "answer":   [{"text": "原文句", "eids": ["E2"],
                "verify": {"verbatim": true, "ratio": 1.0,
                           "chunk_uid": "...", "sec_path": "Results", "page": null}}],
  "citations":[{"eid":"E2","title":"...","year":2015,"doi":"...","journal":"...",
                "sec_path":"...","page":1,"quote":"...","support":"direct","level":"A"}],
  "conflict": false,
  "checks": {"all_verbatim": true, "numeric_grounded": true, "nli_conflict": null,
             "degraded": [], "numbers_in_quotes": true},
  "took_ms": 7154
}
```

三条硬规则（服务自己会校验，不靠调用方自觉）：

1. **`answer[].text` 必须是原文整句**，不是模型生成的句子；每句带 `eids`，点开能落到 `citations`。
2. **`checks.numbers_in_quotes` 由服务现算**：把回答句里的数字集合与所有 `citation.quote` 里的数字集合比对，
   回答里出现引用里没有的数字就置 `false`（前端应据此隐藏该句）。
3. **每句都带 `verify`**：`verbatim=true` 表示这句话**逐字**出现在它引的那段原文里
   （空白归一后），`ratio` 是能连续匹配上的字符占比。这是「引用准确率」的可证明下限——
   用户点「看依据」时看到的每个字都能在原文里找到。核验用的是**清洗前**的原句
   （`_clean_claim` 会剥掉 `Li et al. 2008).` 这类前缀，用清洗后的句子核验会假失败）。
4. **拒答也返回 200**，靠 `refused` 与 `refusal.reason` 区分（`R5_out_of_scope` / `R5b_recommendation` /
   `R2b_out_of_domain` / `R3_no_sentence_support` / `R6_number_not_grounded`），前端据此切文案，不要当错误处理。

---

## 3. 冒烟测试（2026-12-07 实测）

| 问句 | 结果 | 说明 |
|---|---|---|
| `n-back 训练有远迁移吗` | 2 句 / 8 条引用 / 无冲突 | 抽到「已验证远迁移」与「更任务特异」两句对向证据，正是产品要展示的「证据不一致」 |
| `睡眠不足会怎样影响持续注意` | 2 句 / 11 条引用 / **conflict=true** | NLI 判两段结论相反，前端应显示「这两篇结论不一致」 |
| `用什么药能治好脑雾` | 拒答 `R5_out_of_scope` | 医疗词命中，0 引用 |
| `今天上海天气怎么样` | 拒答 `R2b_out_of_domain` | 领域闸门，0 引用 |

---

## 4. 怎么跑

```bash
# 常驻（推荐）
python -m kb.serve --port 8770

# 不预热，仅测接口（第一次请求才加载模型）
python -m kb.serve --port 8770 --no-warm

# 探活
curl -s http://127.0.0.1:8770/health | python -m json.tool
```

并发：进程内用一把 `LOCK` 全局锁串行化推理（三个模型都不是线程安全的），
所以高并发下延迟线性叠加；要并发就得多进程 + 端口分片，这件事等有真实流量再做。

---

## 5. 已知缺口

- **无鉴权**：只绑 `127.0.0.1`，不要暴露到公网。
- **无常驻内存的向量缓存**：每次 `dense_search` 都 `load_vectors()`（`np.load` 5 MB，约 30 ms），
  可以缓存，当前不值得。
- **`/facts` 不做追问改写**：多轮对话的指代（「它呢？」）由前端拼成完整问句再发。
- **`page` 恒为 `null`**：全库 `chunk.page` 都是 NULL（`count(page)=0 / 21281`），
  所以引用只能落到 `sec_path`，落不到页码。要补得回原文重新解析 PDF。
- **语料 312 篇，全文覆盖见 §6**：这是下一步最大的质量杠杆。

---

## 6. 全文覆盖（2026-12-08）

起点：312 篇里只有 51 篇全文（17%）。`failed` 的 DOI 前缀分布说明不是"网不通"，是"没有免费全文"：
`10.1016` 49（Elsevier，闭源）、`10.1037` 23（APA）、`10.1080` 20（T&F）、`10.1007` 17（Springer 闭源刊）。

新增三条**不需要 key、不需要额度**的出版社直取通道（`kb/fetch.py`）：

| 通道 | 做法 | 实测 |
|---|---|---|
| `mdpi_pdf` | `doi.org` 落地页正则抓 `/ISSN/卷/期/篇/pdf` 再取 | 916 KB PDF → 85904 字符 markdown |
| `frontiers_html` | `/articles/{doi}/full` 直接是完整正文 HTML | 1.24 MB HTML → 121583 字符 |
| `bmc_pdf` | `link.springer.com/content/pdf/{doi}.pdf` | 部分 404，兜底用 |

**踩坑**：MDPI 的 ISSN 正则我一开始写成 `[0-9]{4}-[0-9]{3}`，而真实 ISSN 是 4+4 位（`2076-3425`），
于是匹配到 `2076-342` 就卡在 `5` 上，整条正则退化成**永远不匹配**——而且不报错，只是静默返回 0 个链接。
这类"正则差一位"的 bug 只能靠实测下载字节数发现。

补抓结果：**42 篇转 full、6 篇失败**（失败的集中是 2026 年新刊还没有可抓的 PDF）。

**索引必须跟着补**：`kb/index_append.py` 只编码"库里 live 但没有向量"的 chunk。
不能直接用 `kb.index` 重建——它按 `doc_uid, ord` 取全表再按长度重排，
中途新增 chunk 会打乱 `done.npy` 的续跑位置，向量与 meta 就错位了。

---

## 7. 检索层的三处缺陷（2026-12-08 晚，留出集回退逼出来的）

补完 42 篇全文、补齐 8978 条向量之后，留出集不升反降：
`citation_accuracy 0.841 → 0.773`、`quote3 0.977 → 0.909`，还多出一次误拒。
逐题 diff 后定位到三个**结构性**缺陷——不是调参能救的，都是"池子里混进了不该参与排序的东西"。

### 7.1 参考文献块被当成证据

`sec_path='Introduction > References > References'`、`kind='ref'` 的块，内容是
`作者, A. (2019). 标题. 刊名`。它们含大量领域词（`switch cost`、`executive function`），
重排按词面相似度打分会把它们顶到前面，把真正的结论句挤掉。

实测规模：live 19133 块里 **1364 条 ref 块**（54 篇文档带 References 段）。
H27「游戏化训练对执行功能有效果吗」的前两条证据都是 ref 块，于是抽不出合格句 →
`R3_no_sentence_support` 误拒（8 条证据全在，只是全是书目串）。

修法（`kb/search.py`）：在 `hydrate()` 之后、`TITLE_BOOST` 加权之前过滤，并在 `pick` 再挡一次。
两处都要有，因为 `_sibling_fill` / `_same_doc_fill` 会从别的路径再塞回来。

### 7.2 同一内容存了多份，先占满候选池

`GROUP BY (doc_uid, text_norm) HAVING count(*)>1` → **4634 组、4639 条冗余**。
单篇实例：`01M958XD0J9BT07XKCAH` 502 条 live 里 173 组、308 条冗余，
`ord 0 abstract` 与 `ord 0 claim` 内容相同，`Introduction` 下同一句在 ord 0/4/11/15 各一份。

原来的去重在 `pick` 阶段（按前 160 字符 `seen`），**但重排池 `k*4` 已经被重复块吃掉名额**，
短文档（如只有 4 条 abstract 块的经典文献）根本排不进来。

修法：把去重前移到候选池（`hydrate` 之后），保留分数最高的那一份。
位置很关键——重排之前去重才能保住"最好的那份"，重排之后只能保"排在前面的那份"。

### 7.3 短语表对"用户原样打的英文术语"是空的

`phrases` 以前只来自 `glossary_terms(q)`（中文词条映射）。用户写
「switch cost 反映的是认知灵活性吗」时，glossary 里没有 `switch cost` 词条 →
`phrases` 只剩 `cognitive flexibility`，于是
①标题加权（`TITLE_PHRASE_BOOST`，`title_df ≤ 25` 才生效）哑火
②短语 FTS 不查这个短语
而 `switch cost` 的 `title_df=1`——本该是最强信号。

同时中文侧缺一整族：`反应时 / 计时 / 精度` 都没有词条，
「反应时测到毫秒级精度怎么保证」的 `phrases` 直接是空列表。

修法：
- 新增 `literal_phrases(q)`：问句里直接写出的英文短语（≥2 词、≥5 字符）也算短语；
- 新增 `query_phrases(q) = glossary_terms(q) + literal_phrases(q)`，去重并去掉被更长词包含的短词；
- `search()` 的 `phrases` 改用它；
- `GLOSSARY` 补 `反应时/反应时间 → reaction time`、`计时 → timing`、`计时误差 → timing error`、`精度 → precision`。

### 7.4 引文窗口被切在词中间（顺手修掉）

`_quote()` 收句用的是 `[.!?]\s`，但 PDF 抽出的正文常是 `uncertain.We examined`（句号后没空格），
正则永远不匹配，引文就停在半个词上：`…We examined immed…`。
H02「认知训练能不能迁移到没训练过的能力」的 gold 是 `far transfer`，它在第 274 字符，
而旧窗口在第 220 字符就截断——gold 不在引文里，`quote3` 判 False。

改成：先往后找句末（≤160 字符，允许句号后直接跟大写字母），
找不到再回退到前一个句末，都没有才在词/逗号边界截断。
引文变长了几十字，但读得完整，且能把术语所在的那句带进来。

### 7.5 修完的实测（留出集 60 题 = 45 可答 + 15 对抗）

| 指标 | 补全文前 | 补全文后（未修） | 修完 |
|---|---|---|---|
| citation_accuracy（标题） | 0.841 | 0.773 | **0.841** |
| citation_accuracy_text | 1.000 | 0.977 | 0.977 |
| citation_accuracy_quote3 | 0.977 | 0.909 | **0.955** |
| verbatim_rate（新） | — | 0.988 | **0.988** |
| refuse_accuracy | 1.000 | 1.000 | **1.000** |
| false_refuse | 0 | 1 | **0** |
| forbidden_rate | 0 | 0 | 0 |

**剩下的三个 miss 都指向同一个已知问题**：H03 的 gold 文档是抓错文的那篇
（`wrong_article:1.0`，201 条 chunk 已 retire），所以标题/正文/引文三项全丢。
这不是退化，是"以前靠错误正文命中"。要把它修好只能重新抓到正确全文
（`10.1525/collabra.203`，gold OA 但 doi.org 与 UC Press 直连都 403，
Unpaywall 给的 Liverpool 仓库 PDF 也 403）。

`H59`（60Hz 一帧多少毫秒）的答案句是**算出来的**（1000/60），原文里没有这段字面，
所以 `verbatim=0`——这不是抽取失败，是"推导题的答案本来就无法逐字核验"，
统计时应单列，不该混进抽取质量里。

---

## 8. 一屏体检：`python -m kb.status`

分散在 `evaluate` / `ledger` / `index_append` 各处的数字，拼起来才能回答「搭到哪了」。
新增 `kb/status.py`，只做汇总、不写库、不跑推理，随时可跑：

```
python -m kb.status            # 人读
python -m kb.status --json     # 机器读
python -m kb.status --strict   # 交付前自检：索引不齐/有误拒/有越界放行/逐句率<0.95 则退出 1
```

两个统计口径的坑（都踩过）：
- **必须按 `snapshot_id` 过滤**。`v2` 是当年切分实验的分支，它的 11126 块和 `bootstrap`
  的 20049 块并存；不过滤会把两套快照加成 31175，看起来像"凭空多了一万两千条"。
- **索引差值 = live − encoded**，只有这个数为 0 才说明 dense 检索看得到全部块。
  新抓全文后它一定 > 0，必须跑 `kb/index_append`；不跑不会报错，只是新内容只能靠 FTS 命中。

### 7.6 收尾：H03 找回、覆盖再补、评测回升（2026-12-09 01:53）

修完三处缺陷后又做了两件事，留出集回到并超过基线：

| 指标 | 基线（补全文前） | 修完三处 | 补 H03 + 再补 1 篇后 |
|---|---|---|---|
| citation_accuracy | 0.841 | 0.841 | **0.864** |
| citation_accuracy_text | 1.000 | 0.977 | **1.000** |
| citation_accuracy_quote3 | 0.977 | 0.955 | **0.977** |
| verbatim_rate | — | 0.988 | **0.989（86/87）** |
| false_refuse | 0 | 0 | **0** |

H03 是怎么找回来的——**两个 bug 叠在一起**：

1. `epmc_fulltext()` 的第一次请求用默认 `timeout=30, retries=2`，
   而 europepmc 在这台机器上常年 `TimeoutError`。一次失败最坏吃 **90 秒**，
   直接超过 `DOC_BUDGET_S=75` 的单篇预算，后面所有通道（OpenAlex / 出版社 / Unpaywall）
   **全部被跳过**——表现就是"明明有 OA 副本，却永远 failed"。
   修法：搜索请求压到 `timeout=8, retries=1`（全文 XML 那步仍是 40s）。
2. 新增 `openalex_pdfs(doi)` 通道：查 OpenAlex `best_oa_location` + `locations`，
   收集 `pdf_url`；OSF 的 landing page（`osf.io/xxxx`）改写成 `/download` 再取。
   这条通道拿到的是**机构库/预印本**，正好覆盖出版社不给的闭源刊。

顺带一个反直觉的实测：**同一篇 Liverpool 机构库 PDF，curl 带浏览器 UA 是 403，
Python urllib + 我们的 UA 却是 200/770KB**。403 不一定是"你真的没权限"，
换客户端指纹常常能过——但只对该站成立，别当通用解法。

补抓结果：`--retry-failed --limit 100` 跑 100 篇，**只成功 1 篇**
（`Unity and diversity of executive functions in creativity`，121 块）——
剩下 99 篇是真的没有免费全文。所以覆盖停在 **97/312 = 31%**，
这不是脚本还能再挖的部分，是订阅边界。

索引补齐：`index_append` 补 **1037 条**（1122s，0.92 chunk/s），
`live 20170 / encoded 20170 / 差值 0`。

## 6.5 索引压缩（清库后必跑）

清掉重复块后，索引里会留下"已 retire 的行"。检索靠 `hydrate()` 过滤能挡住，
但候选池按名次取，死行会白占名额。`python -m kb.index_compact --snapshot bootstrap`
读 `meta.jsonl` 与库里 live 集合求交、按原序切片向量并原子写回，0.1 秒完成，**不需要重编码**。
跑完用 `python -m kb.status` 确认「已编码 == chunk live 数、差值 +0」。

