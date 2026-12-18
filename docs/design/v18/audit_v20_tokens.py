# -*- coding: utf-8 -*-
"""v20 review: token execution audit over 13 pages (src/pages only, __BASE__ placeholder untouched)."""
import io, os, re, glob, json, collections

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES = sorted(glob.glob(os.path.join(ROOT, "src", "pages", "*.html")))

# declared token sets from base.css
FS_VARS = ["--fs-d1","--fs-d2","--fs-h1","--fs-h2","--fs-h3","--fs-b","--fs-c","--fs-m"]
FS_VALS = {"176px":"d1/d2","48px":"h1","30px":"h2","20px":"h3","16px":"b","13px":"c/m"}
SP_VARS = ["--s1","--s2","--s3","--s4"]
SP_VALS = {"8px":"s1","24px":"s2","64px":"s3","128px":"s4"}
R_VARS = ["--r0","--r1","--r2","--r3","--r-pill","--r-soft","--r-card","--r-sheet"]
R_VALS = {"0":"r0","12px":"r1","20px":"r2","40px":"r3","999px":"pill"}

decl_re = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)")
num_px = re.compile(r"(-?\d*\.?\d+)px")

stats = {
    "font-size": {"var":0, "hard":0, "vals":collections.Counter()},
    "gap": {"var":0,"hard":0,"vals":collections.Counter()},
    "margin": {"var":0,"hard":0,"vals":collections.Counter()},
    "padding": {"var":0,"hard":0,"vals":collections.Counter()},
    "border-radius": {"var":0,"hard":0,"vals":collections.Counter()},
}
offenders = []   # (page, line, prop, value)
var_hits = collections.defaultdict(collections.Counter)   # page -> token count
fs_all_vals = collections.Counter()
per_page = {}

for p in PAGES:
    page = os.path.basename(p).replace(".html","")
    per_page[page] = {"fs":collections.Counter(), "sp":collections.Counter(), "r":collections.Counter(),
                      "hard":0, "var":0, "prop_hard":collections.Counter(), "prop_var":collections.Counter()}
    raw = io.open(p, encoding="utf-8").read()
    for ln, line in enumerate(raw.splitlines(), 1):
        s = line.strip()
        if s.startswith("/*") or s.startswith("*") or s.startswith("//"):
            continue
        for m in decl_re.finditer(line):
            prop, val = m.group(1).lower(), m.group(2).strip()
            val = val.split("/*")[0].strip()
            hit_any = False
            if prop == "font-size":
                if "var(" in val:
                    stats["font-size"]["var"] += 1
                    per_page[page]["var"] += 1
                    per_page[page]["prop_var"]["font-size"] += 1
                    for t in FS_VARS:
                        if t in val:
                            var_hits[page][t] += 1
                            per_page[page]["fs"][t] += 1
                    hit_any = True
                else:
                    stats["font-size"]["hard"] += 1
                    per_page[page]["hard"] += 1
                    per_page[page]["prop_hard"]["font-size"] += 1
                    for v in num_px.finditer(val):
                        fs_all_vals[v.group(0)] += 1
                        per_page[page]["fs"]["RAW:"+v.group(0)] += 1
                        offenders.append((page, ln, "font-size", v.group(0)))
            elif prop in ("gap","row-gap","column-gap"):
                key = prop if prop=="gap" else "gap"
                if "var(" in val:
                    stats[key]["var"] += 1
                    for t in SP_VARS:
                        if t in val: var_hits[page][t]+=1; per_page[page]["sp"][t]+=1
                else:
                    stats[key]["hard"] += 1
                    for v in num_px.finditer(val):
                        stats[key]["vals"][v.group(0)] += 1
                        per_page[page]["sp"]["RAW:"+v.group(0)] += 1
            elif prop in ("margin","padding"):
                cat = "margin" if prop.startswith("margin") else "padding"
                if "var(" in val:
                    stats[cat]["var"] += 1
                    for t in SP_VARS:
                        if t in val: var_hits[page][t]+=1; per_page[page]["sp"][t]+=1
                else:
                    stats[cat]["hard"] += 1
                    for v in num_px.finditer(val):
                        # spacing scale check: only flag if value >8 and not a known scale member
                        stats[cat]["vals"][v.group(0)] += 1
                        per_page[page]["sp"]["RAW:"+v.group(0)] += 1
            elif prop == "border-radius":
                if "var(" in val:
                    stats["border-radius"]["var"] += 1
                    for t in R_VARS:
                        if t in val: var_hits[page][t]+=1; per_page[page]["r"][t]+=1
                else:
                    stats["border-radius"]["hard"] += 1
                    for v in num_px.finditer(val):
                        stats["border-radius"]["vals"][v.group(0)] += 1
                        per_page[page]["r"]["RAW:"+v.group(0)] += 1
                    if val.strip()=="0": per_page[page]["r"]["RAW:0"] += 1

