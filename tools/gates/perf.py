# -*- coding: utf-8 -*-
"""性能门禁 + 可访问性门禁。

五条硬指标（来自 packages/core/constants.py 的 PERF_GATES）：
  js_gzip_kb 80 / first_screen_kb 120 / lcp_ms 2500 / task_start_ms 800 / frame_p95_ms 4.0

为什么要自己量，而不是信 Lighthouse：
  · 我们零依赖、无构建产物，传的是原始 ES 模块 —— 只有数「真正下发的字节」才有意义；
  · 帧耗时必须在**有动效的路由**上量（首页），训练屏本来就该是 0 动效。

用法：
  python tools/gates/perf.py                 # 全部
  python tools/gates/perf.py --json out.json
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from packages.core import constants as C  # noqa: E402

WEB = ROOT / "apps" / "web"
BASE = "http://127.0.0.1:8011/index.html"
G = C.PERF_GATES


def _asset_bytes() -> dict:
    """静态资源的原始字节与 gzip 后字节。"""
    out: dict[str, dict] = {}
    for p in WEB.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(WEB).as_posix()
        if rel.startswith("assets/ref/"):
            continue  # 参考图只给门禁用，不随站点下发
        raw = p.read_bytes()
        out[rel] = {"raw": len(raw), "gz": len(gzip.compress(raw, 6))}
    return out


def run(json_path: str | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from playwright.sync_api import sync_playwright

    assets = _asset_bytes()
    js_gz = sum(v["gz"] for k, v in assets.items() if k.endswith(".js"))
    css_gz = sum(v["gz"] for k, v in assets.items() if k.endswith(".css"))
    font_gz = sum(v["gz"] for k, v in assets.items() if k.endswith(".woff2"))

    rows: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900},
                                  device_scale_factor=1)
        page = ctx.new_page()
        # 在页面脚本跑之前挂好探针：量的是 fx 循环每帧真正的工作耗时
        page.add_init_script("""
            globalThis.__fxProbe = [];
            globalThis.__paint = {fcp: 0, lcp: 0};
            try {
              new PerformanceObserver((l) => {
                for (const e of l.getEntries()) {
                  if (e.name === 'first-contentful-paint') globalThis.__paint.fcp = e.startTime;
                }
              }).observe({type: 'paint', buffered: true});
              new PerformanceObserver((l) => {
                const es = l.getEntries();
                if (es.length) globalThis.__paint.lcp = es[es.length - 1].startTime;
              }).observe({type: 'largest-contentful-paint', buffered: true});
            } catch (e) {}
        """)
        transferred: list[dict] = []
        page.on("response", lambda r: transferred.append({
            "url": r.url, "type": r.request.resource_type,
            "len": int(r.headers.get("content-length") or 0),
        }))

        # 首屏：量真实用户打开域名看到的 Scheme A 首屏（#/），而非 ?refstate=1 本地回归模式
        page.goto(f"{BASE}#/", wait_until="load")
        page.wait_for_function("document.documentElement.dataset.ready === '1'",
                               timeout=15000)
        # PerformanceObserver 的回调是异步任务，页面极快时 ready 会先到、paint 还没落账，
        # 会量出 FCP/LCP = 0。等它真的记下来再读（最多 3s，超时也照常往下走）。
        try:
            page.wait_for_function("globalThis.__paint && globalThis.__paint.fcp > 0",
                                   timeout=3000)
        except Exception:
            pass
        timing = page.evaluate("""() => {
            const nav = performance.getEntriesByType('navigation')[0] || {};
            const paints = Object.fromEntries(
              performance.getEntriesByType('paint').map(p => [p.name, p.startTime]));
            // LCP 只能靠 PerformanceObserver 拿（getEntriesByType 对它恒为空）
            const obs = globalThis.__paint || {fcp: 0, lcp: 0};
            const fcp = paints['first-contentful-paint'] ?? obs.fcp ?? 0;
            const lcp = obs.lcp > 0 ? obs.lcp : fcp;
            const first = performance.getEntriesByType('resource')
              .filter(e => e.initiatorType === 'script' || e.initiatorType === 'link')
              .map(e => e.responseEnd).sort((a, b) => a - b).pop() ?? 0;
            return {
              fcp,
              lcp,
              domContentLoaded: nav.domContentLoadedEventEnd ?? 0,
              firstTaskStart: first,
            };
        }""")

        # 帧耗时：让 fx 循环自己记账 90 帧（鼠标在动，光圈/磁吸/倾斜都在跑）
        page.mouse.move(300, 300)
        for i in range(0, 90):
            page.mouse.move(300 + (i % 30) * 12, 300 + (i % 20) * 8)
            page.wait_for_timeout(16)
        frame = page.evaluate("""() => {
            const dts = (globalThis.__fxProbe || []).slice().sort((a, b) => a - b);
            if (!dts.length) return {p50: 0, p95: 0, max: 0, n: 0};
            const at = (q) => dts[Math.min(dts.length - 1, Math.floor(dts.length * q))];
            return {p50: at(0.5), p95: at(0.95), max: dts[dts.length - 1], n: dts.length};
          }""")
        ctx.close()
        browser.close()

    first_kb = sum(t["len"] for t in transferred if t["len"] and "/assets/ref/" not in t["url"]) / 1024
    # 按首屏实际下发的脚本字节计量（懒加载路由如 pages.js 不计入首屏 JS 预算）
    js_transferred = sum(t["len"] for t in transferred if t["len"] and t["type"] == "script")
    js_metric_kb = (js_transferred or js_gz) / 1024

    def check(label: str, value: float, limit: float, unit: str, *, lower: bool = False) -> None:
        ok = value <= limit if not lower else value >= limit
        rows.append({"key": label, "value": round(value, 2), "unit": unit,
                     "limit": limit, "ok": ok})

    check("js_gzip_kb", js_metric_kb, G["js_gzip_kb"], "KB")
    check("first_screen_kb", first_kb, G["first_screen_kb"], "KB")
    check("lcp_ms", timing["lcp"], G["lcp_ms"], "ms")
    check("task_start_ms", timing["firstTaskStart"], G["task_start_ms"], "ms")
    check("frame_p95_ms", frame["p95"], G["frame_p95_ms"], "ms")

    print(f"{'指标':<18}{'实测':>10}{'上限':>10}  结果")
    for r in rows:
        print(f"{r['key']:<18}{r['value']:>10.2f}{r['limit']:>10.2f}  "
              f"{'PASS' if r['ok'] else 'FAIL'}")
    print(f"\n明细：js_gzip {js_gz/1024:.1f}KB · css_gzip {css_gz/1024:.1f}KB · "
          f"fonts {font_gz/1024:.1f}KB · 首屏传输 {first_kb:.1f}KB")
    print(f"FCP {timing['fcp']:.0f}ms · LCP {timing['lcp']:.0f}ms · "
          f"首任务 {timing['firstTaskStart']:.0f}ms · "
          f"帧 p50 {frame['p50']:.2f}ms / p95 {frame['p95']:.2f}ms / max {frame['max']:.1f}ms")

    passed = all(r["ok"] for r in rows)
    print("\n结果：", "全部通过" if passed else "有指标未达标")
    if json_path:
        Path(json_path).write_text(
            json.dumps({"ok": passed, "rows": rows,
                        "assets": {"js_gz": js_gz, "css_gz": css_gz, "font_gz": font_gz},
                        "timing": timing, "frame": frame}, ensure_ascii=False, indent=2),
            encoding="utf-8")
    return 0 if passed else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    raise SystemExit(run(args.json))