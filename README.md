# 健脑房 · Brain Gym

每天两分半，用轻量化分脑区训练看清此刻脑力状态、段位排名与对症策略。

## 核心能力

- **每日三关连闯（约 2.5 分钟）**：依次完成「记图形（工作记忆）→ 看箭头（抗干扰）→ 认颜色（冲动抑制）」，自动生成综合段位、全站百分位与专属策略复盘。
- **六大脑区单练**：涵盖 `记图形`、`看箭头`、`切规则`、`深呼吸`、`认颜色`、`连连看`，支持简单 / 普通 / 困难三档难度与服务端权威验算。
- **实时榜单与 30 天趋势**：支持总榜与 6 大分游戏榜、难度分层常模换算、自定义匿名昵称及 30 天状态波动曲线。
- **对症策略与脑力顾问**：纯无字交互式六大脑区皮层图谱、结合错题与冲动代价的日常策略建议，内置认知科学知识库并支持自带大模型 API（BYOK）。
- **日光暖纸 × 光学玻璃微交互**：零构建原生 ESM 前端，搭载「棱镜光滴」7 态光标、悬停显名、1 秒宽容下拉菜单、暖光聚光灯、四向滚动渐显、克制微倾卡与弹性磁吸按钮。

## 快速启动

需要 Python 3.11+（前端为零依赖原生 ESM，无需 `npm` 构建）。

### Windows 一键启动

双击根目录 [start.bat](./start.bat)，自动清理旧端口并打开 `http://127.0.0.1:8011/index.html#/`。

### 手动启动

```bash
# 1. 启动后端 API（默认 8000）
PYTHONPATH=packages uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000

# 2. 启动前端静态服务与 /api 反向代理（默认 8011）
python scripts/dev.py --port 8011 --api 8000
```

浏览器访问 `http://127.0.0.1:8011/index.html#/`。

## 项目结构

```text
apps/
  web/            零依赖原生 ESM 前端（views / fx / runtime / styles / assets）
  api/            FastAPI + SQLAlchemy 后端（计分验算 / 榜单 / 策略 / BYOK 代理）
packages/core/    核心评分常量、PCG32 种子与趋势统计逻辑
kb/db/            轻量认知科学知识库索引（kb_meta.sqlite3）
scripts/          本地开发代理与辅助脚本
deploy/           Nginx 生产部署配置示例
docs/             设计规范与各版本实机验收记录
start.bat         Windows 一键启动脚本
```

## 测试

```bash
PYTHONPATH=packages:apps/api pytest -q apps/api/tests
```
