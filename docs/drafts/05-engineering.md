# 健脑房 · 工程架构（客户端 + 服务端）

> v0｜8 周 MVP 口径｜输入 `00-brief.md` 第 4 节硬约束。只做决策，不含实现代码。

## 0. 结论先行

1. **TS 单语言**：Next.js 15 + React 19 单应用，PostgreSQL 16（分区）+ Redis 7 + NestJS 11 单体。不上 K8s / Kafka / ClickHouse / 微服务——8 周内双语言双产物的运维成本必然吃掉进度。
2. **训练渲染用 Canvas 2D，不用 DOM，默认不用 WebGL。** 判据：刺激出现必须与某一帧一一对应，只有 rAF 内主动 draw 能满足；DOM 的 setState→style→layout→paint 跨帧不可控；WebGL 在低端安卓有 shader 编译与 context lost 风险，收益只在粒子能力。
3. **计时不做绝对标定，只保证同设备同会话内相对可比。** 单 trial 误差预算 ±16.7ms（1 个 60Hz 帧），超限降级；跨设备一律用同设备 Z 分数。
4. **刺激序列服务端生成。** 否则 DevTools 可读出未来刺激提前反应，全部 RT 作废。防伪造与预知，不防找人代做。
5. **「一套逻辑两个壳」只在 domain/ports 成立**，UI 层不抽象。必须抽象 Clock / FrameSource / Storage / Network / Auth / Input 六端口。

## 1. 前端技术栈

| 层 | 选择 | 不选另一个的理由 / 代价 |
|---|---|---|
| 框架 | Next.js 15 App Router + React 19 + TS 5.6 | 纯 Vite SPA 要第二套内容站与 CI；Nuxt 团队不熟。代价：路由多 ~35KB gzip，靠 route group 拆包 |
| 训练运行时 | 原生 Canvas 2D + 手写 rAF，**不接 React 渲染** | React 驱动帧循环调度不可预测、有 GC 抖动。代价：+600 行 |
| 状态 / 动效 | Zustand（vanilla store）+ TanStack Query；Motion v11 仅 UI 层 | RTK 模板多；CSS transition 无法统一编排，训练层禁用 |
| 样式 / 离线 | Tailwind v4 + CSS 变量 token；自研 SW（Workbox 7 只做预缓存 manifest） | CSS-in-JS 有运行时开销；全量 Workbox 策略不可控，易缓存旧 session |

**包体门禁（CI）**：首屏 JS ≤180KB gzip，训练 chunk ≤120KB，单页 ≤300KB；素材走 CDN 不进包。

**SEO 必要范围很窄**：只有落地页、科普长尾页（"脑雾/专注力测试"是主获客口）、结果分享页要 SSG/ISR。`/app/**` 一律 SSR 骨架 + 客户端水合，训练页 `ssr:false`。不做整站 SSR——训练页 SSR 无收益且把 Canvas 初始化拖进服务端路径。
**Canvas vs DOM 判定**（按优先级）：① 需帧级同步 → Canvas；② 连续变更多元素 → Canvas；③ 文本密集/可选中/需 SEO → DOM；④ 需粒子上限 → WebGL（暂无）。结论：**一页一 Canvas 只做刺激舞台，其余全 DOM**；不做全 Canvas UI。纪律：静态层预渲到 OffscreenCanvas，运行期每帧只 `drawImage`；**Canvas 内禁用 webfont**（加载时刻不可控会改首帧度量）。

```
src/
  domain/    # 纯 TS 零依赖：tasks/ timing/ scoring/ scheduling/
  ports/     # Clock FrameSource Storage Network Auth Input Share Audio
  adapters/  # web/  weapp/（MVP 只留接口与空实现）
  runtime/   # rAF 循环、canvas 渲染器、输入捕获、会话状态机
  services/  # API client、离线队列、埋点
  ui/ app/   # React 组件与 Next 路由
```

边界靠工具强制：`eslint-plugin-boundaries` 禁止 domain/ports import react/next/window/document；CI 另跑 `tsc -p tsconfig.weapp.json`（lib 不含 DOM）。**这条 CI 是两个壳唯一可靠的保障。**

## 2. 计时精度（核心）

