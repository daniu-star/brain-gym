# 知识库 05 · 台账与门禁

> 目的：让「我们敢对外说的话」这件事**可被机器检查**。文案组写一句话之前，先看它在台账里有没有 `supported` 状态和一条 `direct` 来源；没有就只能写进内部文档。

---

## 1. 三个库表

| 表 | 位置 | 内容 |
|---|---|---|
| `constants` | `kb_meta.sqlite3` | 7 个常量（值 / 尺度 / 性质 / 公式 / 归属 / 备注） |
| `claims` | `kb_meta.sqlite3` | 11 条对外表述（statement / forbidden / scope / status / strength / layer） |
| `claim_sources` | `kb_meta.sqlite3` | claim → chunk 的引用（relation=direct\|partial + 原文 quote） |

`quote` **必须是 chunk.text 的字面子串**，`seed` 时会校验，不是子串就拒收——防止手打一句「差不多的话」当引用。

---

## 2. 常量：先分性质，再谈出处

| key | 值 | 性质 | 说明 |
|---|---|---|---|
| `SE_SINGLE` | 1.6 | derived | T 分尺度估计；d′ 尺度约 0.4–0.6 |
| `MDC95` | 4.4 | derived | `1.96×√2×SEM`；与 LAMBDA 的 se 尺度冲突，待重算 1.39 |
| `LAMBDA` | 0.71 | derived | `τ²/(τ²+se²)`，τ²=0.6、se=0.5 |
| `Z80` | 1.28 | derived | 中央 80% 区间，**不是 80% power**（后者≈2.8） |
| `TARGET_ACCURACY` | 0.80 | product_choice | 仅 n-back / 切换的锚点，SART/SDMT/PAL 不适用 |
| `TIMING_BUDGET_MS` | 16.7 | engineering | `1000/60`，是量化步长不是端到端误差 |
| `WEIGHTS` | wm.25 att.25 speed.20 flex.15 epi.15 | product_choice | 文献无「认知权重」定论，不得引外部文献 |

规则：`derived` 必须有 `formula_ref`（公式本身），**不允许给推导值编一个出处**；`product_choice` 不允许标成 A/B 级「有据」。

---

## 3. 表述：4 条 supported 全部挂了来源；6 条 assumed 只在内部用

| claim | 状态 | 来源 | 关系 |
|---|---|---|---|
| `C-NEAR-TRANSFER` | supported | Schwaighofer 2015 元分析（经 Motor timing 2020 转述） | direct |
| `C-FAR-TRANSFER` | supported | Cognitive and neural outcomes of EF training (2026) | direct |
| `C-MDC` | supported | The Applicability of SEM and MDC (2018) | direct |
| `C-NBACK-FAR` | supported | Dual N-Back WM Training in Healthy Adults (2016) | direct |
| `C-SART-INDEX` | **assumed** | 两篇 Go-stimuli proportion (2016) | partial ×2 |
| `C-PRACTICE-EFFECT` | **assumed** | 无 CC-BY 直接来源 | — |
| `C-RECOVERY` | **assumed** | 无 CC-BY 直接来源（2026-12-09 新增） | — |
| `C-TIMING` | **assumed** | 无直接来源（工程推理） | — |
| `C-WEIGHTS` / `C-LAMBDA` | assumed | 产品自选 / 推导 | — |
| `C-DIAGNOSIS` | unsupported | 永不允许表述 | — |

### 为什么把三条降级

- `C-SART-INDEX`：语料里能引的两篇都是 **partial**——它们说「commission error 随 Go 比例上升、受策略影响」，但**没有一句**说「commission error 是持续注意的主要指标」。方法学上那句在 `A methodological note…`（license_rank 2），外引不合规。
- `C-PRACTICE-EFFECT`：语料内唯一明确讲练习效应的是评论回复（rank 2）与儿童 WM 训练研究（rank 3），CC-BY 里没有。
- `C-TIMING`：浏览器计时精度的文献一篇都没采到，这条本来就是工程推理（`1000/60`），标 assumed 比硬编来源诚实。

**降级的后果**：这三条不能出现在对外页面；对外只能说「本产品按 XX 方法学惯例处理」。要升回 supported，得先补到 OA 直接来源（`docs/kb/04-STATUS.md` G1 的活）。

---

### 2026-12-09 新增 `C-RECOVERY`

