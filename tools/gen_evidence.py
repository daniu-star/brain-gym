# -*- coding: utf-8 -*-
"""把 `docs/design/v20/out_text/04-evidence.html` 的文字节点抽成前端布局表。

04 屏在 Ardot 里已被用户删除，但这张 HTML 是它的原始设计稿，
产品「依据」页必须与它一字不差 —— 所以从 HTML 取，不从别处编。
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "design" / "v20" / "out_text" / "04-evidence.html"
OUT = ROOT / "apps" / "web" / "src" / "core" / "evidence-layout.js"

EXTRACT = r"""
() => {
  const screen = document.querySelector('.screen');
  const sr = screen.getBoundingClientRect();
  const out = [];
  const walk = (el) => {
    for (const child of el.childNodes) {
      if (child.nodeType === 1) { walk(child); continue; }
      if (child.nodeType !== 3) continue;
      const text = (child.textContent || '').replace(/\s+/g, ' ').trim();
      if (!text) continue;
      const range = document.createRange();
      range.selectNodeContents(child);
      const r = range.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const cs = getComputedStyle(child.parentElement);
      const lines = Math.max(1, Math.round(r.height / (parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.4)));
      out.push({
        t: text,
        x: Math.round((r.left - sr.left) * 100) / 100,
        y: Math.round((r.top - sr.top) * 100) / 100,
        w: Math.round(r.width * 100) / 100,
        h: Math.round(r.height * 100) / 100,
        s: Math.round(parseFloat(cs.fontSize) * 100) / 100,
        lh: Math.round((parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.4) * 100) / 100,
        c: cs.color,
        f: cs.fontFamily.includes('Serif') ? 'serif' : cs.fontFamily.includes('Mono') ? 'mono' : 'sans',
        ww: parseInt(cs.fontWeight, 10) || 400,
        a: cs.textAlign,
        n: lines,
        v: cs.writingMode.startsWith('vertical') ? 1 : 0,
      });
    }
  };
  walk(screen);
  return out;
}
"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.goto(SRC.as_uri(), wait_until="load")
        pg.wait_for_timeout(400)
        nodes = pg.evaluate(EXTRACT)
        b.close()

    nodes.sort(key=lambda n: (n["y"], n["x"]))
    body = json.dumps(nodes, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text(
        "// 由 tools/gen_evidence.py 生成，勿手改（真源：docs/design/v20/out_text/04-evidence.html）\n"
        f"export const EVIDENCE_NODES = {body};\n",
        encoding="utf-8",
    )
    print(f"04-evidence: {len(nodes)} 节点 → {OUT.relative_to(ROOT)}")
    for n in nodes[:6]:
        print(f"  {n['s']:>5.1f}px {n['f']:<5} ({n['x']:>7.1f},{n['y']:>6.1f}) {n['t'][:26]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())