**误差来源。** 呈现侧：刷新率 R 对应帧周期 F=1000/R（60Hz 16.67ms / 90Hz 11.1 / 120Hz 8.33 / 144Hz 6.94）。rAF 入参 timestamp 是帧开始时刻，回调内 draw 的内容在该帧合成，可见时刻落在 `[t_raf, t_raf+F]`——**最坏一整帧，平均 F/2**，再加合成上屏约 1 帧。输入侧：`t_physical` 不可观测；`event.timeStamp` 对 trusted 事件由输入硬件时间换算，**最接近物理时刻**（Chrome 粗化到百微秒~毫秒）；handler 里的 `performance.now()` 含主线程调度延迟（正常 1–5ms，长任务可达 50ms+）。

**结论：RT = event.timeStamp(反应) − t_raf(呈现)，不用 handler 里的 performance.now()。** 辟谣：**浏览器没有 `getInputTimestamp` 标准 API，也拿不到硬件时间戳**；`performance.eventCounts` 是 INP 计数，与 RT 无关。唯一有诊断价值的是 `PerformanceObserver({type:'event'})` 的 `processingStart − startTime`（主线程分派延迟，与 timeStamp 同源）——不启用，只在 QA 构建作诊断开关。

| 项 | 决策 |
|---|---|
| t_onset | rAF 回调入参 timestamp，同一回调内 draw |
| 反应时刻 | `event.timeStamp`；同记 `skew = performance.now() − event.timeStamp` |
| 同源自检 | 首 3 trial 判 `−5ms ≤ skew ≤ 50ms` 通过；`skew<0` 或 `>50ms` 连续三次 → timeStamp 不可信，退回 now 并置 C |
| 刷新率探测 | 采 180 帧间隔取 P50，映射 {60,75,90,120,144,165,240} 最近者，容差 ±4%；不命中保守取 60Hz 标 `hz_unknown` |
| 稳定性 / 掉帧 | 每 block 末复测，差 >10% 或间隔双峰（VRR）→ `refresh_rate_unstable`；间隔 >1.5×P50 的帧占比为掉帧率 |
| 后台节流 | hidden 立即中止 block；恢复后 `gap>1s` 整块作废重做。后台 Chrome 完全停 rAF，故用暂停时长闸门 |
| 低端机 | 不降精度降复杂度：静态层 OffscreenCanvas 化、每帧 draw call ≤2、禁 shadow/blur/filter |
| 帧落空 | 刺激帧连续两帧未画出（帧序号校验）→ trial `invalid`，block 重做 |

伪码：`hz = round(1000/P50)` snap 候选集，`|1000/hz − P50|/(1000/hz) > 0.04` 则 fallback 60Hz。

| 级 | 条件 | 误差界 | 用途 |
|---|---|---|---|
| A | CV<3%、掉帧<2%、skew 通过、无恢复、非补提 | 120Hz ±8ms / 60Hz ±17ms | 进评分、趋势、常模 |
| B | 掉帧 2–8%，或刷新率不稳，或 skew 50–80ms | ±35ms | 进评分降权 0.5，不进常模 |
| C | 掉帧>8%，或退回 now，或后台恢复过 | ±80ms | **只计完成度与负荷，不进评分** |
| invalid | 帧落空 / 重复提交 / 序列不符 | — | 丢弃 |

「C 级不入模」要写进 API 契约，否则算法组必然把脏数据当正常样本。上报：每条 trial 带 `quality_grade` + `timing_meta`，block 汇总进 `assessment_session.timing_grade`。

**边界：不做医疗级测量。** 不做绝对 RT 标定、不给"你的反应速度 235ms"式伪精确、不做疾病筛查。**代价**：百分位常模不能是"全国 RT 分布"，只能按 `device_bucket`（刷新率档 × 硬件档）分桶；冷启动样本不足只出分档（快/中/慢），不出百分位。

## 3. 服务端架构

