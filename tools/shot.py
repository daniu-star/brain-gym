# -*- coding: utf-8 -*-
"""渲染冒烟：打开页面、收集 console 错误、截图。

用法：python tools/shot.py [url] [out.png] [--w 1440] [--h 900]
"""
from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8011/"
    out = sys.argv[2] if len(sys.argv) > 2 else "C:/tmp/v20/shot.png"
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 1440
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 900

    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        pg.goto(url, wait_until="networkidle", timeout=30000)
        pg.wait_for_timeout(600)
        pg.screenshot(path=out)
        # 关键元素存在性
        for sel in ("#main", ".today__index", ".today__panel", ".today__cta", ".today__foot"):
            n = pg.locator(sel).count()
            print(f"{sel:20s} {n}")
        b.close()

    sys.stdout.reconfigure(encoding="utf-8")
    print("errors:", len(errors))
    for e in errors[:20]:
        print("  ", e)
    print("shot:", out)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
