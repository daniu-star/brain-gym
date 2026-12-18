#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import io, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = io.open(os.path.join(ROOT, "_work", "probe1.json"), encoding="utf-8")
data = json.load(J)

L = []
w = L.append
for m in data:
    w("## %s  %dx%d  doc=%dpx  measure=%s spothost=%s" % (m["name"], m["vw"], m["vh"], m["docH"], m["measureAttr"], m["spotHost"]))
    w("charsV=%d aria=%d doc=%d nodes=%d | tab=%d inView=%d | a=%d btn=%d dead=%d | magnet=%d tilt=%d reveal=%d nameHosts=%d"
      % (m["charsViewport"], m["charsAria"], m["charsDoc"], m["textNodes"], m["tabbable"], m["tabbableInView"],
         m["anchors"], m["buttons"], m["deadLinks"], m["magnet"], m["tilt"], len(m["reveal"]), m["nameHosts"]))
    w("hrefs=%s" % json.dumps(m["hrefs"], ensure_ascii=False)[:180])
    w("prev_err=%s | focussel=%s" % (m["jsErrors"][:1], json.dumps(m["cssFocusVisible"], ensure_ascii=False)[:300]))
    if m["prim"]:
        w("prim=%s" % json.dumps([{k: p[k] for k in ("cls", "text", "href", "bg", "rect")} for p in m["prim"]], ensure_ascii=False)[:400])
    for r in m["reveal"]:
        w("  reveal delay=%s op=%s inFold=%s top=%s h=%s" % (r["delay"], r["op"], r["inFold"], r["top"], r["h"]))
    for d in m["dropdown"]:
        w("  dropdown vis=%s links=%d rect=%s" % (d["vis"], d["links"], d["rect"]))
    w("  tabSteps=%d ring=%d offView=%d traps=%s" % (m["tabSteps"], m["ringCount"], m["offViewFocus"], m["traps"]))
    for i, s in enumerate(m["tabSeq"]):
        if s.get("none"):
            w("   %02d  BODY (no focus)" % i)
        else:
            w("   %02d  %-6s %-28s txt=%s href=%s rect=%s out=%s ring=%s fv=%s" % (
                i, s["tag"], s["cls"], (s["txt"] or "-")[:22], (s["href"] or "-"),
                s["rect"], s["outline"], (s["ringAfter"] or "-")[:24], s["focusVisible"]))
    w("  contrast checked=%d overImg=%d fails=%d worst=%s" % (
        m["contrast"]["checked"], m["contrast"]["overImg"], m["contrast"]["fails"],
        json.dumps(m["contrast"]["worst"], ensure_ascii=False)))
    w("  sample=%s" % json.dumps(m["sample"], ensure_ascii=False)[:300])
    w("")

io.open(os.path.join(ROOT, "_work", "probe1.txt"), "w", encoding="utf-8").write("\n".join(L))
print("ok", len(L))
