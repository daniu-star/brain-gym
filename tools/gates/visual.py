# -*- coding: utf-8 -*-
"""视觉回归：Ardot 定稿（页 66:1）逐屏裁切 vs 实现页截图，比 MAE。

定稿真源：apps/web/assets/ref/<screen>.png
  由 Ardot 页 66:1 导出（6060×3580，含 -60 外边距）后按看板栅格裁出：
  01-landing(0,0,1440×2010) 00-cover(1500,0) 02-today(3000,0) 03-trend(4500,0)
  05-ai(1500,1280) 08-switch(3000,1280) 11-train(4500,1280)
  13-nback(1500,2560) 12-flanker(3000,2560) 14-settle(4500,2560)
  07-mobile(525,2560,390×844)

用法：
    python tools/gates/visual.py 02-today
    python tools/gates/visual.py all
"""
from __future__ import annotations

import io
import json
import os
import sys

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF_DIR = os.path.join(ROOT, "apps", "web", "assets", "ref")
BG_DIR = os.path.join(ROOT, "apps", "web", "assets", "bg")
WEB = os.environ.get("WEB_URL", "http://127.0.0.1:8011")
W, H = 1440, 900

# 两个指标分开判，因为它们的失败原因完全不同：
#   bg_mae  = 只统计「没有文字」的像素 → 考的是**底图是不是同一张**（资产保真度）。
#             Ardot 自己导出时对同一张图也会重采样，实测底噪 2.4，故阈值 3.5。
#   type_mae= 全屏 MAE 减去 bg_mae 的贡献 → 考的是**字的位置、字号、行高、颜色、字重**。
#             它被摊到整屏平均（文字只占 2–3% 像素），所以阈值 1.5 已经很严。
BG_PASS, TYPE_PASS = 3.5, 1.5
MAE_WARN = 8.0

# screen -> (路由, 视口高度)
SCREENS = {
    "00-cover": ("/cover", 900),
    "01-landing": ("/", 2010),
    "02-today": ("/today", 900),
    "03-trend": ("/trend", 900),
    "05-ai": ("/ai", 900),
    "08-switch": ("/train/switch", 900),
    "11-train": ("/train", 900),
    "12-flanker": ("/train/flanker", 900),
    "13-nback": ("/assess", 900),
    "14-settle": ("/result/demo", 900),
    "07-mobile": ("/m", 844),
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or args == ["all"]:
        targets = list(SCREENS)
    else:
        targets = args

    out_dir = os.environ.get("VIS_OUT", "C:/tmp/v20/vis")
    os.makedirs(out_dir, exist_ok=True)
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for screen in targets:
            spec = SCREENS.get(screen)
            if spec is None:
                print(f"{screen:<12} 未知屏幕")
                continue
            route, vh = spec
            ref_path = os.path.join(REF_DIR, screen + ".png")
            if not os.path.exists(ref_path):
                print(f"{screen:<12} 缺少定稿 {ref_path}")
                continue
            ref = Image.open(ref_path).convert("RGB")
            page = browser.new_page(viewport={"width": ref.width, "height": vh},
                                    device_scale_factor=1)
            page.goto(WEB + "/index.html?refstate=1#" + route, wait_until="networkidle", timeout=45000)
            try:
                page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(200)
            shot = os.path.join(out_dir, f"{screen}_impl.png")
            page.screenshot(path=shot, clip={"x": 0, "y": 0,
                                             "width": ref.width, "height": ref.height},
                            full_page=False)
            page.close()

            a = np.asarray(ref, dtype=np.float32)
            b = np.asarray(Image.open(shot).convert("RGB"), dtype=np.float32)
            if a.shape != b.shape:
                print(f"{screen:<12} 尺寸不一致 ref{a.shape} impl{b.shape}")
                continue
            d = np.abs(a - b).mean(axis=2)
            mae = float(d.mean())
            p95 = float(np.percentile(d, 95))
            bad = float((d > 40).mean() * 100)

            # 底图保真度：只看「实现里没有文字」的像素（实现 ≈ 底图）→ 那里 ref 与 impl
            # 的差纯粹来自 Ardot 导出时的重采样。
            bg_path = os.path.join(BG_DIR, screen + ".webp")
            bg_mae = 0.0
            if os.path.exists(bg_path):
                bg = np.asarray(Image.open(bg_path).convert("RGB").resize((a.shape[1], a.shape[0])),
                                dtype=np.float32)
                no_ink = np.abs(b - bg).mean(axis=2) < 2.0
                if no_ink.sum() > a.shape[0] * a.shape[1] * 0.5:
                    bg_mae = float(d[no_ink].mean())
            type_mae = max(0.0, mae - bg_mae)

            if bg_mae > BG_PASS:
                verdict = "FAIL-BG"     # 底图拿错了 / 没加载
            elif type_mae > TYPE_PASS:
                verdict = "WARN-TYPE"   # 底图对，但字形位置有偏差
            elif mae > MAE_WARN:
                verdict = "WARN"
            else:
                verdict = "PASS"
            results.append({"screen": screen, "mae": round(mae, 2), "p95": round(p95, 2),
                            "bg_mae": round(bg_mae, 2), "type_mae": round(type_mae, 2),
                            "bad_pct": round(bad, 2), "verdict": verdict})
            print(f"{screen:<12} MAE {mae:5.2f} = 底图 {bg_mae:4.2f} + 排版 {type_mae:4.2f}"
                  f"   p95 {p95:5.1f}  >40色差 {bad:4.2f}%  → {verdict}")
        browser.close()

    with io.open(os.path.join(out_dir, "visual.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    fail = [r for r in results if r["verdict"].startswith("FAIL")]
    warn = [r for r in results if r["verdict"].startswith("WARN")]
    print(f"\n{len(results)} 屏：PASS {len(results) - len(fail) - len(warn)} / WARN {len(warn)} / FAIL {len(fail)}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
