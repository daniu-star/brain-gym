# 06 · NLI：让「出处」真的说那句话

> 这一层解决的不是「能不能检索到」，而是「检索到的那句，是不是在说这件事」。

## 1. 为什么加这一层

台账（`kb/db/kb_meta.sqlite3` 的 `claims` + `claim_sources`）里每条 public 声明都要有来源。
之前这件事只靠人工读一遍。人工会累、会想「差不多就是说这个」——而产品前端有一个
「看依据」按钮，用户点开看到的就是这段原文。**如果来源其实没这么说，这个按钮就是假的。**

NLI（自然语言推理）能回答一个检索答不了的问题：
> 给定原文 P（premise）和一句话 H（hypothesis），H 是被 P 蕴含、被 P 否定、还是无关？

## 2. 模型与获取

| 项 | 值 |
|---|---|
| 模型 | `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` |
| 为什么选它 | 多语言 + XNLI 训练；我们的场景是**中文问题 / 中文声明 + 英文原文** |
| 体积 | `model.safetensors` 557,652,046 字节（约 558MB），全套 6 个文件 |
| 落地 | `kb/models/mdeberta-xnli/` |
| 加载 | 首次约 12–17s，之后单对 <1s（8 线程 CPU） |

**下载踩坑**：`huggingface_hub.snapshot_download` 经 `HF_ENDPOINT=hf-mirror` 会报
`LocalEntryNotFoundError`（它去校验仓库元数据，镜像的 API 响应不兼容）；但**逐文件 curl 完全通**：

```bash
B=https://hf-mirror.com/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli/resolve/main
for f in config.json tokenizer_config.json special_tokens_map.json spm.model tokenizer.json model.safetensors; do
  curl -sSL --retry 3 -m 600 -o "$f" "$B/$f"
done
```
`hf-mirror` 会 308 跳到 `huggingface.co` 再跳到 xet CDN，实测 8 MB/s。

## 3. 接口（`kb/nli.py`）

```python
nli.available()                       # 模型齐不齐
nli.classify(premise, hypothesis)     # {"entailment": .93, "neutral": .06, "contradiction": .01}
nli.classify_many([(p, h), ...])      # 批量，一次前向
nli.relation(quote, claim, thr=.60)   # "entailed" | "contradicted" | "neutral" | "unknown"
```

## 4. 标定：四组已知答案

| 前提 | 假设 | 结果 | 说明 |
|---|---|---|---|
| No significant effect of n-back training on fluid intelligence was found. | n-back training improves fluid intelligence | **contradiction 0.9326** | 能抓直接否定 |
| Switch cost reflects poorer performance for switch trials… | Task switching is effortful. | neutral 0.939 | 不硬凑蕴含（对的） |
| Dual n-back training improved performance on untrained WM tasks. | 双任务训练能迁移到未训练的任务上 | **entailment 0.9897** | 跨语言可用 |
| SART commission errors are influenced by the proportion of Go stimuli. | SART commission errors are a stable individual difference measure. | **contradiction 0.7666** | 独立复现了台账把 `C-SART-INDEX` 降级为 assumed 的判断 |

## 5. 接进台账：`python -m kb.check_claims_nli`

```bash
python -m kb.check_claims_nli          # 表格，direct 不通过则退出码 1
python -m kb.check_claims_nli --json   # 机器可读，可挂 CI
```

当前结果（阈值 0.60）：

```
claim                  rel      entail contra  verdict    quote
C-FAR-TRANSFER         direct     0.97   0.00  SUPPORTS   ok
C-MDC                  direct     1.00   0.00  SUPPORTS   ok
C-NBACK-FAR            direct     0.98   0.00  SUPPORTS   ok
C-NEAR-TRANSFER        direct     1.00   0.00  SUPPORTS   ok
C-SART-INDEX           partial    0.05   0.01  NEUTRAL    ok
C-SART-INDEX           partial    0.01   0.01  NEUTRAL    ok
direct 4 条，失败 0 条
```

### 这一步逼出来的三个真问题

**① 陈述写成了复合句 → NLI 必然判中立。**
`C-NEAR-TRANSFER` 原文是「成绩可以随练习提升；近迁移在多数研究中可见，但仍不一致」。
一句里塞了「结论 + 但仍有争议」两个断言，整句判 **NEUTRAL 0.975**；
拆成原子句后判 **ENTAILMENT 0.998**。
→ `check_claims_nli.py` 现在先按 `。；;` 拆原子句，**任一句被支持即算 SUPPORTS**。
→ 顺手把两条陈述改成可判定的原子句（`C-NEAR-TRANSFER`、`C-MDC`）。

**② 前提用了整段 chunk，而不是被引用的那句。**
整段里往往还写着别的主张（甚至相反结论），会把 NLI 稀释成 neutral：
同一对文本，用 quote 作前提判 **1.00**，用整段 chunk 判 **0.02**。
→ 前提一律用 `claim_sources.quote`；`chunk.text` 只用来校验「quote 是原文子串」。

**③ `C-MDC` 原本不是「蕴含」，是「推论」。**
原文说「可以用 SEM/MDC 区分真实变化与随机误差」（方法陈述），
台账写的是「分数变化需要超过 MDC 才算真实变化」（规范性规则）。
NLI 对后者判 **CONTRADICTION 0.959**——因为它确实不是原文说的。
→ 陈述改回原文能支持的版本；「必须超过 MDC 才算数」这条**产品规则**归到常量 `MDC95`
的「推导」性质里，靠公式说话，不再伪装成文献直证。

## 6. 接进回答：跨来源矛盾（能力有限，已如实标注）

`kb/answer.py` 的 `_nli_conflict()`：抽出的句子两两配对（最多 4 句＝6 对），
前提设为「另一句」、假设设为「这一句」，`contradiction ≥ 0.75 且 entailment < 0.5` 才判冲突；
结果写进 `checks.nli_conflict`，`conflict_flag` 与旧的负向词启发式取并集。

**实测边界（重要，别高估它）**：
- 能抓：`No evidence of far transfer` vs `Far transfer was demonstrated` → 0.93。
- **抓不住**：`have demonstrated far transfer of dual n-back…` vs
  `transfer of n-back training is more task-specific than previously suggested`
  → NEUTRAL **0.9893**。后者不是前者的否定句，而是换了一个轴（特异性）。
- 也就是说：**NLI 判逻辑否定很准，判「两类研究口径不同」不行。**
  真正的跨研究分歧检测需要「同一命题的立场抽取」，不是 NLI 能顺手做的。

结论：这个钩子保留（成本只在多文献多句时发生），但**不作为主要防线**；
主要的「别乱说」仍靠台账（哪句话有出处）+ 负向词 + 拒答规则。

## 7. 成本

| 场景 | 耗时 |
|---|---|
| 首次加载 | 12–17s（单例持有） |
| 单对判定（热态） | <1s |
| 台账全量 6 条 | 约 20s（含加载） |
| answer 里最多 6 对 | +0.6–1.2s（仅在多文献多句时触发） |

## 8. 还没做

1. **逐句支撑**：现在只校验台账里那 6 条来源，回答里每条 claim 还没逐条过 NLI。
   做了会让 3–4s 的回答再慢 1–2s，需要先决定是不是只在「看依据」展开时异步跑。
2. **阈值校准**：0.60/0.75 是凭 6 个样本定的，样本太少。
3. **把 `check_claims_nli` 挂进发布门禁**：现在能跑，还没接进 `pnpm` 脚本或 CI。