```mermaid
flowchart TB
  R[客户端 runtime<br/>Canvas 刺激舞台] --> Q[离线队列]
  Q --> GW[API Gateway<br/>TLS/WAF/限流/灰度]
  CDN[CDN 静态+素材] --> R
  GW --> AUTH[鉴权 短信/微信]
  GW --> SESS[会话 序列生成+校验]
  GW --> SUB[提交 幂等+质量分级]
  GW --> CONT[内容配置 TaskSpec 版本化]
  SUB --> PG[(PG16 trial 月分区)]
  SUB --> MQ[[BullMQ]]
  MQ --> SCORE[评分 trial→维度→分]
  MQ --> AGG[聚合 趋势/常模/实验]
  SCORE --> PG
  SCORE --> REC[推荐 daily_plan]
  REC --> PG
  SESS --> RD[(Redis7)]
  AGG --> OSS[(OSS Parquet)]
  NOTI[通知] --> MQ
```

| 组件 | 选择 | 取舍 |
|---|---|---|
| 框架 | Node 22 + NestJS 11（Fastify） | 与前端共用 zod 类型；不选 Express 裸写（8 周后无人守边界）；不选 Go（双语言成本） |
| 主库 | PostgreSQL 16 | 事务+JSONB+原生分区；不选 MySQL（分区/JSONB 弱）、Mongo（要跨表聚合） |
| 缓存队列 | Redis 7 + BullMQ | 不选 Kafka（MVP 量级运维成本差一个数量级） |
| 埋点 | PG 日分区留 7 天 + 每日导 Parquet；>10 万 DAU 再上 ClickHouse | 提前上 CH 是纯运维负债 |
| 部署 / 网关 | Docker + 托管 PG/Redis，单区域双 AZ，2–4 台 4C8G；云 API Gateway | **不上 K8s**（没人运维编排）；不上 Serverless（冷启动伤 session 校验） |

**评分语言写死**：MVP 用 TS，算法组交规则规格 + 校验数据集而非代码。拆分只两个触发条件——引入 IRT/CAT 需参数估计，或上线训练好的 ML 模型；届时拆 Python(FastAPI)，用 `model_version` 双跑对比后切。

**模块要点**：鉴权=手机号验证码 + 微信 `code2session`/unionid 打通，JWT access 15min + refresh 30d（轮换+复用检测+绑 device）；不做密码登录。会话服务是唯一产出序列的地方。评分必须带 `device_bucket` 否则拒算。推荐用规则（近 7 日负荷+依从性+基线短板+自报疲劳），不上 ML——样本不够，不可解释的推荐在健康产品里是风险。通知主渠道是**小程序订阅消息 + 短信**。

## 4. 数据模型

`user` 是保留字，用 `app_user`。均含 `created_at`，省略。

