"""AI 失败率门禁：验证「红线 <1%」这套口径本身是对的。

为什么要有这道门禁：
    失败率是个很容易被做假的指标 —— 分母写松一点（把「没配 key」也算进去）
    就永远超标，分母写紧一点（只算成功）就永远是 0。所以这里不测「数值好不好看」，
    而是测「记账是否如实」：三种情形各自应当落到哪个 source、分母有没有被悄悄改小。

三种情形（用三个全新身份，互不干扰）：
    A 模型说了话但没过校验 → attempted=1, blocked=1, rate=1.0, 但样本不足 20 不报警
    B 没配 key 走规则兜底   → attempted=0, rule_fallback≥1, rate=0.0（不进分母）
    C 一次过 + 一次不过     → attempted=2, blocked=1, rate=0.5

用法：
    python tools/gates/ai_health.py
    python tools/gates/ai_health.py --api http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import io as _io
import json
import os
import sys
import time
import urllib.error
import urllib.request

OK = "\033[32mPASS\033[0m"
NG = "\033[31mFAIL\033[0m"

FAILS: list[str] = []


def admin_token() -> str:
    """管理端 token：优先 env，其次 API 启动时写的 .run/admin_token。

    服务端在未配置 RESNAP_ADMIN_TOKEN 时会生成随机 token 落盘（见 apps/api 的启动逻辑），
    门禁读同一个文件，所以「env 未配置一律 403」与「门禁能跑」不矛盾。
    """
    tok = os.environ.get("RESNAP_ADMIN_TOKEN", "").strip()
    if tok:
        return tok
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".run", "admin_token")
    try:
        with _io.open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def http(method: str, url: str, body: dict | None = None, admin: bool = False) -> dict:
    data = None if body is None else json.dumps(body).encode()
    headers = {"content-type": "application/json"}
    if admin:
        tok = admin_token()
        if tok:
            headers["X-Admin-Token"] = tok
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read().decode()
    return json.loads(raw) if raw else {}


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"  [{OK if cond else NG}] {name}" + (f" — {detail}" if detail else ""))
    if not cond:
        FAILS.append(name)


def fresh(base: str) -> str:
    key = f"aig-{int(time.time() * 1000)}-{len(FAILS)}-{id(object()) % 977}"
    http("POST", f"{base}/auth/anon", {"anon_key": key})
    return key


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    args = ap.parse_args()
    base = args.api

    print("0) 看板形状")
    agg = http("GET", f"{base}/admin/ai/health?hours=24", admin=True)
    check("返回 over_red_line 且是布尔", isinstance(agg.get("over_red_line"), bool), str(agg))
    check("带红线阈值", agg.get("red_line") == 0.01, str(agg.get("red_line")))

    # ---------------------------------------------------------------- A
    print("\nA) 模型说了话但没过校验 → 该算一次失败")
    a = fresh(base)
    bad = [{"text": "你的余额是 83，比上周智力提升了不少。", "eids": ["F-INDEX"]}]
    r = http("POST", f"{base}/me/ai/check",
             {"anon_key": a, "role": "explainer", "sentences": bad,
              "model_attempted": True, "latency_ms": 1200})
    check("被拒（ok=false）", r.get("ok") is False, str(r.get("problems"))[:120])
    fb = r.get("sentences") or []
    # 兜底文案必须非空 —— 空的话前端会把设计稿的示例解读留在屏上（示例冒充数据）
    check("回落规则文案非空", r.get("source") == "fallback" and len(fb) >= 1,
          f"{len(fb)} 句")
    check("每句都有 text", all((x or {}).get("text") for x in fb))
    ev = http("GET", f"{base}/me/ai/events?anon_key={a}")
    check("attempted=1", ev.get("attempted") == 1, str(ev.get("attempted")))
    check("blocked=1", ev.get("blocked") == 1, str(ev.get("blocked")))
    check("failure_rate=1.0", abs((ev.get("failure_rate") or 0) - 1.0) < 1e-9)
    check("样本不足 20 时不报警", ev.get("over_red_line") is False)
    check("latency 落库", (ev.get("recent") or [{}])[0].get("latency_ms") == 1200)

    # ---------------------------------------------------------------- B
    print("\nB) 没配 key 走规则兜底 → 不该进分母")
    b = fresh(base)
    facts = http("POST", f"{base}/me/ai/facts", {"anon_key": b, "role": "explainer"})
    rule = facts.get("fallback") or []
    r2 = http("POST", f"{base}/me/ai/check",
              {"anon_key": b, "role": "explainer", "sentences": rule,
               "model_attempted": False, "latency_ms": 0})
    ev2 = http("GET", f"{base}/me/ai/events?anon_key={b}")
    check("attempted=0（不进分母）", ev2.get("attempted") == 0, str(ev2.get("attempted")))
    check("rule_fallback≥1", (ev2.get("rule_fallback") or 0) >= 1, str(ev2.get("rule_fallback")))
    check("failure_rate=0.0", (ev2.get("failure_rate") or 0) == 0.0)
    check("来源记为 rule", (ev2.get("recent") or [{}])[0].get("source") == "rule")
    check("规则文案本身能过校验", r2.get("ok") is True, str(r2.get("problems"))[:120])

    # ---------------------------------------------------------------- C
    print("\nC) 一次过 + 一次不过 → 失败率 0.5")
    c = fresh(base)
    cf = http("POST", f"{base}/me/ai/facts", {"anon_key": c, "role": "explainer"})
    http("POST", f"{base}/me/ai/check",
         {"anon_key": c, "role": "explainer", "sentences": cf["fallback"],
          "model_attempted": True, "latency_ms": 900})
    http("POST", f"{base}/me/ai/check",
         {"anon_key": c, "role": "explainer",
          "sentences": [{"text": "这次的结果可以证明你的注意力下降了 12 分。", "eids": ["F-STATUS"]}],
          "model_attempted": True, "latency_ms": 1100})
    ev3 = http("GET", f"{base}/me/ai/events?anon_key={c}")
    check("attempted=2", ev3.get("attempted") == 2, str(ev3.get("attempted")))
    check("blocked=1", ev3.get("blocked") == 1, str(ev3.get("blocked")))
    check("failure_rate=0.5", abs((ev3.get("failure_rate") or 0) - 0.5) < 1e-9,
          str(ev3.get("failure_rate")))

    print("\n" + ("AI 记账口径全绿" if not FAILS else f"失败 {len(FAILS)} 项 → {FAILS}"))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
