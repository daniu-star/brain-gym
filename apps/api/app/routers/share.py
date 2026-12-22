# -*- coding: utf-8 -*-
"""分享卡。

一条红线：分享出去的只能是「一次测量的结果」，不能变成排名或炫耀。
所以卡面固定包含三件东西 —— 余额、状态词、以及「不排名」那句免责文案；
`slug` 由服务端随机生成，不含用户标识，也没有任何可爬的用户列表。
"""
from __future__ import annotations

import html
import io
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..db import get_db
from ..models import GameScore, MeasureSession, ScoreSnapshot, ShareCard, User
from ..schemas import ShareCardIn, ShareCardOut, ShareCardView
from ..settings import PUBLIC_ORIGIN

router = APIRouter(tags=["share"])


@router.post("/share/cards", response_model=ShareCardOut)
def create_card(
    body: ShareCardIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> ShareCardOut:
    key = (x_anon_key or body.anon_key or "").strip()
    user = db.scalar(select(User).where(User.anon_key == key))
    if user is None:
        raise HTTPException(status_code=404, detail="user_not_found")

    snap: ScoreSnapshot | None = None
    card_index: int | None = None
    card_status: str | None = None
    card_day: str | None = None

    if body.session_id:
        sess = db.get(MeasureSession, body.session_id)
        if sess is None or sess.user_id != user.id:
            raise HTTPException(status_code=404, detail="session_not_found")
        if sess.kind != "measure" or sess.score is None or sess.score.quality == "C":
            raise HTTPException(status_code=409, detail="no_valid_measurement")
        snap = sess.score
    else:
        ctx = svc.latest_day(db, user)
        snap = ctx["snap"]

    if snap is not None:
        card_index = int(snap.index)
        card_status = str(snap.status)
        card_day = svc.local_day(snap.created_at, user.tz)
    else:
        # 融合 v29 GameScore 主流程：允许直接为近期游戏记录生成分享签
        g_rows = list(
            db.scalars(
                select(GameScore)
                .where(GameScore.user_id == user.id)
                .order_by(GameScore.created_at.desc())
                .limit(6)
            ).all()
        )
        if not g_rows:
            raise HTTPException(status_code=409, detail="no_valid_measurement")
        avg_s = int(round(sum(float(r.score) for r in g_rows) / len(g_rows)))
        import core.scoring as S  # noqa: PLC0415
        card_index = avg_s
        card_status = str(S.status_word(avg_s))
        card_day = svc.local_day(g_rows[0].created_at, user.tz)

    slug = secrets.token_urlsafe(9)
    card = ShareCard(slug=slug, user_id=user.id, index=card_index,
                     status=card_status, date=card_day)
    db.add(card)
    db.commit()
    return ShareCardOut(slug=slug, url=f"/share/{slug}")


@router.get("/share/{slug}", response_model=ShareCardView)
def get_card(slug: str, db: OrmSession = Depends(get_db)) -> ShareCardView:
    card = db.scalar(select(ShareCard).where(ShareCard.slug == slug))
    if card is None:
        raise HTTPException(status_code=404, detail="card_not_found")
    return ShareCardView(index=card.index, status=card.status, date=card.date)


# ---------------- OG 图（1200×630 真实 PNG，兼容微信/Twitter/Slack；无 PIL 时回落转义 SVG） ----------------
_OG_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="#f6f2e9"/>
  <rect x="40" y="40" width="1120" height="550" fill="none" stroke="#d6cebc" stroke-width="2"/>
  <text x="84" y="130" fill="#13666e" font-family="Noto Sans SC, sans-serif" font-size="28" font-weight="600">健脑房 · 今日状态签</text>
  <text x="84" y="340" fill="#132830" font-family="Noto Sans SC, sans-serif" font-size="172" font-weight="700">{index}</text>
  <text x="{status_x}" y="340" fill="#944b10" font-family="Noto Sans SC, sans-serif" font-size="60" font-weight="600">{status}</text>
  <text x="84" y="420" fill="#49626e" font-family="Noto Sans SC, sans-serif" font-size="30">{date}</text>
  <text x="84" y="540" fill="#49626e" font-family="Noto Sans SC, sans-serif" font-size="24">健脑房 · 每天两分半，保持头脑轻盈</text>
</svg>
"""


def _render_og_png(index_text: str, status: str, date_str: str) -> bytes | None:
    try:
        from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415
    except ImportError:
        return None
    img = Image.new("RGB", (1200, 630), (247, 244, 236))
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 40, 1160, 590), outline=(202, 218, 222), width=2)
    font_candidates = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    font_path = next((p for p in font_candidates if __import__("os").path.exists(p)), None)

    def _font(sz: int):
        if font_path:
            try:
                return ImageFont.truetype(font_path, sz)
            except OSError:
                pass
        return ImageFont.load_default()

    draw.text((84, 88), "健脑房 · 今日状态签", fill=(28, 124, 132), font=_font(28))
    draw.text((84, 168), index_text, fill=(20, 38, 46), font=_font(168))
    status_x = 84 + 108 * len(index_text) + 32
    draw.text((status_x, 258), status, fill=(179, 98, 29), font=_font(64))
    draw.text((84, 392), f"{date_str} · 今日脑力状态记录", fill=(61, 86, 98), font=_font(30))
    draw.text((84, 518), "健脑房 · 每天两分半，保持头脑轻盈", fill=(100, 127, 140), font=_font(22))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


@router.get("/og/share/{slug}")
def og_share(slug: str, db: OrmSession = Depends(get_db)) -> Response:
    card = db.scalar(select(ShareCard).where(ShareCard.slug == slug))
    if card is None:
        raise HTTPException(status_code=404, detail="card_not_found")
    index_text = str(int(card.index))
    png = _render_og_png(index_text, card.status, card.date)
    if png is not None:
        return Response(content=png, media_type="image/png",
                        headers={"cache-control": "public, max-age=86400"})
    status_x = 80 + 105 * len(index_text) + 28
    svg = _OG_TEMPLATE.format(
        index=html.escape(index_text),
        status=html.escape(card.status),
        date=html.escape(card.date),
        status_x=status_x,
    )
    return Response(content=svg, media_type="image/svg+xml",
                    headers={"cache-control": "public, max-age=86400"})


_SHARE_HTML = """<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8">
<title>健脑房 · 一次测量</title>
<meta name="description" content="{index} · {status} · {date} · 健脑房每日脑力状态记录。">
<meta property="og:type" content="website">
<meta property="og:title" content="健脑房 · 一次测量">
<meta property="og:description" content="{index} · {status} · {date}">
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{og}">
<style>body{{background:#f7f4ec;color:#14262e;font:16px/1.8 system-ui,sans-serif;
margin:0;display:grid;place-items:center;min-height:100vh}}
a{{display:inline-block;margin-top:16px;padding:12px 26px;border-radius:999px;background:#16333e;color:#fff;text-decoration:none}}</style>
</head><body>
<div style="text-align:center"><p style="font-size:28px;font-weight:700;margin:0">{index} · {status}</p><p style="color:#49626e">{date} · 只与昨日相照</p><a href="/#/challenge">两分半测测你此刻的状态 →</a></div>
</body></html>
"""


@router.get("/s/{slug}", response_class=HTMLResponse)
def share_page(slug: str, db: OrmSession = Depends(get_db)) -> HTMLResponse:
    card = db.scalar(select(ShareCard).where(ShareCard.slug == slug))
    if card is None:
        raise HTTPException(status_code=404, detail="card_not_found")
    safe_slug = html.escape(slug, quote=True)
    og_url = html.escape(f"{PUBLIC_ORIGIN}/og/share/{slug}", quote=True)
    body_html = _SHARE_HTML.format(
        index=html.escape(str(int(card.index)), quote=True),
        status=html.escape(card.status, quote=True),
        date=html.escape(card.date, quote=True),
        slug=safe_slug,
        og=og_url,
    )
    return HTMLResponse(content=body_html,
                        headers={"cache-control": "public, max-age=300"})
