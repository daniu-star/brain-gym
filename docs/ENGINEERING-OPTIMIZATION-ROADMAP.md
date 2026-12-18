# 「回神 Resnap」全栈架构诊断与七职能组工程优化任务书（v2.2 定稿）

> **编制角色**：AI 产品经理 / 产品总负责人（统筹算法组、服务端开发、客户端开发、设计组、数据产品、运营组、市场组）  
> **定稿日期**：2026-12-15  
> **状态**：已获产品负责人拍板批准，作为后续 S0–S3 工程实施与门禁验收的唯一基准文件。

---

## 〇、已拍板的核心战略决策（锁定，后续阶段不得反复）

1. **前端架构路线**：正式废除「1× 烘焙底图 + 绝对定位 `<span>` + 像素 MAE 门禁」路线，全面转向 **Design Token 驱动的语义化响应式组件体系**（语义 HTML + CSS Grid/Flex + 真 CSS 玻璃 + 真 SVG 图表）。
2. **视觉底图与版权策略（方案 A）**：采用 **去照片化** 视觉体系（程序化渐变 + 统一 `108deg` 左上光柱 + 可平铺轻噪点 + 真玻璃暗幕衬底），彻底清零 DPR2 上采样模糊、19.16 MB 死资产、亮光斑反色黑字及 `v17` 12 张无溯源 Unsplash 版权风险。
3. **产品口径统一**：
   - **商业化**：立即下架落地页未实现的 `¥18/月（A4 导出 / 跨设备同步）` 套餐卡片，当前仅提供免费本地版。
   - **n-back 刺激形态**：统一为 **5 种高区分度几何图形**（与 `packages/core/prng.py` 确定性序列一致），全站同步去除「48 个字母 / `K`」的冲突文案与静态占位符。
   - **余额定义**：对外诚实标注为「当前由工作记忆 3 项指标给出，其余 2 项待标定」，S3 跨日重测标定后再评估五维加权扩展。
   - **红线清零**：立即移除 Ardot 与前端中所有违背「不承诺变聪明 / 不排名 / 不做医疗诊断」红线的表述（如「今天是不是又变聪明了」「去脑雾神器」「充值洗一洗，明天更聪颖」）。

---

## 一、后端代码结构核心问题清单

### 1.1 P0（阻断级：生产崩溃 / 安全漏洞 / 数据污染 / 校验绕过）
- **BE-01 PG16 崩溃与 DB 可靠性**：`models.py:47` `MeasureSession.seed` 为 32 位 `Integer` 存 63 位值；`DateTime` naive/aware 混用；`ScoreSnapshot` 缺 `UniqueConstraint("session_id","calc_ver")`；SQLite 未启用 `PRAGMA foreign_keys=ON` 与 `WAL`。
- **BE-02 周报 500、训练污染与防作弊**：`routers/me.py:307` 误调 `C.trend_state`（应在 `scoring`）；`services.py` 对 `kind='train'` 写入 `ScoreSnapshot` 且 `_expected_trials` 写死 144 题致训练恒判 C；`POST /sessions` 下发 `is_target` 答案、`ingest_trials` 未用 `seed` 复算核验且不校 `completed_at`/`expires_at`/越界试次；`fast=True` 生产未禁。
- **BE-03 分享卡存储型 XSS 与伪造**：`routers/share.py` 盲信客户端 `index`/`status`/`date`，`/s/{slug}` 与 `/og/share/{slug}` 未做 `html.escape()`，`og:image` 相对路径且为 SVG。
- **BE-04 AI 校验器绕过与自相矛盾**：`validate([], facts)` 返回 `(True, [])`；`claim_cited` 豁免 `_structure_problems`；`"处方"` 误入禁用词；`eids` 无长度校验与非空校验；3 处健康度接口窗口/样本口径分裂。