```sql
CREATE TABLE app_user (
  id bigserial PRIMARY KEY,
  phone_hash bytea UNIQUE,            -- HMAC(phone,pepper)
  phone_enc  bytea,                   -- AES-GCM，PIPL 敏感信息
  wechat_unionid text UNIQUE,
  nickname text, birth_year smallint, occupation text,
  tz text DEFAULT 'Asia/Shanghai', status smallint DEFAULT 1,
  last_active_at timestamptz, created_at timestamptz DEFAULT now());

CREATE TABLE device (
  id bigserial PRIMARY KEY, user_id bigint REFERENCES app_user(id),
  fingerprint text NOT NULL,          -- hash(ua+screen+dpr+tz)
  platform text NOT NULL,             -- web|weapp
  ua_class text, screen_w smallint, screen_h smallint, dpr numeric(4,2),
  refresh_hz smallint, hardware_tier smallint,   -- 由掉帧率推断 1/2/3
  first_seen_at timestamptz DEFAULT now(), last_seen_at timestamptz DEFAULT now(),
  UNIQUE (user_id, fingerprint));
CREATE INDEX ON device (fingerprint);

CREATE TABLE assessment_session (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id bigint NOT NULL, device_id bigint NOT NULL,
  kind text NOT NULL,                 -- baseline|daily|retest
  status text DEFAULT 'created',      -- created|active|submitted|scored|abandoned
  seed bigint NOT NULL,               -- 服务端生成，序列可复算
  sequence_hash bytea NOT NULL,       -- sha256(canonical(blocks))
  module_codes text[] NOT NULL, timing_grade char(1),
  client_seq bigint,                  -- 单调序号防重放
  started_at timestamptz, submitted_at timestamptz, scored_at timestamptz,
  expires_at timestamptz NOT NULL,    -- 签发+7d，离线预签发硬边界
  created_at timestamptz DEFAULT now());
CREATE UNIQUE INDEX ON assessment_session (user_id, client_seq) WHERE client_seq IS NOT NULL;
CREATE INDEX ON assessment_session (user_id, created_at DESC);

CREATE TABLE trial_record (           -- 大表，按月 RANGE 分区
  id bigserial, session_id uuid NOT NULL, user_id bigint NOT NULL,
  module_code text NOT NULL, module_version smallint NOT NULL,
  block_index smallint NOT NULL, trial_index smallint NOT NULL,
  stim_id integer NOT NULL,           -- 序列内位置，服务端可复算
  rt_ms real,                         -- null=超时
  is_correct boolean,                 -- 服务端依 stim 判定，不信客户端
  response_code smallint, quality_grade char(1) NOT NULL,
  flags integer DEFAULT 0,            -- 1超时 2掉帧 3后台 4补提 5帧落空
  onset_lag_ms real, client_ts bigint, created_at timestamptz DEFAULT now(),
  PRIMARY KEY (id, created_at)) PARTITION BY RANGE (created_at);
CREATE INDEX ON trial_record (session_id, block_index, trial_index);
CREATE INDEX ON trial_record (user_id, created_at);

CREATE TABLE module_attempt (
  id bigserial PRIMARY KEY, session_id uuid REFERENCES assessment_session(id),
  module_code text, module_version smallint,
  correct_rate real, mean_rt_ms real, median_rt_ms real, rt_sd_ms real,
  level_start smallint, level_end smallint, score_raw real, score_z real,
  valid_trial_n smallint, UNIQUE (session_id, module_code));

CREATE TABLE score_snapshot (
  id bigserial PRIMARY KEY, user_id bigint, session_id uuid,
  taken_at timestamptz NOT NULL, brain_score smallint,   -- 0-100 分档展示
  dims jsonb NOT NULL, fatigue_index smallint, confidence numeric(3,2),
  model_version text NOT NULL,
  device_bucket text NOT NULL);       -- 常模分桶键
CREATE INDEX ON score_snapshot (user_id, taken_at DESC);

CREATE TABLE daily_plan (
  id bigserial PRIMARY KEY, user_id bigint, plan_date date NOT NULL,
  modules jsonb NOT NULL, target_load smallint, status text DEFAULT 'pending',
  generated_by text, experiment_variant text, UNIQUE (user_id, plan_date));

CREATE TABLE content_module (
  id bigserial PRIMARY KEY, code text NOT NULL, name text, dimension text,
  version smallint NOT NULL, spec jsonb NOT NULL,   -- 算法组 TaskSpec
  assets jsonb NOT NULL, min_app_ver text, status text DEFAULT 'draft',
  published_at timestamptz, UNIQUE (code, version));

CREATE TABLE experiment_assignment (
  id bigserial PRIMARY KEY, subject_key text NOT NULL,   -- u:id / d:id
  experiment_key text, layer text, variant text,
  UNIQUE (experiment_key, subject_key));

CREATE TABLE event_log (
  id bigserial, user_id bigint, session_id uuid, event_name text,
  props jsonb DEFAULT '{}', client_ts bigint, server_ts timestamptz DEFAULT now(),
  PRIMARY KEY (id, server_ts)) PARTITION BY RANGE (server_ts);   -- 按日，留 7 天
```

| 表 | 日增行 | 含索引/行 | 日增 | 年增 |
|---|---|---|---|---|
| trial_record | 400 万 | ~200B | ~800MB | ~290GB |
| event_log | 2000 万 | ~180B | 3.6GB | 不可全留 |
| assessment_session | 10 万 | 600B | 60MB | 22GB |
| score_snapshot | 10 万 | 400B | 40MB | 15GB |

量级按 10 万 DAU、日均 40 trials + 周 1 次 120 trials 基线。trial_record 按月分区，**热数据留 6 个月**；超期降采样为 block 聚合后删分区、转 Parquet 冷备。单分区 1.2 亿行是 PG 健康上限，10 万 DAU 下每月恰好触线，故 6 个月是硬约束；分区每月 20 日预建。**100 万 DAU 改按周分区 + 留 3 个月 + 原始 trial 直写 OSS**。

