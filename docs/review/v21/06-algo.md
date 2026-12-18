# 回神 Resnap · v21 算法/统计复核（06-algo）

- 复核范围：`packages/core/scoring.py`、`packages/core/constants.py`、`apps/api/app/services.py`、`apps/api/app/routers/*.py`、`apps/api/app/main.py`、`apps/web/src/core/scoring.js`、`apps/web/src/core/constants.js`、`apps/web/src/core/chart.js`、`apps/web/src/views/{today,trend}.js`、`apps/web/src/runtime/nback.js`、`apps/web/src/fx/index.js`、`packages/core/abtest.py`
- 复核方式：**只读代码 + 只跑探针，不改任何代码**。所有结论都能用文末「复算方法」的算式或接口调用重跑。
- 优先级口径：**P0 = 直接让用户看到的分数/结论不可信或不可用**；P1 = 统计口径自相矛盾、承诺与实际不符；P2 = 文案/一致性/可维护性。

## 结论摘要

| 级别 | 条数 | 一句话 |
|---|---|---|
| P0 | 9 | 余额其实是「n-back 单任务的 d′ 线性变换」（另外两个任务走同一段代码给出荒谬分数）；0/100 边界不可分辨；状态词规则与 PRD 是两套、词表 4 个不是 5 个；五维有 2 维永远「未测」；MDC 4.4 小于自身噪声且无信度数据；周报/月报在第 2 天起必崩；分数可被客户端伪造；端上每 8 条丢 1 条作答；训练会话确实写分 |
| P1 | 24 | 权重表不存在、52 不是中点；阈值无依据且分段 25/10/10/56；wm/ac 同源不独立、ac 奖励「不按」、spd 量纲绑死 n-back；MDC 与整数分不自洽、「一档」无定义；`days` 不是日期窗口、UTC/本地日错位、today 不看日期、同日只留第一次；压平不存在于折线、<3 点不连线；序贯边界不在产品路径；A/B 跳臂不可追查、无事件表；前后端舍入不一致；结算冻结/维度现算 |
| P2 | 7 | 五维全未测不编造默认值（✓，记录）；空 block 的 ac=100 退化值；x 轴等距；前端第三份 MDC 硬编码；「稳」已核不存在；`is_valid_day` 死代码 + 180s/4 分钟/5.76 分钟三个口径打架 |

> 计数口径：正文共 **40 条**（P0 9 / P1 24 / P2 7），按「一、余额公式 → 十一、统计误用」十一节顺序编号。

> 一句话总判断：**当前这套分不是「测量」，是「一次 n-back 的 d′ 换了个 0–100 的衣服」；它既不满足 PRD 的加权合成，也没有经过信度验证，却已经配上了一个小于自身噪声的「变化门槛」。**

---

## 一、余额公式：它到底是怎么从「三任务」来的

### 1. 【P0】余额不是三任务的加权合成，只是 n-back 单个 d′ 的线性变换
**现象**：`index = 52 + 10.7·d′`，其中 d′ 只来自 n-back 的 hits/miss/FA/CR。flanker 与 switch 走同一个 `settle()`，但它们的「正确答案」被塞进 `is_target` 字段，于是同一段信号检测公式把「答对率」当成了「辨别力」。

**证据**
- `packages/core/scoring.py:71`：`return int(round(_clamp(C.DP_CENTER + C.DP_SCALE * dp)))`；`packages/core/constants.py:22`：`DP_CENTER, DP_SCALE = 52.0, 10.7`。
- `apps/api/app/services.py:117` `settle_session()` 不区分 mod，统一调用 `S.settle()`（`scoring.py:203-217`，公式只用 `st.hits/targets/false_alarms/non_targets`）。
- `apps/web/src/runtime/flanker.js:57,64` 与 `apps/web/src/runtime/switch.js` 的提交行：`is_target: responded ? correct === true : false` —— `is_target` 在这里的实际语义是「这题答对了」，不是「刺激是靶」。
- **实测**（纯函数 + TestClient，见文末复算）：flanker 24 题**全对** → index **74**（dp 2.054，状态词「偏涩」，spd 50）；flanker 24 题**全错** → index **30**（状态词「糊」，wm=0/ac=0/spd 未测）。switch 128 题全对 → index **80**（「透」），全错 → **24**。
- 对照：n-back 144 试次全对 → **100**。即「完美完成」在三任务分别是 **100 / 74 / 80**，三套量纲从未归一。

**建议修法**：先给每个任务定义**各自可比的可观测量**（n-back→d′，flanker→正确率+RT 合并的 z，switch→换挡代价），再统一映射到同一 0–100 标尺；在完成前不要让非 n-back 会话进 `settle()`。最低成本修法：`settle_session()` 里按 `sess.mod` 分派结算函数，并补三条「同能力不同任务得分应相同」的回归测试。

### 2. 【P0】0 与 100 的边界是 clamp 出来的，且「100 不可达 / 0 不可分辨」
**现象**：`100` 要求 `d′ ≥ (100-52)/10.7 = 4.486`，`0` 要求 `d′ ≤ -4.860`；而 log-linear 校正把 d′ 的上限压在 4.91 附近，等于 100 只在「几乎零错误」时出现；反过来 0 以下全部拉平，用户无法区分「差」和「极差」。

**证据**
- `packages/core/scoring.py:17-24`（`_clamp`）、`:70-71`（`index_from_dp`）、`:33-40`（log-linear 校正 `(hits+0.5)/(targets+1)`）。
- 实测极端输入：144 试次全对 → dp **4.9128** → index **100**；0h/87FA → dp **-4.9128** → index **0**；空 block（0 试次） → dp **0.0** → index **52**（且 quality=A、wm=0、ac=100，见第 12 条）。
- 同一「全对」，在 48 试次（训练/1 段）得 **96**、在 144 试次（测量/3 段）得 **100** —— 差 4 分，正好等于 MDC。

