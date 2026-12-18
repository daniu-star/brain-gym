#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""文案重写：分批送 Gemini 4 Neon（每批 ≤14 行），带超时与重试，按页落盘。
用法: python -u rewrite_copy.py [页面名...]
"""
import io, json, os, re, sys, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
COPY = os.path.join(ROOT, "copy")
EP = "https://api.360.cn/v1/chat/completions"
MODEL = "google/gemini-4-hydrogen"
CHUNK = 12


def key():
    for line in io.open(os.path.expanduser(r"C:/Users/13067/.dsh/.credentials.yaml"), encoding="utf-8"):
        m = re.search(r"ZHINAO_API_KEY:\s*(\S+)", line)
        if m:
            return m.group(1).strip().strip("\"'")
    raise SystemExit("no key")


K = key()

SYS = """你是「回神 Resnap」的文案总监。产品：给 22–35 岁城市知识工作者的脑力状态工具，每天四分钟量一次余额、给一条今天的处方。

【不可违反】
不承诺变聪明、不承诺提升 IQ、不做医疗宣称（禁「认知年龄」「延缓衰退」「带给医生」）。
不排名、不对比他人、不做连续天数/打卡/成就。余额 0–100；单次变化门槛 4.4，超过才叫「变化」，否则「没变」。
认知灵活性与情景记忆没有测量任务，只能写「未测」。

【必须解决的病】
1 废话太多，能删就删。2 AI 味重：格言体、逗号对偶、无主语句、每句都用句号收尾、三句同构，一律清零。
3 不许把内部纪律、实现参数、方法论印在页面上。

【写法】
每句先碰到一样具体的东西（带单位或时刻的数、动作、场景）再谈结论。中文单句 ≤14 字。
大标题不加句号，用名词短语或动词短语。数字用阿拉伯数字带单位。术语只用：余额 / 读数 / 处方 / 趋势。

【输出】
严格按输入顺序逐行 `原文 => 改写`。建议删除写 `原文 => （删）`。
不要解释、不要编号、不要空行、不要 markdown。"""


def call(lines):
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYS},
            {"role": "user", "content": "逐行改写：\n" + "\n".join(lines)},
        ],
        "temperature": 0.35,
    }
    req = urllib.request.Request(
        EP,
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + K, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=75) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d["choices"][0]["message"]["content"].strip()


def main(only):
    pages = [f[:-5] for f in sorted(os.listdir(os.path.join(ROOT, "src", "pages"))) if f.endswith(".html")]
    if only:
        pages = [p for p in pages if p in only]
    for name in pages:
        src = os.path.join(COPY, "in-%s.txt" % name)
        if not os.path.exists(src):
            continue
        lines = [l.rstrip() for l in io.open(src, encoding="utf-8") if l.strip()]
        chunks = [lines[i:i + CHUNK] for i in range(0, len(lines), CHUNK)]
        got = []
        for idx, ch in enumerate(chunks):
            ok = False
            for attempt in range(3):
                try:
                    out = call(ch)
                    got.extend(out.splitlines())
                    ok = True
                    break
                except Exception as e:
                    print("  retry %s chunk%d %s" % (name, idx, type(e).__name__), flush=True)
                    time.sleep(2 + attempt * 3)
            if not ok:
                got.append("# CHUNK %d FAILED" % idx)
            time.sleep(0.6)
        io.open(os.path.join(COPY, "out-%s.md" % name), "w", encoding="utf-8").write("\n".join(got) + "\n")
        print("ok %s lines=%d" % (name, len(got)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
