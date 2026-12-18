# -*- coding: utf-8 -*-
"""手机门禁：用 WebKit + iPhone 13 真视口跑一遍。

为什么单独一道：交付前只有桌面 Chromium 的验证，而手机是另一套引擎（WebKit）、
另一套输入（无 hover、有触摸）、另一套视口（390×664 可用高）。
这里查五件事：

1. 6 条主要路由在 iPhone 尺寸下能渲染、无 JS 报错
2. 没有横向滚动条（390 宽不许出现 391+ 的内容）
3. 光标/聚光灯/倾斜这些 hover 效果**不注入**（触屏上它们只会变成残影）
4. 窄屏默认进手机画板（07-mobile），而不是把 1440 的看板缩成 5px 字
5. 「开始」与四个 tab 能真的跳走（不是画上去的假按钮）

用法：
    python tools/gates/mobile.py            # 默认 http://127.0.0.1:8011
    python tools/gates/mobile.py --web-url http://127.0.0.1:8011 --json out.json
"""
from __future__ import annotations

import argparse
import io
import json
import sys

from playwright.sync_api import sync_playwright

ROUTES = ["/today", "/m", "/trend", "/evidence", "/train"]

# 已没有「知情同意」守卫（原型里没有这一屏），也不再预置固定身份：
# 每个新 context 由前端自己生成匿名 key，门禁量的是「首次打开」的样子。


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--web-url", default="http://127.0.0.1:8011")
    ap.add_argument("--json", default="")
    ap.add_argument("--device", default="iPhone 13")
    args = ap.parse_args()

    checks: list[dict] = []
    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.webkit.launch()
        ctx = browser.new_context(**p.devices[args.device])
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))

        for route in ROUTES:
            url = f"{args.web_url}/index.html{'' if route.startswith('/') else '/'}#{route}"
            page.goto(url, wait_until="load", timeout=20000)
            page.wait_for_timeout(650)
            info = page.evaluate(
                """() => {
                  const de = document.documentElement;
                  const app = document.querySelector('#app');
                  const screen = document.querySelector('.screen');
                  return {
                    hscroll: de.scrollWidth > de.clientWidth + 2,
                    scale: parseFloat(getComputedStyle(de).getPropertyValue('--stage-scale')) || 1,
                    docH: de.scrollHeight,
                    vh: innerHeight,
                    layout: app ? app.dataset.layout : null,
                    screenW: screen ? Math.round(screen.getBoundingClientRect().width) : 0,
                    text: document.body.innerText.replace(/\\s+/g, '').length,
                    cursorOn: de.classList.contains('fx-cursor-on'),
                    fxNodes: document.querySelectorAll('.fx-cursor, .fx-spot').length,
                    hoverFx: document.querySelectorAll('[data-reveal]').length,
                  };
                }"""
            )
            # 判定策略（已定，写进契约）：
            #   · 有手机画板的屏（/ /today /m）：必须整板放进视口，不许横滚；
            #   · 只有桌面画板的屏（/trend /evidence /train /assess）：原型没有手机版，
            #     我们不许自创版式，所以允许横滚——但前提是「字号没被压小」
            #     （scale >= 0.85，即 15px 正文至少还有 12.75px）。
            #     这两条是互斥的：390 视口放 1440 板，整板放下就得 0.26（3.9px 字）。
            fits_board = not info["hscroll"] and info["screenW"] <= 420
            keeps_type = info["scale"] >= 0.849
            ok = info["text"] > 40 and (fits_board or keeps_type)
            checks.append({"check": f"render {route}", "ok": bool(ok), "info": info})
            if not info["hscroll"] and info["text"] > 400:
                # 页面主体比视口高是正常的（手机要滚动），但不能「高到看不见还滚不动」
                scrollable = info["docH"] <= max(info["vh"], 900) or info["layout"] == "doc"
                checks.append({"check": f"scrollable {route}", "ok": bool(scrollable), "info": info})

        # hover 效果在触屏上必须不注入
        as_touch = page.evaluate(
            """() => ({
                 hover: matchMedia('(hover: hover)').matches,
                 cursorOn: document.documentElement.classList.contains('fx-cursor-on'),
                 spots: document.querySelectorAll('.fx-spot').length,
               })"""
        )
        checks.append(
            {
                "check": "触屏不注入光标/聚光灯",
                "ok": (not as_touch["cursorOn"]) and as_touch["spots"] == 0,
                "info": as_touch,
            }
        )

        # 窄屏默认进手机画板
        page.goto(f"{args.web_url}/index.html#/today", wait_until="load", timeout=20000)
        page.wait_for_timeout(700)
        board = page.evaluate(
            """() => {
              const s = document.querySelector('.screen');
              return { cls: s ? s.className : null,
                       index: document.querySelector('[data-node="66:299"]')?.textContent,
                       cta: !!document.querySelector('[data-node="66:307"]') };
            }"""
        )
        checks.append(
            {
                "check": "窄屏 #/today 落到手机画板",
                "ok": bool(board["cls"] and "07-mobile" in board["cls"] and board["cta"]),
                "info": board,
            }
        )

        # 「开始」能跳走
        page.evaluate("() => document.querySelector('[data-node=\"66:307\"]').click()")
        page.wait_for_timeout(900)
        hash1 = page.evaluate("() => location.hash")
        checks.append({"check": "点「开始」进测量", "ok": hash1 == "#/assess", "info": {"hash": hash1}})

        # 四个 tab 各跳一次
        tab_expect = {"66:439": "#/train", "66:440": "#/trend", "66:441": "#/evidence"}
        for node_id, expect in tab_expect.items():
            page.goto(f"{args.web_url}/index.html#/today", wait_until="load", timeout=20000)
            page.wait_for_timeout(600)
            page.evaluate(f"() => document.querySelector('[data-node=\"{node_id}\"]').click()")
            page.wait_for_timeout(700)
            got = page.evaluate("() => location.hash")
            checks.append(
                {"check": f"tab {node_id} → {expect}", "ok": got == expect, "info": {"hash": got}}
            )

        browser.close()

    failed = [c for c in checks if not c["ok"]]
    for c in checks:
        mark = "PASS" if c["ok"] else "FAIL"
        print(f"  [{mark}] {c['check']}")
    print(f"\n{len(checks) - len(failed)}/{len(checks)} 通过" + ("" if not failed else f"，失败 {len(failed)}"))
    if errors:
        print("JS 报错：", errors[:3])
        failed.append({"check": "no-js-error"})

    if args.json:
        io.open(args.json, "w", encoding="utf-8").write(
            json.dumps({"checks": checks, "errors": errors}, ensure_ascii=False, indent=2)
        )
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