**建议修法**：边界加「压边」表达（显示 `≥100` / `≤0`），或改成**人群分位分**（百分位）而不是线性 d′；同时要求「同一能力、不同试次数」给出同一分数（用 SE 加权或统一试次数）。

### 3. 【P1】权重表在代码里根本不存在，PRD 的合成公式未实现
**现象**：PRD 规定 `BS = 100 + 10·Σ w_d·λ_d·z_d` 且 `λ=τ²/(τ²+se²)`；代码里没有任何 `WEIGHTS` / `LAMBDA` / `τ²` 常数，也没有任何按维加权的地方。余额只有一个来源：n-back d′。

**证据**
- `grep -n "WEIGHTS\|LAMBDA\|shrink\|tau" packages/core/*.py` → 只有 `constants.py:164` 的 `ring_tau_ms`（UI 参数，与统计无关）。
- `docs/PRD-v2.0.md:117` 合成公式、`:166` `WEIGHTS = {wm:.25, att:.25, speed:.20, flex:.15, epi:.15}`；`docs/PRD-健脑房.md:411-420` 同。
- 于是「权重从哪来、有没有依据」的答案是：**没有权重，也没有依据；依据只存在于文档里**。

**建议修法**：二选一。① 实现 PRD 的加权合成（权重必须有预注册/标定来源，并在 `constants.py` 里带注释和版本号）；② 把 PRD 改成实际算法，并在 UI/文案里不再暗示「五维综合成余额」。

### 4. 【P1】52 不是中点，`d′=0` 被判成「糊」
**现象**：完全无辨别力（d′=0，瞎蒙水平）得到 **52 分**，而 52 < 56，直接落在「糊」；也就是说「最差的中性表现」被显示为次低档，同时 52 又在数字上高于 50，读起来像「中等偏上」。

**证据**：`packages/core/constants.py:22`（中心 52）、`scoring.py:71`；实测 `index_from_dp(0)` = 52、状态词 = 糊。

**建议修法**：中心定 50，或把 `index` 定义成 z 分位（`50+10·z`）并让 `d′=0 → 50`；同时把状态词阈值改成按分位定（见第 6 条）。

---

## 二、状态词

### 5. 【P0】状态词的判定规则与 PRD 完全不是一回事，词表还是 4 个不是 5 个
**现象**：代码里状态词**只**由 index 阈值决定；PRD 里状态词由「睡眠时长 / 训练正确率 / RT-CV / 连降天数」决定（五档、按优先级命中即止）。两套规则没有交集，且词表不同：代码 `透/偏涩/发闷/糊`，PRD `清/平/偏涩/涩/糊`。

**证据**
- 代码：`packages/core/constants.py:39-44` `STATUS_RULES = [(76,"透"),(66,"偏涩"),(56,"发闷"),(0,"糊")]`；`packages/core/scoring.py:173-177` 从高到低取第一个 `index >= lo`。
- 文档：`docs/PRD-v2.0.md:120`「清 / 平 / 偏涩 / 涩 / 糊（五档）」；`:123-129` 判定表第一列就是「睡眠 <6h 且连续 2 天」「睡眠 6–6.5h」等。
- 反证：`apps/api/app/models.py` 的 `Covariate` 注释写明「绝不进入分数计算」，而 PRD 的状态词恰恰要读睡眠 —— 两处互斥。

**建议修法**：先定一套（推荐：分数只出「量」，状态词单独由行为协变量出），并在 `constants.py` 里放**唯一**阈值/规则表，前后端都只读它；PRD 的 3.2 表要么删、要么实现。

### 6. 【P1】76/66/56 没有依据，四段宽度 25 / 10 / 10 / 56（极度不均）
**现象**：0–100 共 101 个整数点，四段分别是 **透 25 点（24.8%）**、**偏涩 10 点（9.9%）**、**发闷 10 点（9.9%）**、**糊 56 点（55.4%）**。糊这一段比另外三段加起来还宽 2 倍多，且完全平段 —— 一半以上的分数带只说同一句话。

**证据**
- 阈值来源：`constants.py:39-44`，代码/文档里都找不到推导（PRD 3.2 给的是睡眠规则，不是分数阈值）。
- 折算成 d′ 段宽：透 `d′≥2.243`（宽 2.243）、偏涩 1.308–2.150（宽 0.841）、发闷 0.374–1.215（宽 0.841）、糊 `≤0.280`（宽 5.140）。
- 若把 index 粗略当 `N(52,10.7)`：透 1.2%、偏涩 8.3%、发闷 25.9%、糊 64.6% —— **约 2/3 用户长期看到同一个词**。

**建议修法**：按真实分布等频切档（如 P90/P70/P40/P15），或把「糊」拆成两档；阈值必须写推导（样本量、临床/人群参照），不能拍数字。

### 7. 【P1】76.0 的边界没有 off-by-one，但存在第二套阈值（迟早漂）
**现象**：`76.0` 落在「透」，`75` 落在「偏涩」，边界干净。但五维评价词用的是**另行硬编码**的 76/66（没有 56 档，也没有复用 `STATUS_RULES`），一旦改一档就会两边不一致。

**证据**：`scoring.py:173-177`（`index >= lo` 从高到低）；`scoring.py:180-187` `dim_word` 里写着 `if score >= 76: 好 / >= 66: 中 / else 偏弱`；实测 75→偏涩、76→透、76→好、65→偏弱。

