# -*- coding: utf-8 -*-
import io, os, re, glob, html, json, collections

ROOT = r"D:/健脑/docs/design/v18/out"
OUT = r"D:/健脑/docs/design/v20/reviews/_work/detail.txt"

FAMS = {
    "promise_smart": r"变聪明|更聪明|提升智力|提高智力|智商|IQ|增强记忆|记忆力提升|大脑升级|训练大脑|越练越",
    "rank_social": r"排名|排行|榜单|好友|社交|分享到|超过\d|击败|战胜|对比他人|领跑|前\s*\d+%|百分位|超过%",
    "medical": r"认知年龄|大脑年龄|阿尔茨海默|痴呆|诊断|病症|疾病|医生|就诊|抑郁|焦虑症|ADHD|多动症|临床",
    "streak": r"连续|streak|火焰|打卡|连击|连胜|坚持\s*\d+\s*天|天数",
    "untested": r"未测|尚无任务|待建|暂无任务",
    "mdc": r"MDC|4\.4|最小可察觉",
    "range": r"区间|范围|可能落在|95%|置信",
    "reliab": r"信度|可靠性|Cronbach|α|alpha|内部一致",
}

def strip(h):
    h = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", h)
    h = re.sub(r"(?s)<!--.*?-->", " ", h)
    # keep alt/aria-label/title text so hidden copy is caught
    extra = re.findall(r'(?:alt|aria-label|title)="([^"]*)"', h)
    t = re.sub(r"(?s)<[^>]+>", "\n", h)
    t = html.unescape(t)
    return t + "\n" + "\n".join(extra)

buf = []
files = sorted(glob.glob(os.path.join(ROOT, "*.html")))
buf.append("FILES=%d\n" % len(files))
summary = []
for f in files:
    base = os.path.basename(f)
    h = io.open(f, encoding="utf-8").read()
    txt = strip(h)
    links = re.findall(r'href="([^"]+)"', h)
    routes = re.findall(r'href="#/([A-Za-z0-9_\-/:]+)', h)
    route_ids = re.findall(r'href="#/[^"]*?/([A-Za-z0-9_\-]+)"', h)
    # paragraphs / segments with digits
    segs = [re.sub(r"\s+", " ", s).strip() for s in re.split(r"\n+", txt)]
    segs = [s for s in segs if s]
    numsegs = [s for s in segs if re.search(r"\d", s)]
    counts = {}
    for k, p in FAMS.items():
        counts[k] = len(re.findall(p, txt))
    summary.append((base, len(h), len(txt), len(numsegs), counts, len(routes)))
    buf.append("\n" + "=" * 78 + "\n## " + base + "  bytes=%d textlen=%d routes=%d\n" % (len(h), len(txt), len(routes)))
    buf.append("KEYWORDS " + json.dumps(counts, ensure_ascii=False) + "\n")
    buf.append("ROUTES " + json.dumps(sorted(set(routes)), ensure_ascii=False) + "\n")
    buf.append("HREFS_NONHASH " + json.dumps([l for l in links if not l.startswith("#")], ensure_ascii=False) + "\n")
    buf.append("--- NUMBER SEGMENTS (%d) ---\n" % len(numsegs))
    for s in numsegs:
        buf.append(s + "\n")

io.open(OUT, "w", encoding="utf-8").write("".join(buf))

for base, bl, tl, ns, counts, nr in summary:
    print("%-18s bytes=%6d text=%6d numseg=%3d routes=%2d %s" % (
        base, bl, tl, ns, nr,
        " ".join("%s=%d" % (k, v) for k, v in counts.items() if v)))
print("DONE -> detail.txt")