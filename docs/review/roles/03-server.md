# 服务端评审 · 回神 Resnap v2.0

审：`05-engineering.md`（v0 / 8 周口径）、PRD §4.6 §5 §8、`prototype-v6.md` 19 屏。
总判：单语言单体、PG 分区、服务端生成序列三项主干成立，不建议改。问题不在架构，在于**接口按"训练闭环"写、不是按 19 屏写**，且三处一致性约定在 DDL 层落不了地。P0 共 7 条，均不需要改架构；SV-01/02/03 必须在 W3 前修完，否则 W4 的 trials 落库要返工。

## 一、SV-01 · P0 · API 缺口（12d）

**现象**：19 屏里 4 屏零接口（07 事实包、09 分享卡、16 通知、18 后台），4 屏只有半条腿（05 趋势、13/14 报告、17 断点续传）；后台改题与协变量无写入面。
**证据**：PRD §7.9 仅列 12 个；§8.2 四条自助权利零接口，属法务门禁；05:279 把分享图列砍掉项，05:288 又要求服务端出模板，自相矛盾且与 09 屏冲突。
**建议**：按下表补 14 个接口，W1 前拍板分享卡做不做。

| 方法 + 路径 | 职责 |
|---|---|
| `POST /me/ai/facts` | 签名事实包 |
| `POST /me/ai/events` | 丢弃率回传 |
| `POST /share/cards` | 生成分享卡 |
| `GET /share/{slug}` | 分享落地页 |
| `GET /og/{kind}/{id}` | OG 图缓存 |
| `GET /me/reports/{kind}` | D7/D14 四卡聚合 |
| `POST /me/covariates` | 协变量回填 |
| `DELETE /me/covariates/{id}` | 单条可删 |
| `PUT /me/notify` | 订阅与时区 |
| `POST /sessions/{id}/abandon` | 中断作废 |
| `GET /me/trend?range=7d/30d/90d` | 三档 + 协变量带（扩展） |
| `POST /admin/modules`、`PUT /admin/variants/{code}` | 模块 CRUD / 平行卷灰度 |
| `POST /me/export`、`DELETE /me` | 导出任务 / 注销软删 |

## 二、其余发现