**建议修法**：`dim_word` 复用同一份阈值常量（或抽出 `THRESHOLDS = {"good":76,"mid":66}`），并加边界测试。

---

## 三、五维

### 8. 【P0】五维里有 2 维永远「未测」：flex 与 mem 没有任何可达的数据路径
**现象**：每次结算 `flex` 与 `mem` 恒为 `null`，页面两行永远显示「— / 未测」。所谓「五维明细」实际只有 3 维（wm/ac/spd），其中 spd 还经常缺失。

**证据**
- `packages/core/constants.py:77` `FLEX_SCORING = False`；`scoring.py:82-86` `flex_dim()` 在 `FLEX_SCORING=False` 时直接 `return None`；`scoring.py:213-214` `"flex": flex_dim(switch_cost_ms)`、`"mem": None`（mem 写死 None，全仓库无第二处计算）。
- `constants.py:35` `DIMS_UNMEASURED = ("flex","mem")` —— 定义了但 `grep` 全仓库**零引用**。
- 实测五次结算（n-back 测/练、flanker、switch）：`dims` 里 flex/mem 全部为 null/未测。

**建议修法**：要么接上换挡代价（`switch_cost_ms` 目前从未传入 `settle()`，见 `services.py:128`）与情景记忆题，要么在 UI 明说「3/5 已标定」，不要把未标定的两维当成品展示。

### 9. 【P1】五维不独立：wm 与 ac 由同一批 hits/FA 决定，而余额（d′）也是这两者的函数
**现象**：`wm = 总正确率`、`ac = 100 − 虚报率`。两者都来自同一组 `hits / false_alarms`；余额 `d′` 同样是这两者的函数。所以「余额 + 五维」不是「一个总 + 五个分」，而是同一份数据的两种读法。

**证据**：`scoring.py:206`（`d_prime(st.hits, st.targets, st.false_alarms, st.non_targets)`）与 `scoring.py:210-211`（`wm = acc*100`、`ac = 100 - fa_rate*100`）。实测：160 试次全错时 `wm=0, ac=0`（一起掉）；正确率上升但虚报更多时，wm 与 ac 反向。

**建议修法**：ac 改成对 d′ 有独立贡献的量（例如「靶命中率 − 虚报率」的联合敏感度），或把 wm 改成「非靶正确拒绝率」，让两维正交；至少在文案上承认它们同源。

### 10. 【P1】ac 奖励「不按」：从不按的人是 ac=100「好」
**现象**：完全不按的用户漏掉全部 57 个靶，却拿到 `ac=100（好）`，因为虚报率是 0。这让「注意控制」这一维对最差的行为给出最高分。

**证据**：实测（57 靶 / 87 非靶、全部 `response=False`）→ `index 54`、`status=糊`、`dims={wm:60, ac:100, spd:None}`；同一屏上「注意控制 100 / 好」与「余额 54 / 糊」自相矛盾。
代码：`scoring.py:211` `"ac": int(round(_clamp(100.0 - st.fa_rate * 100)))`。

**建议修法**：ac 用 d′ 或 `(hits - falseAlarms)/targets`；至少让「零命中」的会话不允许 ac 进入高分档（例如无 hits 时 ac 直接未测）。

### 11. 【P1】spd 量纲绑死在 n-back，且只统计命中试次
**现象**：`spd = 100 − (medianRT − 250)/9`。这组常数是按 n-back 的 500ms 刺激 + 1900ms ISI 设计的，但 flanker（RT≈700）也走同一条；而且 `rts` 只 push 命中试次的 RT，全部漏答时 `spd=None`（显示「未测」而不是「慢/无法测」）。

**证据**
- `constants.py:23` `RT_FLOOR_MS, RT_SLOPE = 250.0, 9.0`；`scoring.py:77-78`、`:212` `speed_dim(st.med_rt) if st.rts else None`。
- 实测：n-back rt=420 → spd **81**；rt=500 → **72**；flanker rt=700 → **50**；rt=800 → **39**；任何 `rt ≥ 1150` → **0**（等于「1 秒以上一律算最慢」）。全错/全不按 → `spd=None`。
- `scoring.js` 侧同样用这批常数（`:46`）。

**建议修法**：每个任务一套 RT 常数（或先把 RT 换成任务内 z 分）；把「无命中」与「无 RT」分开表达（例如「未作答」vs「太慢」），并给 `rt≥1150` 的封顶一个说明。

### 12. 【P2】五维全部未测时，页面不会编造默认值——这点是对的
**现象**：无数据时 `66:36` 显示「—」、状态词「—」、五维分数「—」+评价「未测」；接口失败也不回落到设计稿示例值。

**证据**：`apps/web/src/views/today.js:41-42`（`index == null ? '—'`、`status ?? '—'`）、`:53-59`（`value == null → '—'/'未测'`）；`apps/web/src/api.js` 的 `today()` catch 返回 `{index:null,status:null,dims:null,demo:false,offline:true}`；`layout.js` 里的 61/54/58 只在 `?refstate=1` 视觉回归时使用。

**建议修法**：保持。只建议加一句「3/5 维度未标定」的解释文案，避免「未测」被读成「你这次没测到」。

### 13. 【P2】空 block 的 `ac=100` 是退化值（当前被 `no_trials` 挡住，但一有 1 条试次就能出现）
**现象**：`block_stats([])` 的 `non_targets=0` → `fa_rate=0` → `ac=100`；`d′=0 → 52`。拼接出来是「余额 52、工作记忆 0、注意控制 100、质量 A」。

