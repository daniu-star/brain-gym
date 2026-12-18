# -*- coding: utf-8 -*-
"""用 gemini-4-neon 重写全部页面文案。

要求（来自老板）：
  1) 自然化 —— 像人写的，不像宣言或说明书
  2) 不要防御性叙事 —— 不要反复解释「我们不做什么」「不是 X 而是 Y」
  3) 不要同义反复 —— 一句话里不把同一个意思说两遍
用法：python copy4.py            # 全部屏
      python copy4.py 01-landing # 单屏
"""
import io, os, re, json, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
COPY = os.path.join(ROOT, "copy")
MODEL = "google/gemini-4-neon"
ENDPOINT = "https://api.360.cn/v1/chat/completions"

PAGES = ["00-cover", "01-landing", "02-today", "03-trend", "04-evidence", "05-ai",
         "07-mobile", "08-switch", "11-train", "12-flanker", "13-nback", "14-settle"]

PROMPT = """你在给一个中文产品改写界面文案。产品：每天早上花四分钟量一次脑力，得到一个 0–100 的数和一个状态词，然后拿到一条当天的训练建议。

现在这些文案有四个毛病，请逐行改写：
A. 防御性叙事：反复声明「我们不做诊断」「不承诺变聪明」「不排名」「不是测你多聪明」。这类话每多说一次，就多一次提醒用户「你可能被坑」。只在页脚保留一句，其余删掉。
B. 同义反复：同一句里把同一个意思说两遍，例如「差值不到 4.4 的格子画成一条线」「不到门槛算没变」「单次变化不算变化」。保留信息量最大的那一种说法。
C. 格言体 / 说明书腔：短句 + 句号 + 对偶，或把内部规则（MDC、试次、算法）当文案讲。改成具体、能落地的话。
D. 重复空话：如「今天先做这一件」「只做一件」连着说。

硬约束：
1. 必须保留：所有数字（57、4.4、61/54/58、6.4、12 次、48 试次、90 秒、14:10、W42 等）与它们的单位，不得改写数字。
2. 必须保留：专有名词（回神、Resnap、n-back、Flanker、DeepSeek、MDC）与按钮的既有含义。
3. 每条原文对应一条新文案，顺序不变、条数不变；若某条已经很好，原样返回。
4. 单条中文不超过 26 字；标题不加句号。
5. 不要用感叹号、不要用「赋能/闭环/心智/颗粒度/沉浸式/一站式」这类词。
6. 语气：像一个懂行的朋友在旁边说话，平实、具体、不煽情。

输入是一个 JSON 数组，字符串为原文；输出严格 JSON：{"out": ["新文案1", "新文案2", ...]}，长度必须与输入一致。不要输出解释。"""


def key():
    for line in io.open("C:/Users/13067/.dsh/.credentials.yaml", encoding="utf-8", errors="ignore"):
        m = re.match(r"\s*ZHINAO_API_KEY:\s*(\S+)", line)
        if m:
            return m.group(1)
    raise SystemExit("no key")


K = key()


def ask(lines, tries=3):
    body = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps(lines, ensure_ascii=False)},
        ],
        "temperature": 0.7,
    }).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(ENDPOINT, data=body,
                                         headers={"Authorization": "Bearer " + K,
                                                  "Content-Type": "application/json"})
            r = json.load(urllib.request.urlopen(req, timeout=150))
            txt = r["choices"][0]["message"]["content"]
            m = re.search(r"\{.*\}", txt, re.S)
            if not m:
                raise ValueError("no json")
            out = json.loads(m.group(0)).get("out")
            if not isinstance(out, list) or len(out) != len(lines):
                raise ValueError("len mismatch %s vs %s" % (len(out or []), len(lines)))
            return out
        except Exception as e:
            last = e
            time.sleep(3)
    raise last


def run(page):
    src = os.path.join(COPY, "in-%s.txt" % page)
    if not os.path.exists(src):
        print("%-12s no input" % page)
        return
    lines = [l.rstrip("\n") for l in io.open(src, encoding="utf-8") if l.strip()]
    from concurrent.futures import ThreadPoolExecutor
    CH = 6
    chunks = [lines[i:i + CH] for i in range(0, len(lines), CH)]

    def one(c):
        try:
            return ask(c)
        except Exception as e:
            print("%-12s chunk FAIL %s" % (page, str(e)[:60]))
            return c

    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(one, chunks))
    out = [x for r in res for x in r]
    dst = os.path.join(COPY, "v2-%s.json" % page)
    io.open(dst, "w", encoding="utf-8", newline="\n").write(
        json.dumps({"src": lines, "out": out}, ensure_ascii=False, indent=1))
    print("%-12s %d lines -> %s" % (page, len(lines), os.path.basename(dst)))


if __name__ == "__main__":
    import sys
    todo = sys.argv[1:] or PAGES
    for p in todo:
        try:
            run(p)
        except Exception as e:
            print("%-12s ERR %s" % (p, str(e)[:80]))
