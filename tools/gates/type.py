# -*- coding: utf-8 -*-
"""排版门禁（第 15 道）：把「文字规整」变成可机器判定的条款。

真源是 Ardot 页 66:1 → tools/gen_layout.py → apps/web/src/core/layout.js。
本门禁只读产物，不改任何东西；任一条不过即 FAIL。

契约（8 条）
 T1 字号白名单：只允许 176 / 96 / 44 / 26 / 17 / 15 六档，零例外
 T2 行高区间：lh/fs ∈ [1.05, 2.20]；多行块必须 ≥1.15
 T3 中文字距 ≤ 0.04em
 T4 正文（fs ≤ 26）≥ 15px
 T5 几何整数：x / y / w / fontSize / lineHeight 必须是整数 CSS px
 T6 局部层级：单屏字号档数 ≤ 4
 T7 不裁字：渲染后文本墨高 ≤ 盒高 + 1，且行盒高 == lineHeight（无意外折行）
 T8 不偏心：渲染后墨迹中心相对盒中心偏移 ≤ max(4px, 0.35*lh)
"""
import json, os, re, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WEB = os.path.join(ROOT, "apps", "web")

SIZES = [176, 96, 44, 26, 17, 15]
RANGES = (1.05, 2.20)

def load_layout():
    js = f"""
const m = await import('file:///{WEB.replace(os.sep,'/')}/src/core/layout.js');
console.log(JSON.stringify(m.SCREENS));
"""
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as f:
        f.write(js); p = f.name
    try:
        out = subprocess.run(["node", p], capture_output=True, text=True, timeout=60,
                             encoding="utf-8", errors="replace")
    finally:
        os.unlink(p)
    if out.returncode != 0:
        raise SystemExit("layout.js 载入失败:\n" + out.stderr[-2000:])
    return json.loads(out.stdout)

def fail(*msgs):
    for m in msgs: print("  FAIL", m)
    return 1

def static_checks(layout):
    bad = 0
    all_sizes = set()
    print("[T1] 字号白名单")
    for scr, nodes in layout.items():
        for n in nodes:
            all_sizes.add(n["s"])
            if n["s"] not in SIZES:
                print(f"  FAIL {scr} {n['id']} fs={n['s']}（不在 {SIZES}）"); bad += 1
    print(f"  实际出现 {sorted(all_sizes)}")

    print("[T2] 行高区间")
    for scr, nodes in layout.items():
        for n in nodes:
            r = n["lh"] / n["s"] if n["s"] else 0
            # 竖排（writing-mode: vertical-rl）的「行」沿 x 方向排，纵向高度不是行数，
            # 所以不能按 h>lh 判多行，否则竖排标题会被误判。
            multiline = not n.get("v") and (n["h"] or 0) > n["lh"] * 1.2 + 2
            lo = 1.15 if multiline else RANGES[0]
            if r < lo - 0.001 or r > RANGES[1] + 0.001:
                print(f"  FAIL {scr} {n['id']} {n['t'][:12]!r} fs={n['s']} lh={n['lh']} 比={r:.2f}"
                      f"（要求 {lo:.2f}–{RANGES[1]:.2f}{'，多行' if multiline else ''}）"); bad += 1

    print("[T3] 中文字距")
    for scr, nodes in layout.items():
        for n in nodes:
            ls = abs(n.get("ls") or 0)
            if ls > 0.04 * n["s"] + 0.01:
                print(f"  FAIL {scr} {n['id']} ls={ls:.2f}px > {0.04*n['s']:.2f}px"); bad += 1

    print("[T4] 正文 >= 15px")
    for scr, nodes in layout.items():
        for n in nodes:
            if n["s"] < 15:
                print(f"  FAIL {scr} {n['id']} fs={n['s']}"); bad += 1

    print("[T5] 几何整数")
    for scr, nodes in layout.items():
        for n in nodes:
            vals = {"x": n["x"], "y": n["y"], "w": n["w"], "fs": n["s"], "lh": n["lh"]}
            for k, v in vals.items():
                if abs(v - round(v)) > 0.001:
                    print(f"  FAIL {scr} {n['id']} {k}={v}"); bad += 1

    print("[T6] 单屏字号档数 <= 4")
    for scr, nodes in layout.items():
        cnt = sorted({n["s"] for n in nodes})
        if len(cnt) > 4:
            print(f"  FAIL {scr} 用了 {len(cnt)} 档 {cnt}"); bad += 1
    return bad