**证据**：实测 `S.settle(S.block_stats([]))` → `index=52, dp=0.0, status=糊, dims={wm:0, ac:100, spd:None}, quality=A`；`services.py:117-125` 只挡「0 条试次」，挡不住 1 条。

**建议修法**：`ac` 在 `non_targets==0` 时返回 `None`（未测），并让 `quality` 在试次数远低于 expected 时至少是 C（现在靠 valid_ratio，见第 28 条）。

---

## 四、MDC 的自洽性

### 14. 【P0】MDC=4.4 是个未经验证的数字，而且和本案自己的测量误差对不上
**现象**：4.4 反推「单次测量 SE = 4.4/(1.96·√2) = **1.587 分**」。但 144 试次 n-back 的 d′ 单次 SE 换算成分数后是 **2.4–3.6 分**；用蒙特卡洛模拟「同一能力重复测两次」，`|Δ| > 4.4` 的概率是 **18%–35%**。也就是说，**每 3–5 次「变化」里就有 1 次是纯噪声**。

**证据**
- `constants.py:19` `MDC = 4.4`；仓库内**没有任何** `test-retest / 重测 / ICC / 信度` 字样（`grep -rni "test-retest|重测|retest|ICC|信度"` → 0 命中）。
- PRD 自己的推导也自相矛盾：`docs/PRD-v2.0.md:118` 写「按 se_d≈0.5、τ²=0.6 推」→ 0.5 个 d′ = **5.35 分**，`MDC = 1.96·√2·5.35 ≈ 14.8`，不是 4.4；而 `:164` 又写 `SE_SINGLE ≈ 1.6`，只有用 1.6 才能得到 4.43 ≈ 4.4。
- 蒙特卡洛（144 试次、57 靶/87 非靶、每点 4000 次重抽样）：h=.65/f=.30 → SD=2.39、P(|Δ|>4.4)=**17.7%**；h=.75/f=.20 → SD=2.52、**22.0%**；h=.85/f=.10 → SD=2.96、**28.8%**；h=.92/f=.05 → SD=3.48、**34.8%**；95% 分位分别是 7/7/8/10 分。

**建议修法**：① 先做正式 test-retest（n≥30、间隔 1 天，同一时段、同一设备）算出 SE；② 或者用试次数的解析 SE 把 MDC 写成「随试次数/能力水平变化」的量（144 试次下至少 6.5–8，48 试次下 12+）；③ 在拿到数据前，文案改「暂未超过测量误差」的阈值宁可保守。**禁止**继续用一个没有出处的小数点。

### 15. 【P1】MDC 与整数分不自洽：门槛其实是 5 分，文案写 4.4
**现象**：`index` 永远是整数，`|Δ| ≤ 4.4` 判平 ⇒ 实际可发生的「变化」只有 `|Δ| ≥ 5`。4.4 在数学上等价于 5，但三处文案都在说 4.4。

**证据**：`scoring.py:71`（`int(round(...))`）、`scoring.py:228`（`if abs(delta) <= C.MDC: return flat`）；`layout.js:1694/2214` 等示例文案「不到门槛 4.4」；`apps/api/app/routers/me.py` 报告里 `note("差值小于 4.4 一律按「还没变化」处理")`。

**建议修法**：要么 index 保留 1 位小数（与 MDC 同粒度），要么把 MDC 定为 5 并统一改文案。

### 16. 【P1】「一档」没有定义，且与状态词档宽冲突
**现象**：趋势页只要 `|Δ| ≥ 4.4` 就写「一档」，但状态词的档宽是 10 分（56/66/76）。`+6.4` 分在绝大多数情况下**不会**跨档，文案「+6.4 抬了一档」是假的。

**证据**：`apps/web/src/views/trend.js:82` `if (delta != null && Math.abs(delta) >= MDC) out['66:84'] = '一档';`；`constants.py:39-44`（档宽 10）；`layout.js:2214` 示例「你今天的余额是 57，比昨天高 1 分」。

**建议修法**：定义清楚「一档 = 多少分」（若要等于状态词一档就写 10），否则改名「一小步」；或改成「状态词从 X 变成 Y」的叙述。

---

## 五、趋势取点、时区、窗口

### 17. 【P0】`/me/reports/week`、`/me/reports/month` 在有效天数 ≥2 时必 500
**现象**：周报/月报只要用户有 2 天以上有效测量就返回 500；只有 0/1 天时因为提前 `if len(valid) >= 2` 挡住才 200，所以联调容易漏掉。

**证据**：`apps/api/app/routers/me.py:264` `ts = C.trend_state([s.index for s in valid[:-1]], cur)`，而 `me.py:17` 是 `import core.constants as C`（`trend_state` 在 `core.scoring` 里）。实测 3 个有效日 → week **500**、month **500**，异常为 `AttributeError: module 'core.constants' has no attribute 'trend_state'`；1 天时 200。

**建议修法**：改为 `from core.scoring import trend_state`（或 `C.trend_state` → `S.trend_state`），并加一条「≥2 个有效日」的报告接口测试。

### 18. 【P1】`/me/trend` 的 `range` 参数被忽略，前端 30 天视图实际只有 7 天
**证据**：`apps/web/src/api.js:120` `trend: (range = 7) => request('GET', '/me/trend?range=${range}...')`；服务端 `apps/api/app/main.py:207` 认的是 `days: int = Query(default=7, ge=1, le=30)`，未知的 `range` 被 FastAPI 忽略。实测：`?range=30` → `n=7, range=7`；`?days=30` → `n=11`。

**建议修法**：统一参数名（推荐前端改发 `days`），或服务端同时接受 `range` 作为别名。