## 5. API

`/v1` 前缀，Bearer，包 `{data, request_id}` / `{code, message, retryable, request_id}`。

| # | Method + Path | 要点 |
|---|---|---|
| 1 | `POST /auth/sms/request` | `{phone}` → `{request_id, retry_after}`；1/60s，5/日 |
| 2 | `POST /auth/sms/verify` | `{request_id, code, device{...}}` → `{access, refresh, user, is_new}` |
| 3 | `POST /auth/wechat` | `{code, platform}` → 同上；unionid 已绑则合并账号 |
| 4 | `POST /auth/refresh` | 轮换令牌；复用即判泄露，全端下线 |
| 5 | `GET /me/today` | → `{plan, pending_sessions[], streak, recovery_hint, experiments}` |
| 6 | `POST /sessions` | `{kind, module_codes[], client_seq, idempotency_key}` → 201 `{session_id, session_token, expires_at, blocks[]}`，blocks 含**完整刺激序列** |
| 7 | `POST /sessions/{id}/trials` | `{block_index, seq, trials[], timing_meta}` → `{accepted, rejected[], server_time}`；`Idempotency-Key` 必填 |
| 8 | `POST /sessions/{id}/submit` | → 202 `{status:'scoring'}`；评分 <500ms 则 200 直接回结果 |
| 9 | `GET /sessions/{id}/result` | → `{scores{dims,brain_score,band}, quality{grade, usable_for_scoring}, feedback}` |
| 10 | `GET /me/trend?range=30d` | → `{points[{date,value,ci}], fatigue_series}` |
| 11 | `POST /events/batch` | `{batch_id, events[]}` ≤100 条 → 202 |
| 12 | `GET /content/modules?app_ver=` | → `{modules[], assets_manifest}`，带 ETag |

错误码：`VALIDATION_FAILED`(422)、`AUTH_TOKEN_EXPIRED`(401)、`AUTH_SMS_LIMIT`(429)、`SESSION_EXPIRED`(410)、`SEQUENCE_MISMATCH`(409)、`SESSION_CONFLICT`(409)、`QUALITY_REJECTED`(200 且 `usable_for_scoring:false`)。`retryable` 是离线队列退避的契约基础。

**链路**：`POST /sessions` 生成全部序列、落 seed + hash、签发一次性 token → 客户端缓存 blocks → 逐 block `POST trials`（服务端校验 stim_id 属于该序列、顺序单调）→ `submit` 投递评分队列 → `result` 取分。

**为什么必须服务端生成序列**：① 端上生成（哪怕 seeded PRNG）用户可在 DevTools 读出未来 40 个 trial 的刺激与答案，提前按键刷出接近 0ms 的假 RT；② 客户端可伪造 trial，服务端持 seed + sequence_hash **确定性复算**，逐条比对 stim_id、顺序、is_correct 及「两键间隔 <100ms 不可能」这类物理约束，不符即 `SEQUENCE_MISMATCH` 拒整场；③ token 一次性 + expires_at + client_seq 单调 + 幂等键，杜绝重放与跨设备复用。**边界**：防不了代做或故意做慢，只能靠 RT 分布突变、节奏过规整做事后标记，不做实时拦截——误杀代价高于放过。

**时钟纪律**：RT 永远在端内用同源差值算，只上传 `rt_ms` 与相对偏移；**绝不上传绝对时间戳让服务端做减法**，否则一定有人写出「服务端接收时间减客户端发送时间」。

## 6. 离线与弱网（地铁）

| 环节 | 策略 |
|---|---|
| 序列来源 | **预签发**：有网时 `/me/today` 顺带预生成 1 个 daily session 缓存本地（TTL 7 天、一次性）。解决「服务端生成序列 vs 离线可用」的冲突：序列仍由服务端生成、有指纹，只是提前给 |
| 开始训练 | 有缓存即可离线开始；无缓存提示「需一次联网获取今日计划」 |
| 基线 | **必须在线**。要求 A 级质量 + 6–8 分钟不被打断，离线无法保证 |
| 提交 | IndexedDB 队列 + 指数退避（1s/4s/16s/64s 上限 5min）+ `online` 事件立即重试；iOS 无 Background Sync，靠前台重试兜底 |
| 体积 / 超时 | 单 session 40–150 条，gzip <5KB，2G 可过；过 `expires_at` 本地丢弃并提示「已过期，不计入趋势」——宁可丢数据不让脏数据进评分 |
| 冲突 | 不合并。一次一签，服务端以首次成功提交为准，重复走幂等返回同一结果 |

