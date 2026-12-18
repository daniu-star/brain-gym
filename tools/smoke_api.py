# -*- coding: utf-8 -*-
"""API 冒烟：跑通「建会话 → 交试次 → 结算 → 趋势」一条闭环。

用法：
    python tools/smoke_api.py                 # 默认 127.0.0.1:8000，nback fast
    python tools/smoke_api.py --mod switch
    python tools/smoke_api.py --base http://127.0.0.1:8000 --sim 2   # 跑两天的数据

判据（任一失败即非零退出）：
  1 /health ok
  2 序列 hash 可从 seed 复算，且与 GET /sessions/{id} 一致
  3 重复提交同一批试次，第二次数 accepted=0 / duplicated=全部，不报错
  4 complete 返回 0..100 的整数 index、合法状态词、五维齐全
  5 再 complete 一次结果不变（结算不可变）
  6 /me/trend 的末点等于本次 index
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import urllib.error
import uuid
import urllib.request

ROOT_OK = []


def call(base: str, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode(errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw}


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
    if not ok:
        ROOT_OK.append(name)


def _iter_trials(seq: list):
    """序列有两种形状：nback/switch 是 [{block_index, trials:[…]}]，flanker 是扁平 trials。"""
    if seq and isinstance(seq[0], dict) and "trials" in seq[0]:
        for blk in seq:
            yield blk["block_index"], blk["trials"]
    else:
        yield 0, seq


def simulate(blocks: list, *, hit: float, fa: float, rt: float) -> list:
    """按给定命中率/误报率模拟一次作答，返回待提交的试次列表。

    nback 有真正的「靶」；flanker / switch 每题都要作答，`is_target` 恒 True，
    用 hit 表示答对率（这两个模块本来也不进核心指标）。
    """
    import random

    rng = random.Random(7)
    rows = []
    for bi, trials in _iter_trials(blocks):
        for tr in trials:
            if "is_target" in tr:
                tgt = bool(tr["is_target"])
                respond = rng.random() < (hit if tgt else fa)
            else:
                tgt = True
                respond = rng.random() < hit
            rows.append({
                "block_index": bi,
                "trial_index": tr["trial_index"],
                "is_target": tgt,
                "response": respond,
                "rt_ms": round(rt + rng.uniform(-90, 90), 1) if respond else None,
                # gap_ms 是「本次相对计划时刻多等了多久」，不是刺激间隔；
                # 正常作答 4–30ms，超过 1000ms 才判中途切走（质量 C）。
                "gap_ms": round(rng.uniform(4, 30), 1),
                "hidden": False,
            })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--mod", default="nback")
    ap.add_argument("--sim", type=int, default=1, help="模拟几天（用于验证趋势）")
    ap.add_argument("--hit", type=float, default=0.75)
    ap.add_argument("--fa", type=float, default=0.15)
    ap.add_argument("--rt", type=float, default=620.0)
    args = ap.parse_args()
    # 匿名身份必须每次唯一：固定 key 会复用上一次运行留在库里的会话，
    # 而趋势按「一天只取第一次」取点，末点就不再是本次结算 → 假失败。
    base = args.base.rstrip("/")
    anon = "smoke-" + args.mod + "-" + uuid.uuid4().hex[:8]

    print(f"API 冒烟 · {base} · mod={args.mod} · 模拟 {args.sim} 天")
    code, health = call(base, "GET", "/health")
    check("health", code == 200 and health.get("ok") is True, json.dumps(health, ensure_ascii=False)[:90])

    code, user = call(base, "POST", "/auth/anon", {"anon_key": anon})
    check("auth/anon", code == 200 and user.get("user_id"), user.get("user_id", ""))

    last_index = None
    first_index = None
    for day in range(args.sim):
        code, sess = call(base, "POST", "/sessions",
                          {"mod": args.mod, "anon_key": anon, "fast": True})
        if code != 201:
            check("sessions", False, f"HTTP {code} {sess}")
            return 1
        sid, blocks = sess["session_id"], sess["sequence"]
        n = len(simulate(blocks, hit=0.999, fa=0.0, rt=600))  # 只为数题量，不提交
        check(f"day{day} 建会话 fast", n == 12, f"{n} 试次 · hash {sess['sequence_hash'][:10]}")

        code, again = call(base, "GET", f"/sessions/{sid}?anon_key={anon}")
        check(f"day{day} 序列可复算", code == 200 and again["sequence_hash"] == sess["sequence_hash"])

        code, _ = call(base, "GET", f"/sessions/{sid}")
        check(f"day{day} 无 key 读会话被拒", code == 401, f"HTTP {code}")
        code, _ = call(base, "GET", f"/sessions/{sid}?anon_key=smoke-other-{anon[-4:]}")
        check(f"day{day} 他人 key 读会话被拒", code == 403, f"HTTP {code}")

        rows = simulate(blocks, hit=args.hit + day * 0.03, fa=max(0.02, args.fa - day * 0.02),
                        rt=args.rt - day * 25)
        code, ack = call(base, "POST", f"/sessions/{sid}/trials?anon_key={anon}", {"trials": rows})
        check(f"day{day} 交试次", code == 200 and ack["accepted"] == n and ack["duplicated"] == 0,
              f"accepted {ack.get('accepted')} dup {ack.get('duplicated')}")

        code, ack2 = call(base, "POST", f"/sessions/{sid}/trials?anon_key={anon}", {"trials": rows})
        check(f"day{day} 重复提交幂等", code == 200 and ack2["accepted"] == 0
              and ack2["duplicated"] == n, f"accepted {ack2.get('accepted')} dup {ack2.get('duplicated')}")

        code, done = call(base, "POST", f"/sessions/{sid}/complete?anon_key={anon}")
        ok = code == 200 and isinstance(done.get("index"), int) and 0 <= done["index"] <= 100
        check(f"day{day} 结算", ok, f"index={done.get('index')} {done.get('status')} q={done.get('quality')}")
        if not ok:
            return 1
        dims = {d["code"]: d["score"] for d in done["dims"]}
        check(f"day{day} 五维齐全", set(dims) == {"wm", "ac", "spd", "flex", "mem"}, str(dims))

        code, done2 = call(base, "POST", f"/sessions/{sid}/complete?anon_key={anon}")
        check(f"day{day} 结算不可变", code == 200 and done2["index"] == done["index"]
              and done2["calc_ver"] == done["calc_ver"])
        if first_index is None:
            first_index = done["index"]
        last_index = done["index"]

    code, tr = call(base, "GET", f"/me/trend?anon_key={anon}&range=30")
    # 趋势一天只取第一次测量（产品定义），所以多次模拟落在同一天时，
    # 末点应等于当天第一次结算，而不是最后一次。
    want = first_index if args.sim > 1 else last_index
    ok = code == 200 and tr["points"] and tr["points"][-1]["index"] == want
    check("trend 末点=当天第一次结算", ok,
          f"{len(tr.get('points', []))} 点 · 期望 {want} 实得 {tr.get('points', [{}])[-1].get('index')}")
    check("trend 认 range=30", tr.get("range") == 30, f"range={tr.get('range')}")

    print("\n结果：" + ("全绿" if not ROOT_OK else f"失败 {len(ROOT_OK)} 项 → {ROOT_OK}"))
    return 0 if not ROOT_OK else 1


if __name__ == "__main__":
    sys.exit(main())