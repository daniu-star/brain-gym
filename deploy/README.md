# 回神 Resnap · 生产部署

三份文件，缺一不可：

| 文件 | 用途 |
|---|---|
| `resnap-api.service` | systemd 单元：只监听 127.0.0.1:8000，前面由 nginx 挡 |
| `nginx.conf.example` | 静态前端 + 三条转发（`/api/` `/s/` `/og/`）；**不可合并** |
| 本文件 | 上线前的检查清单 |

## 上线前必须改的

1. `RESNAP_SECRET` —— **定好就不要再改**。它参与 `derive_seed(secret, user_id, session_id, mod)`，改了以后已经发出的会话全部 `sequence_hash` 失配，用户丢了半局测量。
2. `RESNAP_DB` —— 默认 SQLite（开发用）。生产建议
   `postgresql+psycopg://user:pass@127.0.0.1:5432/resnap`，
   装 `psycopg[binary]` 后把 `DB_URL` 换成它即可，模型层没有 SQLite 专有语法。
   ⚠️ **这条路径尚未演练过**：SQLite → PostgreSQL 只在代码层面兼容，没有实际跑过一次迁移。
3. `RESNAP_CORS` —— 逗号分隔的前端来源；留空则回落到本机开发来源。
4. 静态前端目录 `root /srv/resnap/apps/web`，且 `/index.html`、`/src/core/layout.js` 必须 `no-store`（否则改了设计稿、老用户还在看旧版式）。
5. 数据目录 `RESNAP_DATA` 要有写权限；SQLite 模式下 `resnap.db` 就在这里。

## 验证顺序（上线后 2 分钟）

```bash
curl -s https://<domain>/api/health            # {"ok":true,...,"calc_version":"1.0.0"}
curl -sI https://<domain>/index.html           # 200 + cache-control: no-store
curl -sI https://<domain>/s/<某个 slug>        # 200 + og:image 在 HTML 里
curl -sI https://<domain>/og/share/<slug>      # 200 image/svg+xml
```

## 已知未验证（如实写在这里，不要当成已完成）

- PostgreSQL 实际迁移未演练（改 `DB_URL` 应该够，但没跑过）
- 真机 / iOS Safari 未测（门禁只在 Chromium 1440×900）
- 并发压测未做（uvicorn 单进程，`--workers` 未调）
- 通知没有推送通道，只是偏好开关
- 法务文本（隐私政策、用户协议）未定稿，`/consent` 目前是产品侧的知情同意说明，不能替代法务文本