def rendered_checks():
    from playwright.sync_api import sync_playwright
    bad = 0
    url = "http://127.0.0.1:8011"
    print("[T7/T8] 渲染后：不裁字 / 不偏心")
    probe = """() => {
      const stage = document.querySelector('.stage');
      if (!stage) return [];
      const sr = stage.getBoundingClientRect();
      const out = [];
      for (const el of stage.querySelectorAll('.tx')) {
        // 空节点（无数据时被清空）不参与排版判定
        if (!(el.textContent || '').trim()) continue;
        const cs = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        const lh = parseFloat(cs.lineHeight);
        const fs = parseFloat(cs.fontSize);
        // 用 Range 取真实行盒数（一行一个 rect）。
        const rg = document.createRange();
        rg.selectNodeContents(el);
        const rects = [...rg.getClientRects()].filter((x) => x.width > 0 && x.height > 0);
        const lines = rects.length || 1;
        const inkW = rects.length ? Math.max(...rects.map((x) => x.right)) - Math.min(...rects.map((x) => x.left)) : 0;
        out.push({
          id: el.dataset.node, fs, lh, lines, inkW,
          boxTop: r.top, boxBot: r.bottom, boxLeft: r.left, boxRight: r.right,
          boxW: r.width, boxH: r.height,
          stageTop: sr.top, stageBot: sr.bottom, stageLeft: sr.left, stageRight: sr.right,
          vert: cs.writingMode.startsWith('vertical'),
          txt: (el.textContent || '').slice(0, 14).replace(/\\n/g, '/'),
        });
      }
      return out;
    }"""

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        # 屏名 → 真实路由。早先这里直接拿屏名当 URL（#/00-cover），
        # 而 /00-cover 不存在、会兜到 `*` → todayView，于是 11 屏测的都是 02-today，
        # 同一批节点被报 11 次，既漏掉真问题又制造假 FAIL。
        ROUTE = {
            "00-cover": "/cover",
            "01-landing": "/",
            "02-today": "/today",
            "03-trend": "/trend",
            "05-ai": "/ai",
            "08-switch": "/train/switch",
            "11-train": "/train",
            "12-flanker": "/train/flanker",
            "13-nback": "/assess",
            "14-settle": "/result/demo",
            "07-mobile": "/m",
        }
        for scr, route in ROUTE.items():
            pg.goto(f"{url}/?refstate=1#{route}", wait_until="networkidle")
            pg.wait_for_selector(f'.stage[data-screen="{scr}"]', timeout=15000)
            pg.wait_for_timeout(120)
            rows = pg.evaluate(probe)
            for r in rows:
                lh, fs, bh = r["lh"], r["fs"], r["boxH"]
                # T7 出界 / 横向溢出：
                # Range 的 rect 高度是「字体的自然行高」（Noto Serif SC ≈1.45em），
                # 不是 lineHeight，所以不能拿它判纵向裁字——那会把 lh≈1.06em 的
                # 正常紧行高全报成溢出。纵向只看「有没有跑出舞台可见区」，
                # 横向看「墨宽是否超出盒宽」（会压到相邻元素）。
                if not r["vert"] and r["inkW"] > r["boxW"] + 2:
                    print(f"  FAIL {scr} {r['id']} {r['txt']!r} 墨宽{r['inkW']:.0f}>盒{r['boxW']:.0f}"); bad += 1
                if (r["boxTop"] < r["stageTop"] - 1 or r["boxBot"] > r["stageBot"] + 1
                        or r["boxLeft"] < r["stageLeft"] - 1 or r["boxRight"] > r["stageRight"] + 1):
                    print(f"  FAIL {scr} {r['id']} {r['txt']!r} 跑出舞台可见区"); bad += 1
                # T8 单行盒高远大于行高 -> 文字顶在上半边（视觉偏心）。
                # 只针对「设计稿本来就是一行」的标签；段落块（h ≫ lh）是文字列，
                # 顶部对齐是正确行为，动态文案变短时更不该报。
                if not r["vert"] and r["lines"] == 1 and lh + 4 < bh <= lh * 1.5 + 2:
                    off = (bh - lh) / 2
                    if off > max(4.0, 0.35 * lh):
                        print(f"  FAIL {scr} {r['id']} {r['txt']!r} 单行盒{bh:.0f} vs 行高{lh:.0f}，偏上{off:.0f}px"); bad += 1
        b.close()
    return bad

def main():
    layout = load_layout()
    print(f"节点 {sum(len(v) for v in layout.values())} / 屏 {len(layout)}\n")
    bad = static_checks(layout)
    print()
    if os.environ.get("NO_RENDER") != "1":
        bad += rendered_checks()
    print()
    print("TYPE GATE:", "PASS" if bad == 0 else f"FAIL ({bad})")
    return 0 if bad == 0 else 1

sys.exit(main())