### 19. 【P1】`days` 不是日期窗口，而是「多少个测量日」——30 天视图会包含 200 天前的点
**现象**：`days` 只用来 `limit(max(4, days*6))` 和 `[-days:]`，从不按日期过滤。用户断更很久后，「最近 30 天」里会出现半年前的点；`/me/today` 的 `week` 同样会把 400 天前的点算进「本周」。

**证据**：`apps/api/app/services.py:192-203`（先 `limit`、再剔 C、再按天去重、再 `[-days:]`）；实测 `days=30` 首点日期 **2026-05-28**（200 天前）；`/me/today` 在只有一条 400 天前测量时返回 `index=20, week=[20], lastSessionAt=2025-11-08`。

**建议修法**：先按 `created_at >= 本地 now − days` 过滤，再做去重/截取；today 的 `week` 也走同一窗口。

### 20. 【P1】trend 的 `date` 用 UTC 格式化，去重却用本地日 → 凌晨测量会被标到前一天
**现象**：本地 00:00–08:00 的测量，`date` 字段显示为**前一天**；如果同一天还有一次白天测量，那次会被 `day_first()` 丢掉，于是图上出现「某天两个点 / 中间缺一天」。

**证据**：`apps/api/app/main.py:212` `TrendPoint(date=s.created_at.strftime("%Y-%m-%d"), ...)`（naive UTC）；去重侧 `services.py:176` `_local_day(r.created_at, tz)` 按本地日。实测：在 Asia/Shanghai 本地 2026-12-13 00:10 插一条 → 趋势返回 `{"date":"2026-12-12","index":55}`，而本地 12-13 10:10 的记录被去重丢弃。

**建议修法**：`date` 字段也用 `_local_day()` 输出本地日期字符串（或直接返回 ISO 带时区）。

### 21. 【P1】「只取当天第一次」三处同源是对的，但「今天」不看日期：一年前的测量会当「今天」显示
**现象**：`/me/today`、`/me/trend`、`/me/reports` 都走 `day_first()`，同一天两次测量的口径一致 ✓。但 `/me/today` 只是取「最近一个有数据的日子」的第一张，并不校验是不是今天；用户断更一年后，首屏仍会显示「今天 20」。

**证据**：`services.py:172-180`（`day_first`）、`:183-203`（`recent_points`）；`main.py` 的 `/me/today` 直接 `last = snaps[-1]`；`today.js` 从不读 `lastSessionAt`（grep 无命中）。实测：唯一测量在 400 天前 → `/me/today` 返回 `index=20, lastSessionAt="2025-11-08T16:14:33.609850"`，`plan.label` 仍是「再测一次」。

**建议修法**：today 增加陈旧判断：`lastSessionAt` 不是今天时，文案改成「上次 · 日期」并给出「今天还没测」的状态；必要时允许当天覆盖重测（见第 22 条）。

### 22. 【P1】当天两次测量只留第一次，晚测的好成绩永远看不到
**现象**：同一天 09:10 测 70、21:10 测 90，`/me/today` 仍返回 **70**，90 被静默丢弃；`/me/trend` 也只留 70。

**证据**：`services.py:172-180` `day_first()`（保留每天第一张）；实测 probe6：`week=[60,65,70]`、`index=70`（90 不存在于任何接口）。

**建议修法**：如果保留「取第一次」以反对重测噪声，至少要：① 在结果页显示「今天已记录，以下不计入趋势」；② 给用户「用这次覆盖」的显式选择（记 `is_primary` 标记），否则「我测好了却看不见」是必然的投诉。

---

## 六、压平规则与折线

### 23. 【P1】「差值 <4.4 压成平」只存在于 verdict，折线上根本没有压平
**现象**：图例写着「差值 <4.4 画平」，但 `pathOf()` 直接把原始 `yOf(v)` 逐点连线；同时该图例节点（`66:80`）被前端**永久隐藏**。

**证据**：`apps/web/src/core/chart.js:47` `pathOf()`、`:122` 直接 `yOf(v)`，全文件无压平逻辑；`apps/web/src/views/trend.js:150` `hide.add('66:80')`（注释自陈「接真实折线后不再成立」）；`layout.js:66:64` 文本「差值 <4.4 画平。连续 3 次同向才算动。」

**建议修法**：二选一：① 真压平（相邻 |Δ|<MDC 合并成水平段，并在段末标注「未过门槛」）；② 删掉图例里的「画平」承诺。

### 24. 【P1】少于 3 点不连线：2 点时只有两个散点，用户会以为「没数据」
**证据**：`chart.js:122` `if (seq.length >= 3)` 才画 `pathOf`；`:147` 只在 `seq.length <= 7` 画非末点小圆。2 点时既没有线也没有趋势说明。

**建议修法**：2 点时画虚线并在图下加一句「两点之间只是差值，不是走势」（注释里已有这句，但没显示出来）。

### 25. 【P2】x 轴等距、不做时间缩放
**现象**：隔 1 天和隔 30 天在图上宽度相同，读起来像「均匀采样」，掩盖断更。

**证据**：`chart.js:42-44` `xOf(i,n) = X_LEFT + (X_RIGHT-X_LEFT) * (i/(n-1))`，`X_LEFT=120, X_RIGHT=1320`。

**建议修法**：按日期映射 x 轴（或至少在图注里写「每个点是一次测量，不是一天」——但按第 21 条，去重后每点确实是「一天」）。

---

## 七、序贯检验

### 26. 【P1】4 次查看的 z 边界只活在 `/ab/analyze`，产品前端从不调用；且算法不是标准 OBF
**现象**：3.92 / 2.777 / 2.365 / 2.221 确实能算出来，但只有实验分析接口 `POST /ab/analyze` 用；Web 端不调用它（grep 无 `ab/analyze`），所以「停止规则」对用户不可见、也不影响任何结论展示。