产品内核是「恢复」，但台账此前**没有任何一条**关于睡眠/恢复——恢复既是卖点又零依据，这是最大的洞。
现在立一条 `assumed`（无 OA 直接来源，先按「不能对外」处理）：

- 允许表述：睡眠与休息影响当天的认知表现，但个体差异大，我们只把它当作状态提示，不据此判断能力变化。
- 禁用：`睡少了所以变笨 / 熬夜导致记忆力下降 / 睡眠不足造成认知衰退 / 早起能提高智力`。

配套改了一句现有文案（`docs/design/v13/demo/app.html:320`）：
「在你自己的记录里，这一项总是先掉」→「这是今天的输入，不是对能力的判断」；
「低 4 分，单天波动不算掉线」→「低 4 分，在测量误差（MDC 4.4）之内，不当作变化」——
后半句现在挂在 `C-MDC` 上，是可点开依据的表述。

## 4. 门禁拦什么（`python -m kb.ledger check`）

1. 常量缺 `value` / `nature` 非法 / `derived` 缺 `formula_ref`
2. `claim.status` 非法；`supported` 但 **0 条 direct**；来源 chunk 不存在 / 已退役 / `license_rank ≥ 2`（不可外引）
3. `unsupported` 的 claim 却写了允许表述
4. `product_choice` 常量被标成 A/B 级有据

自测（`python -m kb.selftest_gate`）在临时副本上人为制造四类违规，必须全部被拦：

```
PASS 基线：干净副本通过
PASS 删掉 direct 来源会被拦            ['[claim] C-MDC status=supported 但无 direct 来源']
PASS 悬空 chunk 引用会被拦            ['[claim] C-NBACK-FAR 来源 chunk 不存在: NOT-A-REAL-CHUNK']
PASS 推导常量缺公式会被拦              ['[const] MDC95 是推导值但缺 formula_ref']
PASS 不可外引来源会被拦                ['[claim] C-MDC 引用了不可外引来源(license_rank=3): 01M953K9EJ6P2NQ8QP0W']
```

> 写这个自测的直接原因：第一版 `check()` 永远打印「通过」——因为它把 `claim_sources` 查在了 `meta` 库、把 `chunk` 查在了 `pub` 库，join 一执行就抛异常被自己吞掉。**「门禁通过」这四个字，必须靠一次故意失败来证明。**

---

## 5. 产物

- `kb/manifests/evidence.json`：给前端「看依据」抽屉用的证据包（claim → 来源 → 标题/DOI/年份/页码/段落路径/证据等级/许可等级）。
- 5 条 claim 挂了来源，`C-DIAGNOSIS` 无来源且 `statement` 为空（永不说）。

用法：

```bash
python -m kb.ledger seed     # 写台账 + 校验 quote 是原文子串
python -m kb.ledger check    # 门禁（CI 里跑，非 0 退出即阻断发布）
python -m kb.ledger export   # 导出 evidence.json
python -m kb.selftest_gate   # 门禁自测（防止 check 变哑巴）
```

---

## 6. 还欠的

1. `C-SART-INDEX` / `C-PRACTICE-EFFECT` 需要 OA 直接来源才能升回 supported（现在只能内部用）。
2. 常量里 `MDC95=4.4` 与 `LAMBDA` 的尺度冲突没解决（算法组要给 A 方案重算 1.39），台账已如实记录冲突备注，但**没有字段把「冲突」本身标出来**——现在靠 note 文本，人读得懂、机器读不懂。
3. `claims` 有 `reviewer` / `reviewed_at` 字段但没启用：目前所有 claim 都是「我写的、没人复核」，与 spec 要求的 `draft→reviewed→approved` 状态机还差两级。


## 8. 来源是不是真在说这句话（NLI 复核）

```bash
python -m kb.check_claims_nli      # 表格；direct 不通过退出码 1
python -m kb.check_claims_nli --json
```

4 条 direct 全部 SUPPORTS；2 条 partial 判 NEUTRAL（partial 本就是「只支持一部分」）。
过程中两条陈述被改写（`C-NEAR-TRANSFER` 拆成原子句、`C-MDC` 从「规范性规则」改回原文支持的「方法陈述」），
详见 [`06-NLI.md`](06-NLI.md)。

## 9. 门禁加固：strength 不许比来源硬（2026-12-07，体检后）

三条新规则（`kb/ledger.py` 的 `errors()`）：

