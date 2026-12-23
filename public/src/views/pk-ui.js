// 健脑房 v36 —— 1v1 擂台挑战二维码弹窗、海报导出与双人战绩对比卡片

import { api } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { h } from './shell.js';
import { iconSvg, tierBadgeSvg } from './visuals.js';

const DIFF_ZH = { easy: '简单', normal: '普通', hard: '困难' };

async function downloadPkPoster({ pkData, qrImgSrc }) {
  const W = 1080;
  const H = 1440;
  const canvas = document.createElement('canvas');
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  // 暖纸底
  ctx.fillStyle = '#f6efe2';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#fffdf8';
  ctx.fillRect(64, 64, W - 128, H - 128);
  ctx.strokeStyle = 'rgba(19,40,48,0.16)';
  ctx.lineWidth = 3;
  ctx.strokeRect(64, 64, W - 128, H - 128);

  // 顶标
  ctx.textAlign = 'center';
  ctx.fillStyle = '#13666e';
  ctx.font = '600 30px "Noto Sans SC", "PingFang SC", sans-serif';
  ctx.fillText('健脑房 · 1v1 擂台战书', W / 2, 160);

  ctx.fillStyle = '#49626e';
  ctx.font = '400 28px "Noto Sans SC", "PingFang SC", sans-serif';
  ctx.fillText(`${pkData.creator_name} 刚完成三关连闯（${DIFF_ZH[pkData.difficulty] || '普通'}档）`, W / 2, 224);

  // 大号分数
  ctx.fillStyle = '#132830';
  ctx.font = '700 184px "IBM Plex Mono", monospace';
  ctx.fillText(String(Math.round(pkData.avg_score)), W / 2, 430);

  ctx.fillStyle = '#944b10';
  ctx.font = '600 42px "Noto Serif SC", serif';
  ctx.fillText(`${pkData.tier_name}段位`, W / 2, 504);

  // 三关明细
  const stages = (pkData.stages || []).slice(0, 3);
  ctx.font = '500 30px "Noto Sans SC", "PingFang SC", sans-serif';
  ctx.fillStyle = '#2c4752';
  stages.forEach((s, i) => {
    const x = W / 2 + (i - 1) * 260;
    ctx.fillText(s.game_name, x, 610);
    ctx.font = '600 40px "IBM Plex Mono", monospace';
    ctx.fillStyle = '#132830';
    ctx.fillText(String(Math.round(s.score)), x, 662);
    ctx.font = '500 30px "Noto Sans SC", "PingFang SC", sans-serif';
    ctx.fillStyle = '#2c4752';
  });

  // 加载并绘制真实二维码 SVG
  await new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      const sz = 400;
      ctx.fillStyle = '#fffdf8';
      ctx.fillRect((W - sz - 32) / 2, 740, sz + 32, sz + 32);
      ctx.strokeStyle = 'rgba(19,40,48,0.12)';
      ctx.lineWidth = 2;
      ctx.strokeRect((W - sz - 32) / 2, 740, sz + 32, sz + 32);
      ctx.drawImage(img, (W - sz) / 2, 756, sz, sz);
      resolve();
    };
    img.onerror = () => resolve();
    img.src = qrImgSrc;
  });

  ctx.fillStyle = '#132830';
  ctx.font = '600 34px "Noto Serif SC", serif';
  ctx.fillText('扫码接受同难度挑战，看谁更稳', W / 2, 1236);
  ctx.fillStyle = '#49626e';
  ctx.font = '400 24px "Noto Sans SC", "PingFang SC", sans-serif';
  ctx.fillText('每天两分半 · 健脑房 Brain Gym', W / 2, 1304);

  canvas.toBlob((blob) => {
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `braingym-pk-${pkData.slug}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }, 'image/png');
}

/** 战报页打开擂台二维码弹窗 */
export async function openPkQrModal({ difficulty, avgScore, tierName, stages }) {
  document.querySelector('.pk-overlay')?.remove();
  const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;

  const statusMsg = h('p', { class: 'rs-auth-msg', role: 'status' }, '正在生成专属擂台二维码…');
  const bodyWrap = h('div', { class: 'pk-modal-body' }, statusMsg);

  const close = () => {
    window.removeEventListener('keydown', onEsc);
    overlay.remove();
    if (opener && opener.isConnected) opener.focus();
  };
  const onEsc = (e) => {
    if (e.key === 'Escape') { e.preventDefault(); close(); }
  };
  window.addEventListener('keydown', onEsc);

  const overlay = h(
    'div',
    {
      class: 'rs-auth-overlay pk-overlay',
      role: 'dialog',
      'aria-modal': 'true',
      'aria-label': '1v1 擂台挑战二维码',
      onClick: (e) => { if (e.target === overlay) close(); },
    },
    h(
      'div',
      { class: 'rs-auth-dialog pk-dialog' },
      h(
        'div',
        { class: 'rs-auth-head' },
        h('h2', { class: 'rs-auth-title' }, '发起 1v1 擂台挑战'),
        h('button', { type: 'button', class: 'rs-auth-close', 'aria-label': '关闭', onClick: close }, '×'),
      ),
      bodyWrap,
    ),
  );
  document.body.append(overlay);

  try {
    const cleanStages = stages.slice(0, 3).map((s) => ({
      game_id: s.gameId || s.game_id,
      game_name: s.gameName || s.game_name,
      score: Math.round(Number(s.score || 0)),
      accuracy: Number(s.accuracy || 0),
      max_combo: Number(s.maxCombo ?? s.max_combo ?? 0),
    }));
    const pkData = await api.createPkChallenge({
      difficulty,
      avg_score: Math.round(Number(avgScore || 0)),
      tier_name: tierName,
      stages: cleanStages,
    });
    const shareUrl = `${location.origin}/#/challenge?pk=${pkData.slug}`;
    const qrSrc = pkData.qr_svg_url;
    const copyMsg = h('p', { class: 'rs-auth-msg', role: 'status' }, '');

    const copyBtn = h('button', {
      type: 'button',
      class: 'rp-btn rp-btn--primary pk-act-btn',
      onClick: async () => {
        playKeyClick();
        try {
          await navigator.clipboard.writeText(shareUrl);
          copyMsg.textContent = '挑战链接已复制，发给好友即可接招。';
        } catch {
          copyMsg.textContent = shareUrl;
        }
      },
    }, '复制挑战链接');

    const saveBtn = h('button', {
      type: 'button',
      class: 'rp-btn pk-act-btn',
      onClick: () => {
        playKeyClick();
        downloadPkPoster({ pkData, qrImgSrc: qrSrc });
        copyMsg.textContent = '战书海报已开始下载。';
      },
    }, '保存海报 PNG');

    bodyWrap.replaceChildren(
      h(
        'div',
        { class: 'pk-qr-card' },
        h('img', { class: 'pk-qr-img', src: qrSrc, alt: '1v1 擂台挑战二维码' }),
        h('div', { class: 'pk-qr-score' },
          h('strong', {}, String(Math.round(pkData.avg_score))),
          h('span', {}, `分 · ${pkData.tier_name} · ${DIFF_ZH[pkData.difficulty] || '普通'}档`),
        ),
        h('p', { class: 'pk-qr-tip' }, '好友扫码即锁定同一难度闯三关，完赛自动生成双人对比'),
      ),
      h('div', { class: 'pk-url-box' }, shareUrl),
      h('div', { class: 'pk-acts' }, copyBtn, saveBtn),
      copyMsg,
    );
  } catch {
    statusMsg.textContent = '生成擂台二维码失败，请稍后重试。';
    statusMsg.classList.add('is-err');
  }
}

