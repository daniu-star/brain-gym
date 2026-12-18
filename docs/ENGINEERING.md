# 回神 Resnap · 工程运行手册

这份文档只写「怎么跑、怎么验、坏了先看哪」。
设计真源是 Ardot 页 `66:1`（300 个可编辑文字节点），产品真源是 `docs/评审交接-回神Resnap-v1.md`。

## 1. 起服务

```bash
# 终端 A：静态站（8011）+ 反代 /api → 8000
python scripts/dev.py --port 8011 --api 8000

# 终端 B：接口
cd apps/api && python run.py --port 8000
```

打开 `http://127.0.0.1:8011/index.html#/today`。

**改完后端必须重启**：uvicorn 不自动重载，端口被旧进程占着时会跑老代码。

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

## 2. 门禁（提交前跑一遍）

| 命令 | 验什么 | 当前 |
|---|---|---|
| `cd apps/api && python -m pytest -q` | 判分金标准 + 接口契约 + 智能体 + A/B + 指标口径 | 64 passed |
| `python tools/gates/visual.py all` | 11 屏对设计稿（拆成底图差 + 排版差） | 11 PASS |
| `python tools/gates/layout.py "<完整URL>"` | 压字 / 真裁切 / 出界 | 0 硬问题 |
| `python tools/gates/perf.py` | 五条性能预算 | 全 PASS |
| `python tools/gates/fx.py` | 光标与六件效果 | 全绿 |
| `python tools/gate_copy.py` | 300 条文案踩红线 | 全绿 |
| `python tools/smoke_all.py` | 10 条端到端冒烟 | 10/10 |
| `python tools/e2e_train.py` | 训练三条红线 | 全绿 |
| `python tools/e2e_integration.py` | 页面值与接口值交叉对账（18 项，含断网降级） | 全绿 |
| `python tools/gates/ai_health.py` | AI 失败率**记账口径**（不是数值好不好看） | 全绿 |
| `python tools/gates/chart_rules.py` | 折线画法：0/1/2 点不画线，≥3 点才连线 | 4/4 |
| `python tools/gates/a11y.py` | 对比度（正文 4.5 / 大字 3.0）+ 触控命中区 + 焦点可见 | 全绿 |

### 两个容易误判的地方

- **视觉门禁拆成两个数**：`底图差`（>3.5 = 底图拿错或没加载）、`排版差`（>1.5 = 字的位置/字号/颜色不对）。只看总和会被底图噪声盖住真问题。
- **`layout.py` 只认完整 URL**；传 `all` 或 `#/today` 会直接 `Cannot navigate to invalid URL`。
- **`ai_health.py` 测的是口径，不是指标**：失败率很容易做假（分母塞进「没配 key」就永远超标，只算成功就永远为 0）。它用三个新身份验证三件事——校验不过的算一次失败、没配 key 的不进分母、一过一不过等于 0.5；并验证样本 <20 时**不报警**（避免单条异常就误判红线）。
- **`a11y.py` 的两处非显然做法**：① 焦点检查必须用**真实 Tab 键**走（`page.keyboard.press("Tab")`）——程序性 `el.focus()` 在 Chromium 里不匹配 `:focus-visible`，会误报满屏；② 触控命中区用 `elementFromPoint` **从中心向外逐像素探测**，不能量可见盒——导航/链接靠透明 `::after` 把命中区撑到 44px（按钮）与 24px（纯文字链接，WCAG 2.2 SC 2.5.8），可见盒仍是原尺寸。

### 2.0.1 看板页与文档页是两套布局根

`#app` 默认 `position: fixed; overflow: hidden`（看板页正好铺满 1440×900，不滚动）。`/report` `/settings` `/consent` 这类文档页会比视口高，所以 `apps/web/src/router.js` 挂载时给 `#app` 打 `data-layout="board|doc"`，`base.css` 里 `#app[data-layout="doc"]` 切回正常文档流并允许滚动。**新增页面时如果忘了这一步，底部内容会被 `overflow:hidden` 掐掉——而且 `document.documentElement.scrollHeight` 也停在 900，看起来「没超」，实则看不见。**

## 2.1 三条「不许拿示例冒充数据」的实现点

设计稿里带着示例数据（余额 57、状态词「发闷」、一段示例解读、一条示例走势线）。这些只能在**视觉回归**时出现，其他任何时候都不许上屏：

| 位置 | 做法 |
|---|---|
| 主页大数字 | 没测过 → `—`；接口挂了 → 也返回「未知」显示 `—`（`api.today()` 的 catch **不回落** `DEMO.today`） |
| 趋势折线 | **两点不连线**（`chart.js` 只在 ≥3 点时画线；两点必成一条「趋势」，但那只是两次测量的差值）＋ 底图里的示例线已擦掉（`tools/erase_trend.py` 的「细亮脊 + 膨胀遮罩 + 余弦插值」）；示例路径只在 `?refstate=1` 由 `chart.js` 画出 |
| AI 解读 | 事实包为空时 `services_ai.propose()` **必须返回非空**兜底句，否则前端会把设计稿那段示例解读留在屏上 |
| 回归模式 | 只认 `?refstate=1` 与 `DEMO.today`，且 `tools/gates/visual.py` 是唯一使用者 |

## 2.2 指标口径：一个点 = 一天

趋势屏图例的原话是「一个点是 1 次测量，不是 1 天。一天量两次，只取第一次。」这句话不是文案修饰，是**计算口径**：

