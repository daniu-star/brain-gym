// 健脑房 v26 —— 活版纸笺结算报告（14-settle · 统一品牌与高对比度令牌）

import { api } from '../api.js';
import { set } from '../store.js';
import { editorialShell, h, buildDimArcSvg, formatLocalStamp } from './shell.js';
import { downloadClarityPostcard } from '../fx/postcard.js';
import { playKeyClick } from '../fx/audio.js';

const DIM_NAMES = [
  ['wm', '记不漏', '工作记忆'],
  ['ac', '稳得住', '注意控制'],
  ['spd', '转得快', '加工速度'],
];

function settleCopy(has, idx, delta) {
  if (!has) return '这次没记上，歇口气再挑战一次吧。';
  if (delta === null) return '第一次记录完成！以后每次都能追踪状态起伏。';
  if (Math.abs(delta) < 4.4) return `和上次差不多（差 ${Math.abs(delta).toFixed(1)}），小起伏很正常，放心去忙。`;
  if (delta > 0) return `比上次涨了 +${delta.toFixed(1)}，今天脑子很在线，适合冲最难的活！`;
  return `比上次低了 ${Math.abs(delta).toFixed(1)}，可能有点累了，先清简单杂活或去策略页看看。`;
}

function buildSettleEl(r = null) {
  const has = r && r.index != null;
  const idx = has ? Math.round(r.index) : null;
  const prev = r?.prevIndex != null ? Math.round(r.prevIndex) : null;
  const delta = r?.delta != null ? Number(r.delta) : null;
  const dims = r?.dims || {};
  const advice = settleCopy(has, idx, delta);

  const dimsRow = has
    ? h(
      'div',
      { class: 'rs-paper-dims' },
      ...DIM_NAMES.map(([code, zh, sub]) => {
        const v = typeof dims[code] === 'number' ? Math.round(dims[code]) : null;
        return h(
          'div',
          { style: 'display:flex;align-items:center;justify-content:space-between;gap:12px;' },
          h(
            'div',
            {},
            h('div', { style: 'font-size:15px;font-weight:600;color:var(--ink-1);' }, zh),
            h('div', { style: 'font-size:13px;color:var(--ink-3);' }, sub),
            h('div', { style: 'font-family:var(--mono);font-size:26px;font-weight:500;color:var(--ink-1);margin-top:4px;' }, v != null ? String(v) : '—'),
          ),
          buildDimArcSvg(v),
        );
      }),
    )
    : null;

  const paper = h(
    'article',
    { class: 'rs-paper-report', 'data-reveal': '1' },
    h(
      'div',
      { class: 'rs-paper-top' },
      h(
        'div',
        {},
        h('div', { class: 'rs-bento__eyebrow', style: 'margin-bottom:14px;' }, has ? `今日结算 · ${formatLocalStamp(r.completedAt)}` : '状态结算纸笺'),
        h(
          'div',
          { style: 'display:flex;align-items:baseline;gap:18px;flex-wrap:wrap;margin-bottom:12px;' },
          h('span', { 'data-role': 'index', style: 'font-family:var(--mono);font-size:68px;font-weight:500;line-height:1;color:var(--ink-1);' }, has ? String(idx) : '—'),
          h('span', { style: 'font-family:var(--serif);font-size:26px;font-weight:600;color:var(--accent-teal);' }, r?.status || (has ? '已记录' : '待记录')),
        ),
        h('p', { class: 'rs-body', style: 'max-width:46ch;' }, advice),
      ),
      h(
        'div',
        { class: 'rs-seal', 'aria-hidden': 'true' },
        h('span', {}, r?.status || '健脑房'),
        h('span', { style: 'font-family:var(--mono);font-size:12px;margin-top:2px;' }, r?.no ? `NO.${String(r.no).padStart(3, '0')}` : '今日签'),
      ),
    ),
    dimsRow,
    has
      ? h(
        'div',
        { class: 'rs-paper-bar' },
        prev !== null
          ? h(
            'div',
            { class: 'rs-paper-track' },
            h('span', {}, `上次 · ${r.prevDate || '基线'}`),
            h('div', { class: 'rs-paper-track__bg' }, h('div', { class: 'rs-paper-track__fill rs-paper-track__fill--prev', style: `width:${Math.min(100, prev)}%;` })),
            h('span', { style: 'font-family:var(--mono);text-align:right;' }, String(prev)),
          )
          : null,
        h(
          'div',
          { class: 'rs-paper-track' },
          h('span', { style: 'font-weight:600;color:var(--ink-1);' }, '这一次'),
          h('div', { class: 'rs-paper-track__bg' }, h('div', { class: 'rs-paper-track__fill', style: `width:${Math.min(100, idx)}%;` })),
          h('span', { style: 'font-family:var(--mono);font-weight:500;text-align:right;color:var(--ink-1);' }, String(idx)),
        ),
      )
      : null,
    h(
      'div',
      { class: 'rs-open-links', style: 'margin-top:24px;' },
      h('a', { class: 'rs-btn rs-btn--primary', href: '#/strategy', 'data-fx': 'magnet' }, h('span', { class: 'rs-btn__label' }, '查看本次专属策略 →')),
      h('a', { class: 'rs-text-link', href: '#/' }, '回健脑房主页 →'),
      has
        ? h(
          'button',
          {
            type: 'button',
            class: 'rs-text-link',
            onClick: () => {
              playKeyClick();
              downloadClarityPostcard({ index: idx, status: r?.status, advice, stamp: formatLocalStamp(r.completedAt) });
            },
          },
          '存一张今日状态签',
        )
        : null,
      has && r?.id
        ? h(
          'button',
          {
            type: 'button',
            class: 'rs-text-link',
            onClick: async (e) => {
              playKeyClick();
              const btn = e.currentTarget;
              btn.textContent = '生成分享链接中…';
              try {
                const res = await api.createShare({ session_id: r.id });
                const url = res.share_url || `${location.origin}/s/${res.slug}`;
                try { await navigator.clipboard?.writeText(url); } catch { /* ignore */ }
                btn.textContent = '已复制分享链接';
              } catch {
                btn.textContent = '生成分享失败，请重试';
              }
            },
          },
          '生成分享链接',
        )
        : null,
      h('a', { class: 'rs-text-link', href: '#/trend' }, '30 天趋势 →'),
    ),
  );

  return editorialShell('/', [paper], { metaText: '结算纸笺' });
}

export default function settleView({ state, params }) {
  const initial = state?.result && (!params?.id || state.result.id === params.id) ? state.result : null;
  let root = buildSettleEl(initial);

  if (params?.id && !initial) {
    api.result(params.id).then((r) => {
      if (!root.isConnected) return;
      const mapped = {
        id: params.id,
        index: r.index ?? null,
        status: r.status ?? null,
        quality: r.quality ?? null,
        dp: r.dp ?? null,
        dims: r.dims ?? null,
        no: r.no ?? null,
        prevIndex: r.prev_index ?? null,
        delta: r.delta ?? null,
        prevDate: r.prev_date ?? null,
        completedAt: r.completed_at ?? null,
      };
      set({ result: mapped });
      const next = buildSettleEl(mapped);
      root.replaceWith(next);
      root = next;
    }).catch(() => {});
  }
  return root;
}