# aggregate
out = []
out.append("== TOKEN DECL USAGE (13 pages, page-level CSS only) ==")
for k in ("font-size","gap","margin","padding","border-radius"):
    d = stats[k]
    tot = d["var"]+d["hard"]
    rate = (100.0*d["var"]/tot) if tot else 0
    out.append("%-14s var=%3d hard=%3d rate=%5.1f%%  distinct_px=%d" % (k, d["var"], d["hard"], rate, len(d["vals"])))
out.append("")
out.append("== font-size distinct raw px (all pages) ==")
for v,c in sorted(fs_all_vals.items(), key=lambda x:(-x[1])):
    out.append("  %-8s x%d" % (v,c))
out.append("")
out.append("== fs VARS referenced per page ==")
for page in per_page:
    used = [t for t in FS_VARS if per_page[page]["fs"].get(t)]
    out.append("  %-12s %2d/8  %s" % (page, len(used), ",".join(u.replace("--fs-","") for u in used)))
allfs = collections.Counter()
for page in per_page:
    for t in FS_VARS:
        if per_page[page]["fs"].get(t): allfs[t]+=1
out.append("  GLOBAL use: " + " ".join("%s:%d/13"%(t.replace("--fs-",""),allfs[t]) for t in FS_VARS))
out.append("")
out.append("== spacing VAR per page (s1 8 / s2 24 / s3 64 / s4 128) ==")
for page in per_page:
    d = per_page[page]["sp"]
    out.append("  %-12s s1=%2d s2=%2d s3=%2d s4=%2d" % (page,d.get("--s1",0),d.get("--s2",0),d.get("--s3",0),d.get("--s4",0)))
out.append("")
out.append("== radius VAR per page ==")
for page in per_page:
    d = per_page[page]["r"]
    out.append("  %-12s r1=%2d r2=%2d r3=%2d pill=%2d raw21=%2d" % (page,d.get("--r1",0),d.get("--r2",0),d.get("--r3",0),d.get("--r-pill",0),d.get("RAW:21px",0)))
out.append("")
out.append("== TOP20 spacing/radius raw values outside scale ==")
allsp = collections.Counter()
for page in per_page:
    for k,v in per_page[page]["sp"].items():
        if k.startswith("RAW:"): allsp[k[4:]] += v
for v,c in allsp.most_common(20):
    out.append("  %-8s x%d" % (v,c))
allr = collections.Counter()
for page in per_page:
    for k,v in per_page[page]["r"].items():
        if k.startswith("RAW:"): allr[k[4:]] += v
out.append("  radius raw: " + " ".join("%s x%d"%(k,c) for k,c in allr.most_common(12)))
out.append("")
out.append("== font-size hardcoded offenders (page:line value), first 40 ==")
for o in offenders[:40]:
    out.append("  %s:%d  %s:%s" % (o[0],o[1],o[2],o[3]))
out.append("  total font-size offenders: %d" % len(offenders))

txt = "\n".join(out)
io.open(os.path.join(ROOT,"audit","v20_tokens.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))
