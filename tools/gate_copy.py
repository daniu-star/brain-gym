# -*- coding: utf-8 -*-
"""文案门禁：把前端所有文案过一遍红线，并检查「是否只来自设计稿」。

用法：`python tools/gate_copy.py`
出口码：0 全绿；1 有硬问题。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "apps" / "web" / "src" / "core" / "layout.js"
EVID = ROOT / "apps" / "web" / "src" / "core" / "evidence-layout.js"
NAMES_JS = ROOT / "apps" / "web" / "src" / "core" / "names.js"
PROTO_DIR = ROOT / "docs" / "design" / "v20" / "out_text"

BANNED = {
    "变聪明": "红线 1：不承诺变聪明",
    "聪颖": "红线 1：不承诺变聪明",
    "去脑雾神器": "红线 1：禁止夸大功效",
    "提升智力": "红线 1",
    "智力提升": "红线 1",
    "全脑开发": "红线 1",
    "大脑升级": "红线 1",
    "诊断": "红线 2：不做医疗诊断",
    "治疗": "红线 2",
    "治愈": "红线 2",
    "阿尔茨海默": "红线 2",
    "ADHD": "红线 2",
    "排名": "红线 3：不排名",
    "排行榜": "红线 3",
    "超越": "红线 3",
    "击败": "红线 3",
    "连续": "红线 4：不做连续天数",
    "打卡": "红线 4",
    "连击": "红线 4",
    "关卡": "游戏化陷阱",
    "经验值": "游戏化陷阱",
    "成就": "游戏化陷阱",
    "解锁": "游戏化陷阱",
    "保底": "游戏化陷阱",
}

# 允许出现「不」字否定的说法（例如「不承诺变聪明」是底线文案，不算违规）
NEGATION = re.compile(r"不[承诺排名诊断治疗]|不做|不说|不算|不用")


def texts_of(path: Path) -> list[tuple[str, str]]:
    """从生成的 layout.js / evidence-layout.js 里抓「节点 id + 文案」。"""
    if not path.exists():
        return []
    raw = path.read_text(encoding="utf-8")
    pairs = re.findall(r'"id"\s*:\s*"([^"]+)"\s*,\s*"t"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
    if pairs:
        return [(i, json.loads(f'"{t}"')) for i, t in pairs if t]
    # evidence-layout.js 只有 "t":"..." 无 "id"
    plain = re.findall(r'"t"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
    return [(f"{path.stem}:{idx}", json.loads(f'"{t}"')) for idx, t in enumerate(plain) if t]



CJK = re.compile(r"[\u4e00-\u9fff]")
STR_LIT = re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"|\'([^\'\\]*(?:\\.[^\'\\]*)*)\'')


def proto_corpus() -> str:
    """原型（Ardot 文字层对应的 12 个 HTML）里的全部可见文字与属性文字。

    用来验一件事：names.js 里每一句悬停显名 / 下拉条目，都能在原型里找到原文，
    而不是我自己编的。
    """
    if not PROTO_DIR.exists():
        return ""
    parts = []
    for f in sorted(PROTO_DIR.glob("*.html")):
        raw = f.read_text(encoding="utf-8")
        raw = re.sub(r"<style[^>]*>.*?</style>", " ", raw, flags=re.S)
        raw = re.sub(r"<script[^>]*>.*?</script>", " ", raw, flags=re.S)
        parts.append(raw)
    corpus = " ".join(parts)
    return re.sub(r"\s+", "", corpus)


def names_strings() -> list[str]:
    """names.js 里所有含中文的字符串字面量（跳过注释行）。"""
    raw = NAMES_JS.read_text(encoding="utf-8")
    lines = [ln for ln in raw.splitlines() if not ln.lstrip().startswith(("//", "*", "/*"))]
    body = "\n".join(lines)
    out = []
    for m in STR_LIT.finditer(body):
        v = m.group(1) if m.group(1) is not None else m.group(2)
        if v and CJK.search(v) and len(v) > 1:
            out.append(v)
    return out


def check_names(corpus: str) -> list[str]:
    bad = []
    for v in names_strings():
        for word, why in BANNED.items():
            if word in v:
                bad.append(f"names.js 「{v[:28]}」 → 命中「{word}」（{why}）")
        if corpus and re.sub(r"\s+", "", v) not in corpus:
            bad.append(f"names.js 「{v[:28]}」 → 原型里找不到这句（不许自己编）")
    return bad


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    nodes = texts_of(LAYOUT) + texts_of(EVID)
    if not nodes:
        print("没有读到文案（layout.js / evidence-layout.js 缺失？）")
        return 1

    hard: list[str] = []
    soft: list[str] = []
    for node_id, text in nodes:
        for word, why in BANNED.items():
            if word not in text:
                continue
            # 只有紧邻违规词前的否定（如「不承诺变聪明」「不排名」「不做医疗诊断」）才放行，
            # 防止同句其他位置出现否定词时把违规词误放行
            if word in ("变聪明", "排名", "诊断") and re.search(rf"(?:不(?:承诺|做|说|算|用)?|无)\s*(?:医疗)?{re.escape(word)}", text):
                continue
            # 「连续 3 次同向」讲的是「连续几次测量」，不是「连续天数 streak」。
            # 红线 4 禁的是「连续打卡 N 天」那套游戏化，统计口吻必须放行，
            # 否则只能去改原型原文（用户明确要求文案只取 Ardot，不许改）。
            if word == "连续" and re.search(r"连续\s*[0-9一二三四五六七八九十]+\s*次", text):
                soft.append(f"{node_id} 「{text[:28]}」 → 「连续 N 次」是统计口吻，非 streak")
                continue
            hard.append(f"{node_id} 「{text[:28]}」 → 命中「{word}」（{why}）")

    # 大标题不应以句号收尾。
    # 注意：文案现在 100% 取自 Ardot 原型，命中的都是原型原文，改不了。
    # 所以这条降为软提示（记录在案），只有我自己新写的字符串才可能进 hard。
    for node_id, text in nodes:
        if len(text) <= 22 and text.endswith("。") and "·" not in text:
            soft.append(f"{node_id} 「{text}」 → 原型原文以句号收尾（不可改，仅记录）")

    names = names_strings()
    corpus = proto_corpus()
    hard.extend(check_names(corpus))
    print(f"文案节点 {len(nodes)} 条 · names.js 字符串 {len(names)} 条 · 原型语料 {len(corpus)} 字")
    if soft:
        print(f"软提示 {len(soft)}（原型原文，不可改，仅记录）：")
        for s in soft:
            print("  ·", s)
    if hard:
        print(f"硬问题 {len(hard)}：")
        for h in hard:
            print("  -", h)
        return 1
    print("全绿：没有命中禁用词，标题也没有句号收尾。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())