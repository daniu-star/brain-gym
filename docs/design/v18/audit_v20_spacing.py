# -*- coding: utf-8 -*-
"""v20: per-page spacing/radius distinct-value census + 12col grid usage + line count."""
import io, os, re, glob, collections

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES = sorted(glob.glob(os.path.join(ROOT, "src", "pages", "*.html")))
decl = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)")
pxnum = re.compile(r"(-?\d*\.?\d+)px")
SCALE = {"8px","24px","64px","128px"}

rows = []
grid_total = 0
for p in PAGES:
    page = os.path.basename(p).replace(".html","")
    raw = io.open(p, encoding="utf-8").read()
    sp = collections.Counter(); rd = collections.Counter()
    g12 = 0; gvar = 0
    for line in raw.splitlines():
        s = line.strip()
        if s.startswith("/*") or s.startswith("*"):
            continue
        # 12 col grid
        if "repeat(12" in line or "grid-template-columns:repeat(12" in line:
            g12 += 1
        if "var(--col)" in line or "var(--gutter)" in line or "var(--content)" in line:
            gvar += 1
        for m in decl.finditer(line):
            prop, val = m.group(1).lower(), m.group(2).split("/*")[0].strip()
            if prop.startswith("gap") or prop.startswith("margin") or prop.startswith("padding"):
                if "var(" in val: continue
                for v in pxnum.finditer(val):
                    sp[v.group(1)+"px"] += 1
            elif prop == "border-radius" and "var(" not in val:
                if val.strip() == "0":
                    rd["0"] += 1
                for v in pxnum.finditer(val):
                    rd[v.group(1)+"px"] += 1
    on = sum(c for k,c in sp.items() if k in SCALE)
    off = sum(c for k,c in sp.items() if k not in SCALE)
    rows.append((page, sp, rd, on, off, g12, gvar))
    grid_total += g12

out = []
out.append("== per-page spacing census (gap/margin/padding, no var) ==")
out.append("%-12s %4s %4s %6s  %s" % ("page","on","off","on%","distinct values"))
for page,sp,rd,on,off,g12,gvar in rows:
    tot = on+off
    out.append("%-12s %4d %4d %5.1f%%  %s" % (page, on, off, 100.0*on/tot if tot else 0,
        " ".join("%s:%d"%(k,c) for k,c in sorted(sp.items(), key=lambda x:-x[1])[:14])))
tot_on = sum(r[3] for r in rows); tot_off = sum(r[4] for r in rows)
out.append("TOTAL on-scale %d / off-scale %d -> %.1f%% on 4-step scale" % (tot_on,tot_off,100.0*tot_on/(tot_on+tot_off)))
out.append("")
out.append("== per-page radius census (no var) ==")
for page,sp,rd,on,off,g12,gvar in rows:
    out.append("%-12s %s" % (page, " ".join("%s:%d"%(k,c) for k,c in sorted(rd.items(), key=lambda x:-x[1]))))
out.append("")
out.append("== 12-col grid literal usage ==")
for page,sp,rd,on,off,g12,gvar in rows:
    out.append("%-12s repeat(12)=%d  var(--col/gutter/content)=%d" % (page,g12,gvar))
out.append("  TOTAL repeat(12) in 13 pages: %d" % grid_total)

txt="\n".join(out)
io.open(os.path.join(ROOT,"audit","v20_spacing.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))