| 规则 | 落点 |
|---|---|
| 同一天多次测量，只取**当天第一次** | `services.day_first()`，`recent_points()` 内调用 |
| C 级（中途断过）**不进**趋势、不进主页 | `recent_points()` 查询后 `if r.quality != "C"` |
| 主页「今天」与趋势最后一点**必须同源** | `main.py:my_today()` 走 `svc.recent_points(db, user.id, 7)`，不再自建查询 |
| 报告里「测了几次」按**会话**，「有效天数」按**天** | `routers/me.py:report()` 返回 `measured_sessions` / `valid_days` 两个数 |

**为什么必须同源**：早先三处各写一套查询，同一天测两次会出现「主页显示第二次的 21、趋势最后一个点是第一次的 83」——同一份数据两个答案。测试锁在 `test_trend_one_point_per_day`、`test_report_counts_sessions_but_series_counts_days`。

## 2.3 知情同意与分享预览

- `#/consent` 是**守卫页**：没点过「知道了，开始」的人，任何非 `/share/*` 路由都会先被弹到这里。
  同意状态存 `localStorage.resnap.consent`，同时 `POST /me/consent` 记一个时间戳（不记同意了哪版文案）。
  门禁/截图脚本会先 `add_init_script("localStorage.setItem('resnap.consent','1')")`，否则会被弹到同意页。
  `?refstate=1` / `?debug=1` 直接放行（回归模式不需要同意页）。
- 分享卡有三个入口，**别混**：
  - `#/share/<slug>` 应用内页（只显示余额 / 状态词 / 日期 + 一句底线）
  - `/s/<slug>` 爬虫可见落地页（`meta og:image` 指向下面的图）——SPA 的 `#` 后面不会被服务器看到，所以必须另有一个真 URL
  - `/og/share/<slug>` 1200×630 预览图（SVG，不引位图依赖）
  `/s/` 与 `/og/` 由 `scripts/dev.py` 反代到 API；生产环境把它俩也交给同一个反代即可。

## 3. 改设计稿之后要重跑什么

```bash
python tools/gen_layout.py      # Ardot 页 66:1 → src/core/layout.js
python tools/gen_bg.py          # 各屏底图 → assets/bg/*.webp（BG_Q 可调）
python tools/gen_ref.py         # 整板导出 → assets/ref/*.png（视觉门禁基准）
python tools/subset_fonts.py    # 文案变了要重裁字体子集
```

`layout.js` / `evidence-layout.js` **不要手改** —— 手改漏一个 `}` 就整页白屏，而且会和设计稿脱钩。

## 4. 目录

```
apps/web/         零依赖 ESM 前端（无 React、无构建）
  src/core/       layout.js（设计稿坐标）、scoring.js（与 Python 逐位一致）、content.js
  src/views/      每屏一个薄视图，只覆盖「会变的字」
  src/runtime/    nback / flanker / switch 三个游戏运行时
  src/fx/         光标 + 六件效果（单 rAF、单指针缓存）
  assets/bg/      从 Ardot 帧导出的无字底图；assets/ref/ 是门禁基准，不下发
apps/api/         FastAPI + SQLAlchemy（SQLite 开发 / PG16 生产）
packages/core/    Python 单一真源：constants / scoring / prng / abtest
kb/               知识库（检索 + 事实包 + MCP server）
skills/           三个可复用技能：screens-qa / copy-gate / train-audit
tools/            生成器与门禁
```

## 5. 三条不能碰的线

1. **训练不进分数**：训练会话 `kind="train"`，所有统计查询都过滤 `kind == "measure"`。
2. **训练零正反馈**：没有对错提示、连击、音效；`countTrainingFeedback()` 恒为 0。
3. **模型不产生数字**：所有数字来自 `/me/ai/facts`，句子里的数字不在白名单就整段丢弃，回落规则文案。

## 6. 智能体与实验

```bash
POST /me/ai/facts    # 事实包（唯一允许模型使用的事实）
POST /me/ai/check    # 逐句校验，不过就回落规则文案
GET  /ab/experiments # 实验台账
POST /ab/assign      # 稳定分桶（服务端算，客户端换不了组）
```

BYOK：打开 `?debug=1` 会浮出配置面板，key 只存在本机 localStorage，不发服务端。
`fx.density` 的 `quiet` 臂会关掉聚光灯与磁吸 —— 它们最吃 GPU、也最容易被嫌吵。

## 6.1 移动端

窄屏（`max-width: 760px`）下 `/` 与 `/today` 落到手机画板（`07-mobile`，390×844），
其余看板屏仍按 1440 宽等比缩放并允许纵向滚动。两条容易踩的：

- `transform: scale()` 不参与布局。看板缩到 390 时文档仍会被撑到 1440 → 必须用 `.vp`
  包裹层把布局尺寸写成「设计尺寸 × scale」，否则横向滚动条永远在。
- 手机画板 844 高，在 `#app[data-layout=doc]` 之外会被 `overflow: hidden` 切掉底栏。

门禁：`python tools/gates/mobile.py`（WebKit + iPhone 13 参数，15 项）。

## 7. 已知技术债

- `03-trend` 的折线历史上是烘焙在底图里的，现已擦除并改由 `chart.js` 画真线；
  但「两点连线的斜率」仍受 `MDC 4.4` 口径影响，图上不做任何插值。
- AI 失败率已落库（`ai_event`）并有门禁（`tools/gates/ai_health.py`）；
  但它测的是**记账口径**，不是线上真实失败率——真实失败率要有生产流量才算得出。
- 实验已有 OF 序贯边界（`abtest.sequential_boundary`），但还没有「自动停实验」的调度器。
- 死代码会吃掉性能预算：本轮 `content.js`（已被 `layout.js` 取代）与 `fx/a11y-tune.js`
  （运行时补偿色方案已废弃）两个模块合计 10KB gzip，删掉后 `js_gzip` 才从 80.4KB 降到 70.3KB。
  **删方案时记得删文件，门禁只量最终体积。**