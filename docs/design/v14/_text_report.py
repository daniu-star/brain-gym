# -*- coding: utf-8 -*-
"""逐屏可见字数、句数、解释性句、替用户下结论句统计。"""
import re, os, json, html

ROOT = r"D:\健脑\docs\design\html-v10"
FILES = ["11-games","12-flanker","13-nback","14-switch-result","15-explain","16-coach","17-refuse",
         "01-landing","02-today","03-settlement","04-trend","05-evidence","06-ai","07-mobile","08-share"]

# 替用户下结论：祈使/断言/替选
VERDICT = ["不用","别","就","才","会","不能","不建议","不用再","适合","不适合","算","当作","读成","塌","涩","掉线"]
EXPL = ["因为","所以","意思是","就是说","说明","由于","原因","也就是说","换句话说","因此","导致"]

res = {}
for f in FILES:
    p = os.path.join(ROOT, f + ".html")
    if not os.path.exists(p): continue
    s = open(p, encoding="utf-8", errors="replace").read()
    body = re.sub(r"<style.*?</style>", " ", s, flags=re.S)
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    # 切段：每个标签换行，便于按可视块统计
    t = re.sub(r"<[^>]+>", "\n", body)
    t = html.unescape(t)
    lines = [x.strip() for x in t.split("\n") if x.strip()]
    text = " ".join(lines)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    lat = len(re.findall(r"[A-Za-z]+", text))
    digits = len(re.findall(r"\d+(?:\.\d+)?", text))
    # 句：按 。！？ 与 换行 切
    sents = [x for x in re.split(r"[。！？；\n]", text) if x.strip()]
    n_sent = len(sents)
    verdict = [x for x in sents if any(k in x for k in VERDICT)]
    expl = [x for x in sents if any(k in x for k in EXPL)]
    res[f] = {
        "cjk": cjk, "latin_tokens": lat, "numbers": digits,
        "text_lines": len(lines), "sentences": n_sent,
        "avg_chars_per_sent": round(cjk / n_sent, 1) if n_sent else 0,
        "verdict_n": len(verdict), "verdict": verdict,
        "expl_n": len(expl), "expl": expl,
        "full_text": text,
    }

json.dump(res, open(r"D:\健脑\docs\design\v14\_text_stats.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
for f, v in res.items():
    print(f"{f:18s} 汉字{v['cjk']:4d} 拉丁词{v['latin_tokens']:3d} 数字{v['numbers']:3d} "
          f"句{v['sentences']:3d} 句均{v['avg_chars_per_sent']:5.1f} "
          f"| 替下结论{v['verdict_n']:2d} 解释{v['expl_n']:2d}")
print()
for f in ["15-explain", "16-coach", "17-refuse"]:
    print("=" * 20, f)
    for x in res[f]["verdict"]:
        print("  [结论]", x[:70])
