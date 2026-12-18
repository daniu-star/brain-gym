# -*- coding: utf-8 -*-
"""趋势折线的画法规则（不是像素比对，是「什么时候该画线」）。

三条规则来自产品定义，不是审美：
  1. 0 点：什么都没画（不画网格、不画占位线）。
  2. 1 点：只画一个朱砂点 + 光环，不画线 —— 一个点连不出一条走势。
  3. 2 点：仍然不画线 —— 两点必成一条「趋势」，但那是两次测量之间的差值，
     不是走势；而门槛 4.4 要求连续三次同向才叫「抬了一档」。
  4. ≥3 点：画带子 + 主线 + 逐点记号。

做法：用 route 拦截 /me/trend，喂固定点数，只看 DOM 里有没有 path。
用法：python tools/gates/chart_rules.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = "http://127.0.0.1:8011/index.html"


def _trend(points: list[tuple[str, int]]) -> dict:
    pts = [{"date": d, "index": i, "quality": "A", "status": "透"} for d, i in points]
    delta = (pts[-1]["index"] - pts[-2]["index"]) if len(pts) >= 2 else None
    return {"range": 30, "points": pts, "delta": delta,
            "state": "first" if len(pts) < 2 else ("flat" if delta == 0 else "up")}


CASES = [
    ([], 0, 0, "0 点：不画线也不画点"),
    ([("2026-12-11", 71)], 0, 2, "1 点：只画点"),
    # 圆点计数：最近一点画「朱砂点 + 光环」两个圆，更早的点各一个圆
    ([("2026-12-10", 64), ("2026-12-11", 71)], 0, 3, "2 点：不连线"),
    ([("2026-12-09", 58), ("2026-12-10", 64), ("2026-12-11", 71)], 2, 4, "3 点：连线"),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from playwright.sync_api import sync_playwright

    rows: list[tuple[str, bool, str]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for points, want_path, want_circle, label in CASES:
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            # 知情同意守卫会把人弹到 /consent，门禁里先标记已同意
            page.add_init_script("localStorage.setItem('resnap.consent','1')")
            page.add_init_script(
                "localStorage.setItem('resnap.anon', 'u-chart-gate-0001')")
            body = json.dumps(_trend(points))

            def fulfill(route, _req=None, _b=body):
                # Playwright 会把 (route, request) 一起传进来；第二个参数必须单独接住，
                # 用闭包变量当默认参数会被 request 顶掉，fulfill 就会拿到一个 Request 对象。
                route.fulfill(status=200, content_type="application/json", body=_b)

            page.route("**/me/trend**", fulfill)
            page.goto(f"{WEB}#/trend", wait_until="networkidle")
            page.wait_for_function(
                "document.documentElement.dataset.ready === '1'", timeout=15000)
            page.wait_for_timeout(350)
            paths = page.eval_on_selector_all(".chart svg path", "e => e.length")
            circles = page.eval_on_selector_all(".chart svg circle", "e => e.length")
            ok = paths == want_path and circles == want_circle
            rows.append((label, ok,
                         f"path={paths}（应 {want_path}）circle={circles}（应 {want_circle}）"))
            ctx.close()
        browser.close()

    for label, ok, detail in rows:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label} — {detail}")
    bad = [r for r in rows if not r[1]]
    print("\n结果：", "全绿" if not bad else f"{len(bad)} 项不过")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