| 编号 · 级别 | 现象 | 证据 | 建议 | 工作量 |
|---|---|---|---|---|
| SV-02 · P0 | trial 重试/补传写出重复行，n、rt_sd、d′ 全体偏移；评分按行聚合，重复即污染；session/trials/score/plan/event 五处写入无统一事务边界，只能靠自然键与状态机收敛 | 05:154 该索引非唯一；分区键 `created_at DEFAULT now()`，跨分区重试唯一键天然失效 | session 增 `first_trial_at`，trial 分区列 `write_ts` 取该值，一场必落同一分区；建 `UNIQUE(session_id,block_index,trial_index,write_ts)`，写入 `ON CONFLICT DO NOTHING` 并按批回 accepted/rejected | 2d |
| SV-03 · P0 | session 只存 seed 与 `module_codes`，无模块版本；后台改题后复算必不符，全场 409；校验放异步则脏行已入大表 | 05:134-135；prototype:37「改题只动内容不动算法」；05:226 要求确定性复算 | session 增 `spec_versions jsonb` 与 `hash_algo`；两层校验：写入前同步验 stim_id 归属/单调/物理下限（<100ms），不符 409 且不落行，异步全量复算只做兜底告警；生成与校验共用同一 domain 函数 | 1.5d |
| SV-04 · P1 | 端上按「10min 作废」判死，服务端仍按 7d `expires_at` 收数；`session_token` 只回一次，响应丢失即无法恢复 | prototype:36（300ms/30s/10min）；05:238；05:214 | session 增 `abandoned_at`，submit 命中即 410；补 `/abandon`；`idempotency_record` 支持 24h 重放、token 60s 内重签 | 2.5d |
| SV-05 · P1 | 读时算要把 Elo、收缩、CI、MDC、双门槛在每次趋势请求重跑，读放大不可接受；写时算又怕模型升级后不可重算 | PRD:413-420；05:164-169 有 `model_version` 但未定写入时机 | 写入时算、行不可变；`/me/trend` 只做跨会话统计（CI 带、同向判定）并缓存 60s；升级不回改，追加新行 + `superseded_by`，趋势线标版本断点 | 2d |
| SV-06 · P0 | 离线可练、分只能服务端算；补传前既无分也不能进处方，用户只能长期停在 19 屏「待同步」态；跨天补传时当日 streak 与次日处方会按「未训练」生成 | PRD:463；05:234-241 | 端上只显示完成度与均 RT 并标 `provisional`，不出分、不进趋势/处方；补传后 ≤60s 出分，期间 result 返 202 `scoring`；超 `expires_at` 丢弃并明示「不计入趋势」 | 3d（含端） |
| SV-07 · P1 | ¥0.003/人日偏低 1.6 倍。trial 400 万行/日加两条索引与膨胀 ≈1.6GB/日，6 个月 290GB 已占 500G 盘 58%，叠 WAL 余量不足三成；最被低估的是 event_log 2000 万行/日（5× trial，峰值 ~700 写/s）；渲染瓶颈是浏览器 200–400MB 内存与 3–5s 冷启动，不是 CPU（≈1 万张/日仅 3 vCPU·h） | 05:196-201、270 | 改 ¥1.3–1.5 万/月（¥0.0043/人日）；渲染独立 2×4C8G；event_log 默认 10% 采样，日分区预建写进 W7 压测门禁 | 1d |
| SV-08 · P0 | 后台要「平行卷 4/6、灰度 40%」，`content_module` 只有 status，无卷、无权重、无灰度；RCT 主终点要用未训练材料，但无 `is_probe`，迁移分与训练分会混 | prototype:37；05:177-186；PRD:438、285 | 新增 `content_variant`；随机化用 `hash(salt‖layer‖subject_key)` 分层，三臂在**基线完成时**分配、按 `device_bucket` 区组；分配即冻结，曝光只认服务端生成 plan 的时点，C1 同壳同时长，分析只读快照 | 5d |
| SV-09 · P0 | PRD 要求「删除即硬删、不留匿名化副本」，但 trial 在月分区、Parquet 冷备、PG 备份三处；只删主表＝假删 | PRD:845-848；05:201 | 删除状态机：`deleted_at` → 7 天后物理删分区切片、重写 Parquet、在隐私政策披露备份保留窗口；导出走异步 + 24h 签名链接，含 trial 原始行 | 4d |
| SV-10 · P0 | 「优先直连、CORS 不通走代理」与 B1「Key 不上服务端、零接触」不能同时成立：TLS 在我方终止，代理必见明文 Key；删代理则 BYOK 只剩自建 CORS 端点，功能即死。另 `phone_enc` 未定 IV/AAD/密钥版本，pepper 与库同存即失去分离，轮换会让 `phone_hash` 全表失效 | PRD:374、693 vs 687；05:111-112 | 保留代理但改口径为「不落库、不入日志、单请求转发、逐次显式同意」，按委托处理披露，独立子域 + 一次性 relay token + 日志脱敏，默认关闭；手机号补 `key_version` 与双写迁移 | 3d + 法务 1 轮 |

## 三、v2.0 必须补的 3 个接口 + 1 张表

1. `POST /me/ai/facts` — 07 屏前置。无事实包，AI 必生成数字，红线落空；返回 `facts_id + facts[] + schema + sig`，端上逐字校验并回传播弃率。
2. `GET /me/reports/{kind}` — 13/14 屏。区间对、自评、反例（协变量 join）、迁移比四卡一次聚合，禁止前端自算。
3. `PUT /admin/modules/{code}`（含 publish）— 18 屏与反刷分共同前置。先有内容 CRUD，才有 4/6 平行卷轮换。
4. 表 `content_variant (code, variant, weight, is_probe, gray_pct, status, published_at)` — 一表承载平行卷、40% 灰度、RCT 三臂材料隔离，是 SV-08 最小可交付。
