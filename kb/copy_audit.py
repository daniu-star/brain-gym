"""全站文案审计：把一整个目录的 HTML 过一遍台账。

    python -m kb.copy_audit --dir docs/design/html-v10 --dir docs/design/v13/demo
    python -m kb.copy_audit --dir docs/design/html-v10 --out docs/kb/10-COPY-AUDIT.md --strict

退出码：--strict 时有 BLOCKED 退 1。UNSOURCED 不阻塞，但正文里会单独列「疑似效果承诺」。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

from .claim_check import check_sentence, load_claims, split_sentences

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 看着像效果承诺、但没挂上任何 claim —— 这些句子最容易在发布后被截图。
ASSERTIVE = ["提升", "改善", "变", "更", "研究", "科学", "证明", "有效", "效果",
             "周后", "两周", "见效", "增强", "增长", "倍", "领先", "唯一", "最"]


def html_text(src: str) -> str:
    src = re.sub(r"<script[\s\S]*?</script>", "", src, flags=re.I)
    src = re.sub(r"<style[\s\S]*?</style>", "", src, flags=re.I)
    src = re.sub(r"<!--[\s\S]*?-->", "", src)
    # 页面里显式标成「不说/不做」的句子，给下一段文本加否定前缀，免得被当成断言
    src = re.sub(r"<[a-zA-Z][^>]*\bdata-negated\b[^>]*>", "\n不 ", src)
    src = re.sub(r"<[^>]+>", "\n", src)
    return html.unescape(src)


def js_text(src: str) -> str:
    """整份 JS 当模板文本来读：去掉 ${...} 插值，再去标签。
    这样 <p data-negated="1">…</p> 这类标记不会被引号切碎。"""
    src = re.sub(r"/\* LEDGER-START \*/[\s\S]*?/\* LEDGER-END \*/", "", src)
    src = re.sub(r"\$\{[^}]*\}", " ", src)
    src = re.sub(r"//[^\n]*", " ", src)
    return html_text(src)


def audit_files(paths: list[Path], claims: list[dict]):
    rows = []
    for p in paths:
        try:
            raw = p.read_text(encoding="utf-8", errors="ignore")
            text = js_text(raw) if p.suffix == ".js" else html_text(raw)
        except OSError as e:
            print(f"!! 读不了 {p}: {e}")
            continue
        sents = [s for s in split_sentences(text) if len(s) >= 6]
        for s in sents:
            r = check_sentence(s, claims)
            r["file"] = str(p).replace("\\", "/")
            rows.append(r)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kb.copy_audit")
    ap.add_argument("--dir", action="append", default=[], help="目录或文件，可多次")
    ap.add_argument("--out", help="写出 markdown 报告")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)

    paths: list[Path] = []
    for d in a.dir:
        p = Path(d)
        if p.is_dir():
            paths += sorted(list(p.glob("*.html")) + list(p.glob("*.js")))
        elif p.is_file():
            paths.append(p)
    if not paths:
        ap.error("没有找到 html/js 文件")

    claims = load_claims()
    rows = audit_files(paths, claims)

    blocked = [r for r in rows if r["verdict"] == "BLOCKED"]
    assertive = [
        r for r in rows
        if r["verdict"] == "UNSOURCED"
        and len(r["sentence"]) >= 8
        and any(k in r["sentence"] for k in ASSERTIVE)
    ]
    summary = {
        "files": len(paths),
        "sentences": len(rows),
        "OK": sum(1 for r in rows if r["verdict"] == "OK"),
        "BLOCKED": len(blocked),
        "UNSOURCED": sum(1 for r in rows if r["verdict"] == "UNSOURCED"),
        "LABEL": sum(1 for r in rows if r["verdict"] == "LABEL"),
    }

    if a.json:
        print(json.dumps({"summary": summary, "blocked": blocked,
                          "assertive": assertive}, ensure_ascii=False, indent=2))
    else:
        print(f"文件 {summary['files']} / 句 {summary['sentences']}："
              f"OK {summary['OK']} / BLOCKED {summary['BLOCKED']} / "
              f"UNSOURCED {summary['UNSOURCED']} / LABEL {summary['LABEL']}")
        for r in blocked:
            print(f"[BLOCK] {r['file']}: {r['sentence']}  ← {r['claim']}（{r['why']}）")
        if assertive:
            print(f"\n疑似效果承诺（无依据）{len(assertive)} 句：")
            for r in assertive:
                print(f"  · {r['file'].split('/')[-1]}: {r['sentence']}")

    if a.out:
        lines = ["# 全站文案审计", "",
                 f"扫描 {summary['files']} 个 HTML / {summary['sentences']} 句。", "",
                 "| 文件 | 句 | OK | BLOCKED | UNSOURCED | LABEL |", "|---|---|---|---|---|---|"]
        for p in paths:
            sub = [r for r in rows if r["file"].endswith(p.name)]
            lines.append(f"| `{p.name}` | {len(sub)} | "
                     f"{sum(1 for r in sub if r['verdict']=='OK')} | "
                     f"{sum(1 for r in sub if r['verdict']=='BLOCKED')} | "
                     f"{sum(1 for r in sub if r['verdict']=='UNSOURCED')} | "
                     f"{sum(1 for r in sub if r['verdict']=='LABEL')} |")
        lines += ["", f"## BLOCKED（{len(blocked)} 句，必须改）", ""]
        if blocked:
            for r in blocked:
                lines.append(f"- `{r['file']}`：{r['sentence']}")
                lines.append(f"  - 违反：{r['claim']}（{r['why']}）")
                if r["suggest"]:
                    lines.append(f"  - 可改为：{r['suggest']}")
        else:
            lines.append("无。")
        lines += ["", f"## 疑似效果承诺（{len(assertive)} 句，无依据）", ""]
        if assertive:
            for r in assertive:
                lines.append(f"- `{r['file'].split('/')[-1]}`：{r['sentence']}")
        else:
            lines.append("无。")
        Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"报告 -> {a.out}")

    return 1 if (a.strict and blocked) else 0


if __name__ == "__main__":
    raise SystemExit(main())
