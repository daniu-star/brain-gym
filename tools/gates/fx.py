# -*- coding: utf-8 -*-
"""门禁：交互效果层（光标 / 显名 / 菜单 / 聚光灯 / 渐显 / 倾斜 / 磁吸）。

F1 光标层挂载 + html 让出系统光标
F2 全站只有一个 rAF 循环（跨路由 count 不变）
F3 训练路由不注入
F4 prefers-reduced-motion 不注入
F5 触屏不注入
F6 悬停显名出现 / 移开隐退
F7 磁吸位移 / 移开归零
F8 倾斜 transform 含 perspective
F9 聚光灯 data-on
"""
from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8011"
fails: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
    if not ok:
        fails.append(name)


def ready(pg) -> None:
    pg.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=20000)
    pg.wait_for_timeout(300)


def main() -> int:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        errs: list[str] = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"{BASE}/index.html?refstate=1#/today", wait_until="load")
        ready(pg)

        check("F1 光标层挂载",
              pg.evaluate("!!document.querySelector('.fx-cursor')")
              and pg.evaluate("document.documentElement.classList.contains('fx-cursor-on')"))

        n1 = pg.evaluate("() => window.__resnapFx?.count?.()")
        check("F2 单例循环（初始）", isinstance(n1, int) and n1 >= 4, f"count={n1}")

        nav = pg.locator('[data-node="66:31"]')
        nav.hover()
        pg.wait_for_timeout(450)
        label = pg.evaluate("() => ({ on: document.querySelector('.fx-label')?.dataset.on, t: document.querySelector('.fx-label')?.textContent })")
        check("F6 悬停显名", label.get("on") == "1", str(label.get("t")))
        check("F9 聚光灯亮起", pg.evaluate("() => document.querySelector('.fx-spot')?.dataset.on") == "true")

        pg.mouse.move(12, 12)
        pg.wait_for_timeout(400)
        check("F6b 移开隐退", pg.evaluate("() => document.querySelector('.fx-label')?.dataset.on") != "1")

        pg.locator('[data-node="66:64"]').hover()
        pg.wait_for_timeout(600)
        tf = pg.evaluate("() => document.querySelector('[data-node=\"66:64\"]')?.style.transform || ''")
        check("F8 倾斜生效", "perspective" in tf, tf[:56])

        box = pg.locator('[data-node="66:65"]').bounding_box()
        check("CTA 可定位", bool(box))
        if box:
            cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            pg.mouse.move(cx + 10, cy + 10)
            pg.wait_for_timeout(700)
            mg = pg.evaluate("() => document.querySelector('[data-node=\"66:65\"]')?.style.transform || ''")
            check("F7 磁吸位移", "translate3d" in mg, mg[:56])
            pg.mouse.move(6, 6)
            pg.wait_for_timeout(1000)
            mg2 = pg.evaluate("() => document.querySelector('[data-node=\"66:65\"]')?.style.transform || ''")
            check("F7b 移开归零", mg2 == "" or "translate3d(0.00px, 0.00px, 0)" == mg2, mg2)

        n2 = pg.evaluate("() => window.__resnapFx?.count?.()")
        pg.evaluate("() => { location.hash = '#/trend'; }")
        pg.wait_for_timeout(500)
        n3 = pg.evaluate("() => window.__resnapFx?.count?.()")
        check("F2b 跨路由不重复挂载", n2 == n3, f"{n2} → {n3}")

        check("无 JS 报错", not errs, "; ".join(errs[:2]))

        pg2 = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg2.add_init_script("localStorage.setItem('resnap.consent','1')")
        pg2.goto(f"{BASE}/index.html#/train", wait_until="load")
        pg2.wait_for_timeout(800)
        check("F3 训练路由不注入", pg2.evaluate("!document.querySelector('.fx-cursor')"))

        ctx4 = b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        pg4 = ctx4.new_page()
        pg4.goto(f"{BASE}/index.html?refstate=1#/today", wait_until="load")
        pg4.wait_for_timeout(800)
        check("F4 reduced-motion 降级", pg4.evaluate("!document.querySelector('.fx-cursor')"))

        ctx5 = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        pg5 = ctx5.new_page()
        pg5.goto(f"{BASE}/index.html?refstate=1#/today", wait_until="load")
        pg5.wait_for_timeout(800)
        check("F5 触屏降级", pg5.evaluate("!document.querySelector('.fx-cursor')"))

        b.close()

    print("\n结果：" + ("全绿" if not fails else f"失败 {len(fails)} 项 → {fails}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())