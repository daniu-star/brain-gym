#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v20 文案：抽取 / 送 Gemini 重写 / 回填。
用法:
  python copy20.py extract            # 抽每屏可见中文到 copy/in-<页面>.txt
  python copy20.py ask [--model M]    # 送 Gemini 重写，结果写 copy/out-<页面>.md
"""
import argparse, json, os, re, sys, urllib.request, io

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES = os.path.join(ROOT, "src", "pages")
COPY = os.path.join(ROOT, "copy")
os.makedirs(COPY, exist_ok=True)

EP = "https://api.360.cn/v1/chat/completions"
MODEL = "google/gemini-4-neon"
TAGS = ("p", "h1", "h2", "h3", "span", "div", "a", "b", "bè", "button", "li", "em", "small")


def key():
    p = os.path.expanduser(r"C:/Users/13067/.dsh/.credentials.yaml")
    for line in io.open(p, encoding="utf-8"):
        m = re.search(r"ZHINAO_API_KEY:\s*(\S+)", line)
        if m:
            return m.group(1).strip().strip('"\'')
    raise SystemExit("no ZHIAO_API_KEY")


def visible(page):
    """返回 (页面名, [句子...])：剥掉 style/script/svg，去标签，按块切。"""
    html = io.open(os.path.join(PAGES, page), encoding="utf-8").read()
    body = html.split("<body", 1)[-1]
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    body = re.sub(r"<svg.*?</svg>", " ", body, flags=re.S)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.S)
    body = re.sub(r"<br\s*/?>", "|", body)
    # 块级标签处断句
    for t in ("div", "p", "h1", "h2", "h3", "li", "section", "nav", "a", "button", "span", "b", "em", "small"):
        body = re.sub(r"</%s>" % t, "|", body)
    txt = re.sub(r"<[^>]+>", "", body)
    parts = [p.strip() for p in txt.split("|")]
    out = []
    for p in parts:
        p = re.sub(r"\s+", " ", p).strip()
        if p and re.search(r"[\u4e00-\u9fff]", p):
            out.append(p)
    return out


def cmd_extract():
    for fn in sorted(os.listdir(PAGES)):
        if not fn.endswith(".html"):
            continue
        name = fn[:-5]
        lines = visible(fn)
        dst = os.path.join(COPY, "in-%s.txt" % name)
        io.open(dst, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        cjk = sum(1 for ch in "".join(lines) if "\u4e00" <= ch <= "\u9fff")
        longest = max((len(s) for s in lines), default=0)
        print("%-14s blocks=%-3d cjk=%-4d longest=%d" % (name, len(lines), cjk, longest))


SYS = """你是「回神 Resnap」的文案总监。产品：给 22–35 岁城市知识工作者的脑力状态工具。
每天四分钟，测一次今天的余额，给一条今天的处方，并说明它有没有用。

【不可违反】
- 不承诺变聪明、不承诺提升 IQ、不做任何医疗宣称（禁「认知年龄」「阿尔茨海默」「延缓衰退」「带给医生」）。
- 不排名、不与他人比较、不做连续天数/打卡/火焰/成就/解锁。
- 数字口径唯一：余额 0–100；单次变化门槛 4.4；高于门槛才叫「变化」，否则就是「没变」。
- 认知灵活性与情景记忆：没有测量任务，一律写「未测」，不得给出数值。

【这一版被甲方点名的问题，必须解决】
1. 废话太多——能删就删，一屏能少一句就少一句。
2. AI 味与机械感重。AI 味的根源不是用词，是句法：格言体、并列逗号对偶、无主语句、
   每行都用句号收尾、三句同构。这些必须清零。
3. 不要写成「产品说明书」或「设计规范」：不许把内部纪律、实现参数、方法论印在页面上。

【写法】
- 一句话先碰到一样具体的东西：一个带单位或时刻的数、一个动作、一个场景。再谈结论。
- 中文短句，单句不超过 14 字；一屏文案总量尽量压到原文的一半以内。
- 大标题不加句号。标题用名词短语或动词短语，不许用完整陈述句加句号。
- 数字优先用阿拉伯数字与单位（4 分钟 / 57 / 4.4）。
- 术语唯一：余额（0–100 的总分）、读数（一次测量的结果）、处方（今天该练什么）、趋势（30 天变化）。
  不要混用「分数 / 指数 / 得分 」。
- 语气：像一个人在跟另一个加班的人说话，克制，有一点自嘲，不煽情。

【输出格式】
严格按输入顺序，逐行给出：`原文 => 改写`
不要解释，不要编号，不要空行，不要 markdown 标题。改写里若建议删除，写 `原文 => （删）`。
"""


def ask(model, name, lines):
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYS},
            {"role": "user", "content": "页面：%s\n\n当前文案（每行一条，保持顺序）：\n%s" % (name, "\n".join(lines))},
        ],
        "temperature": 0.4,
    }
    req = urllib.request.Request(
        EP,
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.loads(r.read().decode())
    return d["choices"][0]["message"]["content"]


def cmd_ask(model):
    only = [a for a in sys.argv[2:] if a.endswith(".html") or "-" in a]
    for fn in sorted(os.listdir(PAGES)):
        if not fn.endswith(".html"):
            continue
        name = fn[:-5]
        src = os.path.join(COPY, "in-%s.txt" % name)
        if not os.path.exists(src):
            continue
        lines = [l.rstrip("\n") for l in io.open(src, encoding="utf-8") if l.strip()]
        if not lines:
            continue
        try:
            res = ask(model, name, lines)
        except Exception as e:
            print("!! %s FAILED %s" % (name, e))
            continue
        io.open(os.path.join(COPY, "out-%s.md" % name), "w", encoding="utf-8").write(res + "\n")
        print("%-14s -> out-%s.md  %d chars" % (name, name, len(res)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["extract", "ask"])
    ap.add_argument("--model", default=MODEL)
    a = ap.parse_args()
    if a.cmd == "extract":
        cmd_extract()
    else:
        cmd_ask(a.model)