**证据**：`packages/core/abtest.py:143` `alpha_spending(t)=2(1-Φ(z_{1-α/2}/√t))`；`:157` `sequential_boundary()` 每次用**增量 α** 反解 z。实测 `/ab/analyze`（无数据）→ `look=1, t=0.25, cum_alpha=0.00009, z_boundary=3.92`；look2 t=.5 → 2.777（与文档一致）。但 look4 的 2.221 对应双侧 p≈0.0263，不等于 α=0.05 的 1.96，「最后一次按最终 α 判」的说法不成立。

**建议修法**：若只作内部工具，在文档里写清「非产品路径」；若要用于对外结论，改用标准 OBF 累计 α，并明确最后一看的门槛。

### 27. 【P2】停不停止的判定会先看护栏再看好坏，护栏缺失时永远「样本不足」
**证据**：`abtest.py:113` `enough = all(n >= MIN_PER_ARM)`（`MIN_PER_ARM=200`）；`:82-115` analyze 在样本不足时返回「样本不足，别看结论」。而 `rows` 完全由调用方 POST 提供，仓库里没有任何 exposure/conversion 事件表。

**建议修法**：要么补事件表（见第 29 条），要么删掉界面上的「实验结论」入口，避免拿手上零散行数做判断。

---

## 八、A/B 分配

### 28. 【P1】`fx.density` 分臂是持久的 ✓，但「同一用户两边都体验」仍然可能，且跳臂不可追查
**现象**：分桶是 `sha256(anon_key|code)` 的纯函数，同一 anon_key 每次同臂 ✓。但 anon_key 是浏览器本地生成的，用户换设备/清 storage 就变成另一个人 → 同一自然人可同时落在 control 与 quiet；`/ab/assign` 在臂不一致时**直接覆盖** `row.arm`，唯一约束只有 `(user_id, code)`，历史跳臂被抹掉。

**证据**：`abtest.py:46` `_unit`；`apps/api/app/routers/ab.py:59-61` `elif row.arm != got["arm"]: ... row.arm = got["arm"]`；`models.py:176-184` `ExperimentAssignment`（唯一约束 + 单列 `arm`）。实测同一 key 连调两次同臂、`/ab/assignments` 只返回 1 行。

**建议修法**：分桶键改成服务端 `user_id`（anon_key 只是登录凭证）；跳臂时**追加** `arm_history`/`first_seen_arm`，不要覆盖。

### 29. 【P1】A/B 结论在工程上不可分析：没有事件表，`assign` 也不传 gray
**现象**：`analyze(code, rows)` 的 rows 由调用方自己 POST；仓库里没有 exposure/conversion 落库。前端 `abAssign()` 不传 `codes` 也不传 `gray` → 服务端一律「全部实验、100% 灰度」，灰度放量机制在生产路径上是死代码。

**证据**：`apps/web/src/api.js:127` `abAssign: () => request('POST','/ab/assign',{anon_key: anonKey()})`；`routers/ab.py` 的 `/ab/analyze` 直接读 body；`abtest.py:52` `assign(..., gray_pct=100.0)`；`fx/index.js:327-333` quiet 臂只关聚光灯与磁吸。

**建议修法**：补 `Exposure(code, arm, user_id, ts)` 与 `Conversion` 两张表（或至少一个事件端点），并让 `/ab/analyze` 拒绝手填 rows 的「结论」。

---

## 九、前后端一致性

### 30. 【P1】`scoring.py` 与 `scoring.js` 逐函数一致，但舍入策略不同 → 同一会话可差 1 分
**现象**：Python 用 `int(round(x))`（银行家舍入，`.5` 向偶），JS 用 `Math.round`（`.5` 向上）。`12.5 → 12`（Py）vs `13`（JS）。涉及 `index_from_dp` / `speed_dim` / `wm` / `ac` 四个量。

**证据**：`apps/web/src/core/scoring.js:44,46,109,110` 全是 `Math.round`；`packages/core/scoring.py:71,78,210,211` 全是 `int(round(...))`；实测 `round(12.5)=12`、`round(0.5)=0`、`round(52.5)=52`。另外 `scoring.js:2` 声称「由 `packages/core/tests/test_parity.py` 交叉校验」，但**该文件不存在**（`packages/core` 下只有 scoring/constants/prng/abtest/gen_*）。

**建议修法**：统一舍入（Py 侧用 `math.floor(x+0.5)` 或 JS 侧实现 bankers），并补真正存在的 parity fixtures（否则「逐位一致」只是注释）。

### 31. 【P2】MDC 在前端有第三份硬编码
**证据**：`apps/web/src/views/trend.js:11` `const MDC = 4.4;`；`constants.py:19` 与生成的 `apps/web/src/core/constants.js:27` 各一份。

**建议修法**：`import { MDC } from '../core/constants.js'`。

### 32. 【P2】已核：「稳」这个评价词在代码里不存在（不是问题，记录以免误判）
**现象**：全仓库检索「稳」只命中 `apps/web/src/core/render.js:64` 的注释、`abtest.py` 的注释与 `docs/review`；状态词/维度词表里没有「稳」。维度词是 `好/中/偏弱/未测`（4 词），状态词是 `透/偏涩/发闷/糊`（4 词），是两套词表。

**证据**：`scoring.py:180-187`、`constants.py:39-44`、`today.js:59` `dimWord(value)`。`DIMS` 的 label 仍是「工作记忆/注意控制/加工速度/认知灵活性/情景记忆」。

