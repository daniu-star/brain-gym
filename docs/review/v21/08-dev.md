# 回神 Resnap v21 · 开发审查（数据正确性 / 产品红线）

测试面：隔离后端 `127.0.0.1:8022`（`RESNAP_DB` 指向空库 `.tmp/v21_dev/scratch/resnap.db`，未污染 `apps/api/data`）＋ 现网前端 `127.0.0.1:8011`（Playwright，`__RESNAP_API__=8022`、`localStorage.clear()`）。原始证据：`.tmp/v21_dev/probe{1,2,3}.json|log`、`browser{,2}.json`。

1. 【P0】结算页把设计稿示例数据当结果给用户。全新浏览器打开 `#/result/demo`（无此会话）完整渲染「57 / 发闷 / NO.012 / 上次 · 11 月 29 日 56 / 比上次高 1 分 / 只差 1 分」。证据 `apps/web/src/views/index.js:20-31` 只覆盖 6 节点（66:272/287/285/271/274/479），66:478/480/288/284/286 从不覆盖；`index.js:116-124` 硬写 `prevIndex:null,delta:null,no:null`；`browser1.json` result_demo。修法：进页先清空「结论句」节点，`prev/delta/no` 由后端发。

2. 【P0】真实结算页与示例句混排：「余额 0–100 比上次高 — 分 / 上次 · 11 月 29 日 —」。证据 `#/result/{sid2}`（真实 61）实测文本；`index.js:29-31` 用 `String(Math.abs(r.delta))` 而 delta 恒 null→`—`；上游 `/sessions/{id}/result` 不返回 prev/delta。

3. 【P0】同一时刻五处余额不一致：/today=83、/m=83、/result/{sid2}=61、/ai=61、/trend 末点=83。证据 `probe3.json`：同 key 同日两次 nback（全对 83/A；错 4 次 61/A），`GET /me/today`→83，`GET /sessions/{sid2}/result`→61；`browser2.json` /ai 文本「这次余额 61…和上次的差别超过了 4.4 的门槛」。根因：`main.py:180-181` 取 day_first 末点、`main.py:196` 取单会话、`routers/ai.py:48,64-74` `_latest_two` 取最新两次。修法：三处统一 day_first 当日首次。

4. 【P0】07-mobile 写死「比上次高 1」。实测 `#/m`（真实 83、无上次）：「83 今天的余额 透 0–100 · 比上次高 1 切活慢半拍。先做短的。」。证据 `views/mobile.js:18,23-29`：只在无数据时藏 66:301，有数据即显示示例文案；66:302 从不覆盖。

5. 【P0】文案门禁 gate_copy 假绿。`tools/gate_copy.py:57` `t.encode().decode("unicode_escape")` 把 UTF-8 中文转乱码（实测 `texts_of()` 返回 `\xe5\xb7\xae\xe5\x80\xbc`），24 个中文禁用词全部失配：`layout.js:1370`「…连续 3 次同向才算动。」含「连续」仍全绿；标题句号检查同失效。修法：`read_text(encoding="utf-8")` 直接比对。

6. 【P0/P1】示例数据可被任意用户触发：`?refstate=1` 用 `DEMO.today`（57/发闷/[49..57]）渲染，`main.js:182-195`、`api.js:73-85`，且跳过接口。实测 `/?refstate=1#/trend` 出现示例折线（svg path=2）与「今天 · 83 / 11.29 · 55 / 睡眠 6.4→7.2 h」；`#/result/demo` 出现 57。修法：refstate 仅 dev 构建可开。

7. 【P1】`#/result/{坏id}` 不报错，残留上一会话结果：先看 sid2 再看 `#/result/garbage421`，文本仍是 61（`api.result` 404 后未重置 store）。证据 `browser2.json` result_garbage。

8. 【P1】/me/today 没有「今天」：`main.py:167-193` 全函数无日期比较，`recent_points(...)` 只看条数（`services.py:183-203` 无 `created_at>=`）；40 天前测一次即被当「今天」。且 trend 日期标签用 UTC（`main.py:209` `created_at.strftime`）而分组用用户时区（`services.py:154-180`）：实测 tz=Pacific/Kiritimati 仍归 2026-12-14。

