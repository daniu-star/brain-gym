"""台账门禁自测：证明它真的会拦，而不是永远打印「通过」。

做法：先把两个库复制到临时目录当「基线」，每个用例再从基线复制一份**工作副本**，
只在工作副本上制造违规、跑 `ledger.check()`，断言报错。生产库全程只读。

用法：`python -m kb.selftest_gate`
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile

from . import ledger
from .common import META_DB, PUBLIC_DB


def _copy(src: str, dst: str) -> str:
    shutil.copy2(src, dst)
    return dst


def _check_with(meta: str, pub: str) -> list[str]:
    """在给定库上跑完整门禁，返回错误行（用 ledger.errors()，不重复实现）。"""
    saved = (ledger.META_DB, ledger.PUBLIC_DB)
    ledger.META_DB, ledger.PUBLIC_DB = meta, pub
    try:
        return ledger.errors()
    finally:
        ledger.META_DB, ledger.PUBLIC_DB = saved


def _mutate(meta: str, sql: str, args=()) -> None:
    con = sqlite3.connect(meta)
    try:
        con.execute(sql, args)
        con.commit()
    finally:
        con.close()


def main() -> int:
    fails = 0
    with tempfile.TemporaryDirectory() as tmp:
        base_meta = _copy(META_DB, os.path.join(tmp, "base_meta.sqlite3"))
        base_pub = _copy(PUBLIC_DB, os.path.join(tmp, "base_public.sqlite3"))

        cases: list[tuple[str, list[str], str | None]] = []

        # 0) 干净副本应当通过
        cases.append(("基线：干净副本通过", [], None))

        # 1) 删掉一条 direct 来源
        cases.append((
            "删掉 direct 来源会被拦",
            ["DELETE FROM claim_sources WHERE claim_id='C-MDC' AND relation='direct'"],
            "C-MDC",
        ))

        # 2) 悬空 chunk 引用（由 check 负责）
        cases.append((
            "悬空 chunk 引用会被拦",
            ["INSERT OR REPLACE INTO claim_sources(claim_id,chunk_uid,relation,quote)"
             " VALUES('C-NBACK-FAR','NOT-A-REAL-CHUNK','partial','x')"],
            "NOT-A-REAL-CHUNK",
        ))

        # 3) 推导常量缺公式
        cases.append((
            "推导常量缺公式会被拦",
            ["UPDATE constants SET formula_ref='' WHERE const_key='MDC95'"],
            "MDC95",
        ))

        # 4) supported claim 指向不可外引（license_rank>=3）的来源。
        #    chunk 表在 public 库，所以先从 public 取一个 rank>=3 的 uid 再写进 meta 副本。
        con = sqlite3.connect(base_pub)
        try:
            row = con.execute(
                "SELECT c.chunk_uid FROM chunk c JOIN doc d ON d.doc_uid=c.doc_uid"
                " WHERE d.license_rank>=3 LIMIT 1").fetchone()
        finally:
            con.close()
        if row:
            cases.append((
                "不可外引来源会被拦",
                [f"INSERT OR REPLACE INTO claim_sources(claim_id,chunk_uid,relation,quote)"
                 f" VALUES('C-MDC','{row[0]}','direct','x')"],
                "license_rank",
            ))

        # 5) strength 高于来源等级（体检报告 §2 的原始病灶：三条 A 级挂 C/B 级来源）
        cases.append((
            "strength 高于来源等级会被拦",
            ["UPDATE claims SET strength='A' WHERE claim_id='C-NEAR-TRANSFER'"],
            "高于来源证据等级",
        ))

        # 6) 二手转述不得单独支撑 A/B 级表述。
        #    C-NBACK-FAR 唯一的 direct 来源在 Introduction 里转述他人研究（is_secondhand=1），
        #    把它抬到 B 级就必须被拦下。
        cases.append((
            "二手来源单独支撑 B 级会被拦",
            ["UPDATE claims SET strength='B' WHERE claim_id='C-NBACK-FAR'"],
            "二手转述",
        ))

        # 7) 同一篇文档的多条来源只算 1 篇：A 级不能只有一篇 C 级文献撑着
        cases.append((
            "A 级但独立来源仅 1 篇会被拦",
            ["UPDATE claims SET strength='A' WHERE claim_id='C-MDC'"],
            "独立来源仅",
        ))

        for i, (name, sqls, needle) in enumerate(cases):
            work = _copy(base_meta, os.path.join(tmp, f"work{i}.sqlite3"))
            for sql in sqls:
                _mutate(work, sql)
            errs = _check_with(work, base_pub)
            if needle is None and i == 0:
                ok = not errs
            elif needle is None:
                ok = bool(errs)
            elif needle == "license_rank":
                ok = any("license_rank" in e or "不可外引" in e for e in errs)
            else:
                ok = any(needle in e for e in errs)
            print(("PASS" if ok else "FAIL"), name, (errs[:2] or ""))
            fails += 0 if ok else 1

    print(f"\n{'门禁自测通过' if fails == 0 else f'门禁自测失败 {fails} 项'}")
    return fails


if __name__ == "__main__":
    sys.exit(main())
