"""知识库公共工具：路径、ULID、规范化、sqlite 连接。

只做无状态的纯函数 + 连接，不放业务逻辑。
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import time
import unicodedata

KB_ROOT = os.environ.get("KB_ROOT", r"D:\健脑\kb")
DB_DIR = os.path.join(KB_ROOT, "db")
OBJ_DIR = os.path.join(KB_ROOT, "objects", "sha256")
IDX_DIR = os.path.join(KB_ROOT, "index")
MAN_DIR = os.path.join(KB_ROOT, "manifests")

PUBLIC_DB = os.path.join(DB_DIR, "kb_public.sqlite3")
INTERNAL_DB = os.path.join(DB_DIR, "kb_internal.sqlite3")
META_DB = os.path.join(DB_DIR, "kb_meta.sqlite3")

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # Crockford base32


def ulid(now: float | None = None) -> str:
    """26 字符可排序 ID。不引入依赖，够用即可。"""
    ts = int((now if now is not None else time.time()) * 1000)
    out = []
    for _ in range(10):
        out.append(_ALPHABET[ts % 32])
        ts //= 32
    head = "".join(reversed(out))
    rnd = os.urandom(10)
    tail = "".join(_ALPHABET[b % 32] for b in rnd)
    return head + tail


def ensure_dirs() -> None:
    for d in (DB_DIR, OBJ_DIR, IDX_DIR, MAN_DIR):
        os.makedirs(d, exist_ok=True)


def connect(path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


# ---------------------------------------------------------------- 规范化

_DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.I)


def norm_doi(raw: str | None) -> str | None:
    if not raw:
        return None
    s = _DOI_PREFIX.sub("", raw.strip())
    s = s.strip().rstrip(".,;)")
    s = s.lower()
    if not s.startswith("10."):
        return None
    for bad in (" ", "\n", "\t"):
        if bad in s:
            return None
    return s or None


_TAG = re.compile(r"<[^>]+>")


def title_fingerprint(title: str) -> str:
    s = unicodedata.normalize("NFKC", title or "")
    s = _TAG.sub(" ", s)
    s = s.lower()
    s = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", s)[:120]
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def text_norm(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").lower()
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def object_path(sha: str) -> str:
    return os.path.join(OBJ_DIR, sha[:2], sha)


def put_object(data: bytes) -> str:
    sha = content_hash(data)
    p = object_path(sha)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
    return sha


_CJK = re.compile(r"[\u4e00-\u9fff]")


def has_cjk(text: str) -> bool:
    return bool(_CJK.search(text or ""))


def seg_text(text: str) -> str:
    """中文用 jieba 预切（FTS5 无内置中文分词）；纯英文原样小写。"""
    if not has_cjk(text):
        return text_norm(text)
    try:
        import jieba

        jieba.setLogLevel(60)
        return " ".join(t for t in jieba.cut(text_norm(text)) if t.strip())
    except Exception:
        # 退化为字 bigram，仍比整串不可分强
        s = text_norm(text).replace(" ", "")
        return " ".join(s[i : i + 2] for i in range(len(s) - 1))


_NUM = re.compile(r"\d+(?:\.\d+)?")
# 分号不是句末：认知论文的 Results 常用「p < .01; η2 = .05」串统计量，
# 早前把 `;` 当句末切，导致 33 条 chunk 以统计量开头（体检报告 §7）。
# 句子级仍然允许在 `_clauses()` 里按分号再切，那是「引用长度」问题，不是「句子边界」问题。
_SENT_SPLIT = re.compile(r"(?<=[。！？!?])\s*|(?<=\.)\s+(?=[A-Z\u4e00-\u9fff])")


def split_sentences(text: str) -> list[tuple[int, int]]:
    """返回句级字符偏移（相对本块）。偏移用于精确引用定位。"""
    spans: list[tuple[int, int]] = []
    pos = 0
    for m in _SENT_SPLIT.finditer(text):
        end = m.start()
        if end > pos:
            spans.append((pos, end))
        pos = m.end()
    if pos < len(text):
        spans.append((pos, len(text)))
    return spans or [(0, len(text))]


def numbers_in(text: str) -> set[str]:
    return set(_NUM.findall(text or ""))