### 1.2 P1（分层、契约、性能与运维）
- **BE-05 分层与契约**：拆出 `routers/sessions.py` 与 `routers/admin.py`；补齐 `response_model`；落地 `Idempotency-Key` 去重；GET 接口禁止隐式 `ensure_user()` 写库；消除 `me.py:152` O(S×N) 与 `evidence.py` N+1；`ab.py` 禁客户端传 `gray`、校 `anon_key` 与 `codes`、独立审计表；修复 `kb/mcp_server.py` 导入。
- **BE-06 工程基线与生产加固**：Git + 依赖锁；生产缺 `SERVER_SECRET`/`ADMIN_TOKEN` 拒启；删除 stdout 打印 token；`admin_auth.py` 禁 query 传参；修 `scripts/dev.py` 方法与鉴权头透传；加固 `deploy/nginx.conf.example` 与 `resnap-api.service`。

---

## 二、前端与原型差距及历史设计病灶

- **Ardot `66:1` 实测（327 节点，0 diff）**：缺 `04-evidence`、缺 `/consent`/`/settings`/`/report`/`/share/:slug`、缺移动测量/训练/结算屏与异常态；原稿存在红线违规文案与 4 分钟/6 分钟自相矛盾。
- **认知任务 P0 效度缺陷**：
  - `nback.js` 在 t=0 先落 `response:false` 且满 8 条立即发出，每第 8/16/24/32/40/48 题恒记漏答；5 图形仅渲染 3 种且重叠静态 `K`；续跑匹配失效。
  - `flanker.js` / `switch.js` 漏答发 `is_target:false, response:false` 致「不按即满分」；`flanker` 420ms 截断 RT；`switch` cue 期间抢答污染 RT、gap 漏减 300ms、无段休、键帽写死、漏听 `visibilitychange` 与离页监听泄漏。
  - `scoring.js:129` `trendState` 符号写反，与 Python 算分漂移。
- **UI/路由/资产缺陷**：`evidence.js` 未判列 `x` 导致左右双栏互抹编号与标签；`api.js` 硬编码 `127.0.0.1:8000`；`?debug=1`/`?refstate=1` 缺本地保护；19.16 MB 死资产；`fx/index.js` 空转 60fps 且 `quiet` 漏关磁吸、倾斜不回弹。

---

## 三、阶段里程碑与七职能组任务清单

| 阶段 | 周期 | 责任组与任务 ID | 放行门禁 |
|---|---|---|---|
| **S0 止血与基线** | W1 | `BE-01/02/03/04/06`、`AL-01/02`、`FE-01/02/05`、`OP-01` | 0 已知 P0；`pytest` + PY/JS 50 组对拍全绿；3 任务效度实测 100%；`gate_copy.py` 0 违规 |
| **S1 契约与闭环** | W2–W3 | `BE-05`、`AL-03`、`FE-03`、`DS-01/02/03`、`DP-01`、`OP-02` | OpenAPI 强类型；幂等验证通过；4 缺失页全通；匿名事件表可出漏斗 |
| **S2 方案 A 重构** | W3–W5 | `FE-04`、`DP-02`、`MK-01` | 去照片化响应式组件覆盖 390–1920px 零溢出；触屏 3 任务全通；首屏 ≤120KB；WCAG AA 全绿；训练屏 0 rAF |
| **S3 标定与上线** | W5–W6 | `AL-04`、`BE-06` 收口 | n≥30 重测标定 MDC 报告；PG16 多 worker 压测 0 5xx；版权法务 100% 闭环 |

---

## 四、验收命令基线

```powershell
C:\Python314\python.exe -m pytest -q apps/api/tests packages
C:\Python314\python.exe tools/gate_copy.py
C:\Python314\python.exe tools/smoke_api.py
C:\Python314\python.exe tools/e2e_assess.py
C:\Python314\python.exe tools/e2e_train.py
C:\Python314\python.exe tools/e2e_integration.py
C:\Python314\python.exe tools/gates/ai_health.py
C:\Python314\python.exe tools/gates/chart_rules.py
C:\Python314\python.exe tools/gates/a11y.py
C:\Python314\python.exe tools/gates/mobile.py
C:\Python314\python.exe tools/gates/perf.py
```