**建议修法**：保持；但请在 PRD 里明确「状态词」与「维度评价词」是两套词，避免以后又把它们混在一起。

---

## 十、可复现性与「分数能不能被造出来」

### 33. 【P0】分数可以被客户端伪造：服务端从不校验 `is_target` 与 seed 序列是否一致
**现象**：`POST /sessions/{id}/trials` 接受客户端自己上传的 `is_target`，结算只看这份数据。于是「什么都不做」也能拿高分：全部提交 `is_target=false, response=false` → **index 81「透」**（wm=100、ac=100，spd 未测）；全部提交 `is_target=true, response=true` → 也是 **81**。而诚实「完全不按」只有 **54**。

**证据**：`apps/api/app/main.py:122-131`（`post_trials` → `svc.ingest_trials`，无序列校验）；`services.py:91-108` 直接写入 `is_target`；`scoring.py:206` 用它算 d′。实测两个方向的伪造都得 81，`quality=A`。服务端其实**有能力**复核：`GET /sessions/{id}` 会用 seed 复算并与 `sequence_hash` 比对（`main.py:110-120`），但写入路径没用这份序列。

**建议修法**：`ingest_trials` 里用 `_resequence(sess)` 取到真序列，逐条比对 `is_target`（不符就整批 409）；更彻底的做法是**客户端不传 `is_target`**，只传 `response/rt/gap/hidden`，靶/非靶由服务端按 seed 判定。

### 34. 【P0】端上 n-back 每 8 条丢 1 条作答 → 系统性低估，且丢的正好 12.5%
**现象**：运行时先落一条 `response=false` 的行并入 buffer，按键只改**本地对象**；`flush()` 在每凑满 8 条时被调用并在同一拍 `JSON.stringify` 发出。于是**触发 flush 的那一条永远是 `response=false`**。144 试次丢 18 个作答，靶率 40% ⇒ 约 7 个靶被记成 miss。

**证据**：`apps/web/src/runtime/nback.js:69-88`（`record()` 里 `rows.push(row); buffer.push(row); if (buffer.length >= 8) flush();`）、`:103`（`record(tr, false, null)` 先落未作答）、`:51-58`（`onKey` 只改 `cur.response`）；`flush()` 是 `async` 但调用处不 `await`；`apps/web/src/api.js` 的 `once()` 在 `fetch(...)` 参数里同步 `JSON.stringify(body)` → 发送的是改之前的快照。

- **Node 复现实测**（把 `record/onKey/flush` 三条逻辑按原样搬到 `node` 里，144 试次每题都按键）：发出 **18 批 / 144 条**，其中 `response=true` 只有 **126 条 → 丢 18 条**，丢失的 `trial_index` 恒为 `7,15,23,…,143`（即 `i % 8 == 7`）。
- 靶率 40% ⇒ 这 18 条里约 **7 个靶**被记成 miss ⇒ 命中率被系统性压低约 12.5%（相对），而 `d′` 对 miss 敏感 ⇒ 余额系统性偏低，且**偏低幅度随试次数**变化（训练 48 试次丢 6 条）。

**建议修法**：① `onKey` 后重写 buffer 里对应对象再发送（或改成「作答后入 buffer、未作答在下一试次开始时补发」）；② `flush()` 全部 `await` 并串行化；③ 加一条端到端测试：提交的 144 条里 `response=true` 的条数必须等于用户实际按键次数。

### 35. 【P1】结算幂等 ✓，但 `status` 落库冻结、维度词读取时现算 → 改阈值后历史卡「状态旧、维度新」
**证据**：`services.py:130-136` 把 `status/dims/calc_ver` 一起写进快照；`main.py` 的 `_settle_out()` 用 `S.dim_word(code, dims.get(code))` 现算词。`GET /sessions/{id}/result` 与重复 `POST /complete` 实测两次完全同值 ✓（可复现性通过）。

**建议修法**：结算时把维度词也落库，或读取时严格按 `calc_ver` 重算；两者不要混。

### 36. 【P1】随机性用在该用的地方 ✓，但 seed 只存在 DB，序列复算靠 `sequence_hash` 拦截
**证据**：`services.py:65-70`（`P.derive_seed(SERVER_SECRET, user.id, sess.id, mod) & 0x7FFF_FFFF_FFFF_FFFF`）；`prng.py` 是确定性 PCG32；`main.py:110-120` `_resequence` 复算并比对 hash，不一致 409。测试通过（64 passed）。

**建议修法**：保持；建议把 `sequence_hash` 也放进结算快照，便于事后审计「这条分是不是对应这条序列」。

---

## 十一、统计误用与「训练不计分」

### 37. 【P0】训练会话确实写分，而且必然得 C 级——「训练不计分」只在读侧过滤生效
**现象**：`kind="train"` 的会话 `complete` 后会建 `ScoreSnapshot`，`GET /sessions/{id}/result` 能取到分数。实测训练 48 试次全对 → **index 96 /「透」/ quality C**；而同样全对的测量会话是 100/A。质量恒 C 的原因不是「训练标 C」，而是 `_expected_trials()` 对 nback 永远按 measure 的 3×48=144 算，训练只有 48 → `valid_ratio=0.333 < 0.70`。

**证据**：`apps/api/app/services.py:117-136`（`settle_session()` 完全不看 `sess.kind`）；`:141-150` `_expected_trials()` 只看 mod；`scoring.py:152-161` 的 `quality()` 用 `valid_ratio`。前端训练页 `views/train-nback.js:92` 也真的调了 `api.complete()`（注释说「服务端按 kind 排除在分数外」——只在 `recent_points()` 里成立）。