9. 【P1】趋势是「条数窗」且前后端口径不符：前端发 `range=`（`api.js:121`），后端只认 `days`（`main.py:207`）→ 实测 `GET /me/trend?range=30` 回 `{"range":7}`；屏上却写死「最近三十天 · N 次测量」（`views/trend.js:80`）。`days=30` 也只是保留 30 个点。

10. 【P1】DELETE /me 删不干净：实测删账号后 `GET /share/gHnD7OxJzJJ9` 仍 200 返回 `{"index":45,"status":"糊","date":"2026-12-14"}`；`routers/me.py:148-163` 只删 6 表，漏 share_card/ai_event/experiment_assignment，却回「本机之外没有副本」的 note（me.py:163）。

11. 【P1】/me/export 不完整：实测 keys=`[calc_ver,covariates,exported_at,note,scores,sessions,settings,spec_versions,trials,user]`，user 仅 created_at/tz/user_id——缺 consent_at（库里已有 `2026-12-14T11:07:26Z`）、share_card、ai_event、ab 分组。

12. 【P1】训练分数进了导出：train 会话结算写快照（实测 export `scores`=3，reports `measured_sessions`=2）；today/trend 因 `kind=="measure"` 未变（红线守住），但数据层不区分 kind（`services.py:117-138`）。

13. 【P1】会话接口零鉴权：`GET /sessions/{id}`、`/sessions/{id}/result` 不校验归属（`main.py:97-107,196-202`）；实测 B 的 key 读到 A 的完整 `sequence`（答案）+ seed + index/dp。

14. 【P1】管理接口零鉴权：`GET/POST /admin/modules` 只查 8 字符 anon_key（`me.py:283-308`）；实测 `POST /admin/modules?code=evidence&on=false&anon_key=abcdefgh` → 200 全局关掉依据页（已恢复）；`/admin/ai/health`、`/ab/analyze` 同样开放。

15. 【P1】分享卡可伪造、无测量可发 100：`share.py:25-35` 全采信客户端 index/status/date；实测 POST `{"index":100,"status":"透","date":"2027-01-01"}` → `GET /s/{slug}` 回「100 · 透 · 2027-01-01」。

16. 【P2】运行时拼接文案（gate_copy 扫不到的「新编文案」清单）：`assess.js:82`「第 ${seg} 段 · ${done} / 48 · 暂不出分」（48/3 段写死，实测 `/?fast=1#/assess` 显示「1 / 48、共 3 段」而实际 1 段 12 试次）；`trend.js:80/83/84`「最近三十天 · N 次测量」「今天 · N」「一档」；`index.js:29-30`「NO.—」「余额 0–100 · 上次 N」；`ai.js:74` 拼接 sentences；`mobile.js:18`「比上次高 1」。以上均不在原型语料、且绕过门禁。

17. 【P2】/evidence/:code 深链无效：`/evidence` 与 `/evidence/wm` 渲染文本逐字相同（`browser.json`）。

18. 【P2】部署与身份：前端硬编码 `http://127.0.0.1:8000`（`api.js:7`），`scripts/dev.py:76-105` 的 `/api` 反代形同虚设；CORS 白名单仅 127.0.0.1/localhost:8011+3080（`settings.py:25-30`），实测 Origin `192.168.1.5:8011`→400（/m 手机屏无法局域网验证），`allow_methods=["*"]`（`main.py:48`）；身份只有 anon_key，`ensure_user` 任何 ≥8 字符都建号（`services.py:27-33`），无 token/轮换/撤销，`GET /me` 还回显 anon_key（`me.py:78`），SettingsIn 无 tz 字段（`me.py:29-33`）。

附：已查无问题项——①各屏底图 `assets/bg/*.webp` 与设计稿 PNG 逐像素同源但**未烘入任何示例数字/折线**（02-today 数字区亮像素=0，03-trend 图表区饱和像素=0）；②`/train/nback` 跑完 `/me/today`、`/me/trend` 分数不变（训练不进分数成立）；③`day_first()` 在 `/me/today`、`/me/trend`、`/me/reports` 三处复用同一函数；④数据库无 streak/连续字段，产品代码无 streak 字段（仅 `docs/web/app.js` 旧原型有 `streak()`）；⑤15 条路由均可渲染、前进后退正常（`history` back→#/trend、back→#/today、forward→#/trend）；⑥`/me/today` 在接口失败时返回 null 而非演示值（`api.js:103-109`）。