代价：预签发会让「今日计划」与「实际序列」差一天，期间调了难度则用户做的是旧参数。解：提交时比对 `module_version`，不一致收数据标 `version_drift`，不进常模。

## 7. 微信小程序预留

**成立**：`domain/` + `ports/` 零平台依赖，esbuild 打 dual bundle，CI 用无 DOM lib 的 tsconfig 验证。**不成立**：UI、路由、动画、组件。**明确不选 Taro/uni-app**——跨端组件抽象会把 Canvas 计时控制权交给框架，直接威胁第 2 节决策。

| 维度 | 限制 | 对策 |
|---|---|---|
| 包体 | 主包 ≤2MB、总包 ≤20MB（分包） | 素材全走 CDN，主包只放壳与 domain |
| Canvas | 有 Canvas 2D（`type="2d"`，基础库 ≥2.9.0）与 `canvas.requestAnimationFrame`，**无全局 rAF** | FrameSource 抽象：Web 用全局 rAF，小程序用 canvas 上的 |
| WebGL / DOM | 仅 WebGL 1.0，低端机易 context lost；无 `window`/`document` | 不依赖 WebGL（验证第 1 节不后悔）；domain 碰不到 DOM（CI 强制） |
| 时间 | `Date.now()` 毫秒整数；`wx.getPerformance()` 新库可用，老库退化 | Clock 返回 `{now, resolution}`；resolution>1ms 直接判 C |
| 输入时间戳 | touch 的 `e.timeStamp` 经 native→JS 桥接，**延迟 20–50ms 且抖动大** | RT 上限只到 B/C；**不承载基线测评** |
| 登录 | `wx.login`→code→`code2session`；unionid 需开放平台绑定 | Auth 抽象，unionid 作账号打通键 |
| 存储 / 网络 | `wx.setStorage` ≈10MB/用户、同步 API；`wx.request` 无 fetch 无 SW | Storage 必须**异步接口**；Network 抽象 + 自研离线队列（两端共用） |
| 分享 | `wx.shareAppMessage` vs Web OG 图 | 分享图服务端生成，两端只传 snapshot_id |

**必须抽象否则返工的六件事**：Clock（含分辨率上报）、FrameSource（小程序 rAF 挂 canvas 实例上，最易写死）、Storage 异步接口、Network+离线队列（无 SW）、Auth（两套身份须在 domain 之上归一为 subject）、Input（pointerdown vs touch 语义不同）。**不抽象**：路由、页面生命周期、组件库、样式、动效库。细节：**帧循环内须在 runner 初始化时把 `clock.now`、`frameSource.request` 冻结成局部变量**，不能每帧走接口分发。

## 8. 性能与成本

| 指标 | 目标（P75，4G 中端安卓） |
|---|---|
| 落地页 LCP | ≤2.5s（AVIF/WebP + 预加载） |
| 应用首屏 LCP / TTI | ≤2.0s / ≤3.0s，骨架 200ms 内可见 |
| **任务开始延迟** | **≤800ms**（点开始→首刺激可见）。指导语页即预初始化 canvas + 预解码，把读说明的时间当预热窗口 |
| 单帧绘制 | ≤4ms（120Hz 总预算 8.3ms，留一半） |
| 接口 P95 | `/sessions` ≤300ms、`/trials` ≤250ms、评分 ≤800ms（>500ms 转异步轮询） |

成本：10 万 DAU 下应用层 4×4C8G ≈¥2400/月、PG 8C32G+500G ≈¥4000、Redis ≈¥300、带宽 CDN ≈¥1500，合计 ≈¥8000/月 ≈ **¥0.003/用户/日**（不含人力与营销）。成本不是约束，**约束是运维人力与工程时间**；敏感点是素材 CDN 与 event_log 存储，控法：素材 <5MB/用户 + 非关键事件 10% 采样。