**建议修法**：`settle_session()` 对 `kind != "measure"` 直接返回不建快照（或在写侧写 `counted=false`）；同时 `_expected_trials()` 按 kind 取块数，否则训练质量判定是错的（C 不是设计意图，是 bug 的副产物）。

### 38. 【P1】任何绕开 `kind=="measure"` 过滤的路径都会把训练算进统计
**证据**：`services.py:196` 的 `MeasureSession.kind == "measure"` 是唯一的排除点；而 `/me/export` 全量导出 sessions/scores/trials（`routers/me.py` 的 export），`/sessions/{id}/result` 也直接返回训练分。`ScoreSnapshot` 上没有 `counted` 标记。

**建议修法**：见第 37 条（写侧就不产生分数）或加 `counted` 列并在所有读路径统一使用。

### 39. 【P1】「日间波动」被当成「训练效果」：噪声门槛（4.4）低于噪声本身，而真实练习效应（0.2–0.5 分/周）永远低于门槛
**现象**：一个 n-back 单任务、每天只取 1 点、MDC 4.4 小于测量噪声（SD 2.4–3.6）→ 每一次「在变」大概率是重测噪声；而 PRD 自己估计的练习效应是 **0.2–0.5 分/周**，比 MDC 小一个数量级 → 真进步永远测不出来。工具在「该灵敏的地方不灵敏、该迟钝的地方很灵敏」。

**证据**：`docs/PRD-v2.0.md:484`（O-2「练习效应 0.2–0.5 分/周 vs MDC 4.4」）；本地蒙特卡洛：同能力重复测 `P(|Δ|>4.4)=18%–35%`（第 14 条）。训练与测量共用同一套判分（第 37 条），所以也没有独立的「训练曲线」。

**建议修法**：① 结论只写方向 + n，并给出区间（PRD D-15 的 80% CI 也没实现，`SettleOut` 里没有区间字段）；② 明确写「本工具测状态，不测训练效果」；③ 若要做效果，必须多日配对/分层，而不是单次差分。

### 40. 【P2】`is_valid_day()` 是死代码，「有效日」规则没生效；180s / 4 分钟 / 实际 5.76 分钟三个口径打架
**证据**：`scoring.py:166-167` `is_valid_day()` 全仓库仅被 `apps/api/tests/test_core.py:165-167` 引用；`constants.py:24` `VALID_DAY_SECONDS = 180`（3 分钟）；产品口径「每天 4 分钟」= 240s；而协议真实时长 `144 × (500+1900) ms = 345.6 s =` **5.76 分钟**（`constants.py:48-54`：3 段 × 48 试次 × 2.4s）。

**建议修法**：把有效日判定接进 `recent_points()`（或用「完成的 block 数」判定）；统一口径——要么把协议降到 2 段×48（3.84 分钟），要么把文案改成 6 分钟。

---

## 附：复算方法（都能重跑）

1. **纯函数/极端输入**
```bash
python -c "import sys; sys.path.insert(0,'packages'); import core.scoring as S; \
print(S.settle(S.block_stats([]))); print(S.index_from_dp(0), S.status_word(76), S.status_word(75))"
```
2. **状态词分段计数**（上面第 6 条）
```bash
python -c "import sys; sys.path.insert(0,'packages'); import core.scoring as S; \
from collections import Counter; print(Counter(S.status_word(i) for i in range(101)))"
# 期望：糊 56 / 透 25 / 偏涩 10 / 发闷 10
```
3. **MDC 与噪声**（第 14 条，用固定随机种子重跑即可复现）：
```bash
python - <<'EOF'
import sys, random, statistics; sys.path.insert(0,'packages')
import core.scoring as S
random.seed(7); NT,NNT=57,87
def run(h,f):
    hits=sum(1 for _ in range(NT) if random.random()<h)
    fa=sum(1 for _ in range(NNT) if random.random()<f)
    return S.index_from_dp(S.d_prime(hits,NT,fa,NNT))
for h,f in ((0.65,0.30),(0.75,0.20),(0.85,0.10),(0.92,0.05)):
    v=[run(h,f) for _ in range(3000)]
    d=[abs(v[i]-v[i+1]) for i in range(0,len(v)-1,2)]
    print(h,f,'SD=%.2f'%statistics.pstdev(v),'P(|d|>4.4)=%.1f%%'%(100*sum(x>4.4 for x in d)/len(d)))
EOF
```
4. **接口级**（第 17/18/20/21/33/37 条）：用 `TestClient` 把 DB 指到临时 sqlite（环境变量 `RESNAP_DB=sqlite+pysqlite:///<临时路径>`、`RESNAP_SECRET`、`RESNAP_ENV=test`），再 `Base.metadata.create_all(engine)`；`/auth/anon` 的 `anon_key` 至少 8 字符，`/me/*` 用**查询参数** `anon_key`（不是 header）。要点：
   - 3 个有效日 → `GET /me/reports/week` 返回 500（`AttributeError ... trend_state`）；
   - `GET /me/trend?range=30` 返回 `range:7`；`?days=30` 才生效；
   - 本地 00:10 的快照在 trend 里 date 显示为前一天；
   - 只插 400 天前的快照 → `/me/today` 仍返回该分数；
   - `POST /sessions`（mod=flanker/switch）+ 伪造 `is_target` + `complete` → 得到 30/74/80/81 等分数。
5. **回归门禁**：现在 `python -m pytest apps/api/tests packages -q` 是 **64 passed**，但上述 P0 一条都没被覆盖（训练写分、reports 500、伪造 is_target、8 条丢 1 条、MDC 噪声）——**测试全绿 ≠ 分数可信**。