/** 好友扫码进入 #/challenge?pk={slug} 时顶部展示战书横幅 */
export function buildPkBanner(pk) {
  return h(
    'div',
    { class: 'pk-banner', role: 'status' },
    h('span', { class: 'pk-banner__kicker' }, iconSvg('spark', 15), `来自「${pk.creator_name}」的擂台战书`),
    h('div', { class: 'pk-banner__score' },
      h('strong', {}, String(Math.round(pk.avg_score))),
      h('span', {}, `分 · ${pk.tier_name}段位 · 已锁定${DIFF_ZH[pk.difficulty] || '普通'}档`),
    ),
    pk.plays_count > 0
      ? h('span', { class: 'pk-banner__meta' }, `已有 ${pk.plays_count} 位好友接招`)
      : null,
  );
}

/** 好友完成 PK 后展示双人对比卡 */
export function buildPkCompareCard(cmp) {
  const winText = cmp.winner === 'tie'
    ? '势均力敌 · 双方打平'
    : (cmp.winner === 'challenger'
      ? `挑战成功 · 净胜 +${cmp.delta} 分`
      : `惜败 ${cmp.delta} 分 · 再战一局？`);
  return h(
    'div',
    { class: `pk-cmp${cmp.winner === 'challenger' ? ' is-win' : ''}` },
    h('div', { class: 'pk-cmp__badge' }, winText),
    h(
      'div',
      { class: 'pk-cmp__vs' },
      h(
        'div',
        { class: 'pk-cmp__side' },
        h('span', {}, '你'),
        h('strong', {}, String(Math.round(cmp.challenger_score))),
        h('em', {}, tierBadgeSvg(cmp.challenger_tier, 14), cmp.challenger_tier),
      ),
      h('span', { class: 'pk-cmp__sep' }, 'VS'),
      h(
        'div',
        { class: 'pk-cmp__side' },
        h('span', {}, cmp.creator_name),
        h('strong', {}, String(Math.round(cmp.creator_score))),
        h('em', {}, tierBadgeSvg(cmp.creator_tier, 14), cmp.creator_tier),
      ),
    ),
    h(
      'div',
      { class: 'pk-cmp__stages' },
      ...(cmp.stages || []).map((st) => {
        const dStr = st.delta == null ? '—' : (st.delta > 0 ? `+${st.delta}` : String(st.delta));
        return h(
          'div',
          { class: 'pk-cmp__row' },
          h('strong', {}, st.my_score != null ? String(Math.round(st.my_score)) : '—'),
          h('span', { class: 'pk-cmp__name' }, `${st.game_name}（${dStr}）`),
          h('strong', {}, String(Math.round(st.peer_score))),
        );
      }),
    ),
  );
}
