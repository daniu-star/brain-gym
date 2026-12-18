---
name: train-audit
description: 检查训练屏有没有偷偷给正反馈、有没有污染测量分数、有没有动效。用户说「训练会不会影响分数」「训练屏是不是有奖励」「审一下训练流」时使用。
---

# train-audit

## 三条必须守住的线

1. **训练不进分数**：训练会话 `kind="train"`，`/me/today` 与 `/me/trend` 的查询都必须带
   `MeasureSession.kind == "measure"`。跑训练前后 index 必须完全一致。
2. **训练零正反馈**：没有对错提示、没有连击、没有进度奖励、没有音效。
   `store.countTrainingFeedback()` 必须恒为 0。
3. **训练屏零动效**：`/assess`、`/train`、`/train/*` 在 `TRAINING_ROUTES` 里，
   光标层不注入、六件效果全关、路由转场 `transition: none`。

## 一条命令验完

```bash
python tools/e2e_train.py          # 训练台 → Flanker 24 题 → 回训练台，断言上面三条
python tools/smoke_train_switch.py # 换挡：cue 是否正确切换、是否零正反馈
```

`e2e_train.py` 的断言里 `?debug=1` 才暴露 `globalThis.__resnap`，
所以脚本必须用 `?debug=1` 打开页面，否则读不到 `countTrainingFeedback`。

## 测量侧的金标准

```bash
cd apps/api && python -m pytest -q     # 46 项：d′ 手算对拍、状态词边界、质量分级、趋势 MDC
python tools/smoke_api.py              # nback / flanker / switch 三模块端到端
```

## 容易踩的坑

- `C.NBACK` 用的是 `measure_blocks`，不是 `blocks`；`FLANKER['trials']` 是扁平的，nback/switch 是 `[{block_index, trials:[...]}]`。
- 序列 seed 必须掩到 63 位再写 SQLite（`& 0x7FFF_FFFF_FFFF_FFFF`），否则 `OverflowError`。
- `P.derive_seed` 是四个位置参数：`(secret, user_id, session_id, mod)`。
- 改完后端要 kill 8000 端口进程再重启，uvicorn 不会自动重载。