## 9. 风险与依赖

| # | 风险 | 处置 |
|---|---|---|
| R1 | 计时不可绝对标定；算法若按绝对 RT 常模建模则整盘失效 | 硬对齐：常模按 device_bucket 分桶或只用 z 分数 |
| R2 | 小程序 RT 质量差 | 不承载基线；platform 进 bucket；跨端只比趋势方向不比数值 |
| R3 | iOS Safari 各版本 `event.timeStamp` 可能有偏 | 真机矩阵（iPhone SE2/13/15、iPad、Redmi Note、小米旗舰、鸿蒙）逐台验证，产出 `device_bucket → 可达最高等级` 对照表 |
| R4 | 8 周范围爆炸 | 砍掉：实验平台（先用配置文件灰度）、推荐 ML、ClickHouse、分享图自动生成、Taro |
| R5 | 只防伪造不防真人 | 平行版本 + 练习效应建模 + 事后标记；产品用分档而非精确分降低刷分动机 |
| R6 | Web Push 在 iOS 触达弱 | 主渠道改小程序订阅消息 + 短信；增长组按此设计 |
| R7 | 分区缺失 = 全站写入失败 | 预建任务 + 告警 + 上线前演练一次 |

**未解**：① 阿里云还是腾讯云（取决于小程序主体与后续支付，本周定）；② 是否做摄像头/眼动代理指标（引入媒体管线延迟、成本显著上升，**建议 MVP 不做**）；③ 常模冷启动——前 5000 用户只出分档 + 自身趋势。

**对算法组**：① `TaskSpec` JSON Schema（刺激参数域、trial 数、ISI 范围、超时阈值、正确性判定）；② 序列生成必须是**确定性纯函数** `generate(seed, spec) -> trials[]` 且可在 TS 复现，否则防作弊断裂；③ 评分签名 `score(trials, deviceBucket, modelVersion) -> {dims, brainScore, band, confidence}`；④ 明确 A/B/C 在评分/趋势/推荐中的权重；⑤ 每维度 ≥2 套等价平行版本。**必须回推：不要假设绝对 RT 常模。**

**对设计组**：① 训练刺激层禁用 CSS 动画/transition/DOM 呈现（拿不到起始帧）；② 动效 token 须给 `reduced-motion` 降级；③ 训练素材须能以 ≤2 次 draw call 画进 Canvas 2D（位图优先，不用复杂 SVG/滤镜/阴影）；④ Canvas 文字只用系统字体栈；⑤ 给训练页安全区、最小字号、对比度规范；⑥ 分享图由服务端出模板。

## 10. 8 周清单与门禁

| 周 | 交付 | 验收 |
|---|---|---|
| W1 | 骨架、domain/ports 边界 + CI、三档渲染策略 | weapp tsconfig 通过；包体门禁生效 |
| W2 | Clock/FrameSource/刷新率探测/质量分级；校准台 | 60/120Hz 识别误判 <2% |
| W3 | 会话服务：序列生成 + hash + token；1 个范式端到端 | 篡改 trial 被拒 |
| W4 | trials 批量提交 + 幂等 + 分级落库；Canvas 性能 | 单帧绘制 P95 ≤4ms |
| W5 | 评分 + baseline 五维 + device_bucket 分桶 | 结果页出分档与置信度 |
| W6 | 离线队列、预签发、弱网回归 | 飞行模式可完成 daily 并补提成功 |
| W7 | 埋点、趋势、分区预建、容量看板、压测 | 10 万 DAU 模型 P95 达标 |
| W8 | 真机矩阵、灰度、监控、故障演练 | 上线检查单全绿 |

**上线门禁**：① 真机矩阵 A 级占比 ≥70%；② 任务开始延迟 P75 ≤800ms；③ 断网补提成功率 ≥99%；④ 分区预建与归档跑通；⑤ 边界 CI 常绿。

## 11. 异议

brief 的「为小程序预留」若按字面理解为「一套代码跑两端」，8 周做不出来且会牺牲计时精度。本文执行口径是**逻辑层预留、表现层各写**。若产品侧预期是 Taro 一套代码，请 W1 前拍板，这直接改变技术选型与工期。