| 规则 | 拦什么 | 自测用例 |
|---|---|---|
| A. `strength` ≤ 来源等级 | 来源只是 C 级却标 A | 「strength 高于来源等级会被拦」 |
| B. 二手不能单独撑 A/B | direct 来源全是 `is_secondhand=1` | 「二手来源单独支撑 B 级会被拦」 |
| C. A 级需 ≥2 篇独立来源或 1 篇 A 级 | 同一 doc 多条来源按 1 篇算 | 「A 级但独立来源仅 1 篇会被拦」 |

实现上的坑（值得记）：
- `doc.evidence_level` 是 **INTEGER 1–4**，`claims.strength` 是 **字母 A–D**。
  必须先归一（`_LVL` / `_LETTER` / `str().strip()`）再比，否则 `"A"` 与 `1` 永远「相等不了」，
  规则会要么全放行、要么全报错——我第一版就是全报错，被门禁自己抓出来。
- 独立来源数按 `doc_uid` 去重：同一篇的摘要块 + 正文块只算 1 篇。

### 降级结果（把虚的 A 换成实的 C）

| claim | 原 | 现 | 依据 |
|---|---|---|---|
| `C-NEAR-TRANSFER` | A | **C** | 唯一来源是二手转述（Schwaighofer 2015 原文不在库） |
| `C-MDC` | A | **C** | 来源是横断面论文的方法学一句话 |
| `C-NBACK-FAR` | A | **C** | 唯一 direct 来源是 Introduction 二手转述，且该文自身结论为 null |
| `C-FAR-TRANSFER` | A | A | 作者自己的限定性结论（"limited evidence of far transfer"） |

**现在对外只有 1 条 A 级。** 恢复 A 级只有一条路：把 A 级原文抓进库并跑 NLI，
不能改 `strength` 字段（改了就过不了门禁）。

## 10. 待决策：误差尺子（不归知识库拍板）

- `SE_SINGLE=1.6` 标 `derived`，但 `formula_ref` 里还留着「? 待定」；
  按 T 分 SD=10 反推 ICC=0.974，与文献常见 0.7–0.9（→SEM 3.2–5.5）不符。
- `MDC95=4.4` 与 `PRD-v2.0` §118 的「按 se_d≈0.5 推」自相矛盾（按 se=0.5 应为 1.39）。
- 结果页同时出现 ±0.9 / ±2.9 / ±4.4；首页「比平时低 4 分」在自家 MDC95=4.4 下仍属误差内。

需要算法组 + 产品组共同决定「用哪个尺度」（T 分 / d′ / 个体内 z），
并连带改 PRD、台账常量与前端展示。详见 `docs/kb/11-AUDIT-FIXES.md` §5。

## 10. 文案承诺检查（`kb/claim_check.py`）

```bash
python -m kb.claim_check --text "练两周，你会变聪明"
python -m kb.claim_check --file copy.txt --strict   # CI 用，有 BLOCKED 退 1
python -m kb.claim_check --file copy.txt --json
```

三种判定：

| 判定 | 含义 | 处理 |
|---|---|---|
| `BLOCKED` | 命中 `forbidden`，或该话题的 claim 是 `assumed`/`unsupported` | 不许上线，按建议改写 |
| `OK` | 话题有 `supported` claim 且在 scope 内 | 可上线，但页面上要能点到依据 |
| `UNSOURCED` | 没命中任何 claim | 要么是纯 UI 标签（可忽略），要么是"披着文案外衣的证据断言"（必须补 claim 或删因果） |

**为什么要第二套变形表**：台账写的是 `能变聪明`，文案会写 `你会变聪明`——字面不匹配、意思一样。
`claim_check.SEMANTIC` 只补变形写法，不新增语义，最终仍以 `claims.forbidden` 为准。

**首轮实测（2026-12-09）**：`v13/demo/app.html` 的全部可见文案 → **BLOCKED 0 / OK 2 / UNSOURCED 32 / LABEL 3**（改完 `C-RECOVERY` 与那句 4 分后复测）。
没有越界话，但有两句是证据断言而非标签：
- 「在你自己的记录里，这一项总是先掉」（睡眠 → 认知的因果）
- 「比平时低 4 分，单天波动不算掉线」（与 `C-MDC` 的 4.4 口径不严丝合缝）

**当时更严重的发现**：台账里没有一条关于恢复/睡眠，而产品内核恰恰是「恢复」。
已补 `C-RECOVERY`（`assumed`，见上），并把「总是先掉」改成不陈述因果。
